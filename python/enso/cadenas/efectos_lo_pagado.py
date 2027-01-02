"""Lo que pagaron las familias por la comida fresca en una ciudad bloqueada, para cuando el precio oficial no sirve porque repite el de semanas atrás (``precio_quieto.py``).

Cada compra de la Enaho trae cuántos kilos y cuántos soles. Se compara enero de 2023 con octubre de 2022, alimento por alimento, y se resta lo mismo en las ciudades del norte y el centro.
Las filas de los hogares no salen de la máquina: solo el resultado.

Uso, desde ``python/``::

    python -m enso.cadenas.efectos_lo_pagado DATOS ENAHO SALIDA.json

``ENAHO`` es la carpeta con el módulo 07 en CSV de 2022 y 2023 (``784-Modulo07.zip`` y ``906-Modulo07.zip``), de https://proyectos.inei.gob.pe/microdatos/.
"""

from __future__ import annotations

import csv
import io
import json
import math
import sys
import zipfile
from collections import defaultdict
from pathlib import Path
from typing import Iterable, Iterator, Mapping, NamedTuple, Optional, Sequence

import numpy as np

from .efectos_ciudad import CIUDADES, DEL_NORTE_Y_EL_CENTRO, capital, lo_que_manda
from .pronostico_panel import DatosNoSirven

#: Qué pregunta la Enaho de cada alimento, fresco y entero. Cada variedad se compara consigo misma: pasar a una más barata no es que baje el precio.
VARIEDADES = {
    "papa": ("0501", "0502", "0503", "0504", "0506"), "cebolla": ("3201",), "limon": ("3801",), "tomate": ("3301", "3302", "3303"), "zanahoria": ("3401",), "ajo": ("3702",), "arveja-verde": ("3710",),
    "camote": ("3603", "3604"), "choclo": ("3501", "3502"), "platano": ("4001", "4002", "4003"), "yuca": ("3601",), "zapallo": ("3402", "3404")}
ALIMENTO = {codigo: a for a, codigos in VARIEDADES.items() for codigo in codigos}
#: Cuántos kilos es cada unidad en que se puede comparar. Las demás (latas, botellas, «unidad») no dicen el peso.
EN_KILOS = {"9": 1.0, "2": 0.001}
#: De 1 a 5, el estrato es una ciudad de 2 000 viviendas o más.
URBANO = 5
#: Compras de un alimento en una ciudad y un mes para contar; alimentos para decir algo; y cuántas veces el precio de en medio es un disparate.
COMPRAS, CON_ALIMENTOS, DISPARATE = 4, 7, 4.0
ANTES, DESPUES = ("784", "10"), ("906", "01")
COLUMNAS = ("MES", "CONGLOME", "VIVIENDA", "HOGAR", "UBIGEO", "ESTRATO", "P601A", "P601B2", "P601B3", "P601C")
VECES = 2000


class Compra(NamedTuple):
    ciudad: str
    alimento: str
    variedad: str
    #: El grupo de manzanas en que la Enaho sortea los hogares: los de un mismo grupo compran en el mismo mercado, y no son casos distintos.
    grupo: str
    hogar: str
    #: Logaritmo de los soles por kilo.
    precio: float


class Pagado(NamedTuple):
    """Cuánto más subió lo que pagan, en %, con su rango de 95 %; de cuántos alimentos, y cuántos hogares en cada mes."""

    valor: float
    li95: float
    ls95: float
    alimentos: int
    hogares: tuple[int, int]


# --- Leer ------------------------------------------------------------------------------------------------------------------

def _compra(x: Mapping[str, str], ciudad: Mapping[str, str]) -> Optional[Compra]:
    donde, kilos = ciudad.get(x["UBIGEO"].zfill(6)[:4]), EN_KILOS.get(x["P601B3"].strip())
    if donde is None or kilos is None or x["P601A"] not in ALIMENTO or int(x["ESTRATO"]) > URBANO:
        return None
    cantidad, soles = (float(x[k].strip() or 0) for k in ("P601B2", "P601C"))
    if cantidad <= 0 or soles <= 0:
        return None
    hogar = "-".join(x[k] for k in ("CONGLOME", "VIVIENDA", "HOGAR"))
    return Compra(donde, ALIMENTO[x["P601A"]], x["P601A"], x["CONGLOME"], hogar, math.log(soles / (cantidad * kilos)))


def _filas(archivo: Path) -> Iterator[dict[str, str]]:
    with zipfile.ZipFile(archivo) as z:
        (nombre,) = [n for n in z.namelist() if n.lower().endswith("601.csv")]
        with z.open(nombre) as f:
            filas = csv.reader(io.TextIOWrapper(f, encoding="latin-1", newline=""))
            donde = {c.strip().upper(): n for n, c in enumerate(next(filas))}
            faltan = [c for c in COLUMNAS if c not in donde]
            if faltan:
                raise DatosNoSirven(f"{archivo.name}: faltan las columnas {faltan}; revise si el INEI cambió el archivo")
            yield from ({c: x[donde[c]] for c in COLUMNAS} for x in filas)


def sin_disparates(compras: Sequence[Compra]) -> list[Compra]:
    """Fuera lo que cuesta más de ``DISPARATE`` veces el precio de en medio de esa variedad, o menos de esa parte: un kilo anotado como unidad."""
    de: dict[str, list[float]] = defaultdict(list)
    for c in compras:
        de[c.variedad].append(c.precio)
    medio = {v: float(np.median(p)) for v, p in de.items()}
    return [c for c in compras if abs(c.precio - medio[c.variedad]) <= math.log(DISPARATE)]


def compras(archivo: Path, mes: str) -> list[Compra]:
    ciudad = {capital(c): c for c in CIUDADES}
    todas = [c for x in _filas(archivo) if x["MES"].zfill(2) == mes and (c := _compra(x, ciudad))]
    if not todas:
        raise DatosNoSirven(f"{archivo.name} no trae compras del mes {mes}")
    return sin_disparates(todas)


# --- La cuenta -------------------------------------------------------------------------------------------------------------

Medias = dict[tuple[str, str], float]


def _medias(de: Iterable[Compra], usual: Mapping[str, float]) -> Medias:
    """(ciudad, alimento): el promedio de lo pagado, cada variedad contra lo suyo. Sin las que tienen pocas compras."""
    junta: dict[tuple[str, str], list[float]] = defaultdict(list)
    for c in de:
        junta[c.ciudad, c.alimento].append(c.precio - usual[c.variedad])
    return {k: float(np.mean(v)) for k, v in junta.items() if len(v) >= COMPRAS}


def _usual(de: Sequence[Compra]) -> dict[str, float]:
    junta: dict[str, list[float]] = defaultdict(list)
    for c in de:
        junta[c.variedad].append(c.precio)
    return {v: float(np.mean(p)) for v, p in junta.items()}


def de_mas(antes: Medias, despues: Medias, ciudad: str, contra: Sequence[str]) -> dict[str, float]:
    """Por alimento, cuánto más cambió en esa ciudad que en las otras. En logaritmo."""
    cambio = {k: v - antes[k] for k, v in despues.items() if k in antes}
    otras = {a: [cambio[c, a] for c in contra if (c, a) in cambio] for a in VARIEDADES}
    return {a: cambio[ciudad, a] - float(np.mean(otras[a])) for a in VARIEDADES if (ciudad, a) in cambio and otras[a]}


def _sortea(de: Sequence[Compra], rng: np.random.Generator) -> list[Compra]:
    """Otra encuesta posible: en cada ciudad se vuelven a sacar tantos grupos de manzanas como tuvo."""
    grupos: dict[str, dict[str, list[Compra]]] = defaultdict(lambda: defaultdict(list))
    for c in de:
        grupos[c.ciudad][c.grupo].append(c)
    return [c for suyos in grupos.values() for n in rng.integers(0, len(suyos), len(suyos)) for c in [*suyos.values()][n]]


def _por_ciento(x: Mapping[str, float]) -> float:
    return 100 * math.expm1(float(np.mean([*x.values()])))


def _hogares(de: Sequence[Compra], ciudad: str) -> int:
    return len({c.hogar for c in de if c.ciudad == ciudad})


def _rango(otra_vez: Iterable[Mapping[str, float]]) -> tuple[float, float]:
    """Un sorteo que deja a la ciudad sin ningún alimento que comparar no dice nada."""
    li, ls = np.quantile([_por_ciento(x) for x in otra_vez if x], (0.025, 0.975))
    return float(li), float(ls)


def mide(antes: Sequence[Compra], despues: Sequence[Compra], ciudad: str, manda: Iterable[tuple[str, str]] = (), contra: Sequence[str] = DEL_NORTE_Y_EL_CENTRO, veces: int = VECES) -> Pagado:
    """``manda``: (alimento, departamento) de los que surten a Lima. Con la vía cortada se les acumula, y eso los abarata."""
    no = frozenset(manda)
    antes, despues = ([c for c in de if (c.alimento, c.ciudad[:2]) not in no] for de in (antes, despues))
    usual, rng = _usual([*antes, *despues]), np.random.default_rng(1)

    def cuenta(a: Sequence[Compra], d: Sequence[Compra]) -> dict[str, float]:
        return de_mas(_medias(a, usual), _medias(d, usual), ciudad, contra)

    sale = cuenta(antes, despues)
    if len(sale) < CON_ALIMENTOS:
        raise DatosNoSirven(f"{ciudad}: solo {len(sale)} alimentos con compras en los dos meses; hacen falta {CON_ALIMENTOS}")
    return Pagado(_por_ciento(sale), *_rango(cuenta(_sortea(antes, rng), _sortea(despues, rng)) for _ in range(veces)), len(sale), (_hogares(antes, ciudad), _hogares(despues, ciudad)))


def main(argv: Sequence[str]) -> int:
    if len(argv) != 3:
        print(__doc__)
        return 2
    datos, enaho, sale = map(Path, argv)
    antes, despues = (compras(enaho / f"{codigo}-Modulo07.zip", mes) for codigo, mes in (ANTES, DESPUES))
    sale.write_text(json.dumps({"08": mide(antes, despues, "08", lo_que_manda(datos))._asdict()}, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
