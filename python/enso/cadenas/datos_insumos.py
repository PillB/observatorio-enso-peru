"""Lo que cuesta sembrar: fertilizantes, jornal y tractor por mes y departamento, de los boletines «El agro en cifras» del MIDAGRI.

Es un eslabón lento: el agricultor que paga el doble por la urea abona menos, o siembra menos, y eso llega al mercado meses después. Dos cifras, como en el precio en chacra:
``insumo.<cual>`` es la del boletín de ese mes y ``insumo-cierre.<cual>`` la del boletín de un año después.

* ``urea``, ``nitrato-de-amonio``, ``sulfato-de-amonio``, ``fosfato-diamonico`` y ``cloruro-de-potasio``: soles por tonelada, precio de venta minorista.
* ``jornal``: soles por día de trabajo en el campo. ``tractor``: soles por hora de alquiler.

El MIDAGRI no da un promedio nacional. ``PE`` es la mediana de los departamentos que informaron, y solo sale si fueron doce o más: en 2020 hubo meses con cinco.
"""

from __future__ import annotations

import re
from collections import defaultdict
from datetime import date
from statistics import median
from typing import Iterator, NamedTuple

from . import cultivos_boletin as midagri
from .cultivos_siembras import publicado, siguiente
from .datos_base import Fila

TITULO = 8
FERTILIZANTES = re.compile(r"precio de venta minorista de fertilizantes (?:nitrogenados|fosfatados|potasicos).*\(soles por tonelada\)")
POR_MES = {"jornal": re.compile(r"valor (?:del )?jornal agricola por region.*\(soles por dia\)"),
           "tractor": re.compile(r"alquiler (?:de )?tractor agricola,? por region.*\(soles por hora\)")}
#: Los cinco que usan casi todos. Los otros cuatro del cuadro faltan en la mitad de los departamentos.
PRODUCTOS = {"urea agricola": "urea", "nitrato de amonio": "nitrato-de-amonio", "sulfato de amonio": "sulfato-de-amonio", "fosfato diamonico": "fosfato-diamonico",
             "cloruro de potasio": "cloruro-de-potasio"}
LUGARES = {**midagri.REGIONES, "lima": "15", "lima provincia": "15", "lima provincias": "15"}
FUERA = {None, "1501", "PE"}
#: Lo visto: de 775 a 5 950 soles la tonelada sin contar el nitrato, que llegó a 9 125; de 28 a 100 el jornal y de 50 a 316 la hora de tractor. El nitrato a 13 893 en Apurímac
#: bajó a 2 594 un año después.
CREIBLE = {"jornal": (15.0, 200.0), "tractor": (30.0, 500.0)}
CREIBLE_TONELADA = (400.0, 10_000.0)
#: Una columna es copia de la del mes anterior si 8 de cada 10 precios son idénticos. En la primera cifra no hay duda: la única copia da 1,00 y la que sigue 0,48. En la del
#: año anterior el corte es nuestro: siete copias dan de 0,82 a 1,00 y quedan dentro dos dudosas, con 0,79 y 0,77.
COPIA, PARES = 0.8, 30
MINIMO_PAIS = 12


class Insumo(NamedTuple):
    cual: str
    lugar: str
    mes: str
    soles: float


Libro = list[tuple[str, midagri.Filas]]


# --- Leer un boletín ---------------------------------------------------------------------------------------------------------

def _valor(cual: str, lugar: str | None, mes: str, celda: object) -> Iterator[Insumo]:
    """Un guion o unos puntos son que nadie informó."""
    minimo, maximo = CREIBLE.get(cual, CREIBLE_TONELADA)
    if lugar not in FUERA and isinstance(celda, (int, float)) and minimo <= celda <= maximo:
        yield Insumo(cual, lugar, mes, float(celda))


def _departamentos(filas: midagri.Filas) -> Iterator[tuple[str | None, list[object]]]:
    """Las filas de departamento van en mayúsculas; las de provincia no. Hay provincias que se llaman igual que su departamento."""
    for f in filas:
        nombre = str(f[0] or "").strip()
        if nombre and nombre == nombre.upper():
            yield LUGARES.get(midagri.limpia(nombre)), f


def _cabecera(filas: midagri.Filas, comienzo: str) -> int | None:
    return next((i for i, f in enumerate(filas[:12]) if midagri.limpia(f[0]).startswith(comienzo)), None)


def _anio(celda: object) -> int | None:
    """«2026», 2026 o «2026p/»."""
    return int(m[0]) if (m := re.match(r"20\d\d", str(celda or ""))) else None


def _fertilizantes(edicion: str, filas: midagri.Filas) -> Iterator[Insumo]:
    """Cada producto ocupa tres columnas: el año anterior, este y cuánto varió."""
    i = _cabecera(filas, "departamento")
    if i is None:
        return                                                      # el índice nombra los mismos cuadros
    for j, producto in enumerate(filas[i]):
        if (cual := PRODUCTOS.get(midagri.limpia(producto))) is None:
            continue
        anios = [_anio(filas[i + 1][j]), _anio(filas[i + 1][j + 1])]
        if anios[1] != int(edicion[:4]):
            raise ValueError(f"el cuadro de {cual} del boletín {edicion} es de {anios[1]}")
        for lugar, f in _departamentos(filas[i + 2:]):
            for k, anio in enumerate(anios):
                yield from _valor(cual, lugar, f"{anio}-{edicion[5:]}", f[j + k])


def _por_mes(cual: str, edicion: str, filas: midagri.Filas) -> Iterator[Insumo]:
    """Una fila por región y año, desde 2018, y una columna por mes. Solo se toma el mes de la edición y el de un año antes: así se sabe qué decía cada una."""
    i = _cabecera(filas, "region")
    if i is None:
        return
    mes = midagri.MESES[int(edicion[5:]) - 1]
    columna = next(j for j, c in enumerate(filas[i]) if midagri.limpia(c)[:3] == mes)
    lugar = None
    for f in filas[i + 1:]:
        if nombre := midagri.limpia(f[0]):
            lugar = LUGARES.get(nombre)                             # las notas entre páginas no son una región
        anio = _anio(f[1])
        if anio in (int(edicion[:4]), int(edicion[:4]) - 1):
            yield from _valor(cual, lugar, f"{anio}-{edicion[5:]}", f[columna])


def boletin(edicion: str, libro: Libro) -> list[Insumo]:
    """El mes de la edición y el mismo mes del año anterior, de los cinco cuadros."""
    sale: dict[tuple[str, str, str], Insumo] = {}
    for _, filas in libro:
        rotulo = midagri.titulo(filas, TITULO)
        if FERTILIZANTES.search(rotulo):
            sale |= {x[:3]: x for x in _fertilizantes(edicion, filas)}
        for cual in (c for c, patron in POR_MES.items() if patron.search(rotulo)):
            sale |= {x[:3]: x for x in _por_mes(cual, edicion, filas)}
    if not sale:
        raise ValueError(f"el boletín {edicion} no trae ningún cuadro de fertilizantes, jornal o tractor; trae {[n for n, _ in libro]}")
    return list(sale.values())


# --- Las ediciones en fila ------------------------------------------------------------------------------------------------------

def _tonelada(insumos: list[Insumo], mes: str) -> dict[tuple[str, str], float]:
    return {x[:2]: x.soles for x in insumos if x.mes == mes and x.cual not in CREIBLE}


def _repetido(ahora: dict, antes: dict, pares: int) -> bool:
    comunes = [c for c in ahora if c in antes]
    return len(comunes) >= pares and sum(ahora[c] == antes[c] for c in comunes) >= COPIA * len(comunes)


def _mal_copiadas(edicion: str, insumos: list[Insumo], anterior: list[Insumo]) -> Iterator[tuple[set[tuple[str, str]], str]]:
    """Lo que no se usa, como (cuál, mes), y por qué."""
    for mes, cuales in ((edicion, "los fertilizantes repiten los"), (siguiente(edicion, -12), "la columna del año anterior de los fertilizantes repite la")):
        if _repetido(_tonelada(insumos, mes), _tonelada(anterior, siguiente(mes, -1)), PARES):
            yield {(cual, mes) for cual in PRODUCTOS.values()}, f"{cuales} de la edición anterior; no se usa {mes}"
    jornal, tractor = ({(x.lugar, x.mes): x.soles for x in insumos if x.cual == cual} for cual in CREIBLE)
    if _repetido(tractor, jornal, MINIMO_PAIS):
        yield {("tractor", x.mes) for x in insumos}, "el cuadro del tractor trae los precios del jornal; no se usa"


def sin_copias(boletines: dict[str, list[Insumo]]) -> tuple[dict[str, list[Insumo]], list[str]]:
    """Sin los cuadros que son copia de otro, y una línea por cada cosa que falta.

    Que un jornal valga lo mismo dos meses seguidos es lo normal: el jornal y el tractor no se comparan con la edición anterior."""
    buenos, avisos = {}, []
    for edicion, insumos in sorted(boletines.items()):
        fuera: set[tuple[str, str]] = set()
        for malos, porque in _mal_copiadas(edicion, insumos, boletines.get(siguiente(edicion, -1), [])):
            fuera |= malos
            avisos.append(f"{edicion}: {porque}")
        buenos[edicion] = [x for x in insumos if (x.cual, x.mes) not in fuera]
        if faltan := sorted({*PRODUCTOS.values(), *CREIBLE} - {x.cual for x in insumos if x.mes == edicion}):
            avisos.append(f"{edicion}: no trae {', '.join(faltan)} de ese mes")
    return buenos, avisos


def _pais(insumos: list[Insumo]) -> Iterator[Insumo]:
    grupos = defaultdict(list)
    for x in insumos:
        grupos[x.cual, x.mes].append(x.soles)
    for (cual, mes), soles in grupos.items():
        if len(soles) >= MINIMO_PAIS:
            yield Insumo(cual, "PE", mes, median(soles))


def series(boletines: dict[str, list[Insumo]]) -> Iterator[Fila]:
    """La primera cifra y la de un año después, cada una con el día en que salió su boletín."""
    for edicion, insumos in sorted(boletines.items()):
        dia = date.fromisoformat(publicado(edicion))
        for x in (*insumos, *_pais(insumos)):
            grupo = "insumo" if x.mes == edicion else "insumo-cierre"
            yield Fila(f"{grupo}.{x.cual}", x.lugar, date.fromisoformat(f"{x.mes}-01"), round(x.soles, 2), dia)
