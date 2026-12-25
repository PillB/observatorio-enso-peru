"""El ajuste y la prueba hacia atrás del modelo de dengue (``tools.dengue_entrena``).

Lo que más importa aquí es que el futuro no entre: ni en los rasgos de una semana ni en el ajuste con que se la pronostica.
Necesita ``requirements-dengue.txt``; ``tablero-dengue.yml`` lo instala y falla si no está.
"""

from __future__ import annotations

from collections import defaultdict

import pytest

np = pytest.importorskip("numpy")
pytest.importorskip("scipy")

from enso.tablero import den_modelo as dm  # noqa: E402
from tools import dengue_entrena as de  # noqa: E402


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
    tablas = tabla(panel), tabla(panel._replace(casos=otro))
    origen = next(t for t in np.unique(tablas[0].origen) if t >= corte + 4)
    (uno, filas, _), (dos, otras, _) = (de._anio((2021, corte, t, [origen])) for t in tablas)
    assert np.array_equal(uno, dos) and filas[0]["casos"] < otras[0]["casos"]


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


def test_el_modelo_entrena_con_las_casillas_tapadas_y_los_mapas_con_todo():
    """Cada día el modelo recibe 2 por cada casilla de 1 a 4. Falla si se entrena con números que después no tendrá, o si la
    prueba le quita al mapa de casos los que sí vería."""
    casos = np.tile([[1.0, 3.0, 4.0, 5.0, 0.0, 400.0]], (20, 1))
    completo, tapado = de._visto(casos, 15, np.arange(6), np.random.default_rng(1))
    assert completo.shape == tapado.shape == (12, 6)
    assert tapado[0].tolist() == [2, 2, 2, 5, 0, 400] and completo[0].tolist() == [1, 3, 4, 5, 0, 400]
    assert tapado[-1, 5] == completo[-1, 5] and 200 < tapado[-1, 5] < 700  # la última semana llega a medias y se completa


# --- Cómo se cuenta el acierto ------------------------------------------------------------------------------------------------

def test_el_intervalo_remuestrea_fechas_y_no_distritos():
    """Con todas las fechas iguales no hay incertidumbre; con una sola fecha buena, el intervalo toca el cero."""
    iguales = [{"a": 6.0, "b": 5.0, "n": 10.0}] * 24
    una = [{"a": 5.0, "b": 5.0, "n": 10.0}] * 23 + [{"a": 9.0, "b": 5.0, "n": 10.0}]
    assert de.razon(iguales, "a", "n", "b") == [0.1, 0.1, 0.1] and de.razon(iguales, "a", "n") == [0.6, 0.6, 0.6]
    assert de.razon(una, "a", "n", "b")[1] == 0


def test_una_fecha_hecha_a_mano():
    """Seis distritos: ``c0`` ya tenía casos; de los otros cinco empiezan ``c1`` y ``c4``. El modelo marca a ``c1`` y ``c2``, y el
    mapa de casos, con el mismo número de distritos, a ``c3`` y ``c2``. Falla si el mapa recibe más o menos distritos, si un brote
    que ya estaba cuenta como nuevo o si 29 casos cuentan como brote."""
    y, conocido = np.array([900.0, 30, 29, 5, 60, 0]), np.array([12.0, 2, 6, 8, 0, 0])
    d = de.Tabla(np.zeros(6), np.arange(6), None, None, None, conocido, conocido / 2, conocido, y)
    f = de.fila_origen(d, de.Pronostico(np.array([700.0, 20, 9, 4, 1, 1]), np.ones(6), np.array([0.9, 0.25, 0.12, 0.05, 0.02, 0.01])))
    assert (f["casos"], f["inicios"], f["publicados"]) == (1024, 2, 2)
    assert (f["hallados"], f["mapaHallados"], f["mapaDosHallados"]) == (1, 0, 0)
    assert [(f[f"marcados_{j}"], f[f"empezaron_{j}"]) for j in range(4)] == [(1, 0), (1, 0), (1, 1), (0, 0)]


def test_mas_casos_se_mide_con_los_distritos_que_salen():
    """En una semana tranquila solo ``c1`` y ``c3`` tenían 10 casos: la lista es de dos aunque ``c0`` sea el de más casos esperados.
    Falla si se mide una lista que no es la que se publica, o si a los mapas y al tope se les dan más distritos que a ella."""
    y, conocido = np.array([500.0, 40, 30, 20]), np.array([8.0, 10, 9, 60])
    d = de.Tabla(np.zeros(4), np.arange(4), None, None, None, conocido, np.array([8.0, 1, 9, 2]), conocido, y)
    f = de.fila_origen(d, de.Pronostico(np.array([700.0, 5, 90, 30]), np.ones(4), np.full(4, 0.05)))
    assert (f["distritos50"], f["modelo50"], f["mapa50"], f["mapaDos50"], f["tope50"]) == (2, 60, 60, 530, 540)
    assert de.por_fecha([{"n": 7.0}, {"n": 50.0}, {"n": 19.0}], "n") == {"menos": 7, "mediana": 19, "mas": 50}


def test_la_lista_publicada_se_cuenta_entera():
    """Dos fechas de distinto tamaño. Falla si se promedian las fechas o si la parte hallada se divide entre los marcados."""
    filas = [{"publicados": 10.0, "hallados": 4.0, "mapaHallados": 2.0, "mapaDosHallados": 3.0, "inicios": 5.0},
             {"publicados": 90.0, "hallados": 16.0, "mapaHallados": 8.0, "mapaDosHallados": 9.0, "inicios": 45.0}]
    r = de.publicada(filas)
    assert (r["marcados"], r["hallados"], r["parte"][0], r["mapa"][0], r["mapaDos"][0], r["empezaron"][0]) == (100, 20, 0.4, 0.2, 0.24, 0.2)
    assert (r["porFecha"], r["ventaja"]["mapa"][0]) == ({"menos": 10, "mediana": 90, "mas": 90}, 0.2)


def test_cada_anio_dice_que_hizo_la_lista_que_se_publica():
    """Falla si el año cuenta otra lista (la de 50), o si promedia sus fechas en vez de sumarlas."""
    filas = [defaultdict(lambda: 1.0, publicados=10.0, hallados=4.0, mapaHallados=2.0, mapaDosHallados=3.0, inicios=5.0),
             defaultdict(lambda: 1.0, publicados=90.0, hallados=16.0, mapaHallados=8.0, mapaDosHallados=9.0, inicios=45.0)]
    assert de.del_anio(filas)["publicada"] == {"marcados": 100, "modelo": 0.4, "mapa": 0.2, "mapaDos": 0.24}


def test_el_error_es_el_ponderado_de_intervalos():
    """La misma medida, calculada por el otro camino que da el artículo de Bracher: la suma de las pérdidas de cada cuantil entre
    3,5. Falla si se cambia el peso de un intervalo o si se mide en casos y no en su logaritmo."""
    from scipy.stats import nbinom
    y, mu, k = np.array([0.0, 40, 700]), np.array([3.0, 60, 90]), np.array([0.6, 1.5, 4.0])
    total = np.zeros(3)
    for t in (0.025, 0.1, 0.25, 0.5, 0.75, 0.9, 0.975):
        q = np.log1p(nbinom.ppf(t, k, k / (k + mu)))
        total += np.where(np.log1p(y) >= q, t * (np.log1p(y) - q), (1 - t) * (q - np.log1p(y)))
    assert de.error_wis(y, mu, k) == pytest.approx(total / 3.5)


def test_la_vara_de_repetir_se_ajusta_con_sus_datos():
    """Falla si la vara contra la que se compara el modelo está mal ajustada: ganarle no diría nada."""
    azar = np.random.default_rng(3)
    x = azar.integers(0, 400, 4000).astype(float)
    y = azar.negative_binomial(2, 2 / (2 + 1.5 * x + 3)).astype(float)
    q = de.ajusta_repetir(de.Tabla(*[None] * 5, None, None, x, y))
    mu, k = de._repetido(q, np.array([200.0]))
    assert mu[0] == pytest.approx(303, rel=0.04) and k[0] == pytest.approx(2, rel=0.15)


def test_el_rango_de_un_anio_se_mide_con_los_demas():
    """Un año cuyos casos salen el triple de lo esperado no cabe en el rango de los otros. Falla si el rango se comprueba con los
    mismos datos de los que salió, que siempre da 80 %."""
    r = np.tile(np.linspace(0.5, 1.5, 50), 3)
    anios = np.repeat([2021, 2022, 2023], 50)
    r[anios == 2023] *= 3
    n = len(r)
    d = de.Detalle(anios, np.arange(n), np.full(n, 20.0), 100 * r, np.full(n, 100.0), None, None)
    parte = de.cobertura(d, np.ones(n, dtype=bool))[0]
    a, b = np.percentile(r, [10, 90])
    assert ((r >= a) & (r <= b)).mean() == pytest.approx(0.8, abs=0.01) and parte < 0.7
