"""Escribe ``public/assets/js/tablero/existencias-datos.js`` con las existencias de medicinas que publica DIGEMID.

Las dos tablas de ``data/tablero/digemid`` se cargan a mano: DIGEMID rechaza la lectura desde un servidor, y no se rodea. Para un mes
nuevo, agregar su tabla, cambiar ``REGION`` o ``PROVINCIA`` y correr ``python -m tools.tablero_existencias``.

Los dos meses no se comparan: el indicador por región sanitaria es el oficial, de medicamentos esenciales; el de cada provincia se
cuenta de los archivos por establecimiento, que suman insumos.
"""

from __future__ import annotations

import csv
import json
import re
from pathlib import Path

from enso.tablero.ext_base import codigo_dep

RAIZ = Path(__file__).resolve().parents[2]
TABLAS = RAIZ / "data" / "tablero" / "digemid"
SALIDA = RAIZ / "public" / "assets" / "js" / "tablero" / "existencias-datos.js"
REGION, PROVINCIA = "2026-11", "2026-10"
#: «PIURA II - SULLANA», «LIMA NORTE» y «LIMA REGION» son partes de un departamento.
_PARTE = re.compile(r"(?: I{1,3}| IV)?(?: ?- ?.*)?$|(?<=^LIMA) (?:NORTE|SUR|ESTE|CENTRO|REGION)$")


def _filas(mes: str, que: str) -> list[dict]:
    with (TABLAS / f"{mes}-{que}.csv").open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def por_departamento() -> dict[str, list[int]]:
    """Departamento → [establecimientos, con más de 60 y hasta 80 %, con 60 % o menos]."""
    out: dict[str, list[int]] = {}
    for f in _filas(REGION, "region"):
        suma = out.setdefault(codigo_dep(_PARTE.sub("", f["region_sanitaria"], count=1)), [0, 0, 0])
        for n, k in enumerate(("establecimientos", "de_60_a_80", "hasta_60")):
            suma[n] += int(f[k])
    return dict(sorted(out.items()))


def por_provincia() -> dict[str, list[int]]:
    """Provincia → [establecimientos, con 60 % o menos]. Un código de dos cifras junta los que no se pudieron ubicar en su provincia."""
    return {f["ubigeo"]: [int(f["establecimientos"]), int(f["hasta_60"])] for f in _filas(PROVINCIA, "provincia")}


def modulo() -> str:
    def en(d: dict) -> str:
        return json.dumps(d, separators=(",", ":"))
    return ("// Existencias de medicinas de DIGEMID. Lo escribe python/tools/tablero_existencias.py desde data/tablero/digemid: no editar.\n"
            f"export const MES_REGION = '{REGION}', MES_PROVINCIA = '{PROVINCIA}';\n"
            "/** Departamento → [establecimientos, con más de 60 y hasta 80 % de sus medicamentos esenciales, con 60 % o menos]. */\n"
            f"export const POR_DEPARTAMENTO = {en(por_departamento())};\n"
            "/** Provincia → [establecimientos, con 60 % o menos de sus productos]. Con dos cifras, los que no se ubicaron en una provincia. */\n"
            f"export const POR_PROVINCIA = {en(por_provincia())};\n")


if __name__ == "__main__":
    SALIDA.write_text(modulo(), encoding="utf-8")
    print(f"Escrito: {SALIDA.relative_to(RAIZ)}")
