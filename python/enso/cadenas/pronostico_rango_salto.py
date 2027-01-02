"""El ancho del rango mayorista que mira también cuánto saltó ya el precio: se ensancha el mismo lunes del salto, y no cinco meses después.

``que_corrige`` (``pronostico_rango.py``) corrige con los aciertos y las fallas que ya pasaron. Después de un salto llega tarde: el rango de 80 % contenía 61 de cada 100. Aquí, antes de
esa corrección, el ancho de cada lunes se multiplica por lo que el tamaño del salto pidió en todos los casos ya resueltos (Angelopoulos y otros, 2023, lo llaman «scorecaster»).

* **Lo que se aprende:** por horizonte, una recta para el centil 80 del ancho que hizo falta según cuántos movimientos usuales saltó el precio, con todos los alimentos juntos. Cada lunes
  se vuelve a trazar. Su pendiente no baja de cero: un salto nunca angosta el rango.
* **Con cuánto:** hace falta ``MINIMO`` casos, y un salto de más de ``TOPE`` cuenta como ``TOPE``, porque hay muy pocos.
* **Desde cuándo:** desde el 9 de diciembre de 2019, como en su examen. Con otro primer lunes los anchos serían otros y el examen no los cubriría.

Lo ideó y lo probó quien cuida los métodos, y lo examinó la validación el 2 de enero de 2027: tras un salto contuvo 85 de cada 100 en 28 alimentos, y 80,6 en todos los casos. Es para
``ultimo-dia`` en el mercado mayorista. En el puesto no alcanzó.
"""

from __future__ import annotations

from datetime import date
from typing import Sequence

import numpy as np

from .pronostico_banco import SALTO, Corrida
from .pronostico_panel import Tabla
from .pronostico_rango import PARTE, PASO, _conocido
from .pronostico_salto import salto

DESDE = date(2019, 12, 9)
TOPE, MINIMO = 5.0, 60
#: El medio y los dos bordes del rango que se persigue.
MEDIO, BAJO, ALTO = 0.5, 0.1, 0.9
#: Las vueltas con que se encuentra la recta, y desde qué error deja de pesar más: con cero, el peso sería infinito.
VUELTAS, CERCA = 80, 1e-3


def saltos(t: Tabla, lunes: Sequence[date], objetivos: Sequence[tuple[str, str]]) -> np.ndarray:
    """(lunes, objetivo), hasta ``TOPE``. El que no se sabe toma el de siempre en el primer medio año."""
    s = np.array([[salto(vista, *k) for k in objetivos] for vista in map(t.vista, lunes)])
    return np.clip(np.where(np.isfinite(s), s, np.nanmedian(s[:26])), 0, TOPE)


def pendiente(x: np.ndarray, y: np.ndarray, parte: float = PARTE) -> float:
    """De la recta que deja debajo esa ``parte`` de los casos. Mínimos cuadrados repetidos, con el peso de cada error según su lado."""
    unos, pesa = np.column_stack([np.ones(len(x)), x]), np.ones(len(y))
    for _ in range(VUELTAS):
        recta = np.linalg.lstsq((unos * pesa[:, None]).T @ unos, (unos * pesa[:, None]).T @ y, rcond=None)[0]
        error = y - unos @ recta
        pesa = np.where(error > 0, parte, 1 - parte) / np.maximum(np.abs(error), CERCA)
    return max(float(recta[1]), 0.0)


def _pidio(q: np.ndarray, y: np.ndarray, donde: dict[float, int]) -> np.ndarray:
    """(lunes, objetivo, horizonte): cuántas veces su medio rango, en logaritmo, habría hecho falta para llegar a lo que pasó."""
    medio, error = q[..., donde[MEDIO]], np.log(y) - q[..., donde[MEDIO]]
    suyo = np.where(error > 0, q[..., donde[ALTO]] - medio, medio - q[..., donde[BAJO]])
    return np.clip(np.log(np.maximum(np.abs(error), 1e-9) / np.maximum(suyo, 1e-9)), -4, 4)


def _pendientes(s: np.ndarray, pidio: np.ndarray) -> np.ndarray:
    """(horizonte). Con menos de ``MINIMO`` casos, cero: el salto todavía no cambia nada."""
    salen = np.zeros(pidio.shape[2])
    for h in range(len(salen)):
        lunes, objetivo = np.nonzero(np.isfinite(pidio[:, :, h]))
        if len(lunes) >= MINIMO:
            salen[h] = pendiente(s[lunes, objetivo], pidio[lunes, objetivo, h])
    return salen


def _paso(y: np.ndarray, sale: np.ndarray, nuevo: np.ndarray, donde: dict[float, int]) -> np.ndarray:
    """(horizonte): cuánto corrige lo que se acaba de saber. Un paso por cada lunes que se resolvió, como en ``que_corrige``."""
    fuera = np.where(nuevo, (y < sale[..., donde[BAJO]]) | (y > sale[..., donde[ALTO]]), np.nan)
    hay = nuevo.any(1)
    parte = np.nansum(fuera, 1) / np.maximum(nuevo.sum(1), 1)
    return PASO * np.where(hay, parte - (1 - PARTE), 0.0).sum(0)


def con_salto(c: Corrida, t: Tabla) -> Corrida:
    """Un solo modelo, con los lunes en orden. El medio no cambia."""
    p, donde, s = c.pregunta, {n: k for k, n in enumerate(c.pregunta.niveles)}, saltos(t, c.origenes, c.pregunta.objetivos)
    (crudo,), sale = c.cuantiles, c.cuantiles[0].copy()
    q, ancho, contado = np.log(crudo), np.zeros(len(p.horizontes)), np.zeros(crudo.shape[:3], bool)
    centro = q[..., donde[MEDIO], None]
    for o, origen in enumerate(c.origenes[1:], start=1):
        y = _conocido(t, origen, c.origenes[:o], p)
        pidio = _pidio(q[:o], y, donde)
        sabe = np.isfinite(pidio)
        ancho += _paso(y, sale[:o], sabe & ~contado[:o], donde)
        contado[:o] |= sabe
        veces = ancho + _pendientes(s[:o], pidio) * (s[o, :, None] - np.median(s[:o + 1]))  # (objetivo, horizonte)
        sale[o] = np.exp(centro[o] + (q[o] - centro[o]) * np.exp(veces)[..., None])
    return c._replace(modelos=[m + SALTO for m in c.modelos], cuantiles=sale[None], fallas=[f._replace(modelo=f.modelo + SALTO) for f in c.fallas])
