"""Rehace el precio en chacra y lo que cuesta sembrar: ``python -m tools.cadenas_chacra --boletines carpeta --anuarios carpeta --sale carpeta``.

Escribe ``precio-chacra.csv.gz`` e ``insumo-campo.csv.gz`` (fertilizantes, jornal y tractor), por mes y departamento.

``--boletines`` es una carpeta con los zip mensuales de «El agro en cifras», cada uno con su mes por nombre: ``2026-10.zip``. ``--anuarios``, una con los Excel de «Producción
agrícola», con el año en el nombre. Los dos se bajan a mano de las publicaciones del MIDAGRI en www.gob.pe; los enlaces están en ``docs/tablero/cadenas/datos.md``.

Una edición que no trae el cuadro, o que lo trae mal, se salta y se dice. Si la que falla es la más nueva, el programa termina con error: lo escrito vale, pero está atrasado.
"""

from __future__ import annotations

import argparse
import re
import sys
import tempfile
import zipfile
from pathlib import Path
from typing import Callable, Iterable, Iterator, NamedTuple

from enso.cadenas import cultivos_boletin as midagri
from enso.cadenas import datos_chacra as chacra
from enso.cadenas import datos_insumos as insumos
from enso.cadenas.datos_base import escribe

EDICION = re.compile(r"20\d\d-(?:0[1-9]|1[0-2])")
#: Los Excel de cada zip que se abren. Los nombres que empiezan en «._» son basura de otra computadora.
COMERCIO = re.compile(r"(?:^|/)(?!\._)[^/]*comer[^/]*interno[^/]*\.xlsx?$", re.I)
CAMPO = re.compile(r"(?:^|/)(?!\._)[^/]*insumo[^/]*\.xlsx?$", re.I)
#: Con qué empieza un Excel de los antiguos. El de diciembre de 2019 es uno, aunque se llame .xlsx.
EXCEL_ANTIGUO = b"\xd0\xcf\x11\xe0"
DEL_ANIO = re.compile(r"(20\d\d)(?:\(\d+\))?$")
ILEGIBLE = (ValueError, KeyError, OSError, zipfile.BadZipFile)


def libro_de(zip_: Path, cual: re.Pattern) -> list[tuple[str, midagri.Filas]]:
    """Un solo Excel de los seis que trae el zip: los otros pesan y no hacen falta."""
    with zipfile.ZipFile(zip_) as z:
        nombre = next((n for n in z.namelist() if cual.search(n)), None)
        if nombre is None:
            raise ValueError(f"{zip_.name} no trae el Excel que se busca ({cual.pattern}); trae {z.namelist()}")
        crudo = z.read(nombre)
    with tempfile.NamedTemporaryFile(suffix=".xls" if crudo.startswith(EXCEL_ANTIGUO) else ".xlsx") as t:
        t.write(crudo)
        t.flush()
        return midagri.hojas(Path(t.name))


def lee_boletines(carpeta: Path, cual: re.Pattern, lee: Callable) -> tuple[dict[str, list], dict[str, str]]:
    """Lo que ``lee`` saca de cada edición, y por qué no se pudo leer cada una de las que faltan."""
    precios: dict[str, list] = {}
    fallas: dict[str, str] = {}
    for zip_ in sorted(z for z in carpeta.glob("*.zip") if EDICION.fullmatch(z.stem)):
        try:
            precios[zip_.stem] = lee(zip_.stem, libro_de(zip_, cual))
        except ILEGIBLE as exc:
            fallas[zip_.stem] = str(exc)
    if not precios:
        raise ValueError(f"no hay ningún boletín legible en {carpeta}: {fallas or 'los zip deben llamarse como 2026-10.zip'}")
    return precios, fallas


def lee_anuarios(carpeta: Path) -> Iterator[chacra.Precio]:
    for archivo in sorted(carpeta.glob("*.xls*")):
        if not (m := DEL_ANIO.search(archivo.stem)):
            raise ValueError(f"no se sabe de qué año es {archivo.name}: el nombre debe terminar en el año")
        yield from chacra.anuario(int(m[1]), midagri.hojas(archivo))


class Hecho(NamedTuple):
    lineas: list[str]
    al_dia: bool
    """Si la edición más nueva entró."""


def _hecho(archivo: Path, filas: Iterable, avisos: list[str], buenos: dict, fallas: dict[str, str]) -> Hecho:
    n, ultima = escribe(archivo, filas), max(buenos)
    return Hecho([*(f"{e}: no se pudo leer: {porque}" for e, porque in fallas.items()), *avisos,
                  f"{archivo.name}: {n} filas de {len(buenos)} boletines; última edición, {ultima}"], ultima == max([*buenos, *fallas]))


def rehace_chacra(sale: Path, boletines: Path, anuarios: Path | None) -> Hecho:
    crudos, fallas = lee_boletines(boletines, COMERCIO, chacra.boletin)
    buenos, avisos = chacra.sin_errores(crudos)
    cierre = list(lee_anuarios(anuarios)) if anuarios else []
    return _hecho(sale / "precio-chacra.csv.gz", chacra.series(buenos, cierre), avisos, buenos, fallas)


def rehace_insumos(sale: Path, boletines: Path) -> Hecho:
    crudos, fallas = lee_boletines(boletines, CAMPO, insumos.boletin)
    buenos, avisos = insumos.sin_copias(crudos)
    return _hecho(sale / "insumo-campo.csv.gz", insumos.series(buenos), avisos, buenos, fallas)


def _dice(hace: Callable[[], Hecho]) -> bool:
    """Corre una serie y cuenta lo que pasó. Si falla, la otra sigue."""
    try:
        hecho = hace()
    except ILEGIBLE as exc:
        print(f"No se terminó: {type(exc).__name__}: {exc}", file=sys.stderr)
        return False
    print(*hecho.lineas, sep="\n")
    if not hecho.al_dia:
        print(f"La edición más nueva no entró, y la serie está atrasada. {hecho.lineas[-1]}", file=sys.stderr)
    return hecho.al_dia


def main(argv: Iterable[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--boletines", type=Path, required=True, help="carpeta con los zip mensuales, llamados 2026-10.zip")
    p.add_argument("--anuarios", type=Path, help="carpeta con los Excel anuales; sin ella, el cierre sale del boletín de un año después")
    p.add_argument("--sale", type=Path, required=True, help="donde quedan las series")
    a = p.parse_args(argv)
    bien = [_dice(lambda: rehace_chacra(a.sale, a.boletines, a.anuarios)), _dice(lambda: rehace_insumos(a.sale, a.boletines))]
    return 0 if all(bien) else 1


if __name__ == "__main__":
    sys.exit(main())
