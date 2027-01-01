"""Los tres casos de lo que todavía no pasó. Las cifras esperadas están hechas a mano: papa con límite de 15 °C, 7 % menos por grado (de 4 a 13) y probada hasta 21,7."""

from __future__ import annotations

import json
import sys
from datetime import date, timedelta
from pathlib import Path
from types import SimpleNamespace

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from enso.cadenas import cultivos_casos as c  # noqa: E402
from enso.cadenas import cultivos_limites as lim  # noqa: E402
from enso.cadenas.refresco import FuenteCambio  # noqa: E402

PAPA = lim.Regla("papa-noche", "papa", "minima", 15.0, (-7.0, -4.0, -13.0), 21.7, 4, 8, (4, 5, 6, 7, 8, 9), (), 5, {"1506": "costa"})
TOMATE = lim.Regla("tomate-cuajado", "tomate", "media", 25.0, None, None, 10, 16, (), (), None, {"1506": "costa"})
INFORME = json.loads((Path(__file__).parent / "fixtures/reports/enfen-publicado-20261222.json").read_text("utf-8"))["informe"]
PARES, MESES = dict.fromkeys(range(1, 13), 1.0), [f"2027-{m:02d}" for m in range(1, 10)]
MAR = c.Mar(date(2026, 12, 11), dict.fromkeys(MESES, 3.0))
JUEVES = date(2026, 12, 31)


def _doc(**cambia):
    """``dashboard.json`` con el informe 22 de 2026, tal como se leyó. ``cambia`` reemplaza claves de su tabla de Niño 1+2."""
    tablas = [{**t, **(cambia if t["region"] == "nino12" else {})} for t in INFORME["probabilities"]]
    return {"official": {"enfen": {"informe": {**INFORME, "probabilities": tablas}}}}


def _filas(informe, mes, **probabilidades):
    return [{"serie": f"enfen.{informe}.{k}", "lugar": "nino12", "fecha": f"{mes}-01", "valor": str(v), "publicado": informe} for k, v in probabilidades.items()]


def _lugar(visto=(), grados=PARES, normal=14.0, siembra=((4, 30.0), (5, 70.0))):
    return c.Lugar("1506", "Huaral", dict(visto), dict.fromkeys(range(1, 13), normal), grados, dict(siembra))


def _cifras(cosecha):
    return [x and (x["valor"], x["pct"], x["menos"], x["mas"]) for x in cosecha["da"]]


# --- Lo que espera el ENFEN ---------------------------------------------------------------------------------------------------

def test_se_lee_la_tabla_de_la_costa_y_no_la_del_centro_del_oceano():
    filas = c.filas(_doc())
    assert len(filas) == 80 and {(k.lugar, d.publicado) for k, d in filas.items()} == {("nino12", "2026-12-11")}
    mayo = {k.serie.rpartition(".")[2]: d.valor for k, d in filas.items() if k.fecha == "2027-05-01"}
    assert (mayo["calida_extraordinaria"], mayo["calida_fuerte"], mayo["neutro"]) == (31, 35, 4)


@pytest.mark.parametrize("cambia", [{"review": True}, {"region": "nino4"}, {"categories": {"neutro": [100] * 10}}, {"months": ["2027-01"]}])
def test_una_tabla_que_alguien_debe_mirar_o_que_cambio_de_forma_no_entra(cambia):
    with pytest.raises(FuenteCambio):
        c.filas(_doc(**cambia))


def test_un_mes_que_no_suma_cien_no_entra_y_un_sitio_sin_informe_tampoco():
    tabla = next(t for t in INFORME["probabilities"] if t["region"] == "nino12")["categories"]
    with pytest.raises(FuenteCambio, match="suman"):
        c.filas(_doc(categories={**tabla, "neutro": [50] * 10}))
    with pytest.raises(FuenteCambio):
        c.filas({"official": {"enfen": {"informe": None}}})


def test_el_icen_esperado_pesa_cada_categoria_por_su_probabilidad():
    mar = c.esperado(_filas("2026-12-11", "2027-05", calida_fuerte=50, calida_moderada=25, neutro=25), JUEVES)
    assert mar.icen == {"2027-05": pytest.approx((50 * 2.8 + 25 * 1.7 - 25 * 0.1) / 100)}


def test_si_por_el_redondeo_suman_98_el_icen_esperado_no_baja():
    mar = c.esperado(_filas("2026-12-11", "2027-05", calida_fuerte=49, calida_moderada=49), JUEVES)
    assert mar.icen["2027-05"] == pytest.approx((2.8 + 1.7) / 2)


def test_manda_el_ultimo_informe_que_ya_habia_salido_ese_dia():
    vienen = [*_filas("2026-12-11", "2027-05", neutro=100), *_filas("2027-01-10", "2027-05", calida_fuerte=100), *_filas("2026-11-27", "2027-05", calida_debil=100)]
    assert [c.esperado(vienen, d).icen["2027-05"] for d in (date(2026, 12, 1), JUEVES, date(2027, 1, 10))] == pytest.approx([0.9, -0.1, 2.8])
    assert c.esperado(vienen, date(2026, 11, 1)) is None


def test_lo_que_esperaba_hace_mes_y_medio_ya_no_sirve():
    vienen = _filas("2026-12-11", "2027-05", neutro=100)
    assert c.esperado(vienen, date(2027, 1, 25)) and c.esperado(vienen, date(2027, 1, 26)) is None


# --- Por cosecha --------------------------------------------------------------------------------------------------------------

def test_los_tres_casos_de_una_cosecha_que_no_ha_empezado():
    """Usual 14; con 3 de ICEN y un grado por cada uno, 17; con un grado más, 18. Son 2 y 3 °C sobre el límite."""
    [abril, mayo] = c._cosechas(PAPA, [_lugar()], MAR, JUEVES)
    assert _cifras(abril) == [(14, 0, 0, 0), (17, -14, -8, -26), (18, -21, -12, -39)]
    assert (abril["siembra"], abril["cosecha"], abril["desde"], abril["hasta"], abril["parte"]) == ("2027-04", "2027-09", "2027-05-10", "2027-06-13", 30)
    assert mayo["siembra"] == "2027-05" and mayo["parte"] == 70, "lo sembrado en junio o después no está en este calendario"


def test_lo_que_ya_paso_pesa_igual_en_los_tres():
    """De cinco semanas pasaron dos, a 20 °C. Usual: (2 x 20 + 3 x 14) / 5."""
    visto = [(date(2027, 5, 10), 20.0), (date(2027, 5, 17), 20.0)]
    abril = c._cosechas(PAPA, [_lugar(visto)], MAR, date(2027, 5, 23))[0]
    assert [x["valor"] for x in abril["da"]] == [16.4, 18.2, 18.8]


def test_una_cosecha_decidida_o_que_el_enfen_no_alcanza_a_mirar_no_sale():
    visto = [(date(2027, 5, 10) + k * timedelta(weeks=1), 20.0) for k in range(5)]
    assert [x["siembra"] for x in c._cosechas(PAPA, [_lugar(visto)], MAR, date(2027, 6, 13))] == ["2027-05"]
    corto = MAR._replace(icen={m: 3.0 for m in MESES if m < "2027-07"})
    assert [x["siembra"] for x in c._cosechas(PAPA, [_lugar()], corto, JUEVES)] == ["2027-04"], "lo de mayo llega hasta el 11 de julio"


def test_donde_el_mar_no_ayuda_a_acertar_solo_se_dice_lo_usual():
    assert _cifras(c._cosechas(PAPA, [_lugar(grados=None)], MAR, JUEVES)[0]) == [(14, 0, 0, 0), None, None]


def test_mas_arriba_de_lo_que_se_probo_la_perdida_no_crece_y_lo_dice():
    """22 y 23 °C: las dos se quedan en la pérdida de 21,7, que son 6,7 grados."""
    casos = c._cosechas(PAPA, [_lugar()], MAR._replace(icen=dict.fromkeys(MESES, 8.0)), JUEVES)[0]["da"]
    assert [(x["pct"], x["alMenos"]) for x in casos] == [(0, False), (-46.9, True), (-46.9, True)]


# --- Por mes ------------------------------------------------------------------------------------------------------------------

def _meses(siembra, corte=JUEVES, normal=23.0):
    [huaral] = c._por_mes(TOMATE, [_lugar(normal=normal, siembra=siembra)], MAR, corte)
    return huaral


def test_los_meses_en_que_se_pasa_el_limite():
    """23 usual, 26 con el mar que espera el ENFEN. El límite es 25 y el margen, 0,9."""
    todo_el_anio = [(m, 10.0) for m in range(1, 13)]
    huaral = _meses(todo_el_anio)
    assert huaral["valores"][0] == {"mes": "2027-01", "da": [23.0, 26.0, 27.0]} and huaral["pasa"] == [[], MESES, MESES]
    assert _meses(todo_el_anio, normal=22.8)["pasa"] == [[], [], MESES], "25,8 está dentro de lo que yerra la estimación"


def test_el_mes_que_ya_empezo_no_sale_y_el_que_no_tiene_cultivo_en_flor_tampoco():
    assert _meses([(m, 10.0) for m in range(1, 13)], date(2027, 1, 20))["valores"][0]["mes"] == "2027-02"
    assert [v["mes"] for v in _meses([(1, 10.0)])["valores"]] == ["2027-03", "2027-04", "2027-05"], "lo de enero florece de 10 a 16 semanas después: del 12 de marzo al 23 de mayo"


# --- Lo que va en el documento ------------------------------------------------------------------------------------------------

FIJO = {"firma": "Quien valida, 1 de enero", "grados": {"papa-noche": {"1506": [1.0] * 12}, "tomate-cuajado": {}}}


def _arma(regla=PAPA, con_cifra=True, mar=MAR, **fijo):
    campos, semanas = (regla.variable, regla.alimento, "1506"), {date(2026, 12, 21): 20.0}
    x = SimpleNamespace(semanal={campos: semanas}, normales={campos: dict.fromkeys(range(1, 13), 14.0)}, siembra={(regla.alimento, "15"): dict.fromkeys(range(1, 13), 1.0)})
    return c.arma(regla, con_cifra, x, mar, JUEVES, {"1506": "Huaral"}, {**FIJO, **fijo})


def test_sin_firma_sin_pronostico_o_de_una_regla_que_no_se_probo_no_hay_casos():
    assert _arma() and not _arma(firma=None) and not _arma(mar=None) and not _arma(PAPA._replace(regla="papa-sierra"))


def test_dice_de_donde_sale_hasta_cuando_vale_y_a_que_se_le_suma_el_grado():
    casos = _arma()
    assert (casos["fuente"]["fecha"], casos["vence"], casos["hasta"], casos["unGradoSobre"]) == ("2026-12-11", "2027-01-25", "2027-09", "espera")
    assert "meses" not in casos and len(casos["cosechas"]) == 4, "de abril a julio: lo de agosto llega hasta octubre"
    tomate = _arma(TOMATE, con_cifra=False)
    assert "cosechas" not in tomate and tomate["meses"][0]["valores"][0]["da"] == [14.0, None, None], "Huaral no está entre los de tomate"


# --- Cuántos grados trae cada grado de ICEN -------------------------------------------------------------------------------------

ICEN = {(a, m): float((a + m) % 4) for a in range(1991, 2027) for m in range(1, 13)}


def _semanas(grados):
    """Cada lunes de 1991 a 2026, a 14 °C más lo que diga ``grados(año, mes)``."""
    lunes = (date(1991, 1, 7) + k * timedelta(weeks=1) for k in range(52 * 35))
    return {d: 14.0 + grados(d.year, d.month) for d in lunes}


def _aprende(grados):
    campos = ("minima", "papa", "1506")
    return c.aprende({campos: _semanas(grados)}, {campos: dict.fromkeys(range(1, 13), 14.0)}, [PAPA], ICEN)


def test_aprende_los_grados_y_no_mira_despues_de_2023():
    sale = _aprende(lambda a, m: 0.8 * ICEN[a, m] if a <= 2023 else 30.0)
    assert sale["papa-noche"]["1506"] == [0.8] * 12


def test_cada_mes_aprende_de_el_y_de_sus_vecinos():
    enero = _aprende(lambda a, m: (1.0 if m in (12, 1, 2) else 0.2) * ICEN[a, m])["papa-noche"]["1506"]
    assert (enero[0], enero[5]) == (1.0, 0.2) and 0.2 < enero[2] < 1.0


def test_donde_el_calor_no_sigue_al_mar_el_lugar_queda_fuera():
    """Con el signo cambiado cada año, lo que dice un año lo desmiente el otro: «lo usual» yerra menos."""
    assert _aprende(lambda a, m: (1 if a % 2 else -1) * 1.5) == {}


def test_un_solo_evento_no_basta_para_decir_que_el_mar_ayuda():
    """La cuenta que lo prueba no puede haberlo visto: los años de mar frío no dicen nada de él. Con otro evento parecido, sí."""
    uno = {**{(1998, m): (3.0, 2.0) for m in range(1, 7)}, **{(a, m): (-0.5, 0.0) for a in (2000, 2001) for m in range(1, 13)}}
    assert not c.ayuda(uno)
    assert c.ayuda({**uno, **{(1983, m): (3.0, 2.1) for m in range(1, 7)}})


def test_lo_aprendido_que_va_con_el_codigo():
    """Solo lugares de su regla, doce meses cada uno. Las noches de la provincia de Arequipa no siguen al mar; las de los valles de Lima, casi grado por grado en mayo."""
    fijo, reglas = json.loads(c.FIJO.read_text("utf-8")), {r.regla: r for r in lim.reglas()}
    assert {*fijo["grados"]} == {*c.PROBADAS} and all({*de} <= {*reglas[k].lugares} and all(len(v) == 12 for v in de.values()) for k, de in fijo["grados"].items())
    papa = fijo["grados"]["papa-noche"]
    assert {*reglas["papa-noche"].lugares} - {*papa} == {"0401"} and all(0.9 < papa[x][4] < 1.2 for x in ("1501", "1502", "1505", "1506"))


def test_lo_que_viene_con_el_codigo_es_el_informe_que_se_leyo():
    filas = c.con_el_codigo(c.FIJO.parent)
    assert {k: d for k, d in filas.items() if d.publicado == "2026-12-11"} == c.filas(_doc())
