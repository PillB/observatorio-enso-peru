"""Cuánto de lo que llega a Lima sale de los lugares de una regla. Las cifras están hechas a mano."""

from __future__ import annotations

import gzip
import sys
from datetime import date
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from enso.cadenas import cultivos_abasto as a  # noqa: E402

def _caso(mas):
    return {"pct": mas / 2, "menos": 0.0, "mas": mas, "alMenos": False}


PIERDE, NADA = [_caso(0.0), _caso(0.0), _caso(-9.0)], [_caso(0.0)] * 3
COSECHAS = [{"lugar": x, "nombre": n, "cosecha": m, "da": PIERDE} for x, n in (("1502", "Barranca"), ("1508", "Huaura")) for m in ("2027-09", "2027-10")]
ENERO = date(2027, 1, 1)


def _toneladas(**cambia):
    """Cada setiembre y octubre llegan 200 t: 120 de Lima, de ellas 30 de Barranca y 10 de Huaura, y 80 de Junín. En noviembre todo viene de Junín."""
    meses = [f"{y}-{m}" for y in range(2023, 2027) for m in ("09", "10")]
    de = {"15": 120.0, "1502": 30.0, "1508": 10.0, "12": 80.0, "1201": 80.0}
    return {lugar: {**dict.fromkeys(meses, t), **({f"{y}-11": 900.0 for y in range(2023, 2027)} if lugar == "12" else {}), **cambia.get(f"de_{lugar}", {})} for lugar, t in de.items()}


def test_la_parte_de_cada_lugar_y_la_de_todos_en_los_meses_de_sus_cosechas():
    """30 y 10 de 200: 15, 5 y 20 %. El denominador son los departamentos: sumar también las provincias contaría dos veces la misma papa."""
    sale = a.arma(_toneladas(), COSECHAS, ENERO)
    assert sale["pct"] == [20] * 4 and [(x["nombre"], x["pct"]) for x in sale["lugares"]] == [("Barranca", [15] * 4), ("Huaura", [5] * 4)]
    assert sale["sinNombrar"] == sale["sinPerder"] == [] and sale["temporadas"] == [[f"{y}-09", f"{y}-10"] for y in range(2023, 2027)]


def test_cada_temporada_lleva_su_cifra_y_la_ultima_va_al_final():
    sale = a.arma(_toneladas(de_1502={"2026-09": 130.0, "2026-10": 30.0}), COSECHAS, ENERO)
    assert sale["lugares"][0]["pct"] == [15, 15, 15, 40] and sale["pct"] == [20, 20, 20, 45]


@pytest.mark.parametrize("corte, ultima", [(date(2026, 12, 30), "2025-12"), (date(2026, 12, 31), "2026-12"), (date(2027, 11, 30), "2026-12")])
def test_una_temporada_entra_cuando_termino_su_ultimo_mes(corte, ultima):
    """El 30 de diciembre falta un día de diciembre; el 31 ya no."""
    assert a.temporadas(["2027-12", "2027-09"], corte)[-1] == [f"{ultima[:4]}-09", ultima]


def test_una_cosecha_de_enero_va_con_la_temporada_del_ano_en_que_empezo():
    """El 15 de enero de 2027 la que va de diciembre de 2026 a enero no ha terminado."""
    assert a.temporadas(["2027-12", "2028-01"], date(2027, 1, 15))[-1] == ["2025-12", "2026-01"]


def test_el_lugar_que_el_mercado_no_nombra_no_sale_con_un_cero():
    """Islay siembra papa, y la que llega va a nombre de la provincia de Arequipa."""
    sale = a.arma(_toneladas(), [*COSECHAS, {"lugar": "0407", "nombre": "Islay", "cosecha": "2027-09", "da": PIERDE}], ENERO)
    assert sale["sinNombrar"] == ["Islay"] and [x["nombre"] for x in sale["lugares"]] == ["Barranca", "Huaura"] and sale["pct"] == [20] * 4


def test_el_lugar_que_no_pierde_en_ninguno_de_los_casos_no_suma():
    """Huaura no pierde en ninguna de sus dos cosechas: quedan los 30 de 200 de Barranca. Si pierde en una sola, entra con todo lo suyo."""
    de = lambda setiembre: [*COSECHAS[:2], {**COSECHAS[2], "da": setiembre}, {**COSECHAS[3], "da": NADA}]  # noqa: E731
    sin, con = a.arma(_toneladas(), de(NADA), ENERO), a.arma(_toneladas(), de(PIERDE), ENERO)
    assert sin["pct"] == [15] * 4 and sin["sinPerder"] == ["Huaura"] and [x["nombre"] for x in sin["lugares"]] == ["Barranca"]
    assert con["pct"] == [20] * 4 and con["sinPerder"] == [] and a.arma(_toneladas(), [{**c, "da": NADA} for c in COSECHAS], ENERO) is None


def test_el_que_ni_pierde_ni_lo_nombra_el_mercado_sale_una_sola_vez():
    sale = a.arma(_toneladas(), [*COSECHAS, {"lugar": "0407", "nombre": "Islay", "cosecha": "2027-09", "da": NADA}], ENERO)
    assert sale["sinNombrar"] == ["Islay"] and sale["sinPerder"] == []


def _lima(*da, lugares=("1502", "1508"), **cambia):
    """Cada lugar con sus cosechas de setiembre y octubre, y una de ``da`` por lugar."""
    cosechas = [{"lugar": x, "nombre": x, "cosecha": m, "da": casos} for x, casos in zip(lugares, da, strict=True) for m in ("2027-09", "2027-10")]
    return a.arma(_toneladas(**cambia), cosechas, ENERO)["lima"]


def _entre(menos, mas):
    return {"pct": (menos + mas) / 2, "menos": menos, "mas": mas, "alMenos": False}


def test_lo_que_faltaria_en_lima_es_lo_que_manda_cada_lugar_por_lo_que_pierde():
    """De cada 100 kg, Barranca manda 15 y Huaura 5. Si Barranca pierde de 20 a 60 %, faltan de 3 a 9; si Huaura pierde además de 20 a 40, de 4 a 11."""
    barranca, huaura = [_caso(0.0), _entre(-20, -60), _entre(-20, -60)], [_caso(0.0), _caso(0.0), _entre(-20, -40)]
    assert _lima(barranca, huaura) == {"meses": ["2027-09", "2027-10"], "da": [None, [3, 9], [4, 11]]}


def test_va_de_la_temporada_en_que_faltaria_menos_a_la_que_mas():
    """En 2024 Barranca no mandó nada, y en 2025 mandó 90 de 200 cada mes: de 0 a 45 × 60 %. En 2026, lo de siempre."""
    sale = _lima([_caso(0.0), _entre(-20, -60), _entre(-20, -60)], NADA, de_1502={"2024-09": 0.0, "2024-10": 0.0, "2025-09": 90.0, "2025-10": 90.0})
    assert sale["da"] == [None, [0, 27], [0, 27]]


def test_cada_mes_con_la_perdida_de_su_cosecha():
    """Barranca manda 30 t de las 200 de cada mes. En setiembre pierde 40 %, en octubre nada: 12 de 400."""
    cosechas = [{"lugar": "1502", "nombre": "Barranca", "cosecha": m, "da": [_caso(0.0), _caso(0.0), _entre(-x, -x)]} for m, x in (("2027-09", 40), ("2027-10", 0))]
    assert a.arma(_toneladas(), cosechas, ENERO)["lima"]["da"][2] == [3, 3]
    assert a.arma(_toneladas(de_1502={"2023-09": 10.0, "2023-10": 50.0}), cosechas, ENERO)["lima"]["da"][2] == [1, 3], "las 50 de octubre no pierden"
    octubre = [{**c, "da": x["da"]} for c, x in zip(cosechas, reversed(cosechas), strict=True)]
    assert a.arma(_toneladas(de_1502={"2023-09": 10.0, "2023-10": 50.0}), octubre, ENERO)["lima"]["da"][2] == [3, 5], "y si la que pierde es la de octubre, sí"


def test_si_solo_pierde_un_lugar_que_el_mercado_no_nombra_no_se_pone_un_cero():
    """Un [0, 0] diría que en Lima no falta nada. De Islay no se sabe cuánto llega."""
    sale = _lima([_caso(0.0), _caso(0.0), _entre(-20, -60)], [_caso(0.0), _entre(-20, -60), _entre(-20, -60)], lugares=("1502", "0407"))
    assert sale["da"] == [None, None, [3, 9]]


def test_si_falta_una_temporada_o_no_viene_ninguna_cosecha_no_se_dice():
    """Con tres años no se completa la cuenta con uno a medias: no sale."""
    faltan = {lugar: {m: t for m, t in por_mes.items() if m != "2023-10"} for lugar, por_mes in _toneladas().items()}
    assert a.arma(faltan, COSECHAS, ENERO) is None and a.arma(_toneladas(), [], ENERO) is None


def test_lee_solo_el_alimento_que_se_pide_y_suma_los_dias_del_mes(tmp_path):
    filas = ["serie,lugar,fecha,valor,publicado", "origen.papa,15,2026-09-01,10,2026-09-02", "origen.papa,15,2026-09-30,5.5,2026-10-01", "origen.papa,15,2026-10-01,7,2026-10-02",
             "origen.papa-seca,15,2026-09-01,99,2026-09-02", "origen.limon,15,2026-09-01,99,2026-09-02"]
    with gzip.open(tmp_path / a.ORIGEN, "wt", encoding="utf-8") as f:
        f.write("\n".join(filas) + "\n")
    assert a.lee(tmp_path, "papa") == {"15": {"2026-09": 15.5, "2026-10": 7.0}}
