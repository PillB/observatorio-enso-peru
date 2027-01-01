"""Lo que costó la comida en 1998, vuelto a contar desde el cuadro del INEI. ``inei-mayorista-1995-1998.csv``: el cuadro 2.91 del Compendio de estadísticas económicas 1998-99, soles por kilo
al por mayor en el Mercado Mayorista N.° 1 de Lima, y el índice de precios de Lima de esos meses (1994 = 100). La cuenta es la que dice ``usual``: el mismo mes y los dos de al lado, de 1995 y
de 1996, sin la inflación. De diciembre de 1994 no hay cuadro: enero de 1995 va con su mes y el que sigue."""

import csv
import json
from pathlib import Path
from statistics import fmean, median

import pytest

AQUI = Path(__file__).parent
CARO = json.loads((AQUI.parent / "enso" / "data" / "cadenas" / "caro-1998.json").read_text(encoding="utf-8"))
with (AQUI / "fixtures" / "cadenas" / "inei-mayorista-1995-1998.csv").open(encoding="utf-8") as f:
    FILAS = [*csv.DictReader(f)]
#: Meses desde enero de 1995 → lo que costaba cada uno, en soles de un mismo año.
REAL = [{a: float(v) / float(x["ipc"]) for a, v in x.items() if a not in ("anio", "mes", "ipc")} for x in FILAS]


def _usual(alimento, mes):
    """``mes``: de 0 a 11."""
    return fmean(fmean(REAL[i][alimento] for i in range(max(n - 1, 0), n + 2)) for n in (mes, mes + 12))


#: 1998 empieza 36 meses después.
MAS = {a: [100 * (REAL[36 + m][a] / _usual(a, m) - 1) for m in range(12)] for a in REAL[0]}


def test_el_cuadro_tiene_sus_cuarenta_y_ocho_meses_en_orden():
    assert [(int(x["anio"]), int(x["mes"])) for x in FILAS] == [(a, m) for a in range(1995, 1999) for m in range(1, 13)] and len(MAS) == CARO["de"] == 12


def test_cada_mes_lleva_lo_del_alimento_de_en_medio_y_cuantos_estaban_caros():
    assert [round(median(MAS[a][m] for a in MAS)) for m in range(12)] == CARO["meses"]
    assert [sum(MAS[a][m] >= 25 for a in MAS) for m in range(12)] == CARO["cuantas"], "caro es un cuarto más que lo usual"


@pytest.mark.parametrize("alimento", ["papa", "cebolla", "tomate", "zanahoria"])
def test_cada_alimento_lleva_lo_suyo(alimento):
    assert [round(x) for x in MAS[alimento]] == CARO["alimentos"][alimento]


def test_la_frase_dice_lo_que_dice_el_cuadro():
    """«De abril a junio, 8 o 9 de doce. En setiembre ya eran cuatro, y una era la papa, a más del doble. En noviembre la papa volvió a lo de siempre.»"""
    cuantas = CARO["cuantas"]
    assert {*cuantas[3:6]} == {8, 9} and max(cuantas[:3] + cuantas[6:]) < 8 and cuantas[8] == 4
    assert "de abril a junio: cada mes, 8 o 9 de doce" in CARO["frases"][0] and "En setiembre ya eran cuatro, y una era la papa, a más del doble" in CARO["frases"][0]
    assert MAS["papa"][8] > 100 and abs(MAS["papa"][10]) < 5 and "En noviembre la papa volvió a lo de siempre" in CARO["frases"][0]
