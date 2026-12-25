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

FIX = Path(__file__).parent / "fixtures" / "estaciones"
ESQUEMA = Path(__file__).resolve().parents[2] / "docs/estaciones/desbordes.schema.json"


ROJO = {"valor": 100, "publicado": "2026-01", "fuente": "https://a.gob.pe/x", "emisor": "SENAMHI", "citado": None}
DICHO = {"valor": 80, "cuando": "2024", "quien": "ANA", "fuente": "https://a.pe/n"}


NADA = {"fuenteDesborde": None, "salida": None, "lugar": None, "km": None, "tramo": None, "alcance": None}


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


@pytest.mark.parametrize("codigo, valor", [("4726E508", 720), ("47E0522C", 1200), ("230602", 134.7)])   # Yonán, Tambogrande y Yurimaguas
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
    ({"nota": "La autoridad dijo que las obras evitaron desbordes."}, "un «no»"), ({"nota": "No se desbordó el 13."}, "un «no»"),
    ({"nota": "Ese año no hubo desborde."}, "un «no»"), ({"nota": "Fue una falsa alarma."}, "un «no»"),
    ({"desborde": "sin_dato", **NADA, "fuenteDesborde": "https://a.pe/d"}, "lo que no se sabe"),
    ({"desborde": "sin_dato", **NADA, "tramo": "mismo"}, "lo que no se sabe"), ({"desborde": "sin_dato", **NADA, "lugar": "Allí"}, "lo que no se sabe"), ({"fecha": "1999-05"}, "isoformat")])
def test_un_caso_mal_escrito_no_se_publica(cambio, dice):
    with pytest.raises(ValueError, match=dice):
        rios.revisa_caso({**_caso(120), **cambio}, {"x": _estacion()})


MALOS = [({"valor": 0}, "valor y fuente"), ({"valor": -5}, "valor y fuente"), ({"fuente": "http://a.pe"}, "valor y fuente"),
         ({"emisor": "un diario"}, "quién publica el rojo"), ({"emisor": None}, "quién publica el rojo"),
         ({"fuente": "https://rpp.pe/x"}, "no es de la autoridad"), ({"fuente": "https://gob.pe.otro.com/x"}, "no es de la autoridad"), ({"publicado": "2026"}, "isoformat"), ({"publicado": "2026-13"}, "month")]


@pytest.mark.parametrize("cambio, dice", [*MALOS, ({"valor": 120}, "repetido")])
def test_un_rojo_mal_escrito_no_se_publica_ni_como_el_vigente_ni_como_otro(cambio, dice):
    otro = {**ROJO, "valor": 120}
    for rojo in ({**ROJO, **cambio, "otros": [otro]}, {**ROJO, "valor": 90, "otros": [otro, {**ROJO, **cambio}]}):
        with pytest.raises(ValueError, match=dice):
            rios.revisa_estacion(_estacion(rojo=rojo))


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
    ([_caso(130, "sin_dato"), _caso(120, "sin_dato")], "sin_desborde_confirmado", None)])
def test_el_numero_sale_del_desborde_confirmado_mas_bajo_del_mismo_tramo(casos, lectura, cual):
    f = rios.ficha(_estacion(), _aparte(*casos), None)
    assert f["lectura"] == lectura
    assert next((c["valor"] for c in f["casos"] if c["id"] == f["desbordeDesde"]), None) == cual


def test_las_crecidas_en_rojo_se_cuentan_con_dos_respuestas():
    """Cinco crecidas, cuatro en rojo; una con desborde aquí. La de otro tramo cuenta como «no se sabe», no como «no»."""
    casos = _aparte(_caso(100), _caso(120, tramo="lejos"), _caso(130, "sin_dato"), _caso(140, "sin_dato"), _caso(99, "sin_dato"))
    f = rios.ficha(_estacion(), casos, None)
    assert f["enRojo"] == {"total": 4, "conDesborde": 1, "sinSaberse": 3, "conOtroRojo": 0}
    assert "Llegó al rojo en 4 crecidas revisadas: hay desborde confirmado en 1; de las otras 3 no se sabe." in f["texto"]


@pytest.mark.parametrize("casos, frase", [
    ([_caso(130)], "Llegó al rojo en una crecida revisada, con desborde confirmado."),
    ([_caso(130), _caso(140)], "Llegó al rojo en 2 crecidas revisadas, todas con desborde confirmado."),
    ([_caso(130), _caso(140, "sin_dato")], "Llegó al rojo en 2 crecidas revisadas: hay desborde confirmado en 1; de la otra no se sabe.")])
def test_la_cuenta_de_crecidas_en_rojo_se_lee_bien_con_una_y_con_varias(casos, frase):
    assert rios.ficha(_estacion(), _aparte(*casos), None)["texto"].endswith(frase)


def test_si_de_ninguna_crecida_en_rojo_se_sabe_no_se_cuenta_como_sin_desborde():
    f = rios.ficha(_estacion(), _aparte(_caso(130, "sin_dato"), _caso(140, "sin_dato")), None)
    assert f["texto"].endswith("Llegó al rojo en 2 crecidas revisadas, y no se sabe si desbordó.")


@pytest.mark.parametrize("color, lectura, frase", [
    ("naranja", "bajo_el_rojo", "Ya se desbordó con menos agua que el rojo: 169 m³/s"),
    ("rojo", "desde_el_rojo", "Desborde confirmado con 169 m³/s"), (None, "sin_rojo_publicado", "Desborde confirmado con 169 m³/s")])
def test_sin_el_numero_del_rojo_vale_el_color_que_dio_la_autoridad(color, lectura, frase):
    """Como en Los Molinos el 17 de febrero de 2026: no hay número, y ese día la estación estaba en naranja."""
    f = rios.ficha(_estacion(rojo=None), [_caso(169, declarado=_color(color) if color else None)], None)
    assert f["lectura"] == lectura and f["texto"].startswith(frase)
    assert (f"Ese día el SENAMHI la tenía en {color}." in f["texto"]) == (color is not None)
    assert "No se halló el valor de su rojo" in f["texto"] and f["enRojo"]["total"] == (color == "rojo")


def test_una_crecida_que_fue_roja_con_un_rojo_mas_bajo_se_cuenta_y_se_dice():
    """El rojo de Ocoña subió: una crecida que fue roja con el viejo queda bajo el de hoy. No por eso deja de contar."""
    rojo = {**ROJO, "valor": 950, "publicado": "2026-01-25", "emisor": None, "citado": "El Pueblo",
            "otros": [{**ROJO, "valor": 580, "publicado": "2024-01", "emisor": "ANA"}]}
    casos = _aparte(_caso(603, declarado=_color("rojo", "COEN")), _caso(1000), _caso(700, "sin_dato", declarado=_color("naranja")))
    f = rios.ficha(_estacion(rojo=rojo), casos, None)
    assert f["lectura"] == "bajo_el_rojo" and f["enRojo"] == {"total": 2, "conDesborde": 2, "sinSaberse": 0, "conOtroRojo": 1}
    assert ("Ese día el COEN la tenía en rojo. El rojo más nuevo que se halló es 950 m³/s, según El Pueblo, que no dice quién lo "
            "fija (25 ene 2026). También se publicó: 580 m³/s, según la ANA (ene 2024).") in f["texto"]
    assert f["texto"].endswith("todas con desborde confirmado. En una de ellas el rojo de ese día era más bajo que este.")


@pytest.mark.parametrize("rojas, arriba, frase", [(1, 0, "El rojo de ese día era"), (2, 0, "El rojo de ese día era"), (2, 1, "En 2 de ellas el rojo de ese día era")])
def test_cuantas_tuvieron_otro_rojo_se_lee_bien_con_todas_y_con_algunas(rojas, arriba, frase):
    casos = [_caso(50 + k, "sin_dato", declarado=_color("rojo")) for k in range(rojas)] + [_caso(200 + k, "sin_dato") for k in range(arriba)]
    assert rios.ficha(_estacion(), _aparte(*casos), None)["texto"].endswith(f" no se sabe si desbordó. {frase} más bajo que este.")


def test_si_el_rojo_se_leyo_en_la_prensa_se_dice_quien_lo_cita():
    """Como en Tambogrande: el SENAMHI publica 1.200, y un mes después la prensa le atribuye 1.600."""
    rojo = {**ROJO, "valor": 1600, "publicado": "2026-12-09", "citado": "Andina", "otros": [{**ROJO, "valor": 1200, "publicado": "2026-11-02"}]}
    assert ("El rojo más nuevo que se halló es 1.600 m³/s, según el SENAMHI, citado por Andina (9 dic 2026). También se publicó: "
            "1.200 m³/s, según el SENAMHI (2 nov 2026).") in rios.ficha(_estacion(rojo=rojo), [_caso(1300)], None)["texto"]


@pytest.mark.parametrize("valor, color, se_dice", [(120, "rojo", False), (80, "naranja", False), (80, "rojo", True), (120, "naranja", True)])
def test_el_color_de_aquel_dia_solo_se_dice_si_no_calza_con_el_rojo_de_hoy(valor, color, se_dice):
    texto = rios.ficha(_estacion(), [_caso(valor, declarado=_color(color))], None)["texto"]
    assert (f"Ese día el SENAMHI la tenía en {color}." in texto) == se_dice


@pytest.mark.parametrize("valor, unidad, avisa", [(90.1, "m³/s", True), (109.9, "m³/s", True), (90, "m³/s", False), (110, "m³/s", False), (100.1, "m", False)])
def test_un_caudal_a_menos_de_diez_por_ciento_del_rojo_se_dice_que_puede_ser_error(valor, unidad, avisa):
    texto = rios.ficha(_estacion(unidad=unidad), [_caso(valor, unidad=unidad)], None)["texto"]
    assert ("La diferencia con ese rojo es de menos de 10 %: puede ser error de medir el caudal." in texto) == avisa


def test_lo_que_dijo_la_autoridad_va_primero_aunque_no_tenga_dia():
    f = rios.ficha(_estacion(dicho=DICHO), [_caso(120)], None)
    assert f["lectura"] == "bajo_el_rojo"
    assert f["texto"].startswith("Según la ANA, en 2024 se desbordó cuando llegó a 80 m³/s; no dijo qué día ni dónde. Desborde confirmado con 120")
    assert rios.ficha(_estacion(dicho={**DICHO, "valor": 130}), [_caso(120)], None)["lectura"] == "desde_el_rojo"


def test_el_historial_separa_lo_que_paso_el_rojo_de_lo_que_no():
    """5 + 3 crecidas desde el rojo, con 2 + 1 registros; de los 7 registros, los otros 4 fueron sin llegar."""
    h = {"publicable": True, "explica": True, "placebo": {"p": 0.0}, "conRegistro": 7, "tramos": [{"desde": 0.85, "crecidas": 9, "conRegistro": 4}, {"desde": 1.0, "crecidas": 5, "conRegistro": 2},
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


@pytest.mark.parametrize("valor, salida, lectura, frase", [
    (120, "antes", "antes_de_la_medida", "El agua ya había salido antes de esa medida: no se sabe con cuánta empezó."),
    (120, "con_menos", "antes_de_la_medida", "El agua ya había salido con menos caudal: no se sabe con cuánto empezó."),
    (100, None, "desde_el_rojo", "Con menos agua también pudo desbordarse: no se sabe."),
    (99, "antes", "bajo_el_rojo", "El agua ya había salido antes de esa medida: no se sabe con cuánta empezó.")])
def test_si_el_agua_ya_habia_salido_la_medida_no_prueba_que_el_rio_aguanto_hasta_el_rojo(valor, salida, lectura, frase):
    """Como en Contamana en 2025: la ciudad llevaba dos semanas inundada cuando se midió el nivel, ya en rojo."""
    f = rios.ficha(_estacion(), [_caso(valor, salida=salida)], None)
    assert f["lectura"] == lectura and f["texto"].count(frase) == 1
    assert sum(x in f["texto"] for x in rios.EMPEZO.values()) == 1


def test_la_nota_del_caso_que_pone_el_numero_va_en_el_texto_y_las_de_los_demas_no():
    """Puente Ramis: el máximo es del 12 y la fuente no da el día del desborde. Sin la nota, el texto daba una fecha que nadie dijo."""
    f = rios.ficha(_estacion(), [_caso(95, nota="No da el día.", fecha="2024-02-01"), _caso(150, nota="Otra cosa.")], None)
    assert "Lugar: Allí. No da el día. El rojo" in f["texto"] and "Otra cosa" not in f["texto"]
    assert "Lugar: Allí. El rojo" in rios.ficha(_estacion(), [_caso(95)], None)["texto"]


def test_sin_rojo_se_dice_en_que_unidad_falta():
    assert "No se halló el valor de su rojo en m s.n.m." in rios.ficha(_estacion(rojo=None, unidad="m s.n.m."), [_caso(95, unidad="m s.n.m.")], None)["texto"]


def test_sin_numero_del_rojo_no_se_dice_que_el_de_ese_dia_era_mas_bajo():
    f = rios.ficha(_estacion(rojo=None), [_caso(120, declarado=_color("rojo"))], None)
    assert f["enRojo"] == {"total": 1, "conDesborde": 1, "sinSaberse": 0, "conOtroRojo": 0} and "más bajo que este" not in f["texto"]


def test_sin_numero_del_rojo_el_agua_que_ya_habia_salido_tambien_se_dice():
    f = rios.ficha(_estacion(rojo=None), [_caso(120, salida="antes", declarado=_color("rojo"))], None)
    assert f["lectura"] == "antes_de_la_medida" and "Ese día el SENAMHI la tenía en rojo." in f["texto"]


def test_todo_desborde_confirmado_dice_que_pudo_ser_con_menos_y_toda_estacion_dice_su_rojo():
    """Quien lee «se desbordó con 611» no debe entender que con 500 no pasa nada."""
    doc = rios.documento()
    con = [e for e in doc["estaciones"] if e["desbordeDesde"]]
    assert len(con) >= 25 and all("no se sabe" in e["texto"].split(" Lugar: ")[0] for e in con)
    for e in doc["estaciones"]:
        rojo = f"El rojo más nuevo que se halló es {rios._un_rojo(e['rojo'], e['unidad'])}." if e["rojo"] else "No se halló el valor de su rojo"
        assert rojo in e["texto"], e["nombre"]


def _dia(id_: str) -> date:
    c = next(c for c in rios.lee()[1] if c["id"] == id_)
    return date.fromisoformat(c["fecha"])


def test_lo_que_las_fuentes_dicen_de_los_casos_que_ponen_el_numero():
    """Leído en las páginas: donde el agua ya estaba afuera al medir, y donde la autoridad dio un color con menos que el rojo de hoy."""
    casos = {c["id"]: c for c in rios.lee()[1]}
    assert {i: casos[i]["salida"] for i in ("coata-2022-02", "ucayali-contamana-2025-04", "rimac-chosica-2017-03-16", "tumbes-eltigre-2023-03-09")} == {
        "coata-2022-02": "antes", "ucayali-contamana-2025-04": "antes", "rimac-chosica-2017-03-16": "con_menos", "tumbes-eltigre-2023-03-09": "con_menos"}
    por = {e["nombre"]: e for e in rios.documento()["estaciones"]}
    assert (por["La Capilla"]["lectura"], por["Tambogrande"]["lectura"]) == ("bajo_el_rojo", "bajo_el_rojo")
    assert por["Ocoña"]["enRojo"]["conOtroRojo"] >= 5 and por["Cirato"]["enRojo"]["total"] == 1
    assert _dia("mala-lacapilla-2017-03-17") - _dia("mala-lacapilla-2017-03-10") == timedelta(days=7)


@pytest.mark.parametrize("p, explica, responde", [(0.6, False, None), (0.001, True, True), (None, False, None)])
def test_si_no_alcanza_para_saber_si_los_desbordes_coinciden_con_la_estacion_se_dice(p, explica, responde):
    """Con 5 fechas, que no coincidan no prueba nada: no se escribe que vienen de otro tramo."""
    h = {"placebo": {"p": p, "n": 5}, "explica": explica}
    f = rios.ficha(_estacion(), [_caso(120)], h)
    assert f["respondeAlCaudal"] is responde and f["historial"] is None
    dice = "hay 5 desbordes registrados en su río con caudal medido aquí: no alcanzan para saber si coinciden"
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
    assert all("no prueba que no se desborde" in e["texto"] for e in doc["estaciones"] if e["desbordeDesde"] is None)


def test_ninguna_nota_dice_que_un_rio_no_se_desbordo():
    notas = [c["nota"] for c in rios.lee()[1] if c["nota"]]
    assert len(notas) >= 60 and [n for n in notas if rios.DICE_NO.search(n)] == []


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
