"""Junta, por alimento, departamento y campaña: las hectáreas que informó la oficina de agricultura, el calor, la lluvia y el precio en chacra. No cruza nada.

Uso, desde ``python/``, una vez al año, cuando el ministerio cierra una campaña: ``python -m enso.cadenas.efectos_siembra_panel DATOS SALIDA``. Deja ``siembra-panel.csv``
(campañas de agosto a julio) y ``siembra-panel-marzo.csv`` (el año cortado en marzo, cuando menos se siembra: sirve para ver si el calor solo corre la siembra de un mes a otro).
Qué archivo sale de dónde: ``docs/tablero/cadenas/efectos-siembra.md``.
"""

from __future__ import annotations

import csv
import gzip
import sys
from collections import defaultdict
from datetime import date, timedelta
from math import log
from pathlib import Path
from statistics import fmean, median
from typing import Iterator, Mapping, NamedTuple, Optional, Sequence

ALIMENTOS = ("papa", "cebolla", "tomate", "zanahoria")
NORMAL = range(1991, 2021)
#: Con menos lluvia usual al mes que esta, la siembra se riega y la lluvia no dice nada.
LLUEVE = 30
#: A Apurímac le falta diciembre de 2023, uno de sus meses de siembra: su total no es de la campaña entera.
INCOMPLETAS = {("papa", "03", 2023)}
COLUMNAS = ("alimento", "lugar", "campana", "hectareas", "calor_antes", "calor_siembra", "lluvia_antes", "lluvia_siembra", "precio")
Clave = tuple[str, str, int]
"""alimento, departamento, campaña."""
Mes = tuple[int, int]
PorMes = dict[tuple[str, str], dict[Mes, float]]
"""(alimento, departamento) → (año, mes) → valor."""


class Anual(NamedTuple):
    """En qué mes empieza el año de siembra y de qué años hay hectáreas."""

    empieza: int
    campanas: tuple[int, ...]

    def ano_de(self, campana: int, mes: int) -> int:
        return campana + (mes < self.empieza)

    def campana_de(self, ano: int, mes: int) -> int:
        return ano - (mes < self.empieza)


AGOSTO = Anual(8, tuple(range(2000, 2025)))
MARZO = Anual(3, (*range(2005, 2014), *range(2017, 2025)))


def filas(ruta: Path) -> Iterator[dict[str, str]]:
    abre = gzip.open if ruta.suffix == ".gz" else open
    with abre(ruta, "rt", encoding="utf-8", newline="") as f:
        yield from csv.DictReader(f)


def _antes(m: Mes) -> Mes:
    return (m[0] - 1, 12) if m[1] == 1 else (m[0], m[1] - 1)


# --- Hectáreas ---------------------------------------------------------------------------------------------------------------

def _mes_a_mes(datos: Path) -> Iterator[tuple[str, str, Mes, Optional[float]]]:
    """Las del boletín, leídas por otros, hasta 2015; las de cierre, desde agosto de 2016. Sin cifra: un mes que no se publicó."""
    for x in filas(datos / "siembra-2001-2015.csv.gz"):
        mes = (int(x["orden"]) + 6) % 12 + 1
        yield x["alimento"], x["lugar"], (AGOSTO.ano_de(int(x["campana"]), mes), mes), float(x["hectareas"]) if x["hectareas"] else None
    for x in filas(datos / "cultivos-siembras.csv.gz"):
        que, _, alimento = x["serie"].partition(".")
        if que == "siembra-cierre" and len(x["lugar"]) == 2 and x["lugar"] != "PE":
            yield alimento, x["lugar"], (int(x["fecha"][:4]), int(x["fecha"][5:7])), float(x["valor"])


def por_mes(datos: Path) -> dict[tuple[str, str], dict[Mes, Optional[float]]]:
    sale: dict = defaultdict(dict)
    for alimento, lugar, mes, ha in _mes_a_mes(datos):
        if alimento in ALIMENTOS:
            sale[alimento, lugar][mes] = ha
    return sale


def _enteras(datos: Path) -> dict[Clave, float]:
    """El acumulado de julio, que trae lo que se corrigió después, y la campaña 2015-16, que solo está entera, en el anuario de 2016."""
    sale = {(x["alimento"], x["lugar"], int(x["campana"])): float(x["acumulado"]) for x in filas(datos / "siembra-2001-2015.csv.gz") if x["orden"] == "12"}
    sale |= {(x["alimento"], x["lugar"], int(x["campana"])): float(x["hectareas"]) for x in filas(datos / "siembra-2015-16.csv") if x["campana"] == "2015"}
    return {k: v for k, v in sale.items() if k[0] in ALIMENTOS}


def _sumadas(meses: Mapping, anual: Anual) -> dict[Clave, float]:
    junta: dict[Clave, list] = defaultdict(list)
    for (alimento, lugar), suyas in meses.items():
        for (ano, mes), ha in suyas.items():
            junta[alimento, lugar, anual.campana_de(ano, mes)].append(ha)
    return {k: sum(v) for k, v in junta.items() if None not in v}


def hectareas(datos: Path, meses: Mapping, anual: Anual) -> dict[Clave, float]:
    sale = _sumadas(meses, anual)
    if anual is AGOSTO:
        sale = {k: v for k, v in sale.items() if k[2] >= 2016} | _enteras(datos)
    return {k: v for k, v in sale.items() if k[2] in anual.campanas and k not in INCOMPLETAS}


def calendario(meses: Mapping) -> dict[tuple[str, str], dict[int, float]]:
    """Qué parte de lo suyo siembra cada departamento en cada mes, desde 2004: antes, la fuente repite meses."""
    sale: dict = defaultdict(lambda: defaultdict(float))
    for clave, suyas in meses.items():
        for (ano, mes), ha in suyas.items():
            campana = AGOSTO.campana_de(ano, mes)
            if ha and ha > 0 and campana in range(2004, 2025) and campana != 2015:
                sale[clave][mes] += ha
    return {k: {m: v / sum(d.values()) for m, v in d.items()} for k, d in sale.items()}


# --- Clima -------------------------------------------------------------------------------------------------------------------

def _pesos(datos: Path) -> dict[tuple[str, str], float]:
    return {(x["alimento"], x["lugar"]): float(x["hectareas_2012"]) for x in filas(datos / "clima-umbral-dano.csv") if float(x["hectareas_2012"]) > 0}


def clima(datos: Path, archivo: str, prefijo: str, por: float = 1.0) -> PorMes:
    """De semanas por provincia a meses por departamento, cada provincia con las hectáreas del alimento que tenía en el censo de 2012. Una semana es del mes de su jueves."""
    pesos, semanas = _pesos(datos), defaultdict(list)
    for x in filas(datos / archivo):
        que, _, alimento = x["serie"].rpartition("-")
        if que == prefijo and (alimento, x["lugar"]) in pesos:
            jueves = date.fromisoformat(x["fecha"]) + timedelta(3)
            semanas[alimento, x["lugar"], jueves.year, jueves.month].append(float(x["valor"]))
    junta: dict = defaultdict(lambda: defaultdict(list))
    for (alimento, provincia, ano, mes), v in semanas.items():
        junta[alimento, provincia[:2]][ano, mes].append((fmean(v) * por, pesos[alimento, provincia]))
    return {k: {m: sum(v * w for v, w in x) / sum(w for _, w in x) for m, x in d.items()} for k, d in junta.items()}


def usual(suyo: Mapping[Mes, float]) -> dict[int, float]:
    return {mes: fmean([v for (ano, m), v in suyo.items() if m == mes and ano in NORMAL]) for mes in range(1, 13)}


def ventana(anual: Anual, campana: int, siembra: Mapping[int, float], antes: bool) -> list[tuple[Mes, float]]:
    """``antes``: los siete meses que terminan al empezar la campaña, todos iguales. Si no, el mes de siembra y el anterior, según cuánto se siembra en cada uno."""
    if antes:
        m, sale = (campana, anual.empieza), []
        for _ in range(7):
            m = _antes(m)
            sale.append((m, 1 / 7))
        return sale
    de = [((anual.ano_de(campana, mes), mes), parte / 2) for mes, parte in siembra.items()]
    return de + [(_antes(m), w) for m, w in de]


def se_aparta(suyo: Mapping[Mes, float], normal: Mapping[int, float], v: Sequence[tuple[Mes, float]], lluvia: bool) -> Optional[float]:
    """Calor: grados sobre lo usual. Lluvia: logaritmo de cuántas veces lo usual, y solo donde suele llover."""
    if any(m not in suyo for m, _ in v):
        return None
    hoy, n = sum(w * suyo[m] for m, w in v), sum(w * normal[m[1]] for m, w in v)
    if not lluvia:
        return hoy - n
    return log(hoy / n) if n >= LLUEVE else None


def _promedio(a: PorMes, b: PorMes) -> PorMes:
    return {k: {m: (v + b[k][m]) / 2 for m, v in d.items()} for k, d in a.items()}


def causas(datos: Path, siembra: Mapping, anual: Anual) -> dict[str, dict[Clave, Optional[float]]]:
    maxima, minima = (clima(datos, "clima-temperatura-pisco-alimento.csv.gz", f"temperatura.{c}.pisco") for c in ("maxima", "minima"))
    de = {"calor": _promedio(maxima, minima), "lluvia": clima(datos, "clima-lluvia-pisco-alimento.csv.gz", "lluvia.total.pisco", 30.4 / 7)}
    sale: dict = defaultdict(dict)
    for que, todo in de.items():
        for clave, suyo in todo.items():
            normal = usual(suyo)
            for campana in anual.campanas if clave in siembra else ():
                for cuando in ("antes", "siembra"):
                    sale[f"{que}_{cuando}"][*clave, campana] = se_aparta(suyo, normal, ventana(anual, campana, siembra[clave], cuando == "antes"), que == "lluvia")
    return sale


# --- Precio ------------------------------------------------------------------------------------------------------------------

def _precios(datos: Path) -> Iterator[tuple[str, str, str, float]]:
    for x in filas(datos / "precio-chacra-2001-2015.csv.gz"):
        yield x["alimento"], x["lugar"], x["fecha"], float(x["soles_kilo"])
    for x in filas(datos / "precio-chacra.csv.gz"):
        que, _, alimento = x["serie"].partition(".")
        if que == "precio-chacra-cierre":
            yield alimento, x["lugar"], x["fecha"], float(x["valor"])


def precio(datos: Path) -> dict[Clave, float]:
    """Soles de 2010 por kilo, de febrero a julio, antes de sembrar. La mediana de los meses: uno mal escrito no mueve la campaña."""
    ipc = {int(x["ano"]): float(x["ipc"]) for x in filas(datos / "ipc-anual.csv")}
    meses: dict[Clave, list[float]] = defaultdict(list)
    for alimento, lugar, fecha, v in _precios(datos):
        if alimento in ALIMENTOS and "02" <= fecha[5:7] <= "07" and v > 0:
            meses[alimento, lugar, int(fecha[:4])].append(v)
    return {k: 100 * median(v) / ipc[k[2]] for k, v in meses.items() if len(v) >= 3}


def arma(datos: Path, anual: Anual) -> list[dict]:
    meses = por_mes(datos)
    lados = {**causas(datos, calendario(meses), anual), "precio": precio(datos) if anual is AGOSTO else {}}
    return [dict(zip(COLUMNAS, (*k, round(ha, 2), *(lados[c].get(k) for c in COLUMNAS[4:])))) for k, ha in sorted(hectareas(datos, meses, anual).items())]


def main(argv: Sequence[str]) -> int:
    if len(argv) != 2:
        print(__doc__)
        return 2
    for nombre, anual in (("siembra-panel.csv", AGOSTO), ("siembra-panel-marzo.csv", MARZO)):
        with open(Path(argv[1]) / nombre, "w", encoding="utf-8", newline="") as f:
            w = csv.DictWriter(f, COLUMNAS, lineterminator="\n")
            w.writeheader()
            w.writerows({k: round(v, 5) if isinstance(v, float) else v for k, v in x.items()} for x in arma(Path(argv[0]), anual))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
