"""Emergencias por lluvia, inundación, huaico, frío, sequía, viento e incendio, y las hectáreas que dañaron, del registro del INDECI (SINPAD).

Sale del catálogo del observatorio (``public/assets/historico/eventos.zip``), que guarda una fila por emergencia con su fecha y su código, y no cuándo la
registraron. Ese día se estima con el código, que corre: si los cien códigos anteriores ya traen emergencias del 14, esta no se registró antes del 14. Cuando un
reporte del COEN la nombra antes, vale la fecha del reporte.

Dos cuentas por semana, y no son intercambiables:

* ``emergencia.<tipo>``: las que ya estaban registradas el miércoles de la semana siguiente. Es lo que habría visto quien pronosticaba. Desde 2021: antes, la
  mitad de una semana se registraba después.
* ``emergencia-final.<tipo>``: todas. Solo para medir efectos del pasado.

Un cero quiere decir que **el INDECI no registró** ninguna esa semana en ese departamento, no que no la hubo.

**La cuenta no mide el tamaño del golpe**: una emergencia es un distrito y un peligro, y cada año se registran más. La semana del 6 de marzo de
2023, con el ciclón Yaku, la región de Lima tuvo 12 huaicos registrados, menos que en once semanas de 2025 y 2026, y perdió más cultivo que en ninguna otra. Para el tamaño, ``cultivo-danado.<tipo>``.
"""

from __future__ import annotations

import csv
import math
import re
from bisect import bisect_left, insort
from collections import Counter, deque
from datetime import date, timedelta
from itertools import product
from typing import Iterable, Iterator, NamedTuple

from .datos_base import PAIS, Fila, codigo, departamentos, lunes

DESDE = date(2019, 1, 7)  # el primer lunes
#: La primera semana en que el registro al miércoles siguiente ya trae 99 de cada 100.
A_TIEMPO = date(2021, 1, 4)
#: El día en que se cosechó el catálogo: antes de él no hay cómo saber qué decía la cuenta final.
COSECHA = date(2026, 10, 27)
#: Desde esta semana el catálogo ya no trae la evaluación de daños del INDECI, y casi no hay hectáreas que no sean de incendios.
SIN_HECTAREAS = date(2026, 5, 4)
SABIDO = timedelta(days=9)  # del lunes de la semana al miércoles de la siguiente
VECINOS, CASI_TODOS = 100, 0.95
#: Una emergencia que dice haber dañado más de esta parte de su distrito entero, cerros y casas incluidos, es un error de tipeo o suma otra cosa.
MAS_QUE_EL_DISTRITO = 0.7

_TIPOS = {"lluvia": "Lluvias intensas", "inundacion": "Inundacion fluvial|Inundacion|Inundacion pluvial|Desborde de rio",
          "huaico": "Huayco/Alud|Deslizamiento|Erosion", "frio": "Helada/Friaje|Nevada|Granizada", "sequia": "Sequias",
          "incendio": "Incendio forestal", "viento": "Vientos fuertes", "tormenta": "Tormenta|Tormenta electrica"}
TIPOS = {nombre: tipo for tipo, nombres in _TIPOS.items() for nombre in nombres.split("|")}
#: Lo que no toca ni un campo ni una carretera de las cadenas.
FUERA = {"Oleaje anomalo", "Ola de calor"}
#: «…-740-25-03-2019-coen-indeci-…», o «…-844-22-8-2019-…»; a ocho les falta el segundo guion.
ENLACE = re.compile(r"-(\d{1,2})-(\d{1,2})-?(20\d\d)-")


class Emergencia(NamedTuple):
    codigo: int
    fecha: date
    registrada: date
    tipo: str
    lugar: str
    hectareas: float | None


# --- Leer -----------------------------------------------------------------------------------------------------------------

def _reporte(enlaces: str, fecha: date) -> date | None:
    """La fecha del primer reporte del COEN que la nombra, según la dirección del reporte. Una anterior a la emergencia no es de ella."""
    dias = []
    for dia, mes, anio in ENLACE.findall(enlaces):
        try:
            dias.append(date(int(anio), int(mes), int(dia)))
        except ValueError:  # «-14-74-2023-» no es una fecha
            continue
    return min((d for d in dias if d >= fecha), default=None)


def _tipo(nombre: str) -> str | None:
    if nombre in FUERA:
        return None
    if nombre not in TIPOS:
        raise ValueError(f"el catálogo trae un peligro que no se sabe dónde poner: «{nombre}». Va en TIPOS o en FUERA")
    return TIPOS[nombre]


def _filas(lineas: Iterable[str]) -> Iterator[tuple[int, date, date | None, dict]]:
    """(código, fecha, reporte, fila) de las emergencias del SINPAD, en el orden en que se registraron."""
    suyas = ((int(x["IdFuente"]), date.fromisoformat(x["Date"]), x) for x in csv.DictReader(lineas) if x["Origen"] == "sinpad")
    for numero, fecha, x in sorted(suyas, key=lambda t: t[0]):
        yield numero, fecha, _reporte(x["FuentesAdicionales"], fecha), x


def _registrada(fechas: list[date], fecha: date, reporte: date | None) -> date:
    """El día en que se registró, según las fechas de los códigos anteriores. Nunca antes de la emergencia ni después del reporte que la nombra."""
    hasta = fechas[min(len(fechas) - 1, int(CASI_TODOS * len(fechas)))]
    return min(max(hasta, fecha), reporte or date.max)


def lee(lineas: Iterable[str]) -> Iterator[Emergencia]:
    """Las emergencias desde 2019. Las anteriores solo sirven para fechar el registro de las primeras."""
    cola: deque[date] = deque()
    orden: list[date] = []
    for numero, fecha, reporte, x in _filas(lineas):
        cola.append(fecha)
        insort(orden, fecha)
        if len(cola) > VECINOS:
            orden.pop(bisect_left(orden, cola.popleft()))
        tipo = _tipo(x["DangerType"])
        if tipo and fecha >= DESDE:
            ha = x["HectareasCultivo"]
            yield Emergencia(numero, fecha, _registrada(orden, fecha, reporte), tipo, x["Ubigeo"], float(ha) if ha else None)


# --- Contar ---------------------------------------------------------------------------------------------------------------

def _semanas(desde: date, hasta: date) -> Iterator[date]:
    while desde < hasta:
        yield desde
        desde += timedelta(days=7)


def _rellena(serie: str, cuenta: Counter, desde: date, hasta: date, publicado: date | None) -> Iterator[Fila]:
    """Cada tipo, departamento y semana, con cero donde no se registró nada; y el país."""
    for tipo in _TIPOS:
        for semana in _semanas(desde, hasta):
            sale = publicado or semana + SABIDO
            total = 0.0
            for dep in departamentos():
                valor = cuenta[tipo, dep, semana]
                total += valor
                yield Fila(f"{serie}.{tipo}", dep, semana, valor, sale)
            yield Fila(f"{serie}.{tipo}", PAIS, semana, total, sale)


def semanas(emergencias: Iterable[Emergencia]) -> Iterator[Fila]:
    """Cuántas por semana, tipo y departamento: las sabidas a tiempo y todas. Solo semanas que el catálogo alcanzó a ver completas."""
    sabidas, todas = Counter(), Counter()
    for e in emergencias:
        clave = (e.tipo, e.lugar[:2], lunes(e.fecha))
        todas[clave] += 1
        sabidas[clave] += e.registrada < clave[2] + SABIDO
    hasta = COSECHA - SABIDO + timedelta(days=1)
    yield from _rellena("emergencia", sabidas, A_TIEMPO, hasta, None)
    yield from _rellena("emergencia-final", todas, DESDE, hasta, COSECHA)


def areas(limites: dict) -> dict[str, float]:
    """Hectáreas de cada distrito, de los límites del INDECI (``enso/data/limites-ign.json.gz``: grados por ``scale``, con x e y seguidas en cada anillo)."""
    return {u: sum(_anillo(r, limites["scale"]) * (-1 if k else 1) for p in d["polys"] for k, r in enumerate(p)) for u, d in limites["districts"].items()}


def _anillo(r: list[int], escala: int) -> float:
    """La fórmula del agrimensor, con el grado de longitud encogido a esa latitud. Un grado tiene 111,3 km a lo ancho, en el Ecuador, y 110,6 a lo alto."""
    puntos = list(zip(r[::2], r[1::2]))
    doble = sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(puntos, puntos[1:] + puntos[:1]))
    latitud = sum(y for _, y in puntos) / len(puntos) / escala
    return abs(doble) / 2 * 111_320 * 110_640 / escala ** 2 * math.cos(math.radians(latitud)) / 10_000


def creible(e: Emergencia, area: dict[str, float]) -> bool:
    """Las hectáreas de un incendio son casi todas de monte, no de cultivo; y las que pasan del tamaño del distrito no existen."""
    return e.hectareas is not None and e.tipo != "incendio" and e.hectareas <= MAS_QUE_EL_DISTRITO * area[e.lugar]


def hectareas(emergencias: Iterable[Emergencia], area: dict[str, float]) -> Iterator[Fila]:
    """Hectáreas de cultivo afectadas o perdidas que el INDECI anotó: un piso, porque solo una emergencia de cada ocho las trae.

    Si hubo emergencias y ninguna trae hectáreas, no se sabe cuánto fue y la semana no sale. El cero es de una semana sin emergencias de ese tipo. El día en que
    se supo cada cifra no está en ninguna parte: sirve para medir el pasado, no para pronosticar."""
    suma, hubo = Counter(), set()
    for e in emergencias:
        clave = (e.tipo, e.lugar[:2], lunes(e.fecha))
        hubo.add(clave)
        if creible(e, area):
            suma[clave] += e.hectareas
    todas = product((t for t in _TIPOS if t != "incendio"), departamentos(), _semanas(DESDE, SIN_HECTAREAS))
    yield from (Fila(f"cultivo-danado.{c[0]}", c[1], c[2], suma[c], COSECHA) for c in todas if suma[c] or c not in hubo)


# --- El seguro agrícola ------------------------------------------------------------------------------------------------------

#: Última modificación del conjunto de datos: no guarda versiones, así que ninguna cifra se conoce de antes.
SEGURO_PUBLICADO = date(2026, 8, 24)
CAMPOS = {"hectareas_indemnizadas": "seguro-agricola.indemnizadas", "superficie_asegurada": "seguro-agricola.aseguradas"}


def _numero(texto: str) -> float:
    return float(texto.replace("S/", "").replace(",", "").strip())


def seguro(lineas: Iterable[str]) -> Iterator[Fila]:
    """Hectáreas aseguradas e indemnizadas del Seguro Agrícola Catastrófico (MIDAGRI), por departamento y campaña: ``fecha`` es el 1 de agosto en que empieza.

    Hasta 2019-2020 cubría de 7 a 14 departamentos: los demás no salen, porque no tener seguro no es no tener daño."""
    for x in csv.DictReader(lineas, delimiter=";"):
        lugar = codigo(x["departamento"])
        if lugar is None:
            raise ValueError(f"el seguro agrícola trae un departamento que no existe: «{x['departamento']}»")
        for campo, serie in CAMPOS.items():
            yield Fila(serie, lugar, date(int(x["campania_agricola"][:4]), 8, 1), _numero(x[campo]), SEGURO_PUBLICADO)
