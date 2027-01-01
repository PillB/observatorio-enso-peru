"""Hectáreas de cada cultivo por distrito: IV Censo Nacional Agropecuario 2012 (INEI), pedido a su REDATAM.

Tres trampas de la fuente, las tres vistas:

- Si se le piden dos tablas a la vez, a veces devuelve la de otro pedido. Se pide de a una y se comprueba el departamento.
- El último distrito de cada archivo lleva pegado, tras su «Total», el resumen de todo el departamento: leerlo duplica las hectáreas.
- Las filas con guion («Papa - Maíz») son cultivos asociados: no se suman al cultivo puro.
"""

from __future__ import annotations

import html
import re
from collections import defaultdict

ALIMENTOS = {"papa": "papa", "cebolla": "cebolla", "zanahoria": "zanahoria", "tomate": "tomate", "limón": "limon", "limon": "limon"}
Hectareas = dict[tuple[str, str], float]


class OtroPedido(ValueError):
    """La tabla es de otro departamento: el servidor devolvió la de otro pedido."""


def _celdas(fila: str) -> list[str]:
    textos = (re.sub(r"<[^>]+>|\s+", " ", c).strip() for c in re.findall(r"<td[^>]*>(.*?)</td>", fila, re.S | re.I))
    return [t for t in textos if t]


def _distrito(tabla: str) -> dict[str, float]:
    """alimento → hectáreas, hasta el primer «Total»."""
    ha: dict[str, float] = defaultdict(float)
    for fila in re.findall(r"<tr[^>]*>(.*?)</tr>", tabla, re.S | re.I):
        c = _celdas(fila)
        if c and c[0] == "Total":
            break
        alimento = ALIMENTOS.get(c[0].lower().split()[0]) if c and "-" not in c[0] else None
        if alimento:
            ha[alimento] += float(c[-1].replace(",", ""))
    return ha


def lee(pagina: str, departamento: str) -> Hectareas:
    """(alimento, ubigeo de distrito) → hectáreas de cultivo puro."""
    partes = re.split(r"AREA # ?", html.unescape(pagina))[1:]
    otros = {p[:2] for p in partes} - {departamento}
    if otros or not partes:
        raise OtroPedido(f"se pidió el departamento {departamento} y llegó {', '.join(sorted(otros)) or 'una tabla vacía'}")
    return {(a, p[:6]): v for p in partes for a, v in _distrito(p).items()}
