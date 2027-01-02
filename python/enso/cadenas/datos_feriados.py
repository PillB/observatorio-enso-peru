"""Feriados y días no laborables del Perú, de 2019 a 2027, cada uno con la norma que lo creó (``enso/data/cadenas/feriados.csv``).

``tipo`` dice para quién: ``feriado`` es de todos y lo manda una ley; ``sector-publico`` lo da un decreto y el resto del país trabaja; ``todos`` es un día no
laborable para todos en los ``lugares`` que dice. El mercado mayorista de Lima abre todos los días del año: un feriado cambia cuánto llega, no si abre.
"""

from __future__ import annotations

import csv
from datetime import date
from pathlib import Path
from typing import NamedTuple

ARCHIVO = Path(__file__).resolve().parents[1] / "data" / "cadenas" / "feriados.csv"
FERIADO, PUBLICO, TODOS = "feriado", "sector-publico", "todos"


class Feriado(NamedTuple):
    fecha: date
    nombre: str
    tipo: str
    lugares: tuple[str, ...]
    norma: str
    fuente: str


def feriados(desde: date, hasta: date, archivo: Path = ARCHIVO) -> list[Feriado]:
    """Los de esas fechas, con ``hasta`` incluido. Si el archivo no llega a ese año se detiene: sin él, un feriado pasaría por un día cualquiera."""
    with open(archivo, encoding="utf-8", newline="") as f:
        todos = [Feriado(date.fromisoformat(x["fecha"]), x["nombre"], x["tipo"], tuple(x["lugar"].split()), x["norma"], x["fuente"]) for x in csv.DictReader(f)]
    primero, ultimo = todos[0].fecha.year, todos[-1].fecha.year
    if desde.year < primero or hasta.year > ultimo:
        raise ValueError(f"{archivo.name} trae los feriados de {primero} a {ultimo}, y se piden de {desde} a {hasta}: falta agregar esos años, con su norma")
    return [x for x in todos if desde <= x.fecha <= hasta]
