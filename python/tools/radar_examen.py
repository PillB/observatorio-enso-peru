"""Cuánto acierta el pronóstico de radar a 2 horas, con las reglas de docs/tormentas.md («Radar a 2 horas: qué se dice y qué no»).

    python -m tools.radar_examen previo --cache CARPETA --salida previo.json      # con el satélite, donde se ajusta el modelo de 6 horas
    python -m tools.radar_examen juzga  --archivo CARPETA --radar PIU             # donde están las imágenes; solo imprime cuentas
                                        [--previo previo.json]                    # si no se dice, enso/radar/pesos_del_satelite.json

``previo`` hace la misma cuenta con la lluvia del satélite de los días anteriores a noviembre de 2026: de ahí salen los pesos de los que parte cada radar. Las
imágenes corrigen esos pesos según cuántos días de lluvia tengan, y el examen se hace siempre en días que no se usaron para corregir."""
from __future__ import annotations

import argparse
import json
import sys
import zlib
from bisect import bisect_right
from concurrent.futures import ProcessPoolExecutor
from datetime import date, datetime, timedelta, timezone
from functools import lru_cache
from pathlib import Path
from typing import Callable, Iterable, Iterator, NamedTuple, Optional

import cv2
import numpy as np

from enso.radar import pronostico as pr, rejilla as rj
from enso.tormentas import recalibra
from tools import radar_estudio as re_, radar_malla as rm, radar_plan as plan

MINUTO = timedelta(minutes=1)
#: Reglas del 28 de diciembre de 2026, antes de pasar una sola imagen por esta cuenta.
SEGUIDO = 15 * MINUTO  # con más entre dos imágenes no se sabe si llovió en el medio…
SECO = re_.HUECO  # …salvo que las dos estén secas: mientras no llueve se guarda una por media hora, y de los días recuperados, una por hora
VIEJA, VIEJA_SECA = 12 * MINUTO, 35 * MINUTO  # cuánto antes de la emisión puede ser la última imagen
MINIMO_DIAS = 8  # días de lluvia con los que se da un porcentaje; con menos, solo la cuenta
HORAS_PARA_LO_FIJO = 24  # con menos, una lluvia de la tarde pasaría por cerro
DIA = timedelta(hours=15)  # el día empieza a las 10 de la mañana: las lluvias de tarde y noche no se parten en dos
SALTO, SALTO_SATELITE = 5, 10  # una de cada tantas celdas en cada dirección; las del satélite son más gruesas
APARTA = 0.5  # cuánto se espera que cada peso se aparte del de partida
PEOR = 1.0  # % de error: puede empatar con dejar la lluvia quieta, no perder por más que esto
ALREDEDOR_KM = {"PIU": 30, "ICA": 30, "LIM": 15}  # lo que además se examina aparte: los porcentajes que se publican son los de la ciudad
CUMPLE = 10.0  # puntos entre lo que dice, cuando dice 50 % o más, y lo que pasa
CADA_ENSAYO = 60 * MINUTO  # con el satélite sobra una emisión por hora
PESOS = rj.TAPADO.with_name("pesos_del_satelite.json")  # los de ``previo``, de Piura y de Lima


class Serie(NamedTuple):
    """``marca``: qué parte de cada celda marcó algo alguna vez, para comprobar lo que se calcula con el relieve (``detras_del_cerro``)."""

    clave: str
    horas: list[datetime]
    lluvia: list[np.ndarray]
    seca: list[bool]
    marca: Optional[np.ndarray] = None


# --- Las imágenes ---------------------------------------------------------------------------------------------------

def _un_dia(cosas: tuple[Path, str, str]) -> tuple[dict[datetime, bytes], int]:
    dibujos, malas = re_._un_dia(cosas)
    return {h: zlib.compress(c, 1) for h, c in dibujos.items()}, malas


def _marca(clave: str, alguna: np.ndarray) -> np.ndarray:
    r = rj.REJILLAS[clave]
    bloques = alguna.reshape(-1, plan.RADARES[clave].ancho_mapa)[:r.filas * rj.LADO, :r.columnas * rj.LADO]
    return bloques.reshape(r.filas, rj.LADO, r.columnas, rj.LADO).mean((1, 3))


def rumbo_de(clave: str) -> np.ndarray:
    """De 0 a 11: en qué doceavo de la vuelta queda cada celda, desde el norte y hacia el este."""
    s, r = rj.SITIOS[clave], rj.REJILLAS[clave]
    lat, lon = np.meshgrid(*r.punto(np.arange(r.filas), np.arange(r.columnas)), indexing="ij")
    return (np.degrees(np.arctan2((lon - s.lon) * np.cos(np.radians(s.lat)), lat - s.lat)) % 360 // 30).astype(int)


def detras_del_cerro(clave: str, marca: np.ndarray) -> list[dict]:
    """Si el relieve está bien usado, el radar marca mucho menos en lo que se da por tapado que en lo demás a la misma distancia. ``rumbos``: qué
    parte de las celdas marcó algo en cada 30 grados desde el norte, para saber con qué inclinación hay que rehacer la cuenta si no es así."""
    km, tapado, rumbo, sale = rj.lejania(clave), rj.tapado(clave), rumbo_de(clave), []
    lejos = rj.SITIOS[clave].km[1]
    for a, b in ((0.1, 0.4), (0.4, 0.7), (0.7, 1.0)):
        zona = (km > a * lejos) & (km <= b * lejos)
        partes = {nombre: zona & x for nombre, x in (("tapado", tapado), ("libre", ~tapado))}
        partes |= {i: zona & (rumbo == i) for i in range(12)}
        pct = {k: round(100 * float((marca[x] >= re_.SE_VE).mean()), 1) if x.any() else None for k, x in partes.items()}
        sale.append({"km": [round(a * lejos), round(b * lejos)], "tapadoPct": pct["tapado"], "librePct": pct["libre"], "rumbos": [pct[i] for i in range(12)]})
    return sale


#: Qué puntos del mapa son cerros para la imagen de una hora.
Cerros = Callable[[datetime], np.ndarray]


def _puntos(clave: str, dibujos: dict[datetime, bytes], horas: list[datetime]) -> rm.Puntos:
    puntos = rm.Puntos()
    for h in rm.horas_en_punto(horas):
        puntos.suma(zlib.decompress(dibujos[h]), plan.RADARES[clave].escala.desde)
    return puntos


def _alcanzan(puntos: rm.Puntos, cuales: str) -> np.ndarray:
    if puntos.imagenes < HORAS_PARA_LO_FIJO:
        raise SystemExit(f"{cuales} hay imágenes de {puntos.imagenes} horas, y para saber qué ecos son cerros hacen falta {HORAS_PARA_LO_FIJO}")
    return puntos.fijos(re_.FIJO)


def de_todas(clave: str, dibujos: dict[datetime, bytes]) -> Cerros:
    """Con todas las imágenes. Para un mes: ahí una lluvia tendría que durar 12 días para pasar por cerro."""
    fijos = _puntos(clave, dibujos, list(dibujos)).fijos(re_.FIJO)
    return lambda _: fijos


def de_antes(hasta: datetime) -> Callable[[str, dict[datetime, bytes]], Cerros]:
    """Solo con las de antes de esa hora."""
    def _de_antes(clave: str, dibujos: dict[datetime, bytes]) -> Cerros:
        fijos = _alcanzan(_puntos(clave, dibujos, [h for h in dibujos if h < hasta]), f"antes de las {hasta:%Y-%m-%d %H:%M} UTC")
        return lambda _: fijos
    return _de_antes


def de_los_otros_dias(clave: str, dibujos: dict[datetime, bytes]) -> Cerros:
    """Para cada día, con los demás: un cerro está todos los días, y una lluvia larga de uno solo no se borra a sí misma. Para contar pocos días, sin otros antes."""
    dias = {d: _puntos(clave, dibujos, [h for h in dibujos if _dia(h) == d]) for d in {_dia(h) for h in dibujos}}
    veces, imagenes = sum(x.veces for x in dias.values()), sum(x.imagenes for x in dias.values())
    fijos = {}
    for d, x in dias.items():
        otros = rm.Puntos()
        otros.veces, otros.imagenes = veces - x.veces, imagenes - x.imagenes
        fijos[d] = _alcanzan(otros, f"sin contar el {date.fromordinal(d)}")
    return lambda h: fijos[_dia(h)]


def arma(clave: str, dibujos: dict[datetime, bytes], cerros: Callable[[str, dict[datetime, bytes]], Cerros] = de_todas) -> Serie:
    """De los dibujos comprimidos a mm/h por celda, sin lo que está siempre en el mismo sitio. Todavía con los ecos sueltos."""
    radar, horas, fijos_a = plan.RADARES[clave], sorted(dibujos), cerros(clave, dibujos)
    mm, lluvia, seca = (rm.DE_DBZ if clave == "LIM" else rm.MM_H).astype(np.float32), [], []
    for h in horas:
        c = np.frombuffer(zlib.decompress(dibujos[h]), np.uint8).reshape(-1, radar.ancho_mapa)
        fijos = fijos_a(h).reshape(c.shape)
        lluvia.append(rj.en_celdas(clave, mm[c], fijos))
        seca.append(bool(((c >= radar.escala.desde) & ~fijos).sum() < radar.moja))
    return Serie(clave, horas, lluvia, seca, _marca(clave, _puntos(clave, dibujos, horas).alguna))


def sin_sueltos(s: Serie, km2: Optional[float] = None) -> Serie:
    """``km2``: el eco más chico que cuenta como lluvia. Sin decirlo, el de la página."""
    r = rj.REJILLAS[s.clave]
    celdas = r.celdas_de(r.minimo if km2 is None else km2)
    return s._replace(lluvia=[pr.sin_sueltos(x, celdas) for x in s.lluvia])


def lee(raiz: Path, clave: str, dias: list[date], procesos: int, cerros: Callable[[str, dict[datetime, bytes]], Cerros] = de_todas) -> tuple[Serie, int]:
    """Como salen de las imágenes, con los ecos sueltos."""
    with ProcessPoolExecutor(procesos) as grupo:
        leidos = list(grupo.map(_un_dia, [(raiz, clave, str(d)) for d in dias]))
    dibujos = {h: c for d, _ in leidos for h, c in d.items()}
    if not dibujos:
        raise SystemExit(f"no hay ninguna imagen de {plan.RADARES[clave].nombre} en esos días")
    return arma(clave, dibujos, cerros), sum(m for _, m in leidos)


# --- Los casos ------------------------------------------------------------------------------------------------------

def emisiones(s: Serie, cada: timedelta = 30 * MINUTO) -> Iterator[int]:
    """Una por media hora: la última imagen que había. Así una tormenta, con muchas imágenes, no pesa más que un día seco."""
    media, fin = s.horas[0].replace(minute=0, second=0, microsecond=0), s.horas[-1]
    while media <= fin:
        i = bisect_right(s.horas, media) - 1
        if i >= 0 and media - s.horas[i] <= (VIEJA_SECA if s.seca[i] else VIEJA):
            yield i
        media += cada


def _sin_huecos(s: Serie, i: int, j: int) -> bool:
    """Si entre la imagen ``i`` y la ``j`` se sabe qué pasó."""
    return all(s.horas[k + 1] - s.horas[k] <= (SECO if s.seca[k] and s.seca[k + 1] else SEGUIDO) for k in range(i, j))


def paso(s: Serie, desde: datetime, hasta: datetime) -> Optional[np.ndarray]:
    """Lo más fuerte que llovió en cada celda en ese rato; ``None`` si no se sabe. Sin ninguna imagen adentro vale una seca antes y otra después, pero «seca» es que
    casi no hay lluvia: donde alguna de las dos marca algo no se sabe, y va ``nan``. Contarlo sería darle por acertado al pronóstico el eco del que partió."""
    i, j = bisect_right(s.horas, desde), bisect_right(s.horas, hasta)
    if not 0 < i <= j < len(s.horas) or not _sin_huecos(s, i - 1, j):
        return None
    maximo = np.max([np.nan_to_num(s.lluvia[k]) for k in (range(i, j) if j > i else (i - 1, i))], 0)
    return maximo if j > i else np.where(maximo >= min(pr.UMBRALES.values()), np.nan, maximo)


class Casos(NamedTuple):
    """Un caso es una celda en una emisión. ``ciudad``: si está cerca de la ciudad (``ALREDEDOR_KM``)."""

    dia: np.ndarray
    ciudad: np.ndarray
    movida: np.ndarray
    quieta: np.ndarray
    si: np.ndarray


def _cuadros(s: Serie, i: int) -> list[pr.Cuadro]:
    """Las que habría tenido el programa a esa hora. De los días recuperados se guarda una por hora si está seco, y todas si después llovió: entre dos
    secas, la de 10 minutos antes también lo estaba. Sin ella solo se examinarían los ratos secos que terminaron en lluvia."""
    j = bisect_right(s.horas, s.horas[i] - pr.SEGUIDAS)
    cuadros = [pr.Cuadro(s.horas[k], s.lluvia[k]) for k in range(j, i + 1)]
    sola = len(cuadros) == 1 and i > 0 and s.seca[i - 1] and s.seca[i] and _sin_huecos(s, i - 1, i)
    return [pr.Cuadro(s.horas[i] - pr.PASO * MINUTO, s.lluvia[i]), *cuadros] if sola else cuadros


def _dia(hora: datetime) -> int:
    return (hora - DIA).toordinal()


@lru_cache(maxsize=None)
def _junto_a_la_ciudad(clave: str) -> np.ndarray:
    r = rj.REJILLAS[clave]
    f, c = r.celda(*r.ciudad[1:])
    y, x = np.mgrid[0:r.filas, 0:r.columnas]
    return np.hypot(y - f, x - c) * r.km <= ALREDEDOR_KM[clave]


def _de_una(s: Serie, i: int, celdas: np.ndarray) -> Iterator[tuple[tuple[str, int], Casos]]:
    r, cuadros = rj.REJILLAS[s.clave], _cuadros(s, i)
    movida, quieta = pr.arrastra(s.clave, cuadros), pr.arrastra(s.clave, cuadros, quieta=True)
    for n, (a, b) in pr.VENTANAS.items():
        vio = paso(s, s.horas[i] + a * MINUTO, s.horas[i] + b * MINUTO)
        if vio is None:
            continue
        nose = pr.cerca(np.isnan(vio).astype(np.float32), r.cerca, r.km) > 0
        toma = celdas[(pr.se_sabe(movida, n) & ~nose).ravel()[celdas]]
        ciudad = _junto_a_la_ciudad(s.clave).ravel()[toma]
        maximo, dia = pr.cerca(np.nan_to_num(vio), r.cerca, r.km).ravel()[toma], np.full(toma.size, _dia(s.horas[i]))
        for nombre, umbral in pr.UMBRALES.items():
            x, q = (pr.rasgos(y, n, umbral).reshape(-1, len(pr.RASGOS))[toma].astype(np.float32) for y in (movida, quieta))
            yield (nombre, n), Casos(dia, ciudad, x, q, maximo >= umbral)


def celdas_de(clave: str, salto: int = SALTO) -> np.ndarray:
    """Las que se examinan: una de cada tantas de las que el radar alcanza a ver, y siempre la de la ciudad. Lo dice el relieve y no las imágenes: si se
    miraran solo las celdas donde alguna vez llovió, lo que se anunció y nunca llegó no se contaría."""
    r = rj.REJILLAS[clave]
    toma = np.zeros((r.filas, r.columnas), bool)
    toma[1::salto, 1::salto] = True
    toma[r.celda(*r.ciudad[1:])] = True
    return np.flatnonzero(toma & rj.alcanza(clave))


def une(partes: Iterable[tuple[tuple[str, int], Casos]]) -> dict[tuple[str, int], Casos]:
    juntas: dict[tuple[str, int], list[Casos]] = {}
    for clave, c in partes:
        juntas.setdefault(clave, []).append(c)
    return {clave: Casos(*(np.concatenate(x) for x in zip(*p))) for clave, p in sorted(juntas.items())}


def casos(s: Serie, salto: int = SALTO, cada: timedelta = 30 * MINUTO) -> dict[tuple[str, int], Casos]:
    """Por intensidad y ventana."""
    celdas = celdas_de(s.clave, salto)
    return une(x for i in emisiones(s, cada) for x in _de_una(s, i, celdas))


# --- El ajuste y la nota --------------------------------------------------------------------------------------------

def _pesa_dia(dia: np.ndarray) -> np.ndarray:
    """Un día vale como ``PESO_DIA`` casos por más celdas que tenga."""
    _, i, n = np.unique(dia, return_inverse=True, return_counts=True)
    return recalibra.PESO_DIA / n[i]


def ajusta(dia: np.ndarray, x: np.ndarray, si: np.ndarray, parte: Optional[np.ndarray] = None, aparta: float = APARTA) -> np.ndarray:
    """Los pesos, tirando hacia los de partida. Sin ellos, casi libres."""
    y = np.column_stack([np.ones(si.size), x])
    centro = np.zeros(y.shape[1]) if parte is None else np.asarray(parte, float)
    return re_._acerca(y, si.astype(float), _pesa_dia(dia), centro, np.full(y.shape[1], 10.0 if parte is None else aparta))


def _grupos(dia: np.ndarray) -> np.ndarray:
    dias, i = np.unique(dia, return_inverse=True)
    return recalibra.bloques([date.fromordinal(int(d)) for d in dias])[i]


def frecuencia(c: Casos) -> np.ndarray:
    """La vara más baja: decir siempre lo que pasó en promedio en los otros grupos de días."""
    grupo = _grupos(c.dia)
    return np.array([c.si[grupo != g].mean() if (grupo != g).any() else np.nan for g in range(grupo.max() + 1)])[grupo]


def sin_verlo(c: Casos, x: np.ndarray, parte: Optional[np.ndarray]) -> np.ndarray:
    """La probabilidad de cada caso con pesos de los otros grupos de días."""
    grupo, p = _grupos(c.dia), np.full(c.si.size, np.nan)
    for g in np.unique(grupo):
        prueba = grupo == g
        w = parte if prueba.all() else ajusta(c.dia[~prueba], x[~prueba], c.si[~prueba], parte)
        p[prueba] = pr.probabilidad(x[prueba], list(w)) if w is not None else np.nan
    return p


def _tabla(p: np.ndarray, si: np.ndarray) -> list[list]:
    """De cada tramo de probabilidad: lo que dijo, lo que pasó y cuántos casos."""
    sale = []
    for a, b in ((0, .1), (.1, .3), (.3, .5), (.5, .7), (.7, 1.01)):
        e = (p >= a) & (p < b)
        if e.any():
            sale.append([round(100 * float(p[e].mean())), round(100 * float(si[e].mean())), int(e.sum())])
    return sale


def modelos(c: Casos) -> dict[str, np.ndarray]:
    return {"mezcla": pr.mezcla(c.movida, c.quieta), "movida": c.movida, "quieta": c.quieta}


def _marcas(p: np.ndarray, si: np.ndarray) -> dict:
    """Qué pasa cuando dice 50 % o más, y qué parte de lo que llovió había marcado así."""
    avisa = p >= 0.5
    sale = {"marcasDe50": int(avisa.sum()), "vistasPct": round(100 * float(avisa[si].mean()), 1), "tabla": _tabla(p, si)}
    return sale | ({"dijoPct": round(100 * float(p[avisa].mean()), 1), "acertadasPct": round(100 * float(si[avisa].mean()), 1)} if avisa.any() else {})


def _contra_las_varas(c: Casos, p: dict[str, np.ndarray]) -> dict:
    if len(np.unique(_grupos(c.dia))) < 2:
        return {}
    varas = {"sobreQuieta": ("mezcla", p["quieta"]), "sobreFrecuencia": ("mezcla", frecuencia(c)), "soloMover": ("movida", p["quieta"])}
    return {nombre: [*re_._mejora(c.dia, c.si.astype(float), vara, p[cual])] for nombre, (cual, vara) in varas.items()}


def _cuantos(c: Casos) -> dict:
    return {"casos": int(c.si.size), "llovio": int(c.si.sum()), "dias": int(np.unique(c.dia).size), "diasConLluvia": int(np.unique(c.dia[c.si]).size),
            "bloques": int(np.unique(_grupos(c.dia)).size) if c.si.size else 0}


def _nota(c: Casos, p: dict[str, np.ndarray]) -> dict:
    return _cuantos(c) | (_marcas(p["mezcla"], c.si) | _contra_las_varas(c, p) if c.si.any() else {})


def puntua(c: Casos, partida: Optional[dict]) -> dict:
    """La nota de una ventana, en todo el alcance y (``ciudad``) solo cerca de la ciudad. ``partida``: los pesos del ensayo con satélite, por modelo."""
    if not c.si.any():
        return _cuantos(c)
    parte = {k: partida and np.array(partida[k]) for k in ("mezcla", "movida", "quieta")}
    p = {k: sin_verlo(c, x, parte[k]) for k, x in modelos(c).items()}
    if np.isnan(p["mezcla"]).any():
        return _cuantos(c)
    cerca = _nota(Casos(*(x[c.ciudad] for x in c)), {k: x[c.ciudad] for k, x in p.items()})
    return _nota(c, p) | {"ciudad": cerca, "pesos": {k: [round(float(w), 4) for w in ajusta(c.dia, x, c.si, parte[k])] for k, x in modelos(c).items()}}


def _da_porcentaje(v: dict) -> bool:
    """El porcentaje que se publica es el de la ciudad: tiene que cumplir ahí y no solo en promedio, que lo mandan los cerros."""
    return _cumple(v) and _cumple(v.get("ciudad", {}))


def _cumple(v: dict) -> bool:
    if v.get("diasConLluvia", 0) < MINIMO_DIAS or "sobreQuieta" not in v or "dijoPct" not in v:
        return False
    return v["sobreFrecuencia"][1][0] > 0 and v["sobreQuieta"][1][0] > -PEOR and abs(v["dijoPct"] - v["acertadasPct"]) <= CUMPLE


def habla(ventanas: dict[int, dict]) -> int:
    """Hasta qué ventana se da un porcentaje: la última de las seguidas que cumplen. 0: ninguna."""
    hasta = 0
    for n in pr.VENTANAS:
        if not _da_porcentaje(ventanas.get(n, {})):
            break
        hasta = n
    return hasta


# --- Las llegadas: lo que la página dice con palabras ---------------------------------------------------------------

def capitales_del_radar(clave: str) -> dict[str, tuple[int, int]]:
    """El ubigeo y la celda de cada capital de distrito que el radar alcanza a ver, haya llovido ahí alguna vez o no."""
    from enso.tormentas.documento import capitales

    r = rj.REJILLAS[clave]
    return {ubigeo: celda for ubigeo, _, lat, lon in capitales() if (celda := r.celda(lat, lon)) and rj.alcanza(clave)[celda]}


def _lugares(s: Serie) -> list[tuple[int, int]]:
    return list(capitales_del_radar(s.clave).values())


def donde_no_llovia(s: Serie, i: int, a: pr.Arrastre, umbral: float) -> list[tuple[int, int, int]]:
    """De una emisión, por cada capital donde no llovía: cuál es, en cuántos minutos dijo que llegaba y en cuántos llegó (−1: nunca)."""
    vio = _primera(s, i, umbral)
    dijo = ((n, lugar, pr.llegada(a, lugar, umbral)) for n, lugar in enumerate(_lugares(s) if vio is not None else []))
    return [(n, ll.minutos if ll else -1, int(vio[lugar])) for n, lugar, ll in dijo if ll is None or ll.minutos > 0]


def _primera(s: Serie, i: int, umbral: float) -> Optional[np.ndarray]:
    """Minutos hasta que llovió cerca de cada celda; −1: no llovió en ``HASTA`` minutos. ``None``: no se sabe."""
    r, j = rj.REJILLAS[s.clave], bisect_right(s.horas, s.horas[i] + pr.HASTA * MINUTO)
    if j >= len(s.horas) or not _sin_huecos(s, i, j):
        return None
    sale = np.full((r.filas, r.columnas), -1)
    for k in range(j - 1, i, -1):
        sale[pr.cerca(np.nan_to_num(s.lluvia[k]), r.cerca, r.km) >= umbral] = int((s.horas[k] - s.horas[i]) / MINUTO)
    return sale


def anunciadas(s: Serie, i: int, a: pr.Arrastre, umbral: float) -> list[tuple[int, int, int]]:
    """Lo mismo, con el día en vez del lugar."""
    return [(_dia(s.horas[i]), dijo, llego) for _, dijo, llego in donde_no_llovia(s, i, a, umbral)]


def llegadas(s: Serie, umbral: float) -> dict:
    """Donde no llovía: cuántas veces dijo que llegaba y llegó, por cuántos minutos se equivocó, y cuántas llegadas había dicho."""
    filas = [f for i in emisiones(s) for f in anunciadas(s, i, pr.arrastra(s.clave, _cuadros(s, i)), umbral)]
    return cuenta_llegadas(np.array(filas, int).reshape(-1, 3), pr.DEMORA_MIN[s.clave])


def cuenta_llegadas(t: np.ndarray, demora: int) -> dict:
    """``t``: día, minutos que dijo y minutos en que pasó (−1: nunca). Una llegada a menos de ``demora`` minutos ya no se podía avisar y no entra; una
    anunciada y que no pasó cuenta siempre, también la que se dijo para enseguida."""
    t = t[(t[:, 2] < 0) | (t[:, 2] >= demora)]
    dijo, paso_ = t[:, 1] > 0, t[:, 2] >= 0
    las_dos = dijo & paso_
    error = np.abs(t[las_dos, 1] - t[las_dos, 2])
    ratos = [pr.Llegada(int(m), 0).entre for m in t[las_dos, 1]]
    return {"lugaresYHoras": len(t), "dias": int(np.unique(t[:, 0]).size), "diasConLlegadas": int(np.unique(t[paso_, 0]).size), "dijo": int(dijo.sum()), "dijoYLlego": int(las_dos.sum()),
            "llegaron": int(paso_.sum()), "minutosDeError": [int(q) for q in np.quantile(error, (0.5, 0.8))] if error.size else None,
            "enElRato": int(sum(a <= m <= b for (a, b), m in zip(ratos, t[las_dos, 2])))}


# --- Las órdenes ----------------------------------------------------------------------------------------------------

def en_el_satelite(clave: str) -> tuple[np.ndarray, np.ndarray]:
    """En qué celda del satélite cae cada una del radar."""
    from enso.tormentas import malla

    r = rj.REJILLAS[clave]
    lat, lon = r.punto(np.arange(r.filas), np.arange(r.columnas))
    return np.ix_(np.floor((malla.NORTE - lat) / malla.PASO).astype(int), np.floor((lon - malla.OESTE) / malla.PASO).astype(int))


def _del_satelite(cosas: tuple[Path, str]) -> Serie:
    """Un día de lluvia del satélite puesto en las celdas de un radar, como si la hubiera visto él."""
    from tools import tormentas_ajuste as ta

    ruta, clave = cosas
    horas = ta.horas_del_dia(date.fromisoformat(ruta.stem))
    with np.load(ruta, allow_pickle=False) as z:
        todo = z["imagenes"].astype(np.float32) / 10
    hay = (todo >= 0).any((1, 2))  # una imagen que no está no es una imagen seca
    todo, horas = todo[hay], [h for h, x in zip(horas, hay) if x]
    donde, s = en_el_satelite(clave), rj.SITIOS[clave]
    usa = (rj.lejania(clave) <= s.km[1]) & (rj.lejania(clave) >= s.km[0])
    vista = np.where(rj.tapado(clave), 0, 1)  # como la vería ese radar: detrás de un cerro no marca nada
    lluvia = [np.where(usa & (x[donde] >= 0), x[donde] * vista, np.nan).astype(np.float32) for x in todo]
    return Serie(clave, horas, lluvia, [bool(np.nanmax(x, initial=0) < 1) for x in lluvia])


def _casos_del_satelite(cosas: tuple[Path, str]) -> dict[tuple[str, int], Casos]:
    cv2.setNumThreads(1)
    serie = _del_satelite(cosas)
    return casos(serie, SALTO_SATELITE, CADA_ENSAYO) if serie.horas else {}


def previo(cache: Path, salida: Path, claves: list[str], procesos: int) -> None:
    from tools import tormentas_ajuste as ta

    rutas, sale = [r for r in sorted(cache.glob("20??-??-??.npz")) if date.fromisoformat(r.stem) < ta.CORTE], {}
    with ProcessPoolExecutor(procesos) as grupo:
        for clave in claves:
            juntos = une(x for d in grupo.map(_casos_del_satelite, [(r, clave) for r in rutas]) for x in d.items())
            for (nombre, n), c in juntos.items():
                nota = sale.setdefault(clave, {}).setdefault(nombre, {})[str(n)] = puntua(c, None)
                print(clave, nombre, n, json.dumps({k: v for k, v in nota.items() if k != "pesos"}), flush=True)
    salida.write_text(json.dumps(sale), encoding="utf-8")


def _partida(ruta: Path, clave: str, nombre: str) -> dict[str, dict]:
    return {n: v["pesos"] for n, v in json.loads(ruta.read_text(encoding="utf-8")).get(clave, {}).get(nombre, {}).items() if "pesos" in v}


def dias_hasta(ultimo: Optional[date], dias: int) -> list[date]:
    ultimo = ultimo or datetime.now(timezone.utc).date()
    return [ultimo - timedelta(days=d) for d in range(dias, -1, -1)]


def juzga(s: Serie, previos: Path = PESOS) -> dict:
    sale = {"parteDelSatelite": all(_partida(previos, s.clave, u) for u in pr.UMBRALES), "radar": s.clave, "imagenes": len(s.horas), "desde": s.horas[0].isoformat(), "hasta": s.horas[-1].isoformat(),
            "secas": sum(s.seca), "detrasDelCerro": detras_del_cerro(s.clave, s.marca)}
    todos = casos(s)
    for nombre, umbral in pr.UMBRALES.items():
        partida = _partida(previos, s.clave, nombre)
        ventanas = {n: puntua(c, partida.get(str(n))) for (cual, n), c in todos.items() if cual == nombre}
        sale[nombre] = {"hablaHasta": habla(ventanas), "ventanas": ventanas, "llegadas": llegadas(s, umbral)}
    return sale


def main(argv: Optional[list[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("orden", choices=("previo", "juzga"))
    ap.add_argument("--cache", type=Path)
    ap.add_argument("--salida", type=Path, default=Path("previo.json"))
    ap.add_argument("--previo", type=Path, default=PESOS)
    ap.add_argument("--archivo", type=Path)
    ap.add_argument("--radar", choices=tuple(rj.REJILLAS), default="PIU")
    ap.add_argument("--dias", type=int, default=31)
    ap.add_argument("--hasta", type=date.fromisoformat, default=None)
    ap.add_argument("--procesos", type=int, default=3)
    a = ap.parse_args(argv)
    if a.orden == "previo":
        previo(a.cache, a.salida, [a.radar], a.procesos)
        return 0
    serie, malas = lee(a.archivo, a.radar, dias_hasta(a.hasta, a.dias), a.procesos)
    print(json.dumps({"ilegibles": malas, **juzga(sin_sueltos(serie), a.previo)}, ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
