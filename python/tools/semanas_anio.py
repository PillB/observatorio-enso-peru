"""La copia de las últimas semanas de 2026 de dengue y leptospirosis (``enso.tablero.ext_fin_de_anio``).

Toma lo que entregó el lector de la sala diaria (``ext_diaria.lector``), guardado como ``dengue.json`` y ``leptospirosis.json``, y lo pasa por las
mismas comprobaciones que la corrida. No pide nada a la red::

    python -m tools.semanas_anio CARPETA

Solo escribe país y departamentos, y ``null`` donde hay de 1 a 4 personas o restando se sabrían.
"""

from __future__ import annotations

import argparse
import json
from datetime import datetime, timedelta
from pathlib import Path

from enso.tablero import ext_a_hoy, ext_diaria, ext_fin_de_anio, ext_ocultos, ext_serie
from enso.tablero.ext_base import Contexto


def _confirmados(leida: ext_diaria.Diaria) -> dict[str, list[int]]:
    """Domingo → [confirmados, casos]. Sin una semana con de 1 a 4 confirmados o probables."""
    casos, desde = ext_a_hoy._por_domingo(leida, leida.pais("casos")), ext_serie.TEMPORADA.isoformat()
    return {d: [n, casos[d]] for d, n in ext_a_hoy._por_domingo(leida, leida.confirmados or []).items()
            if d >= desde and not {n, casos[d] - n} & set(range(1, ext_ocultos.POCOS))}


def de(enfermedad: str, crudo: bytes) -> dict:
    ahora = datetime.combine(datetime.fromisoformat(json.loads(crudo)["corte"]), ext_diaria.HORA_CORTE, ext_diaria.LIMA) + timedelta(hours=1)
    estado: dict = {}
    leida = ext_diaria._pide(Contexto(ahora, lambda *_: crudo, estado), f"cdc-diaria-{enfermedad}", enfermedad)
    semanas = ext_serie.anota(estado, [], ahora)["semanas"]
    desde = ext_serie.DESDE.isoformat()
    return {"anio": leida.anio, "corte": leida.corte.isoformat(), "confirmados": _confirmados(leida),
            "semanas": {id_: {d: n for d, n in sorted(v.items()) if d >= desde} for id_, v in sorted(semanas.items())}}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0])
    ap.add_argument("carpeta", type=Path)
    ap.add_argument("--salida", type=Path, default=ext_fin_de_anio.COPIA)
    a = ap.parse_args(argv)
    doc = {e: de(e, (a.carpeta / f"{e}.json").read_bytes()) for e in ext_diaria.ENFERMEDADES}
    a.salida.write_text(json.dumps(doc, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    for e, suyo in doc.items():
        print(f"{e}: corte {suyo['corte']}, {len(suyo['semanas'])} series, {len(suyo['confirmados'])} semanas con confirmados")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
