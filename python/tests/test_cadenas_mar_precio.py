"""El mar contra el precio en chacra seis meses después, con precios inventados."""

from __future__ import annotations

import csv
import gzip

import pytest

np = pytest.importorskip("numpy")

from enso.cadenas import mar_precio as mp  # noqa: E402
from enso.cadenas.macro_datos import mes  # noqa: E402

LARGO, DESDE = mp.HASTA - mp.DESDE + 1, mes(1950, 1)


def _icen(semilla=0):
    r = np.random.default_rng(semilla)
    return np.convolve(r.standard_normal(12 * 77 + 11), np.ones(12) / 3.5, "valid")


def _tablas(semilla, icen, alza=0.0):
    """Cinco departamentos. El precio sube con el mar de nueve meses antes, que es el último conocido seis meses antes."""
    r = np.random.default_rng(semilla)
    t = np.arange(LARGO)
    camino = 0.2 * np.sin(2 * np.pi * t / 12) + 0.1 * np.convolve(r.standard_normal(LARGO + 5), np.ones(6) / 2.5, "valid")
    camino += alza * icen[t + mp.DESDE - DESDE - 9]
    tabla = camino[:, None] + 0.02 * r.standard_normal((LARGO, 5)) + np.arange(5)
    viejo, nuevo = tabla.copy(), tabla.copy() + 7
    viejo[15 * 12:] = np.nan
    nuevo[:16 * 12] = np.nan
    return [viejo, nuevo]


def _todas(icen, alza=0.0):
    return {a: mp.filas(_tablas(k, icen, alza)) for k, a in enumerate(mp.ALIMENTOS)}


def test_nunca_resta_precios_de_dos_archivos():
    f = mp.filas(_tablas(0, _icen()))
    assert abs(f.y).max() < 3
    en_2016 = [o for o in f.origen if mes(2015, 7) <= o < mes(2017, 7)]
    assert en_2016 == []


def test_lo_que_se_sabia_termina_dos_meses_antes():
    tablas = _tablas(0, _icen())
    o = mes(2010, 6)
    antes = mp.filas(tablas)
    cual = int(np.flatnonzero(antes.origen == o)[0])
    tablas[0][o - mp.DESDE - 1:] += 9
    despues = mp.filas(tablas)
    assert np.array_equal(antes.sabia[cual], despues.sabia[cual])
    assert despues.y[cual] == pytest.approx(antes.y[cual] + 9)
    tablas[0][o - mp.DESDE - 2] += 1
    assert mp.filas(tablas).sabia[cual, 0] == pytest.approx(antes.sabia[cual, 0] + 1)


def test_la_mediana_pide_tres_departamentos():
    t = np.full((20, 4), np.nan)
    t[0], t[12] = [0, 0, 0, 0], [1, 2, 9, np.nan]
    assert mp._cambio([t], 12, 0) == 2
    t[12, 0] = np.nan
    assert np.isnan(mp._cambio([t], 12, 0))


def test_si_el_mar_manda_se_ve_y_si_no_no():
    icen = _icen()
    assert mp.juzga(_todas(icen, 0.15), icen, DESDE).pasa
    sin = [mp.juzga(_todas(icen), np.roll(icen, 12 * k), DESDE).pasa for k in range(5, 35)]
    assert sum(sin) <= 2


def test_el_alza_puesta_a_mano_llega_a_lo_que_paso():
    icen = _icen()
    todas = _todas(icen)
    assert mp.juzga(todas, icen, DESDE, 0.2).p <= mp.CORTE
    assert min(mp.juzga(todas, icen, DESDE, 0.2).gana.values()) > 20


def test_la_campania_escondida_no_ensena():
    icen = _icen()
    f = mp.filas(_tablas(0, icen))
    mar = icen[f.origen - 3 - DESDE]
    es = (f.origen >= mes(2008, 8)) & (f.origen < mes(2009, 8))
    cerca = (f.origen >= mes(2007, 8)) & (f.origen < mes(2010, 8))
    a, b = mp.errores(f, mar), mp.errores(f._replace(y=f.y + np.where(cerca & ~es, 5, 0)), mar)
    assert np.allclose(a["mar"][es], b["mar"][es])


def test_lee_los_dos_archivos_sin_el_promedio_del_pais(tmp_path):
    for nombre, cabeza, filas in (("precio-chacra-2001-2015.csv.gz", ["alimento", "lugar", "fecha", "soles_kilo"], [["papa", "01", "2001-02-01", 2], ["papa", "PE", "2001-02-01", 9]]),
                                  ("precio-chacra.csv.gz", ["serie", "lugar", "fecha", "valor", "publicado"], [["precio-chacra-cierre.papa", "02", "2017-01-01", 3, ""], ["precio-chacra.papa", "02", "2017-01-01", 8, ""]])):
        with gzip.open(tmp_path / nombre, "wt", encoding="utf-8", newline="") as f:
            csv.writer(f).writerows([cabeza, *filas])
    viejo, nuevo = mp.lee(tmp_path)["papa"]
    assert viejo.shape[1] == nuevo.shape[1] == 1
    assert np.exp(viejo[1, 0]) == pytest.approx(2)
    assert np.exp(nuevo[16 * 12, 0]) == pytest.approx(3)
    assert np.isfinite(nuevo).sum() == 1
