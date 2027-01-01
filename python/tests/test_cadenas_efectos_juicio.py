"""Las pruebas que se le hacen a un efecto y el vínculo del mayorista al consumidor, con datos inventados. Ningún número de aquí es de la realidad."""

from __future__ import annotations

import gzip
from datetime import date, timedelta

import pytest

np = pytest.importorskip("numpy")

from enso.cadenas import efectos as juicio  # noqa: E402
from enso.cadenas import efectos_azar as azar  # noqa: E402
from enso.cadenas import efectos_enlaces as enlaces  # noqa: E402
from enso.cadenas import efectos_lp as lp  # noqa: E402
from enso.cadenas import efectos_panel as panel  # noqa: E402
from enso.cadenas.pronostico_panel import DatosNoSirven  # noqa: E402

SEMANAS, LUGARES = 260, 6


def _encargo(efecto=-20.0, antes=0.0, solo_en=None, otro=0.0) -> juicio.Encargo:
    """Doce episodios de dos semanas. ``antes``: lo que ya pasaba tres semanas antes; ``solo_en``: el único episodio que tuvo efecto."""
    rng = np.random.default_rng(3)
    c = panel.calendario(2557, SEMANAS)
    llueve, pega = np.zeros((SEMANAS, LUGARES)), np.zeros((SEMANAS, LUGARES))
    casos = [juicio.Episodio(s, s + 1, (n % 6, (n + 2) % 6)) for n, s in enumerate(range(20, 250, 20))]
    for n, e in enumerate(casos):
        llueve[e.desde:e.hasta + 1, e.unidades] = 1
        pega[e.desde:e.hasta + 1, e.unidades] = solo_en is None or n == solo_en
    y = 100 + rng.normal(0, 3, (SEMANAS, LUGARES)) + efecto * pega
    y[:-3] += antes * llueve[3:]
    p = lp.Panel(y, llueve[:, :, None], np.ones_like(y), panel.fijos(c, LUGARES), np.arange(LUGARES))
    quieto = p._replace(resultado=100 + rng.normal(0, 3, y.shape) + otro * llueve)
    mezcla = lambda: np.roll(llueve[:, rng.permutation(LUGARES)], int(rng.integers(5, 250)), 0)[:, :, None]  # noqa: E731
    z = azar.sortea(azar.prepara(p, lp.tramos(p)), (mezcla() for _ in range(60)))
    return juicio.Encargo(p, {0: 0.5, 1: 0.5}, -1, z, casos, {"lo de fábrica": quieto}, {"otra fuente": p}, c.anio, [f"lugar {u}" for u in range(LUGARES)])


def _pruebas(e: juicio.Encargo) -> dict:
    return {x.id: x.pasa for x in juicio.examina(e, "semanas-0-1").pruebas}


@pytest.fixture(scope="module")
def bueno() -> juicio.Hallazgo:
    return juicio.examina(_encargo(), "semanas-0-1")


# --- La cifra y sus rangos -------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("nivel,libres,tabla", [(0.95, 1, 12.706), (0.95, 2, 4.303), (0.95, 4, 2.776), (0.80, 4, 1.533), (0.95, 30, 2.042)])
def test_la_t_de_student_es_la_de_la_tabla(nivel, libres, tabla):
    assert juicio.cuantil_t(nivel, libres) == pytest.approx(tabla, abs=5e-4)
    assert juicio.p_t(-tabla, libres) == pytest.approx(1 - nivel, abs=1e-4)


def test_se_publica_el_rango_mas_ancho_de_los_dos():
    m = lp.Medida(-10.0, 2.0)
    errores, del_azar = juicio.rango(m, 4), juicio.rango(m, 4, {0.80: 1.0, 0.95: 4.0})
    assert (errores.li95, errores.ls95) == pytest.approx((-15.553, -4.447), abs=1e-3)
    assert (del_azar.li95, del_azar.ls95) == (-18, -2) and del_azar.li80 == errores.li80
    assert errores.sin_cero() and not juicio.rango(m, 1).sin_cero()


def test_una_sola_regresion_devuelve_el_mismo_efecto():
    e = _encargo()
    sin_ruido = e.panel._replace(resultado=100 - 20 * e.panel.causa[:, :, 0] - 10 * np.vstack([np.zeros((1, LUGARES)), e.panel.causa[:-1, :, 0]]))
    assert lp.de_una_vez(sin_ruido, {"x": {0: 0.5, 1: 0.5}})["x"].valor == pytest.approx(-15)
    desde = lp.de_una_vez(sin_ruido._replace(desde=-1), {h: {h: 1.0} for h in (0, 1, 5)})
    assert {h: m.valor for h, m in desde.items()} == pytest.approx({0: -20, 1: -10, 5: 0}, abs=1e-9)


# --- Las pruebas, una que pasa y una que falla -----------------------------------------------------------------------------

def test_un_efecto_de_verdad_pasa_todas_y_aun_asi_no_se_llama_efecto(bueno):
    h = bueno
    assert {x.id: x.pasa for x in h.pruebas} == {"E1": True, "E2": True, "E3": True, "E4": True, "E5": True, "E6": True, "E7": None}
    # El promedio de −20 esa semana y 0 la siguiente.
    assert h.cifra.valor == pytest.approx(-10, abs=1) and h.cifra.li95 < h.cifra.li80 < h.cifra.valor < h.cifra.ls80 < h.cifra.ls95 < 0
    # Falta 2026 y la firma de quien valida.
    assert juicio.palabra(h, -1, True) == ("asociacion", True)
    assert juicio.palabra(h, -1, False) == ("asociacion", False) and juicio.palabra(h, 1, True) == ("asociacion", False)


def test_si_ya_pasaba_antes_de_la_causa_no_pasa():
    assert _pruebas(_encargo(antes=-15.0))["E2"] is False


def test_si_se_mueve_lo_que_no_debe_no_pasa():
    assert _pruebas(_encargo(otro=-12.0))["E3"] is False


def test_sin_efecto_el_azar_lo_dice():
    assert _pruebas(_encargo(efecto=0.0))["E4"] is False


def test_si_todo_viene_de_un_episodio_no_pasa():
    e = _encargo(efecto=-60.0, solo_en=4)
    h = juicio.examina(e, "semanas-0-1")
    assert {x.id: x.pasa for x in h.pruebas}["E5"] is False
    assert "episodio 5" in juicio.se_apoya_en_uno(h.cifra.valor, h.sin_uno) and "episodio 2" not in juicio.se_apoya_en_uno(h.cifra.valor, h.sin_uno)


def test_si_la_otra_fuente_da_otra_cosa_no_pasa():
    e = _encargo()
    assert _pruebas(e._replace(otros={"otra fuente": e.panel._replace(resultado=e.panel.resultado + 60 * e.panel.causa[:, :, 0])}))["E6"] is False


def test_con_tres_episodios_no_hay_dato_y_con_siete_no_es_candidato(bueno):
    assert juicio.palabra(bueno._replace(episodios=3), -1, True) == ("sin-dato", False)
    e = _encargo()
    siete = juicio.examina(e._replace(episodios=e.episodios[:7]), "semanas-0-1")
    assert juicio.palabra(siete, -1, True) == ("asociacion", False)


def test_chico_pide_menos_de_un_tercio_y_un_rango_que_deje_fuera_el_efecto():
    assert juicio.quieto(juicio.Rango(3, 1, 5, 0, 6), 10) is True and juicio.quieto(juicio.Rango(-3, -5, -1, -6, 0), 10) is True
    assert juicio.quieto(juicio.Rango(4, 3, 5, 2, 6), 10) is False, "se movió más de un tercio"
    assert juicio.quieto(juicio.Rango(1, -8, 10, -12, 14), 10) is None, "no vería ni el efecto entero"
    assert juicio.quieto(juicio.Rango(0, -2, 2, -3.4, 3.4), 10) is None and juicio.quieto(juicio.Rango(0, -2, 2, -3.3, 3.3), 10) is True, "el corte es ver un tercio"
    assert juicio.quieto(juicio.Rango(9, 5, 13, 2, 16), -10) is False, "ancho, pero se movió"


def test_de_otra_manera_tiene_que_verse_y_quedar_entre_la_mitad_y_el_doble():
    """Antes bastaba con que los dos rangos se tocaran: un cero ancho pasaba."""
    de = juicio.coincide
    assert de(juicio.Rango(-8, -10, -6, -12, -4), -10) is True and de(juicio.Rango(-5, -6, -4, -7, -3), -10) is True and de(juicio.Rango(-20, -22, -18, -24, -16), -10) is True
    assert de(juicio.Rango(-4.9, -6, -4, -7, -3), -10) is False, "menos de la mitad"
    assert de(juicio.Rango(-20.1, -22, -18, -24, -16), -10) is False, "más del doble"
    assert de(juicio.Rango(8, 6, 10, 4, 12), -10) is False, "al revés"
    assert de(juicio.Rango(-1, -3, 1, -5, 3), -10) is False, "con la mitad se habría visto, y no se ve"
    assert de(juicio.Rango(-1, -4, 2, -6, 4), -10) is None and de(juicio.Rango(-6, -10, -2, -13, 1), -10) is None, "tan ancho que con la mitad tampoco se vería"


def test_una_prueba_que_no_dice_nada_no_cuenta_como_pasada():
    assert [juicio._todos(x) for x in ([True, True], [True, None], [None, False], [])] == [True, None, False, None]


def test_se_apoya_en_uno_si_sin_el_cambia_de_signo_o_se_va_mas_de_la_mitad():
    assert juicio.se_apoya_en_uno(-10, {"a": -4.9, "b": -5.1, "c": 1, "d": -14.9, "e": -15.1}) == ["a", "c", "e"]


def test_la_causa_escondida_se_cuenta_por_episodio():
    # Con t = 3 y 10 episodios, f = 1: (√5 − 1) / 2.
    assert juicio.confusor(lp.Medida(6, 2), 10) == pytest.approx(0.618, abs=1e-3)
    assert juicio.confusor(lp.Medida(6, 2), 1000) < 0.1


def test_holm_cuenta_tambien_las_que_faltan_estimar():
    assert juicio.holm({"a": 0.006, "b": 0.007, "c": 0.008}, 8) == {"a": True, "b": True, "c": True}
    assert juicio.holm({"a": 0.0063, "b": 0.0001}, 8) == {"a": True, "b": True}
    assert juicio.holm({"a": 0.0063}, 8) == {"a": False}
    assert juicio.holm({"a": 0.02, "b": 0.001, "c": 0.0001}, 8) == {"a": False, "b": True, "c": True}
    # La segunda sola pasaría (0,021 · 2), pero la primera ya falló.
    assert juicio.holm({"a": 0.020, "b": 0.021}, 3) == {"a": False, "b": False}


# --- Del mayorista al consumidor -------------------------------------------------------------------------------------------

def _escribe(ruta, filas):
    with gzip.open(ruta, "wt", encoding="utf-8") as f:
        f.write("serie,lugar,fecha,valor,publicado\n")
        f.writelines(f"{s},{lugar},{d},{v:.6f},{d}\n" for s, lugar, d, v in filas)


def _visitado(serie, lugar, por_semana):
    """El precio de la semana, los tres días de visita."""
    return [(serie, lugar, date(2019, 1, 7) + timedelta(weeks=s, days=k), v) for s, v in enumerate(por_semana) for k in enlaces.VISITAS]


@pytest.fixture(scope="module")
def carpeta(tmp_path_factory):
    """El mayorista sube de golpe y baja despacio. La tienda pasa toda el alza y la mitad de la baja, la mitad esa semana y el resto la siguiente."""
    datos, rng = tmp_path_factory.mktemp("datos"), np.random.default_rng(5)
    semanas = panel.calendario(2557, 364).mes.size
    salto = (rng.random((semanas, 5)) < 0.08) * rng.uniform(0.5, 1.5, (semanas, 5))
    mayor = np.full((semanas, 5), 3.0)
    for s in range(1, semanas):
        mayor[s] = 3 + 0.8 * (mayor[s - 1] - 3) + salto[s]
    d = np.diff(mayor, axis=0, prepend=mayor[:1])
    pasa = np.maximum(d, 0) + 0.5 * np.minimum(d, 0)
    tienda = 40 + np.cumsum(0.5 * pasa + 0.5 * np.vstack([np.zeros((1, 5)), pasa[:-1]]), axis=0)
    parejas = list(enumerate(enlaces.PAREJAS.values()))
    _escribe(datos / "siea-precio-lima.csv.gz", [f for u, (_, x) in parejas for f in _visitado(f"precio-mayor.{x}", "lima-mayor", mayor[:, u])])
    consumidor = [f for u, (x, _) in parejas for lugar, mas in (("15", 0), ("07", 1)) for f in _visitado(f"precio-consumidor.{x}", lugar, tienda[:, u] + mas)]
    _escribe(datos / "siea-precio-ciudad.csv.gz", consumidor)
    return datos


@pytest.mark.parametrize("bajas,solo,pasa", [(False, None, 1.0), (True, None, 0.5), (False, "tomate", 1.0), (True, "papa", 0.5)])
def test_devuelve_cuanto_pasa_de_un_alza_y_de_una_baja(carpeta, bajas, solo, pasa):
    """Las dos con el mismo signo: soles que sube por cada sol que sube, y soles que baja por cada sol que baja."""
    e = enlaces.encargo_precios(carpeta, bajas, azar.Azar((), np.empty((0, 0)), np.empty((0, 0))), solo)
    # La tolerancia es la de los cambios de mes: el efecto fijo de estación los quita solo en promedio.
    assert juicio.mide(e.panel, e.medida).valor == pytest.approx(pasa, abs=0.02)
    assert juicio.mide(e.panel, {0: 1.0}).valor == pytest.approx(pasa / 2, abs=0.02)
    otros, puesto = e.placebos["los otros cuatro alimentos"], enlaces.precios(carpeta, bajas, solo).consumidor["Lima"]
    assert otros.resultado == pytest.approx(enlaces.otros_frescos(puesto)) and len(otros.fijos) == 2, "sin la semana: con ella sale menos un cuarto del efecto"


@pytest.mark.parametrize("bajas", [False, True])
def test_el_puesto_de_los_otros_no_sigue_al_mayorista_de_uno(carpeta, bajas):
    """Cada precio se inventó aparte. Con los cinco juntos: uno solo, en 364 semanas, cae fuera del rango por azar demasiadas veces."""
    otros = enlaces.encargo_precios(carpeta, bajas, azar.Azar((), np.empty((0, 0)), np.empty((0, 0)))).placebos["los otros cuatro alimentos"]
    r = juicio.rango(juicio.mide(otros, {enlaces.SEMANA: 1.0}), juicio.libres_de(otros))
    assert r.li95 <= 0 <= r.ls95


def _dicen(previas=None, sobresalen=(), placebos=None) -> dict:
    """Las pruebas de una cuenta hecha a mano: un efecto de −10 visto en doce episodios."""
    firme = juicio.Rango(-10, -12, -8, -13, -7)
    nada = juicio.Rango(0, -1, 1, -2, 2)
    c = juicio._Cuenta(lp.Medida(-10, 1.5), firme, previas or nada, list(sobresalen), {"a": -9, "b": -11}, {"otra": firme}, {"lo quieto": nada} if placebos is None else placebos, 0.01)
    return {x.id: x for x in juicio._pruebas(_encargo()._replace(episodios=[None] * 12), c)}


def test_una_semana_previa_que_sobresale_basta_para_fallar_aunque_el_promedio_este_quieto():
    assert (_dicen()["E2"].pasa, _dicen(sobresalen=[-3])["E2"].pasa) == (True, False)
    assert _dicen(previas=juicio.Rango(0, -3, 3, -5, 5))["E2"].pasa is None, "no vería un tercio de −10"


def test_sin_nada_quieto_que_mirar_se_dice_y_no_cuenta():
    sin = _dicen(placebos={})["E3"]
    assert sin.pasa is None and sin.que == "lo que no debe moverse: no hay con qué probarlo" and _dicen()["E3"].pasa is True


def test_los_otros_cuatro_llevan_el_vaiven_del_que_reemplazan():
    puesto = np.array([[1.0, 10, 100], [2, 10, 100], [2, 30, 100], [2, 30, 400]])
    v = np.std(np.diff(puesto, axis=0), axis=0)
    sale = enlaces.otros_frescos(puesto)
    assert sale[3] - sale[2] == pytest.approx([300 / v[2] / 2 * v[0], 300 / v[2] / 2 * v[1], 0]) and sale[1] - sale[0] == pytest.approx([0, v[1] / v[0] / 2, v[2] / v[0] / 2])


def test_un_alimento_solo_no_mira_a_los_demas(carpeta):
    p = enlaces.precios(carpeta, False, "limon").panel
    assert (p.peso > 0).any(0).tolist() == [False, False, True, False, False]
    assert juicio.libres_de(p) == 7  # ocho campañas


def test_las_visitas_son_lunes_miercoles_y_viernes_y_un_dia_sin_precio_lleva_el_ultimo():
    cubo = np.array([[1, 2, 3, 4, 5, 6, 7], [np.nan, 9, np.nan, 11, 12, 13, 14.0]])
    v = type("V", (), {"primera": 0, "dias": lambda self, s, lugar: cubo})()
    m = enlaces.Muestra(0, 2, None)
    assert enlaces._visitas(v, [("x", "y")], m, True)[:, 0].tolist() == [1, 3, 5, 7, 9, 12]
    assert np.isnan(enlaces._visitas(v, [("x", "y")], m, False)[3, 0])


def test_alza_menos_baja_es_la_diferencia(carpeta):
    assert {h: r.valor for h, r in enlaces.suben_y_bajan(carpeta).items()} == pytest.approx({1: 0.5, 3: 0.5, 6: 0.5}, abs=0.03)


def test_por_dias_cuenta_visitas(carpeta):
    dias = enlaces.por_dias(carpeta, False)
    assert list(dias)[:5] == [0, 2, 5, 7, 9]
    # Medio sol el mismo lunes y el otro medio el lunes siguiente.
    assert [dias[d].valor for d in (0, 5, 7, 14)] == pytest.approx([0.5, 0.5, 1, 1], abs=0.03)
    assert enlaces.por_dias(carpeta, True)[7].valor == pytest.approx(0.5, abs=0.03)


def test_cada_alimento_cuenta_sus_saltos_y_juntos_valen_los_del_que_menos_tiene():
    mayor = np.full((40, 2), 10.0)
    mayor[5:, 0], mayor[20:, 0], mayor[7:, 1] = 11.0, 12.2, 10.9
    alzas = enlaces._saltos(mayor, False)
    assert [(x.desde, x.hasta, x.unidades) for x in alzas[0]] == [(5, 5, (0,)), (20, 20, (0,))] and alzas[1] == []


def test_otras_campanias_mueve_campanias_enteras_de_cada_alimento():
    campania = np.repeat([1, 2, 3, 4, 5], [25, 52, 52, 53, 26])
    causa = (campania[:, None, None] * 10 + np.arange(3)[None, :, None]) * 1.0
    for semilla in range(10):
        sale = enlaces.otras_campanias(causa, campania, np.random.default_rng(semilla))
        assert (sale[:, :, 0] % 10 == np.arange(3)).all()
        assert (sale[:, :, 0] // 10 != campania[:, None]).all()
        assert all(len(np.unique(sale[campania == k, u, 0])) == 1 for k in range(1, 6) for u in range(3))


def test_la_ultima_semana_del_anio_esta_entera_aunque_la_serie_traiga_un_solo_dia(tmp_path):
    """La lluvia trae una fecha por semana, la del lunes. Con la regla de «semana sin terminar» la última salía vacía, y con ella toda la comparación."""
    lluvia = ("lluvia.total.imerg", "1501")
    _escribe(tmp_path / "x.csv.gz", [(*lluvia, date(2025, 12, 15), 3.0), (*lluvia, date(2025, 12, 22), 7.0), (*lluvia, date(2025, 12, 29), 99.0), (*lluvia, date(2026, 1, 5), 99.0)])
    assert enlaces.lee_solo(tmp_path / "x.csv.gz", [lluvia]).de(*lluvia).tolist() == [3.0, 7.0]


def test_de_dos_versiones_de_un_dia_vale_la_ultima_aunque_se_publicara_despues(tmp_path):
    clave = ("ingreso.papa", "lima-mayor")
    with gzip.open(tmp_path / "x.csv.gz", "wt", encoding="utf-8") as f:
        f.write("serie,lugar,fecha,valor,publicado\n" + "".join(f"{clave[0]},{clave[1]},2025-12-{d},{v},{p}\n" for d in range(22, 29) for v, p in ((20, "2026-03-01"), (10, "2025-12-29"))))
    assert enlaces.lee_solo(tmp_path / "x.csv.gz", [clave]).de(*clave).tolist() == [140.0]


def test_una_serie_que_cambio_de_nombre_detiene_la_cuenta_y_2026_no_se_lee(tmp_path):
    _escribe(tmp_path / "x.csv.gz", [("precio-mayor.tomate", "15", date(2025, 12, 22), 2.0), ("precio-mayor.tomate", "15", date(2026, 1, 5), 99.0)])
    assert enlaces.lee_solo(tmp_path / "x.csv.gz", [("precio-mayor.tomate", "15")]).de("precio-mayor.tomate", "15").size == 1
    with pytest.raises(DatosNoSirven, match="marzano"):
        enlaces.lee_solo(tmp_path / "x.csv.gz", [("precio-mayor.tomate-marzano", "15")])
