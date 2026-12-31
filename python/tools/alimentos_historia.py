"""Dos años de la página «Alimentos», semana por semana, para proponer sus umbrales con la historia (``docs/tablero/auditoria/umbrales/``).

    cd python && python -m tools.alimentos_historia salida.json

Baja del SIEA los precios y el ingreso a Lima desde octubre de 2024 (cerca de un minuto) y, para cada sábado, arma el mismo cuadro de «cuatro
semanas» que arma ``tools.alimentos_periodos`` para hoy: ninguna cuenta es nueva. El resumen por semana lo hace ``historia-alimentos.mjs``, con el
código de la página. Son consultas públicas, sin usuario. No publica nada.
"""

from __future__ import annotations

import argparse
import json
import sys
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta
from pathlib import Path

import httpx

from enso.tablero import alimentos_periodos as arma
from enso.tablero import alimentos_siea as siea
from enso.tablero.ext_base import LIMA
from tools.alimentos_periodos import pide

DESDE = date(2024, 10, 1)
#: Lo que mira un cuadro hacia atrás: cuatro semanas, los siete días de cada tramo y unos días de margen.
MIRA = timedelta(days=40)


def baja(cliente: httpx.Client, tabla: str, hoy: date) -> list[list]:
    with ThreadPoolExecutor(4) as pool:
        return [x for l in pool.map(lambda t: pide(cliente, tabla, *t), siea.tramos(DESDE, hoy)) for x in l]


def sabados(hoy: date) -> list[date]:
    """Los sábados con sus cuatro semanas anteriores completas; la última semana es la que ya cerró."""
    ultimo = hoy - timedelta(days=(hoy.weekday() - 5) % 7 or 7)
    n = (ultimo - DESDE - timedelta(days=34)).days // 7 + 1
    return [ultimo - timedelta(days=7 * k) for k in reversed(range(n))]


def recorta(p: dict, dia: date) -> dict:
    """Solo los días que mira el cuadro de ``dia``: nada posterior puede entrar."""
    cerca = {k: {v: x for v, dias in vs.items() if (x := {d: s for d, s in dias.items() if dia - MIRA <= d <= dia})} for k, vs in p.items()}
    return {k: v for k, v in cerca.items() if v}


def semana(p: dict, toneladas: dict, dia: date) -> dict:
    cerca = recorta(p, dia)
    cuadro = arma.periodo(cerca, toneladas, "semanas4", arma.Dias(dia, dia, dia))
    ahora, antes = arma.tramos(dia)["semanas4"]
    entra = [round(sum(arma._suma(dias, t) for dias in toneladas.values()), 1) for t in (ahora, antes)]
    return {"schema": arma.ESQUEMA, **dict.fromkeys(("datosHasta", "mayorHasta", "limaHasta"), dia.isoformat()), "hasta": arma.ultimos_dias(cerca), "semanas": {},
            "periodos": {"semanas4": cuadro, "semana": cuadro}, "entra": entra}


def main(argv: list[str] | None = None) -> int:
    pieza = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    pieza.add_argument("salida", type=Path)
    salida, hoy = pieza.parse_args(argv).salida, datetime.now(LIMA).date()
    with httpx.Client(timeout=120) as cliente:
        ciudades, mayor, lima = (baja(cliente, t, hoy) for t in (siea.CIUDADES, siea.PRECIOS_LIMA, siea.INGRESO_LIMA))
    p, imposibles = arma.precios(ciudades)
    toneladas = arma.toneladas(x for x in lima if x[0] < hoy)
    salen = {d.isoformat(): semana({**p, **arma.en_lima(mayor)}, toneladas, d) for d in sabados(hoy)}
    salida.write_text(json.dumps(salen, ensure_ascii=False), encoding="utf-8")
    print(f"{len(salen)} semanas, del {min(salen)} al {max(salen)}; {len(imposibles)} precios imposibles saltados")
    return 0


if __name__ == "__main__":
    sys.exit(main())
