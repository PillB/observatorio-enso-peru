"""Lo que ya cambió lo básico: cada caso es un departamento inventado del que se sabe cuánto subió qué y en qué semana."""

from __future__ import annotations

from datetime import date, timedelta

import pytest

np = pytest.importorskip("numpy")
pytest.importorskip("statsforecast")

from enso.cadenas import pronostico_canasta as canasta  # noqa: E402
from enso.cadenas import pronostico_canasta_ya as ya  # noqa: E402
from enso.cadenas.pronostico_panel import Tabla, Uso  # noqa: E402

UN_DIA, LUNES, SEMANAS = timedelta(days=1), date(2027, 1, 4), 130
#: Lo que se paga al mes con cada precio en 1 sol: la papa es la mitad; el ajo, la vigésima parte.
KILOS = {"papa": 50.0, "arroz": 25.0, "pollo": 15.0, "huevos": 5.0, "ajo": 5.0}


@pytest.fixture(autouse=True)
def un_departamento(monkeypatch):
    monkeypatch.setattr(canasta, "pesos", lambda: {"03": KILOS})


def _vista(precio=lambda a, atras: 1.0, hay=lambda a, atras: True, semanas=SEMANAS):
    """Dos visitas por semana. ``atras``: cuántas semanas faltan para el lunes; 1 es la que acaba de terminar."""
    dias = [(a, n, LUNES - n * timedelta(weeks=1) + k * UN_DIA) for a in KILOS for n in range(1, semanas + 1) for k in (0, 3) if hay(a, n)]
    return Tabla([(f"precio-consumidor.{a}", "03", d, precio(a, n), d + UN_DIA) for a, n, d in dias], Uso.PUBLICAR).vista(LUNES)


def test_cuenta_las_cuatro_semanas_que_terminaron_contra_las_cuatro_de_antes():
    """La papa, que es la mitad, subió 20 % hace cuatro semanas; lo de hace nueve no entra."""
    dice = ya.ya_cambio(_vista(lambda a, n: 1.2 if a == "papa" and n <= 4 else 7.0 if n > 8 else 1.0), "03")
    assert dice["pct"] == 10.0


def test_lo_usual_son_los_cambios_de_antes_sin_los_que_comparten_semanas_con_este():
    """Cada 20 semanas todo sube 10 % y a las cuatro semanas vuelve. Lo de ahora, 50 %, no ensancha lo usual de antes: es lo que se va a comparar con él.
    De cada 20 semanas, dos bajan más de 4,8 (9,1 y 7) y dos suben más de 5 (10 y 7,5)."""
    dice = ya.ya_cambio(_vista(lambda a, n: 1.5 if n <= 4 else 1.1 if n > 20 and n % 20 in (6, 7, 8, 9) else 1.0), "03")
    assert dice["pct"] == 50.0 and dice["usual"] == [-4.8, 5.0]


def test_con_menos_de_dos_anios_no_hay_con_que_decir_lo_usual():
    assert ya.ya_cambio(_vista(semanas=104 + 8), "03") is None and ya.ya_cambio(_vista(semanas=104 + 9), "03")["usual"] == [0.0, 0.0]


@pytest.mark.parametrize("falta, dice", [("papa", None), ("pollo", None), ("ajo", 0.0)])
def test_sin_precio_de_un_alimento_que_pesa_en_uno_de_los_dos_meses_no_se_dice(falta, dice):
    """Como la papa de Apurímac: entran cuatro de cinco alimentos, y la cuenta sería la de otra comida. El ajo es la vigésima parte y no la cambia."""
    sale = ya.ya_cambio(_vista(hay=lambda a, n: a != falta or n not in (5, 6, 7)), "03")
    assert (sale and sale["pct"]) == dice


def test_las_semanas_en_que_falto_lo_que_pesa_tampoco_cuentan_para_lo_usual():
    """Cuando la papa no tiene precio, el arroz y el pollo saltan. Sin la papa esa cuenta diría 30 %."""
    salta = range(40, 60)
    dice = ya.ya_cambio(_vista(lambda a, n: 1.3 if a != "papa" and n % 2 and n in salta else 1.0, lambda a, n: a != "papa" or n not in salta, semanas=150), "03")
    assert dice["usual"] == [0.0, 0.0]


@pytest.mark.parametrize("falta, dice", [("papa", "en el último mes no hay precio de la papa, que es 50 de cada 100 soles de lo básico"), ("pollo", "en el último mes no hay precio del pollo, que es 15 de cada 100 soles de lo básico"), ("ajo", "")])
def test_el_pronostico_calla_si_hoy_falta_lo_que_pesa_y_dice_que_es(falta, dice):
    assert ya.lo_que_falta(_vista(hay=lambda a, n: a != falta or n > 3), "03") == dice


def test_lo_que_falto_hace_dos_meses_y_hoy_si_tiene_precio_no_calla_el_pronostico():
    assert ya.lo_que_falta(_vista(hay=lambda a, n: a != "papa" or n not in (5, 6, 7)), "03") == ""


def test_un_alimento_del_que_nunca_hubo_precio_no_cuenta_para_nadie():
    """Como el zapallo de Tacna: la canasta de ese departamento siempre se midió sin él."""
    v = _vista(hay=lambda a, n: a != "pollo")
    assert ya.lo_que_falta(v, "03") == "" and ya.ya_cambio(v, "03")["pct"] == 0.0


def test_lo_que_pesa_se_mira_con_el_precio_de_ahora():
    """El ajo, a cinco veces su precio, ya es la quinta parte."""
    assert "del ajo, que es 21 de cada 100" in ya.lo_que_falta(_vista(lambda a, n: 5.0 if a == "ajo" else 1.0, lambda a, n: a != "ajo" or n > 3), "03")


def _sube(cuanto, antes=1.0):
    """Desde hace cuatro semanas, cada alimento cuesta eso."""
    return ya.ya_cambio(_vista(lambda a, n: cuanto.get(a, 1.0) if n <= 4 else antes), "03")


def test_nombra_a_los_tres_que_mas_agregaron_en_soles_y_no_a_los_que_mas_subieron_en_por_ciento():
    """El ajo subió el triple, y con eso agrega 10 soles de cada 100; la papa subió la cuarta parte y agrega 12,5. El huevo agrega menos que los tres y no se nombra."""
    dice = _sube({"papa": 1.25, "arroz": 1.12, "ajo": 3.0, "huevos": 1.2, "pollo": 0.8})
    assert dice["alimentos"] == [{"nombre": "papa", "soles": 12.5}, {"nombre": "ajo", "soles": 10.0}, {"nombre": "arroz", "soles": 3.0}]
    assert dice["pct"] == 12.5 + 10 + 3 + 1 - 3  # con los que no se nombran y el que bajó


def test_si_solo_subio_uno_nombra_a_uno():
    assert _sube({"papa": 2.0, "arroz": 0.9, "pollo": 0.9, "huevos": 0.9, "ajo": 0.9})["alimentos"] == [{"nombre": "papa", "soles": 50.0}]


def test_el_que_agrego_menos_de_un_sol_no_se_nombra():
    """En el Callao el tercer lugar era de la cebolla o del limón según si ya estaba el precio de un día. El arroz agrega un sol justo; el huevo, 90 céntimos."""
    assert _sube({"papa": 1.25, "arroz": 1.04, "huevos": 1.18})["alimentos"] == [{"nombre": "papa", "soles": 12.5}, {"nombre": "arroz", "soles": 1.0}]
    todos = _sube({"papa": 1.018, "arroz": 1.02, "huevos": 1.1, "ajo": 1.1})
    assert todos["pct"] == 2.4 and "alimentos" not in todos


def test_los_soles_son_de_cada_100_de_las_cuatro_semanas_de_antes():
    assert _sube({"papa": 3.0, "arroz": 2.0, "pollo": 2.0, "huevos": 2.0, "ajo": 2.0}, antes=2.0)["alimentos"] == [{"nombre": "papa", "soles": 25.0}]


@pytest.mark.parametrize("cuanto", [{}, {"papa": 0.8, "ajo": 1.5}])
def test_donde_no_subio_mas_de_lo_usual_no_nombra_a_nadie(cuanto):
    assert "alimentos" not in _sube(cuanto)


def test_si_antes_ya_subia_asi_tampoco_los_nombra():
    """Cada veinte semanas la papa sube 20 % y vuelve: lo de ahora, 2 %, está dentro de lo usual."""
    dice = ya.ya_cambio(_vista(lambda a, n: 1.04 if a == "papa" and n <= 4 else 1.2 if a == "papa" and n > 20 and n % 20 in range(6, 12) else 1.0), "03")
    assert dice["pct"] == 2.0 < dice["usual"][1] and "alimentos" not in dice


def test_el_que_no_tuvo_precio_antes_no_cuenta_como_que_subio():
    dice = ya.ya_cambio(_vista(lambda a, n: 1.2 if a == "papa" and n <= 4 else 1.0, lambda a, n: a != "ajo" or n <= 4 or n > 8), "03")
    assert [x["nombre"] for x in dice["alimentos"]] == ["papa"] and dice["alimentos"][0]["soles"] == pytest.approx(100 * 10 / 95, abs=0.05)


def test_cada_alimento_de_la_canasta_tiene_su_nombre(monkeypatch):
    monkeypatch.undo()
    assert {a for k in canasta.pesos().values() for a in k} == set(ya.NOMBRES)
