"""Si lo que marca un radar es lluvia: se compara con el satélite a la misma hora y en el mismo lugar, y recién después se examina el pronóstico.

    python -m tools.radar_ecos satelite --radar LIM --desde 2026-12-25 --satelite lima.npz    # en cualquier computadora con buena conexión
    python -m tools.radar_ecos juzga    --radar LIM --archivo CARPETA --satelite lima.npz     # donde están las imágenes; solo imprime cuentas

Hizo falta porque el examen toma por cierto lo que ve el mismo radar. El 29 de diciembre de 2026 dijo que cerca de Lima había llovido en 57 de cada 100 medias
horas; el satélite, que en ninguna. Eran ecos chicos. El satélite tampoco es la verdad (no ve la lluvia de nubes bajas), pero se equivoca de otra manera.

La regla se escribió antes de pasar las imágenes por esta cuenta. En Lima cuenta como lluvia el eco más chico de ``MINIMOS`` con el que el radar marca lluvia
cerca de la ciudad en menos de ``FALSA`` de los casos en que el satélite no ve nada alrededor. Si con ninguno se cumple, no hay examen: ese radar no puede decir que
llueve. En Piura e Ica, donde una celda ya mide lo mínimo, la cuenta sale igual y no cambia nada sola."""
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
MINIMOS = (0.0, 1.0, 2.0, 4.0, 8.0, 16.0)  # km²
FALSA = 2.0  # %
RATO = 30 * MINUTO  # se compara lo que pasó en la media hora de después de cada emisión
HOLGURA = 20 * MINUTO  # el satélite se mira desde un poco antes y hasta un poco después: su lluvia puede ir adelantada o atrasada
ALREDEDOR_KM = 15  # y desde más lejos que el radar, porque también puede caer corrida
HUECO = 25 * MINUTO  # con más entre dos imágenes del satélite, no se sabe
TRAMO = timedelta(hours=12)  # se baja de a medio día, para no tenerlo todo en la memoria
CLASES, SIN_DATO = (0.1, pr.UMBRALES["lluvia"], pr.UMBRALES["fuerte"]), 255  # mm/h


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
        yield marca, otro[0].ravel()[celdas] & sabe, otro[1].ravel()[celdas] & sabe


def _pct(parte: int, total: int) -> Optional[float]:
    return round(100 * parte / total, 1) if total else None


def compara(s: ex.Serie, sat: Satelite) -> dict:
    """De las veces que el satélite no ve nada, en cuántas marca lluvia el radar; y de las que ve lluvia, en cuántas también la marca."""
    juntos = [np.concatenate(x) for x in zip(*_casos(s, sat))]
    sale = {}
    for nombre, donde in (("todo", True), ("ciudad", ex._junto_a_la_ciudad(s.clave).ravel()[ex.celdas_de(s.clave)])):
        cuales = np.broadcast_to(donde, ex.celdas_de(s.clave).shape)
        marca, seco, llueve = (x.reshape(-1, cuales.size)[:, cuales] for x in juntos) if juntos else (np.zeros((0, 1), bool),) * 3
        sale[nombre] = {"secos": int(seco.sum()), "marcaEnSecoPct": _pct(int((marca & seco).sum()), int(seco.sum())),
                        "conLluvia": int(llueve.sum()), "marcaConLluviaPct": _pct(int((marca & llueve).sum()), int(llueve.sum()))}
    return sale


def elige(clave: str, tabla: dict[float, dict]) -> Optional[float]:
    """El eco más chico que cuenta como lluvia, por la regla de arriba; ``None`` si con ninguno se le puede creer a ese radar."""
    fijo = rj.REJILLAS[clave].celdas_de(rj.MINIMO_KM2) == 1
    if fijo:
        return rj.MINIMO_KM2
    return next((km2 for km2, x in sorted(tabla.items()) if x["ciudad"]["secos"] and x["ciudad"]["marcaEnSecoPct"] < FALSA), None)


# --- Cómo son los ecos ----------------------------------------------------------------------------------------------

def _tamanos(s: ex.Serie) -> dict:
    """Cuántos km² miden los ecos que llegan a 1 mm/h en alguna parte, y qué parte de los sitios que marcan vuelve a marcar en la imagen siguiente."""
    km2, areas, siguen, total = rj.REJILLAS[s.clave].km ** 2, [], 0, 0
    for k, x in enumerate(s.lluvia):
        fuerte = np.nan_to_num(x) >= pr.UMBRALES["lluvia"]
        _, e, m, _ = cv2.connectedComponentsWithStats((np.nan_to_num(x) >= pr.ECO).astype(np.uint8), connectivity=8)
        areas += [float(m[n, cv2.CC_STAT_AREA] * km2) for n in np.unique(e[fuerte]) if n]
        if k + 1 < len(s.lluvia) and s.horas[k + 1] - s.horas[k] <= 7 * MINUTO:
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


def informe(s: ex.Serie, sat: Satelite, previos: Path = ex.PESOS) -> dict:
    tabla = {km2: compara(ex.sin_sueltos(s, km2), sat) for km2 in MINIMOS}
    minimo = elige(s.clave, tabla)
    sale = {"radar": s.clave, "ecos": {**_tamanos(s), **_donde(s)}, "segunElMinimo": {str(k): v for k, v in tabla.items()}, "minimoKm2": minimo}
    return sale | ({"examen": ex.juzga(ex.sin_sueltos(s, minimo), previos)} if minimo is not None else {})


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
