"""Respuestas reales del SENAMHI, del satélite y del IDEAM para las pruebas del control de pluviómetros.

- `capas-senamhi-2026-12-24.json.gz`: las 31 capas tal como estaban el 25-12-2026 a las 02:15 UTC, sin el número interno.
- `satelite-diario-2026-12.npz`: CMORPH2 sumado por día y recortado al Perú, del 5 al 23 de diciembre de 2026.
- `cmorph2-media-hora.nc`: un archivo de media hora recortado con dos celdas de margen y sus atributos originales.
- `ideam-valle-del-cauca.npz`: 94 pluviómetros del IDEAM (Colombia, CC BY-SA 4.0) durante 200 días.
"""

from __future__ import annotations

import copy
import gzip
import json
from datetime import date, datetime, timezone
from functools import lru_cache
from pathlib import Path

import numpy as np
import pytest

from enso.estaciones import lluvia, revisa, satelite

FIX = Path(__file__).parent / "fixtures" / "estaciones"
AHORA = datetime(2026, 12, 25, 2, 15, tzinfo=timezone.utc)   # 24 de diciembre, 21:15 en Lima
ULTIMO = date(2026, 12, 23)


@lru_cache(maxsize=1)
def _crudas() -> dict:
    return json.loads(gzip.decompress((FIX / "capas-senamhi-2026-12-24.json.gz").read_bytes()))


def capas() -> tuple[dict[int, list], dict[int, list]]:
    """Las 15 diarias y las 16 sumas; cada llamada da una copia que se puede romper."""
    c = copy.deepcopy(_crudas())
    return {int(i): v for i, v in c["prec"].items()}, {int(i): v for i, v in c["suma"].items()}


def servidor(prec: dict[int, list], suma: dict[int, list], roto: dict[str, bytes | None] | None = None):
    """El servidor de mapas de mentira: contesta lo mismo que el real a la misma dirección."""
    cuerpos = {lluvia.CAPA_DIA.format(i=i): v for i, v in prec.items()}
    cuerpos |= {lluvia.CAPA_SUMA.format(i=i): v for i, v in suma.items()}
    escrito = lru_cache(maxsize=None)(lambda nombre: json.dumps({"type": "FeatureCollection", "features": cuerpos[nombre]}).encode())

    def trae(url: str) -> bytes | None:
        nombre = url.removeprefix(revisa.WFS)
        if roto and nombre in roto:
            return roto[nombre]
        return escrito(nombre)
    return trae


def sin_red(url: str) -> bytes | None:
    return None


def con_satelite(carpeta: Path) -> Path:
    with np.load(FIX / "satelite-diario-2026-12.npz") as z:
        for d, mm in zip(z["dias"], z["mm"]):
            satelite.guarda(carpeta, date.fromisoformat(str(d)), np.where(mm < 0, np.nan, mm / 10))
    return carpeta


@pytest.fixture(scope="module")
def corrida(tmp_path_factory):
    """La carpeta y el documento de una corrida completa sobre las respuestas reales. No se toca: se copia."""
    carpeta = con_satelite(tmp_path_factory.mktemp("archivo"))
    return carpeta, revisa.corre(carpeta, AHORA, servidor(*capas()), sin_red)


def corre_un_dia_antes(prec: dict[int, list], suma: dict[int, list]) -> tuple[dict[int, list], dict[int, list]]:
    """Lo que el servidor mostraba un día antes: la capa 2 de hoy era la 1 de ayer. Falta el día que ya salió."""
    return {i - 1: v for i, v in prec.items() if i > 1}, {i - 1: v for i, v in suma.items() if i > 1}
