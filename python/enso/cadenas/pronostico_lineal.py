"""Regresión con penalidad (ridge) sobre todos los alimentos a la vez: la vara honesta de lo «multivariado».

Una por horizonte. La penalidad se elige cada lunes con el último año ya conocido, ajustando con lo anterior. Los rangos salen de los errores de esa misma
prueba, que el modelo no vio al ajustarse: con los del ajuste, el rango saldría corto.
"""

from __future__ import annotations

from functools import partial
from typing import Sequence

import numpy as np

from .pronostico_bases import ANIO, Modelo, Pregunta
from .pronostico_panel import DatosNoSirven, Vista
from .pronostico_rasgos import TOPE, Causa, aprende, desde_z, filas

#: En filas: con mil filas, 300 encoge poco y 30 000 deja casi solo la media.
PENAS = (30.0, 300.0, 3000.0, 30000.0)
MINIMO = 500


def limpia(x: np.ndarray) -> np.ndarray:
    """Un rasgo que falta vale cero, que es «lo normal»."""
    return np.clip(np.nan_to_num(x, nan=0.0), -TOPE, TOPE)


def pesos_de(x: np.ndarray, z: np.ndarray, pena: float) -> np.ndarray:
    """Los pesos, con una constante sin penalidad al final."""
    x1 = np.column_stack([x, np.ones(len(x))])
    freno = np.diag([pena] * x.shape[1] + [1e-9])
    return np.linalg.solve(x1.T @ x1 + freno, x1.T @ z)


def predice(x: np.ndarray, pesos: np.ndarray) -> np.ndarray:
    return x @ pesos[:-1] + pesos[-1]


def elige(x: np.ndarray, z: np.ndarray, semana: np.ndarray, salto: int) -> tuple[float, np.ndarray]:
    """La penalidad con menos error absoluto en el último año, y esos errores. Entre lo que ajusta y lo que prueba quedan ``salto`` semanas: si no,
    la respuesta de una fila de ajuste ya sería una semana de la prueba."""
    corte = semana.max() - ANIO
    ajusta, prueba = semana <= corte - salto, semana > corte
    if ajusta.sum() < MINIMO:
        raise DatosNoSirven(f"solo {int(ajusta.sum())} filas para aprender; hacen falta {MINIMO}")
    errores = {pena: z[prueba] - predice(x[prueba], pesos_de(x[ajusta], z[ajusta], pena)) for pena in PENAS}
    mejor = min(errores, key=lambda pena: float(np.abs(errores[pena]).mean()))
    return mejor, errores[mejor]


def _lineal(juego: str, causas: Sequence[Causa], vista: Vista, p: Pregunta) -> np.ndarray:
    f, cuantos = filas(vista, p, juego, causas), len(p.objetivos)
    z = np.empty((cuantos, len(p.horizontes), len(p.niveles)))
    for h, salto in enumerate(p.horizontes):
        a = aprende(f, h)
        pena, errores = elige(limpia(a.x), a.z, a.semana, salto)
        centro = predice(limpia(f.x[:cuantos, -1, h]), pesos_de(limpia(a.x), a.z, pena))
        z[:, h] = centro[:, None] + np.quantile(errores, p.niveles)
    return desde_z(f, z, cuantos)


def lineal(juego: str = "P", causas: Sequence[Causa] = ()) -> Modelo:
    return partial(_lineal, juego, tuple(causas))
