"""Acorta una caminata que falló hasta los pasos que hacen falta (delta debugging, Zeller y Hildebrandt 2002).

``falla(pasos)`` dice si la falla sigue ahí. El resultado es 1-mínimo cuando alcanza el presupuesto: quitar cualquiera de
los pasos que quedan hace desaparecer la falla.
"""

from __future__ import annotations

from typing import Callable


def acortar(lista: list, falla: Callable[[list], bool], presupuesto: int = 40) -> list:
    """``ddmin``. Prueba primero sin ningún paso (la falla está al abrir) y con el último solo, que es lo más común."""
    gasto = [presupuesto]

    def sigue(x: list) -> bool:
        if gasto[0] <= 0:
            return False
        gasto[0] -= 1
        return falla(x)

    for corta in ([], lista[-1:]):
        if len(corta) < len(lista) and sigue(corta):
            return corta
    return _ddmin(lista, sigue)


def _ddmin(lista: list, sigue: Callable[[list], bool]) -> list:
    n = 2
    while len(lista) >= 2:
        menor = _sin_un_trozo(lista, n, sigue)
        if menor is not None:
            lista, n = menor, max(n - 1, 2)
        elif n >= len(lista):
            break
        else:
            n = min(len(lista), n * 2)
    return lista


def _sin_un_trozo(lista: list, n: int, sigue: Callable[[list], bool]):
    ancho = -(-len(lista) // n)
    for i in range(0, len(lista), ancho):
        resto = lista[:i] + lista[i + ancho:]
        if resto and sigue(resto):
            return resto
    return None
