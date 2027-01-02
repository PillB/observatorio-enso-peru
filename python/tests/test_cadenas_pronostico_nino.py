"""Seis y nueve meses antes: las series se arman a mano, con el calor que les hace daño o sin él, y se sabe de antemano quién tiene que ganar."""

from __future__ import annotations

from datetime import date, timedelta

import pytest

np = pytest.importorskip("numpy")

from enso.cadenas import pronostico_nino as nino  # noqa: E402
from enso.cadenas.pronostico_notas import Ventaja  # noqa: E402

ENE = nino.mes(2022, 1)


def _indice(semilla=1):
    """Un calor de dos años de ida y vuelta, con azar, desde 1950 hasta octubre de 2026."""
    azar, x = np.random.default_rng(semilla), np.zeros(nino.N)
    for t in range(1, nino.N):
        x[t] = 0.93 * x[t - 1] + 0.4 * azar.normal()
    x[nino.mes(2026, 11):] = np.nan
    return x


def _cosecha(semilla, calor=None, parte=0.2, desde=2007, frio=False):
    """Toneladas con su estación y 5 % de ruido. ``parte``: lo que quita cada grado de calor, si se da; con ``frio``, cada grado de frío además la sube."""
    azar, t = np.random.default_rng(semilla), np.arange(nino.N)
    v = 100 * (1 + 0.5 * np.sin(2 * np.pi * t / 12)) * (1 + 0.05 * azar.normal(size=nino.N))
    v[:nino.mes(desde, 1)] = np.nan
    s = nino.Serie(f"c{semilla}", v, 3, True)
    if calor is None:
        return s
    x = nino._media(calor, nino.CALOR)
    return s._replace(valor=v * np.maximum(1 - parte * x, 0.05)) if frio else nino.con_dano(s, x, parte)


def test_cuanto_se_aparta_es_contra_la_mediana_de_ese_mes_en_cinco_anios_y_en_partes_de_un_mes_promedio():
    v = np.full(nino.N, np.nan)
    for n, x in enumerate((90.0, 100.0, 110.0, 100.0, 500.0)):  # el año raro no mueve la mediana
        v[ENE - 60 + 12 * n: ENE - 48 + 12 * n] = x
    v[ENE: ENE + 12] = 100.0
    v[ENE + 11] = 80.0
    aparta = nino.se_aparta(nino.Serie("x", v, 3, True))
    assert aparta[ENE + 11] == pytest.approx(-0.2) and np.isnan(aparta[ENE - 36 + 11]), "con dos años antes no se dice lo usual"
    assert nino.se_aparta(nino.Serie("x", v, 1, False))[ENE + 11] == pytest.approx(-20.0), "de un logaritmo se resta"


@pytest.mark.parametrize("h, atraso", [(6, 1), (9, 3), (12, 1)])
@pytest.mark.parametrize("regla", [*nino.SIMPLES, *nino.MODELOS])
def test_nada_de_lo_que_se_supo_despues_mueve_el_pronostico(regla, h, atraso):
    """Desde enero de 2022, a seis meses es junio. Con un mes de atraso lo último que se sabe es diciembre: cambiar enero no mueve nada, y cambiar diciembre sí."""
    t, ultimo = ENE + h - 1, ENE - atraso
    calor, aparta = nino._media(_indice(), nino.CALOR), np.random.default_rng(3).normal(size=nino.N)
    f = {**nino.SIMPLES, **nino.MODELOS}[regla]

    def dice(desde):
        otra = aparta.copy()
        otra[desde:] += 7.0
        return f(nino.casos(otra, atraso, h, calor), t)
    assert dice(ultimo + 1) == dice(nino.N) and (dice(ultimo) != dice(nino.N)) is (regla != "usual")


def test_con_poca_historia_dice_lo_usual():
    """A los que aprenden les hacen falta 24 meses."""
    aparta = np.full(nino.N, np.nan)
    aparta[ENE - 23 - 5: ENE] = 0.5
    c = nino.casos(aparta, 1, 6, np.ones(nino.N))
    assert nino.recta(c, ENE + 1) != 0.0 and nino.recta(c, ENE) == 0.0


def test_los_parecidos_son_de_esa_epoca_del_anio():
    """Con el mismo calor siempre, lo que se aparta cada enero no se dice de julio. De los cinco primeros meses de verano, dos son enero."""
    aparta = np.where(np.arange(nino.N) % 12 == 0, 1.0, 0.0)
    c = nino.casos(aparta, 1, 6, np.ones(nino.N))._replace(de_antes=np.zeros((nino.N, 2)), calor=np.ones(nino.N))
    assert nino.parecidos(c, ENE) == pytest.approx(2 / 8) and nino.parecidos(c, ENE + 6) == 0.0


def test_el_mes_mas_parecido_no_se_usa_si_ese_dia_todavia_no_se_conocia():
    """A doce meses, con uno de atraso: para enero, lo último conocido es el enero de antes. Febrero tuvo el mismo calor que va a haber, y no se sabía."""
    aparta, calor = np.zeros(nino.N), np.zeros(nino.N)
    aparta[ENE - 11], calor[[ENE - 11, ENE]] = 1.0, 9.0
    c = nino.casos(aparta, 1, 12, calor)._replace(calor=calor)
    assert nino.parecidos(c, ENE) == 0.0 and nino.parecidos(c._replace(sabido=11), ENE) > 0


def _gana(series, modelo):
    """Con el calor del índice 2."""
    calor = nino._media(_indice(2), nino.CALOR)
    return next(x for x in nino._notas(series, calor, 6, nino.meses_del_examen(_indice(2), series)) if x.modelo == modelo).ventaja


@pytest.mark.parametrize("modelo, frio, cuanto", [("calido", False, 0.4), ("recta", True, 0.4), ("parecidos", False, 0.1)])
def test_si_el_calor_quita_cosecha_saberlo_gana_y_si_no_la_quita_no(modelo, frio, cuanto):
    """Cada uno con el daño que sabe ver. Los años parecidos ven mucho menos, aunque el daño sea enorme. Y con el daño de otro índice, pierde."""
    con = _gana([_cosecha(k, _indice(2), frio=frio) for k in range(4)], modelo)
    assert con.valor > cuanto and con.li95 > 0
    assert _gana([_cosecha(k) for k in range(4)], modelo).valor < 0.02 and _gana([_cosecha(k, _indice(10)) for k in range(4)], modelo).valor < 0


def test_el_que_gana_de_verdad_le_gana_tambien_al_indice_de_otros_anios():
    de_verdad, de_hoy = (next(x for x in l if x.modelo == "calido") for l in nino.examina([_cosecha(k, _indice(2)) for k in range(2)], _indice(2), 9))
    assert de_verdad.suerte == 100 and de_verdad.cumple
    assert de_hoy.ventaja.valor < de_verdad.ventaja.valor - 0.1, "con el último conocido se sabe menos"


def test_los_giros_guardan_la_estacion_y_no_traen_el_de_su_propio_anio():
    indice = np.arange(nino.N, dtype=float)
    salen = [*nino.girados(indice)]
    assert len(salen) == 70 and all((x - indice)[t] % 12 == 0 for x in salen for t in (0, 500)) and min(abs(x - indice).min() for x in salen) >= 36


def test_sin_pronostico_el_calor_se_queda_en_el_ultimo_que_se_conocia():
    """El primero de enero se conoce hasta noviembre."""
    indice = np.arange(nino.N, dtype=float)
    assert nino.como_hoy(indice, 6)[ENE + 5] == nino.mes(2021, 11) == nino.como_hoy(indice, 9)[ENE + 8]


@pytest.mark.parametrize("cambia, cumple", [({}, True), ({"ventaja": Ventaja(0.049, 0.01, 0.2, 58)}, False), ({"ventaja": Ventaja(0.05, 0.0, 0.2, 58)}, False),
                                            ({"por_ventana": {"2016 y 2017": 9.0, "2026": -0.1}}, False), ({"suerte": 94.0}, False)])
def test_los_cuatro_limites_son_los_que_se_escribieron(cambia, cumple):
    buena = nino.Nota("recta", 6, "usual", Ventaja(0.05, 0.01, 0.2, 58), {"2016 y 2017": 0.0, "2026": 4.0}, 95.0)._replace(**cambia)
    assert buena.cumple is cumple
    assert nino.ganan([buena, buena._replace(horizonte=9)]) == (["recta"] if cumple else []) and nino.ganan([buena]) == []


def test_el_examen_mira_las_tres_ventanas_y_cada_una_con_su_nombre():
    meses = nino.meses_del_examen(_indice(), [_cosecha(1)])
    assert len(meses) == 24 + 24 + 10 and meses[0] == nino.mes(2016, 1) and meses[-1] == nino.mes(2026, 10)
    suya = np.where(np.arange(58) < 24, 1.0, np.where(np.arange(58) < 48, 2.0, 3.0))
    assert nino._por_ventana(meses, suya, np.full(58, 2.0)) == {"2016 y 2017": 50.0, "2023 y 2024": 0.0, "2026": -50.0}


def test_se_ve_un_dano_grande_y_uno_que_no_existe_no_pasa():
    series = [_cosecha(k) for k in range(3)]
    assert nino.se_veria(series, _indice(), 0.3, cada=14) >= 60 and nino.se_veria(series, _indice(), 0.0, cada=14) == 0.0


def test_el_dano_quita_toneladas_y_sube_precios_solo_con_calor():
    calor = np.array([-1.0, 0.0, 2.0, 30.0])
    assert nino.con_dano(nino.Serie("t", np.full(4, 10.0), 3, True), calor, 0.1).valor.tolist() == [10.0, 10.0, 8.0, 0.5]
    assert nino.con_dano(nino.Serie("p", np.zeros(4), 1, False), calor, 0.1).valor.tolist() == pytest.approx([0.0, 0.0, 0.2, 3.0])


def test_el_bcrp_se_lee_por_nombre_aunque_venga_en_otro_orden():
    doc = {"config": {"series": [{"name": "B"}, {"name": "A"}]}, "periods": [{"name": "Feb.1992", "values": ["2", "n.d."]}, {"name": "Ene.1992", "values": ["1.5", "7"]}]}
    d, ene = nino._por_mes(doc), nino.mes(1992, 1)
    assert d["B"][ene: ene + 2].tolist() == [1.5, 2.0] and d["A"][ene] == 7.0 and np.isnan(d["A"][ene + 1])


def test_el_indice_de_la_costa_se_lee_sin_sus_notas(tmp_path):
    (tmp_path / "icen.txt").write_text("% Índice\n1950   1   -0.75\n\n2026  10    5.08\n", encoding="utf-8")
    d = nino.icen(tmp_path / "icen.txt")
    assert (d[0], d[nino.mes(2026, 10)]) == (-0.75, 5.08) and np.isfinite(d).sum() == 2


def test_las_toneladas_del_mes_son_el_promedio_de_sus_dias_y_un_mes_a_medias_no_cuenta(monkeypatch, tmp_path):
    """Treinta días de 2018 por una fuente y 19 de enero de 2019 por la otra."""
    def dias(serie, desde, n):
        return [(serie, "lima-mayor", desde + timedelta(days=d), 10.0 + d % 2, desde) for d in range(n)]
    monkeypatch.setattr(nino.largo, "toneladas", lambda carpeta, series: [f for s in series for f in dias(s, date(2018, 12, 1), 30)])
    monkeypatch.setattr(nino, "solo", lambda ruta, series: [f for s in series for f in dias(s, date(2019, 1, 1), 19)])
    papa = next(s for s in nino._toneladas(tmp_path) if s.nombre == "ingreso.papa")
    assert papa.valor[nino.mes(2018, 12)] == 10.5 and np.isfinite(papa.valor).sum() == 1 and (papa.atraso, papa.suma) == (1, True)


def test_con_otra_orden_dice_como_se_usa(capsys):
    assert nino.main([]) == 2 and nino.main(["mira", "x"]) == 2 and "pronostico_nino examen" in capsys.readouterr().out
