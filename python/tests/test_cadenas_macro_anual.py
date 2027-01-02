"""El Niño y la economía con una cifra por año, y lo que costó lo que rompió cada uno. Datos inventados, con un daño puesto a mano."""

from __future__ import annotations

import pytest

np = pytest.importorskip("numpy")

from enso.cadenas import macro_anual as an  # noqa: E402
from enso.cadenas import macro_danios as da  # noqa: E402
from tools import cadenas_macro_anual as t  # noqa: E402


@pytest.fixture
def mar():
    return np.random.default_rng(3).normal(size=76)


def test_crece_a_mano():
    assert an.crece(np.array([100.0, 110.0, 99.0]))[1:] == pytest.approx([10, -10])


def test_causas_pone_el_mismo_anio_primero():
    assert an.causas(np.array([1.0, 2.0, 3.0, 4.0]))[2:].tolist() == [[3, 2, 1], [4, 3, 2]]


def test_las_falsas_son_la_historia_corrida_con_sus_anios_de_atras(mar):
    falsas = an.falsas(mar, 2, 74)
    assert len(falsas) == 71
    assert falsas[0][0].tolist() == [mar[5], mar[4], mar[3]]
    assert falsas[0][-1].tolist() == [mar[2], mar[1], mar[0]]  # da la vuelta
    real = an.causas(mar)[2:]
    assert not any(np.array_equal(f, real) for f in falsas)


@pytest.mark.parametrize("danio, pasa", [((0, 0, 0), False), ((-2, 0, 0), True), ((0, -2, 0), True)])
def test_mayor_ve_lo_de_ese_anio_y_lo_que_llega_tarde(mar, danio, pasa):
    causa = an.causas(mar)
    y = causa @ np.array(danio, float) + np.random.default_rng(8).normal(size=76)
    assert (an.mayor(y, causa, np.zeros((76, 0))) > 5) is pasa


def test_mayor_pide_anios_suficientes(mar):
    with pytest.raises(ValueError, match="solo hay 29"):
        an.mayor(np.where(np.arange(76) < 31, mar, np.nan), an.causas(mar), np.zeros((76, 0)))


def test_potencia_sube_con_el_danio(mar):
    y, real = np.random.default_rng(5).normal(size=74), an.causas(mar)[2:]
    nada, medio, mucho = an.potencia(y, real, an.falsas(mar, 2, 74), [(0, 0, 0), (-0.4, 0, 0), (-3, 0, 0)], 0, margen=30)
    assert nada < 15 and nada < medio < mucho == 100


ANIOS = {1998: da.Anio(200, 250, 3.0), 2025: da.Anio(1200, 600, 3.5)}


@pytest.mark.parametrize("moneda, soles", [("S/", 10), ("US$", 30), ("US$ a 2.80", 28)])
def test_pesa_a_mano(moneda, soles):
    p = da.pesa(10, moneda, 1998, ANIOS, 2025)
    assert p == pytest.approx((soles, soles / 2, soles * 2.5))  # los precios van de 0,8 a 2


def test_una_moneda_desconocida_no_pasa():
    with pytest.raises(ValueError, match="€"):
        da.pesa(10, "€", 1998, ANIOS, 2025)


def test_quita_el_tramo_entero_y_solo_ese():
    anios = np.arange(2018, 2025)
    assert np.isnan(t._sin(np.ones(7), anios, t.PANDEMIA, True)).tolist() == [False, False, True, True, True, False, False]
    assert not np.isnan(t._sin(np.ones(7), anios, t.PANDEMIA, False)).any()


def test_una_serie_con_otro_nombre_no_pasa(monkeypatch):
    monkeypatch.setattr(t.mensual, "_pide", lambda url: {"config": {"series": [{"name": "PBI (millones US$)"}]}, "periods": []})
    with pytest.raises(ValueError, match="PM05000AA ya no es"):
        t._una(*t.SERIES["pbi"])
