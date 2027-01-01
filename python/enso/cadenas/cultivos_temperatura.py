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
#: Día del año en que cae el centro de cada mes, con el diciembre anterior y el enero siguiente para unir un año con otro.
CENTROS = np.array([-15.5, 15.5, 45, 74.5, 105, 135.5, 166, 196.5, 227.5, 258, 288.5, 319, 349.5, 380.5])
#: Unir los centros con rectas recorta el mes más alto y el más bajo: se repite con lo que falta hasta que cada mes da su normal.
VUELTAS = 8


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


def a_nivel(semanas: np.ndarray, x: np.ndarray, normal_mes: np.ndarray, referencia: tuple[int, int] = (1991, 2020)) -> np.ndarray:
    """Pone ``x`` sobre la normal de cada mes (12 por distrito) sin tocar cuánto se aparta cada semana de las mismas semanas de otros años.

    Hace falta con PISCOt v1.2.1: su archivo diario da a Lima 8 °C de mínima en agosto, y su propia normal y el aeropuerto, unos 15.
    """
    jueves = semanas + MEDIO
    mes, y = jueves.astype("datetime64[M]").astype(int) % 12, anio(semanas)
    usa = (y >= referencia[0]) & (y <= referencia[1])
    dia = (jueves - jueves.astype("datetime64[Y]")).astype("timedelta64[D]").astype(float)
    for _ in range(VUELTAS):
        falta = np.stack([normal_mes[m] - x[usa & (mes == m)].mean(axis=0) for m in range(12)])
        vuelta = np.vstack([falta[-1:], falta, falta[:1]])
        x = x + np.column_stack([np.interp(dia, CENTROS, vuelta[:, k]) for k in range(x.shape[1])])
    return x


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
