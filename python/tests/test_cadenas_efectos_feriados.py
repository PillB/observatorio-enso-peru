"""Los feriados: qué fechas son, y si la cuenta devuelve lo que se puso en un mercado inventado. Ninguna prueba lee las toneladas verdaderas."""

from __future__ import annotations

from datetime import date

import pytest

np = pytest.importorskip("numpy")

from enso.cadenas import efectos_azar as azar  # noqa: E402
from enso.cadenas import efectos_feriados as fer  # noqa: E402
from enso.cadenas.efectos_panel import calendario  # noqa: E402
from enso.cadenas.pronostico_panel import lunes_de, semana_de  # noqa: E402

PRIMERA, SEMANAS = semana_de(date(2018, 12, 31)), 365


# --- Las fechas ------------------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("domingo", [date(2019, 4, 21), date(2020, 4, 12), date(2021, 4, 4), date(2022, 4, 17), date(2023, 4, 9), date(2024, 3, 31), date(2025, 4, 20), date(2026, 4, 5), date(1981, 4, 19), date(2038, 4, 25)])
def test_pascua_cae_donde_dice_el_calendario(domingo):
    assert fer.pascua(domingo.year) == domingo


def test_un_feriado_nuevo_cuenta_desde_su_ley_y_antes_sirve_de_comparacion():
    assert [len(fer.feriados(a)) for a in (2021, 2022, 2023, 2024)] == [12, 14, 15, 16]
    assert date(2023, 7, 23) in fer.feriados(2023) and date(2023, 6, 7) in fer.todavia_no(2023) and date(2024, 6, 7) in fer.feriados(2024) and fer.todavia_no(2024) == ()
    assert date(2025, 4, 17) in fer.feriados(2025) and date(2025, 4, 18) in fer.feriados(2025)  # Jueves y Viernes Santo


def _semana(d: fer.Dias, primera: int, dia: date) -> tuple:
    s = semana_de(dia) - primera
    return d.feriado[s], d.domingo[s], d.no_todavia[s]


def test_un_feriado_en_domingo_y_una_fecha_que_todavia_no_era_feriado_van_aparte():
    d = fer.dias(PRIMERA, SEMANAS)
    assert _semana(d, PRIMERA, date(2024, 12, 25)) == (1, 0, 0)
    assert _semana(d, PRIMERA, date(2023, 10, 8)) == (0, 1, 0)  # domingo
    assert _semana(d, PRIMERA, date(2023, 6, 7)) == (0, 0, 1)   # miércoles, un año antes de la ley
    assert _semana(d, PRIMERA, date(2020, 9, 16)) == (0, 0, 0)
    assert _semana(d, PRIMERA, date(2020, 6, 7)) == (0, 0, 0)   # domingo y todavía no era feriado: no dice nada


def test_una_semana_con_un_feriado_de_verdad_no_sirve_de_comparacion():
    """El 9 de diciembre de 2020 no era feriado, pero el martes 8 sí: esa semana es de feriado y de nada más."""
    assert _semana(fer.dias(PRIMERA, SEMANAS), PRIMERA, date(2020, 12, 9)) == (1, 0, 0)


# --- La cuenta -------------------------------------------------------------------------------------------------------------

def _mercado(efecto, ruido=0.0, cada_navidad=0.0):
    """Cinco alimentos con estación propia. ``efecto``: semanas después del feriado → cuánto cambia, en % de lo normal."""
    rng, c = np.random.default_rng(5), calendario(PRIMERA, SEMANAS)
    anchas = fer.dias(PRIMERA - 2, SEMANAS + 4).feriado
    cambia = sum(v / 100 * anchas[2 - k:][:SEMANAS] for k, v in efecto.items()) + cada_navidad / 100 * ((c.mes == 12) & (np.arange(SEMANAS) % 52 > 49))
    estacion = np.array([[100 + 20 * np.sin(m + j) for j in range(5)] for m in c.mes]) * np.array([1, 2, 5, 10, 20])
    llega = estacion * (1 + cambia[:, None] + ruido * rng.normal(size=(SEMANAS, 1)) + ruido * rng.normal(size=(SEMANAS, 5)))
    return fer.prepara(fer.panel(llega, anchas[2:-2], c)), anchas


def test_devuelve_lo_que_se_puso_cada_semana_y_lo_que_falta_al_juntarlas():
    """Queda a menos de un punto: lo normal de un mes también lleva las semanas de al lado, que aquí traen de más."""
    cuenta, marcas = _mercado({-1: 6.0, 0: -17.0, 1: 5.0})
    sale = {k: m.valor for k, m in fer.efectos(cuenta, marcas).items()}
    assert sale == pytest.approx({"0": -17, "-2": 0, "-1": 6, "1": 5, "2": 0, fer.NETO: -6}, abs=0.9)


def test_sin_descontar_las_semanas_de_al_lado_la_caida_sale_mas_grande():
    """Si antes y después entra de más, compararse con esas semanas agranda la caída."""
    cuenta, marcas = _mercado({-1: 6.0, 0: -17.0, 1: 5.0})
    x = marcas[cuenta.t.semana + 2][:, None]
    sola = fer.parte(cuenta.t, cuenta.y, x, cuenta.p.grupo, SEMANAS).valor
    assert sola < fer.efectos(cuenta, marcas)["0"].valor - 1


def test_lo_normal_no_lleva_semanas_de_feriado():
    """Un mercado que solo cambia en feriado: las demás semanas quedan en 100."""
    cuenta, marcas = _mercado({0: -50.0})
    fuera = cuenta.p.resultado[marcas[2:-2] == 0]
    assert np.nanmin(fuera) == pytest.approx(100) and np.nanmax(fuera) == pytest.approx(100)


def test_corrido_guarda_cuantas_semanas_hay_en_cada_campania_y_no_deja_ninguna_en_su_lugar():
    marcas, campania = np.tile([1.0, 1, 0, 0, 0, 0, 0, 0], 3), np.repeat([1, 2, 3], 8)
    for semilla in range(20):
        sale = fer.corrido(marcas, campania, np.random.default_rng(semilla))
        por_campania = sale.reshape(3, 8)
        assert (por_campania.sum(1) == 2).all() and not any((fila == marcas[:8]).all() for fila in por_campania)
        assert all((np.roll(fila, 1) * fila).sum() == 1 for fila in por_campania)  # las dos seguidas siguen seguidas


def test_el_azar_no_ve_nada_donde_no_hay_nada_y_ve_lo_que_se_puso():
    campania = calendario(PRIMERA - 2, SEMANAS + 4).campania
    con, marcas = _mercado({0: -17.0}, ruido=0.1)
    sin, _ = _mercado({}, ruido=0.1)
    p = {k: azar.p_valor(fer.al_azar(c, marcas, campania, 1, 99), fer.ESA, fer.efectos(c, marcas)[fer.ESA].t) for k, c in (("con", con), ("sin", sin))}
    assert p["con"] <= 0.02 and p["sin"] > 0.05


def test_el_error_cuenta_las_semanas_y_no_los_alimentos():
    """El feriado golpea a los cinco a la vez: cinco copias del mismo mercado no dan más certeza que una."""
    cuenta, marcas = _mercado({0: -17.0}, ruido=0.1)
    copias = cuenta.p._replace(resultado=np.repeat(cuenta.p.resultado[:, :1], 5, axis=1))
    una = cuenta.p._replace(peso=np.tile([1.0, 0, 0, 0, 0], (SEMANAS, 1)))
    errores = [fer.efectos(fer.prepara(p), marcas)[fer.ESA].error for p in (copias, una)]
    assert errores[0] == pytest.approx(errores[1], rel=0.05)


def test_la_ultima_semana_de_la_muestra_sabe_que_viene_un_feriado():
    """Del 22 al 28 de diciembre de 2025: a la semana siguiente está Año Nuevo, que ya es 2026."""
    anchas = fer.dias(PRIMERA - 2, SEMANAS + 4).feriado
    ultima = semana_de(date(2025, 12, 22)) - PRIMERA
    assert ultima == SEMANAS - 1 and lunes_de(PRIMERA + ultima + 1) == date(2025, 12, 29) and anchas[2 + ultima + 1] == 1


def test_navidad_se_compara_con_las_semanas_sin_feriado_que_la_rodean():
    """Navidad de 2024, con Año Nuevo y el 9 de diciembre cerca: cuentan solo las otras seis, y lo que llegue en semanas de feriado no cambia la cifra."""
    d, navidad = fer.dias(PRIMERA, SEMANAS), date(2024, 12, 25)
    s, llega = semana_de(navidad) - PRIMERA, np.full((SEMANAS, 2), 200.0)
    llega[s] = [150, 200]
    llega[[s - 2, s + 1]] = 999  # las del 8 y 9 de diciembre, y la de Año Nuevo
    llega[[s - 5, s + 5]] = 999  # lejos
    assert fer.contra_sus_vecinas(llega, d.feriado, PRIMERA, [navidad]).tolist() == [[75, 100]]
    llega[s + 4] = 800
    assert fer.contra_sus_vecinas(llega, d.feriado, PRIMERA, [navidad])[0, 1] == pytest.approx(200 / 3)
