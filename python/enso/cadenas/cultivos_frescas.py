"""Las provincias que mandan un alimento a Lima, no están en la tabla de límites y sí se miden. Sin esto la pantalla diría «sin dato» de Huancayo, que pone dos de cada tres kilos de
zanahoria y está muy por debajo de su límite.

Que el promedio de una provincia esté fresco no basta: la papa de Huánuco va de un valle de noches tibias a la sierra alta. Por eso cada una lleva ``de_mas``, cuánto más caliente que su
promedio ha llegado a estar la parte más baja de sus campos. Es ``fresca`` si ni esa parte se acercó al límite en medio año. De las demás no se dice nada, y se las nombra (``sinDecir``).

Quiénes son y su ``de_mas`` se calculan una vez al año (``cultivos aprende``) y van con el código, en ``TABLA``.
"""

from __future__ import annotations

import csv
from collections import defaultdict
from datetime import date
from pathlib import Path
from typing import Iterable, Mapping, NamedTuple, Optional, Sequence

import numpy as np

from .cultivos_abasto import PorMes
from .cultivos_limites import ERROR, SEMANAS, Regla, Semanal, promedio

TABLA = "cultivos-frescas.csv"
#: Las que ponen al menos este % de lo que llegó a Lima en los últimos ``MESES`` meses. Más chicas no se ven.
MANDA, MESES = 0.5, 24
#: Hasta este % de las hectáreas, las más calientes, puede quedar fuera de ``de_mas``: un distrito con unas pocas no decide por la provincia.
FUERA = 5.0


class Candidata(NamedTuple):
    regla: str
    lugar: str
    manda: float
    de_mas: Optional[float]
    """``None``: siembra muy poco, según el censo, para decir la temperatura de esos campos."""


# --- Una vez al año ---------------------------------------------------------------------------------------------------------

def mandan(t: PorMes) -> dict[str, float]:
    """provincia → % de todo lo que llegó a Lima en los últimos meses."""
    desde = sorted(set().union(*t.values()))[-MESES:][0]
    suma = {x: sum(v for m, v in por_mes.items() if m >= desde) for x, por_mes in t.items()}
    todo = sum(v for x, v in suma.items() if len(x) == 2)
    parte = {x: 100 * v / todo for x, v in suma.items() if len(x) == 4}
    return {x: v for x, v in parte.items() if v >= MANDA}


def _cuatro_semanas(x: np.ndarray) -> np.ndarray:
    return np.lib.stride_tricks.sliding_window_view(x, SEMANAS, axis=0).mean(-1)


def de_mas(x: np.ndarray, hectareas: np.ndarray) -> float:
    """``x``: una fila por semana y una columna por distrito. Lo más que se apartó del promedio, en cuatro semanas seguidas, el distrito donde se completa el ``FUERA`` % más caliente."""
    w, suave = hectareas / hectareas.sum(), _cuatro_semanas(x)
    orden = np.argsort(-suave, axis=1)
    cual = (np.cumsum(w[orden], axis=1) < FUERA / 100).sum(1)
    caliente = np.take_along_axis(suave, np.take_along_axis(orden, cual[:, None], 1), 1)[:, 0]
    return round(float(np.nanmax(caliente - suave @ w)), 1)


# --- En cada ronda ----------------------------------------------------------------------------------------------------------

def lee(ruta: Path) -> dict[str, list[Candidata]]:
    """Por regla, de la que más manda a la que menos."""
    sale: dict[str, list[Candidata]] = defaultdict(list)
    with open(ruta, encoding="utf-8", newline="") as f:
        for x in csv.DictReader(f):
            sale[x["regla"]].append(Candidata(x["regla"], x["lugar"], float(x["manda"]), float(x["de_mas"]) if x["de_mas"] else None))
    return dict(sale)


def _valor(c: Candidata, r: Regla, t: Semanal, lunes: Sequence[date]) -> Optional[float]:
    """Lo de las últimas cuatro semanas si es fresca; si no, ``None``. Hacen falta la última y al menos la mitad de las demás: con menos, no se sabe cómo estuvo el medio año."""
    suya = t.get((r.variable, r.alimento, c.lugar), {})
    hay = [v for d in lunes if (v := promedio(suya, d)) is not None]
    if c.de_mas is None or promedio(suya, lunes[-1]) is None or 2 * len(hay) < len(lunes):
        return None
    return round(hay[-1], 1) if max(hay) + c.de_mas < r.limite - ERROR else None


def arma(r: Regla, candidatas: Iterable[Candidata], t: Semanal, lunes: Sequence[date], nombres: Mapping[str, str]) -> dict[str, list]:
    """``lunes``: los del último medio año, el último al final. Una que ya está en la tabla de la regla no se repite aquí."""
    valores = {c.lugar: _valor(c, r, t, lunes) for c in candidatas if c.lugar not in r.lugares}
    return {"frescas": [{"lugar": x, "nombre": nombres[x], "valor": v} for x, v in valores.items() if v is not None],
            "sinDecir": [nombres[x] for x, v in valores.items() if v is None]}
