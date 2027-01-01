"""Desbordes frente al umbral rojo (enso/estaciones/rios.py y tools/backtest_rios.py, docs/estaciones-y-rios.md).

Los datos publicados se revisan contra sus propias reglas, y el estudio de 45 años se rehace con el caudal real de El
Tigre (CAMELS-PE, CC BY 4.0) y contado además por otro camino.
"""

from __future__ import annotations

import csv
import gzip
import json
import math
import re
from datetime import date, timedelta
from pathlib import Path

import pytest

np = pytest.importorskip("numpy")
from jsonschema import Draft202012Validator  # noqa: E402

from enso.estaciones import rios  # noqa: E402
from tools import backtest_rios as bt  # noqa: E402
from tools import umbrales_rios as ur  # noqa: E402

FIX = Path(__file__).parent / "fixtures" / "estaciones"
ESQUEMA = Path(__file__).resolve().parents[2] / "docs/estaciones/desbordes.schema.json"


ROJO = {"valor": 100, "publicado": "2026-01", "fuente": "https://a.gob.pe/x", "emisor": "SENAMHI", "citado": None, "critico": False}
DICHO = {"fecha": "2026-02-10", "valor": 80, "cuando": "2024", "quien": "ANA", "fuente": "https://a.pe/n"}


NADA = {"fuenteDesborde": None, "salida": None, "lugar": None, "km": None, "tramo": None, "alcance": None}


H90 = {"placebo": {"p": 0.01}, "explica": True, "alRojo": {"crecidas": 5, "conRegistro": 1}, "al90": {"crecidas": 9, "conRegistro": 3}}


def _estacion(**k):
    return {"codigo": "x", "nombre": "X", "rio": "R", "departamento": "D", "unidad": "m³/s", "enVivo": True, "cauce": None,
            "rojo": {**ROJO, "otros": []}, **k}


def _caso(valor, desborde="si", **k):
    si = desborde == "si"
    return {"id": f"c{valor}{desborde}{k.get('fecha', '')}", "estacion": "x", "fecha": "2025-03-01", "valor": valor, "unidad": "m³/s",
            "declarado": None, "desborde": desborde, "salida": None, "lugar": "Allí" if si else None, "km": 5 if si else None, "tramo": "mismo" if si else None,
            "alcance": "cultivos" if si else None, "confianza": "alta", "nota": None, "fuenteValor": "https://a.pe/v",
            "fuenteDesborde": "https://a.pe/d" if si else None, **k}


def _color(color, quien="SENAMHI"):
    return {"color": color, "quien": quien, "fuente": "https://a.pe/c"}


def _aparte(*casos):
    """Un caso por mes, para que cada uno sea una crecida distinta."""
    return [{**c, "fecha": f"2025-{k:02d}-01"} for k, c in enumerate(casos, 1)]


# --- Los datos que se publican -------------------------------------------------------------------------------------------

def test_el_documento_cumple_el_esquema_y_no_depende_de_la_hora():
    doc = rios.documento()
    esquema = json.loads(ESQUEMA.read_text(encoding="utf-8"))
    Draft202012Validator.check_schema(esquema)
    assert list(Draft202012Validator(esquema).iter_errors(doc)) == []
    assert rios.documento() == doc and len(doc["estaciones"]) >= 50


def test_cada_desborde_afirmado_tiene_fuente_propia():
    _, casos, _ = rios.lee()
    dicho = [c for c in casos if c["desborde"] == "si"]
    assert len(dicho) >= 60
    assert all(c["fuenteDesborde"] for c in dicho)
    # la misma página puede dar el caudal y el desborde, pero no debería ser lo normal
    assert sum(c["fuenteDesborde"] == c["fuenteValor"] for c in dicho) < 0.5 * len(dicho)


def _contradice(rojo: dict, c: dict) -> bool:
    """¿El SENAMHI le dio después a un caudal un color que ese rojo no permite? 5,45 m contra 5,5 es redondeo."""
    d = c["declarado"]
    if not d or d["quien"] != "SENAMHI" or c["fecha"][:7] < rojo["publicado"][:7]:
        return False
    holgura = 0.02 * rojo["valor"] if c["unidad"] == "m³/s" else 0.05                 # en m s.n.m., 2 % serían más de 2 metros
    return c["valor"] < rojo["valor"] - holgura if d["color"] == "rojo" else c["valor"] > rojo["valor"] + holgura


def test_ningun_rojo_vigente_contradice_un_color_que_el_senamhi_dio_despues():
    """Así se vio que los 720 m³/s de Yonán ya no valen: en marzo de 2026 el SENAMHI puso en rojo 438."""
    estaciones, casos, _ = rios.lee()
    malos = [(estaciones[c["estacion"]]["nombre"], c["fecha"], c["valor"]) for c in casos
             if estaciones[c["estacion"]]["rojo"] and _contradice(estaciones[c["estacion"]]["rojo"], c)]
    assert malos == []


VIEJOS = {"Yonán": ("4726E508", 720), "Sayán": ("4724966C", 86), "Tambogrande": ("47E0522C", 1200), "Yurimaguas": ("230602", 134.7)}


@pytest.mark.parametrize("codigo, valor", VIEJOS.values(), ids=VIEJOS)
def test_los_rojos_que_se_dejaron_si_estaban_contradichos(codigo, valor):
    estaciones, casos, _ = rios.lee()
    viejo = next(r for r in estaciones[codigo]["rojo"]["otros"] if r["valor"] == valor)
    assert any(_contradice(viejo, c) for c in casos if c["estacion"] == codigo)


@pytest.mark.parametrize("cambio, dice", [
    ({"fuenteDesborde": None}, "falta la fuente"), ({"lugar": ""}, "falta lugar"), ({"estacion": "y"}, "desconocida"),
    ({"unidad": "m"}, "unidad"), ({"valor": 0}, "valor y fuente"), ({"fuenteValor": "http://a.pe"}, "valor y fuente"),
    ({"desborde": "quizás"}, "fuera de lista"), ({"desborde": "no"}, "fuera de lista"), ({"desborde": "sin_dato"}, "lo que no se sabe"),
    ({"km": 51}, "a 51 km no es el mismo tramo"), ({"km": -1}, "falta la distancia"), ({"km": None}, "falta la distancia"), ({"declarado": _color("rosado")}, "color declarado"), ({"declarado": _color("rojo", "un diario")}, "color declarado"),
    ({"declarado": {**_color("rojo"), "fuente": None}}, "color declarado"),
    ({"salida": "después"}, "salida fuera de lista"), ({"desborde": "sin_dato", **NADA, "salida": "antes"}, "lo que no se sabe"),
    ({"rojoEntonces": {"valor": 0, "quien": "COEN", "fuente": "https://a.gob.pe/r"}}, "rojo de entonces"),
    ({"rojoEntonces": {"valor": 90, "quien": "un diario", "fuente": "https://a.gob.pe/r"}}, "rojo de entonces"),
    ({"rojoEntonces": {"valor": 90, "quien": "COEN", "fuente": None}}, "rojo de entonces"),
    ({"rojoEntonces": {"valor": 90, "quien": "COEN", "fuente": "https://a.pe/r"}}, "enlace oficial"),
    ({"fuenteValor": "https://otro.pe\\@senamhi.gob.pe/x"}, "valor y fuente"),
    ({"fuenteValor": "https://otro.pe\\senamhi.gob.pe/x"}, "valor y fuente"), ({"fuenteValor": "https://otro.pe/x y"}, "valor y fuente"), ({"fuenteDesborde": "https://a.gob.pe@otro.pe/x"}, "falta la fuente"),
    ({"desborde": "sin_dato", **NADA, "fuenteDesborde": "https://a.pe/d"}, "lo que no se sabe"),
    ({"desborde": "sin_dato", **NADA, "tramo": "mismo"}, "lo que no se sabe"), ({"desborde": "sin_dato", **NADA, "lugar": "Allí"}, "lo que no se sabe"), ({"fecha": "1999-05"}, "isoformat")])
def test_un_caso_mal_escrito_no_se_publica(cambio, dice):
    with pytest.raises(ValueError, match=dice):
        rios.revisa_caso({**_caso(120), **cambio}, {"x": _estacion()})


#: Lo que diría una nota para calmar, con las palabras de los partes y de la prensa.
UN_NO = ("La autoridad dijo que las obras evitaron desbordes.", "No se desbordó el 13.", "Ese año no hubo desborde.", "Fue una falsa alarma.",
         "El COER informó que con menos de 1.000 no se registraron desbordes.", "El agua no llegó a desbordarse.", "El río no se ha desbordado.",
         "Los sacos evitaron que se desbordara.", "No hubo inundación.", "Las defensas impidieron que el agua se saliera.", "El alcalde descartó un desborde.",
         "Pasó sin causar inundaciones.", "Ningún desborde ese día.", "No hay riesgo.", "Nunca se desbordó.", "Tampoco se salió el río.")


#: Cada texto libre que se publica, con esa frase puesta en él.
DE_UN_CASO = {"nota": lambda t: {"nota": t}, "lugar": lambda t: {"lugar": t},
              "otro río": lambda t: {"tramo": "otro_rio", "otroRio": t, "km": None, "otras": ["https://a.pe/o"]}}
DE_UNA_ESTACION = {"cauce": lambda t: {"cauce": {"desde": "2025-06-01", "nota": t, "fuente": "https://a.pe/c"}},
                   "quién cita el rojo": lambda t: {"rojo": {**ROJO, "citado": t, "otros": []}},
                   "quién cita otro rojo": lambda t: {"rojo": {**ROJO, "otros": [{**ROJO, "valor": 90, "citado": t}]}},
                   "cuándo lo dijo": lambda t: {"dicho": {**DICHO, "cuando": t}},
                   "por qué no sirve": lambda t: {"rojo": None, "noSirve": [{**ROJO, "unidad": "m", "motivo": t}]}}
SI_VALE = "La fuente no da la hora ni el día exacto del desborde. No nombra la estación."


@pytest.mark.parametrize("dicho", UN_NO)
def test_ningun_texto_libre_puede_decir_que_no_se_desbordo(dicho):
    """«La fuente no da la hora del desborde» sí se puede escribir."""
    for donde, pone in DE_UN_CASO.items():
        rios.revisa_caso(_caso(120, **pone(SI_VALE)), {"x": _estacion()})
        with pytest.raises(rios.DatoMalo, match="solo hay «se desbordó» o «no se sabe»"):
            rios.revisa_caso(_caso(120, **pone(dicho)), {"x": _estacion()})
            pytest.fail(donde)
    for donde, pone in DE_UNA_ESTACION.items():
        rios.revisa_estacion(_estacion(**pone(SI_VALE)))
        with pytest.raises(rios.DatoMalo, match="solo hay «se desbordó» o «no se sabe»"):
            rios.revisa_estacion(_estacion(**pone(dicho)))
            pytest.fail(donde)


MALOS = [({"valor": 0}, "valor y fuente"), ({"valor": -5}, "valor y fuente"), ({"fuente": "http://a.pe"}, "valor y fuente"),
         ({"fuente": "https://otro.pe\\@senamhi.gob.pe/x"}, "valor y fuente"),
         ({"emisor": "un diario"}, "de la autoridad|quién publica el rojo"), ({"emisor": None}, "de la autoridad|quién publica el rojo"),
         ({"fuente": "https://rpp.pe/x"}, "no es de la autoridad"), ({"fuente": "https://gob.pe.otro.com/x"}, "no es de la autoridad"), ({"publicado": "2026"}, "isoformat"), ({"publicado": "2026-13"}, "month"),
         ({"critico": None}, "dice sí o no")]


@pytest.mark.parametrize("cambio, dice", [*MALOS, ({"valor": 120}, "repetido")])
def test_un_rojo_mal_escrito_no_se_publica_ni_como_el_vigente_ni_como_otro(cambio, dice):
    otro = {**ROJO, "valor": 120}
    for rojo in ({**ROJO, **cambio, "otros": [otro]}, {**ROJO, "valor": 90, "otros": [otro, {**ROJO, **cambio}]}):
        with pytest.raises(ValueError, match=dice):
            rios.revisa_estacion(_estacion(rojo=rojo))


def test_un_rojo_que_no_dice_de_quien_es_no_se_usa_para_comparar_pero_se_muestra():
    """El SENAMHI publicó 580, y un diario da 950 sin decir quién lo fija."""
    diario = {**ROJO, "valor": 950, "emisor": None, "citado": "El Pueblo", "publicado": "2026-01-25"}
    with pytest.raises(rios.DatoMalo, match="tiene que ser de la autoridad"):
        rios.revisa_estacion(_estacion(rojo={**diario, "otros": [ROJO]}))
    e = _estacion(rojo={**ROJO, "valor": 580, "otros": [diario]})
    rios.revisa_estacion(e)
    f = rios.ficha(e, [_caso(603)], None)
    assert f["lectura"] == "desde_el_rojo" and "También se publicó: 950 m³/s, según El Pueblo, que no dice quién lo fija (25 ene 2026)." in f["texto"]


@pytest.mark.parametrize("cambio, dice", [({"dicho": {**DICHO, "valor": 0}}, "lo que dijo la autoridad"),
                                          ({"dicho": {**DICHO, "quien": "un diario"}}, "lo que dijo la autoridad"),
                                          ({"dicho": {**DICHO, "fuente": None}}, "lo que dijo la autoridad")])
def test_solo_la_autoridad_afirma_un_desborde_sin_dia(cambio, dice):
    with pytest.raises(rios.DatoMalo, match=dice):
        rios.revisa_estacion(_estacion(**cambio))


def test_una_estacion_repetida_no_pisa_a_la_otra(tmp_path):
    e = json.dumps({"estaciones": [_estacion(), _estacion(rio="Otro")]})
    (tmp_path / "estaciones.json").write_text(e, encoding="utf-8")
    with pytest.raises(rios.DatoMalo, match="códigos repetidos"):
        rios.lee(tmp_path)


def test_con_un_dato_malo_el_comando_falla_y_no_escribe(tmp_path, monkeypatch, capsys):
    for n in ("estaciones.json", "historial.json", "casos.json"):
        (tmp_path / n).write_bytes((rios.DATOS / n).read_bytes())
    d = json.loads((tmp_path / "casos.json").read_text(encoding="utf-8"))
    d["casos"].append(d["casos"][0])
    (tmp_path / "casos.json").write_text(json.dumps(d), encoding="utf-8")
    bueno = rios.documento
    monkeypatch.setattr(rios, "documento", lambda: bueno(tmp_path))
    assert rios.main(["--salida", str(tmp_path / "s.json")]) == 2 and not (tmp_path / "s.json").exists()
    assert "::error::ríos: DatoMalo: casos.json: hay casos repetidos" in capsys.readouterr().err


# --- Qué se dice ---------------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("casos, lectura, cual", [
    ([_caso(99.9), _caso(150)], "bajo_el_rojo", 99.9),
    ([_caso(100), _caso(150)], "desde_el_rojo", 100),
    ([_caso(150), _caso(80, "sin_dato")], "desde_el_rojo", 150),                   # el silencio no pone el número
    ([_caso(150), _caso(80, tramo="lejos"), _caso(70, tramo="arriba")], "desde_el_rojo", 150),
    ([_caso(150), _caso(80, confianza="baja")], "desde_el_rojo", 150),
    ([_caso(130, "sin_dato"), _caso(120, "sin_dato")], "sin_desborde_confirmado", None),
    # Una medida de otro momento no dice con cuánta agua salió: cede ante cualquiera que sí lo diga.
    ([_caso(150), _caso(80, salida="despues")], "desde_el_rojo", 150), ([_caso(150), _caso(80, salida="antes")], "antes_de_la_medida", 80),
    ([_caso(95), _caso(80, salida="antes"), _caso(70, salida="despues")], "bajo_el_rojo", 95),
    ([_caso(97), _caso(95, salida="con_menos")], "bajo_el_rojo", 95),
    ([_caso(130, salida="despues"), _caso(120, salida="despues")], "despues_de_la_medida", 120)])
def test_el_numero_sale_del_desborde_confirmado_mas_bajo_del_mismo_tramo(casos, lectura, cual):
    f = rios.ficha(_estacion(), _aparte(*casos), None)
    assert f["lectura"] == lectura
    assert next((c["valor"] for c in f["casos"] if c["id"] == f["desbordeDesde"]), None) == cual


def test_las_crecidas_en_rojo_se_cuentan_con_dos_respuestas():
    """Cinco crecidas, cuatro en rojo; una con desborde aquí. La de otro tramo cuenta como «no se sabe», no como «no»."""
    casos = _aparte(_caso(100), _caso(120, tramo="lejos"), _caso(130, "sin_dato"), _caso(140, "sin_dato"), _caso(99, "sin_dato"))
    f = rios.ficha(_estacion(), casos, None)
    assert f["enRojo"] == {"total": 4, "conDesborde": 1, "sinSaberse": 3, "conOtroRojo": 0, "conColorMenor": 0}
    assert "Llegó al rojo en 4 crecidas revisadas: hay desborde confirmado cerca de aquí en 1; de las otras 3 no se sabe." in f["texto"]


@pytest.mark.parametrize("casos, frase", [
    ([_caso(130)], "Llegó al rojo en una crecida revisada, con desborde confirmado."),
    ([_caso(130), _caso(140)], "Llegó al rojo en 2 crecidas revisadas, todas con desborde confirmado."),
    ([_caso(130), _caso(140, "sin_dato")], "Llegó al rojo en 2 crecidas revisadas: hay desborde confirmado cerca de aquí en 1; de la otra no se sabe.")])
def test_la_cuenta_de_crecidas_en_rojo_se_lee_bien_con_una_y_con_varias(casos, frase):
    assert rios.ficha(_estacion(), _aparte(*casos), None)["texto"].endswith(frase)


def test_si_de_ninguna_crecida_en_rojo_se_sabe_no_se_cuenta_como_sin_desborde():
    f = rios.ficha(_estacion(), _aparte(_caso(130, "sin_dato"), _caso(140, "sin_dato")), None)
    assert f["texto"].endswith("Llegó al rojo en 2 crecidas revisadas, y no se sabe si se desbordó cerca de aquí.")


@pytest.mark.parametrize("color, lectura, frase", [
    ("naranja", "bajo_el_rojo", "Ya se desbordó con menos agua que el rojo: 169 m³/s"),
    ("rojo", "desde_el_rojo", "Se desbordó en la crecida del 1 mar 2025, en la que se midieron 169 m³/s."),
    (None, "sin_rojo_publicado", "Se desbordó en la crecida del 1 mar 2025, en la que se midieron 169 m³/s.")])
def test_sin_el_numero_del_rojo_vale_el_color_que_dio_la_autoridad(color, lectura, frase):
    """Como en Los Molinos el 17 de febrero de 2026: no hay número, y ese día la estación estaba en naranja."""
    f = rios.ficha(_estacion(rojo=None), [_caso(169, declarado=_color(color) if color else None)], None)
    assert f["lectura"] == lectura and f["texto"].startswith(frase)
    assert (f"El 1 mar 2025, el SENAMHI tenía esta estación en {color}." in f["texto"]) == (color is not None)
    assert "No se halló con cuántos m³/s empieza hoy su rojo." in f["texto"] and f["enRojo"]["total"] == (color == "rojo")


def test_una_crecida_que_fue_roja_con_un_rojo_mas_bajo_se_cuenta_y_se_dice():
    """Si el rojo sube, una crecida que fue roja con el viejo queda bajo el de hoy. No por eso deja de contar."""
    rojo = {**ROJO, "valor": 950, "publicado": "2026-01-25", "otros": [{**ROJO, "valor": 580, "publicado": "2026-12-24", "emisor": "ANA"}]}
    casos = _aparte(_caso(603, declarado=_color("rojo", "COEN")), _caso(1000), _caso(700, "sin_dato", declarado=_color("naranja")))
    f = rios.ficha(_estacion(rojo=rojo), casos, None)
    assert f["lectura"] == "bajo_el_rojo" and f["enRojo"] == {"total": 2, "conDesborde": 2, "sinSaberse": 0, "conOtroRojo": 1, "conColorMenor": 0}
    assert ("El 1 ene 2025, el COEN tenía esta estación en rojo. El rojo con que se compara es 950 m³/s, según el SENAMHI (25 ene 2026). "
            "También se publicó: 580 m³/s, según la ANA (leído el 24 dic 2026).") in f["texto"]
    assert f["texto"].endswith("todas con desborde confirmado. En una de ellas, para la autoridad ya era rojo con menos agua que la de este rojo.")


@pytest.mark.parametrize("entonces, total", [(80, 1), (90, 1), (91, 0), (None, 0)])
def test_una_crecida_que_paso_el_rojo_que_regia_cuenta_aunque_nadie_escribiera_el_color(entonces, total):
    """Como en Chosica el 16 de marzo de 2017: 116 m³/s, cuando el límite era 100. Con el de hoy, 120, no llegaba."""
    r = {"valor": entonces, "quien": "COEN", "fuente": "https://a.pe/r"}
    f = rios.ficha(_estacion(), [_caso(90, **({"rojoEntonces": r} if entonces else {}))], None)
    assert f["lectura"] == "bajo_el_rojo" and (f["enRojo"]["total"], f["enRojo"]["conDesborde"], f["enRojo"]["conOtroRojo"]) == (total,) * 3
    assert (f"Por esos días, el COEN usaba {entonces} m³/s como rojo." in f["texto"]) == bool(total)
    assert ("con desborde confirmado. En esa, para la autoridad ya era rojo" in f["texto"]) == bool(total)


@pytest.mark.parametrize("colores, menor, frase", [
    (["naranja"], 1, "En esa, la autoridad la tenía en un color más bajo que el rojo."),
    (["naranja", None], 1, "En una de ellas, la autoridad la tenía en un color más bajo que el rojo."),
    (["amarillo", "naranja"], 2, "En todas, la autoridad la tenía en un color más bajo que el rojo."), (["rojo"], 0, "no se sabe si se desbordó cerca de aquí.")])
def test_si_la_autoridad_no_la_tenia_en_rojo_se_dice(colores, menor, frase):
    """Como en Sayán en abril de 2022: 95,86 pasa el rojo de la ANA, y el SENAMHI lo tenía en naranja."""
    casos = _aparte(*(_caso(110 + k, "sin_dato", declarado=_color(c) if c else None) for k, c in enumerate(colores)))
    f = rios.ficha(_estacion(), casos, None)
    assert f["enRojo"]["conColorMenor"] == menor and f["texto"].endswith(frase)


def test_el_naranja_de_una_medida_menor_de_la_misma_crecida_no_contradice_al_rojo():
    """El lunes, 60 en naranja; el miércoles, 130 sin color. Nadie llamó naranja a los 130."""
    casos = [_caso(60, "sin_dato", id="a", fecha="2026-03-02", declarado=_color("naranja")), _caso(130, "sin_dato", id="b", fecha="2026-03-04")]
    k = rios.ficha(_estacion(), casos, None)["enRojo"]
    assert (k["total"], k["conColorMenor"]) == (1, 0)


@pytest.mark.parametrize("rojas, arriba, frase", [(1, 0, "En esa"), (2, 0, "En todas"), (2, 1, "En 2 de ellas")])
def test_cuantas_tuvieron_otro_rojo_se_lee_bien_con_todas_y_con_algunas(rojas, arriba, frase):
    casos = [_caso(50 + k, "sin_dato", declarado=_color("rojo")) for k in range(rojas)] + [_caso(200 + k, "sin_dato") for k in range(arriba)]
    assert rios.ficha(_estacion(), _aparte(*casos), None)["texto"].endswith(f" no se sabe si se desbordó cerca de aquí. {frase}, para la autoridad ya era rojo con menos agua que la de este rojo.")


def test_si_el_rojo_se_leyo_en_la_prensa_se_dice_quien_lo_cita():
    """Como en Tambogrande: el SENAMHI publica 1.200, y un mes después la prensa le atribuye 1.600."""
    rojo = {**ROJO, "valor": 1600, "publicado": "2026-12-09", "citado": "Andina", "otros": [{**ROJO, "valor": 1200, "publicado": "2026-11-02"}]}
    assert ("El rojo con que se compara es 1.600 m³/s, según el SENAMHI, citado por Andina (9 dic 2026). También se publicó: "
            "1.200 m³/s, según el SENAMHI (2 nov 2026).") in rios.ficha(_estacion(rojo=rojo), [_caso(1300)], None)["texto"]


@pytest.mark.parametrize("valor, color, se_dice", [(120, "rojo", False), (80, "naranja", False), (80, "rojo", True), (120, "naranja", True)])
def test_el_color_de_aquel_dia_solo_se_dice_si_no_calza_con_el_rojo_de_hoy(valor, color, se_dice):
    texto = rios.ficha(_estacion(), [_caso(valor, declarado=_color(color))], None)["texto"]
    assert (f"El 1 mar 2025, el SENAMHI tenía esta estación en {color}." in texto) == se_dice


@pytest.mark.parametrize("valor, unidad, salida, avisa", [
    (90.1, "m³/s", None, True), (109.9, "m³/s", None, True), (90, "m³/s", None, False), (110, "m³/s", None, False), (100.1, "m", None, False),
    (95, "m³/s", "con_menos", True), (101, "m³/s", "antes", False), (101, "m³/s", "despues", False)])
def test_un_caudal_a_menos_de_diez_por_ciento_del_rojo_se_dice_que_puede_ser_error(valor, unidad, salida, avisa):
    """Va pegada al rojo con que se compara, antes de los otros. Con una medida de otro momento no se compara nada."""
    rojo = {**ROJO, "otros": [{**ROJO, "valor": 60}]}
    texto = rios.ficha(_estacion(unidad=unidad, rojo=rojo), [_caso(valor, unidad=unidad, salida=salida)], None)["texto"]
    assert ("(ene 2026). La diferencia es de menos de 10 %: puede ser error de medir el caudal. También se publicó: 60 " in texto) == avisa
    assert ("La diferencia" in texto) == avisa


def test_lo_que_dijo_la_autoridad_lleva_el_dia_en_que_lo_dijo():
    with pytest.raises(ValueError, match="isoformat"):
        rios.revisa_estacion(_estacion(dicho={**DICHO, "fecha": "2026-02"}))


def test_lo_que_dijo_la_autoridad_va_primero_aunque_no_tenga_dia():
    f = rios.ficha(_estacion(dicho=DICHO), [_caso(120)], None)
    assert f["lectura"] == "bajo_el_rojo"
    assert f["texto"].startswith("Según dijo la ANA el 10 feb 2026, en 2024 se desbordó cuando llegó a 80 m³/s; no dijo qué día ni dónde. Se desbordó en la crecida del 1 mar 2025, en la que se midieron 120 m³/s.")
    assert rios.ficha(_estacion(dicho={**DICHO, "valor": 130}), [_caso(120)], None)["lectura"] == "desde_el_rojo"


def test_el_historial_separa_lo_que_paso_el_rojo_de_lo_que_no():
    """5 + 3 crecidas desde el rojo, con 2 + 1 registros; de los 7 registros, los otros 4 fueron sin llegar."""
    h = {**H90, "publicable": True, "conRegistro": 7, "tramos": [{"desde": 0.85, "crecidas": 9, "conRegistro": 4}, {"desde": 1.0, "crecidas": 5, "conRegistro": 2},
                                      {"desde": 1.25, "crecidas": 3, "conRegistro": 1}]}
    texto = rios.ficha(_estacion(), [_caso(120)], h)["texto"]
    assert "8 crecidas pasaron el rojo de hoy y 3 dejaron registro de desborde; de las demás no se sabe. Otras 4 lo dejaron sin llegar a él." in texto


def test_los_casos_van_del_mas_nuevo_al_mas_viejo_y_la_frase_no_repite_el_punto():
    casos = [_caso(120, fecha=f, unidad="m s.n.m.") for f in ("2024-02-01", "2026-02-01", "2025-02-01")]
    f = rios.ficha(_estacion(unidad="m s.n.m."), casos, None)
    assert [c["fecha"][:4] for c in f["casos"]] == ["2026", "2025", "2024"]
    assert "es 100 m s.n.m., según el SENAMHI (ene 2026). Llegó" in f["texto"] and ".." not in f["texto"]


def test_si_ya_se_desbordo_con_menos_que_el_rojo_eso_va_primero():
    assert rios.ficha(_estacion(), [_caso(80), _caso(150)], None)["texto"].startswith("Ya se desbordó con menos agua que el rojo: 80 m³/s")


@pytest.mark.parametrize("dias, dicho, total", [((2, 7, 10), "145 m³/s el 7 mar 2025", 1), ((2, 7, 14), "145 m³/s el 7 mar 2025", 1),
                                                ((2, 7, 15), None, 1), ((2, 10, 18), None, 2)])
def test_un_desborde_despues_de_otro_mayor_cuenta_y_dice_que_el_rio_habia_estado_mas_alto(dias, dicho, total):
    """Como en Mala en marzo de 2017: se inundó con 120, y ocho días después, otra vez, con 95. Quien vive ahí se inundó con 95."""
    casos = [_caso(v, d, fecha=f"2025-03-{k:02d}") for v, d, k in zip((100, 145, 95), ("sin_dato", "si", "si"), dias)]
    f = rios.ficha(_estacion(), casos, None)
    assert {c["id"]: c["valor"] for c in f["casos"]}[f["desbordeDesde"]] == 95 and f["lectura"] == "bajo_el_rojo"
    assert re.findall(r"En esa crecida el río ya había llegado a (.*?)\.", f["texto"]) == ([dicho] if dicho else [])
    assert (f["enRojo"]["total"], f["enRojo"]["conDesborde"]) == (total, 1)


@pytest.mark.parametrize("otro, dia", [(80, 1), (95, 1), (145, 5)])
def test_solo_se_dice_que_estuvo_mas_alto_si_fue_antes_y_con_mas_agua(otro, dia):
    casos = [_caso(otro, "sin_dato", fecha=f"2025-03-0{dia}"), _caso(95, fecha="2025-03-03")]
    assert "ya había llegado a" not in rios.ficha(_estacion(), casos, None)["texto"]


@pytest.mark.parametrize("valor, salida, lectura, cabeza", [
    (120, "antes", "antes_de_la_medida", "El río ya se había desbordado cuando se midieron 120 m³/s, el 1 mar 2025: no se sabe con cuánta agua empezó."),
    (99, "antes", "antes_de_la_medida", "El río ya se había desbordado cuando se midieron 99 m³/s, el 1 mar 2025: no se sabe con cuánta agua empezó."),
    (120, "despues", "despues_de_la_medida", "El río se desbordó después de que se midieron 120 m³/s, el 1 mar 2025: no se sabe con cuánta agua."),
    (99, "despues", "despues_de_la_medida", "El río se desbordó después de que se midieron 99 m³/s, el 1 mar 2025: no se sabe con cuánta agua."),
    (120, "con_menos", "antes_de_la_medida", "Se desbordó en la crecida del 1 mar 2025, en la que se midieron 120 m³/s. El agua ya había salido con menos: no se sabe con cuánta empezó."),
    (99, "con_menos", "bajo_el_rojo", "Ya se desbordó con menos agua que el rojo: 99 m³/s el 1 mar 2025. El agua ya había salido con menos: no se sabe con cuánta empezó."),
    (100, None, "desde_el_rojo", "Se desbordó en la crecida del 1 mar 2025, en la que se midieron 100 m³/s. Con menos agua también pudo desbordarse: no se sabe."),
    (99, None, "bajo_el_rojo", "Ya se desbordó con menos agua que el rojo: 99 m³/s el 1 mar 2025. Con menos agua también pudo desbordarse: no se sabe.")])
def test_una_medida_de_otro_momento_no_dice_con_cuanta_agua_se_desbordo(valor, salida, lectura, cabeza):
    """Como en Contamana en 2025: la ciudad llevaba dos semanas inundada cuando se midió el nivel, ya en rojo. Y como en el
    puente Simón Rodríguez en 2023: se midió subiendo, la noche anterior."""
    f = rios.ficha(_estacion(), [_caso(valor, salida=salida)], None)
    assert f["lectura"] == lectura and f["texto"].split(" Lugar: ")[0] == cabeza


@pytest.mark.parametrize("cambio, dice", [
    ({"tramo": "otro_rio", "otroRio": "Ramis", "otras": ["https://a.pe/r"], "km": None}, "Allí (según otra fuente, fue el río Ramis), en la crecida del 1 mar 2025, con 120 m³/s"),
    ({"tramo": "lejos", "km": 84, "salida": "antes"}, "Allí (queda a 84 km), en la crecida del 1 mar 2025, con 120 m³/s, medidos cuando el agua ya había salido"),
    ({"confianza": "baja", "salida": "con_menos"}, "Allí (dato dudoso), en la crecida del 1 mar 2025, con 120 m³/s, medidos cuando el agua ya había salido con menos"),
    ({"tramo": "otro_rio", "otroRio": "Ramis", "otras": ["https://a.pe/r"], "km": None, "salida": "despues"},
     "Allí (según otra fuente, fue el río Ramis), en la crecida del 1 mar 2025, con 120 m³/s, medidos antes de que saliera el agua")])
def test_el_desborde_que_no_cuenta_dice_de_que_rio_es_y_cuando_se_midio(cambio, dice):
    """«Con 86 m³/s» a secas hacía creer que el agua salió con esa medida, tomada la noche anterior."""
    caso = _caso(120, **cambio)
    rios.revisa_caso(caso, {"x": _estacion()})
    f = rios.ficha(_estacion(), [caso], None)
    assert f["lectura"] == "sin_desborde_confirmado"
    assert f["texto"].endswith(f" Otro desborde, que aquí no se cuenta: {dice}.")


@pytest.mark.parametrize("cambio", [{"tramo": "otro_rio", "km": None}, {"tramo": "otro_rio", "otroRio": "Ramis", "otras": ["https://a.pe/r"]},
                                    {"tramo": "otro_rio", "otroRio": "Ramis", "km": None}, {"otras": ["http://a.pe"]},
                                    {"tramo": "otro_rio", "otras": ["https://a.pe/r"], "km": None}])
def test_el_otro_rio_y_las_otras_fuentes_se_revisan(cambio):
    with pytest.raises(rios.DatoMalo, match="otro río|otras fuentes"):
        rios.revisa_caso(_caso(120, **cambio), {"x": _estacion()})


def test_un_rojo_publicado_que_no_sirve_para_comparar_se_dice():
    """San Regis decía «no se halló», y hay dos: uno de la ANA, menor que su naranja, y otro del SENAMHI, de 2014."""
    fichas = {e["codigo"]: e["texto"] for e in rios.documento()["estaciones"]}
    assert ("empieza hoy su rojo. Hay uno que no se usa: 115,91 m s.n.m., según la ANA (leído el 24 dic 2026); es menor que su propio "
            "naranja, 117,02. Tampoco se usa 123,5 m s.n.m., según el SENAMHI (28 mar 2014); en 2025 puso 125,32 en naranja (aviso 1509) y "
            "125,77 en rojo (aviso 1773), según los boletines del MIMP que los repiten, así que su rojo ya estaba entre los dos.") in fichas["220105"]
    assert "12,8 m, según la ANA" in fichas["472B607A"] and "9.883 m³/s, según la ANA" in fichas["230715"]


@pytest.mark.parametrize("malo", [{"unidad": "m (con eso no pasa nada)"}, {"valor": 0}, {"emisor": "La República"}, {"motivo": ""},
                                  {"fuente": "http://a.gob.pe"}, {"fuente": "https://blog.example/nota"}, {"fuente": "https://a.gob.pe.example/n"},
                                  {"otras": ["https://a.gob.pe/m", "https://blog.example/nota"]}, {"publicado": "ayer"}])
def test_un_rojo_que_no_se_usa_tambien_se_revisa(malo):
    """Va escrito junto al que sí se usa: con el enlace de cualquiera, se podía publicar uno falso como si fuera del SENAMHI."""
    bueno = {"valor": 1, "unidad": "m", "emisor": "ANA", "publicado": "2026-12-24", "motivo": "x", "fuente": "https://a.gob.pe/n"}
    rios.revisa_estacion(_estacion(noSirve=[{**bueno, "otras": ["https://b.gob.pe/m"]}]))
    with pytest.raises(ValueError, match="no se usa|isoformat"):
        rios.revisa_estacion(_estacion(noSirve=[bueno, {**bueno, **malo}]))


def test_los_rojos_que_no_se_usan_salen_todos_en_el_texto_y_en_el_documento():
    """También donde hay otro que sí se usa."""
    dos = [{"valor": v, "unidad": "m", "emisor": "ANA", "publicado": "2026-12-24", "motivo": f"es el {v}", "fuente": "https://a.gob.pe/n"} for v in (7, 8)]
    f = rios.ficha(_estacion(noSirve=dos), [_caso(120)], None)
    assert f["noSirve"] == dos and "se compara es 100 m³/s" in f["texto"]
    assert " Hay uno que no se usa: 7 m, según la ANA (leído el 24 dic 2026); es el 7. Tampoco se usa 8 m, según la ANA " in f["texto"]


def _tabla_ana():
    with (Path(__file__).resolve().parents[2] / "data/tablero/fen-2026-12-24/tablas/rios.csv").open(encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


#: Cómo llama la ANA a las que aquí llevan el nombre del SENAMHI. En las demás es el mismo.
EN_LA_ANA = {"Yonán": "Yónan Gore", "Písac": "Pisac", "Puente Unocolla": "Puente Coata-Unocolla", "Puente Ilave": "Puente Carretera Ilave",
             "Yohoroco": "Puente Yohoroco", "Amaru Mayu (Puerto Maldonado)": "Amaru Mayu", "Enapu Perú (Iquitos)": "Enapu Perú"}


def _tabla_por_nombre():
    return {f["estacion"]: (float(f["umbral_rojo"]), f["unidad"].replace("s. n. m.", "s.n.m.")) for f in _tabla_ana() if f["umbral_rojo"]}


def _donde_esta(rojo, e) -> str:
    """Si ese rojo, con su unidad, es de los que se comparan o se dan al lado, de los que se muestran y no se usan, o de ninguno."""
    usados = [e["rojo"], *e["rojo"]["otros"]] if e["rojo"] else []
    if rojo in {(r["valor"], e["unidad"]) for r in usados}:
        return "se compara"
    return "no se usa" if rojo in {(r["valor"], r["unidad"]) for r in e["noSirve"]} else f"{e['nombre']}: falta {rojo}"


def test_ningun_rojo_de_la_ana_se_queda_sin_decir():
    """Cada estación que está en la tabla guardada de la ANA muestra ese rojo, se use o no. Las cuentas son las del documento."""
    tabla = _tabla_por_nombre()
    estan = {e["nombre"]: _donde_esta(tabla[EN_LA_ANA.get(e["nombre"], e["nombre"])], e) for e in rios.documento()["estaciones"]
             if EN_LA_ANA.get(e["nombre"], e["nombre"]) in tabla}
    assert set(estan.values()) == {"se compara", "no se usa"}
    aparte = {n for n, donde in estan.items() if donde == "no se usa"}
    texto = " ".join((Path(__file__).resolve().parents[2] / "docs/estaciones-y-rios.md").read_text(encoding="utf-8").split())
    assert f"Tiene {len(estan)} de estas estaciones, siete con el nombre escrito de otra forma. En {len(estan) - len(aparte)} su rojo" in texto
    assert aparte == {"Corral Quemado", "Tingo María", "Picota", "Yohoroco", "San Regis"} and set(EN_LA_ANA) <= set(estan)


def test_huancane_nombra_la_inundacion_de_2025():
    """Decía «no se sabe» a secas, con 85 viviendas inhabitables en la provincia."""
    e = next(e for e in rios.documento()["estaciones"] if e["codigo"] == "210201")
    assert "Provincia de Huancané: 85 viviendas inhabitables y 1.057 hectáreas de cultivos dañadas (según otra fuente, fue el río Ramis)" in e["texto"]


def test_un_desborde_que_no_cuenta_para_la_estacion_se_dice_con_su_motivo():
    """Como en Socsi: «no se sabe» a secas haría creer que no consta ninguno."""
    lejos = _caso(120, lugar="Lejos", tramo="lejos", km=84, fecha="2025-05-01")
    flojo = _caso(90, lugar="Dudoso", confianza="baja", fecha="2024-05-01")
    f = rios.ficha(_estacion(), [lejos], None)
    assert f["lectura"] == "sin_desborde_confirmado"
    assert f["texto"].endswith(" no se sabe si se desbordó cerca de aquí. Otro desborde, que aquí no se cuenta: Lejos (queda a 84 km), en la crecida del 1 may 2025, con 120 m³/s.")
    dos = rios.ficha(_estacion(), [lejos, flojo, _caso(130, "sin_dato")], None)["texto"]
    assert dos.endswith(" Otros desbordes, que aquí no se cuentan: Dudoso (dato dudoso), en la crecida del 1 may 2024, con 90 m³/s; "
                        "Lejos (queda a 84 km), en la crecida del 1 may 2025, con 120 m³/s.")
    assert "Lejos (queda a 84 km, dato dudoso), en" in rios.ficha(_estacion(), [{**lejos, "confianza": "baja"}], None)["texto"]
    assert "que aquí no se cuenta" not in rios.ficha(_estacion(), [_caso(120)], None)["texto"]


@pytest.mark.parametrize("unidad, como", [("m³/s", "caudal"), ("m", "nivel"), ("m s.n.m.", "nivel")])
def test_un_umbral_que_su_boletin_no_llama_rojo_lleva_el_nombre_que_le_da(unidad, como):
    """Quien abra el enlace no hallará la palabra «rojo»: hallará «caudal crítico de inundación»."""
    rojo = {**ROJO, "critico": True, "otros": [{**ROJO, "valor": 60}]}
    texto = rios.ficha(_estacion(unidad=unidad, rojo=rojo), [_caso(120, unidad=unidad)], None)["texto"]
    assert f"es 100 {unidad}, según el SENAMHI, que lo llama «{como} crítico de inundación» (ene 2026)." in texto
    assert f"También se publicó: 60 {unidad}, según el SENAMHI (ene 2026)." in texto


@pytest.mark.parametrize("citado, frase", [(None, "según la ANA (leído el 24 dic 2026)."), ("La República", "según la ANA, citada por La República (24 dic 2026).")])
def test_la_tabla_de_la_ana_no_dice_de_cuando_es_el_umbral_y_una_nota_si(citado, frase):
    rojo = {**ROJO, "emisor": "ANA", "citado": citado, "publicado": "2026-12-24", "otros": []}
    assert f"El rojo con que se compara es 100 m³/s, {frase}" in rios.ficha(_estacion(rojo=rojo), [_caso(120)], None)["texto"]


def test_la_nota_del_caso_que_pone_el_numero_va_en_el_texto_y_las_de_los_demas_no():
    """Puente Ramis: el máximo es del 12 y la fuente no da el día del desborde. Sin la nota, el texto daba una fecha que nadie dijo."""
    f = rios.ficha(_estacion(), [_caso(95, nota="No da el día.", fecha="2024-02-01"), _caso(150, nota="Otra cosa.")], None)
    assert "Lugar: Allí. No da el día. El rojo" in f["texto"] and "Otra cosa" not in f["texto"]
    assert "Lugar: Allí. El rojo" in rios.ficha(_estacion(), [_caso(95)], None)["texto"]


@pytest.mark.parametrize("unidad, frase", [("m³/s", "No se halló con cuántos m³/s empieza hoy su rojo."), ("m", "No se halló con cuántos metros empieza hoy su rojo."),
                                           ("m s.n.m.", "No se halló a cuántos metros sobre el nivel del mar empieza hoy su rojo.")])
def test_sin_rojo_se_dice_en_que_unidad_falta(unidad, frase):
    assert frase in rios.ficha(_estacion(rojo=None, unidad=unidad), [_caso(95, unidad=unidad)], None)["texto"]


def test_sin_numero_del_rojo_no_se_dice_que_el_de_ese_dia_era_mas_bajo():
    f = rios.ficha(_estacion(rojo=None), [_caso(120, declarado=_color("rojo"))], None)
    assert f["enRojo"] == {"total": 1, "conDesborde": 1, "sinSaberse": 0, "conOtroRojo": 0, "conColorMenor": 0} and "para la autoridad" not in f["texto"]


def test_sin_numero_del_rojo_no_hay_prueba_de_menos_y_manda_la_medida_mas_baja():
    f = rios.ficha(_estacion(rojo=None), _aparte(_caso(150), _caso(80, salida="antes")), None)
    assert f["texto"].startswith("El río ya se había desbordado cuando se midieron 80 m³/s")


def test_sin_numero_del_rojo_el_agua_que_ya_habia_salido_tambien_se_dice():
    f = rios.ficha(_estacion(rojo=None), [_caso(120, salida="antes", declarado=_color("rojo"))], None)
    assert f["lectura"] == "antes_de_la_medida" and "El 1 mar 2025, el SENAMHI tenía esta estación en rojo." in f["texto"]


def test_todo_desborde_confirmado_dice_que_pudo_ser_con_menos_y_toda_estacion_dice_su_rojo():
    """Quien lee «se desbordó con 611» no debe entender que con 500 no pasa nada."""
    doc = rios.documento()
    con = [e for e in doc["estaciones"] if e["desbordeDesde"]]
    assert len(con) >= 25 and all("no se sabe" in e["texto"].split(" Lugar: ")[0] for e in con)
    for e in doc["estaciones"]:
        rojo = f"El rojo con que se compara es {rios._un_rojo(e['rojo'], e['unidad'])}." if e["rojo"] else "empieza hoy su rojo."
        assert rojo in e["texto"], e["nombre"]


def test_ningun_desborde_que_consta_se_queda_sin_decir():
    """En la página, cada desborde de `casos.json` está contado como confirmado o nombrado aparte."""
    for e in rios.documento()["estaciones"]:
        aparte = [c for c in e["casos"] if c["desborde"] == "si" and not rios.confirmado(c)]
        assert all(rios._uno_aparte(c) in e["texto"] for c in aparte), e["nombre"]
        assert ("que aquí no se cuenta" in e["texto"]) == bool(aparte), e["nombre"]


def _dia(id_: str) -> date:
    c = next(c for c in rios.lee()[1] if c["id"] == id_)
    return date.fromisoformat(c["fecha"])


def test_cuando_salio_el_agua_segun_las_paginas():
    """Leído en las fuentes, caso por caso: antes de la medida, después, o ya con menos agua."""
    casos = {c["id"]: c for c in rios.lee()[1]}
    antes = ("coata-2022-02", "ucayali-contamana-2025-04", "rimac-chosica-2017-03-16", "lampa-2022-02", "laleche-puchaca-2023-03-08", "maranon-corralquemado-2023-03")
    despues = ("chira-psr-2023-04-16", "pachitea-puertoinca-2026-12", "tumbes-caboinga-2024-02-20", "pisco-letrayoc-2024-02-29", "mala-lacapilla-2025-02-21")
    menos = ("tumbes-eltigre-2023-03-09", "chili-charcani-2019-02-21")
    leido = {**dict.fromkeys(antes, "antes"), **dict.fromkeys(despues, "despues"), **dict.fromkeys(menos, "con_menos")}
    assert {i: casos[i]["salida"] for i in leido} == leido


def test_el_rojo_de_ocona_es_del_senamhi_y_subio():
    """El Pueblo, 16 de febrero de 2025: con 950 el río «ingresó en el umbral de alerta roja establecido por el Senamhi». En enero de
    2024 el mismo SENAMHI daba 580: los 603 de aquel día eran rojos y hoy no lo serían."""
    e = next(e for e in rios.documento()["estaciones"] if e["nombre"] == "Ocoña")
    assert e["lectura"] == "bajo_el_rojo" and (e["rojo"]["valor"], e["rojo"]["citado"], [r["valor"] for r in e["rojo"]["otros"]]) == (950, "El Pueblo", [580])


def test_lo_que_las_fuentes_dicen_de_los_casos_que_ponen_el_numero():
    """Leído en las páginas: donde la autoridad dio un color con menos que el rojo de hoy, y donde el agua salió en otro momento."""
    por = {e["nombre"]: e for e in rios.documento()["estaciones"]}
    assert (por["La Capilla"]["lectura"], por["Tambogrande"]["lectura"]) == ("bajo_el_rojo", "bajo_el_rojo")
    assert (por["Puente Simón Rodríguez"]["lectura"], por["Puerto Inca"]["lectura"]) == ("despues_de_la_medida",) * 2
    assert por["Cirato"]["enRojo"] == {**dict.fromkeys(por["Cirato"]["enRojo"], 0), "total": 1, "sinSaberse": 1, "conOtroRojo": 1}
    chosica = por["Chosica"]["enRojo"]
    assert (chosica["total"], chosica["conDesborde"], chosica["conOtroRojo"], por["Sayán"]["enRojo"]["conColorMenor"]) == (7, 1, 1, 1)
    assert _dia("mala-lacapilla-2017-03-17") - _dia("mala-lacapilla-2017-03-10") == timedelta(days=7)


@pytest.mark.parametrize("p, explica, responde", [(0.6, False, None), (0.001, True, True), (None, False, None)])
def test_si_no_alcanza_para_saber_si_los_desbordes_coinciden_con_la_estacion_se_dice(p, explica, responde):
    """Con 5 fechas, que no coincidan no prueba nada: no se escribe que vienen de otro tramo."""
    h = {**H90, "placebo": {"p": p, "n": 5}, "explica": explica}
    f = rios.ficha(_estacion(), [_caso(120)], h)
    assert f["respondeAlCaudal"] is responde and f["historial"] is None
    dice = "tiene 5 desbordes de su río en días con caudal medido aquí, de 1981 a 2025."
    assert (dice in f["texto"]) == (p is not None and not explica)


def test_un_cauce_cambiado_se_dice_solo_si_el_caso_es_anterior():
    e = _estacion(cauce={"desde": "2025-06-01", "nota": "Se dragó.", "fuente": "https://a.pe/c"})
    antes, despues = (rios.ficha(e, [_caso(120, fecha=f)], None)["texto"] for f in ("2025-05-31", "2025-06-01"))
    assert antes.endswith("Se dragó. Hoy el valor puede ser otro.") and "dragó" not in despues


def test_ningun_texto_invita_a_confiarse():
    doc = rios.documento()
    todo = (doc["aviso"] + " ".join(e["texto"] for e in doc["estaciones"])).lower()
    prohibido = ("falsa alarma", "seguro por debajo", "sin peligro", "no hay peligro", "ignorar", "nivel real", "no se desborda", "..", "  ")
    assert [p for p in prohibido if p in todo] == []
    assert all("No hay un desborde confirmado cerca de esta estación" in e["texto"] for e in doc["estaciones"] if e["desbordeDesde"] is None)


def test_los_numeros_se_escriben_con_coma_decimal():
    assert [rios._n(x) for x in (1000, 953.99, 27.45, 3.5, 4.0, 1016.61, 100)] == ["1.000", "953,99", "27,45", "3,5", "4", "1.017", "100"]


# --- 45 años de caudal ---------------------------------------------------------------------------------------------------

def _el_tigre() -> bt.Rio:
    with gzip.open(FIX / "camels-el-tigre.csv.gz", "rt") as f:
        q = np.array([float(r["flow_obs"] or "nan") if r["flow_obs"] != "NA" else np.nan for r in csv.DictReader(f)])
    e = {"codigo": "t", "cuerpos": ["tumbes"], "departamentos": ["TUMBES"]}
    dias = bt.separa([(d - bt.INICIO).days for d in bt.lee_desbordes(FIX / "desbordes-tumbes.csv", [e])["t"] if d >= bt.INICIO])
    publicado = next(e for e in json.loads(bt.SALIDA.read_text(encoding="utf-8"))["estaciones"] if e["codigo"] == "4724A3F6")
    return bt.Rio("4724A3F6", "El Tigre", 1000, publicado["areaKm2"], q * publicado["areaKm2"] / 86.4, dias)


def test_lo_publicado_de_el_tigre_se_rehace_desde_los_datos():
    publicado = next(e for e in json.loads(bt.SALIDA.read_text(encoding="utf-8"))["estaciones"] if e["codigo"] == "4724A3F6")
    assert bt.estudia(_el_tigre()) == publicado


def test_las_crecidas_sobre_el_rojo_contadas_por_otro_camino():
    """Sin elegir picos: se juntan los días en rojo separados por menos de la distancia mínima. Da el mismo orden de cuenta."""
    r = _el_tigre()
    dias = np.flatnonzero(np.nan_to_num(r.q) >= r.rojo)
    grupos = 1 + int((np.diff(dias) >= 5 + math.log(r.area / 2.59)).sum())
    picos, x = bt.crecidas(r)
    assert grupos <= int((x >= 1).sum()) <= 1.5 * grupos      # una racha larga puede tener dos picos independientes
    assert np.diff(picos).min() >= 5 + math.log(r.area / 2.59)


def test_solo_cuentan_los_desbordes_del_rio_de_la_estacion():
    """En el archivo hay desbordes del Zarumilla y de quebradas: contados a mano, no entran."""
    with (FIX / "desbordes-tumbes.csv").open(encoding="utf-8") as f:
        filas = list(csv.DictReader(f))
    a_mano = {f["Date"][:10] for f in filas if f["CuerpoAgua"].endswith("Río Tumbes") and len(f["Date"]) >= 10
              and f["DangerType"] in ("Desborde de rio", "Inundacion fluvial")}
    e = {"codigo": "t", "cuerpos": ["tumbes"], "departamentos": ["TUMBES"]}
    leidos = {str(d) for d in bt.lee_desbordes(FIX / "desbordes-tumbes.csv", [e])["t"]}
    assert leidos == a_mano and len(leidos) < len({f["Date"] for f in filas})


def _rio(q, desbordes, rojo=100.0):
    return bt.Rio("s", "S", rojo, 2590.0, np.asarray(q, float), desbordes)


def test_el_placebo_distingue_un_rio_que_manda_de_uno_que_no():
    """Desbordes puestos en los días de más caudal, y los mismos desbordes en fechas al azar."""
    azar = np.random.default_rng(0)
    q = azar.gamma(1.5, 30, 365 * 30)
    altos = bt.separa(sorted(np.argsort(-q)[:12].tolist()))
    al_azar = bt.separa(sorted(azar.choice(len(q), 12, replace=False).tolist()))
    si, no = bt.placebo(_rio(q, altos)), bt.placebo(_rio(q, al_azar))
    assert si["percentil"] > 0.9 and si["p"] < 0.001 and no["p"] > 0.05
    assert bt.estudia(_rio(q, al_azar))["explica"] is False


def test_el_placebo_compara_con_la_misma_fecha_tambien_a_fin_de_mes():
    """Un río que crece igual todos los 31 de marzo. Contra el 28 de los otros años, un desborde de ese día parecía único."""
    q = np.full(365 * 30, 10.0)
    dias = [(date(y, 3, 31) - bt.INICIO).days for y in range(1981, 2011)]
    q[dias] = 100.0
    assert bt.placebo(_rio(q, dias[5:11])) == {"n": 6, "percentil": 0.0, "p": 1.0}
    assert [bt._misma_fecha(date(2004, 2, 29), y) for y in (2008, 2009)] == [date(2008, 2, 29), date(2009, 2, 28)]


def test_dos_picos_cercanos_son_una_sola_crecida():
    q = np.full(400, 10.0)
    aparte = 5 + math.log(1000)                               # 2.590 km2 son 1.000 millas cuadradas: 11,9 días
    q[[100, 111, 200, 212]] = [150, 140, 120, 130]
    picos, x = bt.crecidas(_rio(q, []))
    assert aparte == pytest.approx(11.9, abs=0.01)
    assert picos.tolist() == [100, 200, 212] and x.tolist() == [1.5, 1.2, 1.3]


def test_el_registro_cuenta_de_tres_dias_antes_a_cinco_despues():
    picos = np.array([100])
    assert [bool(bt.con_registro(picos, [d])[0]) for d in (96, 97, 105, 106)] == [False, True, True, False]


def _suma(filas: list[dict], campo: str) -> int:
    return sum(f[campo] for f in filas)


def test_los_tramos_no_pierden_ni_repiten_crecidas():
    d = json.loads(bt.SALIDA.read_text(encoding="utf-8"))
    buenas = [e for e in d["estaciones"] if e["explica"]]
    for e in buenas:
        assert (_suma(e["tramos"], "crecidas"), _suma(e["tramos"], "conRegistro")) == (e["crecidas"], e["conRegistro"])
    assert _suma(d["juntas"], "crecidas") == _suma(buenas, "crecidas")


def test_el_estudio_usa_las_estaciones_y_los_rojos_de_hoy():
    """Si alguien cambia un rojo en estaciones.json, el estudio se corre de nuevo. Un rojo en metros nunca entra."""
    estudio = {e["codigo"]: e["rojo"] for e in json.loads(bt.SALIDA.read_text(encoding="utf-8"))["estaciones"]}
    estaciones = [e for e in rios.lee()[0].values()]
    assert estudio == {e["codigo"]: e["rojo"]["valor"] for e in bt.comparables(estaciones)}, "falta correr tools.backtest_rios"
    en_metros = _estacion(unidad="m", camels="1")
    assert bt.comparables([en_metros, _estacion(camels=None), _estacion(camels="1", rojo=None)]) == []
    assert len(bt.comparables([{**en_metros, "unidad": "m³/s"}])) == 1


def test_la_curva_recupera_la_que_genero_los_datos():
    azar = np.random.default_rng(2)
    x = np.exp(azar.normal(0, 0.5, 4000))
    y = azar.random(4000) < 1 / (1 + np.exp(-(-1.5 + 3 * np.log(x))))
    assert bt.ajusta_curva(x, y.astype(float)) == pytest.approx((-1.5, 3), abs=0.2)


def test_un_archivo_de_caudal_con_dias_saltados_no_se_usa(tmp_path):
    p = tmp_path / "03_timeseries/by_catchment/PE_x.csv"
    p.parent.mkdir(parents=True)
    dias = [bt.INICIO + timedelta(days=k) for k in (0, 1, 3)]
    p.write_text('"date","flow_obs"\n' + "".join(f"{d},1.0\n" for d in dias), encoding="utf-8")
    with pytest.raises(ValueError, match="días seguidos"):
        bt.lee_caudal(tmp_path, "x", 100)
    assert date(1981, 1, 1) == bt.INICIO


def test_el_caudal_pasa_de_lamina_a_metros_cubicos(tmp_path):
    """1 mm en un día sobre 86,4 km² son 86.400 m³ en 86.400 segundos: 1 m³/s."""
    p = tmp_path / "03_timeseries/by_catchment"
    p.mkdir(parents=True)
    (p / "PE_x.csv").write_text("date,flow_obs\n1981-01-01,1\n1981-01-02,NA\n1981-01-03,2.5\n")
    q = bt.lee_caudal(tmp_path, "x", 86.4)
    assert q[0] == pytest.approx(1) and np.isnan(q[1]) and q[2] == pytest.approx(2.5)


def test_un_desborde_por_semana():
    assert bt.separa([10, 12, 17, 18, 25, 26]) == [10, 18, 26]        # 17 y 25 están a 7 días justos: el mismo episodio


def test_el_rojo_justo_cuenta_como_pasado():
    x, y = np.array([0.3, 0.999, 1.0, 1.25, 9.0]), np.array([False, True, True, False, True])
    t = {f["desde"]: (f["crecidas"], f["conRegistro"]) for f in bt.por_tramo(x, y)}
    assert t == {0.3: (1, 0), 0.5: (0, 0), 0.7: (0, 0), 0.85: (1, 1), 1.0: (1, 1), 1.25: (1, 0), 1.5: (1, 1)}


def test_se_suman_solo_las_estaciones_que_explican_sus_desbordes():
    t = [{"desde": 1.0, "hasta": None, "crecidas": 4, "conRegistro": 1}]
    estudios = [{"explica": True, "tramos": t}, {"explica": False, "tramos": t}, {"explica": True, "tramos": t}]
    assert bt.junta(estudios) == [{"desde": 1.0, "hasta": None, "crecidas": 8, "conRegistro": 2}]


def test_con_pocos_registros_no_se_publica_por_estacion_ni_se_prueba_hacia_adelante():
    r = _el_tigre()
    pocos = bt.estudia(bt.Rio(r.codigo, r.nombre, r.rojo, r.area, r.q, r.desbordes[::3]))
    assert pocos["explica"] and not pocos["publicable"] and 4 <= pocos["conRegistro"] < 20
    picos = bt.crecidas(r)[0]
    dias = picos[bt.con_registro(picos, r.desbordes[::3])] / 365.25 + bt.INICIO.year
    alcanzan = [c for c in bt.CORTES if min(np.sum(dias < c), np.sum(dias >= c)) >= 5]
    assert [a["corte"] for a in pocos["adelante"]] == alcanzan and len(alcanzan) < len(bt.CORTES)


def test_un_desborde_sin_caudal_ese_dia_no_entra_al_placebo():
    r = _el_tigre()
    q = r.q.copy()
    for d in r.desbordes[:5]:
        q[d - 2:d + 2] = np.nan
    assert bt.placebo(bt.Rio(r.codigo, r.nombre, r.rojo, r.area, q, r.desbordes))["n"] == bt.placebo(r)["n"] - 5


def test_un_rio_del_mismo_nombre_en_otra_region_y_una_fecha_sin_dia_no_cuentan(tmp_path):
    p = tmp_path / "e.csv"
    p.write_text("Date,DangerType,Departamento,CuerpoAgua,Origen\n2001-03-05,Desborde de rio,Tumbes,Río Tumbes,a\n"
                 "2002-03-05,Desborde de rio,Áncash,Río Tumbes,a\n2003-03,Desborde de rio,Tumbes,Río Tumbes,a\n"
                 "2004-03-05,Sequia,Tumbes,Río Tumbes,a\n2005-03-05,Desborde de rio,Tumbes,Quebrada Tumbes,a\n", encoding="utf-8")
    e = [{"codigo": "t", "cuerpos": ["tumbes"], "departamentos": ["TUMBES"]}, {"codigo": "a", "cuerpos": ["tumbes"], "departamentos": ["ANCASH"]}]
    assert bt.lee_desbordes(p, e) == {"t": [date(2001, 3, 5)], "a": [date(2002, 3, 5)]}


# --- La propuesta que avisa antes ----------------------------------------------------------------------------------------

@pytest.mark.parametrize("casos, historial, valor, base, confianza", [
    ([], None, 90, "rojo", "baja"),
    ([], H90, 90, "rojo", "media"),
    ([], {**H90, "al90": {"crecidas": 9, "conRegistro": 1}}, 90, "rojo", "baja"),                # más avisos y ningún desborde más
    ([], {**H90, "explica": False}, 90, "rojo", "baja"),
    ([_caso(80), _caso(85)], None, 72, "desborde_visto", "media"),                               # nunca alta: es un solo desborde
    ([_caso(80)], {**H90, "explica": False}, 72, "desborde_visto", "baja"),                      # sus desbordes no siguen a sus crecidas
    ([_caso(80)], {**H90, "explica": False, "placebo": {"p": None, "n": 2}}, 72, "desborde_visto", "media"),        # no se pudo mirar
    ([_caso(99.9)], None, 89.91, "desborde_visto", "media"),
    ([_caso(100)], None, 90, "rojo", "baja"),
    ([_caso(80, "sin_dato"), _caso(70, tramo="lejos"), _caso(60, confianza="baja")], None, 90, "rojo", "baja"),
    ([_caso(80, salida="antes"), _caso(70, salida="despues")], None, 90, "rojo", "baja"),        # medidas de otro momento
])
def test_la_propuesta_es_el_90_de_lo_que_desborda(casos, historial, valor, base, confianza):
    p = rios.propuesta(_estacion(), casos, historial)
    assert (p["valor"], p["base"], p["confianza"]) == (valor, base, confianza)
    assert p["caso"] == (min(casos, key=lambda c: c["valor"])["id"] if base == "desborde_visto" else None)


@pytest.mark.parametrize("unidad", ["m", "m s.n.m."])
def test_un_nivel_en_metros_no_tiene_90_por_ciento(unidad):
    e = _estacion(unidad=unidad)
    assert rios.propuesta(e, [_caso(150)], H90) is None and rios.propuesta(e, [_caso(99)], None)["valor"] == 99


def test_sin_rojo_no_hay_propuesta():
    assert rios.propuesta(_estacion(rojo=None), [_caso(80)], None) is None


@pytest.mark.parametrize("dijo, confianza", [(80, "baja"), (95, "media")])
def test_lo_que_se_dijo_sin_dia_no_pone_la_propuesta_y_le_quita_confianza(dijo, confianza):
    p = rios.propuesta(_estacion(dicho={**DICHO, "valor": dijo}), [], H90)
    assert (p["valor"], p["confianza"]) == (90, confianza)


def test_la_propuesta_siempre_es_mas_baja_que_el_rojo():
    con = [e for e in rios.documento()["estaciones"] if e["propuesta"]]
    assert len(con) == 42 and all(0 < e["propuesta"]["valor"] <= 0.9 * e["rojo"]["valor"] + 0.005 for e in con)


#: Leídos de la tabla de casos, no del programa: con cuánto se desbordó cada una.
VISTOS = {"Tambogrande": 1249, "El Tigre": 953.99, "Ocoña": 603.14, "Palmales": 531.1, "Los Molinos": 195.58, "La Capilla": 95, "Tumilaca": 42.51}


def _vistas():
    return {e["nombre"]: e for e in rios.documento()["estaciones"] if e["propuesta"] and e["propuesta"]["base"] == "desborde_visto"}


def test_a_que_estaciones_les_pone_numero_un_desborde_visto():
    assert {n: e["propuesta"]["valor"] for n, e in _vistas().items()} == {n: round(0.9 * v, 2) for n, v in VISTOS.items()}


def _crecidas(x=(0.5, 0.92, 1.2), y=(False, True, True), anio=(1990, 2001, 2002), desborde=(0.92, 1.2, 0.0), desborde_anio=(2001, 2002, 2003)):
    return ur.Crecidas("a", np.array(x), np.array(y), np.array(anio), dict(zip(anio, x)), np.array(desborde), np.array(desborde_anio))


def _con_futuro(futuro):
    """Doce años con un desborde cada uno, y después quince crecidas que en un futuro acaban en desborde y en el otro no."""
    x = [0.4, 0.6, 0.82, 0.93, 1.0, 1.1] * 2
    y = [False, False, False, True, True, False] * 2
    return _crecidas(x=x + [0.83, 0.93, 0.97, 1.0, 1.3] * 3, y=y + futuro * 3, anio=[*range(1981, 1993), *range(2000, 2015)],
                     desborde=[0.93, 1.0] * 2 + [0.83] * 3, desborde_anio=[1984, 1985, 1990, 1991, 2000, 2001, 2005])


def _dos_futuros():
    return [ur.adelante([_con_futuro(f)], 1995) for f in ([True] + [False] * 4, [False] * 4 + [True])]


def test_lo_que_se_elige_no_mira_los_anios_de_la_prueba():
    """El futuro cambia por completo: lo elegido y cada umbral son los mismos."""
    uno, otro = _dos_futuros()
    assert uno["elegida"]["parte"] == otro["elegida"]["parte"] == 0.9
    assert uno["elegida"]["paganLosDeMas"] == 0 and uno["elegida"]["paganLosDelRojo"] == 0 and otro["elegida"]["paganLosDelRojo"] == 0.5
    assert {n: c["avisos"] for n, c in uno["formas"].items()} == {n: c["avisos"] for n, c in otro["formas"].items()}


def test_lo_que_se_cuenta_es_solo_de_los_anios_de_la_prueba():
    uno, _ = _dos_futuros()
    assert (uno["registrados"], uno["aniosEstacion"]) == (3, 15)
    assert uno["formas"]["parte 0.9"] == {"hallados": 0, "avisos": 12, "conRegistro": 0}
    assert uno["formas"]["parte 0.8"] == {"hallados": 3, "avisos": 15, "conRegistro": 3}
    assert uno["formas"]["propios 0"] == uno["formas"]["parte 0.9"]          # el menor de los suyos fue 0,93; después habría sido 0,83


def test_con_poco_pasado_no_se_aprende_de_dos_desbordes():
    assert ur.propios(0)(_crecidas()) == ur.retorno(2)(_crecidas()) == ur.SIN_PASADO


def test_ningun_umbral_se_cuenta_por_encima_del_rojo():
    assert ur.cuenta([_crecidas()], [5.0]) == ur.cuenta([_crecidas()], [1.0]) == {"hallados": 1, "avisos": 1, "conRegistro": 1}
    assert ur.cuenta([_crecidas()], [0.9]) == {"hallados": 2, "avisos": 2, "conRegistro": 2}
    assert ur.paga([_crecidas()], 0.9) == 1.0 and math.isnan(ur.paga([_crecidas()], 0.95))


def test_un_desborde_sin_crecida_al_lado_cuenta_y_no_se_halla():
    """El del día 700 llega con el río bajo. Callarlo hacía parecer que el rojo halla más."""
    q = np.full(800, 5.0)
    q[[100, 400]] = 95, 130
    c = ur.lee(_rio(q, [101, 403, 700]))
    assert c.desborde.tolist() == [0.95, 1.3, 0.0]
    assert ur.cuenta([c], [1]) == {"hallados": 1, "avisos": 1, "conRegistro": 1} and ur.cuenta([c], [0.9])["hallados"] == 2


def test_el_desborde_va_con_la_crecida_de_cinco_dias_antes_a_tres_despues():
    q = np.full(800, 5.0)
    q[400] = 130
    assert ur.lee(_rio(q, [396, 397, 405, 406])).desborde.tolist() == [0.0, 1.3, 1.3, 0.0]


def test_el_costo_de_cada_estacion_se_cuenta_con_su_propuesta():
    q = np.full(800, 5.0)
    q[[100, 200, 400]] = 60, 80, 130
    r = _rio(q, [201])
    fila, = ur.por_estacion([r], {r.codigo: 70})
    assert fila["conElRojo"] == {"hallados": 0, "avisos": 1, "conRegistro": 0}
    assert fila["conLaPropuesta"] == {"hallados": 1, "avisos": 2, "conRegistro": 1} and ur.por_estacion([r], {}) == []


def test_la_diferencia_con_el_rojo_y_su_intervalo():
    """Diez estaciones iguales: sin azar entre ellas, el intervalo es el número exacto, 1 de 4 menos 1 de 2."""
    una = _crecidas(x=[0.91, 0.92, 0.93, 0.94, 1.1, 1.2], y=[True, False, False, False, True, False], anio=range(1990, 1996))
    f = ur.frente_al_rojo([una] * 10, 0.9)
    assert f["paganLosDeMas"] == 0.25 and f["menosLoDelRojo"] == [-0.25, -0.25] and f["avisos"] == 60


def _estudio():
    return json.loads(ur.SALIDA.read_text(encoding="utf-8")), json.loads(bt.SALIDA.read_text(encoding="utf-8"))["estaciones"]


def _de(estudios, campo):
    return {k: sum(e[campo][j] for e in estudios) for k, j in (("conRegistro", "conRegistro"), ("avisos", "crecidas"))}


def test_el_estudio_de_umbrales_y_el_de_tramos_cuentan_lo_mismo():
    umbrales, historial = _estudio()
    buenas = [e for e in historial if e["explica"]]
    p90 = next(p for p in umbrales["partes"] if p["parte"] == rios.PARTE_DEL_ROJO)
    assert [e["nombre"] for e in buenas] == umbrales["estaciones"]
    assert _de(buenas, "alRojo").items() <= umbrales["rojo"].items() and _de(buenas, "al90").items() <= p90.items()


def _pagina() -> str:
    return (ESQUEMA.parents[1] / "estaciones-y-rios.md").read_text(encoding="utf-8").replace("**", "")


def test_las_cifras_publicadas_salen_del_estudio():
    u, texto = _estudio()[0], _pagina()
    filas = [f"| {p['parte'] * 100:.0f} % del rojo | {p['hallados']} | {p['avisos']} | {p['paganLosDeMas'] * 100:.0f} % |" for p in u["partes"]]
    filas.append(f"| Rojo | {u['rojo']['hallados']} | {u['rojo']['avisos']} | {u['rojo']['pagan'] * 100:.0f} % |")
    a, b = next(p["menosLoDelRojo"] for p in u["partes"] if p["parte"] == u["elegida"])
    dichos = [f"halla, de {u['registrados']} |", f"halla {u['sinCrecida']} de los {u['registrados']}:", f"va de {-a * 100:.0f} puntos menos a {b * 100:.0f} más"]
    assert [f for f in filas + dichos if f not in texto] == []
    assert {c["elegida"]["parte"] for c in u["adelante"]} == {0.9} and "sale 90 % en los cuatro" in texto


def test_la_tabla_de_desbordes_vistos_es_la_del_documento():
    texto = _pagina()
    for n, e in _vistas().items():
        fila = next(x for x in texto.splitlines() if x.startswith(f"| {n} |") and x.endswith((" media |", " baja |")))
        numeros = [float(c.replace(".", "").replace(",", ".")) for c in fila.split("|")[2:5]]
        assert numeros == [e["rojo"]["valor"], VISTOS[n], e["propuesta"]["valor"]] and e["propuesta"]["confianza"] in fila


def test_el_costo_de_cada_propuesta_es_el_del_documento_de_hoy():
    propuestas = {e["nombre"]: e["propuesta"]["valor"] for e in rios.documento()["estaciones"] if e["propuesta"]}
    por = {e["nombre"]: e for e in _estudio()[0]["porEstacion"]}
    assert len(por) == 24 and all(e["propuesta"] == propuestas[n] for n, e in por.items())
    for n in ("El Tigre", "La Capilla", "Ocoña"):
        anios = f"{por[n]['aniosConDato']}".replace(".", ",")
        assert f"| {n} | {anios} | {por[n]['conElRojo']['avisos']} | {por[n]['conLaPropuesta']['avisos']} |" in _pagina()


def test_sin_ninguna_estacion_por_si_sola_se_pierde_lo_que_gana_el_90():
    buenas = [e for e in _estudio()[1] if e["explica"]]
    for fuera in buenas:
        quedan = [e for e in buenas if e is not fuera]
        mas = {k: sum(e["al90"][k] - e["alRojo"][k] for e in quedan) for k in ("conRegistro", "crecidas")}
        assert mas["conRegistro"] >= 10 and mas["conRegistro"] / mas["crecidas"] >= 0.12, fuera["nombre"]


def _ventaja(corte, nombre):
    """Lo hallado por esa forma menos lo que hallaría la parte fija con los mismos avisos."""
    fijas = sorted((c["avisos"], c["hallados"]) for n, c in corte["formas"].items() if n.startswith("parte"))
    c = corte["formas"][nombre]
    return c["hallados"] - np.interp(c["avisos"], *zip(*fijas))


def test_a_igual_numero_de_avisos_ninguna_forma_le_gana_a_la_parte_fija():
    """Ganar es hallar un desborde más en algún corte. El caudal de cada año y medio empata: queda a 0,2 o menos."""
    cortes = _estudio()[0]["adelante"]
    otras = [n for n in cortes[0]["formas"] if not n.startswith("parte")]
    assert len(cortes) == 4 and len(otras) == 10
    assert [n for n in otras if max(_ventaja(c, n) for c in cortes) >= 1] == []
