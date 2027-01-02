"""Cuánto saltó el precio en los últimos días, a mano, y qué le pasa a ese alimento en la pantalla. Precios inventados."""

from __future__ import annotations

from datetime import date, timedelta

import pytest

np = pytest.importorskip("numpy")

from enso.cadenas import pronostico_publica as publica  # noqa: E402
from enso.cadenas import pronostico_salto as salto  # noqa: E402
from enso.cadenas.pronostico_panel import Tabla, Uso  # noqa: E402

LUNES, UN_DIA = date(2023, 10, 2), timedelta(days=1)
LIMON = ("precio-mayor.limon", "lima-mayor")
DE_SIEMPRE, QUE_MIRA = "ultimo-dia+corrige", "ultimo-dia+salto"
FIRMADO = {"modelo": DE_SIEMPRE, "acierto": {}, "publicable": True, "firma": "validación", "rangos": [80], "movido": 0.7}


def _extra(falta, dia, ultimos, antes):
    """Cuánto más trae ese día. ``falta``: cuántas semanas para la última."""
    return {0: (0.0, 0.0, 0.0, *ultimos), 1: (*[antes] * 5, 0.0)}.get(falta, (0.0,) * 6)[dia]


def _sube(ultimos=(0.0, 0.0, 0.0), semanas=60, quita=0, antes=0.0):
    """En logaritmo sube y baja 0,1 cada semana, parejo de lunes a sábado. ``ultimos``: cuánto más traen el jueves, el viernes y el sábado últimos. ``antes``: cuánto
    más, de lunes a viernes, la semana anterior. ``quita``: los últimos días sin precio."""
    filas = []
    for n in range(6 * semanas - quita):
        semana, dia = divmod(n, 6)
        cuando = LUNES - timedelta(weeks=semanas - semana) + dia * UN_DIA
        filas.append((*LIMON, cuando, float(np.exp(semana % 2 * 0.1 + _extra(semanas - 1 - semana, dia, ultimos, antes))), cuando + UN_DIA))
    return Tabla(filas, Uso.PUBLICAR).vista(LUNES)


@pytest.mark.parametrize("ultimos, veces", [((0, 0, 0), 1.0), ((0, 0, 0.1), 2.0), ((0.5, 0.5, 0.15), 2.5), ((0, 0, -0.35), 2.5)])
def test_el_ultimo_dia_contra_la_semana_anterior_en_veces_lo_usual(ultimos, veces):
    """La última semana está 0,1 sobre la anterior, que es lo usual: el salto es 1 más lo que trae de más su último día. Ni el jueves ni el signo cambian la cuenta."""
    assert salto.salto(_sube(ultimos), *LIMON) == pytest.approx(veces, abs=0.01)


def test_se_compara_con_la_media_de_la_semana_anterior_y_no_con_su_ultimo_dia():
    """La semana anterior estuvo 0,12 más arriba de lunes a viernes y bajó el sábado: su media ya estaba donde está hoy."""
    assert salto.salto(_sube(antes=0.12), *LIMON) == pytest.approx(0, abs=0.05)


def test_si_la_ultima_semana_no_trae_precio_cuenta_el_ultimo_dia_que_hay():
    assert salto.salto(_sube((0, 0, 0.9), quita=6), *LIMON) == pytest.approx(1, abs=0.01)


def test_sin_medio_anio_de_historia_no_se_sabe_y_no_calla_por_esto():
    cuanto = salto.salto(_sube(semanas=20), *LIMON)
    assert np.isnan(cuanto) and salto.motivo(cuanto, DE_SIEMPRE) == "" and salto.redondo(cuanto) == {}


@pytest.mark.parametrize("cuanto, queda", [(1.996, 2.0), (2.0, 2.0), (2.001, 2.01), (4.996, 5.0), (5.001, 5.01), (15.6, 15.6)])
def test_el_redondeo_no_lo_pasa_al_otro_lado_de_un_limite(cuanto, queda):
    assert salto.redondo(cuanto) == {"salto": queda}
    assert bool(salto.motivo(cuanto, DE_SIEMPRE)) is (queda > 2) and bool(salto.motivo(cuanto, QUE_MIRA)) is (queda > 5)


def test_con_un_salto_calla_con_su_motivo_y_sin_la_firma_y_con_uno_usual_no_cambia_nada():
    assert publica._sin_salto(FIRMADO, 2.0) == {**FIRMADO, "salto": 2.0}
    assert publica._sin_salto(FIRMADO, 3.14) == {"modelo": "ultimo-dia+corrige", "acierto": {}, "movido": 0.7, "salto": 3.14, "publicable": False, "motivo": salto.MOTIVO.format("3,1")}


def test_la_regla_que_mira_el_salto_lleva_rango_hasta_cinco():
    mira = {**FIRMADO, "modelo": QUE_MIRA}
    assert publica._sin_salto(mira, 4.9) == {**mira, "salto": 4.9}
    assert publica._sin_salto(mira, 5.1)["publicable"] is False and "saltó en los últimos días 5,1 veces" in publica._sin_salto(mira, 5.1)["motivo"]


@pytest.mark.parametrize("regla, con", [(QUE_MIRA, DE_SIEMPRE), (DE_SIEMPRE, DE_SIEMPRE), ("junta+corrige", "junta+corrige"), ("arima", "arima")])
def test_el_freno_se_mide_con_el_rango_que_no_mira_el_salto(regla, con):
    assert publica.que_frena(regla) == con


def test_lo_que_ya_callaba_sigue_con_su_motivo():
    calla = {"modelo": "x", "publicable": False, "motivo": "todavía no lo revisa quien valida"}
    assert publica._sin_salto(calla, 9.0) == {**calla, "salto": 9.0}
