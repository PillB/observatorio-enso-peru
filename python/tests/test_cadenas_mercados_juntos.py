"""Un mercado solo contra varios enlazados, con mercados inventados donde se sabe si unos mueven a otros."""

from __future__ import annotations

import csv
import gzip

import pytest

np = pytest.importorskip("numpy")

from enso.cadenas import mercados_juntos as mj  # noqa: E402


def _datos(semilla, propia=-1.0, de_grupo=0.0, suelto=0.0, alimentos=18):
    """Siete años de trece períodos. ``suelto``: el primer alimento mueve al segundo, y a nadie más."""
    r = np.random.default_rng(semilla)
    n, grupo = 7 * 13, np.repeat([0, 1, 2], alimentos // 3)
    fase, anio = np.arange(n) % 13, 2019 + np.arange(n) // 13
    x = 0.2 * r.standard_normal((n, alimentos))
    estacion = 0.1 * r.standard_normal((13, alimentos))
    suma = np.array([x[:, grupo == g].sum(axis=1) for g in grupo]).T
    otros = (suma - x) / (alimentos // 3 - 1)
    y = estacion[fase] + propia * x + de_grupo * otros + 0.1 * r.standard_normal(x.shape)
    y[:, 1] += suelto * x[:, 0]
    return mj.Datos(y, x + estacion[fase], np.ones((n, alimentos)), grupo, anio, fase)


def _gana(d):
    return mj.gana(mj.por_anio(mj.errores(d)), "propia", ("grupo", "sistema", "libre"))


def test_si_no_hay_enlace_el_mercado_solo_basta():
    premios = [any(g >= 5 and p <= 0.05 for g, p in _gana(_datos(s)).values()) for s in range(10)]
    assert sum(premios) <= 1


def test_el_libre_no_se_cree_lo_que_no_hay():
    """Con la estación aprendida también del año de prueba, encogía de menos y fallaba casi el doble que el mercado solo."""
    assert np.mean([_gana(_datos(s, alimentos=48))["libre"][0] for s in range(2)]) > -3


def test_si_hay_enlace_dentro_del_grupo_se_ve():
    g = _gana(_datos(1, de_grupo=-1.5))
    assert g["grupo"][0] > 20 and g["grupo"][1] <= 0.05
    assert g["sistema"][0] > 20


def test_el_libre_encuentra_un_enlace_que_los_otros_no_pueden_decir():
    d = _datos(2, suelto=-3)
    e = mj.errores(d)
    assert e["libre"][:, 1].mean() < 0.8 * e["grupo"][:, 1].mean()


def test_la_pendiente_de_uno_solo_sale_de_sus_datos():
    d = _datos(3, propia=-1.0)
    dice = mj.explica(d, 2025)["propia"]
    x = mj._sin_estacion(d.x, d.fase, d.anio != 2025)
    assert np.median(dice / x) == pytest.approx(-1, abs=0.1)
    assert mj.por_anio(mj.errores(d))["propia"].mean() < 0.6


def test_el_anio_escondido_no_ensena_nada():
    d = _datos(4, de_grupo=-1)
    otro = d._replace(y=np.where((d.anio == 2023)[:, None], d.y + 7, d.y))
    a, b = mj.explica(d, 2023), mj.explica(otro, 2023)
    assert all(np.array_equal(a[m], b[m]) for m in mj.MODELOS)


def test_la_elasticidad_publicada_da_un_alza_de_17_por_ciento():
    assert 100 * (0.9 ** -mj.PUBLICADA - 1) == pytest.approx(17, abs=0.5)


def _escribe(ruta, prefijo, valor):
    with gzip.open(ruta, "wt", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["serie", "lugar", "fecha", "valor", "publicado"])
        for dia in range(0, 2900):
            fecha = mj.DESDE + mj.timedelta(days=dia)
            for n in ("papa", "yuca"):
                w.writerow([f"{prefijo}.{n}", mj.LIMA, fecha, valor(fecha, n), fecha])
            if dia < 300:
                w.writerow([f"{prefijo}.tomate", mj.LIMA, fecha, 1, fecha])


def test_lee_periodos_de_cuatro_semanas_sin_encierro_ni_2026(tmp_path):
    _escribe(tmp_path / "siea-ingreso.csv.gz", "ingreso", lambda f, n: 10 if f.year < 2026 else 9999)
    _escribe(tmp_path / "siea-precio-lima.csv.gz", "precio-mayor", lambda f, n: 2 if f < mj.date(2022, 12, 26) else 3 if f.year < 2026 else 9999)
    nombres, d = mj.lee(tmp_path)
    assert nombres == ["papa", "yuca"]
    assert set(d.anio) == set(range(2019, 2026))
    assert np.nansum(d.y, axis=0) == pytest.approx(np.log(1.5), abs=1e-6)
    assert np.nanmax(abs(d.x)) < 1e-9
    assert len(d.y) == 91 - 1 - 7


def test_un_periodo_sin_nada_no_es_un_cambio():
    c = mj._cambio(np.array([[10.0], [0.0], [10.0], [50.0]]))
    assert np.isnan(c[:2]).all() and c[2, 0] == mj.TOPE
