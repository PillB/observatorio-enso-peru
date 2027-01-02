"""La economía del país y El Niño: la lectura de las series, la cuenta de un año contra otro, la prueba con otros años y el VAR.

Los datos son inventados, con un daño conocido puesto a mano.
"""

from __future__ import annotations

import pytest

np = pytest.importorskip("numpy")

from enso.cadenas import macro_datos as d  # noqa: E402
from enso.cadenas import macro_efecto as e  # noqa: E402
from enso.cadenas import macro_insumo as mi  # noqa: E402
from enso.cadenas import macro_pronostico as pr  # noqa: E402
from enso.cadenas import macro_var as v  # noqa: E402
from enso.cadenas import macro_versiones as ve  # noqa: E402
from enso.cadenas.refresco import FuenteCambio  # noqa: E402


def _doc(nombres, periodos):
    return {"config": {"series": [{"name": n} for n in nombres]}, "periods": [{"name": m, "values": list(x)} for m, x in periodos]}


# --- Lectura -------------------------------------------------------------------------------------------------------------------

def test_lee_por_nombre_y_por_fecha():
    alimentos, todo = ("Índice de precios Lima Metropolitana (var% mensual) - " + x for x in ("IPC Alimentos y Bebidas", "IPC"))
    doc = _doc([todo, alimentos], [("Ene.2026", ("0.1", "0.7")), ("Dic.2025", ("0.2", "0.9")), ("Feb.2026", ("0.3", "n.d."))])
    sale = d.lee(doc, ("ipc-alimentos", "ipc-todo"))
    assert sale["ipc-alimentos"].valor.tolist() == [0.9, 0.7]
    assert sale["ipc-todo"].valor.tolist() == [0.2, 0.1, 0.3]
    assert sale["ipc-todo"].desde == 2025 * 12 + 11


def test_otra_serie_con_el_mismo_codigo_no_pasa():
    with pytest.raises(FuenteCambio, match="PN01270PM|IPC"):
        d.lee(_doc(["Índice de precios Lima Metropolitana (índice 2009 = 100) - IPC"], [("Ene.2026", ("1",))]), ("ipc-todo",))


def test_un_mes_que_falta_en_medio_es_un_error():
    nombre = d.SERIES["pesca"][1]
    with pytest.raises(FuenteCambio, match="2026-02"):
        d.lee(_doc([nombre], [("Ene.2026", ("5",)), ("Feb.2026", ("n.d.",)), ("Mar.2026", ("6",))]), ("pesca",))


def test_icen_salta_las_notas_y_el_tramo_no_inventa():
    s = d.lee_icen("% nota\n1950 1 -0.75\n1950 2 -1.07\n")
    sale = s.tramo(d.mes(1949, 12), d.mes(1950, 3))
    assert np.isnan(sale[[0, 3]]).all() and sale[1:3].tolist() == [-0.75, -1.07]


def test_nivel_acumula():
    assert d.nivel(d.Serie(0, np.array([10.0, -10.0]))).valor == pytest.approx([110.0, 99.0])  # 100·1,1 y 110·0,9


# --- Doce meses contra doce ----------------------------------------------------------------------------------------------------

def test_crece_cancela_la_estacion_y_aguanta_meses_en_cero():
    anio = np.array([0, 0, 5, 9, 9, 4, 0, 0, 0, 1, 8, 4.0])  # suma 40
    c = e.crece(np.concatenate([anio, 1.5 * anio]))
    assert c[12] == pytest.approx(50.0)
    assert np.isnan(c[11]) and np.isnan(c[13])


def test_sube_va_del_mes_anterior_al_ultimo_del_anio():
    p = np.arange(100.0, 130.0)
    assert e.sube(p)[5] == pytest.approx(100 * (116 / 104 - 1))  # de la posición 4 a la 16


def test_sin_tramo_borra_justo_las_filas_que_lo_tocan():
    y = np.arange(100.0)
    fila = [t for t in range(100) if np.isnan(e.sin_tramo(y, 50, 55))[t]]
    toca = [t for t in range(100) if set(range(t - 12, t + 12)) & set(range(50, 56))]
    assert fila == toca


@pytest.fixture(scope="module")
def mundo():
    azar = np.random.default_rng(3)
    icen = np.zeros(77 * 12)
    for t in range(1, len(icen)):
        icen[t] = 0.93 * icen[t - 1] + azar.normal(0, 0.35)
    desde, largo = 44 * 12, 33 * 12
    return icen, desde, largo, azar


SIN_ONDAS = np.zeros((33 * 12, 0))


def test_recupera_el_danio_puesto_y_que_vuelve(mundo):
    """Dos puntos menos el año del calor, que vuelven al siguiente."""
    icen, desde, largo, azar = mundo
    c = e.causas(icen[desde:desde + largo])
    m = e.mide(4 - 2.0 * c[:, 0] + 2.0 * c[:, 1] + azar.normal(0, 0.05, largo), c, SIN_ONDAS)
    assert m.valor == pytest.approx([-2, 0, 0], abs=0.07)


def test_lo_que_llega_tarde_se_ve_al_segundo_anio(mundo):
    icen, desde, largo, azar = mundo
    c = e.causas(icen[desde:desde + largo])
    m = e.mide(3 * (c @ np.array([0, -1, 1])) + azar.normal(0, 0.05, largo), c, SIN_ONDAS)
    assert m.valor == pytest.approx([0, -3, 0], abs=0.07)
    assert m.mayor == pytest.approx(abs(m.valor[1] / m.error[1]))


def test_las_ondas_quitan_una_decada_buena():
    """Una economía que crece 3 puntos más doce años seguidos y no siente el mar, que en esos años estuvo frío: sin las ondas parece que el calor daña."""
    azar, largo = np.random.default_rng(4), 33 * 12
    decada = (np.arange(largo) >= 110) & (np.arange(largo) < 254)
    c, crecimiento = e.causas(np.repeat(azar.normal(0, 1, 33), 12) - 1.0 * decada), 3.0 * decada
    con, sin = e.mide(crecimiento, c, e.ondas(largo)), e.mide(crecimiento, c, SIN_ONDAS)
    assert sin.valor[1] < -0.5
    assert abs(con.valor[1]) < 0.5 * abs(sin.valor[1])


def test_familia_ve_lo_grande_y_su_rango_lo_contiene(mundo):
    icen, desde, largo, azar = mundo
    real = icen[desde:desde + largo]
    c = e.causas(real)
    sale = e.familia({"si": -2 * (c[:, 0] - c[:, 1]) + azar.normal(0, 0.5, largo), "no": azar.normal(0, 0.5, largo)}, real, e.corridas(icen, desde, largo))
    assert sale["si"].p <= e.NIVEL < sale["no"].p
    assert sale["si"].rango[0, 0] < -2 < sale["si"].rango[0, 1] < 0


def test_critico_es_el_borde_de_la_suerte():
    falsas = np.arange(1.0, 72.0)  # 71 historias: con 0,03 cabe una sola por encima, y el borde es la segunda
    c = e.critico(falsas)
    assert c == 70.0
    assert e.suerte(c + 1e-9, falsas) == pytest.approx(2 / 72) and e.suerte(c, falsas) == pytest.approx(3 / 72)
    assert e.critico(falsas[:20]) == float("inf")  # con tan pocas nada puede pasar


def test_corridas_son_anios_enteros_y_no_la_verdadera():
    """El índice lleva escrito su propio mes: así se ve de qué año es y que conserva la estación."""
    icen = np.arange(10 * 12 + 3.0)  # empieza en enero y termina en marzo: el círculo son los diez últimos años
    salen = e.corridas(icen, 63, 24)
    assert sorted(int(s[0]) for s in salen) == [3, 15, 27, 99, 111]  # lejos de 63 tres años o más, en círculo
    assert [int(x) for x in salen[1][11:13]] == [122, 3]  # desde 111, el último mes se une con el primero


def test_potencia_crece_con_el_tamanio_y_sin_danio_casi_nunca_ve(mundo):
    icen, desde, largo, azar = mundo
    ruido = {"a": azar.normal(0, 1, largo), "b": azar.normal(0, 1, largo)}
    nada, mucho = e.potencia(ruido, "a", icen[desde:desde + largo], e.corridas(icen, desde, largo), [(0, 0, 0), (-5, 5, 0)], paso=24)
    assert nada <= 20 and mucho == 100


# --- El VAR --------------------------------------------------------------------------------------------------------------------

def test_verosimilitud_igual_a_la_de_la_t_de_student():
    """Un dato, una serie y un coeficiente: y ~ t con ``d`` grados, centro x·m y escala² = s·(1 + x²/precisión)/d."""
    from math import lgamma, log, pi

    x, y, m, k, s, g = 1.5, 0.7, 0.2, 4.0, 2.0, 3
    escala = s * (1 + x * x / k) / g
    espera = lgamma((g + 1) / 2) - lgamma(g / 2) - 0.5 * log(g * pi * escala) - (g + 1) / 2 * log(1 + (y - x * m) ** 2 / (g * escala))
    a = v.ajusta(np.array([[x]]), np.array([[y]]), v.Previa(np.array([[m]]), np.array([k]), np.array([[s]]), g))
    assert a.verosimilitud == pytest.approx(espera)


@pytest.fixture(scope="module")
def pais():
    """Dos series; a la primera cada grado le quita 0,01 ese mes, y conserva 0,8 de lo que se apartó."""
    azar, n = np.random.default_rng(5), 420
    icen = np.zeros(n)
    for t in range(1, n):
        icen[t] = 0.95 * icen[t - 1] + azar.normal(0, 0.3)
    y = np.zeros((n, 2))
    for t in range(1, n):
        y[t] = 4 + [0.8, 0.5] * (y[t - 1] - 4) + [-0.01 * icen[t], 0] + azar.normal(0, 0.003, 2)
    return y, icen


def test_el_var_encuentra_el_golpe_y_solo_donde_esta(pais):
    y, icen = pais
    r = v.responde(v.aprende(y, icen, 0), np.ones(36))
    assert r[-1, 0] == pytest.approx(-0.01 / (1 - 0.8), rel=0.25)  # a la larga, −0,05
    assert abs(r[-1, 1]) < 0.006


def test_el_indice_no_escucha_al_pais(pais):
    y, icen = pais
    a, b = v.aprende(y, icen, 0), v.aprende(y[:, ::-1] * 3, icen, 0)
    assert a.indice.tolist() == b.indice.tolist()


def test_sin_indice_el_pronostico_no_cambia_aunque_cambie_el_mar(pais):
    y, icen = pais
    m = v.aprende(y[:300], None, 0)
    assert np.array_equal(v.pronostica(m, y[:300], icen[:300], 0, 312), v.pronostica(m, y[:300], icen[:300] * 9, 0, 312))


def test_no_usa_lo_que_todavia_no_se_sabe(pais):
    y, icen = pais
    corto = v.pronostica(v.aprende(y[:300], icen[:300], 0), y[:300], icen[:300], 0, 312)
    assert len(corto) == 312 and np.isfinite(corto).all()
    assert np.array_equal(corto[:300], y[:300])


def test_un_precio_conocido_se_respeta_y_corrige_lo_demas():
    sale = v._completa(np.array([1.0, 2.0]), np.array([np.nan, 3.0]), np.array([[1.0, 0.5], [0.5, 2.0]]))
    assert sale.tolist() == [1.25, 3.0]  # 1 + 0,5/2·(3 − 2)


def test_los_meses_vacios_no_entran_al_ajuste(pais):
    y, icen = pais
    y = y.copy()
    y[200:220] = np.nan
    x, yy = v.filas(y, icen, 0)
    assert len(yy) == 420 - 12 - (20 + 12)
    assert np.isfinite(v.aprende(y, icen, 0).coef).all()


# --- El pronóstico -------------------------------------------------------------------------------------------------------------

@pytest.fixture(scope="module")
def nacion():
    azar, n = np.random.default_rng(8), 24 * 12
    icen = np.zeros(n + 120)
    for t in range(1, len(icen)):
        icen[t] = 0.95 * icen[t - 1] + azar.normal(0, 0.3)
    y = np.cumsum(azar.normal(0.003, 0.01, (n, 6)), axis=0) + 4
    return pr.Mundo(d.mes(1994, 1), y, icen, d.mes(1984, 1))


def test_resultado_producto_son_tres_meses_y_precio_uno():
    y = np.log(np.tile(np.arange(1.0, 25.0)[:, None], 6))
    assert pr.resultado(y, 0, 23) == pytest.approx(100 * ((22 + 23 + 24) / (10 + 11 + 12) - 1))
    assert pr.resultado(y, 4, 23) == pytest.approx(100 * (24 / 12 - 1))


def test_lo_que_no_se_conocia_no_cambia_el_pronostico(nacion):
    """Se revuelve todo lo que salió desde el origen: la cifra tiene que quedar igual, dígito por dígito."""
    o = d.mes(2010, 5)
    i, azar = o - nacion.desde, np.random.default_rng(0)
    y, icen = nacion.y.copy(), nacion.indice.copy()
    y[i - 2:, :4] = azar.normal(0, 9, y[i - 2:, :4].shape)  # marzo de 2010 en adelante: la producción de febrero es la última conocida
    y[i:, 4:] = azar.normal(0, 9, y[i:, 4:].shape)
    icen[o - 2 - nacion.indice_desde:] = azar.normal(0, 9, len(icen[o - 2 - nacion.indice_desde:]))
    assert pr.centros(nacion._replace(y=y, indice=icen), [o], (0, 4)) == pr.centros(nacion, [o], (0, 4))


def test_el_ultimo_mes_conocido_si_cambia_el_pronostico(nacion):
    o = d.mes(2010, 5)
    for fila, columna in ((o - nacion.desde - 3, 0), (o - nacion.desde - 1, 4)):
        y = nacion.y.copy()
        y[fila, columna] += 0.1
        antes, ahora = pr.centros(nacion, [o], (columna,))[o], pr.centros(nacion._replace(y=y), [o], (columna,))[o]
        assert all(antes[k] != ahora[k] for k in antes)


def test_el_examen_esta_cerrado(nacion):
    with pytest.raises(PermissionError, match="validación"):
        pr.centros(nacion, [pr.EXAMEN])


def test_perdida_a_mano():
    q = np.zeros(7)
    assert pr.perdida(1.0, q) == pytest.approx(sum(pr.CUANTILES) / 7)
    assert pr.perdida(-1.0, q) == pytest.approx(sum(1 - c for c in pr.CUANTILES) / 7)


def test_el_rango_usa_solo_errores_ya_conocidos(nacion):
    """A tres meses, el resultado del origen o−5 es el mes o−2, que se conoce recién en o+1. El de o−6 se conoce en o."""
    azar, meses = np.random.default_rng(2), list(range(d.mes(2005, 1), d.mes(2009, 1)))
    hechos = {o: {("x", 0, 3): pr.resultado(nacion.y, 0, o + 3 - nacion.desde) + azar.normal()} for o in meses}
    o = meses[-1]

    def cuantiles(*cambia):
        return pr.notas(nacion, hechos | {k: {("x", 0, 3): 1e3} for k in cambia}, o)[0].cuantiles.tolist()

    assert cuantiles(*range(o - 5, o)) == cuantiles()
    assert cuantiles(*range(o - 12, o - 5)) != cuantiles()


def test_compara_a_mano():
    def n(modelo, real):
        return [pr.Nota(o, modelo, 0, 3, real, np.zeros(7)) for o in range(40)]

    assert pr.compara(n("a", 1.0) + n("b", 2.0), 0, "a", "b") == pytest.approx((50, 50, 50))


# --- Las versiones -------------------------------------------------------------------------------------------------------------

def test_por_ventana_reparte_entre_los_dos_anios():
    sale = ve.por_ventana({2000: 4.0, 2001: 8.0}, d.mes(2000, 1), 13)
    assert sale[0] == 4.0 and sale[3] == pytest.approx(5.0)  # desde abril: nueve meses de 4 y tres de 8
    assert sale[12] == 8.0
    assert np.isnan(ve.por_ventana({2000: 4.0}, d.mes(2000, 2), 1)[0])


@pytest.fixture(scope="module")
def perdido(mundo):
    """Un nivel mensual con estación, que pierde 2 % por grado del mes y se recupera en cuanto se enfría."""
    icen, desde, largo, _ = mundo
    azar, x = np.random.default_rng(9), icen[desde:desde + largo]
    t = np.arange(largo)
    return 100 * np.exp(0.003 * t + 0.1 * np.sin(2 * np.pi * t / 12) - 0.02 * x + azar.normal(0, 0.002, largo)), x, icen


def test_mes_por_mes_y_la_cuenta_principal_dicen_lo_mismo(perdido):
    y, x, historia = perdido
    lento = ve.mes_por_mes(y, x, historia)
    assert lento[0] == pytest.approx(-2, abs=0.35)
    assert e.mide(e.crece(y), e.causas(x), e.ondas(len(x))).valor[0] == pytest.approx(-2, abs=0.35)


def test_el_anio_que_viene_da_casi_nada_si_el_danio_es_de_hoy(perdido):
    y, x, _ = perdido
    assert abs(ve.anio_que_viene(e.crece(y), x)[0]) < 0.3
    adelantada = np.concatenate([x[12:], np.zeros(12)])  # una economía que se cae un año antes del calor
    assert ve.anio_que_viene(e.crece(100 * np.exp(-0.02 * adelantada)), x)[0] < -1


@pytest.mark.parametrize("p, viene, palabra", [(0.04, 0.0, "no se ve"), (0.03, 0.9, "asociación"), (0.03, -1.0, "se retira")])
def test_veredicto_en_el_borde(p, viene, palabra):
    assert ve.veredicto(ve.Dato(np.array([-1.0, -3.0, 9.0]), np.zeros((3, 2)), p, 300), (viene, 1.0)) == palabra


def test_calor_no_cuenta_el_frio():
    assert ve.calor(np.array([-2.0, 0.5, 1.5])).tolist() == [0, 0, 1]


# --- Insumo y producto ---------------------------------------------------------------------------------------------------------

def _hoja(compras, produccion, valor, hace=None):
    """La forma de la hoja del INEI, con tres actividades."""
    n, codigos = len(compras), ["001001", "002001", "003001"]
    vacia = [None] * (13 + n)
    cabeza = [None, "Codigo", "Descripción", "Producción", *[None] * 6, "Total Oferta", "Codigo", "Descripción", *codigos]
    cuerpo = [[i + 1, c, "", h, *[None] * 7, c, "", *compras[i]] for i, (c, h) in enumerate(zip(codigos, hace or produccion))]
    for f in cuerpo:
        f[11:13] = [f[1], ""]
        del f[13 + n:]
    impuestos = [[*[None] * 10, x, None, que, *[0] * n] for que, x in (("Derechos de Importacion", 1), ("Otros Impuestos Netos", 2), ("Iva No Deducible", 3))]
    pie = [[*[None] * 11, "B01", "", *valor], [*[None] * 11, "0P1", "", *produccion]]
    return [vacia] * 6 + [cabeza, vacia] + cuerpo + [vacia] + impuestos + pie


def test_lee_la_tabla():
    t = mi.lee(_hoja([[0, 50, None], [0, 0, 20], [10, 0, 0]], [100, 200, 40], [90, 150, 20]))
    assert t.compras.tolist() == [[0, 50, 0], [0, 0, 20], [10, 0, 0]]
    assert t.pbi == 90 + 150 + 20 + 6


def test_una_tabla_con_producciones_mezcladas_no_pasa():
    with pytest.raises(FuenteCambio, match="más de un producto"):
        mi.lee(_hoja([[0] * 3] * 3, [100, 200, 40], [1, 1, 1], hace=[100, 190, 50]))


def test_reparte_a_mano():
    """La primera pierde la mitad, 50. Le compraba 10 a la tercera por cada 100: esta vende 5 menos. La tercera le compraba 20 de cada 40 a la segunda: 2,5 menos.

    Hacia adelante: la mitad de lo suyo iba a la segunda, que pierde 25, y la segunda le daba 0,1 de lo suyo a la tercera: 2,5.
    """
    t = mi.Tabla(("a", "b", "c"), np.array([[0, 50, 0], [0, 0, 20], [10, 0, 0.0]]), np.array([100, 200, 40.0]), np.array([90, 150, 20.0]), 266.0)
    p = mi.reparte(t, {"a": -50})
    assert p.suya == pytest.approx(-45)
    assert p.por_compras == pytest.approx(-5 * 20 / 40 - 2.5 * 150 / 200)
    assert p.por_entregas == pytest.approx(-25 * 150 / 200 - 2.5 * 20 / 40)
    assert p.quienes["b"] == pytest.approx(-(2.5 + 25) * 0.75) and "a" not in p.quienes
