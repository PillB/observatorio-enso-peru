"""La misma pregunta de ``macro_efecto`` con una cifra por año: así entran los El Niño de antes de 1994. Cálculo puro, sin datos ni archivos.

Cada año va con el promedio del índice de ese año y de los dos anteriores. Las filas no se enciman, así que el error solo cuenta que un año se parece al siguiente. Decide la
historia, igual que allá: el índice corrido años enteros, en círculo.
"""

from __future__ import annotations

from typing import Sequence

import numpy as np

from enso.cadenas import macro_efecto as e

#: Rezagos del error: un año y el que sigue.
ENCIMAN = 1
CERCA = 2
MINIMO = 30


def crece(y: np.ndarray) -> np.ndarray:
    """Cuánto creció cada año sobre el anterior, en %. El primero no tiene."""
    return np.concatenate([[np.nan], 100 * (y[1:] / y[:-1] - 1)])


def causas(indice: np.ndarray) -> np.ndarray:
    """El índice de cada año, el del anterior y el de más atrás."""
    return np.column_stack([np.concatenate([np.full(k, np.nan), indice[:len(indice) - k]]) for k in range(e.REZAGOS)])


def falsas(indice: np.ndarray, desde: int, largo: int, cerca: int = CERCA) -> list[np.ndarray]:
    """Las causas con el índice de otros años, en círculo. ``desde``: dónde empieza el tramo verdadero. Cada una ya trae sus dos años de atrás."""
    n, pasos = len(indice), np.arange(largo)
    return [np.column_stack([indice[(desde + pasos + k - r) % n] for r in range(e.REZAGOS)]) for k in range(cerca + 1, n - cerca)]


def mayor(y: np.ndarray, causa: np.ndarray, otras: np.ndarray) -> float:
    """El |t| más grande de las dos lecturas que deciden."""
    x = np.column_stack([causa, np.ones(len(causa)), otras])
    filas = np.flatnonzero(np.isfinite(y) & np.isfinite(x).all(axis=1))
    if len(filas) < MINIMO:
        raise ValueError(f"solo hay {len(filas)} años con todo, y se piden {MINIMO}")
    xs, ys = x[filas], y[filas]
    b = np.linalg.lstsq(xs, ys, rcond=None)[0]
    v = e.newey_west(xs, ys - xs @ b, filas, ENCIMAN)[:e.REZAGOS, :e.REZAGOS]
    lee = e.LECTURAS[:e.DECIDEN]
    return float(np.abs(lee @ b[:e.REZAGOS] / np.sqrt(np.einsum("ij,jk,ik->i", lee, v, lee))).max())


def potencia(y: np.ndarray, real: np.ndarray, otras_historias: Sequence[np.ndarray], danios: Sequence[Sequence[float]], ondas: int, margen: int = 3) -> list[float]:
    """De cada 100 veces, en cuántas se vería cada daño. El crecimiento verdadero se corre en el tiempo, pierde su lazo con el mar, y encima se le pone el daño."""
    menos, vistos = e.ondas(len(y), ondas), []
    for k in range(margen, len(y) - margen):
        ruido = np.roll(y, k)
        vistos.append([_se_ve(ruido + real @ np.array(x, float), real, otras_historias, menos) for x in danios])
    return (100 * np.mean(vistos, axis=0)).tolist()


def _se_ve(y: np.ndarray, real: np.ndarray, historias: Sequence[np.ndarray], menos: np.ndarray) -> bool:
    return e.suerte(mayor(y, real, menos), np.array([mayor(y, c, menos) for c in historias])) <= e.NIVEL
