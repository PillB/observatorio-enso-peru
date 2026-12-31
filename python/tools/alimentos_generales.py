"""Vuelve a leer los datos generales de «Alimentos» y los deja en ``public/assets/tablero/alimentos/generales.json``.

    cd python && python -m tools.alimentos_generales            # baja y escribe
    cd python && python -m tools.alimentos_generales --mira     # solo dice qué saldría

Solo consulta al SENAMHI, sin usuario; lo demás está escrito en el repositorio. No publica ni envía nada. Qué es cada cifra: ``docs/tablero/alimentos-periodos.md``.
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime
from pathlib import Path

import httpx

from enso.nombre import UA
from enso.tablero import alimentos_generales as arma
from enso.tablero.ext_base import LIMA, FuenteCaida

SALE = Path(__file__).resolve().parents[2] / "public/assets/tablero/alimentos/generales.json"


def pide(cliente: httpx.Client, url: str, **params) -> httpx.Response:
    r = cliente.get(url, params=params)
    if r.status_code != 200:
        raise FuenteCaida("una fuente de los datos generales no respondió", f"{url}: {r.status_code}")
    return r


def capa(cliente: httpx.Client, n: str) -> str:
    return pide(cliente, f"https://idesep.senamhi.gob.pe/geoserver/g_11_{n}/ows", service="WFS", version="1.0.0", request="GetFeature",
                typeName=f"g_11_{n}:11_{n}_001_03_001_531_0000_00_00", propertyName="nivel,fecha,iddpto,area", outputFormat="csv").text


def main(argv: list[str] | None = None) -> int:
    pieza = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    pieza.add_argument("--mira", action="store_true", help="no escribe")
    args = pieza.parse_args(argv)
    hoy = datetime.now(LIMA).date()
    with httpx.Client(headers={"User-Agent": UA}, timeout=120, follow_redirects=True) as cliente:
        doc = arma.documento(json.loads(arma.LEIDO.read_text(encoding="utf-8")), {n: capa(cliente, n) for n in arma.CULTIVOS}, hoy)
    for x in doc["indicadores"]:
        print(f"{x['id']:22} {x['valor']} {x['unidad']}, al {x['hasta']}")
    if not args.mira:
        SALE.write_text(json.dumps(doc, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
