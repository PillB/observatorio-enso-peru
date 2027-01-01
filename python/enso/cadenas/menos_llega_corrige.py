"""La otra cifra de «si llega menos, ¿cuánto sube el precio?» (``menos_llega.py``): corregida por lo que responden los orígenes al precio esa misma semana.

Si con el precio alto mandan más, la cuenta simple se queda corta y esta es mayor: un techo. Si con el precio alto guardan, la simple se pasa y esta es menor: entonces el
piso es esta. Se busca cuánto responden: la respuesta con la que, una vez quitada, lo que manda un origen no tiene que ver con lo que manda otro. Es la idea de los
instrumentos granulares en su versión robusta (https://arxiv.org/abs/2304.01273).

**Nunca se publica sola.** Si parte de la carga está anotada en otro origen, uno baja cuando el otro sube, y eso se confunde con una respuesta al precio: en mundos
inventados sin ningún efecto sale 7 %. Y si además guardan, las dos cosas se tapan y no corrige nada.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import NamedTuple

import numpy as np

from .menos_llega import (
    Alimento,
    Calendario,
    Cifra,
    _bloques,
    _cambio,
    _descuenta,
    atras,
    causa,
    de_antes,
    por10,
)

#: Las respuestas que se prueban: de mandar 10 % menos a 12 % más por cada 10 % que sube el precio.
RESPUESTAS = np.linspace(-1.0, 1.2, 89)
#: Un origen que manda menos de esta parte va con los demás.
PARTE, VECES = 0.02, 400


class Origenes(NamedTuple):
    """De un alimento, ya descontado: el cambio del precio, lo que llegó y lo de cada origen (origen, semana), en partes de lo usual. ``parte``: cuánto pone cada uno."""

    y: np.ndarray
    total: np.ndarray
    cada: np.ndarray
    parte: np.ndarray


def _grandes(a: Alimento) -> np.ndarray:
    """Los que ponen la parte pedida, y los demás juntos."""
    parte = a.origenes.sum(1) / a.origenes.sum()
    filas = np.vstack([a.origenes[parte >= PARTE], a.origenes[parte < PARTE].sum(0)])
    return filas[filas.any(1)]


def prepara(a: Alimento, cal: Calendario) -> Origenes:
    cada, usual = _grandes(a), de_antes(a.llega, cal.sirve)
    aporte = np.array([(o - de_antes(o, cal.sirve)) / usual for o in cada])
    y, total, x = _cambio(a.precio), aporte.sum(0), causa(a.llega, cal.sirve)
    fuera = np.column_stack([_descuenta(x, a), *(np.nan_to_num(atras(o, 1)) for o in aporte), (cal.mes[:, None] == np.unique(cal.mes)).astype(float)])
    entra = cal.sirve & np.isfinite(y) & np.isfinite(total) & np.isfinite(fuera).all(1)
    u, s, _ = np.linalg.svd(fuera[entra], full_matrices=False)
    base = u[:, s > 1e-9 * s[0]]
    def quita(v: np.ndarray) -> np.ndarray:
        sale = np.zeros(len(v))
        sale[entra] = v[entra] - base @ (base.T @ v[entra])
        return sale
    return Origenes(quita(y), quita(total), np.array([quita(o) for o in aporte]), cada.sum(1) / cada.sum())


def _van_juntos(o: Origenes, responde: float, semanas: np.ndarray) -> float:
    """Cuánto tiene que ver lo de un origen con lo de otro, quitada la respuesta al precio. Cero si cada uno va por su cuenta."""
    u = (o.cada - responde * o.parte[:, None] * o.y)[:, semanas]
    junto = u @ u.T
    lado = np.sqrt(np.diag(junto))
    return float(((junto / np.outer(lado, lado))[np.triu_indices(len(u), 1)] ** 2).sum())


def _pendiente(o: Origenes, responde: float, semanas: np.ndarray) -> float:
    propio = (o.total - responde * o.y)[semanas]
    return -float(propio @ o.y[semanas]) / float(propio @ o.total[semanas])


def _una(varios: Sequence[Origenes], semanas: np.ndarray) -> tuple[float, float]:
    """La respuesta que separa a los orígenes, y la pendiente con ella."""
    responde = float(RESPUESTAS[np.argmin([sum(_van_juntos(o, r, semanas) for o in varios) for r in RESPUESTAS])])
    return responde, float(np.mean([_pendiente(o, responde, semanas) for o in varios]))


def corregida(varios: Sequence[Alimento], cal: Calendario, veces: int = VECES) -> Cifra:
    """La cifra corregida, con su rango. ``varios``: con lo que llegó de los demás ya puesto: un paro les pega a todos y no es cosa de un origen."""
    os, semanas = [prepara(a, cal) for a in varios], len(cal.mes)
    _, b = _una(os, np.arange(semanas))
    rango = np.quantile([_una(os, s)[1] for s in _bloques(8, semanas, veces, np.random.default_rng(2))], [0.025, 0.975])
    return Cifra(por10(b), (por10(rango[0]), por10(rango[1])))


def responden(varios: Sequence[Alimento], cal: Calendario) -> float:
    """Cuánto más mandan, en %, con un precio 1 % más alto. Negativo: guardan."""
    return _una([prepara(a, cal) for a in varios], np.arange(len(cal.mes)))[0]
