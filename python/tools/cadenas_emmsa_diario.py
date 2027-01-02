"""Anota cada día el precio que da el operador del mercado mayorista, antes de que su sistema lo pise: ``python -m tools.cadenas_emmsa_diario --archivo emmsa-leido.csv``.

Cuando EMMSA corrige el mínimo o el máximo de un día, el cambio cae también en ese mismo día de los meses anteriores del año (``datos_emmsa.py``). Lo que no se anota el día
en que se lee no se puede pedir después. El archivo solo crece: una línea por variedad y por día, y otra si la fuente cambió la cifra al día siguiente.

No alimenta ninguna pantalla. Es para saber, con unos sesenta días de mercado, si el precio de la madrugada de EMMSA adelanta el del MIDAGRI, que sale a mediodía. Con lo que la
fuente da hoy de 2024 a 2026 no se puede decidir: está pisado.
"""

from __future__ import annotations

import argparse
import csv
import sys
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Iterable, Iterator, Mapping

import httpx

from enso.cadenas import datos_emmsa
from enso.cadenas.refresco import FuenteCambio
from enso.nombre import UA
from enso.tablero.ext_base import LIMA, FuenteCaida
from tools.cadenas_emmsa import OPERACIONES, _respuesta

COLUMNAS = ("leido", "fecha", "serie", "valor")
Dicho = dict[tuple[str, str], str]


def dicho(respuestas: Mapping[date, dict]) -> Dicho:
    """(día, serie) → soles por kilo, como texto. El día que repite casi todos los precios de la víspera (un feriado) no dice nada."""
    dias = {d: datos_emmsa.dia({"precio": r, "volumen": {"success": True, "data": []}}) for d, r in respuestas.items()}
    return {(f"{d}", "emmsa-precio.{}.{}".format(*datos_emmsa.VARIEDADES[clave][:2])): f"{v}"
            for d in sorted(dias.keys() - datos_emmsa.copiados(dias)) for clave, v in dias[d].precio.items()}


def _anotado(archivo: Path) -> Dicho:
    """Lo último que se anotó de cada uno."""
    if not archivo.exists():
        return {}
    with archivo.open(encoding="utf-8", newline="") as f:
        return {(x["fecha"], x["serie"]): x["valor"] for x in csv.DictReader(f)}


def _nuevo(dice: Dicho, antes: Dicho) -> Iterator[tuple[str, str, str]]:
    return ((fecha, serie, v) for (fecha, serie), v in dice.items() if antes.get((fecha, serie)) != v)


def anota(archivo: Path, dice: Dicho, leido: datetime) -> int:
    """Cuántas líneas se sumaron. Nunca cambia una ya escrita."""
    filas, empieza = list(_nuevo(dice, _anotado(archivo))), not archivo.exists()
    with archivo.open("a", encoding="utf-8", newline="") as f:
        csv.writer(f, lineterminator="\n").writerows([*([COLUMNAS] if empieza else []), *((leido.isoformat(timespec="minutes"), *fila) for fila in filas)])
    return len(filas)


def lee(cliente: httpx.Client, hoy: date) -> dict[date, dict]:
    """Los precios de hoy, de ayer y de anteayer: ayer se compara con anteayer para saber si fue feriado."""
    return {d: _respuesta(cliente, *OPERACIONES["precio"], d) for d in (hoy - timedelta(days=n) for n in range(3))}


def main(argv: Iterable[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--archivo", type=Path, required=True, help="el csv al que se suman las líneas nuevas")
    a, ahora = p.parse_args(argv), datetime.now(LIMA)
    try:
        with httpx.Client(timeout=90, headers={"User-Agent": UA}) as cliente:
            print(f"{a.archivo.name}: {anota(a.archivo, dicho(lee(cliente, ahora.date())), ahora)} precios nuevos")
    except (FuenteCaida, FuenteCambio) as exc:
        print(f"EMMSA: {exc}. {getattr(exc, 'tecnico', '')}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
