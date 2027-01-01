"""Vías bloqueadas por protestas, de los reportes mensuales de conflictos sociales de la Defensoría del Pueblo.

Cada reporte trae una tabla con todas las protestas del mes: fecha, medida, quiénes, dónde y qué piden. Aquí se toman las que bloquearon una vía de
tierra. Entran las filas de esas tablas, ya sacadas del PDF, y salen los bloqueos por departamento, provincia y día.

Un cero quiere decir que **la Defensoría no registró** un bloqueo ese día en ese departamento, no que no lo hubo.
"""

from __future__ import annotations

import re
from collections import Counter
from datetime import date, timedelta
from typing import Iterable, Iterator, NamedTuple

from .datos_base import PAIS, Fila, _lugares, departamentos, ficha

FECHA = re.compile(r"(\d{1,2})\s*[/.-]\s*(\d{1,2})\s*[/.-]\s*(\d{2,4})")
BLOQUEO = re.compile(r"bloqu|bloqi|toma-de-(?:la-)?(?:carretera|via)|quema-de-llantas-y-cierre")
#: Lo que se bloquea sin cerrar una vía de tierra al comercio: un río, un tren, la puerta de una entidad o de una empresa.
OTRA_COSA = re.compile(r"fluvial|del-rio|en-el-rio|ferrea|ferrov|de-tren|(?:ingreso|entrada|acceso|puerta)s?-(?:de-ingreso-)?(?:a|al|de|del|principal)-"
                       r"(?:la-|las-|los-|una-)?(?:entidad|institucion|municipal|sede|local|campamento|central|complejo|universidad|planta|empresa|oficina|"
                       r"gobierno|hospital|aeropuerto|estadio|obra)|instalaciones|portuari")
ALIAS = {"lima-metropolitana": "lima", "lima-provincias": "lima", "provincia-constitucional-del-callao": "callao", "cercado-de-lima": "lima",
         "nasca": "nazca", "sanchez-cerro": "general-sanchez-cerro", "santa-caceres-del-peru": "santa"}


class Protesta(NamedTuple):
    fecha: date
    medida: str
    lugar: str


def _fecha(texto: str, desde: date, hasta: date) -> date | None:
    """La fecha de una fila. Una que cae fuera del mes del reporte es un error de tipeo: se corrige el mes o el año si el día alcanza para saberlo."""
    m = FECHA.fullmatch(texto)
    if not m:
        return None
    dia, mes, anio = int(m[1]), int(m[2]), int(m[3]) % 100 + 2000
    try:
        leida = date(anio, mes, dia)
    except ValueError:
        leida = None
    if leida and desde <= leida <= hasta:
        return leida
    return date(desde.year, desde.month, dia) if (desde.year, desde.month) == (hasta.year, hasta.month) and 1 <= dia <= hasta.day else None


def protestas(filas: Iterable[list], desde: date, hasta: date) -> Iterator[Protesta]:
    """Las protestas de un reporte, que cubre de ``desde`` a ``hasta``. Cada fila es la página y sus celdas; las que no son del cuadro no traen fecha."""
    for _, *celdas in filas:
        llenas = [c for c in celdas if c]
        k = next((i for i, c in enumerate(llenas) if FECHA.fullmatch(c)), None)
        fecha = _fecha(llenas[k], desde, hasta) if k is not None else None
        if fecha and len(llenas) - k >= 4:
            yield Protesta(fecha, llenas[k + 1], llenas[k + 3])


def es_bloqueo(medida: str) -> bool:
    """Si la medida cerró una vía de tierra: «Bloqueo de vías» sí; «Bloqueo del río Marañón» o «Bloqueo de ingreso a la entidad», no."""
    llana = ficha(medida)
    return bool(BLOQUEO.search(llana)) and not OTRA_COSA.search(llana)


def _provincia_sola(nombre: str, sitios: dict) -> tuple[str, ...]:
    """Una provincia sin su departamento vale si hay una sola con ese nombre."""
    hay = {c for (_, prov), c in sitios.items() if prov and prov == nombre}
    return (min(hay)[:2], *hay) if len(hay) == 1 else ()


def lugares(texto: str) -> tuple[str, ...]:
    """El departamento y la provincia de «Lampa, Puno» → ``("21", "2107")``. Vacío si no se reconoce ninguno de los dos."""
    partes = [ALIAS.get(f, f) for f in (ficha(p) for p in re.split(r"[,;/()]|\.\s", texto)) if f]
    sitios = _lugares()
    for i in range(len(partes) - 1, -1, -1):
        if (dep := sitios.get((partes[i], ""))):
            return dep, *_provincias(partes[:i], partes[i], sitios)
    return _provincia_sola(partes[-1], sitios) if partes else ()


def _provincias(antes: list[str], dep: str, sitios: dict) -> tuple[str, ...]:
    """La provincia va justo antes del departamento. «Chumbivilcas y Espinar» son dos."""
    if not antes:
        return ()
    if (una := sitios.get((dep, antes[-1]))):
        return (una,)
    return tuple(sorted({c for p in re.split(r"-y-|-e-", antes[-1]) if (c := sitios.get((dep, p)))}))


def bloqueos(hechos: Iterable[Protesta], desde: date, hasta: date, publicado: date) -> Iterator[Fila]:
    """Las series de un reporte: en cada departamento y en el país, todos los días, con cero; en cada provincia, solo los días con bloqueo."""
    cuenta: Counter = Counter()
    for h in hechos:
        if es_bloqueo(h.medida):
            cuenta.update({(sitio, h.fecha) for sitio in (PAIS, *lugares(h.lugar))})
    for i in range((hasta - desde).days + 1):
        dia = desde + timedelta(days=i)
        yield from (Fila("via.bloqueos", sitio, dia, cuenta.pop((sitio, dia), 0), publicado) for sitio in (PAIS, *departamentos()))
    yield from (Fila("via.bloqueos", sitio, dia, n, publicado) for (sitio, dia), n in cuenta.items())
