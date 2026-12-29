"""Las tormentas de la última imagen: dónde están, cuánto miden, hacia dónde van y si crecen o se debilitan.

Una tormenta es una mancha seguida de lluvia de 5 mm/h o más, de unos 100 km² o más. Se la reconoce en las imágenes
anteriores moviendo su silueta hacia atrás con el movimiento medido y buscando la mancha que más se le superpone (la idea
de TITAN y de ForTraCC). Así se distingue una tormenta que avanza de una que se apaga aquí mientras nace otra al lado.

La posición futura se da solo para la primera hora, con el radio dentro del cual estuvo el centro 9 de cada 10 veces en
los días de prueba (``modelo.json``). Más allá, una línea sobre el mapa diría más de lo que se sabe: para eso está la
probabilidad por zona.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Optional

import cv2
import numpy as np

from . import malla, movimiento
from .rasgos import FUERTE

#: Menos que esto es ruido de una sola imagen (6 celdas son unos 115 km²).
CELDAS_MINIMAS = 6
#: Fracción de la silueta que tiene que coincidir para decir que es la misma tormenta.
COINCIDENCIA = 0.3
#: Cambio de lluvia total en media hora a partir del cual «crece» o «se debilita».
CAMBIO = 0.3
#: Bajo esta velocidad la dirección es ruido: «casi quieta».
QUIETA_KMH = 5.0
RUMBOS = ("norte", "noreste", "este", "sureste", "sur", "suroeste", "oeste", "noroeste")


@dataclass
class Tormenta:
    """``centro`` pesa por la lluvia (fila, columna, en celdas). ``pasado`` va de la imagen más reciente a la más vieja."""

    centro: tuple[float, float]
    celdas: int
    maximo: float
    total: float
    velocidad: tuple[float, float]  # celdas por 10 minutos, hacia el este y hacia el sur
    pasado: list[tuple[datetime, tuple[float, float], float]] = field(default_factory=list)
    km: float = malla.KM  # el lado de una celda

    @property
    def area_km2(self) -> float:
        return self.celdas * self.km**2

    @property
    def rapidez(self) -> float:
        return float(movimiento.rapidez(np.array(self.velocidad), self.km))

    @property
    def rumbo(self) -> Optional[str]:
        """Hacia dónde va, o ``None`` si casi no se mueve."""
        if self.rapidez < QUIETA_KMH:
            return None
        este, sur = self.velocidad
        return RUMBOS[int(round(np.degrees(np.arctan2(este, -sur)) / 45)) % 8]

    def tendencia(self, ahora: datetime, minutos: int = 30) -> Optional[str]:
        """Compara la lluvia total con la de hace media hora (o 20 o 40 minutos, si faltó esa imagen). ``None`` si entonces no se
        la veía: acaba de aparecer."""
        lejos = {abs((ahora - hora).total_seconds() / 60 - minutos): total for hora, _, total in reversed(self.pasado)}
        if not lejos or min(lejos) > movimiento.PASO_MIN:
            return None
        cambio = self.total / lejos[min(lejos)] - 1
        return "crece" if cambio > CAMBIO else "se debilita" if cambio < -CAMBIO / (1 + CAMBIO) else "estable"

    def dentro_de(self, minutos: int) -> tuple[float, float]:
        """El centro si sigue igual (fila, columna)."""
        pasos = minutos / movimiento.PASO_MIN
        return self.centro[0] + self.velocidad[1] * pasos, self.centro[1] + self.velocidad[0] * pasos


@dataclass(frozen=True)
class Manchas:
    """Las manchas de una imagen: ``etiqueta`` numera cada celda (0, ninguna) y ``datos`` describe cada número."""

    etiqueta: np.ndarray
    datos: dict[int, tuple[tuple[float, float], int, float, float]]


def manchas(lluvia: np.ndarray, desde: float = FUERTE, minimas: int = CELDAS_MINIMAS) -> Manchas:
    lluvia = np.nan_to_num(lluvia)
    n, etiqueta, medidas, _ = cv2.connectedComponentsWithStats((lluvia >= desde).astype(np.uint8), connectivity=8)
    datos = {}
    for k in range(1, n):
        x, y, ancho, alto, celdas = medidas[k]
        if celdas < minimas:
            continue
        caja = (slice(y, y + alto), slice(x, x + ancho))
        r = np.where(etiqueta[caja] == k, lluvia[caja], 0)
        filas, columnas = np.mgrid[caja]
        total = float(r.sum())
        datos[k] = ((float((filas * r).sum() / total), float((columnas * r).sum() / total)), int(celdas), float(r.max()), total)
    return Manchas(etiqueta, datos)


def la_misma(silueta: np.ndarray, m: Manchas) -> Optional[int]:
    """La mancha que más se superpone con la silueta ya movida hacia atrás, si coincide lo suficiente."""
    dentro = m.etiqueta[silueta]
    dentro = dentro[np.isin(dentro, list(m.datos))] if len(dentro) else dentro
    if not len(dentro):
        return None
    k = int(np.bincount(dentro).argmax())
    comun = int((dentro == k).sum())
    return k if comun >= COINCIDENCIA * min(int(silueta.sum()), m.datos[k][1]) else None


def corrida(silueta: np.ndarray, velocidad: tuple[float, float], pasos: float) -> np.ndarray:
    """La silueta ``pasos`` veces 10 minutos atrás."""
    t = np.float32([[1, 0, -velocidad[0] * pasos], [0, 1, -velocidad[1] * pasos]])
    return cv2.warpAffine(silueta.astype(np.uint8), t, silueta.shape[::-1], flags=cv2.INTER_NEAREST) > 0


def _sigue(silueta: np.ndarray, velocidad: tuple[float, float], horas: list[datetime], previas: list[Manchas]
           ) -> list[tuple[datetime, tuple[float, float], float]]:
    pasado = []
    for k in range(len(previas) - 1, -1, -1):
        pasos = (horas[k + 1] - horas[k]).total_seconds() / 60 / movimiento.PASO_MIN
        cual = la_misma(corrida(silueta, velocidad, pasos), previas[k])
        if cual is None:
            break
        silueta = previas[k].etiqueta == cual
        centro, _, _, total = previas[k].datos[cual]
        pasado.append((horas[k], centro, total))
    return pasado


def tormentas(horas: list[datetime], lluvias: list[np.ndarray], v: np.ndarray, km: float = malla.KM, desde: float = FUERTE,
              minimas: int = CELDAS_MINIMAS) -> list[Tormenta]:
    """Las tormentas de la última imagen, de la que más llueve a la que menos, con su pasado."""
    todas = [manchas(r, desde, minimas) for r in lluvias]
    salen = []
    for k, (centro, celdas, maximo, total) in todas[-1].datos.items():
        silueta = todas[-1].etiqueta == k
        velocidad = tuple(float(x) for x in v[silueta].mean(0))
        salen.append(Tormenta(centro, celdas, maximo, total, velocidad, _sigue(silueta, velocidad, horas, todas[:-1]), km))
    return sorted(salen, key=lambda t: -t.total)
