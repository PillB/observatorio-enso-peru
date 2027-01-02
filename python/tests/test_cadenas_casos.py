"""Los tres casos de lo que viene: con el calor usual, con el de 1998 y con el de 1983. Las cifras de los primeros están hechas a mano."""

from __future__ import annotations

import csv
import gzip
import json
import sys
from datetime import date, timedelta
from pathlib import Path
from types import SimpleNamespace

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from enso.cadenas import cultivos_casos as c  # noqa: E402
from enso.cadenas import cultivos_limites as lim  # noqa: E402

PAPA = lim.Regla("papa-noche", "papa", "minima", 15.0, 4, 8, (4, 5, 6, 7, 8, 9), (), 5, {"1506": "costa"})
TOMATE = PAPA._replace(regla="tomate-cuajado", alimento="tomate", variable="media", limite=25.0, desde=0, hasta=4, siembra=(), cosecha=None)
JUEVES, ULTIMO, SEMANA = date(2026, 12, 31), date(2026, 12, 21), timedelta(weeks=1)


def _ano(grados, ano):
    """Cada lunes que toca ese año, a los grados que diga ``grados(día)``."""
    lunes = date(ano, 1, 1) - timedelta(days=date(ano, 1, 1).weekday())
    return {d: float(grados(d)) for d in (lunes + k * SEMANA for k in range(54)) if d.year <= ano}


def _lugar(visto=(), usual=lambda d: 14, frio=lambda d: 17, caliente=lambda d: 18, siembra=((4, 30.0), (5, 70.0))):
    return c.Lugar("1506", "Huaral", dict(visto), {**_ano(caliente, 1983), **_ano(frio, 1998)}, _ano(usual, 1998), dict(siembra))


# --- El calor de esos mismos días ------------------------------------------------------------------------------------------------

def test_cada_dia_vale_lo_de_su_semana_de_ese_ano():
    """Del 10 al 16 de mayo. En 1998 el 10 fue domingo: un día de la semana del 4 y seis de la del 11."""
    x = {date(1998, 5, 4): 10.0, date(1998, 5, 11): 17.0}
    assert c.de_ese_ano(x, [date(2027, 5, 10 + k) for k in range(7)], 1998) == pytest.approx((10 + 6 * 17) / 7)


def test_el_29_de_febrero_es_el_28_de_un_ano_que_no_lo_tiene():
    assert c.de_ese_ano({date(1998, 2, 23): 20.0}, [date(2028, 2, 29)], 1998) == 20


def test_lo_usual_es_de_esos_dias_y_no_de_todo_el_mes():
    """Enfría un grado por semana, igual cada año. Lo usual del 24 al 30 de mayo no es el promedio de mayo."""
    def baja(d):
        return 40 - d.timetuple().tm_yday / 7
    historia = {d: v for a in range(1991, 2021) for d, v in _ano(baja, a).items()}
    assert c.lo_usual(historia, date(1998, 5, 25)) == pytest.approx(baja(date(1998, 5, 25)), abs=0.2)
    assert lim.usual(historia)[5] - c.lo_usual(historia, date(1998, 5, 25)) > 1


def test_se_apartan_las_semanas_que_tocan_esos_dos_anos_y_de_los_campos_que_miran_las_reglas():
    def filas(serie, lugar):
        return [{"serie": serie, "lugar": lugar, "fecha": f"{d}", "valor": "20" if d.year == 1998 else "15"} for d in (date(1981, 1, 5) + k * SEMANA for k in range(52 * 41))]
    salen = c.aparta([*filas("temperatura.minima.pisco-papa", "1506"), *filas("temperatura.maxima.pisco-papa", "1506"), *filas("temperatura.minima.pisco-papa", "2501")], [PAPA])
    fechas = [x[2] for x in salen]
    assert {x[:2] for x in salen} == {("temperatura.minima.pisco-papa", "1506")}, "ni la máxima, que la papa no mira, ni Ucayali"
    assert (fechas[0], fechas[-1], len(fechas)) == ("1982-07-26", "2015-12-28", 75 + 75 + 18), "la del 26 de julio llega al 1 de agosto de 1982, y de 2015 van de setiembre a diciembre"
    assert {x[3] for x in salen} == {15.0, 20.0} and all(15 <= x[4] <= 15.2 for x in salen), "uno de treinta años a 20 sube lo usual 0,17"


# --- Por mes --------------------------------------------------------------------------------------------------------------------

def _meses(corte=JUEVES, **lugar):
    """Cada mes siembra lo mismo. Usual 23, 1998 a 26,5 y 1983 a 24, menos en agosto de 1983, a 30."""
    de = _lugar(**{"usual": lambda d: 23, "frio": lambda d: 26.5, "caliente": lambda d: 30 if d.month == 8 else 24, "siembra": [(m, 1.0) for m in range(1, 13)], **lugar})
    return c._por_mes(TOMATE, [de], corte)[0]


def test_los_meses_que_vienen_sin_los_del_verano_y_en_cuales_se_pasa_el_limite():
    """A 25,9 o menos está en el límite y no lo pasa. Con el calor que ya hay, decir «enero como en 1998» sería una buena noticia falsa."""
    sale, de_abril = _meses(), [f"2027-{m:02d}" for m in range(4, 13)]
    assert [v["mes"] for v in sale["valores"]] == de_abril and sale["valores"][0]["da"] == [23, 26.5, 24]
    assert sale["pasa"] == [[], de_abril, ["2027-08"]]


def test_el_mes_que_ya_empezo_no_sale_y_el_que_no_tiene_cultivo_en_flor_tampoco():
    assert [v["mes"][5:] for v in _meses(date(2027, 10, 1))["valores"]] == ["11", "12", "04", "05", "06", "07", "08", "09", "10"]
    assert [v["mes"] for v in _meses(siembra=[(4, 1.0)])["valores"]] == ["2027-04", "2027-05"]


# --- Las últimas cuatro semanas, contra las de aquellos años -----------------------------------------------------------------------

def _con_antes(visto):
    """Usual 14. En 1982, a 15; en 1983, a 18; en 1997, a 16; en 1998, a 17."""
    de = _lugar(visto)
    return de._replace(antes={**_ano(lambda d: 15, 1982), **_ano(lambda d: 16, 1997), **{d: v for d, v in de.antes.items() if d.year in c.ANOS}})


def _cuatro(ultimo, grados=20.0):
    return {ultimo - k * SEMANA: grados for k in range(4)}


def test_diciembre_se_compara_con_el_de_antes_de_aquel_verano_y_enero_con_el_de_aquel_verano():
    diciembre = c._ahora([_con_antes(_cuatro(ULTIMO))], ULTIMO)
    assert (diciembre["desde"], diciembre["hasta"]) == ("2026-11-30", "2026-12-27")
    assert diciembre["entonces"] == [{"desde": "1997-11-30", "hasta": "1997-12-27"}, {"desde": "1982-11-30", "hasta": "1982-12-27"}]
    assert diciembre["lugares"] == [{"lugar": "1506", "nombre": "Huaral", "da": [6, 2, 1]}]
    enero = c._ahora([_con_antes(_cuatro(date(2027, 1, 18)))], date(2027, 1, 18))
    assert enero["entonces"] == [{"desde": "1997-12-28", "hasta": "1998-01-24"}, {"desde": "1982-12-28", "hasta": "1983-01-24"}]
    assert enero["lugares"][0]["da"] == [6, 2.7, 3.4], "8 días de la semana del 29 de diciembre o antes, a 2, y 20 a 3; 6 a 1, y 22 a 4"


def test_cuatro_semanas_que_empiezan_en_julio_se_comparan_con_las_del_mismo_anio():
    """De julio de 1997 no hay temperatura guardada: el 25 de agosto de 2027 la lista entera se habría quedado sin hacer."""
    agosto, setiembre = (c._ahora([], date(2027, *dia))["entonces"] for dia in ((8, 16), (8, 23)))
    assert agosto == [{"desde": "1998-07-26", "hasta": "1998-08-22"}, {"desde": "1983-07-26", "hasta": "1983-08-22"}]
    assert setiembre == [{"desde": "1997-08-02", "hasta": "1997-08-29"}, {"desde": "1982-08-02", "hasta": "1982-08-29"}]


def test_donde_falta_una_de_las_cuatro_semanas_no_se_compara():
    visto = _cuatro(ULTIMO)
    del visto[date(2026, 12, 7)]
    assert c._ahora([_con_antes(visto)], ULTIMO)["lugares"] == []


# --- Lo que sale y lo que no ----------------------------------------------------------------------------------------------------

def _arma(regla=PAPA, firma="la prueba", cubre=("papa", "tomate")):
    de, clave = _lugar(), (regla.variable, regla.alimento, "1506")
    de = de._replace(antes={**de.antes, **_ano(lambda d: 16, 1997), **_ano(lambda d: 15, 1982)}, usual={**de.usual, **_ano(lambda d: 14, 1983)})
    leido = SimpleNamespace(semanal={clave: {ULTIMO: 19.0}}, siembra={("papa", "15"): de.siembra, ("tomate", "15"): de.siembra})
    return c.arma(regla, leido, c.Antes(firma, frozenset(cubre), {clave: de.antes}, {clave: de.usual}), (JUEVES, ULTIMO), {"1506": "Huaral"})


def test_sin_firma_o_de_una_regla_que_no_mira_el_calor_no_hay_casos():
    assert _arma() and _arma(firma=None) is None and _arma(PAPA._replace(variable="días bajo el agua")) is None


def test_un_alimento_que_la_firma_no_cubre_no_tiene_casos():
    assert _arma(TOMATE) and _arma(TOMATE, cubre=("papa",)) is None and _arma(cubre=("papa",))


def test_dice_de_que_anos_son_de_quien_es_la_temperatura_y_quien_firmo():
    papa = _arma()
    assert (papa["nombres"], papa["evidencia"], papa["firma"]) == (["usual", "1998", "1983"], "cuenta", "la prueba") and papa["fuente"]["institucion"].startswith("SENAMHI")


def test_todos_van_por_mes_y_ninguno_dice_cuanto_se_perderia():
    """La papa iba por cosecha, con lo que rendiría de menos y los kilos que faltarían en Lima. No acertó 2023 (docs/tablero/cadenas/cultivos-2023.md)."""
    for de in (_arma(), _arma(TOMATE)):
        assert {*de} == {"nombres", "evidencia", "firma", "fuente", "ahora", "meses"} and [{*x} for x in de["meses"]] == [{"lugar", "nombre", "valores", "pasa"}]


# --- Lo que va con el código ----------------------------------------------------------------------------------------------------

def _del_codigo(tmp_path):
    (tmp_path / "firma.json").write_text('{"firma": "la prueba", "alimentos": ["papa"]}', encoding="utf-8")
    return c.lee(tmp_path / "firma.json")


def test_trae_los_dos_anos_enteros_de_cada_lugar_que_miran_las_reglas(tmp_path):
    antes = _del_codigo(tmp_path)
    for r in filter(lambda r: r.se_calcula, lim.reglas()):
        for lugar in r.lugares:
            _, x = lim.serie_de(antes.calor, r, lugar)
            assert all(date(a, 1, 1) + k * SEMANA - timedelta(days=(date(a, 1, 1) + k * SEMANA).weekday()) in x for a in c.ANOS for k in range(53)), (r.regla, lugar)
    with gzip.open(c.CALOR, "rt", encoding="utf-8", newline="") as f:
        assert {x["fecha"][:4] for x in csv.DictReader(f)} == {"1982", "1983", "1997", "1998", "2015"}


def test_la_firma_la_pone_quien_valida():
    """O no hay, y no sale nada, o dice quién y qué día."""
    fijo = json.loads(c.FIRMA.read_text("utf-8"))
    assert {*fijo} == {"firma", "hecha", "alimentos", "calendario"} and {*fijo["alimentos"]} <= {r.alimento for r in lim.reglas() if r.se_calcula} and (fijo["firma"] is None) == (fijo["hecha"] is None)
