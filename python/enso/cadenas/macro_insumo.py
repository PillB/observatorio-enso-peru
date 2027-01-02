"""Cuánto del PBI se va con lo que pierden el campo y la pesca: lo suyo y lo que los demás dejan de venderles. Aritmética sobre la tabla de insumo y producto del INEI de 2007, a
precios básicos y con lo nacional. Cálculo puro: la tabla se lee aparte.

* **Piso:** el valor agregado de las actividades que pierden.
* **Lo que dejan de comprar:** su producción se fija en lo que de verdad hubo, y las demás se acomodan a lo que les compran. Es la cifra principal.
* **Techo:** además, a quien les compraba le falta en proporción, sin traer nada de afuera ni usar lo guardado (Ghosh). No es un pronóstico: nadie deja de buscar reemplazo.

Nada de esto prueba un efecto. Supone que se compra siempre en las mismas proporciones, y no cuenta los sueldos que se dejan de gastar ni los caminos y casas perdidos.
"""

from __future__ import annotations

from itertools import takewhile
from typing import Mapping, NamedTuple, Sequence

import numpy as np

from .refresco import FuenteCambio

FILA_CODIGOS, PRIMERA = 6, 8
COLUMNA_CODIGO, COLUMNA_PRODUCCION, COLUMNA_CONCEPTO = 1, 3, 11
VALOR_AGREGADO, PRODUCCION = "B01", "0P1"
IMPUESTOS = ("Derechos de Importacion", "Otros Impuestos Netos", "Iva No Deducible")
#: Cuánto pueden diferir, en millones de soles, la producción de un producto y la de su actividad: las celdas vienen redondeadas.
REDONDEO = 2.0


class Tabla(NamedTuple):
    codigos: tuple[str, ...]
    #: Lo que cada actividad (columna) compra de cada producto nacional (fila), en millones de soles.
    compras: np.ndarray
    produccion: np.ndarray
    valor_agregado: np.ndarray
    #: Con los impuestos a los productos y los derechos de importación.
    pbi: float


def _numero(x: object) -> float:
    return float(x) if isinstance(x, (int, float)) else 0.0


def _fila(hoja: Sequence[Sequence[object]], columna: int, codigo: str) -> Sequence[object]:
    salen = [f for f in hoja if f[columna] == codigo]
    if len(salen) != 1:
        raise FuenteCambio(f"la tabla del INEI trae {len(salen)} filas «{codigo}» y se esperaba una")
    return salen[0]


def _codigos(hoja: Sequence[Sequence[object]]) -> list[str]:
    """Los de la primera columna, hasta la fila del total."""
    return [str(f[COLUMNA_CODIGO]) for f in takewhile(lambda f: f[COLUMNA_CODIGO], hoja[PRIMERA:])]


def _actividades(hoja: Sequence[Sequence[object]], codigos: Sequence[str]) -> list[int]:
    """En qué columna está cada una."""
    cabeza = [str(x) for x in hoja[FILA_CODIGOS][COLUMNA_CONCEPTO + 1:]]
    if faltan := [c for c in codigos if c not in cabeza]:
        raise FuenteCambio(f"a la tabla del INEI le faltan las actividades {faltan[:5]}")
    return [COLUMNA_CONCEPTO + 1 + cabeza.index(c) for c in codigos]


def _impuestos(hoja: Sequence[Sequence[object]]) -> float:
    return sum(_numero(_fila(hoja, COLUMNA_CONCEPTO + 1, c)[COLUMNA_CONCEPTO - 1]) for c in IMPUESTOS)


def lee(hoja: Sequence[Sequence[object]]) -> Tabla:
    """De las filas de la hoja. Solo sirve si cada producto lo hace una actividad: se comprueba."""
    codigos = _codigos(hoja)
    donde, filas = _actividades(hoja, codigos), hoja[PRIMERA:PRIMERA + len(codigos)]
    hace = np.array([_numero(f[COLUMNA_PRODUCCION]) for f in filas])
    total, valor = (np.array([_numero(_fila(hoja, COLUMNA_CONCEPTO, c)[j]) for j in donde]) for c in (PRODUCCION, VALOR_AGREGADO))
    if np.abs(hace - total).max() > REDONDEO:
        raise FuenteCambio("en la tabla del INEI hay actividades que hacen más de un producto, y la cuenta supone que no")
    return Tabla(tuple(codigos), np.array([[_numero(f[j]) for j in donde] for f in filas]), hace, valor, float(valor.sum() + _impuestos(hoja)))


class Perdida(NamedTuple):
    """En millones de soles de la tabla."""

    suya: float
    por_compras: float
    por_entregas: float
    #: Lo que pierde cada actividad por las dos cosas, sin las que empezaron.
    quienes: dict[str, float]


def _parte(t: Tabla, pierden: Mapping[str, float]) -> tuple[np.ndarray, np.ndarray]:
    suyos = np.array([t.codigos.index(c) for c in pierden])
    return suyos, np.setdiff1d(np.arange(len(t.codigos)), suyos)


def reparte(t: Tabla, pierden: Mapping[str, float]) -> Perdida:
    """``pierden``: cuánto deja de producir cada actividad, en millones de soles de la tabla; negativo si pierde."""
    e, n = _parte(t, pierden)
    hace = np.where(t.produccion > 0, t.produccion, 1.0)
    baja, pesa = np.array(list(pierden.values()), float), t.valor_agregado / hace
    compra, entrega = t.compras / hace, t.compras / hace[:, None]
    atras = np.linalg.solve(np.eye(len(n)) - compra[np.ix_(n, n)], compra[np.ix_(n, e)] @ baja)
    adelante = np.linalg.solve(np.eye(len(n)) - entrega[np.ix_(n, n)].T, entrega[np.ix_(e, n)].T @ baja)
    return Perdida(float(pesa[e] @ baja), float(pesa[n] @ atras), float(pesa[n] @ adelante), {t.codigos[i]: float(pesa[i] * (a + d)) for i, a, d in zip(n, atras, adelante)})
