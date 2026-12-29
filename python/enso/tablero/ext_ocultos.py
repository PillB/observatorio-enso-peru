"""Que un número oculto no se pueda sacar restando.

De 1 a 4 personas no se da el número de un departamento. Pero el país sí se da: si solo uno está oculto, es el total menos los demás. El
29 de diciembre de 2026 había dos así: Huancavelica en los casos de dengue del año y Cusco en las camas ocupadas por dengue.

Se oculta también el siguiente más bajo, y otro más si con eso todavía se puede saber. Cuenta lo que sabe quien resta: que los ocultos
por pocos van de 1 a 4 y que los demás van de 5 al más bajo que quedó a la vista.
"""

from __future__ import annotations

from collections import defaultdict
from typing import Optional

POCOS = 5
PAIS = "PE"
MENOS_DE_5 = "Menos de 5 personas"
MOTIVO = "No se da: restando, se sabría el de un departamento con menos de 5 personas"
HOSPITAL = {"camas-dengue-ocupadas": "camas-dengue-hospital"}


def _se_sabe(resto: int, pocos: int, otros: list[int], techo: Optional[int]) -> bool:
    """¿Queda un solo valor posible para cada uno de los ``pocos``? ``otros``: lo menos que pueden ser los demás ocultos."""
    menor = 1 if techo is None and otros else max(1, resto - len(otros) * (techo or 0) - (POCOS - 1) * (pocos - 1))
    mayor = min(POCOS - 1, resto - sum(otros) - (pocos - 1))
    return menor >= mayor


def _resto(pais: Optional[float], visibles: dict[str, float], pocos: int) -> Optional[float]:
    """Lo que suman los ocultos, si restar dice algo."""
    resto = None if pais is None else pais - sum(visibles.values())
    return resto if resto is not None and pocos and pocos <= resto <= pocos * (POCOS - 1) else None


def tambien(pais: Optional[float], visibles: dict[str, float], pocos: int, pisos: Optional[dict[str, float]] = None) -> set[str]:
    """Los que hay que ocultar además de los ``pocos``. ``pisos``: lo que otra lista ya deja ver de cada uno. Si los departamentos no
    suman el país, restar no dice nada."""
    resto = _resto(pais, visibles, pocos)
    if resto is None:
        return set()
    quedan = sorted((n, c) for c, n in visibles.items() if n >= POCOS)
    otros: dict[str, float] = {}
    while quedan and _se_sabe(resto + sum(visibles[c] for c in otros), pocos, list(otros.values()), quedan[0][0]):
        _, codigo = quedan.pop(0)
        otros[codigo] = max(POCOS, (pisos or {}).get(codigo, 0))
    return set(otros)


def tapa(valores: dict[str, Optional[float]]) -> dict[str, Optional[float]]:
    """Los de un día o una semana, por código y con el país: ``None`` en los que no se dan."""
    deps = {c: n for c, n in valores.items() if c != PAIS and n is not None}
    pocos = {c for c, n in deps.items() if 0 < n < POCOS}
    fuera = pocos | tambien(valores.get(PAIS), {c: n for c, n in deps.items() if c not in pocos}, len(pocos))
    return {c: None if c in fuera else n for c, n in valores.items()}


def _pisos(filas: list[dict], familia: str) -> dict[str, float]:
    suma: dict[str, float] = defaultdict(float)
    for i in filas:
        if i["id"].startswith(f"{HOSPITAL.get(familia, '-')}:"):
            suma[i["id"].split(":")[1][:2]] += i["valor"] or 0
    return suma


def _de_departamento(i: dict) -> bool:
    return len(i["id"].partition(":")[2]) == 2


def _fuera(filas: list[dict]) -> set[str]:
    """Los ``id`` que hay que ocultar además."""
    familias: dict[str, dict[str, dict]] = defaultdict(dict)
    for i in filter(_de_departamento, filas):
        familia, _, codigo = i["id"].partition(":")
        familias[familia][codigo] = i
    out: set[str] = set()
    for familia, suyas in familias.items():
        pais = suyas.pop(PAIS, {}).get("valor")
        visibles = {c: i["valor"] for c, i in suyas.items() if i["valor"] is not None}
        pocos = sum((i["motivo"] or "").startswith(MENOS_DE_5) for i in suyas.values())
        out |= {f"{familia}:{c}" for c in tambien(pais, visibles, pocos, _pisos(filas, familia) if pocos else None)}
    return out


def _calla(i: dict) -> dict:
    return {**i, "valor": None, "denominador": None, "nivel": None, "datosHasta": None, "estado": "sin_dato", "motivo": MOTIVO, "anterior": None}


def protege(filas: list[dict]) -> list[dict]:
    fuera = _fuera(filas)
    return [_calla(i) if i["id"] in fuera else i for i in filas]
