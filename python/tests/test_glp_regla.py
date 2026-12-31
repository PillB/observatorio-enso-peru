"""La regla de GLP por provincia, contra las cuentas de 2026 y contra otra cuenta hecha de la forma más simple."""

from __future__ import annotations

import random
from datetime import date

import pytest

import glp_muestra as m
from enso.tablero import glp
from enso.tablero import glp_regla as regla
from enso.tablero.glp_cuenta import lee


def _alarmas(dias: dict) -> list[tuple[str, str]]:
    return [(date.fromordinal(d).isoformat(), k) for d, c in sorted(dias.items()) for k in regla.posibles(regla.juzga(c.lugares, c.pais))]


def test_la_regla_repite_lo_que_dio_la_prueba_de_septiembre_a_diciembre():
    """La prueba única del 30-12-2026: Arequipa y Tacna en los días del desabastecimiento, y Lambayeque un domingo. Si alguien mueve un
    umbral, esta lista cambia: la de enero ya no probaría la misma regla."""
    dias = glp.de_semilla()
    assert (len(dias), date.fromordinal(min(dias)), date.fromordinal(max(dias))) == (120, date(2026, 9, 1), date(2026, 12, 29))
    assert _alarmas(dias) == [("2026-11-08", "1403"), ("2026-12-27", "0401"), ("2026-12-28", "2301"), ("2026-12-29", "0401"), ("2026-12-29", "2301")]
    assert [regla.no_creible(c) for c in dias.values()] == [None] * 120


def test_los_puntos_del_29_de_diciembre_son_los_de_la_prueba():
    doc = glp.inicial()
    assert {p["ubigeo"]: (p["sin2"], p["habituales"], p["puntos"]) for p in doc["provincias"] if p["posible"]} == {"0401": (15, 49, 29), "2301": (10, 20, 47)}
    assert (doc["origen"], doc["datosHasta"], doc["pais"]) == ("semilla", "2026-12-29", {"habituales": 785, "sin2": 30})


def _a_mano(presentes: dict, dia: int) -> dict:
    """La regla escrita de corrido, sin compartir nada con el programa: {provincia: (habituales, callados dos días)}."""
    cuentas: dict = {}
    for (lugar, n), dias in presentes.items():
        if len([d for d in dias if dia - 28 <= d <= dia - 1]) >= 20:
            u, s = cuentas.get(lugar, (0, 0))
            cuentas[lugar] = (u + 1, s + (not {dia, dia - 1} & dias))
    return cuentas


def _inventados() -> list[tuple]:
    return [(lugar, n) for lugar, k in m.GRIFOS.items() for n in range(k)]


@pytest.mark.parametrize("semilla", range(4))
def test_cuenta_lo_mismo_que_la_regla_hecha_a_mano(semilla):
    azar = random.Random(semilla)
    faltan = {(*g, dia) for g in _inventados() for dia in m.dias(m.INICIO, m.HOY) if azar.random() < azar.choice((.05, .3, .6))}
    lector = lee([m.lista(callan=lambda *x: x in faltan)])
    presentes = {g: {d.toordinal() for d in m.dias(m.INICIO, m.HOY) if (*g, d) not in faltan} for g in _inventados()}
    codigos = {m.LIMA_P: "1501", m.AREQUIPA: "0401", m.TACNA: "2301", m.CALLAO: "0701", m.CHICA: "2101"}
    for dia in range(m.INICIO.toordinal() + 28, m.HOY.toordinal()):
        assert regla.cuenta(lector.registros, dia).lugares == {codigos[k]: v for k, v in _a_mano(presentes, dia).items()}


@pytest.mark.parametrize("conteo, pais, sale", [
    ((12, 3), (612, 3), ["x"]),  # 25 puntos justos
    ((12, 2), (612, 2), []),
    ((11, 11), (611, 11), []),  # con 11 habituales no se juzga
    ((40, 15), (640, 75), ["x"]),  # 37,5 % menos el 10 % del resto
    ((40, 15), (640, 105), []),  # calla más el resto del país: ya no
])
def test_los_bordes_de_la_regla(conteo, pais, sale):
    assert regla.posibles(regla.juzga({"x": conteo}, pais)) == sale


@pytest.mark.parametrize("registros, habitual", [(20, True), (19, False)])
def test_habitual_es_20_de_los_28_dias_de_atras(registros, habitual):
    dias = set(range(100 - registros, 100))
    assert regla.cuenta({("x", "1"): dias | {71}}, 100).lugares == ({"x": (1, 0)} if habitual else {})  # el 71 ya queda fuera de los 28


def test_un_dia_que_falta_en_el_archivo_no_se_juzga_ni_el_que_le_sigue():
    vistos = set(range(100, 140)) - {135}
    assert regla.juzgables(vistos, 100, 126, 139) == [128, 129, 130, 131, 132, 133, 134, 137, 138, 139]


@pytest.mark.parametrize("lugares, callados, motivo", [
    ({"x": (599, 0)}, 0, "pocos"), ({"x": (600, 0)}, 0, None), ({"x": (600, 150)}, 0, "pais"), ({"x": (600, 149)}, 449, None), ({"x": (600, 0)}, 450, "pais"),
])
def test_cuando_calla_todo_el_pais_no_se_muestra(lugares, callados, motivo):
    assert regla.no_creible(regla.Dia(lugares, callados)) == motivo
