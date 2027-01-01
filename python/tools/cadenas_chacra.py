"""Rehace el precio en chacra por mes, alimento y departamento: ``python -m tools.cadenas_chacra --boletines carpeta --anuarios carpeta --sale carpeta``.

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
from typing import Iterable, Iterator

from enso.cadenas import cultivos_boletin as midagri
from enso.cadenas import datos_chacra as chacra
from enso.cadenas.datos_base import escribe

EDICION = re.compile(r"20\d\d-(?:0[1-9]|1[0-2])")
COMERCIO = re.compile(r"(?:^|/)(?!\._)[^/]*comer[^/]*interno[^/]*\.xlsx?$", re.I)
DEL_ANIO = re.compile(r"(20\d\d)(?:\(\d+\))?$")
ILEGIBLE = (ValueError, KeyError, OSError, zipfile.BadZipFile)


def libro_de(zip_: Path) -> list[tuple[str, midagri.Filas]]:
    """El Excel de comercio interno, que es el que trae los precios. Solo ese: los otros cinco pesan y no hacen falta."""
    with zipfile.ZipFile(zip_) as z:
        nombre = next((n for n in z.namelist() if COMERCIO.search(n)), None)
        if nombre is None:
            raise ValueError(f"{zip_.name} no trae el Excel de comercio interno; trae {z.namelist()}")
        with tempfile.NamedTemporaryFile(suffix=Path(nombre).suffix.lower()) as t:
            t.write(z.read(nombre))
            t.flush()
            return midagri.hojas(Path(t.name))


def lee_boletines(carpeta: Path) -> tuple[dict[str, list[chacra.Precio]], dict[str, str]]:
    """Los precios de cada edición, y por qué no se pudo leer cada una de las que faltan."""
    precios: dict[str, list[chacra.Precio]] = {}
    fallas: dict[str, str] = {}
    for zip_ in sorted(z for z in carpeta.glob("*.zip") if EDICION.fullmatch(z.stem)):
        try:
            precios[zip_.stem] = chacra.boletin(zip_.stem, libro_de(zip_))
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


def rehace(sale: Path, boletines: Path, anuarios: Path | None) -> tuple[list[str], bool]:
    """Lo que se hizo, línea por línea, y si la edición más nueva entró."""
    crudos, fallas = lee_boletines(boletines)
    buenos, avisos = chacra.sin_errores(crudos)
    cierre = list(lee_anuarios(anuarios)) if anuarios else []
    sale.mkdir(parents=True, exist_ok=True)
    filas = escribe(sale / "precio-chacra.csv.gz", chacra.series(buenos, cierre))
    ultima = max([*crudos, *fallas])
    return [*(f"{e}: no se pudo leer: {porque}" for e, porque in fallas.items()), *avisos,
            f"precio-chacra.csv.gz: {filas} filas de {len(buenos)} boletines y {len(cierre)} precios de anuarios; última edición, {max(buenos)}"], max(buenos) == ultima


def main(argv: Iterable[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--boletines", type=Path, required=True, help="carpeta con los zip mensuales, llamados 2026-10.zip")
    p.add_argument("--anuarios", type=Path, help="carpeta con los Excel anuales; sin ella, el cierre sale del boletín de un año después")
    p.add_argument("--sale", type=Path, required=True, help="donde queda la serie")
    a = p.parse_args(argv)
    try:
        lineas, al_dia = rehace(a.sale, a.boletines, a.anuarios)
    except ILEGIBLE as exc:
        print(f"No se terminó: {type(exc).__name__}: {exc}", file=sys.stderr)
        return 1
    print(*lineas, sep="\n")
    if not al_dia:
        print("La edición más nueva no entró: la serie está atrasada.", file=sys.stderr)
    return 0 if al_dia else 1


if __name__ == "__main__":
    sys.exit(main())
