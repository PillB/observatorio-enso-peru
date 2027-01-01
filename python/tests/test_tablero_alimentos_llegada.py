"""«Llega a Lima» frente a las toneladas de cada día que da el SIEA.

El 30 de diciembre se leyó el tablero cuando dos mercados aún no terminaban de cargar el 28 y el 29: huevos salió con +5,2 % y era +17,0 %.
Aquí los totales y los cambios se rehacen sumando los días, así que una lectura a medias deja de cuadrar.
"""

import gzip
import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
DOC = json.loads((ROOT / "public/assets/tablero/alimentos/precios.json").read_text(encoding="utf-8"))
SIEA = json.loads(gzip.decompress((Path(__file__).parent / "fixtures/tablero/alimentos-diario/siea-llegada-lima-tres-meses-2026-12-31.json.gz").read_bytes()))
CON_LLEGADA = {x["n"]: x["lima"] for x in DOC["alimentos"] if x.get("lima")}
CORTE = int(next(f["datosHasta"] for f in DOC["fuentes"] if f["id"] == "lima")[-2:])


def suma(alimento, mes):
    return sum(SIEA["toneladas"][alimento][mes][:CORTE])


def test_la_lectura_trae_cada_alimento_y_cada_dia_del_corte():
    assert set(SIEA["toneladas"]) == set(CON_LLEGADA)
    assert all(len(dias) >= CORTE for meses in SIEA["toneladas"].values() for dias in meses.values())


@pytest.mark.parametrize("alimento", CON_LLEGADA)
def test_lo_que_llega_a_lima_es_la_suma_de_sus_dias(alimento):
    dice, hoy = CON_LLEGADA[alimento], suma(alimento, "2026-12")
    assert dice["toneladas"] == pytest.approx(hoy, abs=1)
    assert dice["mes"] == pytest.approx((hoy / suma(alimento, "2026-11") - 1) * 100, abs=0.05)
    assert dice["anual"] == pytest.approx((hoy / suma(alimento, "2025-12") - 1) * 100, abs=0.05)
