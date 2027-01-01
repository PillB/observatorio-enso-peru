"""Rehace las series de emergencias, de hectáreas dañadas y del seguro agrícola: ``python -m tools.cadenas_emergencias --sale carpeta``.

Las emergencias salen del catálogo del observatorio, sin internet. El seguro agrícola se baja de la Plataforma Nacional de Datos Abiertos, o se lee con
``--seguro archivo.csv`` si ya se bajó.

Con ``--perdidas uno.csv dos.csv`` salen también las hectáreas perdidas y afectadas desde 2003, de la base abierta del INDECI: pesa 42 MB y cambia dos veces al año, así que se
baja a mano de https://www.datosabiertos.gob.pe/dataset/emergencias-y-da%C3%B1os-nivel-nacional-por-departamento.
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
from enso.cadenas import datos_perdidas as abierta
from enso.cadenas.datos_base import escribe

RAIZ = Path(__file__).resolve().parents[2]
CATALOGO = RAIZ / "public" / "assets" / "historico" / "eventos.zip"
LIMITES = RAIZ / "python" / "enso" / "data" / "limites-ign.json.gz"
SEGURO = "https://www.datosabiertos.gob.pe/sites/default/files/Consolidado_todas_%20las_campa%C3%B1as_agricolas_sac_0.csv"
AGENTE = {"User-Agent": "proyecto-datos-abiertos/1.0 (programa automatico)"}


def catalogo(zip_: Path) -> list[indeci.Emergencia]:
    with zipfile.ZipFile(zip_) as z, z.open("eventos.csv") as crudo:
        return list(indeci.lee(io.TextIOWrapper(crudo, encoding="utf-8-sig", newline="")))


def _comprimido(sale: Path, filas: Iterable[Iterable]) -> None:
    texto = io.StringIO()
    csv.writer(texto, lineterminator="\n").writerows(filas)
    sale.write_bytes(gzip.compress(texto.getvalue().encode(), 6, mtime=0))


def lista(sale: Path, emergencias: Iterable[indeci.Emergencia], area: dict[str, float]) -> None:
    """Una fila por emergencia, para quien quiera otra semana, otra provincia u otro corte. Sin nombres de nadie."""
    def fila(e: indeci.Emergencia) -> tuple:
        ha = "" if e.hectareas is None else f"{e.hectareas:g}"
        return (*e[:5], ha, int(indeci.creible(e, area)) if ha else "")
    _comprimido(sale, [(*indeci.Emergencia._fields, "hectareas_creibles"), *map(fila, emergencias)])


def perdidas(sale: Path, archivos: Iterable[Path], area: dict[str, float]) -> Iterator[str]:
    """Las series por semana y departamento, y una fila por emergencia que dañó cultivos, vías, puentes o canales."""
    leidas: list[abierta.Perdida] = []
    for archivo in archivos:
        with open(archivo, encoding="latin-1", newline="") as f:
            leidas += abierta.lee(f)
    unicas = list(abierta.sin_repetir(leidas))
    con_algo = [p for p in unicas if any(p.medidas.values())]
    _comprimido(sale / "perdidas-lista.csv.gz", [(*abierta.Perdida._fields[:4], *abierta.MEDIDAS, "hectareas_creibles"),
                                                 *((*p[:4], *(f"{x:g}" for x in p.medidas.values()), int(abierta.creible(p, area))) for p in con_algo)])
    yield f"perdidas-lista.csv.gz: {len(con_algo)} de {len(unicas)} emergencias dañaron algo ({len(leidas) - len(unicas)} repetidas)"
    yield f"cultivo-perdido.csv.gz: {escribe(sale / 'cultivo-perdido.csv.gz', abierta.series(unicas, area))} filas"


def _seguro(archivo: Path | None) -> str:
    if archivo:
        return archivo.read_text(encoding="utf-8-sig")
    return httpx.get(SEGURO, headers=AGENTE, timeout=60, follow_redirects=False).raise_for_status().content.decode("utf-8-sig")


def rehace(sale: Path, seguro: Path | None, abiertas: Iterable[Path] = ()) -> Iterator[str]:
    emergencias = catalogo(CATALOGO)
    area = indeci.areas(json.loads(gzip.decompress(LIMITES.read_bytes())))
    sale.mkdir(parents=True, exist_ok=True)
    lista(sale / "emergencias-lista.csv.gz", emergencias, area)
    yield f"emergencias-lista.csv.gz: {len(emergencias)} emergencias"
    for nombre, filas in (("emergencias.csv.gz", indeci.semanas(emergencias)), ("cultivo-danado.csv.gz", indeci.hectareas(emergencias, area)),
                          ("seguro-agricola.csv.gz", indeci.seguro(_seguro(seguro).splitlines()))):
        yield f"{nombre}: {escribe(sale / nombre, filas)} filas"
    if abiertas:
        yield from perdidas(sale, abiertas, area)


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--sale", type=Path, required=True, help="donde quedan las series")
    p.add_argument("--seguro", type=Path, help="el archivo del seguro agrícola, si ya se bajó")
    p.add_argument("--perdidas", type=Path, nargs="+", default=(), help="los archivos de la base abierta del INDECI, ya bajados")
    a = p.parse_args(argv)
    try:
        for linea in rehace(a.sale, a.seguro, a.perdidas):
            print(linea, flush=True)
    except (ValueError, KeyError, OSError, httpx.HTTPError) as exc:
        print(f"No se terminó: {type(exc).__name__}: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
