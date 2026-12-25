"""La malla del cálculo: celdas de 0,04° (unos 4,4 km) sobre el Perú con margen, y cómo cae en ella el disco del GOES-19.

El margen importa: a 25 km/h una tormenta recorre 100 km en 4 horas, así que hace falta ver la que todavía está en el
Ecuador, en la selva del Brasil o mar adentro. La fila 0 es la del norte y la columna 0 la del oeste.
"""

from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path

import numpy as np

PASO = 0.04
NORTE, OESTE = 2.0, -85.0
FILAS, COLUMNAS = 550, 450
KM = 4.4  # lado de una celda; de norte a sur del Perú el ancho va de 4,45 a 4,18 km

#: Proyección fija del GOES-Este (GOES-R PUG, vol. 5, 4.2.8): semiejes del elipsoide y altura del satélite, en metros.
RADIO_ECUADOR, RADIO_POLO = 6378137.0, 6356752.31414
ALTURA = 35786023.0
LON_SATELITE = -75.0
#: El disco de 2 km: 5424 píxeles de 56 microrradianes; el centro del primero está a este ángulo.
LADO_DISCO, ANGULO, BORDE = 5424, 5.6e-05, 0.15184399
#: El recorte del disco que contiene la malla (filas y columnas). ``celdas_del_disco`` comprueba que alcance.
RECORTE = (slice(2580, 3860), slice(2100, 3240))


def latitudes() -> np.ndarray:
    return NORTE - PASO * (np.arange(FILAS) + 0.5)


def longitudes() -> np.ndarray:
    return OESTE + PASO * (np.arange(COLUMNAS) + 0.5)


def celda(lat: float, lon: float) -> tuple[int, int] | None:
    """Fila y columna de un punto, o ``None`` si cae fuera de la malla."""
    f, c = int(np.floor((NORTE - lat) / PASO)), int(np.floor((lon - OESTE) / PASO))
    return (f, c) if 0 <= f < FILAS and 0 <= c < COLUMNAS else None


def lat_lon_del_disco(x: np.ndarray, y: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Latitud y longitud de los ángulos de barrido ``x`` (columnas) e ``y`` (filas); NaN fuera de la Tierra."""
    cruza_x, cruza_y = np.meshgrid(x, y)
    seno_x, coseno_x, seno_y, coseno_y = np.sin(cruza_x), np.cos(cruza_x), np.sin(cruza_y), np.cos(cruza_y)
    distancia, aplana = ALTURA + RADIO_ECUADOR, (RADIO_ECUADOR / RADIO_POLO) ** 2
    a = seno_x**2 + coseno_x**2 * (coseno_y**2 + aplana * seno_y**2)
    b = -2 * distancia * coseno_x * coseno_y
    dentro = b * b - 4 * a * (distancia**2 - RADIO_ECUADOR**2)
    r = (-b - np.sqrt(np.where(dentro > 0, dentro, np.nan))) / (2 * a)
    al_satelite, al_este, al_norte = r * coseno_x * coseno_y, r * seno_x, r * coseno_x * seno_y
    lat = np.degrees(np.arctan(aplana * al_norte / np.hypot(distancia - al_satelite, al_este)))
    return lat, LON_SATELITE + np.degrees(np.arctan(al_este / (distancia - al_satelite)))


@lru_cache(maxsize=1)
def celdas_del_disco() -> tuple[np.ndarray, np.ndarray]:
    """Qué píxeles del recorte caen en la malla y en qué celda (número de fila por columnas) cae cada uno."""
    filas, columnas = (np.arange(s.start, s.stop) for s in RECORTE)
    lat, lon = lat_lon_del_disco(columnas * ANGULO - BORDE, BORDE - filas * ANGULO)
    f, c = np.floor((NORTE - lat) / PASO), np.floor((lon - OESTE) / PASO)
    dentro = (f >= 0) & (f < FILAS) & (c >= 0) & (c < COLUMNAS)
    if dentro[[0, -1]].any() or dentro[:, [0, -1]].any():
        raise ValueError("el recorte del disco no contiene toda la malla")
    return dentro, (f * COLUMNAS + c)[dentro].astype(np.int64)


def a_malla(valores: np.ndarray, validos: np.ndarray) -> np.ndarray:
    """Promedio de los píxeles válidos de cada celda; NaN donde no hay ninguno. Recibe el recorte ``RECORTE``."""
    dentro, donde = celdas_del_disco()
    v, ok = valores[dentro], validos[dentro]
    n = np.bincount(donde[ok], minlength=FILAS * COLUMNAS)
    suma = np.bincount(donde[ok], weights=v[ok], minlength=FILAS * COLUMNAS)
    return np.where(n > 0, suma / np.maximum(n, 1), np.nan).astype(np.float32).reshape(FILAS, COLUMNAS)


@lru_cache(maxsize=1)
def peru() -> np.ndarray:
    """Las celdas cuyo centro cae en el Perú, según los departamentos del repositorio."""
    import cv2

    ruta = Path(__file__).resolve().parents[1] / "data" / "departamentos.geojson"
    dibujo = np.zeros((FILAS, COLUMNAS), np.uint8)
    for f in json.loads(ruta.read_text(encoding="utf-8"))["features"]:
        g = f["geometry"]
        for poligono in [g["coordinates"]] if g["type"] == "Polygon" else g["coordinates"]:
            borde = np.array(poligono[0], np.float64)
            cv2.fillPoly(dibujo, [np.rint(np.stack([(borde[:, 0] - OESTE) / PASO - 0.5,
                                                    (NORTE - borde[:, 1]) / PASO - 0.5], 1)).astype(np.int32)], 1)
    return dibujo > 0
