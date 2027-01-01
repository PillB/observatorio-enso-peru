"""Seis años más de toneladas para aprender: las de 2012 a 2018, que guarda el operador del mercado.

El SIEA empieza en 2019, y un modelo que pronostica 2022 habría visto tres fines de año. Con estas ve nueve. Solo las toneladas: los precios de entonces son
otra encuesta y no se pegan. Qué se corre con esto y por qué: ``docs/tablero/cadenas/pronostico.md``.
"""

from __future__ import annotations

from datetime import date, timedelta
from pathlib import Path

from .pronostico_panel import solo

ARCHIVO, DELANTE = "emmsa.csv.gz", "emmsa-"
#: El primer lunes entero en Santa Anita. Antes el mercado era el de La Parada, y en los días de la mudanza casi no entró nada.
DESDE = date(2012, 10, 29)
#: El SIEA cuenta también la que llega al mercado de frutas: las dos no suman lo mismo.
OTRA_CUENTA = "ingreso.maracuya"
#: Desde este día los feriados salen de su archivo, con su norma.
CON_ARCHIVO = date(2019, 1, 1)


def toneladas(carpeta: Path, series: set[str]) -> list[tuple]:
    """Las de antes de esas series, con el nombre de hoy."""
    suyas = {f"{DELANTE}{s}" for s in series - {OTRA_CUENTA}}
    return [(serie.removeprefix(DELANTE), lugar, dia, *resto) for serie, lugar, dia, *resto in solo(carpeta / ARCHIVO, suyas) if dia >= DESDE]


def _pascua(anio: int) -> date:
    """El domingo de Pascua, con la cuenta de Butcher."""
    a, (b, c) = anio % 19, divmod(anio, 100)
    h = (19 * a + b - b // 4 - (b - (b + 8) // 25 + 1) // 3 + 15) % 30
    k = (32 + 2 * (b % 4) + 2 * (c // 4) - h - c % 4) % 7
    mes, dia = divmod(h + k - 7 * ((a + 11 * h + 22 * k) // 451) + 114, 31)
    return date(anio, mes, dia + 1)


def de_ley(desde: date, hasta: date) -> set[date]:
    """Los doce feriados del Decreto Legislativo 713, que no cambiaron hasta 2021, en los días de antes de ``CON_ARCHIVO``."""
    fijos = ((1, 1), (5, 1), (6, 29), (7, 28), (7, 29), (8, 30), (10, 8), (11, 1), (12, 8), (12, 25))
    anios = range(desde.year, CON_ARCHIVO.year)
    todos = {date(a, *f) for a in anios for f in fijos} | {_pascua(a) - timedelta(days=n) for a in anios for n in (2, 3)}
    return {d for d in todos if desde <= d <= hasta}
