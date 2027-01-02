"""Árboles con gradiente (LightGBM), un ajuste por horizonte y cuantil, con todos los alimentos a la vez.

Ve lo que una recta no: un quiebre («recién pasado cierto punto») y dos cosas juntas. Los ajustes son prudentes y quedaron fijos antes de la primera nota:
hojas grandes y pasos cortos, porque las filas de una misma semana se parecen y son menos de las que parecen.
"""

from __future__ import annotations

from functools import partial
from typing import Sequence

import numpy as np

from .pronostico_bases import Modelo, Pregunta
from .pronostico_notas import CON_NOTA
from .pronostico_panel import Vista
from .pronostico_rasgos import Causa, aprende, desde_z, filas

AJUSTES = {"objective": "quantile", "num_leaves": 15, "min_data_in_leaf": 150, "learning_rate": 0.05, "feature_fraction": 0.7, "bagging_fraction": 0.7,
           "bagging_freq": 1, "lambda_l2": 10.0, "num_threads": 1, "deterministic": True, "force_row_wise": True, "seed": 7, "verbose": -1}
RONDAS = 150


def entre(z: np.ndarray, niveles: Sequence[float]) -> np.ndarray:
    """De los siete cuantiles ajustados a los que se piden, en línea recta entre vecinos. Ordenados: ajustados por separado, pueden cruzarse."""
    z = np.sort(z, axis=-1)
    return np.apply_along_axis(lambda q: np.interp(niveles, CON_NOTA, q), -1, z)


def _arboles(juego: str, causas: Sequence[Causa], vista: Vista, p: Pregunta) -> np.ndarray:
    import lightgbm as lgb

    f, cuantos = filas(vista, p, juego, causas), len(p.objetivos)
    z = np.empty((cuantos, len(p.horizontes), len(CON_NOTA)))
    for h in range(len(p.horizontes)):
        a = aprende(f, h)
        datos = lgb.Dataset(a.x, a.z, params={"verbose": -1}, free_raw_data=False)
        for k, nivel in enumerate(CON_NOTA):
            z[:, h, k] = lgb.train({**AJUSTES, "alpha": nivel}, datos, RONDAS).predict(f.x[:cuantos, -1, h])
    return desde_z(f, entre(z, p.niveles), cuantos)


def arboles(juego: str = "P", causas: Sequence[Causa] = ()) -> Modelo:
    return partial(_arboles, juego, tuple(causas))
