"""Hacia dónde se mueve la lluvia: flujo óptico entre imágenes seguidas y arrastre de un campo por ese movimiento.

El movimiento se mide en cada corrida; no se supone uno fijo. En los El Niño de 2017 y 2023 las tormentas del norte iban
casi siempre hacia el oeste, pero en noviembre y diciembre de 2026 la dirección cambió de un día a otro.

Donde llueve, manda lo medido ahí. Donde no, se usa el promedio de lo que se mueve alrededor (hasta unos 250 km) y, si no
hay nada cerca, el de toda la malla. Un salto de más de 100 km/h no es una tormenta que se mueve: es otra que nació.
"""

from __future__ import annotations

from datetime import datetime

import cv2
import numpy as np

from . import malla

PASO_MIN = 10
VELOCIDAD_MAXIMA = 100.0  # km/h
#: Cuántas celdas se promedian alrededor (desviación de la campana) para el movimiento local y para el regional.
LOCAL, REGIONAL = 12, 60
#: Peso mínimo con que entra el movimiento regional donde casi no hay lluvia que seguir.
APOYO = 0.02


def suaviza(campo: np.ndarray, celdas: float) -> np.ndarray:
    return cv2.GaussianBlur(campo, (0, 0), celdas)


def brillo(lluvia: np.ndarray) -> np.ndarray:
    """De mm/h (0,1 a unos 80) a una escala logarítmica de 0 a 255: así pesan parecido el núcleo y el borde."""
    niveles = (np.log10(np.maximum(lluvia, 0.1)) + 1) / 2.9 * 255
    return suaviza(np.clip(niveles, 0, 255).astype(np.float32), 1.0).astype(np.uint8)


def flujo(horas: list[datetime], lluvias: list[np.ndarray], km: float = malla.KM, anchos: tuple[float, float] = (LOCAL, REGIONAL),
          fia: float | np.ndarray = 1.0) -> np.ndarray:
    """Desplazamiento de cada celda en 10 minutos: ``[fila, columna, (este, sur)]``, en celdas. ``km`` es el lado de una celda: el radar
    usa las suyas, más chicas (``enso/radar``). ``fia``: cuánto se le cree a cada celda, de 0 a 1."""
    suma = np.zeros((*lluvias[0].shape, 2), np.float32)
    peso = np.zeros(lluvias[0].shape, np.float32)
    imagenes = [brillo(r) for r in lluvias]
    for k in range(1, len(imagenes)):
        pasos = (horas[k] - horas[k - 1]).total_seconds() / 60 / PASO_MIN
        v = cv2.calcOpticalFlowFarneback(imagenes[k - 1], imagenes[k], None, 0.5, 4, 25, 4, 7, 1.5, 0) / pasos
        p = np.maximum(imagenes[k - 1], imagenes[k]).astype(np.float32) / 255 * fia
        p[rapidez(v, km) > VELOCIDAD_MAXIMA] = 0
        suma += v * p[..., None]
        peso += p
    return _rellena(suma, peso, *anchos)


def _rellena(suma: np.ndarray, peso: np.ndarray, local: float, regional: float) -> np.ndarray:
    media = suma.sum((0, 1)) / max(float(peso.sum()), 1e-6)

    def campana(celdas: int) -> tuple[np.ndarray, np.ndarray]:
        return np.dstack([suaviza(suma[..., i], celdas) for i in (0, 1)]), suaviza(peso, celdas)[..., None]

    (s_local, p_local), (s_region, p_region) = campana(local), campana(regional)
    lejos = (s_region + 1e-3 * media) / (p_region + 1e-3)
    return ((s_local + APOYO * lejos) / (p_local + APOYO)).astype(np.float32)


def rapidez(v: np.ndarray, km: float = malla.KM) -> np.ndarray:
    """Velocidad en km/h de un desplazamiento en celdas por 10 minutos."""
    return np.hypot(v[..., 0], v[..., 1]) * km * 60 / PASO_MIN


def origenes(v: np.ndarray, pasos: int) -> list[tuple[np.ndarray, np.ndarray]]:
    """De dónde viene lo que estará en cada celda dentro de 1, 2, …, ``pasos`` veces 10 minutos (columna y fila).

    Se sigue la trayectoria hacia atrás, paso a paso (Germann y Zawadzki, 2002): así el movimiento puede curvarse.
    """
    y, x = np.mgrid[0:v.shape[0], 0:v.shape[1]].astype(np.float32)
    dx, dy, salen = np.zeros_like(x), np.zeros_like(y), []
    for _ in range(pasos):
        u, w = (cv2.remap(v[..., i], x - dx, y - dy, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE) for i in (0, 1))
        dx, dy = dx + u, dy + w
        salen.append((x - dx, y - dy))
    return salen


def arrastra(campo: np.ndarray, origen: tuple[np.ndarray, np.ndarray]) -> np.ndarray:
    """El campo movido. Lo que entra desde fuera de la malla toma el valor del borde: no se sabe, pero no se inventa un cero."""
    return cv2.remap(campo.astype(np.float32), *origen, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
