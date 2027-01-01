"""Desde cuánta lluvia en una semana son probables los deslizamientos, por región del Perú.

Sale de Millán-Arancibia y Lavado-Casimiro (SENAMHI, 2023, https://nhess.copernicus.org/articles/23/1191/2023/, tablas 1 y 2, «entire event»):
377 deslizamientos. El estudio da dos lecturas: la lluvia total de una racha (``E``) y una curva de intensidad por duración (``a·D^b``, mm por día).
El rango va de la menor a la mayor de las dos. Es la distancia entre dos métodos, no un intervalo de confianza.

No es un umbral de cosecha ni de carga de camiones: no se encontró ninguno publicado.
"""

from __future__ import annotations

import heapq
from typing import Mapping, NamedTuple

import numpy as np

#: región: (E en mm, a, b)
ESTUDIO = {
    "Pacific 1": (21.16, 11.55, -0.44), "Pacific 2": (4.23, 2.10, 0.0),
    "Andes 1": (16.15, 7.34, -0.10), "Andes 2": (23.92, 14.28, -0.53), "Andes 3": (25.35, 10.84, -0.25),
    "Andes 4": (38.85, 25.69, -0.81), "Andes 5": (25.52, 16.68, -0.77), "Andes 6": (24.32, 16.93, -0.81),
    "Amazon 1": (37.20, 14.25, -0.05), "Amazon 2": (92.77, 42.06, -0.54), "Amazon 3": (53.99, 36.74, -0.45),
}


class Umbral(NamedTuple):
    bajo: float
    medio: float
    alto: float


def umbral(total: float, a: float, b: float, dias: int = 7) -> Umbral:
    curva = a * dias**b * dias
    return Umbral(min(total, curva), (total + curva) / 2, max(total, curva))


def region_de(hectareas: Mapping[str, float]) -> tuple[str, float]:
    """La región con más hectáreas de una provincia y qué parte de ellas tiene."""
    region = max(hectareas, key=hectareas.__getitem__)
    return region, hectareas[region] / sum(hectareas.values())


def _vecinos(i: int, ancho: int, total: int) -> list[int]:
    lados = [i - ancho, i + ancho]
    if i % ancho:
        lados.append(i - 1)
    if i % ancho < ancho - 1:
        lados.append(i + 1)
    return [j for j in lados if 0 <= j < total]


def inunda(altura: np.ndarray, semillas: np.ndarray) -> np.ndarray:
    """Reparte el mapa entre las semillas (enteros; 0 es «sin región»). El píxel más bajo se moja primero: un muro se cruza solo cuando no queda otro camino.

    Así se calcan las regiones, que el estudio publica solo como figura: los bordes negros son el muro.
    """
    ancho, de, alto = altura.shape[1], semillas.copy().ravel(), altura.ravel()
    cola = [(int(alto[i]), n, int(i)) for n, i in enumerate(np.flatnonzero(de))]
    heapq.heapify(cola)
    turno = len(cola)
    while cola:
        nivel, _, i = heapq.heappop(cola)
        for j in _vecinos(i, ancho, len(de)):
            if not de[j]:
                de[j] = de[i]
                turno += 1
                heapq.heappush(cola, (max(nivel, int(alto[j])), turno, j))
    return de.reshape(altura.shape)
