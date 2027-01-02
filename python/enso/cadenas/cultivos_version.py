"""Qué versión del satélite de lluvia (IMERG) está saliendo, según el catálogo de la NASA.

La lluvia de hoy se compara con la de antes, y eso solo vale si las dos salen de la misma versión. La definitiva de la 07 terminó el 30 de setiembre de 2025; desde entonces
todo es la rápida, y en un verano lluvioso de la costa norte la rápida puede dar casi el doble. La NASA anunció la versión 08 para «no antes del invierno de 2026», y el
archivo que se lee no dice de cuál es: el catálogo sí, en el nombre de cada día (``3B-DAY-L.MS.MRG.3IMERG.20261230-….V07C.nc4``).

Si el catálogo no contesta, la lluvia sigue: no poder preguntar no es un cambio.
"""

from __future__ import annotations

import json
import re
from datetime import date, timedelta
from typing import Callable, Optional

from enso.tablero.alimentos_refresco import Falla

#: La de la historia con que se compara (``clima-inicio.csv.gz``, ``lluvia-que-hace-dano.json``, ``limon-lluvia.json``). Se cambia a la vez que ellas.
VERSION = "07"
#: Los días que se miran: la rápida tarda uno o dos.
RECIENTES = timedelta(days=10)
CATALOGO = "https://cmr.earthdata.nasa.gov/search/granules.json?short_name=GPM_3IMERGDL&sort_key=-start_date&page_size=100&temporal={}T00:00:00Z,{}T23:59:59Z"
_NOMBRE = re.compile(r"\.3IMERG\.(\d{8})-.*\.V(\d\d)([A-Z]?)\.")
SIN_COMPROBAR = "versión sin comprobar"
Trae = Callable[[str], Optional[bytes]]


def _versiones(crudo: bytes) -> dict[str, str]:
    """Versión con su letra → el último día que tiene."""
    sale: dict[str, str] = {}
    for x in json.loads(crudo)["feed"]["entry"]:
        dia, version, letra = _NOMBRE.search(x["title"]).groups()
        sale[version + letra] = max(dia, sale.get(version + letra, ""))
    return sale


def version(trae: Trae, hoy: date) -> str:
    """La del último día, con su letra: «07C». Lanza ``Falla`` si en los últimos días salió otra que no sea la ``VERSION``."""
    try:
        hay = _versiones(trae(CATALOGO.format(hoy - RECIENTES, hoy)))
    except (OSError, RuntimeError, ValueError, LookupError, TypeError, AttributeError):
        return SIN_COMPROBAR
    if otras := sorted(v for v in hay if v[:2] != VERSION):
        raise Falla("forma", f"NASA IMERG: salió la versión {otras[-1]} y las cantidades con que se compara son de la {VERSION}. Hay que rehacerlas (docs/tablero/cadenas/cultivos.md, «Las dos versiones del satélite»)")
    return max(hay, key=hay.get, default=SIN_COMPROBAR)
