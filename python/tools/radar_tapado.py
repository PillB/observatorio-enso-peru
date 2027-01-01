#!/usr/bin/env python3
"""Qué celdas de cada radar quedan detrás de un cerro, y por eso «no llueve» no dice nada (docs/tormentas.md, D11).

    python -m tools.radar_tapado --cache CARPETA    # baja el relieve la primera vez y escribe enso/radar/tapado.json

El haz sale con la inclinación que dice el nombre de cada imagen del SENAMHI (``E00p5``: medio grado; en Lima ``E00p0``: horizontal) y la
tierra se curva por debajo. Una celda está tapada si algún cerro del camino corta más de la mitad del haz (Bech y otros, 2003,
https://doi.org/10.1175/1520-0426(2003)020<0845:TSOSPW>2.0.CO;2). Dónde está cada radar se midió sobre la imagen con error de 1 km, así que se prueba en
25 sitios a su alrededor, con la antena siempre a la altura del sitio medido, y queda tapada la celda que lo está en más de la mitad. No sale de las imágenes: si saliera de «aquí nunca se
marcó lluvia», un mes seco taparía la costa. ``radar_examen`` compara las dos cosas.

Relieve: Copernicus GLO-90 (https://registry.opendata.aws/copernicus-dem/)."""
from __future__ import annotations

import argparse
import base64
import json
import sys
import urllib.error
import urllib.request
import zlib
from functools import lru_cache
from pathlib import Path
from typing import Callable, Optional

import cv2
import numpy as np

from enso.nombre import UA
from enso.radar import rejilla as rj

ORIGEN = "https://copernicus-dem-90m.s3.amazonaws.com/{0}/{0}.tif"
NOMBRE = "Copernicus_DSM_COG_30_S{:02d}_00_W{:03d}_00_DEM"
INCLINA = {"PIU": 0.5, "ICA": 0.5, "LIM": 0.0}  # grados, del nombre de la imagen (radar_plan.RADARES)
ANCHO_HAZ = 1.0  # grados; el SENAMHI no lo publica, y es lo de casi todos los radares del tiempo
TORRE_M = 20.0
RADIO_KM = 6371.0 * 4 / 3  # la tierra que «ve» el haz, que se dobla un poco con el aire
CAMINO_KM = np.arange(0.1, 200.1, 0.1)
RUMBOS = np.radians(np.arange(0, 360, 0.5))
CERCA_KM = 0.5  # el edificio y el cerro donde está la antena no la tapan
CORRE_KM = (-1.0, -0.5, 0.0, 0.5, 1.0)

Altura = Callable[[np.ndarray, np.ndarray], np.ndarray]  # latitudes y longitudes → metros


def parte_tapada(altura_antena_m: float, relieve_m: np.ndarray, inclina: float, km: np.ndarray) -> np.ndarray:
    """``[rumbo, km]``: qué parte del haz, un círculo de ``ANCHO_HAZ``, cortó hasta ahí el cerro más alto del camino."""
    angulo = np.degrees(np.arctan2((relieve_m - altura_antena_m) / 1000 - km**2 / (2 * RADIO_KM), km))
    angulo[:, km < CERCA_KM] = -90
    y = np.clip((np.maximum.accumulate(angulo, 1) - inclina) / (ANCHO_HAZ / 2), -1, 1)
    return (y * np.sqrt(1 - y * y) + np.arcsin(y) + np.pi / 2) / np.pi


def _desde(clave: str, norte: float, este: float, altura: Altura) -> np.ndarray:
    """Las celdas tapadas si el radar estuviera ``norte`` y ``este`` km más allá de donde se midió."""
    s, r = rj.SITIOS[clave], rj.REJILLAS[clave]
    grados = rj.KM_GRADO, rj.KM_GRADO * np.cos(np.radians(s.lat))
    lat, lon, km = s.lat + norte / grados[0], s.lon + este / grados[1], CAMINO_KM[CAMINO_KM <= s.km[1] + 0.05]
    antena = float(altura(np.array([s.lat]), np.array([s.lon]))[0]) + TORRE_M  # el error es de lugar y no de altura: están en lo alto, no en la ladera
    tapa = parte_tapada(antena, altura(lat + np.cos(RUMBOS)[:, None] * km / grados[0], lon + np.sin(RUMBOS)[:, None] * km / grados[1]), INCLINA[clave], km)
    lats, lons = r.punto(np.arange(r.filas), np.arange(r.columnas))
    y, x = np.meshgrid((lats - lat) * grados[0], (lons - lon) * grados[1], indexing="ij")
    rumbo = np.round(np.degrees(np.arctan2(x, y)) % 360 * 2).astype(int) % RUMBOS.size
    return tapa[rumbo, np.clip((np.hypot(x, y) * 10).astype(int) - 1, 0, km.size - 1)] > 0.5


def tapado(clave: str, altura: Altura) -> np.ndarray:
    veces = np.mean([_desde(clave, n, e, altura) for n in CORRE_KM for e in CORRE_KM], 0)
    celdas = (veces > 0.5).astype(np.uint8)
    disco = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5))  # sin rendijas ni motas de una o dos celdas
    return cv2.morphologyEx(cv2.morphologyEx(celdas, cv2.MORPH_CLOSE, disco), cv2.MORPH_OPEN, disco).astype(bool) & (rj.lejania(clave) <= rj.SITIOS[clave].km[1])


def _baja(cache: Path, nombre: str) -> Optional[Path]:
    """Un cuadrado de un grado; ``None`` si es todo mar, que no está en el archivo."""
    donde, mar = cache / f"{nombre}.tif", cache / f"{nombre}.mar"
    if donde.exists() or mar.exists():
        return donde if donde.exists() else None
    try:
        with urllib.request.urlopen(urllib.request.Request(ORIGEN.format(nombre), headers={"User-Agent": UA}), timeout=60) as r:  # noqa: S310 — dirección fija
            donde.write_bytes(r.read())
        return donde
    except urllib.error.HTTPError as e:
        if e.code != 404:
            raise
        mar.touch()
        return None


def relieve(cache: Path) -> Altura:
    @lru_cache(maxsize=None)
    def cuadrado(sur: int, oeste: int) -> Optional[np.ndarray]:
        ruta = _baja(cache, NOMBRE.format(sur, oeste))
        return None if ruta is None else cv2.imread(str(ruta), cv2.IMREAD_UNCHANGED)

    def altura(lat: np.ndarray, lon: np.ndarray) -> np.ndarray:
        sur, oeste, sale = np.ceil(-lat).astype(int), np.ceil(-lon).astype(int), np.zeros(lat.shape, np.float32)
        for s, o in sorted(set(zip(sur.ravel().tolist(), oeste.ravel().tolist()))):
            z = cuadrado(s, o)
            if z is not None:
                m = (sur == s) & (oeste == o)
                sale[m] = z[np.minimum(((-lat[m] - (s - 1)) * z.shape[0]).astype(int), z.shape[0] - 1),
                            np.minimum(((lon[m] + o) * z.shape[1]).astype(int), z.shape[1] - 1)]
        return sale
    return altura


def main(argv: Optional[list[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--cache", type=Path, required=True)
    cache = ap.parse_args(argv).cache
    cache.mkdir(parents=True, exist_ok=True)
    altura, sale = relieve(cache), {}
    for clave in rj.REJILLAS:
        celdas = tapado(clave, altura)
        cubre = rj.lejania(clave) <= rj.SITIOS[clave].km[1]
        sale[clave] = base64.b64encode(zlib.compress(np.packbits(celdas).tobytes(), 9)).decode()
        print(f"{clave}: tapado {100 * celdas.sum() / cubre.sum():.0f} % del alcance")
    rj.TAPADO.write_text(json.dumps(sale, indent=1) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
