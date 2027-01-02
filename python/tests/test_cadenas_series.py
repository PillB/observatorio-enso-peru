"""Cómo se junta una semana de precios y una de toneladas. Datos sintéticos, con la cuenta a mano."""

from __future__ import annotations

import pytest

np = pytest.importorskip("numpy")

from enso.cadenas.series import PARTE_INGRESO, ingreso, media, precio, regla_de  # noqa: E402

SIN = np.nan


def test_el_precio_es_la_media_de_lunes_a_sabado_con_tres_dias_o_mas():
    cubo = np.array([[1, 2, 3, 4, 5, 6, 99], [SIN, 2, SIN, 4, SIN, 6, 99], [1, 2, SIN, SIN, SIN, SIN, 99]])
    assert precio(cubo).tolist()[:2] == [3.5, 4]
    assert np.isnan(precio(cubo)[2])


def test_una_semana_entera_se_suma_y_un_cero_informado_cuenta():
    assert ingreso(np.array([[10, 0, 20, 0, 30, 0, 40.0]])).tolist() == [100]


def test_una_semana_a_medias_se_completa_con_lo_que_pesan_esos_dias():
    # El lunes entra la mitad de la semana y el jueves la otra mitad: con 60 el lunes, la semana da 120, y no 60 · 7.
    normal = [50, 0, 0, 50, 0, 0, 0.0]
    a_medias = [60, 0, SIN, SIN, SIN, SIN, SIN]
    assert ingreso(np.array([normal, normal, a_medias])).tolist() == [100, 100, 120]


def test_si_lo_informado_pesa_poco_o_no_hay_semanas_enteras_antes_no_hay_numero():
    solo_lunes = [30, SIN, SIN, SIN, SIN, SIN, SIN]
    pesa_30, pesa_29 = [30, 70, 0, 0, 0, 0, 0.0], [29, 71, 0, 0, 0, 0, 0.0]
    assert PARTE_INGRESO == 0.30
    assert ingreso(np.array([pesa_30, solo_lunes])).tolist() == [100, 100]
    assert np.isnan(ingreso(np.array([pesa_29, solo_lunes]))[1])
    assert np.isnan(ingreso(np.array([solo_lunes, pesa_30]))[0])


def test_una_semana_incompleta_no_entra_en_lo_que_pesa_cada_dia():
    entera, a_medias = [50, 50, 0, 0, 0, 0, 0.0], [90, SIN, 0, 0, 0, 0, 0]
    assert ingreso(np.array([entera, a_medias, [40, SIN, 0, 0, 0, 0, 0]]))[2] == 80


def test_el_reparto_no_mira_las_semanas_de_despues():
    azar = np.random.default_rng(2)
    cubo = azar.uniform(1, 9, (30, 7))
    cubo[10, 4:] = SIN
    otro = cubo.copy()
    otro[11:] *= azar.uniform(0, 5, 7)
    assert np.array_equal(ingreso(cubo)[:11], ingreso(otro)[:11])


def test_cada_grupo_tiene_su_regla_y_una_semana_vacia_no_es_cero():
    assert regla_de("ingreso.papa").junta is ingreso and regla_de("precio-mayor.papa.papa-blanca").junta is precio
    assert regla_de("lluvia.total").junta is media
    assert regla_de("emmsa-ingreso.papa") == regla_de("ingreso.papa") and regla_de("emmsa-precio.papa.blanca") == regla_de("precio-mayor.papa")
    assert np.isnan(media(np.full((1, 7), SIN))).all() and np.isnan(ingreso(np.full((1, 7), SIN))).all()
