"""Cuánto tarda en volver una escasez. Semanas inventadas, cuentas a mano."""
from __future__ import annotations

from datetime import date, timedelta

import pytest

np = pytest.importorskip("numpy")

from enso.cadenas import escasez as e  # noqa: E402

L = date(2024, 1, 15)


def serie(*aparta, desde=L):
    return {desde + timedelta(weeks=k): float(v) for k, v in enumerate(aparta) if v is not None}


def test_una_caida_empieza_al_pasar_de_15_y_termina_a_5_de_lo_usual():
    (c,) = e.caidas("papa", serie(0, -15, -6, -5, 0), set())
    assert (c.empieza, c.duro, c.faltaba[:4]) == (L + timedelta(weeks=1), 2, (-15, -6, -5, 0))


def test_lo_que_casi_cae_no_es_una_caida():
    assert e.caidas("papa", serie(0, -14.9, 0), set()) == []


def test_dentro_de_una_caida_no_empieza_otra():
    """Sube a −10, que no es volver, y baja otra vez: es la misma."""
    (c,) = e.caidas("papa", serie(0, -20, -10, -30, 2, 0), set())
    assert c.duro == 3


def test_la_que_ya_venia_de_antes_no_se_cuenta():
    """No se sabe cuándo empezó."""
    assert [c.empieza for c in e.caidas("papa", serie(-20, -20, 0, -20, 0), set())] == [L + timedelta(weeks=3)]


def test_la_que_no_se_vio_terminar_cuenta_solo_lo_que_se_miro():
    (c,) = e.caidas("papa", serie(0, -20, -20, -20), set())
    assert (c.duro, c.seguida) == (None, 2)


def test_una_semana_sin_dato_pasa_en_el_calendario_y_no_termina_nada():
    (c,) = e.caidas("papa", serie(0, -20, None, 0), set())
    assert c.duro == 2 and np.isnan(c.faltaba[1])


def caida(duro, seguida=None, alimento="papa", semana=L, falta=(-20, -20)):
    return e.Caida(alimento, semana, duro, duro if seguida is None else seguida, False, (*falta, *[0.0] * (9 - len(falta))))


def test_cuantas_habian_vuelto_a_cada_semana():
    partes = e.volvieron([caida(1), caida(1), caida(2), caida(5)])
    assert partes == pytest.approx([.5, .75, .75, .75, 1, 1, 1, 1])
    assert e.semanas_hasta(partes) == 5 and e.semanas_hasta(partes, .7) == 2


def test_la_que_se_dejo_de_mirar_no_cuenta_como_vuelta_ni_como_escasez_eterna():
    """Dos caídas: una dejó de mirarse a la semana 1 y la otra volvió a la 2. A la 2 quedaba una sola en juego, y volvió."""
    assert e.volvieron([caida(None, 1), caida(2)])[:2] == pytest.approx([0, 1])


def test_si_casi_ninguna_vuelve_no_se_inventa_una_semana():
    assert e.semanas_hasta(e.volvieron([caida(None, 20)] * 9 + [caida(1)])) is None


def test_ya_de_dos_empieza_a_contar_en_la_segunda_semana():
    larga, corta, sin_fin = caida(3, falta=(-20, -18)), caida(3, falta=(-20, -14)), caida(None, 4, falta=(-20, -18))
    assert [(c.duro, c.seguida) for c in e.ya_de_dos([larga, corta, sin_fin])] == [(2, 2), (None, 3)]


def test_con_pocos_casos_se_listan_y_no_se_dice_de_cada_diez():
    pocas = e.cuenta([caida(2)] * 9)
    assert "volvieron" not in pocas and len(pocas["lista"]) == 9 and "volvieron" in e.cuenta([caida(2)] * 10)


def test_el_rango_no_se_cierra_aunque_todas_hayan_vuelto():
    """10 de 10 no quiere decir «siempre»: con diez casos todavía pudo ser 7 de cada 10."""
    abajo, arriba = e.rangos([caida(1)] * 10, veces=50)[0]
    assert .65 < abajo < .75 and arriba == pytest.approx(1)


def test_los_feriados_que_se_mueven_y_los_que_son_nuevos():
    assert [e.pascua(a) for a in (2019, 2024, 2025, 2026)] == [date(2019, 4, 21), date(2024, 3, 31), date(2025, 4, 20), date(2026, 4, 5)]
    semanas = e.semanas_de_feriado([2021, 2022, 2024])
    assert date(2024, 3, 25) in semanas and date(2024, 6, 3) in semanas
    assert date(2021, 8, 2) not in semanas and date(2022, 8, 1) in semanas
    assert date(2022, 12, 19) not in semanas, "la Navidad de 2022 cayó en domingo"


def test_por_azar_distingue_una_escasez_que_dura_de_semanas_sueltas():
    """Las mismas semanas: seguidas, ninguna vuelve en una; en cualquier orden, casi todas."""
    dura = {"papa": serie(*([0] * 8 + [-20] * 3 + [0]) * 8)}
    assert e.volvieron(e.caidas("papa", dura["papa"], set()))[0] == 0
    assert e.por_azar(dura, set(), veces=200).mean() > .6


def test_los_feriados_van_aparte():
    s = serie(0, -20, 0, -20, 0)
    salen = e.resume({"papa": s}, {L + timedelta(weeks=1)})
    assert [x[1] for x in salen["enFeriado"]["lista"]] == ["2024-01-22"] and [x[1] for x in salen["fueraDeFeriado"]["lista"]] == ["2024-02-05"]


def test_de_los_dias_a_la_semana_entera():
    dias = [("ingreso.papa", L + timedelta(days=k), 10.0) for k in range(13)] + [("ingreso.papa-seca", L, 99.0)]
    assert e.llegaron(dias)["papa"] == {L: 70, L + timedelta(weeks=1): None}


def test_lo_usual_es_el_de_la_pantalla():
    """Tres años de 100 t a la semana y un crecimiento de 10 %: con 88 t faltan 20 %."""
    llego = {L - timedelta(weeks=k): 100.0 for k in range(1, 53 * 4)}
    assert e.apartado({**llego, L: 88.0}, {L: 1.1}) == {L: pytest.approx(-20)}
