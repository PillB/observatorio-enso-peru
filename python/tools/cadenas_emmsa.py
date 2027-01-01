"""Precios y toneladas del mercado mayorista según su operador, desde octubre de 2005: ``python -m tools.cadenas_emmsa --crudos carpeta --sale carpeta``.

Baja lo que falta a ``--crudos``, un ``AAAA-MM-DD.json.gz`` por día con las dos respuestas de la consulta pública de EMMSA, ``precio`` y ``volumen``, tal como llegan, y con todo rehace ``emmsa.csv.gz``.
Son dos pedidos por día con pausa: la primera vez, unas siete horas; después, los días nuevos. Se puede cortar y seguir. Si EMMSA no responde, se rehace con lo que ya había, se dice y termina con error.
"""

from __future__ import annotations

import argparse
import gzip
import json
import sys
import time
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Iterable, Iterator

import httpx

from enso.cadenas import datos_emmsa
from enso.cadenas.datos_base import escribe
from enso.cadenas.refresco import FuenteCambio
from enso.nombre import UA
from enso.tablero.ext_base import LIMA, FuenteCaida
from tools.cadenas_agua import pide

CONSULTA = "https://rpdiarios.emmsa.com.pe/controller/precios.php"
UN_DIA = timedelta(days=1)
#: El primer día que ofrece su calendario.
DESDE = date(2005, 10, 1)
#: Estos últimos días se piden otra vez: las toneladas de un día se completan al siguiente.
REVISA = timedelta(days=3)
#: Lo que se pide en cada una: qué operación y cómo llama al año, al mes y al día.
OPERACIONES = {"precio": ("consultar_precios", ("anoenc", "mesenc", "numero")), "volumen": ("consultar_volumen", ("ano", "mes", "dia"))}
#: Todos los productos: la consulta los quiere uno por uno, del 01 al 99.
PRODUCTOS = [f"{n:02}" for n in range(1, 100)]


def _respuesta(cliente: httpx.Client, operacion: str, campos: tuple[str, ...], dia: date) -> dict:
    cuerpo = {**dict(zip(campos, f"{dia}".split("-"))), "productos[]": PRODUCTOS}
    r = pide(lambda: cliente.post(CONSULTA, params={"op": operacion}, data=cuerpo))
    try:
        return r.raise_for_status().json()
    except (httpx.HTTPStatusError, json.JSONDecodeError) as exc:
        raise FuenteCaida("EMMSA no dio su consulta", f"{dia}, HTTP {r.status_code}, {len(r.content)} bytes") from exc


def baja(cliente: httpx.Client, carpeta: Path, desde: date, hoy: date, pausa: float = 1.5) -> int:
    """Cuántos días se pidieron, del más nuevo al más viejo. Uno que no se entiende no se guarda: se volvería a leer para siempre."""
    carpeta.mkdir(parents=True, exist_ok=True)
    todos = (hoy - UN_DIA * n for n in range((hoy - desde).days + 1))
    faltan = [d for d in todos if hoy - d < REVISA or not (carpeta / f"{d}.json.gz").exists()]
    for dia in faltan:
        crudo = {}
        for cual, (operacion, campos) in OPERACIONES.items():
            crudo[cual] = _respuesta(cliente, operacion, campos, dia)
            time.sleep(pausa)
        datos_emmsa.dia(crudo)
        (carpeta / f"{dia}.json.gz").write_bytes(gzip.compress(json.dumps(crudo).encode(), mtime=0))
    return len(faltan)


def _dias(carpeta: Path) -> Iterator[tuple[date, datos_emmsa.Dia]]:
    for f in sorted(carpeta.glob("*.json.gz")):
        yield date.fromisoformat(f.name[:10]), datos_emmsa.dia(json.loads(gzip.decompress(f.read_bytes())))


def rehace(crudos: Path, sale: Path) -> None:
    dias = dict(_dias(crudos))
    print(f"emmsa.csv.gz: {escribe(sale / 'emmsa.csv.gz', datos_emmsa.series(dias.items()))} filas, {len(dias)} días")
    for anio in sorted(datos_emmsa.mezclados(dias)):
        print(f"Los precios de {anio} vienen mezclados entre meses ({100 * datos_emmsa.mezcla(dias, anio):.1f} puntos): no salen")


def main(argv: Iterable[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--crudos", type=Path, required=True, help="donde se guarda lo que da EMMSA; lo que ya está no se vuelve a pedir")
    p.add_argument("--sale", type=Path, required=True, help="donde queda emmsa.csv.gz")
    p.add_argument("--desde", type=date.fromisoformat, default=DESDE, help="el primer día que se pide; por omisión, el primero que ofrece")
    a, mal = p.parse_args(argv), []
    try:
        with httpx.Client(timeout=90, headers={"User-Agent": UA}) as cliente:
            print(f"EMMSA: {baja(cliente, a.crudos, a.desde, datetime.now(LIMA).date())} días pedidos")
    except (FuenteCaida, FuenteCambio) as exc:
        mal.append(f"EMMSA: {exc}. {getattr(exc, 'tecnico', '')}")
    try:
        rehace(a.crudos, a.sale)
    except ValueError as exc:  # también FuenteCambio
        mal.append(f"no se rehízo la serie, y queda la anterior: {exc}")
    for que in mal:
        print(que, file=sys.stderr)
    return 1 if mal else 0


if __name__ == "__main__":
    sys.exit(main())
