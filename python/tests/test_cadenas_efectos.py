"""El estimador de los efectos, con datos inventados donde se conoce la respuesta. Ningún número de aquí es de la realidad."""

from __future__ import annotations

import pytest

np = pytest.importorskip("numpy")

from enso.cadenas import efectos_azar as azar  # noqa: E402
from enso.cadenas import efectos_lp as lp  # noqa: E402
from enso.cadenas import efectos_panel as panel  # noqa: E402

SEMANAS, LUGARES = 220, 6
#: Cae 20 la semana de la lluvia y 10 la siguiente; a las dos semanas llega de más lo que se guardó.
EFECTO = {0: -20.0, 1: -10.0, 2: 8.0}


def _panel(efecto=EFECTO, ruido=0.0, semilla=1, tras_la_lluvia=0.0, desde=None, estacion=30.0) -> lp.Panel:
    """Lluvia que se repite de una semana a otra, estación de cada lugar y golpes que todos comparten."""
    rng = np.random.default_rng(semilla)
    c = panel.calendario(2557, SEMANAS)
    llueve = np.zeros((SEMANAS, LUGARES))
    suelta = rng.random((SEMANAS, LUGARES)) < 0.06
    sigue = rng.random((SEMANAS, LUGARES)) < 0.5
    for s in range(SEMANAS):
        llueve[s] = suelta[s] | (sigue[s] & (llueve[s - 1] > 0) if s else False)
    moderada = (1 - llueve) * (rng.random((SEMANAS, LUGARES)) < 0.2)
    y = 100 + estacion * (np.sin(c.mes[:, None] + np.arange(LUGARES)) + (c.campania[:, None] - 2019) * np.arange(LUGARES)) + rng.normal(0, 25, (SEMANAS, 1))
    for h, v in efecto.items():
        y[h:] += v * llueve[:SEMANAS - h]
    y[:-3] += tras_la_lluvia * llueve[3:]
    y += 5 * moderada + rng.normal(0, 1, y.shape) * ruido
    return lp.Panel(y, np.stack([llueve, moderada], -1), np.ones_like(y), panel.fijos(c, LUGARES), np.arange(LUGARES) // 2, desde)


# --- El estimador ----------------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("rezagos", [(), lp.REZAGOS_RESULTADO])
def test_sin_ruido_devuelve_el_efecto_de_una_semana_aislada(rezagos):
    sale = {h: m.valor for h, m in lp.por_semana(lp.respuesta(_panel(), rezagos=rezagos)).items()}
    assert sale == pytest.approx({h: EFECTO.get(h, 0.0) for h in lp.HORIZONTES}, abs=1e-6)


def test_los_resumenes_son_el_promedio_de_0_y_1_la_suma_de_0_a_8_y_el_promedio_de_las_seis_previas():
    partes = {h: lp.Parte(h, float(10 ** (h + 6) if h < 0 else 2 ** h), np.eye(2), 4) for h in lp.HORIZONTES}
    assert {n: m.valor for n, m in lp.resumenes(partes).items()} == {"semanas-0-1": 1.5, "acumulado-0-8": 511, "previas": pytest.approx(111111 / 6)}


def test_si_algo_pasa_antes_de_la_lluvia_las_semanas_previas_lo_muestran():
    # Con los rezagos −1 a −4 del resultado esto saldría en cero y la prueba no serviría de nada.
    partes = lp.respuesta(_panel(tras_la_lluvia=-12.0))
    assert lp.por_semana(partes)[-3].valor == pytest.approx(-12, abs=1e-6)
    assert -6 < lp.resumenes(partes)["previas"].valor < -2  # una de seis, y la lluvia que sigue a la lluvia le suma


def test_medido_como_cambio_desde_la_semana_anterior_da_lo_mismo_y_esa_semana_no_cuenta_como_previa():
    # Sin estación: el cambio entre dos semanas de meses distintos lleva el salto de un mes al otro, que el efecto fijo solo quita en promedio.
    partes = lp.respuesta(_panel(desde=-1, estacion=0.0))
    sale = {h: m.valor for h, m in lp.por_semana(partes).items()}
    assert sale == pytest.approx({h: EFECTO.get(h, 0.0) for h in lp.HORIZONTES}, abs=1e-6)
    assert lp.por_semana(lp.respuesta(_panel(ruido=10, desde=-1)))[-1].valor == pytest.approx(0, abs=1e-9)
    antes = {h: lp.Parte(h, 0.0 if h == -1 else 10.0, np.eye(2), 4) for h in lp.PREVIAS}
    assert lp.resumenes(antes, desde=-1)["previas"].valor == 10 and lp.resumenes(antes)["previas"].valor == pytest.approx(50 / 6)


def test_una_causa_que_nunca_ocurre_detiene_la_cuenta():
    """Daba un cero exacto con un rango de cero a cero, y eso pasaba por «las dos fuentes coinciden»."""
    p = _panel()
    with pytest.raises(ValueError, match="no ocurre ninguna vez"):
        lp.respuesta(p._replace(causa=p.causa * [0, 1]))


def test_una_semana_sin_dato_se_queda_fuera_y_no_mueve_el_resultado():
    p = _panel()
    p.resultado[40:60, 2] = np.nan
    partes = lp.respuesta(p)
    assert partes[0].filas == (SEMANAS - lp.REZAGOS_CAUSA) * LUGARES - 20
    assert lp.por_semana(partes)[0].valor == pytest.approx(-20, abs=1e-6)


def test_el_peso_decide_a_que_lugar_se_parece_el_promedio():
    p = _panel(efecto={})
    solo = np.zeros(LUGARES)
    solo[0] = 1
    p.resultado[:] += -30 * p.causa[:, :, 0] * solo
    iguales = lp.por_semana(lp.respuesta(p))[0].valor
    pesa = lp.por_semana(lp.respuesta(p._replace(peso=np.where(solo, 20.0, 1.0) * np.ones_like(p.peso))))[0].valor
    assert -10 < iguales < 0 and pesa < 2 * iguales


def test_el_efecto_y_lo_que_aporta_cada_semana_coinciden_con_la_regresion_larga():
    """Otra cuenta, por otro camino: todas las columnas a la vez, sin quitar nada antes, y la primera despejada de las demás."""
    p = _panel(ruido=10)
    t = lp.tramo(p, 1)
    fijos = [(f[t.semana + 1, t.unidad][:, None] == np.unique(f)).astype(float) for f in p.fijos]
    otras = np.hstack([*fijos, lp.columnas_causa(p.causa, t)[:, 1:]])
    causa, y = p.causa[t.semana, t.unidad, 0], p.resultado[t.semana + 1, t.unidad]
    sola = causa - otras @ np.linalg.lstsq(otras, causa, rcond=None)[0]
    valor = sola @ y / (sola @ sola)
    todas = np.hstack([causa[:, None], otras])
    resto = y - todas @ np.linalg.lstsq(todas, y, rcond=None)[0]
    parte = lp.respuesta(p, {1: t})[1]
    assert parte.valor == pytest.approx(valor)
    libres = len(y) - np.linalg.matrix_rank(todas)
    suma = np.zeros_like(parte.aporte)
    np.add.at(suma, (t.semana, p.grupo[t.unidad]), sola * resto / (sola @ sola) * np.sqrt((len(y) - 1) / libres))
    assert parte.aporte == pytest.approx(suma, abs=1e-9)


def test_el_error_es_el_mayor_de_los_tres_y_la_suma_a_mano_coincide():
    # Dos semanas y dos grupos. Por semana: (3, 1); por grupo: (2, 2); por celda: 1, 2, 1, 0.
    aporte = np.array([[1.0, 2.0], [1.0, 0.0]])
    semana, grupo, celda = (9 + 1) * 2, (4 + 4) * 2, (1 + 4 + 1) * 3 / 2
    partes = {0: lp.Parte(0, 5.0, aporte, 4)}
    assert lp.junta(partes, {0: 1.0}).error == pytest.approx(np.sqrt(semana + grupo - celda))
    alternan = {0: lp.Parte(0, 5.0, np.array([[1.0, -1.0], [-1.0, 1.0]]), 4)}
    assert lp.junta(alternan, {0: 1.0}).error == 0


def test_el_error_de_una_suma_de_semanas_no_las_trata_como_sueltas():
    aporte = np.array([[1.0, 2.0], [3.0, -1.0]])
    partes = {h: lp.Parte(h, 1.0, aporte, 4) for h in (0, 1)}
    una, dos = lp.junta(partes, {0: 1.0}), lp.junta(partes, {0: 1.0, 1: 1.0})
    assert dos.valor == 2 and dos.error == pytest.approx(2 * una.error)


def test_el_rango_contiene_la_verdad_casi_siempre_y_el_error_no_es_enorme():
    aciertos, entre = [], []
    for semilla in range(40):
        p = _panel(ruido=10, semilla=semilla)
        m = lp.por_semana(lp.respuesta(p, lp.tramos(p, [0])))[0]
        aciertos.append(abs(m.valor + 20) < 4.30 * m.error)  # t de Student al 95 % con 3 grupos
        entre.append((m.valor + 20) / m.error)
    assert sum(aciertos) >= 36
    assert 0.5 < np.std(entre) < 1.5


@pytest.mark.parametrize("semanas,sale", [([3, 4, 9], [(3, 4), (9, 9)]), ([3, 4, 8], [(3, 8)]), ([], [])])
def test_un_episodio_termina_despues_de_cuatro_semanas_sin_la_causa(semanas, sale):
    hay = np.zeros(20, bool)
    hay[semanas] = True
    assert lp.episodios(hay) == sale


# --- El azar ---------------------------------------------------------------------------------------------------------------

def test_cada_campania_recibe_otra_entera_y_en_la_misma_epoca_del_anio():
    c = panel.calendario(575, 52 * 30)
    desde = 52 * 24 + 7
    for semilla in range(20):
        filas = azar.reparto(c.campania, desde, 52 * 30, np.random.default_rng(semilla))
        propias = c.campania[desde:]
        for k in np.unique(propias):
            otra = np.unique(c.campania[filas[propias == k]])
            assert len(otra) == 1 and otra[0] != k
        lejos = np.abs(c.dia_del_anio[filas] - c.dia_del_anio[desde:])
        assert np.minimum(lejos, 365 - lejos).max() <= 10


def test_una_campania_a_medias_no_se_presta():
    campania = np.repeat([1, 2, 3, 4], [30, 52, 53, 20])
    assert azar.donantes(campania) == [2, 3]


def _sorteos(valor, error) -> azar.Azar:
    return azar.Azar(("x",), np.array(valor, float)[:, None], np.array(error, float)[:, None])


def test_la_vara_el_p_y_lo_detectable_con_la_cuenta_a_mano():
    z = _sorteos([-4, -3, -2, -1, 0, 1, 2, 3, 4, 5], [1, 1, 1, 1, 1, 1, 1, 1, 1, 2])
    # En errores: 4, 3, 2, 1, 0, 1, 2, 3, 4 y 2,5. Solo dos llegan a 4.
    assert azar.vara(z, "x", nivel=0.2) == 4
    assert azar.p_valor(z, "x", -4) == pytest.approx(3 / 11)
    # Para bajar de −4 errores hace falta 4·error + valor: 0, 1, 2 ... 8 y 13; el 80 % pasa con 8.
    assert azar.detectable(z, "x", signo=-1, nivel=0.2, poder=0.8) == 8
    # Hacia arriba es 4·error − valor: 8, 7 ... 0 y 3.
    assert azar.detectable(z, "x", signo=1, nivel=0.2, poder=0.8) == 7


def test_la_vara_deja_pasar_al_azar_cinco_de_cada_cien():
    assert azar.vara(_sorteos(np.arange(1, 1001), np.ones(1000)), "x") == 951


def test_sumar_un_efecto_mueve_cada_sorteo_en_ese_efecto_y_no_toca_su_error():
    """Es lo que hace exacto a ``detectable``."""
    p = _panel(efecto={}, ruido=10)
    con = p._replace(resultado=p.resultado - 7 * p.causa[:, :, 0])
    sin_, suma = (azar.sortea(azar.prepara(q, lp.tramos(q)), iter([p.causa])) for q in (p, con))
    j = sin_.medidas.index("0")
    assert suma.valor[0, j] - sin_.valor[0, j] == pytest.approx(-7)
    assert suma.error[0, j] == pytest.approx(sin_.error[0, j])


def test_el_sorteo_con_la_causa_de_verdad_da_lo_mismo_que_estimar():
    p = _panel(ruido=10, desde=-1)
    ts = lp.tramos(p)
    z = azar.sortea(azar.prepara(p, ts), iter([p.causa]))
    directo = lp.resumenes(lp.respuesta(p, ts), p.desde)
    for n, m in directo.items():
        assert (z.valor[0, z.medidas.index(n)], z.error[0, z.medidas.index(n)]) == pytest.approx(tuple(m))


# --- De las tablas al panel ------------------------------------------------------------------------------------------------

def _dos_anios(valores_por_anio):
    c = panel.calendario(2557, 52 * 3)  # 2019 a 2021
    t = np.array([[valores_por_anio[a - 2019]] for a in c.anio], float)
    return c, t


def test_lo_normal_de_un_anio_sale_de_los_otros():
    c, t = _dos_anios([10, 20, 60])
    n = panel.normal(t, c)
    # Cada semana pesa igual: 15 si los dos eneros tienen las mismas, hasta 15,6 si uno tiene cinco y el otro cuatro.
    assert n[c.anio == 2021, 0] == pytest.approx(15, abs=0.6) and n[c.anio == 2019, 0] == pytest.approx(40, abs=2.5)
    assert panel.porcentaje(t, n)[c.anio == 2021, 0] == pytest.approx(60 / n[c.anio == 2021, 0] * 100)


def test_un_mes_en_que_el_lugar_casi_no_manda_no_entra():
    c, _ = _dos_anios([1, 1, 1])
    t = np.where(c.mes == 2, 9.0, 100.0)[:, None]
    n = panel.normal(t, c)
    assert np.isnan(n[c.mes == 2]).all() and np.isfinite(n[c.mes != 2]).all()


def test_las_partes_solo_miran_anios_anteriores():
    c, t = _dos_anios([10, 30, 999])
    p = panel.partes(t, np.full(len(t), 100.0), c)[:, 0]
    assert p[c.anio <= 2020] == pytest.approx(0.1)  # el primer año lleva las suyas
    assert 0.1 < p[c.anio == 2021].mean() < 0.3 and p[c.anio == 2021].max() < 0.31


def test_la_exposicion_suma_las_partes_de_los_lugares_con_lluvia():
    parte = np.array([[0.5, 0.3]])
    categoria = np.array([[[1, 0], [0, 1]]], float)
    assert panel.exposicion(parte, categoria).tolist() == [[0.5, 0.3]]


def test_muy_lluviosa_pide_percentil_y_cantidad_y_lo_demas_va_aparte():
    c = panel.calendario(1096, 52 * 30)  # 1991 en adelante
    lluvia = np.tile(np.arange(len(c.mes), dtype=float)[:, None] % 97, (1, 2))
    dano = np.array([0.0, 1000.0])
    cat = panel.categorias(lluvia, dano, c)
    referencia = (c.anio >= 1991) & (c.anio <= 2020)
    assert cat[referencia, 0, 0].mean() == pytest.approx(0.05, abs=0.02)
    assert cat[:, 1, 0].sum() == 0 and cat[referencia, 1, 1].mean() == pytest.approx(0.25, abs=0.03)
    assert (cat.sum(-1) <= 1).all()


@pytest.mark.parametrize("hueco,dano", [(True, 30.0), (False, np.nan)])
def test_sin_dato_de_lluvia_o_de_dano_no_se_dice_que_estuvo_seco(hueco, dano):
    mm = np.ones((SEMANAS, 1))
    mm[-1] = np.nan if hueco else 1
    with pytest.raises(ValueError, match="faltan"):
        panel.categorias(mm, np.array([dano]), panel.calendario(2557, SEMANAS))


def test_en_el_desierto_una_llovizna_no_cuenta():
    c = panel.calendario(1096, 52 * 30)
    lluvia = np.zeros((len(c.mes), 1))
    lluvia[::40] = 4.9
    assert panel.categorias(lluvia, np.zeros(1), c)[:, 0, 0].sum() == 0


def test_una_semana_es_del_mes_de_su_jueves_y_la_campania_empieza_en_julio():
    c = panel.calendario(2556, 30)  # lunes 31 de diciembre de 2018
    assert (c.mes[0], c.anio[0], c.campania[0]) == (1, 2019, 2019)
    assert set(c.campania[c.mes >= 7]) == {2020} and set(c.campania[c.mes <= 6]) == {2019}
