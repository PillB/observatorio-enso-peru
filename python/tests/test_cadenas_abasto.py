"""Cuánto de lo que llega a Lima sale de los lugares de una regla. Las cifras están hechas a mano."""

from __future__ import annotations

import gzip
import sys
from datetime import date, timedelta
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from enso.cadenas import cultivos_abasto as a  # noqa: E402
from enso.cadenas import origenes  # noqa: E402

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


# --- Lo que de verdad mandaron ------------------------------------------------------------------------------------------------

TEMPORADA = ["2026-09", "2026-10", "2026-11", "2026-12"]
LUNES = [date(2020, 1, 6) + timedelta(days=7 * n) for n in range(364)]
SIN_REGLA: dict = {}


def _mes_de(lunes):
    return f"{lunes + timedelta(days=6):%Y-%m}"


def _papa(barranca=None, junin=None):
    """Cada miércoles desde 2020 hasta el 27 de diciembre de 2026: Barranca manda 40; el resto de Lima, 20; Junín, 140. Cada argumento: mes del domingo → lo que manda ese mes."""
    barranca, junin, sale = barranca or {}, junin or {}, {"15": {}, "1502": {}, "12": {}}
    for s in LUNES:
        dia, suyo = (s + timedelta(days=2)).isoformat(), barranca.get(_mes_de(s), 40.0)
        sale["1502"][dia], sale["15"][dia], sale["12"][dia] = suyo, 20 + suyo, junin.get(_mes_de(s), 140.0)
    return sale


def _llega(t, crece=1.0, sin=()):
    """El total, de las mismas cargas. ``sin``: lunes de semanas que el mercado no reportó."""
    total = {s: None if s in sin else t["15"][(s + timedelta(days=2)).isoformat()] + t["12"][(s + timedelta(days=2)).isoformat()] for s in LUNES}
    return a.Llega(total, dict.fromkeys(LUNES, crece))


def _paso(t, llega=None, pierde=None, temporada=TEMPORADA):
    return a.paso(t, "papa", ["1502"], temporada, llega or _llega(t), pierde or SIN_REGLA)


def test_lo_que_mandaron_esos_lugares_los_demas_y_lo_que_entro_a_lima():
    """Barranca baja de 40 a 20 y Junín sube de 140 a 156: los demás, de 160 a 176. A Lima entran 196 en vez de 200."""
    x = _paso(_papa(dict.fromkeys(TEMPORADA, 20.0), dict.fromkeys(TEMPORADA, 156.0)))
    assert (x["estos"], x["demas"], x["todo"], x["porMes"], x["hasta"]) == (-50, 10, -2, [-2] * 4, "2026-12-27")
    assert x["frase"] == "De setiembre a diciembre de 2026 esos valles mandaron 50 % menos papa que lo usual, y las demás regiones, 10 % más: a Lima entró lo usual."


def test_lo_usual_crece_con_el_mercado_y_trae_todos_los_anos():
    """Sin nada raro y con el mercado 25 % más grande, lo de siempre es 20 % menos que lo usual. Y 2023 cuenta como cualquier otro: es la vara de «De dónde llega»."""
    assert _paso(_papa(), _llega(_papa(), crece=1.25))["estos"] == -20
    malo = _paso(_papa({f"2023-{m}": 0.0 for m in ("08", "09", "10", "11", "12")} | {"2024-01": 0.0}))
    assert malo["estos"] == 25


def _con_navidades(t):
    """En las semanas de Navidad y Año Nuevo, Junín manda 40 % menos todos los años."""
    for s in filter(origenes.fiesta, LUNES):
        t["12"][(s + timedelta(days=2)).isoformat()] *= 0.6
    return t


def test_diciembre_tiene_la_misma_cifra_que_de_donde_llega():
    """Un lector vio 11 % menos en una pantalla y 18 % menos en la otra. Mutante: otros años, sin crecimiento, o mezclar la Navidad con las demás semanas."""
    junin = {f"{y}-{m:02}": 100.0 + 9 * (y - 2020) + 5 * m - (60 if (y, m) == (2026, 12) else 0) for y in range(2020, 2027) for m in range(1, 13)}
    t = _con_navidades(_papa({"2026-12": 10.0, "2023-12": 33.0}, junin))
    llega = _llega(t, crece=1.045)
    de = {lugar: {s: dias[(s + timedelta(days=2)).isoformat()] for s in LUNES} for lugar, dias in t.items()}
    pantalla = origenes.arma("papa", de, llega.total, llega.crece)["departamentos"]
    llego, usual = (sum(sum(d[k][-4:]) for d in pantalla) for k in ("serie", "usual"))
    assert _paso(t, llega)["porMes"][-1] == round(100 * (llego / usual - 1)) < -20


def test_una_semana_sin_reporte_no_cuenta_y_un_mes_sin_ninguna_calla():
    """Mutante: contar como cero la semana que el mercado no reportó."""
    diciembre = [s for s in LUNES if _mes_de(s) == "2026-12"]
    assert _paso(_papa(), _llega(_papa(), sin=diciembre[:1]))["porMes"] == [0] * 4
    assert _paso(_papa(), _llega(_papa(), sin=diciembre)) is None


def test_con_menos_de_tres_anos_para_comparar_no_se_dice():
    pocos = a.Llega({s: v for s, v in _llega(_papa()).total.items() if s >= date(2024, 7, 1)}, {})
    assert _paso(_papa(), pocos) is None


def test_una_temporada_que_cruza_el_ano_va_con_el_ano_en_que_termina():
    assert _paso(_papa(), temporada=["2025-12", "2026-01"])["frase"].startswith("De diciembre a enero de 2026 esos valles mandaron lo usual de papa, y las demás regiones, lo usual:")


#: La región pierde de 20 a 50 % en lo que se cosecha en diciembre.
CALOR = {("1502", "2026-12"): (-20.0, -50.0), ("1502", "2026-11"): (-1.0, -2.0)}


def test_el_calor_no_alcanza_para_explicar_diciembre():
    """Diciembre: Barranca manda 8 de 40 y a Lima entran 168 de 200. La regla quita de 20 a 50 %, y faltó 80."""
    x = _paso(_papa({"2026-12": 8.0}), pierde=CALOR)
    assert x["porMes"] == [0, 0, 0, -16] and x["frase"].endswith("a Lima entró lo usual. El peor mes fue diciembre, con 16 % menos.")
    assert x["calor"] == {"mes": "2026-12", "mandaron": -80, "quita": [20, 50],
                          "frase": "Que cada hectárea rinda menos por el calor de las noches no alcanza para explicar diciembre: quita de 20 a 50 %, y esos valles mandaron 80 % menos."}


@pytest.mark.parametrize(("manda", "pierde", "sale"), [(11.9, CALOR, True), (12.1, CALOR, False), (11.9, {("1502", "2026-12"): (-20.0, -51.0)}, False), (8.0, {}, False)],
                         ids=["de 20 quedan 11,9", "de 20 quedan 12,1", "la regla quita 51: de 19,6 quedan 11,9", "sin noches calurosas no hay de qué hablar"])
def test_solo_se_dice_si_falto_bastante_mas_de_lo_que_quita_el_calor(manda, pierde, sale):
    """De 40, la regla quita a lo más 50 %: quedan 20. Falta bastante si llegó menos del 60 % de eso. Mutante: restar los puntos, 70 − 50 = 20."""
    x = _paso(_papa({"2026-12": manda}), pierde=pierde)
    assert x["porMes"][-1] <= -10 and ("calor" in x) is sale


def test_lo_que_quita_el_calor_pesa_cada_lugar_por_lo_que_suele_mandar():
    """Ica no pierde y manda la cuarta parte: de 40 % en Barranca queda 30 % entre los dos. Mutante: el promedio simple, 20."""
    t = _papa({"2026-12": 2.0})
    t["1101"] = {d: 40 / 3 if d < "2026-11-30" else 1.0 for d in t["1502"]}
    t["11"], t["12"] = t["1101"], {d: v - t["1101"][d] for d, v in t["12"].items()}
    x = a.paso(t, "papa", ["1502", "1101"], TEMPORADA, _llega(_papa({"2026-12": 2.0})), {("1502", "2026-12"): (-20.0, -40.0)})
    assert x["calor"]["quita"] == [15, 30] and x["calor"]["mandaron"] == -94


def test_sin_un_mes_que_nombrar_no_se_habla_del_calor():
    x = _paso(_papa({"2026-12": 8.0}, {"2026-12": 172.0}), pierde=CALOR)
    assert x["porMes"][-1] == 0 and "calor" not in x and "peor mes" not in x["frase"]


def test_la_frase_con_las_cifras_de_2026():
    """Las cifras, contadas aparte en ``papa-regla-contra-lo-enviado/temporada_lo_usual.py``: 39, 15, 6 y 18."""
    x = {"meses": TEMPORADA, "estos": -40, "demas": 14, "todo": -6, "porMes": [2, 0, -7, -18]}
    assert a.frase("papa", x) == ("De setiembre a diciembre de 2026 esos valles mandaron 40 % menos papa que lo usual, y las demás regiones, 14 % más: a Lima entró 6 % menos. "
                                  "El peor mes fue diciembre, con 18 % menos.")
    assert a.frase("papa", {**x, "todo": -5, "porMes": [2, 0, -7, -9]}).endswith("más: a Lima entró lo usual.")
    assert a.frase("papa", {**x, "meses": ["2026-12"], "porMes": [-18], "todo": -18}).startswith("En diciembre de 2026 esos") and "peor" not in a.frase("papa", {**x, "meses": ["2026-12"], "porMes": [-18]})
