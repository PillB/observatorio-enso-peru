"""Si lo que marca un radar es lluvia: se compara con el satélite a la misma hora y en el mismo lugar, y recién después se examina el pronóstico.

    python -m tools.radar_ecos satelite --radar LIM --desde 2026-12-25 --satelite lima.npz    # en cualquier computadora con buena conexión
    python -m tools.radar_ecos juzga    --radar LIM --archivo CARPETA --satelite lima.npz     # donde están las imágenes; solo imprime cuentas

Hizo falta porque el examen toma por cierto lo que ve el mismo radar. El 29 de diciembre de 2026 dijo que cerca de Lima había llovido en 57 de cada 100 medias
horas; el satélite, que en ninguna. Eran ecos chicos. El satélite tampoco es la verdad (no ve la lluvia de nubes bajas), pero se equivoca de otra manera.

La regla, escrita antes de pasar las imágenes por cada cuenta: vale el primer filtro de ``FILTROS`` con el que el radar marca lluvia cerca de la ciudad en menos de
``FALSA`` de los casos en que el satélite no ve nada alrededor, sin dejar a ciegas más de ``CIEGO`` de lo que ese radar alcanza a ver. Si no lo cumple ninguno, no hay
examen: ese radar no puede decir que llueve. En Piura e Ica, donde el SENAMHI ya publica la lluvia filtrada, la cuenta sale igual y no cambia nada sola.

La primera vez, solo con el tamaño, no lo cumplió ninguno: con 4 km² todavía marcaba en 47 de cada 100 casos secos. De Lima el SENAMHI publica únicamente la señal sin
filtrar. Por eso ahora se prueba además sin los sitios que marcan seguido cuando no llueve (aprendidos de los otros días, nunca del que se juzga) y pidiendo que el eco
esté en varias imágenes seguidas: la lluvia dura y casi todo lo demás titila. Cada filtro también borra lluvia; cuánta, se ve pasando los mismos por Piura, donde sí llovió."""
from __future__ import annotations

import argparse
import json
import sys
from bisect import bisect_left, bisect_right
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Callable, Iterator, NamedTuple, Optional

import cv2
import numpy as np

from enso.radar import pronostico as pr, rejilla as rj
from tools import radar_examen as ex

MINUTO = timedelta(minutes=1)
MINIMOS = (0.0, 4.0, 8.0, 16.0)  # km²
IMAGENES = (1, 2, 3)  # en cuántas seguidas tiene que estar el eco, contando la que se mira
SE_MUEVE_KM = 3.0  # de una a la otra, a 36 km/h; más lejos es otro eco
SEGUIDO = (None, 0.1, 0.05, 0.02)  # un sitio que marca en más de esta parte de las imágenes secas no se usa; ``None``: se usan todos
FALSA, CIEGO = 2.0, 25.0  # %
RATO = 30 * MINUTO  # se compara lo que pasó en la media hora de después de cada emisión
HOLGURA = 20 * MINUTO  # el satélite se mira desde un poco antes y hasta un poco después: su lluvia puede ir adelantada o atrasada
ALREDEDOR_KM = 15  # y desde más lejos que el radar, porque también puede caer corrida
SEGUIDAS = 7 * MINUTO  # con más entre dos imágenes del radar, no son seguidas
HUECO = 25 * MINUTO  # con más entre dos imágenes del satélite, no se sabe
TRAMO = timedelta(hours=12)  # se baja de a medio día, para no tenerlo todo en la memoria
CLASES, SIN_DATO = (0.1, pr.UMBRALES["lluvia"], pr.UMBRALES["fuerte"]), 255  # mm/h


class Filtro(NamedTuple):
    """``km2``: el eco más chico que cuenta; ``imagenes``, de ``IMAGENES``; ``seguido``, de ``SEGUIDO``."""

    km2: float
    imagenes: int = 1
    seguido: Optional[float] = None

    def __str__(self) -> str:
        return f"{self.km2:g} km²" + (f", {self.imagenes} imágenes" if self.imagenes > 1 else "") + (f", sin lo que marca más de {100 * self.seguido:g} %" if self.seguido else "")


#: Del que menos borra al que más.
FILTROS = tuple(Filtro(k, n, p) for k in MINIMOS for n in IMAGENES for p in SEGUIDO)


class Satelite(NamedTuple):
    """De una hora a otra, en las celdas del satélite que caen en ese radar: 0 donde no ve nada, 1 desde 0,1 mm/h, 2 desde 1, 3 desde 5, y ``SIN_DATO``."""

    horas: list[datetime]
    clases: np.ndarray


# --- El satélite ----------------------------------------------------------------------------------------------------

def _de_la_noaa(desde: datetime, hasta: datetime) -> list:
    import httpx

    from enso.tablero.pro_red import pide
    from enso.tormentas import goes

    with httpx.Client(timeout=60) as cliente:
        hay = goes.disponibles(lambda u: pide(cliente, u), desde, hasta)
        return goes.bajar(lambda u: pide(cliente, u), list(hay.values()), lambda falla: print(falla, file=sys.stderr))


def _recorta(clave: str, mm: np.ndarray) -> np.ndarray:
    filas, columnas = (np.unique(x) for x in ex.en_el_satelite(clave))
    parte = mm[np.ix_(filas, columnas)]
    return np.where(np.isfinite(parte), np.digitize(np.nan_to_num(parte), CLASES), SIN_DATO).astype(np.uint8)


def abre(ruta: Path) -> Satelite:
    with np.load(ruta, allow_pickle=False) as z:
        return Satelite([datetime.fromisoformat(str(h)) for h in z["horas"]], z["clases"])


def baja(ruta: Path, clave: str, desde: datetime, hasta: datetime, trae: Callable = _de_la_noaa) -> Satelite:
    """Son unos 270 MB por día, así que se corre donde la conexión sobra. Queda un archivo de pocos kB, que se lleva a la computadora que tiene las imágenes. Si
    ya había uno, sigue desde donde quedó."""
    horas, clases = abre(ruta) if ruta.exists() else ([], None)
    clases = [] if clases is None else [clases]
    while (desde := max(desde, horas[-1] + MINUTO) if horas else desde) <= hasta:
        nuevas = trae(desde, min(desde + TRAMO, hasta))
        horas, clases = horas + [i.hora for i in nuevas], [*clases, *(_recorta(clave, i.lluvia)[None] for i in nuevas)]
        desde += TRAMO
    if not horas:
        raise SystemExit("el satélite no tiene ninguna imagen de esos días")
    aparte = ruta.with_name(f"_{ruta.name}")  # hasta que esté entero, con otro nombre
    np.savez_compressed(aparte, horas=np.array([h.isoformat() for h in horas]), clases=np.concatenate(clases))
    aparte.replace(ruta)
    return abre(ruta)


def que_vio(clave: str, sat: Satelite, desde: datetime, hasta: datetime) -> Optional[tuple[np.ndarray, np.ndarray]]:
    """Dónde el satélite no ve nada alrededor y dónde ve lluvia cerca, en ese rato. ``None`` si le faltan imágenes: un hueco no es un cielo seco."""
    a, b = desde - HOLGURA, hasta + HOLGURA
    i, j = bisect_left(sat.horas, a), bisect_right(sat.horas, b)
    bordes = [a, *sat.horas[i:j], b]
    if max(y - x for x, y in zip(bordes, bordes[1:])) > HUECO:
        return None
    r, (filas, columnas) = rj.REJILLAS[clave], (x - x.min() for x in ex.en_el_satelite(clave))
    todo = sat.clases[i:j][:, filas, columnas]
    vacio, clase = (todo == SIN_DATO).any(0), np.where(todo == SIN_DATO, 0, todo).max(0)
    seco = (pr.cerca(clase, r.cerca + ALREDEDOR_KM, r.km) < 1) & (pr.cerca(vacio, r.cerca, r.km) == 0)
    return seco, pr.cerca(clase, r.cerca, r.km) >= 2


# --- Los sitios que marcan sin lluvia -------------------------------------------------------------------------------

def _secas(s: ex.Serie, sat: Satelite) -> tuple[np.ndarray, np.ndarray]:
    """Por día y celda: en cuántas imágenes el satélite no veía nada alrededor, y en cuántas de esas marcó lluvia el radar."""
    dias = np.array([ex._dia(h) for h in s.horas])
    veces, marcas = (np.zeros((np.unique(dias).size, *s.lluvia[0].shape), np.int32) for _ in range(2))
    for h, x, d in zip(s.horas, s.lluvia, np.searchsorted(np.unique(dias), dias)):
        vio = que_vio(s.clave, sat, h, h)
        if vio is not None:
            veces[d] += vio[0]
            marcas[d] += vio[0] & (np.nan_to_num(x) >= pr.UMBRALES["lluvia"])
    return veces, marcas


def sin_seguidos(s: ex.Serie, secas: tuple[np.ndarray, np.ndarray], parte: Optional[float]) -> tuple[ex.Serie, float]:
    """Sin las celdas que marcan en más de esa parte de las imágenes secas de los otros días, ni las de al lado. Ahí ya no se sabría si llueve: qué parte de lo que
    el radar ve se queda así a ciegas (%) va aparte, porque en la cuenta esas celdas quedan como si no marcaran."""
    if parte is None:
        return s, 0.0
    veces, marcas = secas
    malas = (marcas.sum(0) - marcas) > parte * np.maximum(veces.sum(0) - veces, 1)
    malas = np.array([cv2.dilate(m.astype(np.uint8), np.ones((3, 3), np.uint8)) > 0 for m in malas])
    dias = np.array([ex._dia(h) for h in s.horas])
    cual = np.searchsorted(np.unique(dias), dias)
    return s._replace(lluvia=[np.where(malas[d], np.nan, x).astype(np.float32) for x, d in zip(s.lluvia, cual)]), round(100 * float(malas[:, rj.alcanza(s.clave)].mean()), 1)


def que_duran(s: ex.Serie, imagenes: int) -> ex.Serie:
    """Solo los ecos que ya venían, ahí o cerca, en las imágenes de justo antes. Mira para atrás y nunca para adelante, como tendría que hacerlo la página. En la primera
    imagen, o después de un hueco, no se sabe y no se borra nada. La lluvia débil se queda: no cuenta como lluvia, pero dice de qué tamaño es el eco."""
    lado, sale, van = rj.REJILLAS[s.clave].km, [], np.zeros(s.lluvia[0].shape, np.float32)
    for k, x in enumerate(s.lluvia):
        marca = np.nan_to_num(x) >= pr.UMBRALES["lluvia"]
        sigue = k > 0 and s.horas[k] - s.horas[k - 1] <= SEGUIDAS
        van = marca * np.minimum(pr.cerca(van, SE_MUEVE_KM, lado) + 1, imagenes) if sigue else marca * np.float32(imagenes)
        sale.append(np.where(marca & (van < imagenes), 0, x).astype(np.float32))
    return s._replace(lluvia=sale)


# --- La comparación -------------------------------------------------------------------------------------------------

def _casos(s: ex.Serie, sat: Satelite) -> Iterator[tuple[np.ndarray, np.ndarray, np.ndarray]]:
    """De cada emisión y en las celdas que se examinan: dónde marca lluvia el radar, dónde el satélite no ve nada y dónde ve lluvia."""
    r, celdas = rj.REJILLAS[s.clave], ex.celdas_de(s.clave)
    for i in ex.emisiones(s):
        vio, otro = ex.paso(s, s.horas[i], s.horas[i] + RATO), que_vio(s.clave, sat, s.horas[i], s.horas[i] + RATO)
        if vio is None or otro is None:
            continue
        sabe = pr.cerca(np.isnan(vio).astype(np.float32), r.cerca, r.km).ravel()[celdas] == 0
        marca = pr.cerca(np.nan_to_num(vio), r.cerca, r.km).ravel()[celdas] >= pr.UMBRALES["lluvia"]
        yield np.stack([marca & sabe, otro[0].ravel()[celdas] & sabe, otro[1].ravel()[celdas] & sabe, sabe])


def _pct(parte: int, total: int) -> Optional[float]:
    return round(100 * parte / total, 1) if total else None


def _cuenta(marca: np.ndarray, seco: np.ndarray, llueve: np.ndarray, sabe: np.ndarray) -> dict:
    duda, marcas = sabe & ~seco & ~llueve, int(marca.sum())
    return {"secos": int(seco.sum()), "marcaEnSecoPct": _pct(int((marca & seco).sum()), int(seco.sum())),
            "dudosos": int(duda.sum()), "marcaEnDudaPct": _pct(int((marca & duda).sum()), int(duda.sum())),
            "conLluvia": int(llueve.sum()), "marcaConLluviaPct": _pct(int((marca & llueve).sum()), int(llueve.sum())),
            "marcasEnSecoPct": _pct(int((marca & seco).sum()), marcas)}


def compara(s: ex.Serie, sat: Satelite) -> dict:
    """De las veces que el satélite no ve nada, en cuántas marca lluvia el radar; de las que ve algo cerca pero no lluvia ahí (``dudosos``); y de las que ve lluvia. Y al
    revés, ``marcasEnSecoPct``: de lo que marca el radar, qué parte cae donde el satélite no ve nada."""
    ciudad = ex._junto_a_la_ciudad(s.clave).ravel()[ex.celdas_de(s.clave)]
    juntos = np.array(list(_casos(s, sat)), bool).reshape(-1, 4, ciudad.size)
    return {nombre: _cuenta(*(juntos[:, k][:, donde] for k in range(4))) for nombre, donde in (("todo", np.ones_like(ciudad)), ("ciudad", ciudad))}


def _sirve(x: dict) -> bool:
    ciudad = x["ciudad"]
    return ciudad["secos"] > 0 and ciudad["marcaEnSecoPct"] < FALSA and x["aCiegasPct"] <= CIEGO


def elige(clave: str, tabla: dict[Filtro, dict]) -> Optional[Filtro]:
    """El filtro, por la regla de arriba; ``None`` si con ninguno se le puede creer a ese radar."""
    if clave != "LIM":
        return Filtro(rj.MINIMO_KM2)
    return next((f for f in FILTROS if f in tabla and _sirve(tabla[f])), None)


def ratos(s: ex.Serie) -> list[list[int]]:
    """De cada media hora: minutos desde la primera imagen, y en cuántas de cada 100 celdas de cerca de la ciudad marcó lluvia. Para ver si viene de a ratos."""
    r, cerca, sale = rj.REJILLAS[s.clave], ex._junto_a_la_ciudad(s.clave) & rj.alcanza(s.clave), []
    for i in ex.emisiones(s):
        vio = ex.paso(s, s.horas[i], s.horas[i] + RATO)
        if vio is not None:
            sale.append([int((s.horas[i] - s.horas[0]) / MINUTO), round(100 * float((pr.cerca(np.nan_to_num(vio), r.cerca, r.km)[cerca] >= pr.UMBRALES["lluvia"]).mean()))])
    return sale


# --- Cómo son los ecos ----------------------------------------------------------------------------------------------

def _tamanos(s: ex.Serie) -> dict:
    """Cuántos km² miden los ecos que llegan a 1 mm/h en alguna parte, y qué parte de los sitios que marcan vuelve a marcar en la imagen siguiente."""
    km2, areas, siguen, total = rj.REJILLAS[s.clave].km ** 2, [], 0, 0
    for k, x in enumerate(s.lluvia):
        fuerte = np.nan_to_num(x) >= pr.UMBRALES["lluvia"]
        _, e, m, _ = cv2.connectedComponentsWithStats((np.nan_to_num(x) >= pr.ECO).astype(np.uint8), connectivity=8)
        areas += [float(m[n, cv2.CC_STAT_AREA] * km2) for n in np.unique(e[fuerte]) if n]
        if k + 1 < len(s.lluvia) and s.horas[k + 1] - s.horas[k] <= SEGUIDAS:
            siguiente = cv2.dilate((np.nan_to_num(s.lluvia[k + 1]) >= pr.UMBRALES["lluvia"]).astype(np.uint8), np.ones((3, 3), np.uint8)) > 0
            siguen, total = siguen + int((fuerte & siguiente).sum()), total + int(fuerte.sum())
    return {"ecosPorImagen": round(len(areas) / max(len(s.lluvia), 1), 1), "km2": [round(float(q), 2) for q in np.quantile(areas, (0.1, 0.5, 0.9, 0.99))] if areas else None,
            "siguenPct": _pct(siguen, total)}


def _donde(s: ex.Serie) -> dict:
    """Qué parte de lo marcado sale de celdas que marcan casi nunca y cuál de las que marcan seguido; y de qué rumbo y a qué distancia."""
    veces = np.sum([np.nan_to_num(x) >= pr.UMBRALES["lluvia"] for x in s.lluvia], 0)
    total, parte, cortes = int(veces.sum()), veces / max(len(s.lluvia), 1), (0, .02, .05, .1, .2, .4, 1.01)
    lejos, rumbo = rj.lejania(s.clave) / rj.SITIOS[s.clave].km[1], ex.rumbo_de(s.clave)
    anillos = [(lejos > a) & (lejos <= b) for a, b in ((0, .4), (.4, .7), (.7, 1))]
    return {"porFrecuencia": [_pct(int(veces[(parte > a) & (parte <= b)].sum()), total) for a, b in zip(cortes, cortes[1:])],
            "porRumbo": [[_pct(int(veces[z & (rumbo == k)].sum()), total) for k in range(12)] for z in anillos]}


def _filtrada(s: ex.Serie, secas: tuple[np.ndarray, np.ndarray], f: Filtro) -> tuple[ex.Serie, float]:
    limpia, ciego = sin_seguidos(s, secas, f.seguido)
    return ex.sin_sueltos(que_duran(limpia, f.imagenes), f.km2), ciego


def informe(s: ex.Serie, sat: Satelite, previos: Path = ex.PESOS) -> dict:
    secas, tabla = _secas(s, sat), {}
    for f in FILTROS:
        limpia, ciego = _filtrada(s, secas, f)
        tabla[f] = {**compara(limpia, sat), "aCiegasPct": ciego}
        print(f"{len(tabla)} de {len(FILTROS)}: {f}", file=sys.stderr, flush=True)
    filtro = elige(s.clave, tabla)
    sale = {"radar": s.clave, "ecos": {**_tamanos(s), **_donde(s)}, "ratos": ratos(s), "segunElFiltro": {str(f): tabla[f] for f in FILTROS}, "filtro": filtro and str(filtro)}
    return sale | ({"examen": ex.juzga(_filtrada(s, secas, filtro)[0], previos)} if filtro else {})


def main(argv: Optional[list[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("orden", choices=("satelite", "juzga"))
    ap.add_argument("--satelite", type=Path, required=True)
    ap.add_argument("--radar", choices=tuple(rj.REJILLAS), default="LIM")
    ap.add_argument("--desde", type=lambda x: datetime.fromisoformat(x).replace(tzinfo=timezone.utc))
    ap.add_argument("--archivo", type=Path)
    ap.add_argument("--dias", type=int, default=31)
    ap.add_argument("--hasta", type=date.fromisoformat, default=None)
    ap.add_argument("--procesos", type=int, default=3)
    a = ap.parse_args(argv)
    if a.orden == "satelite":
        sat = baja(a.satelite, a.radar, a.desde, datetime.now(timezone.utc))
        print(f"{len(sat.horas)} imágenes, hasta las {sat.horas[-1]:%d/%m %H:%M} UTC; {a.satelite.stat().st_size / 1000:.0f} kB")
        return 0
    serie, malas = ex.lee(a.archivo, a.radar, ex.dias_hasta(a.hasta, a.dias), a.procesos)
    print(json.dumps({"ilegibles": malas, **informe(serie, abre(a.satelite))}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
