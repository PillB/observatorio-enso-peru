"""Prolonga la temperatura del SENAMHI (PISCOt, hasta 2025) con aeropuertos y con el modelo de la NASA.

Solo se traslada la diferencia con lo normal de cada semana del año. Cada año se estima sin haberlo visto, también los que ya tienen dato:
así toda la serie está hecha igual y su error se puede medir.
"""

from __future__ import annotations

from typing import NamedTuple, Optional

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
    geosit: Optional[np.ndarray] = None
    """El modelo de los días recientes, desde 2022, en las mismas celdas."""


def anio(semanas: np.ndarray) -> np.ndarray:
    """El año del jueves: cada semana es de un solo año."""
    return (semanas + MEDIO).astype("datetime64[Y]").astype(int) + 1970


def armonicos(semanas: np.ndarray) -> np.ndarray:
    angulo = (semanas - semanas.astype("datetime64[Y]")).astype("timedelta64[D]").astype(int) * 2 * np.pi / 365.25
    return np.column_stack([np.ones(len(semanas))] + [f(k * angulo) for k in (1, 2) for f in (np.cos, np.sin)])


def curva(semanas: np.ndarray, x: np.ndarray, aprende: np.ndarray) -> np.ndarray:
    """Cinco números por columna que dan lo normal de cualquier semana del año. Con menos de ``MINIMO`` semanas no se dice."""
    a = armonicos(semanas)
    sale = np.full((a.shape[1], x.shape[1]), np.nan)
    for j in range(x.shape[1]):
        hay = aprende & np.isfinite(x[:, j])
        if hay.sum() >= MINIMO:
            sale[:, j] = np.linalg.lstsq(a[hay], x[hay, j], rcond=None)[0]
    return sale


def normal(semanas: np.ndarray, x: np.ndarray, aprende: np.ndarray) -> np.ndarray:
    """Lo normal de cada semana del año, aprendido solo en las semanas ``aprende``."""
    return armonicos(semanas) @ curva(semanas, x, aprende)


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


class Aprendido(NamedTuple):
    """Todo lo que hace falta para estimar una semana nueva, sin la historia: una columna por distrito, salvo ``aeropuertos``."""

    distritos: np.ndarray
    aeropuertos: np.ndarray
    modelo: np.ndarray
    cerca: np.ndarray
    """Los tres aeropuertos de cada distrito."""
    pesos: np.ndarray
    """De esos tres y del modelo."""
    cosido: np.ndarray
    """Lo que hay que sumarle al modelo de los días recientes (GEOS-IT) para que diga lo que diría el de la historia (MERRA-2)."""


def ajusta(f: Fuentes, aprende: np.ndarray) -> Aprendido:
    base, aero, modelo = (curva(f.semanas, x, aprende) for x in (f.distritos, f.aeropuertos, f.modelo))
    a = armonicos(f.semanas)
    dy, da, dm = f.distritos - a @ base, f.aeropuertos - a @ aero, f.modelo - a @ modelo
    completos = np.isfinite(da[aprende]).mean(axis=0) > 0.8
    cerca = np.argsort(np.where(completos[:, None], f.lejania, np.inf), axis=0)[:CERCANOS]
    pesos = np.full((CERCANOS + 1, dy.shape[1]), np.nan)
    for k in range(dy.shape[1]):
        x = np.column_stack([np.nan_to_num(da[:, cerca[:, k]]), dm[:, k]])
        usa = aprende & np.isfinite(x).all(axis=1) & np.isfinite(dy[:, k])
        pesos[:, k] = cresta(x[usa], dy[usa, k])
    return Aprendido(base, aero, modelo, cerca, pesos, _cosido(f))


def _cosido(f: Fuentes) -> np.ndarray:
    """De las semanas que tienen los dos modelos. Sin el reciente no hay nada que coser."""
    if f.geosit is None:
        return np.zeros((armonicos(f.semanas).shape[1], f.modelo.shape[1]))
    return curva(f.semanas, f.modelo - f.geosit, np.ones(len(f.semanas), bool))


def aplica(p: Aprendido, semanas: np.ndarray, aeropuertos: np.ndarray, modelo: np.ndarray) -> np.ndarray:
    """La temperatura de esas semanas. Un aeropuerto que no informó cuenta como normal; sin modelo no hay estimación."""
    a = armonicos(semanas)
    da, dm = np.nan_to_num(aeropuertos - a @ p.aeropuertos), modelo - a @ p.modelo
    return a @ p.distritos + (da[:, p.cerca] * p.pesos[:CERCANOS]).sum(axis=1) + dm * p.pesos[CERCANOS]


def estima(f: Fuentes, pedidas: np.ndarray, aprende: np.ndarray) -> np.ndarray:
    """La temperatura de las semanas ``pedidas``. Nada de esas semanas entra en lo aprendido."""
    if (pedidas & aprende).any():
        raise ValueError("una semana no puede aprenderse y estimarse a la vez")
    return aplica(ajusta(f, aprende), f.semanas[pedidas], f.aeropuertos[pedidas], f.modelo[pedidas])


def todos_los_anios(f: Fuentes, ultimo_con_dato: int) -> np.ndarray:
    """Cada año, estimado con los demás. Los posteriores a ``ultimo_con_dato`` nunca se aprenden."""
    y, sale = anio(f.semanas), np.full(f.distritos.shape, np.nan)
    for este in np.unique(y):
        sale[y == este] = estima(f, y == este, (y != este) & (y <= ultimo_con_dato))
    return sale
