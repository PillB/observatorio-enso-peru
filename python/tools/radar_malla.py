"""La lluvia de las imágenes de radar del SENAMHI, en las mismas celdas de 4,4 km que el cálculo de tormentas.

La imagen es un mapa con los grados del mismo largo en las dos direcciones, centrado en el radar, así que basta saber en qué punto
está el radar y cuántos puntos tiene un grado. Los dos números se midieron sobre los rótulos del mapa el 25 de diciembre de 2026, a
ojo y con error de un punto o dos (1 km). ``corrimiento`` los comprueba contra el satélite."""
from __future__ import annotations

from datetime import datetime
from functools import lru_cache
from typing import Iterable, NamedTuple, Optional

import numpy as np

from enso.tormentas import malla
from tools import radar_dibujo as dibujo, radar_plan as plan


class Sitio(NamedTuple):
    lat: float
    lon: float
    columna: int  # del mapa, contando desde la izquierda de la imagen
    fila: int  # de la imagen entera, con su título
    por_grado: float
    km: tuple[int, int]  # entre qué distancias se usa: encima del radar no ve, y lejos el haz pasa por arriba de la lluvia


SITIOS = {"PIU": Sitio(-5.1671, -80.6892, 564, 679, 214, (10, 200)), "ICA": Sitio(-14.0490, -75.7514, 579, 679, 214, (10, 200)),
          "LIM": Sitio(-11.9639, -76.5425, 572, 688, 890, (3, 60))}
KM_GRADO = 111.2
#: mm/h de cada casilla: el medio de sus dos bordes. Lima da la fuerza del eco; se pasa con Z = 200 R^1,6 (Marshall y Palmer, 1948).
_BORDES = np.array([*dibujo.MM_H.valores, 100.0])
MM_H = np.concatenate([[0], (_BORDES[1:] + _BORDES[:-1]) / 2])
_DBZ = np.array([*dibujo.DBZ.valores, 70.0])
DE_DBZ = np.concatenate([[0], (10 ** ((_DBZ[1:] + _DBZ[:-1]) / 20) / 200) ** (1 / 1.6)])


def lejania(clave: str) -> np.ndarray:
    """Kilómetros del radar a cada celda."""
    s = SITIOS[clave]
    norte, este = malla.latitudes() - s.lat, (malla.longitudes() - s.lon) * np.cos(np.radians(s.lat))
    return KM_GRADO * np.hypot(norte[:, None], este[None, :])


@lru_cache(maxsize=None)
def _donde_cae(clave: str) -> tuple[np.ndarray, np.ndarray]:
    """En qué celda (número de fila por columnas) cae cada punto del mapa, y cuántos puntos tiene cada celda."""
    s, ancho = SITIOS[clave], plan.RADARES[clave].ancho_mapa
    filas = np.arange(*dibujo.PANEL)
    lat, lon = s.lat - (filas - s.fila) / s.por_grado, s.lon + (np.arange(ancho) - s.columna) / s.por_grado
    f, c = np.floor((malla.NORTE - lat) / malla.PASO), np.floor((lon - malla.OESTE) / malla.PASO)
    celda = (f[:, None] * malla.COLUMNAS + c[None, :]).astype(np.int64).ravel()
    return celda, np.bincount(celda, minlength=malla.FILAS * malla.COLUMNAS)


def a_malla(clave: str, casillas: bytes, fijos: Optional[np.ndarray] = None) -> np.ndarray:
    """mm/h de cada celda, y NaN donde el radar no se usa. ``fijos``: los puntos que son cerros y no lluvia; su celda se promedia
    con los demás. Lo que tapan los rótulos cuenta como seco: es menos lluvia de la que hay, nunca más."""
    celda, puntos = _donde_cae(clave)
    lluvia = (DE_DBZ if clave == "LIM" else MM_H)[np.frombuffer(casillas, np.uint8)]
    if fijos is not None and fijos.any():
        lluvia, puntos = np.where(fijos, 0, lluvia), puntos - np.bincount(celda[fijos], minlength=puntos.size)
    suma = np.bincount(celda, weights=lluvia, minlength=puntos.size)
    cerca, lejos = SITIOS[clave].km
    km = lejania(clave)
    dentro = (km >= cerca) & (km <= lejos) & (puntos.reshape(km.shape) > 0)
    return np.where(dentro, (suma / np.maximum(puntos, 1)).reshape(km.shape), np.nan).astype(np.float32)


class Puntos:
    """Cuán seguido marca lluvia cada punto en muchas imágenes. Un cerro marca siempre; donde el haz no llega, nunca."""

    def __init__(self) -> None:
        self.veces: Optional[np.ndarray] = None
        self.alguna: Optional[np.ndarray] = None
        self.imagenes = 0

    def suma(self, casillas: bytes, desde: int) -> None:
        c = np.frombuffer(casillas, np.uint8)
        if self.veces is None:
            self.veces, self.alguna = np.zeros(c.size, np.int32), np.zeros(c.size, bool)
        self.veces += c >= desde
        self.alguna |= c > 0
        self.imagenes += 1

    def fijos(self, parte: float) -> np.ndarray:
        """Los que marcan en más de esa parte de las imágenes."""
        return self.veces > parte * self.imagenes


def se_ve(clave: str, alguna: np.ndarray, parte: float) -> np.ndarray:
    """Las celdas donde el radar marcó algo alguna vez en al menos esa parte de sus puntos. En las demás el haz choca con un cerro o la
    señal no llega, y «no llueve» no quiere decir nada."""
    celda, puntos = _donde_cae(clave)
    vistos = np.bincount(celda[alguna], minlength=puntos.size)
    return (vistos >= parte * np.maximum(puntos, 1)).reshape(malla.FILAS, malla.COLUMNAS)


def corrimiento(pares: Iterable[tuple[np.ndarray, np.ndarray]], hasta: int = 5) -> tuple[int, int, float]:
    """Cuántas celdas hay que correr el radar (al sur, al este) para que se parezca más al satélite, y la correlación que da. Compara
    ``log(1 + mm/h)`` en las celdas donde los dos tienen dato."""
    sumas = np.zeros((2 * hasta + 1, 2 * hasta + 1, 6))
    for radar, satelite in pares:
        if not (np.nanmax(radar) >= 1 and np.nanmax(satelite) >= 1):
            continue  # sin lluvia en los dos no hay nada que comparar
        y = np.log1p(satelite)
        for i in range(-hasta, hasta + 1):
            for j in range(-hasta, hasta + 1):
                x = np.log1p(np.roll(radar, (i, j), (0, 1)))
                ok = np.isfinite(x) & np.isfinite(y)
                a, b = x[ok], y[ok]
                sumas[i + hasta, j + hasta] += (a.size, a.sum(), b.sum(), a @ a, b @ b, a @ b)
    n, a, b, aa, bb, ab = np.moveaxis(sumas, -1, 0)
    n = np.maximum(n, 1)
    r = (ab / n - a * b / n**2) / np.sqrt(np.maximum((aa / n - (a / n) ** 2) * (bb / n - (b / n) ** 2), 1e-12))
    i, j = np.unravel_index(int(r.argmax()), r.shape)
    return int(i) - hasta, int(j) - hasta, round(float(r[i, j]), 3)


def horas_en_punto(horas: Iterable[datetime]) -> list[datetime]:
    """La primera de cada hora: para saber qué es fijo, las muchas imágenes de una tormenta no pueden pesar más que las de un día seco."""
    primeras: dict[datetime, datetime] = {}
    for h in sorted(horas):
        primeras.setdefault(h.replace(minute=0), h)
    return list(primeras.values())
