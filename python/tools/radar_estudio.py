"""¿El radar mejora el pronóstico de tormentas? La cuenta, con las reglas de docs/tormentas.md («Radar: cómo se va a decidir»).

Son dos pasos porque nadie tiene todo: los días de satélite están donde se ajusta el modelo, y las imágenes de radar, en la
computadora que las guarda (el SENAMHI no responde a los servidores de afuera).

    python -m tools.radar_estudio satelite --cache CARPETA --desde 2026-11-25 --salida satelite.npz   # donde se ajusta
    python -m tools.radar_estudio juzga    --satelite satelite.npz --archivo CARPETA --radar PIU       # donde están las imágenes

``satelite`` ajusta el modelo solo con lo anterior al 1 de noviembre de 2026: el publicado vio los días que aquí se prueban.
``juzga`` imprime cuentas y no muestra ni copia ninguna imagen."""
from __future__ import annotations

import argparse
import json
import sys
from bisect import bisect_right
from concurrent.futures import ProcessPoolExecutor
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Iterable, Iterator, NamedTuple, Optional

import cv2
import numpy as np

from enso.tormentas import malla, movimiento, rasgos, recalibra
from enso.tormentas.rasgos import FUERTE, VENTANAS
from tools import radar_archivo, radar_dibujo as dibujo, radar_malla as rm, radar_plan as plan

UTC = timezone.utc
#: Reglas escritas el 25 de diciembre de 2026, antes de abrir una sola imagen del mes que se estudia.
FIJO = 0.4  # un punto que marca lluvia en más de esta parte de las horas del mes es un cerro
SE_VE = 0.1  # y una celda se ve si al menos esta parte de sus puntos marcó algo alguna vez
HUECO = timedelta(minutes=65)  # entre dos imágenes: con más, no se sabe si llovió en el medio
VARA, EMPEORA, MINIMO_DIAS = 2.0, -0.5, 8
PESO_DIA, APARTA = recalibra.PESO_DIA, 1.0


# --- La mitad del satélite ------------------------------------------------------------------------------------------

def celdas_de_estudio() -> np.ndarray:
    """Una de cada dos en cada dirección, dentro del Perú y del alcance de algún radar."""
    cerca = np.any([(rm.lejania(k) >= s.km[0]) & (rm.lejania(k) <= s.km[1]) for k, s in rm.SITIOS.items()], 0)
    f, c = np.nonzero(malla.peru() & cerca)
    toma = (f % 2 == 0) & (c % 2 == 0)
    return (f[toma] * malla.COLUMNAS + c[toma]).astype(np.int32)


def _alcance() -> np.ndarray:
    return np.flatnonzero(np.any([rm.lejania(k) <= s.km[1] for k, s in rm.SITIOS.items()], 0)).astype(np.int32)


#: El logito se guarda en dieciseisavos, de −127 a 127. Este otro valor dice que esa ventana no se pudo calcular.
SIN_LOGITO = -128


def guarda_logito(logito: np.ndarray) -> np.ndarray:
    """Uno muy bajo queda en −127: es un «casi seguro que no», y tiene que contarse."""
    return np.where(np.isnan(logito), SIN_LOGITO, np.clip(np.rint(logito * 16), SIN_LOGITO + 1, 127)).astype(np.int8)


def _dia_de_satelite(cosas: tuple[Path, dict, np.ndarray, np.ndarray]) -> dict[str, np.ndarray]:
    from enso.tormentas import modelo
    from tools import tormentas_ajuste as ta

    ruta, bosques, celdas, alcance = cosas
    lluvia, ambientes = ta.abrir_dia(ruta)
    horas, sale = ta.horas_del_dia(date.fromisoformat(ruta.stem)), {"hora": [], "logito": [], "si": [], "lluvia": []}
    for k in range(ta.PRIMERA, ta.PRIMERA + 6 * ta.EMISIONES, 6):
        logito, si = np.full((len(VENTANAS), celdas.size), np.nan), np.full((len(VENTANAS), celdas.size), -1, np.int8)
        for w, maxima, sabe in ta._ventanas_de(k, horas, lluvia, ambientes):
            x = modelo.matriz({n: a.ravel()[celdas] for n, a in w.campos.items()}, modelo.COMPLETO)
            logito[w.numero - 1] = bosques[w.numero].logito(x)
            si[w.numero - 1] = np.where(sabe, rasgos.maximo_cerca(maxima >= FUERTE) > 0, -1).ravel()[celdas]
        sale["hora"].append(horas[k].isoformat())
        sale["logito"].append(guarda_logito(logito))
        sale["si"].append(si)
        sale["lluvia"].append(np.rint(np.nan_to_num(np.minimum(lluvia[k].ravel()[alcance], 25), nan=25.5) * 10).astype(np.uint8))
    return {k: np.array(v) for k, v in sale.items()}


def satelite(cache: Path, desde: date, salida: Path, procesos: int = 3) -> None:
    from enso.tormentas import arboles
    from tools import tormentas_ajuste as ta

    c = ta.Casos(0.5, cache)
    ajusta_uno, _ = ta._arboles(c, c.nombres)
    antes = np.array([d < ta.CORTE for d in c.dias])[c.dia] & c.cuenta
    bosques = {n: arboles.de_sklearn(ajusta_uno(np.flatnonzero(antes & (c.ventana == n)))) for n in VENTANAS}
    celdas, alcance = celdas_de_estudio(), _alcance()
    rutas = [r for r in sorted(cache.glob("20??-??-??.npz")) if date.fromisoformat(r.stem) >= max(desde, ta.CORTE + ta.RESPIRO)]
    with ProcessPoolExecutor(procesos) as grupo:
        dias = list(grupo.map(_dia_de_satelite, [(r, bosques, celdas, alcance) for r in rutas]))
    juntos = {k: np.concatenate([d[k] for d in dias]) for k in dias[0]}
    np.savez_compressed(salida, celdas=celdas, alcance=alcance, **juntos)
    print(f"{len(rutas)} días, {len(juntos['hora'])} emisiones, {celdas.size} celdas; {salida.stat().st_size / 1e6:.1f} MB")


# --- La mitad del radar ---------------------------------------------------------------------------------------------

def casillas(clave: str, png: bytes) -> bytes:
    """Lo mismo que ``radar_dibujo.lluvia``, veinte veces más rápido porque aquí sí hay OpenCV."""
    radar, a = plan.RADARES[clave], cv2.imdecode(np.frombuffer(png, np.uint8), cv2.IMREAD_UNCHANGED)
    if a is None or a.ndim != 3 or (a.shape[1], a.shape[0]) != radar.medidas:
        raise dibujo.Roto(f"{radar.nombre}: la imagen no mide {radar.medidas[0]}×{radar.medidas[1]}")
    rgb = cv2.cvtColor(a, cv2.COLOR_BGRA2RGB if a.shape[2] == 4 else cv2.COLOR_BGR2RGB)
    barra = dibujo.Partes(b"", b"", b"", rgb.shape[1], rgb.shape[0], 3)
    colores = [int(c, 16) for c in dibujo.colores(rgb[dibujo.BARRA].tobytes(), barra, radar.escala)]
    punto = rgb[slice(*dibujo.PANEL), :radar.ancho_mapa].astype(np.int32) @ np.array([1 << 16, 1 << 8, 1], np.int32)
    sale = np.zeros(punto.shape, np.uint8)
    for i, c in enumerate(colores, 1):
        sale[punto == c] = i
    return sale.tobytes()


def _un_dia(cosas: tuple[Path, str, str]) -> tuple[dict[datetime, bytes], int]:
    """Lo que dibujan las imágenes de un día, y cuántas no se pudieron leer."""
    raiz, clave, dia = cosas
    archivo, salen, malas = radar_archivo.Archivo(raiz), {}, 0
    try:
        for hora, png in archivo.saca(clave, dia):
            try:
                salen[hora] = casillas(clave, png)
            except dibujo.Roto:
                malas += 1
    finally:
        archivo.cierra()
    return salen, malas


class Radar(NamedTuple):
    """La lluvia de cada imagen en la malla, dónde ve el radar, y lo que hay que contar de cómo se leyó."""

    lluvia: dict[datetime, np.ndarray]
    ve: np.ndarray
    cuenta: dict[str, int]


def arma_radar(clave: str, dibujos: dict[datetime, bytes], malas: int = 0) -> Radar:
    puntos, desde = rm.Puntos(), plan.RADARES[clave].escala.desde
    for h in rm.horas_en_punto(dibujos):
        puntos.suma(dibujos[h], desde)
    fijos, ve = puntos.fijos(FIJO), rm.se_ve(clave, puntos.alguna, SE_VE)
    lluvia = {h: rm.a_malla(clave, c, fijos) for h, c in dibujos.items()}
    return Radar(lluvia, ve & np.isfinite(next(iter(lluvia.values()))), {"imagenes": len(dibujos), "ilegibles": malas, "puntosFijos": int(fijos.sum())})


def _cercana(horas: list[datetime], hora: datetime, antes: timedelta, despues: timedelta = timedelta(0)) -> Optional[datetime]:
    cerca = [h for h in horas if hora - antes <= h <= hora + despues]
    return min(cerca, key=lambda h: abs(h - hora), default=None)


def _seguidas(horas: list[datetime], desde: datetime, hasta: datetime) -> list[datetime]:
    """Las de adentro de la ventana, si no hay ningún hueco largo contando desde la última de antes hasta la primera de después; si no, ninguna."""
    todas = sorted(horas)
    i, j = bisect_right(todas, desde), bisect_right(todas, hasta)
    if not 0 < i < j < len(todas):
        return []
    tramo = np.array(todas[i - 1:j + 1])
    return todas[i:j] if np.diff(tramo).max() <= HUECO else []


def hubo(radar: Radar, desde: datetime, hasta: datetime) -> Optional[np.ndarray]:
    """Dónde el radar vio lluvia fuerte a menos de 10 km en la ventana; ``None`` si entre dos imágenes pasó más de ``HUECO``."""
    dentro = _seguidas(list(radar.lluvia), desde, hasta)
    if not dentro:
        return None
    return rasgos.maximo_cerca(np.max([np.nan_to_num(radar.lluvia[h]) for h in dentro], 0) >= FUERTE) > 0


def _recuadro(clave: str) -> tuple[slice, slice]:
    """La parte de la malla que alcanza el radar, para no comparar mapas enteros."""
    f, c = np.nonzero(rm.lejania(clave) <= rm.SITIOS[clave].km[1])
    return slice(f.min(), f.max() + 1), slice(c.min(), c.max() + 1)


def _l(x: np.ndarray, piso: float) -> np.ndarray:
    return np.log(np.maximum(x, 0) + piso)


#: Lo que se le agrega al pronóstico de hoy: la lluvia que ve el radar donde viene el aire y en la celda misma, y si crece.
DEL_RADAR = {"maximo": 0.1, "aqui_maximo": 0.1, "fuerte_25": 3e-3, "aqui_fuerte_25": 3e-3, "lluvia_50": 3e-3, "media_100": 1e-2, "cambio": None}


def _ultimas(radar: Radar, hora: datetime) -> dict[datetime, np.ndarray]:
    """Las de la última media hora, una cada 10 minutos, contando desde la más nueva hasta ``hora``. Vacío si no hay ninguna de los últimos 15."""
    horas, minuto = list(radar.lluvia), timedelta(minutes=1)
    ultima = _cercana(horas, hora, 15 * minuto)
    if ultima is None:
        return {}
    cerca = {_cercana(horas, ultima - k * minuto, 6 * minuto, min(k, 6) * minuto) for k in (30, 20, 10, 0)}
    return {h: np.nan_to_num(radar.lluvia[h]) for h in sorted(cerca - {None})}


def _movimiento(campo: dict[datetime, np.ndarray]) -> np.ndarray:
    if len(campo) < 2 or max(c.max() for c in campo.values()) < 0.1:  # sin lluvia no hay nada que seguir
        return np.zeros((malla.FILAS, malla.COLUMNAS, 2), np.float32)
    return movimiento.flujo(list(campo), list(campo.values()))


def rasgos_del_radar(radar: Radar, hora: datetime, celdas: np.ndarray) -> Optional[np.ndarray]:
    """``[ventana, celda, rasgo]`` con las imágenes hasta ``hora``, con las mismas cuentas que se hacen con el satélite."""
    campo = _ultimas(radar, hora)
    if not campo:
        return None
    base = rasgos.campos_de_lluvia(campo[max(campo)], campo[min(campo)])
    origen, sale = movimiento.origenes(_movimiento(campo), max(b for _, b in VENTANAS.values()) // movimiento.PASO_MIN), []
    for a, b in VENTANAS.values():
        pasos = (a + b) // 2 // movimiento.PASO_MIN
        campos = {k: movimiento.arrastra(c, origen[pasos - 1]) for k, c in base.items()} | {f"aqui_{k}": c for k, c in base.items()}
        valores = {k: campos[k].ravel()[celdas] for k in DEL_RADAR}
        sale.append(np.stack([v if DEL_RADAR[k] is None else _l(v, DEL_RADAR[k]) for k, v in valores.items()], 1))
    return np.stack(sale)


# --- La cuenta ------------------------------------------------------------------------------------------------------

class Casos(NamedTuple):
    """De una ventana: el día, el logito del pronóstico de hoy, lo del radar y lo que pasó según el radar y según el satélite (-1: no se sabe)."""

    dia: np.ndarray
    logito: np.ndarray
    radar: np.ndarray
    si: dict[str, np.ndarray]


def _acerca(x: np.ndarray, y: np.ndarray, peso: np.ndarray, centro: np.ndarray, aparta: np.ndarray) -> np.ndarray:
    """Regresión logística con freno: cada coeficiente tira hacia su centro, como en ``recalibra``."""
    w, freno = centro.copy(), np.diag(1 / aparta**2)
    for _ in range(40):
        p = 1 / (1 + np.exp(-np.clip(x @ w, -30, 30)))
        paso = np.linalg.solve((x * (peso * p * (1 - p))[:, None]).T @ x + freno, x.T @ (peso * (y - p)) - freno @ (w - centro))
        w = w + np.clip(paso, -0.5, 0.5)
        if np.abs(paso).max() < 1e-6:
            break
    return w


def predice(c: Casos, verdad: str, con_radar: bool) -> np.ndarray:
    """La probabilidad de cada caso, corregida con los otros bloques de días. Sin radar también se corrige: si no, el radar ganaría puntos solo
    por arreglar lo que cualquier corrección arregla. NaN donde no se sabe qué pasó."""
    y, bloque = c.si[verdad], recalibra.bloques([date.fromordinal(int(d)) for d in np.unique(c.dia)])[np.searchsorted(np.unique(c.dia), c.dia)]
    extra = c.radar if con_radar else c.radar[:, :0]
    sabe, p = y >= 0, np.full(y.size, np.nan)
    for b in np.unique(bloque):
        ajusta, prueba = sabe & (bloque != b), sabe & (bloque == b)
        media, desvio = extra[ajusta].mean(0), extra[ajusta].std(0) + 1e-6
        x = np.column_stack([np.ones(y.size), c.logito, (extra - media) / desvio])
        n = np.bincount(c.dia[ajusta] - c.dia.min())[c.dia[ajusta] - c.dia.min()]
        aparta = np.concatenate([recalibra.APARTA, np.full(extra.shape[1], APARTA)])
        w = _acerca(x[ajusta], y[ajusta].astype(float), PESO_DIA / n, np.eye(1, x.shape[1], 1)[0], aparta)
        p[prueba] = 1 / (1 + np.exp(-np.clip(x[prueba] @ w, -30, 30)))
    return p


def _mejora(dia: np.ndarray, y: np.ndarray, sin: np.ndarray, con: np.ndarray) -> tuple[float, list[float]]:
    """Cuánto baja el error (Brier) al sumar el radar, en %, y su intervalo del 90 % sorteando bloques de días."""
    dias, i = np.unique(dia, return_inverse=True)
    e_con, e_sin = (np.bincount(i, weights=(p - y) ** 2) for p in (con, sin))
    veces = recalibra.sorteo([date.fromordinal(int(d)) for d in dias], 4000)
    sorteadas = 100 * (1 - (veces @ e_con) / np.maximum(veces @ e_sin, 1e-12))
    return round(100 * (1 - e_con.sum() / e_sin.sum()), 1), [round(float(q), 1) for q in np.quantile(sorteadas, (0.05, 0.95))]


def _vistas(y: np.ndarray, p: np.ndarray) -> Optional[float]:
    """Marcando tantos lugares y horas como de verdad tuvieron lluvia fuerte, los de probabilidad más alta: qué parte acierta, en %. Es la misma
    cantidad de marcas para los dos, así que ninguno gana por marcar más."""
    n = int(y.sum())
    return round(100 * float(y[np.argsort(-p, kind="stable")[:n]].mean()), 1) if n else None


def decide(en_radar: dict, en_satelite: dict) -> str:
    """La regla, escrita antes de ver los datos."""
    gana = en_radar["mejoraPct"] >= VARA and en_radar["rango"][0] > 0
    return "suma el radar" if gana and en_satelite["mejoraPct"] >= EMPEORA else "no suma"


def puntua(c: Casos) -> dict:
    """Con pocos días de lluvia no se da ni un número: uno que parece bueno por suerte se queda en la memoria."""
    sale = {}
    for verdad, y in c.si.items():
        sabe = y >= 0
        sale[verdad] = {"casos": int(sabe.sum()), "diasConLluvia": int(np.unique(c.dia[y > 0]).size)}
        if sale["radar"]["diasConLluvia"] < MINIMO_DIAS:
            return {**sale, "decision": "no concluye"}
        sin, con = predice(c, verdad, False)[sabe], predice(c, verdad, True)[sabe]
        mejora, rango = _mejora(c.dia[sabe], y[sabe], sin, con)
        sale[verdad] |= {"frecuenciaPct": round(100 * float(y[sabe].mean()), 2), "mejoraPct": mejora, "rango": rango,
                         "vistasSinRadarPct": _vistas(y[sabe], sin), "vistasConRadarPct": _vistas(y[sabe], con)}
    return {**sale, "decision": decide(sale["radar"], sale["satelite"])}


def junta(clave: str, radar: Radar, sat: dict[str, np.ndarray]) -> tuple[list[Casos], list[tuple[np.ndarray, np.ndarray]]]:
    """Los casos de cada ventana en las celdas que ve el radar, y los pares de mapas de la misma hora para ``corrimiento``."""
    elegidas = np.flatnonzero(radar.ve.ravel()[sat["celdas"]])
    celdas, partes, pares, recuadro = sat["celdas"][elegidas], {n: [] for n in VENTANAS}, [], _recuadro(clave)
    for k, texto in enumerate(sat["hora"]):
        hora = datetime.fromisoformat(str(texto))
        x = rasgos_del_radar(radar, hora, celdas)
        if x is None:
            continue
        mapa = np.full(malla.FILAS * malla.COLUMNAS, np.nan, np.float32)
        mapa[sat["alcance"]] = np.where(sat["lluvia"][k] == 255, np.nan, sat["lluvia"][k] / 10)
        pares.append((radar.lluvia[_cercana(list(radar.lluvia), hora, timedelta(minutes=15))][recuadro], mapa.reshape(malla.FILAS, malla.COLUMNAS)[recuadro]))
        for i, n in enumerate(VENTANAS):
            vio, logito = hubo(radar, *rasgos.limites(hora, n)), sat["logito"][k, i, elegidas]
            sabe = logito != SIN_LOGITO
            en_radar = np.full(celdas.size, -1, np.int8) if vio is None else vio.ravel()[celdas].astype(np.int8)
            partes[n].append((np.full(int(sabe.sum()), hora.toordinal()), logito[sabe] / 16, x[i][sabe], en_radar[sabe], sat["si"][k, i, elegidas][sabe]))
    casos = []
    for n in VENTANAS:
        dia, logito, r, y_radar, y_sat = (np.concatenate(p) for p in zip(*partes[n]))
        casos.append(Casos(dia, logito, r, {"radar": y_radar, "satelite": y_sat}))
    return casos, pares


def juzga(clave: str, radar: Radar, sat: dict[str, np.ndarray]) -> dict:
    casos, pares = junta(clave, radar, sat)
    sur, este, parecido = rm.corrimiento(pares)
    sale = {"radar": clave, **radar.cuenta, "celdas": int(radar.ve.sum()), "corrimiento": [sur, este], "parecido": parecido}
    if max(abs(sur), abs(este)) > 2:
        return {**sale, "decision": "el mapa del radar no cae donde debe: no se juzga"}
    return {**sale, "ventanas": {str(n): puntua(c) for n, c in zip(VENTANAS, casos)}}


def lee_radar(raiz: Path, clave: str, dias: Iterable[date], procesos: int) -> Radar:
    with ProcessPoolExecutor(procesos) as grupo:
        leidos = list(grupo.map(_un_dia, [(raiz, clave, str(d)) for d in dias]))
    dibujos = {h: c for d, _ in leidos for h, c in d.items()}
    if not dibujos:
        raise SystemExit(f"no hay ninguna imagen de {plan.RADARES[clave].nombre} en esos días")
    return arma_radar(clave, dibujos, sum(m for _, m in leidos))


def _dias_de(sat: dict[str, np.ndarray]) -> list[date]:
    dias = sorted({datetime.fromisoformat(str(h)).date() for h in sat["hora"]})
    return [*dias, dias[-1] + timedelta(days=1)]  # las últimas ventanas terminan al día siguiente


def main(argv: Optional[list[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("orden", choices=("satelite", "juzga"))
    ap.add_argument("--cache", type=Path, help="la carpeta de tools.tormentas_ajuste")
    ap.add_argument("--desde", type=date.fromisoformat, default=date(2026, 11, 25))
    ap.add_argument("--salida", type=Path, default=Path("satelite.npz"))
    ap.add_argument("--satelite", type=Path, default=Path("satelite.npz"))
    ap.add_argument("--archivo", type=Path, help="la carpeta del archivo de radar")
    ap.add_argument("--radar", choices=tuple(plan.RADARES), default="PIU")
    ap.add_argument("--procesos", type=int, default=3)
    a = ap.parse_args(argv)
    if a.orden == "satelite":
        satelite(a.cache, a.desde, a.salida, a.procesos)
        return 0
    with np.load(a.satelite, allow_pickle=False) as z:
        sat = {k: z[k] for k in z.files}
    print(json.dumps(juzga(a.radar, lee_radar(a.archivo, a.radar, _dias_de(sat), a.procesos), sat), ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
