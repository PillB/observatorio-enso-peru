"""La tabla de la costa del Informe Técnico del ENFEN, leída de los PDF en vez de la copia del sitio.

Hace falta cuando el sitio se atrasa: su informe llega por otras rutas y puede tardar días más que el comunicado. Deja ``partes/duracion.json``, que viene con el código; cuando el sitio
ya tiene uno más nuevo, vale ese.

    python -m tools.cadenas_enfen COMUNICADO.pdf INFORME.pdf --enlace URL_DEL_INFORME
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import date
from pathlib import Path
from typing import Iterable

from enso import reports
from enso.cadenas import datos_duracion
from enso.cadenas.refresco import FuenteCambio
from enso.feeds import peru

SALE = Path(__file__).resolve().parents[1] / "enso" / "data" / "cadenas" / "partes" / "duracion.json"


def como_el_sitio(comunicado: str, informe: list[str], enlace: str, hoy: date) -> dict:
    """Lo mismo que publicaría el observatorio, con sus lectores y sus reglas. ``comunicado``: su texto; ``informe``: el suyo, página por página."""
    dice = peru.parse_enfen_communique(comunicado, source="").data
    leido = reports.validate_informe(reports.parse_informe(informe, enlace), today=hoy, communique=dice)
    if fallas := [i.message for i in leido.issues if i.severity == "error"]:
        raise FuenteCambio("; ".join(fallas)[:500])
    return {"data": {"latest": {**dice, "id": f"{dice['number']}-{dice['year']}", "outlook": reports.communique_outlook(comunicado, dice.get("status"))}, "informe": reports.informe_summary(leido)}}


def main(argv: Iterable[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("comunicado", type=Path)
    p.add_argument("informe", type=Path)
    p.add_argument("--enlace", required=True, help="la dirección del informe en el portal del ENFEN o en gob.pe")
    p.add_argument("--sale", type=Path, default=SALE)
    a = p.parse_args([*argv] if argv is not None else None)
    copia = como_el_sitio(peru.pdf_text(a.comunicado.read_bytes()), reports.pdf_pages(a.informe.read_bytes()), a.enlace, date.today())
    parte = datos_duracion.arma(copia, [], lambda que: print(f"::warning::{que}"))
    a.sale.write_text(json.dumps(parte, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    suya = parte["duracion"][0]
    print(f"Informe Técnico N.° {suya['numero']}, con datos al {suya['fecha']}: de {suya['meses'][0]['mes']} a {suya['meses'][-1]['mes']}; vence el {suya['vence']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
