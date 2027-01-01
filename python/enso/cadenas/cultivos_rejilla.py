"""De una rejilla diaria a una serie semanal por provincia, pesada por las hectáreas que cada distrito siembra.

Una semana con un solo día sin dato no sale: un hueco nunca se lee como «no llovió».
"""

from __future__ import annotations

import csv
import gzip
from collections import defaultdict
from pathlib import Path
from typing import Iterable, Mapping, NamedTuple, Optional

import numpy as np

DIA = np.timedelta64(1, "D")
#: Una celda con dato a más de esto (en grados, unos 22 km) de la capital del distrito ya no es su lluvia.
LEJOS = 0.2
CABECERA = ("serie", "lugar", "fecha", "valor", "publicado")


class Distrito(NamedTuple):
    ubigeo: str
    lat: float
    lon: float


def lunes(dias: np.ndarray) -> np.ndarray:
    """El 1-1-1970 fue jueves."""
    dias = dias.astype("datetime64[D]")
    return dias - ((dias.astype("int64") + 3) % 7) * DIA


def tramos(dias: np.ndarray, x: np.ndarray, *, media: bool) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Lunes, cuántos días hay y suma (o media) de esos días. Una semana con seis días sale, y dice seis."""
    semanas, desde, cuantos = np.unique(lunes(dias), return_index=True, return_counts=True)
    total = np.add.reduceat(x, desde, axis=0)
    return semanas, cuantos, (total.T / cuantos).T if media else total


def por_semana(dias: np.ndarray, x: np.ndarray, *, media: bool) -> tuple[np.ndarray, np.ndarray]:
    """Lunes y suma (o media) de cada semana con sus siete días. Un NaN de un día deja sin dato su semana."""
    if (np.diff(dias.astype("datetime64[D]").astype("int64")) != 1).any():
        raise ValueError("los días no son seguidos")
    semanas, cuantos, valores = tramos(dias, x, media=media)
    return semanas[cuantos == 7], valores[cuantos == 7]


def celda(lat: np.ndarray, lon: np.ndarray, vale: np.ndarray, d: Distrito, lejos: float = LEJOS) -> Optional[tuple[int, int]]:
    """La celda con dato más cercana. Un grado de longitud mide menos cuanto más lejos del ecuador."""
    lejania = np.hypot(lat[:, None] - d.lat, (lon[None, :] - d.lon) * np.cos(np.radians(d.lat)))
    lejania = np.where(vale, lejania, np.inf)
    i, j = np.unravel_index(int(np.argmin(lejania)), lejania.shape)
    return (int(i), int(j)) if lejania[i, j] < lejos else None


def por_provincia(x: np.ndarray, distritos: list[Distrito], hectareas: Mapping[str, float], *, iguales: bool = False) -> dict[str, np.ndarray]:
    """``x`` trae una columna por distrito. Una provincia sin hectáreas no sale, salvo que se pidan pesos ``iguales`` para ella."""
    de = defaultdict(list)
    for k, d in enumerate(distritos):
        de[d.ubigeo[:4]].append(k)
    salen = {}
    for provincia, columnas in sorted(de.items()):
        peso = np.array([hectareas.get(distritos[k].ubigeo, 0.0) for k in columnas])
        if not peso.sum() and iguales:
            peso = np.ones(len(columnas))
        if peso.sum():
            salen[provincia] = x[:, columnas] @ (peso / peso.sum())
    return salen


def escribe(ruta: Path, filas: Iterable[tuple[str, str, np.ndarray, np.ndarray, np.ndarray]]) -> int:
    """Cada elemento: serie, lugar, lunes, valores y el primer día en que se pudo conocer cada valor. Lo que falta no se escribe."""
    n = 0
    with gzip.open(ruta, "wt", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(CABECERA)
        for serie, lugar, fechas, valores, publicado in filas:
            hay = np.isfinite(valores)
            w.writerows((serie, lugar, d, f"{v:.1f}", p) for d, v, p in zip(fechas[hay], valores[hay], publicado[hay]))
            n += int(hay.sum())
    return n
