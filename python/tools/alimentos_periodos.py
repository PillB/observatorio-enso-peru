"""Baja del SIEA lo que «Alimentos» necesita para mirar por periodos y lo deja en ``public/assets/tablero/alimentos/periodos.json``.

    cd python && python -m tools.alimentos_periodos            # baja y escribe
    cd python && python -m tools.alimentos_periodos --mira     # solo dice qué saldría
    cd python && python -m tools.alimentos_periodos --pesos    # las toneladas de cada variedad, con que se promedia Lima al por mayor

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
from enso.tablero.ext_camas import filas

SALE = Path(__file__).resolve().parents[2] / "public/assets/tablero/alimentos/periodos.json"
PESOS = Path(__file__).resolve().parents[2] / "data/tablero/alimentos-pesos-lima.json"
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


def _consulta_pesos(ano: int) -> dict:
    """Lo que entró a Lima en un año, ya sumado por variedad: una fila de cada una en vez de un año de días."""
    c = siea.consulta(siea.INGRESO_LIMA, date(ano, 1, 1), date(ano + 1, 1, 1))
    orden = c["queries"][0]["Query"]["Commands"][0]["SemanticQueryDataShapeCommand"]
    suma = orden["Query"]["Select"][-1]
    orden["Query"]["Select"] = [{**siea._campo("TXT_DSCGENERO"), "Name": "s0"}, {**siea._campo("TXT_DSCVARIEDAD"), "Name": "s1"}, {**suma, "Name": "s2"}]
    orden["Binding"]["Primary"]["Groupings"][0]["Projections"] = [0, 1, 2]
    return c


def pesos(cliente: httpx.Client, ano: int) -> dict:
    r = cliente.post(f"{siea.API}querydata", params={"synchronous": "true"}, json=_consulta_pesos(ano), headers={"X-PowerBI-ResourceKey": siea.RECURSO})
    crudas = [list(x) for x in filas(revisa_respuesta(r).json()["results"][0]["result"]["data"]["dsr"])]
    van = {v: round(float(t)) for grupo, v, t in crudas if t and float(t) >= 0.5 and any(arma._alimento(grupo, v, p) for p in siea.ALIMENTOS.values())}
    return {"que": "Toneladas que entraron a los mercados mayoristas de Lima, por variedad", "ano": ano, "fuente": "SIEA, MIDAGRI, tabla ABASTECIMIENTO", "toneladas": dict(sorted(van.items()))}


def main(argv: list[str] | None = None) -> int:
    pieza = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    pieza.add_argument("--mira", action="store_true", help="no escribe")
    pieza.add_argument("--pesos", action="store_true", help="solo las toneladas de cada variedad")
    args = pieza.parse_args(argv)
    if args.pesos:
        with httpx.Client(headers={"User-Agent": UA}, timeout=120) as cliente:
            PESOS.write_text(json.dumps(pesos(cliente, arma.PESOS_DE), ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        return 0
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
