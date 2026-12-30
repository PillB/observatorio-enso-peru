"""En qué estado está cada entrada de un departamento, según los tramos que el MTC da hoy por cerrados o restringidos.

Una entrada es una ruta nacional que cruza el límite entre dos departamentos. ``datos/entradas_trazos.json`` trae su camino por rutas
nacionales, entre las capitales de las dos provincias que une. Un tramo afectado cuenta en ella si su punto cae sobre ese camino. El
distrito solo no basta: el corte de Quebrada Honda está en Atico, por donde pasa la entrada de Nazca, y no la corta.
"""

from __future__ import annotations

import json
import math
import re
from datetime import date
from functools import lru_cache
from pathlib import Path

from .ext_base import FuenteCaida

TRAZOS = Path(__file__).with_name("datos") / "entradas_trazos.json"
#: A cuántos metros del camino puede caer el punto de un tramo, si la ruta que escribe el MTC es una de las del camino.
CERCA = 500
#: Y si la ruta es otra. El 30 de diciembre de 2026 el reporte dio Chala en la PE-1N y es la PE-1S: su punto cae a 12 m del camino.
ENCIMA = 100
GRADO = 111_195
ESTADOS = ("abierta", "restringida", "cerrada")
_NIVEL = {"interrumpido": 2, "restringido": 1}


def ruta(codigo: str) -> str:
    """«PE-06A» y «PE-6A» son la misma."""
    return re.sub(r"^(PE-)?0?", "PE-", codigo.strip().upper())


@lru_cache(maxsize=1)
def trazos() -> list[dict]:
    return json.loads(TRAZOS.read_text(encoding="utf-8"))["entradas"]


def _al_segmento(a: tuple, b: tuple) -> float:
    """Distancia del origen al segmento ``ab``."""
    dx, dy = b[0] - a[0], b[1] - a[1]
    largo = dx * dx + dy * dy
    t = min(1.0, max(0.0, -(a[0] * dx + a[1] * dy) / largo)) if largo else 0.0
    return math.hypot(a[0] + t * dx, a[1] + t * dy)


def distancia(punto: tuple[float, float], linea: list) -> float:
    """Metros de un punto (longitud, latitud) a una línea. En estas distancias la Tierra es plana."""
    lon, lat = punto
    ancho = GRADO * math.cos(math.radians(lat))
    en_metros = [((x - lon) * ancho, (y - lat) * GRADO) for x, y in linea]
    return min(map(_al_segmento, en_metros, en_metros[1:]), default=math.inf)


def toca(tramo: dict, entrada: dict) -> bool:
    """¿El punto del tramo cae sobre el camino de la entrada?"""
    return any(distancia(tramo["punto"], x["puntos"]) <= (CERCA if tramo["ruta"] in x["rutas"] else ENCIMA) for x in entrada["lineas"])


def _punto(fila: dict) -> tuple[float, float] | None:
    try:
        lon, lat = float(fila["longitud"]), float(fila["latitud"])
    except ValueError:
        return None
    return (lon, lat) if -82 < lon < -68 and -19 < lat < 1 else None


def tramos(filas: list[dict]) -> tuple[list[dict], list[str]]:
    """(tramos con su punto, códigos de los cerrados que no lo traen). Uno restringido sin punto no cambia lo que se dice."""
    if filas and not {"latitud", "longitud"} <= set(filas[0]):
        raise FuenteCaida("la tabla de vías ya no trae las coordenadas")
    con = [{"codigo": f["codigo"], "ruta": ruta(f["ruta"]), "estado": f["estado"], "punto": _punto(f)} for f in filas]
    return [t for t in con if t["punto"]], [t["codigo"] for t in con if not t["punto"] and t["estado"] == "interrumpido"]


def estados(afectados: list[dict]) -> dict[tuple, str]:
    """Entrada → su estado: el peor de los tramos que caen en ella."""
    return {_clave(e["departamentos"], e["ruta"], e["tramo"]): ESTADOS[max((_NIVEL[t["estado"]] for t in afectados if toca(t, e)), default=0)]
            for e in trazos()}


def _clave(departamentos, codigo: str, tramo) -> tuple:
    return frozenset(departamentos), codigo, frozenset(tramo)


def _con_estado(d: dict, hoy: dict[tuple, str]) -> dict:
    entradas = []
    for e in d["acceso"]["entradas"]:
        clave = _clave((d["codigo"], e["desde"]), e["ruta"], e["tramo"])
        if clave not in hoy:
            raise FuenteCaida(f"no hay camino para la entrada {e['ruta']}, {' a '.join(e['tramo'])}")
        entradas.append({**e, "estado": hoy[clave]})
    peor = {estado: -n for n, estado in enumerate(ESTADOS)}
    return {**d, "acceso": {**d["acceso"], "entradas": sorted(entradas, key=lambda e: peor[e["estado"]])}}


def al_dia(doc: dict, afectados: list[dict], dia: str) -> dict:
    """El documento de la página con las vías del reporte de ``dia``. Uno más viejo que el que ya trae no lo cambia."""
    suya = next(f for f in doc["fuentes"] if f["id"] == "acceso")
    if date.fromisoformat(dia) < date.fromisoformat(suya["datosHasta"]):
        raise FuenteCaida(f"el reporte es del {dia} y la página ya tiene el del {suya['datosHasta']}")
    hoy = estados(afectados)
    return {**doc, "fuentes": [{**f, "datosHasta": dia} if f is suya else f for f in doc["fuentes"]],
            "departamentos": [_con_estado(d, hoy) for d in doc["departamentos"]]}
