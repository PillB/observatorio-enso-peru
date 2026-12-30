"""Pone al día las vías de «Alimentos y combustibles» con la tabla de vías del MTC, al publicar el sitio.

    python -m tools.alimentos_vias --tabla CARPETA --panorama ../public/assets/tablero/alimentos/panorama.json

``CARPETA`` es una copia de la rama ``data-vias-mtc``. Si la tabla falta, quedó a medias o sus totales no son los del resumen del MTC, el
documento no se toca: la página sigue con el reporte que traía, con su fecha, y a los 2 días lo marca como atrasado.
"""

from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from pathlib import Path

from enso.tablero import entradas, ext_mtc_tabla
from enso.tablero.ext_base import FuenteCaida
from enso.tablero.ext_mtc import TOLERA_TABLA


def reporte(carpeta: Path) -> tuple[str, list[dict]]:
    """(día del último reporte, sus tramos afectados), si la tabla está entera y cuadra con el resumen del MTC."""
    try:
        cuerpo, lista = ((carpeta / n).read_bytes() for n in ("vias_mtc.csv", "vias_mtc_reportes.csv"))
    except OSError as exc:
        raise FuenteCaida(f"no está la tabla de vías ({exc.strerror})") from exc
    return ext_mtc_tabla.vigentes_comprobados(cuerpo, lista, TOLERA_TABLA)


def pone_al_dia(doc: dict, carpeta: Path) -> tuple[dict, list[str]]:
    dia, filas = reporte(carpeta)
    afectados, sin_punto = entradas.tramos(filas)
    return entradas.al_dia(doc, afectados, dia), sin_punto


def _opciones(argv) -> argparse.Namespace:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--tabla", type=Path, required=True)
    ap.add_argument("--panorama", type=Path, required=True)
    return ap.parse_args(argv)


def main(argv=None) -> int:
    a = _opciones(argv)
    try:
        doc, sin_punto = pone_al_dia(json.loads(a.panorama.read_text(encoding="utf-8")), a.tabla)
    except FuenteCaida as exc:
        print(f"::warning::Alimentos y combustibles sigue con las vías que traía: {exc}")
        return 1
    provisional = a.panorama.with_name(a.panorama.name + ".tmp")
    provisional.write_text(json.dumps(doc, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")
    provisional.replace(a.panorama)
    cuenta = Counter(e["estado"] for d in doc["departamentos"] for e in d["acceso"]["entradas"])
    print(f"Vías de Alimentos y combustibles: {dict(cuenta)}")
    if sin_punto:
        print(f"::warning::Tramos cerrados sin coordenadas, que no se pueden ubicar en una entrada: {', '.join(sin_punto)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
