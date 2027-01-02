"""¿Ve el satélite la lluvia que miden los pluviómetros? Por provincia, y qué se puede mostrar de él.

La regla se escribió antes de mirar las provincias. Hacen falta dos aparatos y 5 mm por semana para juzgar.
"""

from __future__ import annotations

from typing import NamedTuple, Optional

APARATOS, MM_SEMANA = 2, 5.0
MITAD, DOBLE, ORDEN = 0.5, 2.0, 0.5


class Control(NamedTuple):
    aparatos: int
    mm_aparatos: float
    mm_satelite: float
    orden_dias: Optional[float]
    """Correlación de rangos entre los días. Sin variación no existe."""


def veredicto(c: Control) -> str:
    if c.aparatos < APARATOS or c.mm_aparatos < MM_SEMANA:
        return "sin comprobar"
    razon = c.mm_satelite / c.mm_aparatos
    acierta = MITAD <= razon <= DOBLE and c.orden_dias is not None and c.orden_dias >= ORDEN
    return "sirve" if acierta else "no sirve"


def mostrar(c: Control) -> str:
    """``cifra`` · ``aviso`` («el satélite puede no verla») · ``sin-cifra`` (ve menos de la mitad de lo que miden los aparatos)."""
    v = veredicto(c)
    if v == "sirve":
        return "cifra"
    return "sin-cifra" if v == "no sirve" and c.mm_satelite < MITAD * c.mm_aparatos else "aviso"
