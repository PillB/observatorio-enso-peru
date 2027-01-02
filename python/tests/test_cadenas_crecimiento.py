"""Cuánto creció lo que llega a Lima: uno solo para todos, que una escasez no mueve. Alimentos inventados, de 100 t por semana salvo lo que se dice."""
from __future__ import annotations

import csv
import gzip
from datetime import date, timedelta

import pytest

np = pytest.importorskip("numpy")

from enso.cadenas import crecimiento as c  # noqa: E402

N, DESDE = 420, date(2018, 12, 31)
HOY = N - 1


def _iguales(alimentos=5):
    return np.full((alimentos, N), 100.0)


def _desde(m, semana, valor):
    m = m.copy()
    m[:, semana:] = valor
    return m


def test_la_ventana_es_el_anio_que_termina_medio_antes():
    """La última semana que cuenta es la 27 hacia atrás y la primera, la 78. La 79 ya es de los años anteriores."""
    def con(semana):
        m = _iguales()
        m[:, HOY - semana] = 1.0
        return c.de_los_alimentos(m, HOY)
    assert con(26) == con(0) == 1.0 and con(27) < 1 and con(78) < 1 and con(79) > 1
    assert con(26 + 52 * 6) > 1 and con(26 + 52 * 6 + 1) == 1.0, "son cinco años anteriores, y no seis"


def test_cuanto_crecio_a_mano():
    """120 t en las 52 semanas de la ventana y 100 en todas las anteriores: 1,2."""
    assert c.de_los_alimentos(_desde(_iguales(), HOY - 78, 120.0), HOY) == pytest.approx(1.2)


def test_un_alimento_no_mueve_a_los_demas():
    m = _iguales()
    m[0, HOY - 200:HOY - 100] = 1.0  # un mal año del limón, y después vuelve a lo de siempre
    assert c.de_los_alimentos(m[:1], HOY) > 1.2 and c.de_los_alimentos(m, HOY) == 1.0


@pytest.mark.parametrize(("blancas", "sale"), [(11, 1.0), (12, None)])
def test_con_menos_de_41_semanas_no_se_dice(blancas, sale):
    m = _iguales(1)
    m[:, HOY - 27 - blancas + 1:HOY - 26] = np.nan
    assert c.de_los_alimentos(m, HOY) == sale


@pytest.mark.parametrize(("semana", "sale"), [(229, 1.0), (228, None)])
def test_con_menos_de_151_semanas_de_antes_no_se_dice(semana, sale):
    """La semana 229 tiene 151 detrás de su ventana: 229 menos las 78 que la separan de ellas."""
    assert c.de_los_alimentos(_iguales(1), semana) == sale


def test_la_tendencia_lleva_tres_anios_de_crecimiento():
    """Cada año, 2 % más. Del centro de los cinco años anteriores a hoy hay tres: 1,02 a la tercera. Un año raro no la mueve."""
    anios_atras = (HOY - np.arange(N) - 27) // 52
    total = 100 * 1.02 ** -anios_atras.astype(float)
    assert c.de_la_tendencia(total, HOY) == pytest.approx(1.02 ** 3)
    total[HOY - 130:HOY - 78] = 1.0
    assert c.de_la_tendencia(total, HOY) == pytest.approx(1.02 ** 3, rel=0.02)


@pytest.mark.parametrize(("semanas", "sale"), [(26 + 52 * 2 + 40, 1.0), (26 + 52 * 2 + 39, None)])
def test_la_tendencia_pide_tres_anios_de_al_menos_cuarenta_semanas(semanas, sale):
    assert c.de_la_tendencia(np.full(semanas, 100.0), semanas) == sale


def test_una_emergencia_que_dura_no_se_vuelve_lo_usual():
    """Lo que llegaba crecía 2 % al año y cae 20 % durante un año y medio: la mediana dice que Lima recibe menos. La tendencia la sostiene."""
    sube = np.tile(100 * 1.02 ** (np.arange(N) / 52), (5, 1))
    sube[:, HOY - 78:] *= 0.8
    assert c.de_los_alimentos(sube, HOY) < 0.9
    assert c.crecimiento(DESDE, sube)[DESDE + timedelta(weeks=HOY)] == c.de_la_tendencia(sube.sum(0), HOY) > 1


def test_si_llega_bastante_mas_manda_la_mediana():
    """El piso solo sostiene: 20 % más en el último año y medio es 1,2, aunque la tendencia de siete años diga menos."""
    sube = _desde(_iguales(), HOY - 78, 120.0)
    assert c.crecimiento(DESDE, sube)[DESDE + timedelta(weeks=HOY)] == pytest.approx(1.2) and 1 <= c.de_la_tendencia(sube.sum(0), HOY) < 1.1


def test_la_semana_en_que_faltan_alimentos_no_entra_al_total(monkeypatch):
    """Dos de diez sin dato en nueve semanas de tres años: sumando lo que hay, esas semanas dirían 800 t en vez de 1000."""
    m = _iguales(10)
    for atras in range(3):
        m[:2, HOY - 27 - 52 * atras - 9:HOY - 27 - 52 * atras] = np.nan
    vistos = []
    monkeypatch.setattr(c, "de_la_tendencia", lambda total, i: vistos.append(total))
    c.crecimiento(DESDE, m)
    assert set(vistos[0][np.isfinite(vistos[0])]) == {1000.0} and np.isnan(vistos[0]).sum() == 27


def test_cada_semana_lleva_el_suyo_y_la_que_no_se_sabe_no_esta():
    sale = c.crecimiento(DESDE, _iguales())
    assert set(sale.values()) == {1.0} and min(sale) == DESDE + timedelta(weeks=229) and max(sale) == DESDE + timedelta(weeks=HOY)
    assert c.crecimiento(DESDE, np.full((2, N), np.nan)) == {}


def test_el_alimento_con_huecos_no_cuenta_y_la_semana_en_que_faltan_muchos_tampoco():
    m = np.vstack([_iguales(10), _desde(_iguales(1), HOY - 78, 900.0)])
    m[10, :60] = np.nan
    assert c.crecimiento(DESDE, m)[DESDE + timedelta(weeks=HOY)] == 1.0
    solo = m[10:]
    assert c.crecimiento(DESDE, solo) == {}, "en blanco 60 de 420: menos de nueve de cada diez"


def test_se_lee_por_semanas_enteras_y_solo_lima(tmp_path):
    lunes = date(2026, 12, 14)
    filas = [["ingreso.papa", "lima-mayor", lunes + timedelta(days=n), 10, lunes] for n in range(13)]
    filas += [["ingreso.papa", "04", lunes, 999, lunes], ["precio.papa", "lima-mayor", lunes, 999, lunes]] + [["ingreso.higo", "lima-mayor", lunes + timedelta(days=n), 0, lunes] for n in range(7)]
    with gzip.open(tmp_path / c.ARCHIVO, "wt", encoding="utf-8", newline="") as f:
        csv.writer(f).writerows([["serie", "lugar", "fecha", "valor", "publicado"], *filas])
    desde, m = c.lee(tmp_path)
    assert desde == lunes and np.array_equal(m, [[np.nan, np.nan], [70.0, np.nan]], equal_nan=True), "el higo no llegó y a la segunda semana de papa le falta un día"
    with gzip.open(tmp_path / c.ARCHIVO, "wt", encoding="utf-8", newline="") as f:
        csv.writer(f).writerow(["serie", "lugar", "fecha", "valor", "publicado"])
    with pytest.raises(ValueError, match="no trae ningún ingreso"):
        c.lee(tmp_path)
