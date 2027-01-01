"""Prolonga la temperatura del SENAMHI (PISCOt, hasta 2025) con aeropuertos y con el modelo de la NASA.

Solo se traslada la diferencia con lo normal de cada semana del año. Cada año se estima sin haberlo visto, también los que ya tienen dato:
así toda la serie está hecha igual y su error se puede medir.
"""

from __future__ import annotations

from typing import NamedTuple

import numpy as np

#: Un grado de diferencia media entre el aeropuerto y el distrito cuenta como estos kilómetros. Evita prestarle a la sierra un aeropuerto de la costa.
KM_POR_GRADO = 30.0
CERCANOS, FRENO, MINIMO = 3, 0.05, 100
MEDIO = np.timedelta64(3, "D")


class Fuentes(NamedTuple):
    """Una fila por semana. ``distritos`` va sin dato donde el SENAMHI no llega; ``modelo`` tiene una columna por distrito."""

    semanas: np.ndarray
    distritos: np.ndarray
    aeropuertos: np.ndarray
    modelo: np.ndarray
    lejania: np.ndarray
    """Aeropuerto por distrito, en kilómetros: ver ``lejania``."""


def anio(semanas: np.ndarray) -> np.ndarray:
    """El año del jueves: cada semana es de un solo año."""
    return (semanas + MEDIO).astype("datetime64[Y]").astype(int) + 1970


def armonicos(semanas: np.ndarray) -> np.ndarray:
    angulo = (semanas - semanas.astype("datetime64[Y]")).astype("timedelta64[D]").astype(int) * 2 * np.pi / 365.25
    return np.column_stack([np.ones(len(semanas))] + [f(k * angulo) for k in (1, 2) for f in (np.cos, np.sin)])


def normal(semanas: np.ndarray, x: np.ndarray, aprende: np.ndarray) -> np.ndarray:
    """Lo normal de cada semana del año, aprendido solo en las semanas ``aprende``. Con menos de ``MINIMO`` semanas no se dice."""
    a, sale = armonicos(semanas), np.full(x.shape, np.nan)
    for j in range(x.shape[1]):
        hay = aprende & np.isfinite(x[:, j])
        if hay.sum() >= MINIMO:
            sale[:, j] = a @ np.linalg.lstsq(a[hay], x[hay, j], rcond=None)[0]
    return sale


def lejania(km: np.ndarray, media_aeropuerto: np.ndarray, media_distrito: np.ndarray) -> np.ndarray:
    return np.hypot(km, (media_aeropuerto[:, None] - media_distrito[None, :]) * KM_POR_GRADO)


def cresta(x: np.ndarray, y: np.ndarray) -> np.ndarray:
    """Mínimos cuadrados con un freno proporcional al número de semanas: con aeropuertos que dicen lo mismo, los pesos no se disparan."""
    return np.linalg.solve(x.T @ x + FRENO * len(y) * np.eye(x.shape[1]), x.T @ y)


def estima(f: Fuentes, pedidas: np.ndarray, aprende: np.ndarray) -> np.ndarray:
    """La temperatura de las semanas ``pedidas``. Nada de esas semanas entra en lo aprendido."""
    if (pedidas & aprende).any():
        raise ValueError("una semana no puede aprenderse y estimarse a la vez")
    base = normal(f.semanas, f.distritos, aprende)
    y, aero, modelo = f.distritos - base, *(x - normal(f.semanas, x, aprende) for x in (f.aeropuertos, f.modelo))
    completos = np.isfinite(aero[aprende]).mean(axis=0) > 0.8
    sale = np.full((int(pedidas.sum()), y.shape[1]), np.nan)
    for k in range(y.shape[1]):
        cerca = np.argsort(np.where(completos, f.lejania[:, k], np.inf))[:CERCANOS]
        x = np.column_stack([np.nan_to_num(aero[:, cerca]), modelo[:, k]])
        usa = aprende & np.isfinite(x).all(axis=1) & np.isfinite(y[:, k])
        sale[:, k] = base[pedidas, k] + x[pedidas] @ cresta(x[usa], y[usa, k])
    return sale


def todos_los_anios(f: Fuentes, ultimo_con_dato: int) -> np.ndarray:
    """Cada año, estimado con los demás. Los posteriores a ``ultimo_con_dato`` nunca se aprenden."""
    y, sale = anio(f.semanas), np.full(f.distritos.shape, np.nan)
    for este in np.unique(y):
        sale[y == este] = estima(f, y == este, (y != este) & (y <= ultimo_con_dato))
    return sale
