"""Baja del SIEA lo que «Alimentos» necesita para mirar por periodos y lo deja en ``public/assets/tablero/alimentos/periodos.json``.

    cd python && python -m tools.alimentos_periodos            # baja y escribe
    cd python && python -m tools.alimentos_periodos --mira     # solo dice qué saldría

Son consultas públicas, sin usuario. No publica ni envía nada. Cómo se calcula: ``docs/tablero/alimentos-periodos.md``.
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Iterator

import httpx

from enso.nombre import UA
from enso.tablero import alimentos_periodos as arma
from enso.tablero import alimentos_siea as siea
from enso.tablero.alimentos_refresco import revisa_respuesta
from enso.tablero.ext_base import LIMA

SALE = Path(__file__).resolve().parents[2] / "public/assets/tablero/alimentos/periodos.json"
#: Una semana antes de noviembre alcanza para comparar; del año pasado, los mismos días.
DESDE = arma.NOVIEMBRE - timedelta(days=7)


def pregunta(cliente: httpx.Client, cuerpo: dict) -> dict:
    r = cliente.post(f"{siea.API}querydata", params={"synchronous": "true"}, json=cuerpo, headers={"X-PowerBI-ResourceKey": siea.RECURSO})
    return revisa_respuesta(r).json()


def pide(cliente: httpx.Client, tabla: str, desde: date, hasta: date) -> list[list]:
    return siea._filas(pregunta(cliente, siea.consulta(tabla, desde, hasta)))


def todo(cliente: httpx.Client, tabla: str, hoy: date) -> Iterator[list]:
    for atras in (arma.UN_ANO, timedelta(0)):
        for desde, hasta in siea.tramos(DESDE - atras, hoy - atras + timedelta(days=4 if atras else 1)):
            yield from pide(cliente, tabla, desde, hasta)


def main(argv: list[str] | None = None) -> int:
    pieza = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    pieza.add_argument("--mira", action="store_true", help="no escribe")
    args = pieza.parse_args(argv)
    hoy = datetime.now(LIMA).date()
    with httpx.Client(headers={"User-Agent": UA}, timeout=120) as cliente:
        doc = arma.documento(todo(cliente, siea.CIUDADES, hoy), todo(cliente, siea.PRECIOS_LIMA, hoy), todo(cliente, siea.INGRESO_LIMA, hoy), hoy)
    print(f"Precios al {doc['datosHasta']}, Lima al por mayor al {doc['mayorHasta']}, ingreso a Lima al {doc['limaHasta']}, {doc['saltados']} precios imposibles saltados")
    if not args.mira:
        SALE.write_text(json.dumps(doc, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")
        print(f"{SALE.name}: {SALE.stat().st_size / 1024:.0f} KB")
    return 0


if __name__ == "__main__":
    sys.exit(main())
