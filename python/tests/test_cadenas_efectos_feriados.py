"""Los feriados: qué fechas son, con qué se comparan y si la cuenta devuelve lo que se puso en un mercado inventado. Ninguna prueba lee las toneladas verdaderas."""

from __future__ import annotations

from collections import Counter
from datetime import date

import pytest

np = pytest.importorskip("numpy")

from enso.cadenas import efectos_feriados as fer  # noqa: E402
from enso.cadenas import efectos_lp as lp  # noqa: E402
from enso.cadenas.efectos_panel import calendario  # noqa: E402
from enso.cadenas.pronostico_panel import semana_de  # noqa: E402

PRIMERA, SEMANAS = semana_de(date(2019, 1, 7)), 364
X = fer.semanas(PRIMERA, SEMANAS)


def _s(dia: date) -> int:
    return semana_de(dia) - PRIMERA


# --- Las fechas ------------------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("domingo", [date(2019, 4, 21), date(2020, 4, 12), date(2021, 4, 4), date(2022, 4, 17), date(2023, 4, 9), date(2024, 3, 31), date(2025, 4, 20), date(2026, 4, 5),
                                     date(1981, 4, 19), date(2038, 4, 25)])
def test_pascua_cae_donde_dice_el_calendario(domingo):
    assert fer.pascua(domingo.year) == domingo


def test_un_feriado_nuevo_cuenta_desde_su_ley_y_antes_sirve_de_control():
    assert [len(fer.feriados(a)) for a in (2021, 2022, 2023, 2024)] == [12, 14, 15, 16]
    assert date(2023, 7, 23) in fer.feriados(2023) and date(2023, 6, 7) in fer.todavia_no(2023) and date(2024, 6, 7) in fer.feriados(2024) and fer.todavia_no(2024) == {}
    assert [fer.feriados(2025)[date(2025, 4, d)] for d in (17, 18)] == [fer.SANTA] * 2


@pytest.mark.parametrize("dia, clase, dias, control", [
    (date(2024, 12, 25), "fin de año", 1, ""), (date(2022, 7, 28), "Fiestas Patrias", 2, ""), (date(2023, 10, 8), "", 0, "domingo"), (date(2023, 6, 7), "", 0, "antes"),
    (date(2020, 12, 9), "8 de diciembre", 1, ""),  # el 9 todavía no era feriado, pero el martes 8 sí
    (date(2022, 12, 9), "8 de diciembre", 2, ""),  # jueves y viernes: lleva el nombre del primero
    (date(2020, 6, 7), "", 0, ""),                 # domingo y todavía no era feriado: no dice nada
    (date(2019, 9, 18), "", 0, ""),
])
def test_cada_semana_es_de_feriado_de_control_o_de_nada(dia, clase, dias, control):
    assert (X.clase[_s(dia)], X.dias[_s(dia)], X.control[_s(dia)]) == (clase, dias, control)


def test_salen_las_mismas_semanas_que_le_salen_a_metodos():
    """Las contó con otro programa (``que-mueve/fer2.py``): 66 de feriado sin la cuarentena, 59 con vara, 32 separadas, y 12 y 11 controles."""
    de_feriado = [s for s in range(SEMANAS) if X.dias[s] and not X.cuarentena[s]]
    con = fer.con_vara(de_feriado, X.libre)
    controles = fer.con_vara([s for s in range(SEMANAS) if X.control[s]], X.libre)
    assert (len(de_feriado), len(con), len(lp.episodios(np.isin(np.arange(SEMANAS), [*con])))) == (66, 59, 32)
    assert Counter(X.control[s] for s in controles) == {"antes": 12, "domingo": 11}
    assert Counter(X.clase[s] for s in con)["fin de año"] == 10 and "23 de julio" not in {X.clase[s] for s in con}


def test_las_semanas_del_borde_miran_lo_que_hay_fuera_de_la_muestra():
    """La semana del 7 de enero de 2019 viene después de Año Nuevo, y la del 22 de diciembre de 2025, antes."""
    assert not X.libre[0] and X.libre[1]
    corta = fer.semanas(_s(date(2025, 12, 15)) - 10 + PRIMERA, 11)
    assert corta.dias[-1] == 0 and not corta.libre[-1]


def test_una_muestra_que_cruza_el_anio_trae_los_feriados_de_los_dos():
    assert fer.semanas(semana_de(date(2024, 12, 16)), 4).dias.tolist() == [0, 1, 1, 0]


# --- La vara ---------------------------------------------------------------------------------------------------------------

def test_la_vara_son_las_dos_libres_mas_cercanas_de_cada_lado_a_seis_semanas_o_menos():
    libre = np.zeros(20, bool)
    libre[[3, 4, 5, 8, 12, 14, 16, 17]] = True
    assert fer.vara(10, libre) == ([8, 5], [12, 14])
    assert fer.vara(18, libre) is None                  # nada libre después
    assert fer.vara(11, libre) == ([8, 5], [12, 14]) and fer.vara(9, libre) == ([8, 5], [12, 14])
    libre[[8, 5]] = False
    assert fer.vara(10, libre) == ([4], [12, 14]) and fer.vara(11, libre) is None  # la 4 queda a siete


# --- La cuenta -------------------------------------------------------------------------------------------------------------

def _mercado(efecto, ruido=0.0):
    """Cinco alimentos de tamaños muy distintos que crecen despacio. ``efecto``: semanas después del feriado → cuánto cambia, en %."""
    rng, llega = np.random.default_rng(5), np.ones((SEMANAS, 5)) * np.array([1, 2, 5, 10, 200]) * (1 + np.arange(SEMANAS) / 2000)[:, None]
    for k, v in efecto.items():
        for s in np.flatnonzero(X.dias > 0):
            if 0 <= s + k < SEMANAS:
                llega[s + k] *= 1 + v / 100
    return llega * (1 + ruido * rng.normal(size=(SEMANAS, 1)) + ruido * rng.normal(size=(SEMANAS, 5)))


CASOS = fer.con_vara([s for s in range(SEMANAS) if X.dias[s] and not X.cuarentena[s]], X.libre)


def test_devuelve_lo_que_se_puso_aunque_la_gente_se_adelante_y_reponga():
    sale = fer.cifra(fer.cambios(_mercado({-1: 8.0, 0: -10.0, 1: 5.0}), {s: v for s, v in CASOS.items() if not X.dias[[s - 1, min(s + 1, SEMANAS - 1)]].any()}))
    assert sale == pytest.approx(-10, abs=0.1)


def test_la_semana_de_antes_y_la_de_despues_usan_la_misma_vara():
    solos = {s: v for s, v in CASOS.items() if not X.dias[max(s - 2, 0):s].any() and not X.dias[s + 1:s + 3].any()}
    llega = _mercado({-1: 8.0, 0: -10.0, 1: 5.0})
    assert [fer.cifra(fer.cambios(llega, solos, k)) for k in (-1, 1)] == pytest.approx([8, 5], abs=0.3)


def test_cada_alimento_pesa_lo_mismo_aunque_uno_traiga_cien_veces_mas():
    llega = _mercado({})
    llega[[*CASOS], 0] *= 0.5  # solo cae el más chico
    assert fer.cifra(fer.cambios(llega, CASOS)) == pytest.approx(-10, abs=0.2)


def test_lo_que_crece_despacio_no_parece_un_feriado_y_una_vara_torcida_se_nota():
    llega = _mercado({})
    assert abs(fer.cifra(fer.cambios(llega, CASOS))) < 0.1 and abs(fer.antes_contra_despues(llega, CASOS)) < 1
    for a, _ in CASOS.values():
        llega[a] = llega[a].mean(0) * 1.3
    assert fer.antes_contra_despues(llega, CASOS) > 10


def test_contra_el_mes_no_usa_semanas_de_feriado_ni_de_cuarentena():
    llega = np.where((X.dias > 0)[:, None], 60.0, 100.0) * np.ones(5)
    llega[X.cuarentena] = 5
    assert fer.contra_el_mes(llega, X, calendario(PRIMERA, SEMANAS), [*CASOS]) == pytest.approx(-40)


# --- El sorteo -------------------------------------------------------------------------------------------------------------

def test_un_calendario_falso_solo_usa_semanas_libres_y_separadas():
    for semilla in range(5):
        falso = fer.calendario_falso(X.libre, np.random.default_rng(semilla))
        puestos = sorted(falso)
        assert X.libre[puestos].all() and min(np.diff(puestos)) >= 3 and 10 <= len(puestos) <= fer.FALSOS
        usadas = {v for a, b in falso.values() for v in (*a, *b)}
        assert not usadas & {s + k for s in puestos for k in (-1, 0, 1)} and X.libre[[*usadas]].all()


def test_el_sorteo_no_ve_nada_donde_no_hay_nada_y_ve_lo_que_se_puso():
    salen = {}
    for nombre, efecto in (("nada", {}), ("algo", {0: -10.0})):
        llega = _mercado(efecto, 0.06)
        de_cada, falsos = fer.cambios(llega, CASOS), fer.sorteo(llega, X.libre, 1, 199)
        valor = fer.cifra(de_cada)
        salen[nombre] = fer.rango(valor, falsos, fer.remuestreo(de_cada, 1)), fer.p_valor(valor, falsos)
    (nada, p_nada), (algo, p_algo) = salen["nada"], salen["algo"]
    assert not nada.sin_cero() and p_nada > 0.05 and algo.sin_cero() and p_algo == 1 / 200 and algo.li95 < -10 < algo.ls95


def test_el_rango_es_el_mas_ancho_de_los_dos():
    falsos, casos = np.linspace(-1, 1, 201) + 7, np.linspace(-15, -5, 1001)
    ancho_casos = fer.rango(-10.0, falsos, casos)
    assert (ancho_casos.li95, ancho_casos.ls95) == pytest.approx((-14.75, -5.25)) and (ancho_casos.li80, ancho_casos.ls80) == pytest.approx((-14, -6))
    ancho_sorteo = fer.rango(-10.0, 10 * (falsos - 7), casos)
    assert (ancho_sorteo.li95, ancho_sorteo.ls95) == pytest.approx((-19.5, -0.5), abs=0.06)


def test_el_valor_p_cuenta_los_calendarios_falsos_que_se_apartan_tanto_o_mas_de_su_centro():
    falsos = np.array([0.0, 1, 2, 3, 4])
    assert fer.p_valor(4.0, falsos) == 3 / 6 and fer.p_valor(2.0, falsos) == 1 and fer.p_valor(-9.0, falsos) == 1 / 6
