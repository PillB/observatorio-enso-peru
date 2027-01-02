"""Cuánta carga llega a Lima de cada lugar: por día y por mes."""

from __future__ import annotations

import gzip
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from enso.cadenas import cultivos_abasto as a  # noqa: E402


def test_lee_solo_el_alimento_que_se_pide_y_suma_los_dias_del_mes(tmp_path):
    filas = ["serie,lugar,fecha,valor,publicado", "origen.papa,15,2026-09-01,10,2026-09-02", "origen.papa,15,2026-09-30,5.5,2026-10-01", "origen.papa,15,2026-10-01,7,2026-10-02",
             "origen.papa-seca,15,2026-09-01,99,2026-09-02", "origen.limon,15,2026-09-01,99,2026-09-02"]
    with gzip.open(tmp_path / a.ORIGEN, "wt", encoding="utf-8") as f:
        f.write("\n".join(filas) + "\n")
    assert a.lee(tmp_path, "papa") == {"15": {"2026-09": 15.5, "2026-10": 7.0}}
