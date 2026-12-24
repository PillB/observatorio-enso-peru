"""¿Acertó el pronóstico? Los puntajes esperados se calcularon a mano."""

from datetime import date, datetime, timedelta, timezone

import pytest

np = pytest.importorskip("numpy")

from enso.tablero.pro_ecmwf import UMBRALES, Corrida  # noqa: E402
from enso.tablero.pro_lluvia import celda  # noqa: E402
from enso.tablero.pro_ecmwf import ejes  # noqa: E402
from enso.tablero.verificacion import Medida, brier, casos, climatologia, confiabilidad, resumen  # noqa: E402

PIURA = (-5.1525, -80.6578)
SALIDA = date(2026, 12, 23)  # la corrida de las 12z del 23, 07:00 de Lima


def _corrida(por_dia: dict[int, int]) -> Corrida:
    """Una corrida con ``porcentaje`` de pasar de 20 mm en la celda de Piura y 99 % en todas las demás."""
    lats, lons = ejes()
    dias = [SALIDA + timedelta(days=h) for h in por_dia]
    p = np.full((len(dias), len(UMBRALES), len(lats), len(lons)), 99, dtype="uint8")
    for n, valor in enumerate(por_dia.values()):
        p[n, UMBRALES.index(20), *celda(*PIURA)] = valor
    return Corrida(datetime(2026, 12, 23, 12, tzinfo=timezone.utc), dias, p)


def _midio(h: int, mm, estacion="A") -> Medida:
    return Medida(estacion, *PIURA, SALIDA + timedelta(days=h), mm)


def _de_20(l):
    return [(c.tramo, c.p, c.paso) for c in l if c.evento == "lluvia24h>20mm"]


def test_un_hueco_no_es_un_dia_sin_lluvia():
    l = casos([_corrida({1: 30, 2: 40, 3: 50})], [_midio(1, 25.0), _midio(2, None)])
    assert _de_20(l) == [("1-3", 0.3, True)]


def test_llover_justo_el_umbral_no_es_pasarlo():
    assert _de_20(casos([_corrida({1: 30})], [_midio(1, 20.0)])) == [("1-3", 0.3, False)]


def test_el_tramo_se_cuenta_desde_la_corrida_y_el_dia_en_que_salio_no_vale():
    l = casos([_corrida({0: 90, 3: 10, 4: 20, 7: 30, 8: 40, 14: 50, 15: 60})], [_midio(h, 0.0) for h in (0, 3, 4, 7, 8, 14, 15)])
    assert [(t, p) for t, p, _ in _de_20(l)] == [("1-3", 0.1), ("4-7", 0.2), ("4-7", 0.3), ("8-14", 0.4), ("8-14", 0.5)]


def test_brier_y_climatologia_a_mano():
    pares = [(0.9, True), (0.6, False), (0.2, False), (0.0, False)]
    assert brier(pares) == pytest.approx(0.1025)  # (0,01 + 0,36 + 0,04 + 0) / 4
    assert climatologia(pares) == pytest.approx(0.1875)  # pasó 1 de 4: 0,25 × 0,75


@pytest.mark.parametrize("n, brier_, clima", [(29, None, None), (30, 0.09, 0.0)])
def test_con_menos_de_30_casos_no_hay_puntaje(n, brier_, clima):
    fila = next(f for f in resumen(casos([_corrida({1: 30})], [_midio(1, 0.0, f"E{k}") for k in range(n)])) if f["evento"] == "lluvia24h>20mm")
    assert fila == {"evento": "lluvia24h>20mm", "tramo": "1-3", "casos": n, "brier": brier_, "brierClimatologia": clima,
                    "desde": "2026-12-24", "hasta": "2026-12-24"}


def test_la_confiabilidad_calla_en_la_banda_con_29_y_habla_con_30():
    pares = [(0.25, k < 6) for k in range(30)] + [(0.3, True)] * 29 + [(1.0, True)] * 30
    assert [(b["desde"], b["casos"], b["ocurrio"]) for b in confiabilidad(pares)] == [(0.2, 30, 0.2), (0.3, 29, None), (0.9, 30, 1.0)]
