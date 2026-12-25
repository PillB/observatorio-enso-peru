"""El ajuste y la prueba hacia atrás del modelo de dengue (``tools.dengue_entrena``) y la lectura del censo.

Lo que más importa aquí es que el futuro no entre: ni en los rasgos de una semana ni en el ajuste con que se la pronostica.
Necesita ``requirements-dengue.txt``; ``tablero-dengue.yml`` lo instala y falla si no está.
"""

from __future__ import annotations

import pytest

np = pytest.importorskip("numpy")
pytest.importorskip("scipy")

from enso.tablero import den_modelo as dm  # noqa: E402
from enso.tablero.ext_base import FuenteCaida  # noqa: E402
from tools import dengue_entrena as de, dengue_fuentes as df  # noqa: E402


@pytest.fixture(scope="module")
def panel():
    """Treinta distritos de verdad en Piura y Loreto, 2018 a 2021, con brotes simulados."""
    azar = np.random.default_rng(7)
    lugares = [d for d in dm.distritos() if d.codigo[:2] in ("20", "16")][:30]
    semanas = de.semanas_de(2018, 2021)
    onda = 12 * (1 + np.cos(2 * np.pi * np.arange(len(semanas)) / 52 - np.arange(30)[:, None] / 5)).T
    casos = azar.negative_binomial(1, 1 / (1 + onda)).astype(float)
    calor = np.array([[dm.temperatura(d, s) for d in lugares] for s in range(1, 53)])
    return de.Panel([d.codigo for d in lugares], semanas, casos, calor)


def tabla(p):
    codigos = {d.codigo: d for d in dm.distritos()}
    xy = np.array([[codigos[c].lat, codigos[c].lon] for c in p.codigos])
    return de.arma_tabla(p, np.array([codigos[c].poblacion for c in p.codigos], float), xy, de.armonicos(p.temperatura)[0], 2)


def test_las_semanas_del_panel_son_las_epidemiologicas():
    s = de.semanas_de(2020, 2026)
    assert (2020, 53) in s and (2026, 52) in s and (2026, 53) not in s and len(s) == 53 + 52 * 4 + 53 + 52


def test_la_temperatura_habitual_no_pasa_por_un_promedio_del_pais():
    """0,0 °C es una temperatura. Falla si se toma como un hueco, como pasó al escribirlo: daba errores de 10 °C en la puna."""
    x = 2 * np.pi * np.arange(1, 53) / 52
    b, error = de.armonicos(np.column_stack([np.zeros(52), 10 + 3 * np.sin(x)]))
    assert error < 1e-9 and b[0] == pytest.approx(np.zeros(5), abs=1e-9) and b[1] == pytest.approx([10, 0, 3, 0, 0], abs=1e-9)


@pytest.mark.parametrize("n, fondo", [(0, 0), (1, 0.05), (4, 0.05), (5, 0.1), (50, 1), (90, 1)])
def test_el_fondo_no_descubre_de_uno_a_cuatro_casos(n, fondo):
    """``den_base.json`` es público. Falla si de su valor se puede deducir que hubo un caso, o tres."""
    casos = np.zeros((400, 1))
    casos[100] = n
    assert de._fondo(casos, 300) == fondo


def test_el_fondo_termina_un_anio_antes():
    """Los casos del último año ya entran por otro lado. Falla si el fondo los cuenta también, o si ve lo que viene."""
    casos = np.zeros((400, 1))
    casos[300 - 51:] = 999
    assert de._fondo(casos, 300) == 0
    casos[300 - 52] = 25
    assert de._fondo(casos, 300) == 0.5


@pytest.mark.parametrize("semana", [(2018, 21), (2020, 21)])
def test_los_rasgos_de_una_semana_no_ven_el_futuro(panel, semana):
    """Se cambia todo lo que pasó después de esa semana. Falla si una ventana se corre una semana hacia adelante."""
    corte = panel.semanas.index(semana)
    otro = panel.casos.copy()
    otro[corte + 1:] = 999
    a, b = tabla(panel), tabla(panel._replace(casos=otro))
    antes = a.origen <= corte
    assert corte in a.origen
    for x, y in ((a.fuentes, b.fuentes), (a.propio, b.propio), (a.entra, b.entra)):
        assert np.array_equal(x[antes], y[antes])
    assert not np.array_equal(a.fuentes[~antes], b.fuentes[~antes])


def test_lo_que_se_pronostica_empieza_en_la_segunda_semana(panel):
    """De t+2 a t+5. Falla si la semana en curso, que ya se ve a medias, entra en lo que se dice acertar."""
    t = panel.semanas.index((2020, 20))
    marcado = np.zeros_like(panel.casos)
    marcado[t + 1], marcado[t + 2], marcado[t + 5], marcado[t + 6] = 1000, 1, 10, 1000
    assert set(de._despues(marcado, t)) == {11}
    assert np.isnan(de._despues(marcado, len(panel.semanas) - 7)).all()


def test_cada_anio_se_pronostica_con_un_ajuste_de_lo_anterior(panel):
    """Cambia los casos de 2021 y el ajuste con que se pronostica 2021 queda igual. Falla si se ajusta con todo."""
    otro = panel.casos.copy()
    otro[panel.semanas.index((2021, 1)):] *= 5
    corte = panel.semanas.index((2021, 1))
    uno, dos = (de._anio((2021, corte, tabla(p), [corte + 4]))[0] for p in (panel, panel._replace(casos=otro)))
    assert np.array_equal(uno, dos)


def test_el_gradiente_es_el_de_la_verosimilitud(panel):
    """Contra diferencias finitas, con algunas dispersiones en su tope. Falla si se cambia una fórmula en ``costo`` sin la otra."""
    d = tabla(panel)
    d = de.toma(d, ~np.isnan(d.y))
    w, q = np.ones(len(d.y)), np.random.default_rng(1).normal(-0.5, 0.3, de.N + de.A + de.B + 2)
    f, g = de.costo(q, d, w)
    paso = 1e-6 * np.eye(len(q))
    numerico = [(de.costo(q + e, d, w)[0] - de.costo(q - e, d, w)[0]) / 2e-6 for e in paso]
    assert g == pytest.approx(numerico, abs=1e-5) and np.isfinite(f)


def test_el_ajuste_y_la_corrida_diaria_calculan_lo_mismo(panel):
    """Lo que se entrena es lo que corre: lo esperado por ``costo`` y por ``Modelo.espera``. Falla si uno cambia sin el otro."""
    d = de.toma(tabla(panel), np.arange(200))
    q = np.random.default_rng(2).normal(-0.3, 0.2, de.N + de.A + de.B + 2)
    c = d.fuentes * np.exp(q[:de.N])
    m = (np.exp(d.propio @ q[de.N:de.N + de.A]) * c[:, de.PROPIA].sum(1) + np.exp(d.entra @ q[de.N + de.A:-2]) * c[:, ~de.PROPIA].sum(1))
    assert de.pronostica(np.round(q, 4), d)[0] == pytest.approx(m, rel=1e-3, abs=1e-3)


def test_el_intervalo_remuestrea_fechas_y_no_distritos():
    """Con todas las fechas iguales no hay incertidumbre; con una sola fecha buena, el intervalo toca el cero."""
    iguales = [{"a": 6.0, "b": 5.0, "n": 10.0}] * 24
    una = [{"a": 5.0, "b": 5.0, "n": 10.0}] * 23 + [{"a": 9.0, "b": 5.0, "n": 10.0}]
    assert de.intervalo(iguales, "a", "b", "n") == [0.1, 0.1, 0.1]
    assert de.intervalo(una, "a", "b", "n")[1] == 0


# --- El censo ---------------------------------------------------------------------------------------------------------------

def _tabla_inei(filas, total):
    celdas = "".join(f"<tr><td></td>{''.join(f'<td>{c}</td>' for c in f)}<td></td></tr>" for f in filas)
    return f"<table><tr><td></td><td>C&oacute;digo</td><td>Distrito:</td><td>S&iacute;</td><td>No</td><td></td></tr>{celdas}" \
           f"<tr><td></td><td>TOTAL</td><td></td>{''.join(f'<td>{c}</td>' for c in total)}<td></td></tr></table>"


def test_la_tabla_del_censo_tiene_que_sumar_su_total():
    filas = [("270101", "Lima", "1&nbsp;200", "3"), ("260201", "Barranca", "10", "-")]
    assert df.lee_tabla(_tabla_inei(filas, ("1 210", "3"))) == {"270101": {"Sí": 1200, "No": 3}, "260201": {"Sí": 10, "No": 0}}
    with pytest.raises(FuenteCaida, match="«No».*no suman"):
        df.lee_tabla(_tabla_inei(filas, ("1 210", "4")))


def test_los_codigos_de_lima_del_censo_vuelven_a_los_de_siempre():
    """El censo 2025 usa 27 para la provincia de Lima y 26 para el resto. Falla si Barranca se confunde con un distrito de Lima."""
    assert [df.codigo_inei(c) for c in ("270132", "260201", "200101")] == ["150132", "150201", "200101"]
    assert dm.al_codigo_de_la_serie("120307") == "120302"


def test_las_viviendas_que_guardan_agua_no_se_cuentan_dos_veces():
    """Sin red (30), con red pero no todos los días (10) o seis horas o menos (5), de 100. El pilón que da agua a diario no suma."""
    agua = {"Red pública": 60, "Pilón o pileta de uso público": 10, "Camión - cisterna u otro similar": 20, "Río": 10}
    horas = {f"{h} hora{'s' * (h > 1)}": int(h in (6, 7)) * 5 for h in range(1, 25)}
    d = {"agua": agua, "diario": {"No tiene servicio de agua todos los días de la semana": 10}, "horas": horas, "area": {"Urbana": 300, "Rural": 40}}
    r = df.resume({k: {"200101": v} for k, v in d.items()})["200101"]
    assert r == {"poblacion": 340, "viviendas": 100, "sinRed": 40.0, "cisterna": 20.0, "noDiario": 10.0, "pocasHoras": 5.0, "guarda": 45.0}
