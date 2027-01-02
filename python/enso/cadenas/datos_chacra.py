"""Lo que le pagan al agricultor: precio en chacra por mes, alimento y departamento, de los boletines y anuarios del MIDAGRI.

Es el eslabón que va antes del mercado mayorista: con los dos precios se ve cuánto queda entre la chacra y Lima. Dos cifras, como en siembras y cosechas:

* ``precio-chacra.<alimento>``: la primera, del boletín de ese mes. Es la que tenía quien miraba entonces.
* ``precio-chacra-cierre.<alimento>``: la última, del anuario o, si no hay, del boletín de un año después. Para medir el pasado.

**Un 0 de la fuente es que no hubo precio**, porque ese mes no se vendió: no sale. «PE» es el promedio nacional que calcula el MIDAGRI. Lima (``15``) es la región sin la
capital: dos precios no se suman como dos superficies, y en la capital casi no se cosecha.

Los boletines traen errores de armado. ``boletin`` no lee el cuadro que es de otro mes, aunque su título diga lo contrario. ``sin_errores`` quita, y dice cuáles son, los que
solo se ven al poner las ediciones en fila: una región entera multiplicada por dos o tres, un precio suelto (papa a 12 soles en la chacra, en Cusco), una columna del año
anterior que no es la de ese mes, y una región que nadie midió y repite los precios del mes de antes.
"""

from __future__ import annotations

import re
from collections import Counter, defaultdict
from datetime import date
from statistics import median
from typing import Iterable, Iterator, NamedTuple

from . import cultivos_boletin as midagri
from .cultivos_siembras import SUBIDO_ANUARIO, publicado, siguiente
from .datos_base import Fila

CUADRO = re.compile(r"precio promedio pagado al productor \(en chacra\) de principales productos agricolas")
MES_A_MES = re.compile(r"pagado al productor \(en chacra\) de principales cultivos,? segun mes")
#: El título ocupa hasta ocho filas: algunas ediciones lo ponen debajo del pie de la página anterior.
TITULO = 8
DEL_ANUARIO = re.compile(r"precio promedio en chacra mensual (?:de(?:l)? )?(.*?),? segun region")
#: La unidad está en el título. Los anuarios de 2017 a 2019 la abrevian de dos maneras.
POR_KILO = re.compile(r"soles por kilogramo|soles/kg|s/ (?:x|por) kg")
#: Soles por kilo. El 0, que es «no hubo precio», queda fuera aquí. Lo más alto que se cree es 19,9 por el ajo de 2024; los dos que pasan de 30 son arroz a 41,8 y naranja a 39.
CREIBLE = (0.03, 30.0)
LUGARES = {midagri.LIMA_REGION: "15"}
#: «1501» es Lima Metropolitana: casi no cosecha, y en la mayoría de los meses no tiene precio.
FUERA = {"1501"}
Libro = list[tuple[str, midagri.Filas]]
#: La fila nacional de los dos cuadros de una edición coincide casi entera: en 91 de 92 ediciones, 93 de cada 100 precios o más; en la otra, 79. La que traía otro mes, 2.
IGUAL, COINCIDE = 0.005, 0.5
#: Desde cuántos pares se puede decir que un cuadro o una región está mal.
PARES = 8
#: Una región está mal si la mediana de sus alimentos es 1,7 veces la de sus doce meses anteriores. Entre 2 135 regiones y meses buenos, lo más alto fue 1,45 y lo más
#: bajo 0,74; la única mala dio 2,35.
SALTO = 1.7
#: Un precio está mal si saltó cinco veces más que el mismo alimento en las demás regiones: de 15 así, un año después el MIDAGRI corrigió 14. Los que caen igual de fuerte se
#: dejan: la mitad era verdad.
SUELTO = 5.0
#: La cifra de un año después cambia más de 10 % en a lo sumo 15 de cada 100 precios. La columna que no era de ese mes, en 59.
CAMBIA, CAMBIAN = 0.10, 0.35


#: Una región copió el mes anterior si repite, con sus cuatro decimales, la mitad de sus promedios y al menos cinco. Entre 2 179 regiones y meses buenos lo más fue uno repetido; en
#: las 15 copiadas, de 5 a 21, y en todas menos una, todos. Pasó de febrero de 2020 a mayo de 2021.
REPITE, REPETIDOS = 0.5, 5


class Precio(NamedTuple):
    alimento: str
    lugar: str
    mes: str
    """``AAAA-MM``."""
    soles: float


def _precio(alimento: str, lugar: str, mes: str, soles: float) -> Iterator[Precio]:
    if lugar not in FUERA and CREIBLE[0] <= soles <= CREIBLE[1]:
        yield Precio(alimento, LUGARES.get(lugar, lugar), mes, soles)


def _en_kilos(rotulo: str, de_donde: str) -> None:
    if not POR_KILO.search(rotulo):
        raise ValueError(f"el precio en chacra de {de_donde} ya no dice que sea por kilogramo: «{rotulo[:160]}»")


def _por_producto(filas: midagri.Filas) -> Iterator[tuple[int, str, list[object]]]:
    """Cada producto ocupa dos filas: el año anterior (0) y este (1). Solo la primera lleva el nombre."""
    alimento = None
    for f in filas:
        nombre = midagri.limpia(f[0])
        if nombre:
            alimento = midagri.ALIMENTOS.get(nombre)
        if alimento:
            yield int(not nombre), alimento, f


def _mes_a_mes(libro: Libro, edicion: str) -> dict[tuple[int, str], float]:
    """(0 el año anterior y 1 este, alimento) → el precio nacional del mes de la edición, según el otro cuadro: el que va mes a mes."""
    mes = midagri.MESES[int(edicion[5:]) - 1]
    for filas in (f for _, f in libro if MES_A_MES.search(midagri.titulo(f, TITULO))):
        for columna in (j for j, c in enumerate(_cabecera(filas)) if c[:3] == mes):
            return {(orden, alimento): float(f[columna]) for orden, alimento, f in _por_producto(filas) if isinstance(f[columna], (int, float))}
    return {}


def _cabecera(filas: midagri.Filas) -> list[str]:
    return next(([midagri.limpia(c) for c in f] for f in filas[:12] if f and midagri.limpia(f[0]) == "productos"), [])


def _de_ese_mes(regiones: list[tuple[str, int, str, float]], libro: Libro, edicion: str) -> None:
    """La fila nacional del cuadro por región tiene que ser la del mes en el otro cuadro. El título no sirve para saberlo: el de abril de 2022 decía abril y el cuadro
    era el de marzo, y el de septiembre de 2026 decía «enero 2025 - setiembre 2026» y el cuadro era el de septiembre."""
    pais = _mes_a_mes(libro, edicion)
    pares = [(soles, pais[orden, alimento]) for lugar, orden, alimento, soles in regiones if lugar == "PE" and (orden, alimento) in pais]
    if len(pares) < PARES:
        raise ValueError(f"el boletín {edicion} no trae el cuadro mes a mes, y sin él no se sabe de qué mes es el cuadro por región")
    iguales = sum(abs(a - b) <= IGUAL * b for a, b in pares) / len(pares)
    if iguales < COINCIDE:
        raise ValueError(f"el cuadro por región del boletín {edicion} es de otro mes: solo {iguales:.0%} de su fila nacional es la de ese mes en el cuadro mes a mes")


def boletin(edicion: str, libro: Libro) -> list[Precio]:
    """El mes de la edición y el mismo mes del año anterior."""
    filas = next((f for _, f in libro if CUADRO.search(midagri.titulo(f, TITULO)) and any(midagri.por_region(f))), None)  # el índice también lo nombra
    if filas is None:
        raise ValueError(f"el boletín {edicion} no trae el cuadro del precio en chacra por región")
    _en_kilos(midagri.titulo(filas, TITULO), f"el boletín {edicion}")
    regiones = list(midagri.por_region(filas))
    _de_ese_mes(regiones, libro, edicion)
    return [p for lugar, orden, alimento, soles in regiones for p in _precio(alimento, lugar, siguiente(edicion, 0 if orden else -12), soles)]


def anuario(anio: int, libro: Libro) -> list[Precio]:
    sale = []
    for rotulo, cabecera, filas in (c for _, hoja in libro for c in midagri._cuadros_del_anuario(hoja)):
        m = DEL_ANUARIO.search(rotulo)
        if alimento := midagri.ALIMENTOS.get(m[1].strip()) if m else None:
            _en_kilos(rotulo, f"el anuario {anio}")
            sale += [p for lugar, mes, soles in midagri._valores_del_anuario(cabecera, filas) for p in _precio(alimento, lugar, f"{anio}-{mes:02d}", soles)]
    return sale


# --- Los errores de armado ---------------------------------------------------------------------------------------------------

Precios = dict[tuple[str, str], float]
"""(alimento, lugar) → soles, de un mismo mes."""


def _del_mes(precios: Iterable[Precio], mes: str) -> Precios:
    return {p[:2]: p.soles for p in precios if p.mes == mes}


def _cambian(despues: Precios, antes: Precios) -> float:
    """Qué parte de los precios cambió más de 10 % entre las dos cifras de un mismo mes. Con pocos pares no se dice nada malo."""
    pares = [(v, antes[k]) for k, v in despues.items() if k in antes]
    return sum(abs(a / b - 1) > CAMBIA for a, b in pares) / len(pares) if len(pares) >= PARES else 0.0


def _veces(ahora: Precios, antes: list[Precios]) -> Precios:
    """Cada precio, en veces la mediana de su propio pasado. Hacen falta tres meses: con uno, no se sabe cuál de los dos está mal."""
    pasado = {clave: [m[clave] for m in antes if clave in m] for clave in ahora}
    return {clave: ahora[clave] / median(p) for clave, p in pasado.items() if len(p) >= 3}


def _medianas(veces: Precios, parte: int, pares: int) -> dict[str, float]:
    """La mediana de cada alimento (``parte`` 0) o de cada lugar (1)."""
    grupos = defaultdict(list)
    for clave, v in veces.items():
        grupos[clave[parte]].append(v)
    return {g: median(x) for g, x in grupos.items() if len(x) >= pares}


def _sueltos(veces: Precios) -> Iterator[tuple[str, str]]:
    """Los que saltaron solos, mientras el mismo alimento no se movía en las demás regiones."""
    usual = _medianas(veces, 0, 1)
    return (c for c, v in sorted(veces.items()) if v >= SUELTO * usual[c[0]])


def _es_promedio(soles: float) -> bool:
    """Con más de dos decimales salió de juntar varios informes. Un precio redondo puede repetirse de verdad: lo hace uno de cada cinco, también en la cifra de cierre."""
    return round(soles, 2) != round(soles, 4)


def _promedios(precios: Precios, claves: Iterable[tuple[str, str]]) -> Counter:
    """Cuántos hay en cada región."""
    return Counter(c[1] for c in claves if _es_promedio(precios[c]))


def _repetidos(ahora: Precios, mes_antes: Precios) -> set[tuple[str, str]]:
    """Los que solo repiten el mes anterior, en las regiones que copiaron. No son un precio que no se movió: nadie lo midió. Lo que la región sí cambió, queda."""
    juntos = ahora.keys() & mes_antes.keys()
    iguales = {c for c in juntos if ahora[c] == mes_antes[c]}
    pares, suyos = _promedios(ahora, juntos), _promedios(ahora, iguales)
    copiaron = {lugar for lugar, n in suyos.items() if n >= max(REPETIDOS, REPITE * pares[lugar])}
    return {c for c in iguales if c[1] in copiaron}


def _malos(ahora: Precios, antes: list[Precios], mes: str, primera: bool) -> tuple[set[tuple[str, str]], list[str]]:
    """Los precios que no se usan y por qué. Los sueltos se miran solo en la primera cifra: si un año después el MIDAGRI sigue diciendo lo mismo, lo está confirmando."""
    veces = _veces(ahora, antes)
    regiones = {lugar: v for lugar, v in _medianas(veces, 1, PARES).items() if not 1 / SALTO <= v <= SALTO}
    avisos = [f"en {lugar} casi todos los precios de {mes} son {v:.2f} veces los de los meses anteriores; no se usan" for lugar, v in sorted(regiones.items())]
    sueltos = [*_sueltos({c: v for c, v in veces.items() if c[1] not in regiones})] if primera else []
    avisos += [f"{alimento} en {lugar}, {mes}: {ahora[alimento, lugar]:.2f} soles son {veces[alimento, lugar]:.1f} veces lo suyo, y en las demás regiones no; no se usa" for alimento, lugar in sueltos]
    return {c for c in ahora if c[1] in regiones} | set(sueltos), avisos


def _sin_malos(edicion: str, precios: list[Precio], meses: dict[str, Precios]) -> tuple[dict[str, Precios], list[str]]:
    """Las dos columnas de una edición, la de hace un año y la suya."""
    quedan, avisos = {}, []
    for mes in (siguiente(edicion, -12), edicion):
        suyos = _del_mes(precios, mes)
        malos, dichos = _malos(suyos, _anteriores(meses, mes), mes, mes == edicion)
        quedan[mes] = {c: v for c, v in suyos.items() if c not in malos}
        avisos += [f"{edicion}: {d}" for d in dichos]
    return quedan, avisos


def _dice_copias(edicion: str, copias: set[tuple[str, str]]) -> list[str]:
    cuantas = Counter(lugar for _, lugar in copias)
    return [f"{edicion}: {lugar} repite {n} precios del mes anterior: nadie los midió; no se usan" for lugar, n in sorted(cuantas.items())]


def sin_errores(boletines: dict[str, list[Precio]]) -> tuple[dict[str, list[Precio]], list[str]]:
    """Los boletines sin lo que está mal armado, y una línea por cada cosa que se quitó. Solo mira ediciones anteriores: el día que sale una se decide igual."""
    buenos: dict[str, list[Precio]] = {}
    avisos: list[str] = []
    meses: dict[str, Precios] = {}
    crudos = {edicion: _del_mes(precios, edicion) for edicion, precios in boletines.items()}
    for edicion, precios in sorted(boletines.items()):
        hace_un_anio, (quedan, dichos) = siguiente(edicion, -12), _sin_malos(edicion, precios, meses)
        copias = _repetidos(crudos[edicion], crudos.get(siguiente(edicion, -1), {}))
        quedan[edicion] = {c: v for c, v in quedan[edicion].items() if c not in copias}
        avisos += dichos + _dice_copias(edicion, copias)
        if (cambian := _cambian(quedan[hace_un_anio], meses.get(hace_un_anio, {}))) > CAMBIAN:
            avisos.append(f"{edicion}: la columna de {hace_un_anio} no se parece a lo que se publicó ese mes ({cambian:.0%} cambia más de 10 %); no se usa")
            quedan[hace_un_anio] = {}
        buenos[edicion] = [Precio(*clave, mes, soles) for mes, suyos in quedan.items() for clave, soles in suyos.items()]
        meses = {hace_un_anio: quedan[hace_un_anio], **meses, edicion: quedan[edicion]}
    return buenos, avisos


def _anteriores(meses: dict[str, Precios], mes: str) -> list[Precios]:
    return [meses[m] for k in range(-12, 0) if (m := siguiente(mes, k)) in meses]


# --- Las series --------------------------------------------------------------------------------------------------------------

def series(boletines: dict[str, list[Precio]], anuarios: Iterable[Precio]) -> Iterator[Fila]:
    """Cada cifra con el día en que se supo. Para la de cierre manda el anuario."""
    cierre: dict[tuple[str, str, str], tuple[float, str]] = {}
    for edicion, precios in sorted(boletines.items()):
        for p in precios:
            if p.mes == edicion:
                yield _fila("precio-chacra", p, publicado(edicion))
            else:
                cierre[p[:3]] = p.soles, publicado(edicion)
    for p in anuarios:
        cierre[p[:3]] = p.soles, publicado(siguiente(p.mes, 12)) if p.mes >= "2018-01" else SUBIDO_ANUARIO
    for clave, (soles, dia) in sorted(cierre.items()):
        yield _fila("precio-chacra-cierre", Precio(*clave, soles), dia)


def _fila(grupo: str, p: Precio, dia: str) -> Fila:
    return Fila(f"{grupo}.{p.alimento}", p.lugar, date.fromisoformat(f"{p.mes}-01"), round(p.soles, 4), date.fromisoformat(dia))
