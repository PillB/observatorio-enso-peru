"""El cuadro diario de la red vial que el MIMP publica con datos del COE del MTC: cuántas vías interrumpidas y restringidas hay por departamento.

El cuadro viene en un PDF y deja en blanco lo que es cero, así que el texto suelto no alcanza: «Pasco 1 13 14» puede ser una vía interrumpida o
una restringida. Se lee por la posición de cada palabra. El cuadro trae sus propias sumas, por fila y por columna, y **un cuadro que no cuadra no
se usa**: ``cuadro`` lanza ``NoCuadra`` y dice dónde.
"""

from __future__ import annotations

import re
from datetime import date
from typing import Iterable, NamedTuple

from .datos_base import _lugares, ficha

ESTADOS = ("interrumpido", "restringido", "normal")
MESES = {m: i for i, m in enumerate("enero febrero marzo abril mayo junio julio agosto setiembre octubre noviembre diciembre".split(), 1)} | {"septiembre": 9}
CORTE = re.compile(r"del?\s*(\d{1,2})\s*de\s*([a-záéíóú]+)\s*del?\s*(\d{4})", re.I)
#: Dos palabras están en la misma fila si su altura difiere menos que esto (puntos de un PDF). Las filas van cada 9 o 10.
MISMA_FILA = 3.0


class NoCuadra(ValueError):
    """El cuadro no se dejó leer entero, o sus sumas no dan."""


class Palabra(NamedTuple):
    texto: str
    x0: float
    x1: float
    y: float

    @property
    def x(self) -> float:
        return (self.x0 + self.x1) / 2


class Cuadro(NamedTuple):
    corte: date
    vias: dict[str, dict[str, int]]  # departamento → estado → vías; el departamento que no sale en el cuadro no tenía ninguna


def _columnas(palabras: list[Palabra]) -> dict[str, float]:
    """Dónde está el centro de cada columna. La leyenda repite «INTERRUMPIDO» a la izquierda: vale la de más a la derecha."""
    centros = {}
    for estado in ESTADOS:
        hay = [p.x for p in palabras if p.texto.lower() == estado]
        if not hay:
            raise NoCuadra(f"falta la columna «{estado}»")
        centros[estado] = max(hay)
    if sorted(centros, key=centros.__getitem__) != list(ESTADOS):
        raise NoCuadra("las columnas no están en su orden: falta el título de alguna")
    total = [p.x for p in palabras if p.texto.upper() in ("TOTAL", "GENERAL") and p.x > centros["normal"]]
    if not total:
        raise NoCuadra("falta la columna del total")
    return centros | {"total": sum(total) / len(total)}


def _nombre(palabras: list[Palabra], y: float, desde: float, hasta: float) -> str:
    """Las palabras de una fila que caen entre dos posiciones, de izquierda a derecha."""
    suyas = [p for p in palabras if abs(p.y - y) < MISMA_FILA and desde < p.x < hasta and p.texto[0].isalpha()]
    return " ".join(p.texto for p in sorted(suyas, key=lambda p: p.x0))


def _filas(palabras: list[Palabra], centros: dict[str, float]) -> Iterable[tuple[str, dict[str, int]]]:
    """Cada fila con números: su nombre y lo que hay en cada columna."""
    borde = centros["interrumpido"] - 0.6 * (centros["restringido"] - centros["interrumpido"])
    numeros = [p for p in palabras if p.texto.isdigit() and p.x > borde]
    izquierda = borde - 2.2 * (centros["restringido"] - centros["interrumpido"])
    while numeros:
        y = numeros[0].y
        de_la_fila = [p for p in numeros if abs(p.y - y) < MISMA_FILA]
        numeros = [p for p in numeros if abs(p.y - y) >= MISMA_FILA]
        yield _nombre(palabras, y, izquierda, borde), {min(centros, key=lambda c: abs(centros[c] - p.x)): int(p.texto) for p in de_la_fila}


def _departamento(nombre: str) -> str | None:
    """El código, aunque el PDF haya pegado las palabras: «LaLibertad», «MadredeDios»."""
    pegado = ficha(nombre).replace("-", "")
    return next((c for (dep, prov), c in _lugares().items() if not prov and dep.replace("-", "") == pegado), None)


def _suma(vias: dict[str, dict[str, int]], total: dict[str, int]) -> None:
    for dep, fila in vias.items():
        if sum(fila.get(e, 0) for e in ESTADOS) != fila.get("total"):
            raise NoCuadra(f"la fila de {dep} no suma su total: {fila}")
    for columna in (*ESTADOS, "total"):
        suma = sum(fila.get(columna, 0) for fila in vias.values())
        if suma != total.get(columna, 0):
            raise NoCuadra(f"la columna «{columna}» suma {suma} y el cuadro dice {total.get(columna, 0)}")


def _dia(palabras: list[Palabra]) -> date:
    texto = " ".join(p.texto for p in palabras)
    corte = CORTE.search(texto[texto.find("COE"):] if "COE MTC" in texto else "")
    if not corte or corte[2].lower() not in MESES:
        raise NoCuadra("no dice la fecha del reporte del COE MTC")
    return date(int(corte[3]), MESES[corte[2].lower()], int(corte[1]))


def cuadro(palabras: Iterable[tuple]) -> Cuadro:
    """El cuadro de una página, de sus palabras con posición ``(texto, x0, x1, y)``."""
    todas = [Palabra(*p) for p in palabras]
    dia, vias, total = _dia(todas), {}, None
    for nombre, fila in _filas(todas, _columnas(todas)):
        if nombre.lower().replace(" ", "") == "totalgeneral":
            total = fila
        elif (dep := _departamento(nombre)):
            vias[dep] = fila
    if total is None:
        raise NoCuadra("no trae la fila del total")
    _suma(vias, total)
    return Cuadro(dia, {d: {e: f.get(e, 0) for e in ESTADOS} for d, f in vias.items()})
