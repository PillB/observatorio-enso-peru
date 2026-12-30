"""Cuántos avisos de lluvia del SENAMHI empezaron cada día desde el 1 de noviembre, y qué días hubo alguno en rojo.

La fila ``avisos-lluvia:PE`` dice cuántos rigen hoy. Sumar ese número cada día contaría tres veces un aviso de tres días. Aquí cada
aviso se anota una vez, con el día en que empieza y sus días en rojo, y con eso se arman dos cuentas (``acumula``):

* ``nuevos``: los que empezaron ese día. Una ampliación lleva otro número y cuenta como otro aviso.
* ``rojos``: 1 si ese día algún aviso tuvo una zona de nivel 4, y 0 si no. Un día en naranja no se cuenta: del 1 de noviembre al 28 de
  diciembre de 2026 los hubo, o en rojo, 57 de 58 días, y así no distinguiría nada.

Un día que el SENAMHI canceló o reemplazó no cuenta; un aviso con todos sus días así, tampoco. Los que empezaron antes de que el Tablero los
guardara están en ``avisos-lluvia-referencia.json``, leídos una vez de la misma capa y con esta misma regla. Lo que se lee cada hora los reemplaza.

Un número que no se leyó no es un cero: mientras falte alguno (``pendientes``) no se arma ninguna cuenta nueva.
"""

from __future__ import annotations

import json
from collections import Counter
from datetime import date, datetime, timedelta
from functools import lru_cache
from pathlib import Path
from typing import Optional

from .ext_base import LIMA

DATOS = Path(__file__).resolve().parents[3] / "data" / "tablero" / "avisos-lluvia-referencia.json"
FILA, MEMORIA = "avisos-lluvia:PE", "avisos-dias"
INICIO = date(2026, 11, 1)
ROJO = 3


@lru_cache(maxsize=1)
def referencia() -> dict[str, dict]:
    return json.loads(DATOS.read_text(encoding="utf-8"))["avisos"]


def _referencia_hasta() -> int:
    """El último número que trae el archivo. Los anteriores que no trae no son de lluvia o quedaron cerrados; los siguientes hay que leerlos."""
    return max((int(k.partition("-")[2]) for k in referencia()), default=0)


def _dias(m: dict) -> list[date]:
    """Los días de Lima que toca un mapa."""
    a, b = m["from"].astimezone(LIMA).date(), m["until"].astimezone(LIMA).date()
    return [a + timedelta(n) for n in range((b - a).days + 1)]


def resumen(maps: list[dict]) -> Optional[dict]:
    """El día en que empieza y sus días en rojo; nada si no hay mapas de lluvia o el SENAMHI los cerró todos."""
    rigen = [m for m in maps if not m["closed"]]
    if not rigen:
        return None
    return {"desde": min(m["from"] for m in maps).astimezone(LIMA).date().isoformat(),
            "rojos": sorted({d.isoformat() for m in rigen if ROJO in m["ranks"] for d in _dias(m)})}


def anota(estado: dict, anio: int, num: int, maps: list[dict]) -> None:
    """También el que no cuenta, que queda vacío: así se sabe que se leyó."""
    estado.setdefault(MEMORIA, {})[f"{anio}-{num}"] = resumen(maps)


def anotado(estado: dict, anio: int, num: int) -> bool:
    return f"{anio}-{num}" in estado.get(MEMORIA, {})


def pendientes(estado: dict, anio: int, ultimo: int) -> list[int]:
    """Los números de la temporada que no se leyeron: con la memoria perdida, los que van de la referencia a los últimos."""
    primero = _referencia_hasta() + 1 if anio == INICIO.year else 1
    return [n for n in range(primero, ultimo + 1) if not anotado(estado, anio, n) and f"{anio}-{n}" not in referencia()]


def _serie(van: Counter, hoy: date) -> dict:
    return {"desde": INICIO.isoformat(), "dias": 1, "valores": [van[(INICIO + timedelta(n)).isoformat()] for n in range((hoy - INICIO).days)]}


def suma(estado: dict, ahora: datetime) -> None:
    """Deja las dos cuentas donde ``ext_acumulado.agrega`` las recoge. Llegan hasta ayer: hoy está a medias. Si mañana no se puede leer, quedan
    estas, y se dice cuántos días les faltan."""
    hoy, avisos = ahora.astimezone(LIMA).date(), [a for a in {**referencia(), **estado.get(MEMORIA, {})}.values() if a]
    if hoy <= INICIO:
        return
    cuentas = {"nuevos": Counter(a["desde"] for a in avisos), "rojos": Counter({d for a in avisos for d in a["rojos"]})}
    estado.setdefault("acumulado", {}).update({f"{FILA}/{que}": _serie(van, hoy) for que, van in cuentas.items()})
