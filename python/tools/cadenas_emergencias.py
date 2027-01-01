"""Rehace las series de emergencias, de hectáreas dañadas y del seguro agrícola: ``python -m tools.cadenas_emergencias --sale carpeta``.

Las emergencias salen del catálogo del observatorio, sin internet. El seguro agrícola se baja de la Plataforma Nacional de Datos Abiertos, o se lee con
``--seguro archivo.csv`` si ya se bajó.
"""

from __future__ import annotations

import argparse
import csv
import gzip
import io
import json
import sys
import zipfile
from pathlib import Path
from typing import Iterable, Iterator

import httpx

from enso.cadenas import datos_emergencias as indeci
from enso.cadenas.datos_base import escribe

RAIZ = Path(__file__).resolve().parents[2]
CATALOGO = RAIZ / "public" / "assets" / "historico" / "eventos.zip"
LIMITES = RAIZ / "python" / "enso" / "data" / "limites-ign.json.gz"
SEGURO = "https://www.datosabiertos.gob.pe/sites/default/files/Consolidado_todas_%20las_campa%C3%B1as_agricolas_sac_0.csv"
AGENTE = {"User-Agent": "proyecto-datos-abiertos/1.0 (programa automatico)"}


def catalogo(zip_: Path) -> list[indeci.Emergencia]:
    with zipfile.ZipFile(zip_) as z, z.open("eventos.csv") as crudo:
        return list(indeci.lee(io.TextIOWrapper(crudo, encoding="utf-8-sig", newline="")))


def lista(sale: Path, emergencias: Iterable[indeci.Emergencia], area: dict[str, float]) -> None:
    """Una fila por emergencia, para quien quiera otra semana, otra provincia u otro corte. Sin nombres de nadie."""
    texto = io.StringIO()
    salida = csv.writer(texto, lineterminator="\n")
    salida.writerow((*indeci.Emergencia._fields, "hectareas_creibles"))
    for e in emergencias:
        ha = "" if e.hectareas is None else f"{e.hectareas:g}"
        salida.writerow((*e[:5], ha, int(indeci.creible(e, area)) if ha else ""))
    sale.write_bytes(gzip.compress(texto.getvalue().encode(), 6, mtime=0))


def _seguro(archivo: Path | None) -> str:
    if archivo:
        return archivo.read_text(encoding="utf-8-sig")
    return httpx.get(SEGURO, headers=AGENTE, timeout=60, follow_redirects=False).raise_for_status().content.decode("utf-8-sig")


def rehace(sale: Path, seguro: Path | None) -> Iterator[str]:
    emergencias = catalogo(CATALOGO)
    area = indeci.areas(json.loads(gzip.decompress(LIMITES.read_bytes())))
    sale.mkdir(parents=True, exist_ok=True)
    lista(sale / "emergencias-lista.csv.gz", emergencias, area)
    yield f"emergencias-lista.csv.gz: {len(emergencias)} emergencias"
    for nombre, filas in (("emergencias.csv.gz", indeci.semanas(emergencias)), ("cultivo-danado.csv.gz", indeci.hectareas(emergencias, area)),
                          ("seguro-agricola.csv.gz", indeci.seguro(_seguro(seguro).splitlines()))):
        yield f"{nombre}: {escribe(sale / nombre, filas)} filas"


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--sale", type=Path, required=True, help="donde quedan las series")
    p.add_argument("--seguro", type=Path, help="el archivo del seguro agrícola, si ya se bajó")
    a = p.parse_args(argv)
    try:
        for linea in rehace(a.sale, a.seguro):
            print(linea, flush=True)
    except (ValueError, KeyError, OSError, httpx.HTTPError) as exc:
        print(f"No se terminó: {type(exc).__name__}: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
