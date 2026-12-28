"""El GeoServer del SENAMHI con las capas archivadas el 24-12-2026: SONICS (crecidas) y SILVIA (deslizamientos)."""

from __future__ import annotations

import gzip
import json
from collections.abc import Callable
from datetime import date, timedelta
from pathlib import Path

import httpx

FIX = Path(__file__).parent / "fixtures" / "tablero" / "prospectiva"
ARCHIVO = date(2026, 12, 24)
#: Qué archivo hace de cada capa.
CAPAS = (("cuencas", "silvia-1"), ("EESS", "sonics-eess-01"), ("VIAL", "sonics-vial-01"), ("SONICS-PRON", "sonics-rios-01"))


def capa(nombre: str) -> bytes:
    return gzip.decompress((FIX / f"{nombre}.json.gz").read_bytes())


def senamhi(cambia: Callable | None = None, hoy: date = ARCHIVO) -> Callable[[str], bytes]:
    """La fecha de cada capa se corre un día por número, como en la real. ``hoy``: el día en que se hace de cuenta que se leyeron;
    ese día la primera capa de SONICS era de la víspera."""
    def pide(direccion):
        nombre_capa = httpx.URL(direccion).params["typeName"]
        k = int("".join(c for c in nombre_capa if c.isdigit())[-1])
        if "cuencas" in nombre_capa:
            k = int(nombre_capa.split("prono")[1][0])
        nombre = next(n for clave, n in CAPAS if clave in nombre_capa)
        doc = json.loads(capa(nombre))
        inicio = hoy if nombre == "silvia-1" else hoy - timedelta(days=1)
        for f in doc["features"]:
            if "fecha" in f["properties"]:
                f["properties"]["fecha"] = f"{inicio + timedelta(days=k - 1)}Z"
        if cambia:
            doc = cambia(nombre_capa, k, doc)
        return json.dumps(doc).encode()
    return pide
