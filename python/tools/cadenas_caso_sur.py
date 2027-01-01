"""El corte de la Panamericana Sur de diciembre de 2026 y la cebolla de Arequipa: ¿llegó tarde o dejó de llegar?

Las reglas se escribieron el 31 de diciembre de 2026, con datos hasta el 30, y están en ``docs/tablero/cadenas/caso-panamericana-sur.md``. Es **un** caso: lo que
salga se cuenta con sus fechas y nunca como un efecto.

Uso, desde ``python/``::

    python -m tools.cadenas_caso_sur CARPETA

``CARPETA`` trae siea-origen.csv.gz. Antes de que estén los datos hasta el 10 de enero dice cuánto falta, y no adelanta una respuesta.
"""

from __future__ import annotations

import csv
import gzip
import sys
from datetime import date, timedelta
from pathlib import Path
from statistics import median
from typing import Mapping, NamedTuple, Optional, Sequence

SERIE, ORIGEN = "origen.cebolla", "0401"
DESDE, VISTO, HASTA = date(2026, 12, 23), date(2026, 12, 30), date(2027, 1, 10)
#: Las tres semanas de antes: en ellas llegó más que en cualquier otro año, y eso también explica que después falte.
ANTES = date(2026, 12, 2)
#: 2022 no entra: 20 de esos 40 días tuvieron bloqueos en Arequipa o Ica (diciembre de 2022 y enero de 2023), y su Navidad era la cebolla de un paro que se levantaba.
ANIOS = (2019, 2020, 2021, 2023, 2024, 2025)


class Lectura(NamedTuple):
    desde_el_corte: float
    despues_de_lo_visto: float
    desde_el_2: float
    que: str
    en_lima: str


def miercoles(anio: int) -> date:
    """El miércoles más cercano al 23 de diciembre: la cebolla entra los lunes y los jueves, y hay que comparar los mismos días de la semana."""
    return min((date(anio, 12, 23) + timedelta(days=k) for k in range(-3, 4)), key=lambda d: d.weekday() != 2)


def suma(por_dia: Mapping[date, float], corte: date, a: date, b: date) -> float:
    """Lo que llegó en los días que están, respecto de ``corte``, donde ``a`` y ``b`` están respecto de ``DESDE``."""
    return sum(por_dia.get(corte + timedelta(days=k), 0.0) for k in range((a - DESDE).days, (b - DESDE).days + 1))


def _tres(por_dia: Mapping[date, float], corte: date) -> tuple[float, float, float]:
    return suma(por_dia, corte, DESDE, HASTA), suma(por_dia, corte, VISTO + timedelta(days=1), HASTA), suma(por_dia, corte, ANTES, HASTA)


def lee_reglas(este: Sequence[float], otros: Sequence[Sequence[float]]) -> tuple[str, str]:
    """``este`` y cada uno de ``otros``: lo de después del corte, lo que vino desde el 31 de diciembre y todo desde el 2. Dos lecturas: el camino y Lima."""
    corte, despues, todo = (min(x) for x in zip(*otros))
    que = "llegó tarde" if este[0] >= corte else "siguió sin llegar" if este[1] < despues else "dejó de llegar"
    return que, "faltó" if este[2] < todo else "no faltó: había entrado antes" if este[0] < corte else "no faltó"


def lectura(por_dia: Mapping[date, float]) -> Optional[Lectura]:
    """``None`` si todavía no están los días hasta el 10 de enero."""
    if max(por_dia) < HASTA:
        return None
    este = _tres(por_dia, DESDE)
    return Lectura(*este, *lee_reglas(este, [_tres(por_dia, miercoles(a)) for a in ANIOS]))


def tabla(por_dia: Mapping[date, float]) -> list[tuple[date, float, float, float]]:
    """Cada día: lo que llevaban los otros años desde el corte (el que menos y el del medio) y, desde el 31 de diciembre, el que menos."""
    dias, otros = [VISTO + timedelta(days=k) for k in range(1, (HASTA - VISTO).days + 1)], [miercoles(a) for a in ANIOS]
    lleva = [[suma(por_dia, c, DESDE, d) for c in otros] for d in dias]
    return [(d, min(x), median(x), min(suma(por_dia, c, VISTO + timedelta(days=1), d) for c in otros)) for d, x in zip(dias, lleva)]


def lee(ruta: Path) -> dict[date, float]:
    with gzip.open(ruta, "rt", encoding="utf-8", newline="") as f:
        return {date.fromisoformat(x["fecha"]): float(x["valor"]) for x in csv.DictReader(f) if (x["serie"], x["lugar"]) == (SERIE, ORIGEN)}


def main(argv: Sequence[str]) -> int:
    if len(argv) != 1:
        print(__doc__)
        return 2
    por_dia = lee(Path(argv[0]) / "siea-origen.csv.gz")
    va = suma(por_dia, DESDE, DESDE, HASTA)
    print(f"Del {DESDE} al {min(max(por_dia), HASTA)}: {va:,.0f} t. En los mismos días de la semana, otros años, hasta el 10 de enero:",
          ", ".join(f"{a}: {_tres(por_dia, miercoles(a))[0]:,.0f}" for a in ANIOS))
    for d, menos, medio, despues in tabla(por_dia):
        print(f"{d}  desde el corte: {menos:,.0f} el que menos, {medio:,.0f} el del medio; desde el 31: {despues:,.0f} el que menos")
    sale = lectura(por_dia)
    print(f"Faltan datos hasta el {HASTA}: no hay respuesta todavía." if sale is None else f"Resultado: {sale.que}; en Lima, {sale.en_lima}. {sale}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
