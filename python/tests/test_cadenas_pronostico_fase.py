"""Si un alimento viene subiendo, y qué se dice entonces de su rango. Series inventadas."""

from __future__ import annotations

import json
from datetime import date, timedelta

import pytest

np = pytest.importorskip("numpy")

from enso.cadenas import pronostico_fase as fase  # noqa: E402
from enso.cadenas.pronostico_panel import Tabla, Uso  # noqa: E402

SERIE, LUGAR, MODELO = "precio-consumidor.papa", "lima", "junta+corrige"
INICIO = date(2024, 1, 1)


def _vista(precios, falta=()):
    """Un precio por semana, el miércoles, conocido al día siguiente. Se mira el lunes que sigue a la última."""
    filas = [(SERIE, LUGAR, dia, float(p), dia + timedelta(days=1)) for n, p in enumerate(precios) if n not in falta for dia in [INICIO + timedelta(days=7 * n + 2)]]
    return Tabla(filas, Uso.PUBLICAR).vista(INICIO + timedelta(weeks=len(precios)))


def _sierra(n, paso=0.02):
    """Cada cuatro semanas el precio sube o baja lo mismo: su cambio de cuatro semanas mide siempre ``paso``."""
    return [np.exp(paso * (k // 4 % 2)) for k in range(n)]


@pytest.mark.parametrize("ultimo, veces", [(0.03, 1.5), (0.02, 1.0), (-0.05, -2.5), (0.0, 0.0)])
def test_cuanto_viene_en_veces_lo_que_suele_cambiar_y_con_signo(ultimo, veces):
    precios = _sierra(80)
    assert fase.cuanto_viene(_vista([*precios, precios[-4] * np.exp(ultimo)]), SERIE, LUGAR) == pytest.approx(veces)


def test_lo_usual_no_cuenta_el_cambio_de_hoy():
    """Cada cambio es más grande que el anterior: si el de hoy entrara, el del medio sería otro."""
    y = np.array([k ** 3 / 300000 for k in range(57)] + [1.0])
    antes = np.abs(y[4:-1] - y[:-5])
    assert fase.cuanto_viene(_vista(np.exp(y)), SERIE, LUGAR) == pytest.approx((y[-1] - y[-5]) / np.median(antes))


def test_sin_un_ano_de_cambios_no_se_sabe():
    assert np.isnan(fase.cuanto_viene(_vista(_sierra(56)), SERIE, LUGAR)) and np.isfinite(fase.cuanto_viene(_vista(_sierra(57)), SERIE, LUGAR))


def test_si_la_ultima_semana_no_tiene_precio_se_mira_la_ultima_que_tuvo():
    precios = [*_sierra(80), np.exp(0.02 + 0.06), 1.0]
    assert fase.cuanto_viene(_vista(precios, falta=(81,)), SERIE, LUGAR) == fase.cuanto_viene(_vista(precios[:-1]), SERIE, LUGAR) > 1


@pytest.mark.parametrize("grupo, modelo, ultimo, dice", [
    ("precio-consumidor", MODELO, 0.021, True), ("precio-consumidor", MODELO, 0.0199, False), ("precio-consumidor", MODELO, -0.09, False),
    ("precio-consumidor", "reciente+corrige", 0.09, False), ("precio-mayor", MODELO, 0.09, False)],
    ids=["sube más de lo usual", "lo usual", "baja", "otra regla, que no se midió así", "el mayorista, que cumple también subiendo"])
def test_solo_el_que_viene_subiendo_y_con_el_modelo_que_se_midio(grupo, modelo, ultimo, dice):
    precios = _sierra(80)
    sale = fase.subiendo(grupo, modelo, _vista([*precios, precios[-4] * np.exp(ultimo)]), SERIE, LUGAR)
    assert sale == ({"subiendo": json.loads(fase.FASE.read_text(encoding="utf-8"))["precio-consumidor"][MODELO]} if dice else {})
