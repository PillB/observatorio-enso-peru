"""Lluvia, caminos y diésel, con una cifra por alimento y semana, para que un modelo las mire.

La lluvia de una provincia no dice nada de un alimento hasta saber cuánto de él viene de ahí. Por eso cada causa se junta con la parte que cada provincia mandó a Lima
de 2019 a 2021: antes del primer lunes con nota, así que ninguna cuenta sabe de dónde vino la comida después.

Cada fila lleva lo último que se conocía esa semana, no lo que pasó en ella. Si la historia trajera la lluvia de la misma semana y el lunes del pronóstico todavía no, el
modelo aprendería con un dato que después no recibe. Qué se supone conocido y desde cuándo: ``docs/tablero/cadenas/pronostico.md``.
"""

from __future__ import annotations

import csv
import gzip
from collections import defaultdict
from datetime import date, timedelta
from pathlib import Path
from typing import Iterator, NamedTuple

from .pronostico_rasgos import Causa

ORIGEN, CORTES, RUTAS, DIESEL = ("siea-origen.csv.gz", "via-provias.csv.gz", "rutas-a-lima.csv", "combustible-diesel.csv.gz")
#: La que usan los modelos sale del satélite en su versión rápida, la misma que se lee cada lunes. La de estaciones es mejor y termina en 2025: solo dice cuánto se pierde con la otra.
LLUVIA, DE_ESTACIONES = "causa.lluvia", "causa.lluvia-estaciones"
LLUVIAS = {LLUVIA: "clima-lluvia-imerg.csv.gz", DE_ESTACIONES: "clima-lluvia-pisco.csv.gz"}
#: Los años con que se sabe de dónde viene cada alimento, y desde qué parte cuenta una provincia.
PARTES, CUENTA = (2019, 2021), 0.02
#: Los años con que se sabe cuánto suele llover esa semana. La versión rápida empieza en junio de 2000.
USUAL = (1998, 2018)
#: Desde cuándo hay filas: la primera semana con precios. Antes, los modelos verían un año vacío.
DESDE = date(2018, 12, 31)
SEMANA = timedelta(weeks=1)
_DEMAS = (Causa("causa.cortes", "", por_alimento=True), Causa("causa.diesel", "lima-mayor"))
CAUSAS, CON_ESTACIONES = ((Causa(llueve, "", por_alimento=True), *_DEMAS) for llueve in LLUVIAS)

Fila = tuple[str, str, date, float, date]
#: alimento → provincia → qué parte de lo que llega a Lima manda.
Partes = dict[str, dict[str, float]]


class _Dato(NamedTuple):
    serie: str
    lugar: str
    fecha: date
    valor: float
    publicado: date


def _lee(ruta: Path, desde: date, hasta: date) -> Iterator[_Dato]:
    """Las fechas van como texto hasta saber que sirven: son millones de filas."""
    de, a = desde.isoformat(), hasta.isoformat()
    with gzip.open(ruta, "rt", encoding="utf-8", newline="") as f:
        for x in csv.DictReader(f):
            if de <= x["fecha"] <= a:
                yield _Dato(x["serie"], x["lugar"], date.fromisoformat(x["fecha"]), float(x["valor"]), date.fromisoformat(x["publicado"]))


def _lunes(d: date) -> date:
    return d - timedelta(days=d.weekday())


# --- De dónde viene cada alimento ------------------------------------------------------------------------------------------

def _que_cuentan(toneladas: dict[str, float]) -> dict[str, float]:
    """Las provincias que mandan ``CUENTA`` o más, con partes que suman uno."""
    total = sum(toneladas.values())
    pesan = {p: t for p, t in toneladas.items() if t >= CUENTA * total > 0}
    return {p: t / sum(pesan.values()) for p, t in pesan.items()}


def partes(carpeta: Path) -> Partes:
    suma: dict[str, dict[str, float]] = defaultdict(lambda: defaultdict(float))
    for x in _lee(carpeta / ORIGEN, date(PARTES[0], 1, 1), date(PARTES[1], 12, 31)):
        if len(x.lugar) == 4 and x.serie.count(".") == 1:
            suma[x.serie.split(".")[1]][x.lugar] += x.valor
    return {a: pesan for a, de in suma.items() if (pesan := _que_cuentan(de))}


def _por_alimento(serie: str, de: Partes, valor: dict[tuple[str, date], float], semanas: list[date], conocido: timedelta) -> list[Fila]:
    """De provincia a alimento, con su parte. La semana a la que le falta una provincia no lleva número."""
    return [(serie, a, s, sum(parte * valor[p, s] for p, parte in pesan.items()), s + conocido)
            for a, pesan in de.items() for s in semanas if all((p, s) in valor for p in pesan)]


# --- Las tres causas -------------------------------------------------------------------------------------------------------

def _del_anio(d: date) -> int:
    return min(d.timetuple().tm_yday // 7, 51)


def _usual(datos: list[_Dato]) -> dict[tuple[str, int], float]:
    """Cuánto suele llover en cada provincia en esa semana del año y sus dos vecinas."""
    suma: dict[tuple[str, int], list[float]] = defaultdict(list)
    for x in datos:
        if USUAL[0] <= x.fecha.year <= USUAL[1]:
            for cerca in (-1, 0, 1):
                suma[x.lugar, (_del_anio(x.fecha) + cerca) % 52].append(x.valor)
    return {k: sum(v) / len(v) for k, v in suma.items()}


def lluvia(carpeta: Path, de: Partes, serie: str = LLUVIA) -> list[Fila]:
    """La fila de una semana lleva la lluvia de la anterior: es la última que ya se conocía."""
    usan = {p for pesan in de.values() for p in pesan}
    datos = [x for x in _lee(carpeta / LLUVIAS[serie], date(USUAL[0], 1, 1), date.max) if x.lugar in usan]
    usual = _usual(datos)
    fuera = {(x.lugar, x.fecha + SEMANA): x.valor - usual[x.lugar, _del_anio(x.fecha)] for x in datos if x.fecha >= DESDE}
    return _por_alimento(serie, de, fuera, sorted({s for _, s in fuera}), timedelta(days=1))


def _cruza(carpeta: Path) -> dict[str, set[str]]:
    """provincia → departamentos que cruza su ruta usual a Lima."""
    salen: dict[str, set[str]] = defaultdict(set)
    with open(carpeta / RUTAS, encoding="utf-8", newline="") as f:
        for x in csv.DictReader(f):
            if x["ruta"] == "1":
                salen[x["origen"]].add(x["provincia"][:2])
    return salen


def cortes(carpeta: Path, de: Partes) -> list[Fila]:
    """Cierres totales nuevos en el camino de cada provincia, de lunes a sábado: el del domingo se sabe el lunes."""
    suma: dict[tuple[str, date], float] = defaultdict(float)
    for x in _lee(carpeta / CORTES, DESDE, date.max):
        if x.fecha.weekday() < 6:
            suma[x.lugar, _lunes(x.fecha)] += x.valor
    cruza, semanas = _cruza(carpeta), sorted({s for _, s in suma})
    con_ruta = {a: {p: parte for p, parte in pesan.items() if p in cruza} for a, pesan in de.items()}
    valor = {(p, s): sum(suma.get((d, s), 0.0) for d in cruza[p]) for p in cruza for s in semanas}
    return _por_alimento("causa.cortes", con_ruta, valor, semanas, timedelta(days=6))


def diesel(carpeta: Path) -> list[Fila]:
    """El último mes publicado antes de terminar cada semana."""
    meses = sorted((x.publicado, x.valor) for x in _lee(carpeta / DIESEL, date(2017, 1, 1), date.max) if x.serie.endswith(".mensual"))
    semanas = [_lunes(DESDE) + n * SEMANA for n in range((meses[-1][0] - DESDE).days // 7 + 5)]
    ya = {s: [v for publicado, v in meses if publicado <= s + timedelta(days=5)] for s in semanas}
    return [("causa.diesel", "lima-mayor", s, v[-1], s + timedelta(days=6)) for s, v in ya.items() if v]


def filas_de(carpeta: Path) -> list[Fila]:
    de = partes(carpeta)
    return [*(f for serie in LLUVIAS for f in lluvia(carpeta, de, serie)), *cortes(carpeta, de), *diesel(carpeta)]
