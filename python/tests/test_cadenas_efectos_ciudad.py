"""Cuánto sube la comida en la ciudad que queda detrás de un corte, en ciudades inventadas donde se sabe la verdad."""

import gzip
import json
import math
from datetime import date

import pytest

np = pytest.importorskip("numpy")

from enso.cadenas import efectos_ciudad as ciudad  # noqa: E402
from enso.cadenas import efectos_cortes as cortes  # noqa: E402
from enso.cadenas.efectos import Hallazgo, Prueba, Rango, se_apoya_en_uno  # noqa: E402
from enso.cadenas.pronostico_panel import DatosNoSirven, semana_de  # noqa: E402

CIUDADES, ALIMENTOS, SEMANAS = 16, 3, 364
PRIMERA = semana_de(date(2019, 1, 7))
DESDE = PRIMERA - semana_de(cortes.DESDE)
LARGO = semana_de(cortes.HASTA) + 1 - semana_de(cortes.DESDE)
REGION = np.arange(CIUDADES) // 8


def _cortes() -> np.ndarray:
    """Cada 9 semanas o más empieza un corte que deja detrás a tres ciudades de una región, distintas cada vez."""
    rng, sale, s = np.random.default_rng(4), np.zeros((LARGO, CIUDADES), bool), 10
    while s < LARGO:
        sale[s:s + 2, rng.choice(np.flatnonzero(REGION == rng.integers(2)), 3, replace=False)] = True
        s += int(rng.integers(9, 16))
    return sale


CORTE = _cortes()
PROPIO = CORTE[DESDE:DESDE + SEMANAS]


def _mercado(mueve: np.ndarray, ruido: float = 0.01) -> ciudad.Ciudades:
    """``mueve``: (semana, ciudad), en logaritmo, encima de un alza del país y del vaivén de cada alimento en cada ciudad."""
    rng = np.random.default_rng(5)
    pais = np.cumsum(rng.normal(0, 0.03, (SEMANAS, 1, ALIMENTOS)), 0)
    return ciudad.Ciudades(tuple(f"c{n}" for n in range(CIUDADES)), pais + rng.normal(0, ruido, (SEMANAS, CIUDADES, ALIMENTOS)) + mueve[:, :, None],
                           np.where(REGION[:, None] == REGION, 200.0, 900.0))


def _en(semanas: range, cuanto: float, toda_la_region: bool = False, cuales: np.ndarray = PROPIO) -> np.ndarray:
    """Se mueve ``cuanto`` en esas semanas contadas desde cada comienzo."""
    sale = np.zeros((SEMANAS, CIUDADES))
    for s, c in ciudad.comienzos(cuales):
        for h in semanas:
            if 0 <= s + h < SEMANAS:
                sale[s + h, REGION == REGION[c] if toda_la_region else c] = cuanto
    return sale


def _mide(mueve: np.ndarray, corte: np.ndarray = CORTE, veces: int = 60) -> ciudad.Medido:
    v, ajena = ciudad.Vias(corte, corte, np.zeros_like(corte)), [(c + 8) % CIUDADES for c in range(CIUDADES)]
    v.sin_otra_ruta[:, ::2] = True
    t = ciudad.Todo(_mercado(mueve), ajena, v, v, PRIMERA, DESDE)
    return ciudad.mide(t.ciudades, t.suyas()[0], ajena, t.suyas()[1], PRIMERA, ciudad.sorteo(t, 7, veces))


def _pasan(m: ciudad.Medido) -> dict:
    return {p.id: p.pasa for p in m.hallazgo.pruebas}


@pytest.fixture(scope="module")
def sube() -> ciudad.Medido:
    return _mide(_en(range(2), math.log(1.08)), veces=300)


# --- La cuenta -------------------------------------------------------------------------------------------------------------

def test_un_corte_cuenta_si_empieza_tras_seis_semanas_libres_y_fue_en_otro_departamento():
    corte = np.zeros((30, 3), bool)
    corte[[8, 9, 15, 22], 0] = corte[3, 1] = corte[29, 2] = corte[10, 2] = True
    assert ciudad.comienzos(corte) == [(8, 0), (10, 2), (22, 0)], "9 sigue a 8; 15 llega a las seis semanas de 9 sin que pasen; 3 no tiene seis antes; 29 no tiene después"
    en_otro = np.zeros_like(corte)
    en_otro[[9, 22], 0] = True
    assert ciudad.comienzos(corte, en_otro) == [(22, 0)], "la 9 no es un comienzo aunque sea en otro departamento"


def test_la_cifra_es_lo_que_subio_de_mas(sube):
    h = sube.hallazgo
    assert h.cifra.valor == pytest.approx(8, abs=0.7) and h.cifra.li95 > 5
    assert _pasan(sube) == dict.fromkeys(("E1", "E2", "E3", "E4", "E5", "E6", "E7"), True)
    assert h.curva[1].valor == pytest.approx(8, abs=1) and abs(h.curva[3].valor) < 1.5, "a la tercera semana ya volvió"
    assert abs(sube.sin_otra_ruta.valor) < 1.5, "sube igual con otra ruta que sin otra"


def test_sin_efecto_no_hay_nada():
    m = _mide(np.zeros((SEMANAS, CIUDADES)))
    assert abs(m.hallazgo.cifra.valor) < 0.8 and _pasan(m)["E4"] is False and _pasan(m)["E7"] is False


def test_un_alza_de_toda_la_region_engana_a_la_cifra_y_las_vecinas_la_descubren():
    """Es la objeción de Métodos: sube todo el sur, y por eso protesta el sur. Contra el país entero parece un efecto."""
    m = _mide(_en(range(6), math.log(1.08), toda_la_region=True))
    assert m.hallazgo.cifra.valor > 2 and m.hallazgo.p_azar < 0.05, "si no engañara, esta prueba no diría nada"
    assert abs(m.hallazgo.otros["vecinas con la vía abierta"].valor) < 0.8 and _pasan(m)["E6"] is False


def test_si_ya_venia_subiendo_no_pasa():
    for antes in (range(-2, 2), range(-1, 2)):
        assert _pasan(_mide(_en(antes, math.log(1.15))))["E2"] is False
    poco = _mide(_en(range(2), math.log(1.08)) + _en(range(-1, 0), 0.035))
    assert poco.previas["previas"].valor < poco.hallazgo.cifra.valor / 3 < poco.previas["justo antes"].valor and _pasan(poco)["E2"] is False, "basta la última semana"


def test_si_solo_bajan_las_demas_tampoco():
    """Lo que no pasó se vendió barato en otro lado: la diferencia crece y en la ciudad no subió nada."""
    hay = (PROPIO | np.vstack([PROPIO[:1], PROPIO[:-1]])).any(1, keepdims=True)
    m = _mide(np.where(hay & ~PROPIO, -0.08, 0.0))
    assert m.hallazgo.cifra.valor > 4 and abs(m.hallazgo.otros["sin restar"].valor) < 2 and _pasan(m)["E6"] is False


def test_un_solo_episodio_no_basta():
    uno = CORTE.copy()
    uno[DESDE + 60:DESDE + SEMANAS] = False
    m = _mide(_en(range(2), math.log(1.08), cuales=uno[DESDE:DESDE + SEMANAS]), uno)
    assert m.hallazgo.episodios < 8 and _pasan(m)["E1"] is False


def test_hacen_falta_ocho_con_que_comparar_y_dos_vecinas():
    x, corte = _mercado(np.zeros((SEMANAS, CIUDADES))), np.zeros((SEMANAS, CIUDADES), bool)
    corte[50, :8] = True
    assert np.isfinite(ciudad.cambio(x, corte, (50, 0))) and math.isnan(ciudad.cambio(x, corte, (50, 0), vecinas=True)), "quedan ocho, ninguna de su región"
    corte[50, 1] = False
    assert math.isnan(ciudad.cambio(x, corte, (50, 0), vecinas=True)), "una sola vecina no es una región"
    corte[50, 2] = False
    assert np.isfinite(ciudad.cambio(x, corte, (50, 0), vecinas=True))
    corte[50, 1:3] = corte[49, 8] = True
    assert math.isnan(ciudad.cambio(x, corte, (50, 0))), "una que tuvo corte la semana de antes no sirve para comparar"


def test_contra_quien_se_compara():
    """Suben 30 % las de la otra región y 10 % una vecina; la propia, 20 %, y no entra en su propia vara aunque esté libre."""
    sube = np.zeros((SEMANAS, CIUDADES))
    sube[50:52, 8:], sube[50:52, 1], sube[50:52, 0] = 0.3, 0.1, 0.2
    x, libre = _mercado(sube, 0), np.zeros((SEMANAS, CIUDADES), bool)
    assert ciudad.cambio(x, libre, (50, 0)) == pytest.approx(0.2 - (8 * 0.3 + 0.1) / 15)
    assert ciudad.cambio(x, libre, (50, 0), vecinas=True) == pytest.approx(0.2 - 0.1 / 7)
    assert ciudad.cambio(x, libre, (50, 0), cercanas=2) == pytest.approx(0.2 - 0.1 / 2)


def test_la_semana_de_justo_antes_se_mira_aparte():
    v = ciudad.Vias(PROPIO, PROPIO, PROPIO)
    sale = ciudad.todo(_mercado(_en(range(-1, 0), 0.06), 0), v, [None] * CIUDADES, v)
    assert sale["justo antes"] == pytest.approx(100 * math.expm1(0.06), abs=0.01) and sale["previas"] == pytest.approx(100 * math.expm1(0.03), abs=0.01)
    assert sale["cifra"] == pytest.approx(100 * math.expm1(-0.03), abs=0.01) and sale["sin la última semana"] == pytest.approx(0, abs=0.01)


def test_se_compara_con_el_centro_del_azar_y_no_con_cero():
    """Si las protestas caen siempre en meses en que ahí todo sube 3 %, ese 3 % no es del corte."""
    v = ciudad.Vias(PROPIO, PROPIO, PROPIO)
    x, ajena = _mercado(_en(range(2), math.log(1.08))), [None] * CIUDADES
    ruido = np.random.default_rng(3).normal(3, 0.3, 200)
    m = ciudad.mide(x, v, ajena, v, PRIMERA, {k: ruido for k in ciudad.todo(x, v, ajena, v)})
    assert m.hallazgo.cifra.valor == pytest.approx(5, abs=0.5) and m.por_episodio == pytest.approx(5, abs=0.5)
    assert all(abs(s - 5) < 1 for s in m.hallazgo.sin_uno.values()) and m.hallazgo.otros["sin restar"].valor == pytest.approx(5, abs=1)


def test_cada_episodio_cuenta_una_vez():
    """Tres paros con seis ciudades y +20 %, y doce cortes de una ciudad y nada: por ciudades es 11 %, por episodios 4 %. Ningún paro solo hace la diferencia."""
    corte, sube = np.zeros((SEMANAS, CIUDADES), bool), np.zeros((SEMANAS, CIUDADES))
    for s in (20, 135, 255):
        corte[s, :6], sube[s:s + 2, :6] = True, math.log(1.2)
    for n in range(12):
        corte[40 + 20 * n + 10 * (n % 2), 6 + n % 4] = True
    v, x = ciudad.Vias(corte, corte, corte), _mercado(sube)
    cero = {k: np.random.default_rng(3).normal(0, 0.3, 200) for k in ciudad.todo(x, v, [None] * CIUDADES, v)}
    m = ciudad.mide(x, v, [None] * CIUDADES, v, PRIMERA, cero)
    assert m.hallazgo.cifra.valor == pytest.approx(11.5, abs=1) and m.por_episodio == pytest.approx(3.7, abs=1) and m.hallazgo.episodios == 15
    assert not se_apoya_en_uno(m.hallazgo.cifra.valor, m.hallazgo.sin_uno) and _pasan(m)["E5"] is False


def test_el_caso_cuenta_a_todas_las_bloqueadas_y_no_solo_a_las_que_subieron():
    """c0 va de 12 a 40 % sobre lo usual, de octubre de 2022 a enero de 2023, y a 5 % en el enero de 2021; c1 no sube; c2 calla. El país se mueve igual para todas."""
    semana, corte, sube = (lambda a, m, d: semana_de(date(a, m, d)) - PRIMERA), np.zeros((SEMANAS, CIUDADES), bool), np.zeros((SEMANAS, CIUDADES))
    corte[semana(2022, 12, 5):semana(2022, 12, 5) + 5, :3] = True
    corte[semana(2022, 12, 5):semana(2022, 12, 5) + 4, 3] = corte[semana(2023, 2, 6):semana(2023, 2, 6) + 6, 4] = True
    sube[semana(2023, 1, 9):semana(2023, 1, 23) + 1, 0], sube[semana(2021, 1, 9):semana(2021, 1, 23) + 1, 0] = math.log(1.4), math.log(1.05)
    sube[semana(2022, 10, 3):semana(2022, 10, 31) + 1, 0] = math.log(1.12)
    x = _mercado(sube, 0)
    x = x._replace(precio=np.repeat(x.precio, 3, 2))
    x.precio[semana(2023, 1, 9):semana(2023, 1, 23) + 1, 2] = np.nan
    x.precio[semana(2023, 1, 9):semana(2023, 1, 23) + 1, 1, :2] = np.nan
    x.precio[semana(2021, 1, 9):semana(2021, 1, 23) + 1, 1, :3] = np.nan
    dice, callan, quietas = ciudad.caso_del_sur(x, corte, PRIMERA, ("c5", "c6"))
    assert [*dice] == ["c0", "c1"] and callan == ["c2"] and quietas == [], "c3 tuvo cuatro semanas; c4, seis, pero en febrero"
    assert dice["c0"].sube == pytest.approx(25) and (dice["c0"].suben, dice["c0"].de) == (9, 9) and dice["c0"].otros_anios == pytest.approx({2020: 0, 2021: 5, 2022: 0, 2024: 0, 2025: 0})
    assert dice["c1"].sube == pytest.approx(0) and dice["c1"].de == 7 and 2021 not in dice["c1"].otros_anios, "con seis alimentos ese año no se compara"


def test_la_que_repite_el_precio_del_anio_de_antes_va_aparte_y_no_sirve_para_comparar():
    """c0 repite en 31 de las 51 semanas de antes y durante el bloqueo ya no; c1 repite todo el año y calla en enero; c3 solo se queda quieta durante el bloqueo, y eso no la saca. c5, con que se compara, también repite: queda c6, que sube 10 %."""
    semana, corte, x = (lambda a, m, d: semana_de(date(a, m, d)) - PRIMERA), np.zeros((SEMANAS, CIUDADES), bool), _mercado(np.zeros((SEMANAS, CIUDADES)), 0)
    bloqueo, enero = semana(2022, 12, 5), slice(semana(2023, 1, 9), semana(2023, 1, 23) + 1)
    corte[bloqueo:bloqueo + 5, :4] = True
    x = x._replace(precio=np.repeat(x.precio, 3, 2))
    for c, semanas in ((0, 32), (1, 52), (5, 52)):
        x.precio[bloqueo - semanas:bloqueo, c] = 1.0
    x.precio[bloqueo:bloqueo + 5, 3] = x.precio[bloqueo, 3]
    x.precio[enero, 1], x.precio[enero, 6] = np.nan, x.precio[enero, 6] + math.log(1.1)
    dice, callan, quietas = ciudad.caso_del_sur(x, corte, PRIMERA, ("c5", "c6"))
    assert ([*dice], callan, quietas) == (["c2", "c3"], ["c1"], ["c0"])
    assert dice["c2"].sube == pytest.approx(100 * (1 / 1.1 - 1)), "contra c6 sola"


def test_el_corte_corto_se_mide_sin_las_ciudades_que_repiten_su_precio():
    x = _mercado(np.zeros((SEMANAS, CIUDADES)))
    x.precio[:, 2] = 1.0
    sin = ciudad.sin_quietas(x)
    assert np.isnan(sin.precio[:, 2]).all() and np.array_equal(np.delete(sin.precio, 2, 1), np.delete(x.precio, 2, 1)) and np.isfinite(x.precio).all(), "y la tabla de antes no se toca: el bloqueo del sur la necesita"


def test_de_la_carpeta_sale_la_cifra_sin_las_quietas_y_el_bloqueo_con_todas(tmp_path, monkeypatch):
    """Las que repiten su precio no entran a la cifra corta, pero el bloqueo del sur tiene que poder nombrarlas."""
    x, v = _mercado(_en(range(2), 0.1)), ciudad.Vias(CORTE, CORTE, CORTE)
    x.precio[:, 15] = 1.0
    monkeypatch.setattr(ciudad, "junta", lambda datos: ciudad.Todo(x, [None] * CIUDADES, v, v, PRIMERA, DESDE))
    monkeypatch.setattr(ciudad, "sorteo", lambda t, semilla: {k: np.random.default_rng(1).normal(0, 1, 50) for k in ciudad.todo(t.ciudades, t.suyas()[0], t.ajena, t.suyas()[1])})
    monkeypatch.setattr(ciudad, "caso_del_sur", lambda de, corte, primera: ciudad.Bloqueadas({}, [], [n for n, p in zip(de.nombres, de.precio[0].sum(-1)) if p == ALIMENTOS]))
    assert ciudad.main(["datos", str(tmp_path / "sale.json")]) == 0
    sale = json.loads((tmp_path / "sale.json").read_text(encoding="utf-8"))
    assert sale["ciudades"] == CIUDADES - 1 and 15 not in {c for _, c in sale["casos"]} and sale["bloqueo_del_sur"]["quietas"] == ["c15"]
    assert sale["cifra"][0] == pytest.approx(10.5, abs=1.5)


def test_el_que_mas_sube_no_decide_el_caso():
    semana, corte, x = semana_de(date(2023, 1, 9)) - PRIMERA, np.zeros((SEMANAS, CIUDADES), bool), _mercado(np.zeros((SEMANAS, CIUDADES)), 0)
    corte[semana - 5:semana, 0] = True
    x = x._replace(precio=np.repeat(x.precio, 3, 2))
    x.precio[semana:semana + 3, 0, 4] += math.log(8)
    dice = ciudad.caso_del_sur(x, corte, PRIMERA, ("c5", "c6")).informan["c0"]
    assert dice.sube == pytest.approx(100 * math.expm1(math.log(8) / 9)) and dice.suben == 1 and dice.sin_el_mayor == pytest.approx(0)


# --- La palabra ------------------------------------------------------------------------------------------------------------

def _medido(valor=6.0, li95=4.0, previa=(0.5, 1.0), **pasa) -> ciudad.Medido:
    r = Rango(valor, li95, 2 * valor - li95, li95, 2 * valor - li95)
    pruebas = tuple(Prueba(k, "", pasa.get(k, True)) for k in ("E1", "E2", "E3", "E4", "E5", "E6", "E7"))
    antes = Rango(previa[0], 0, 0, previa[0] - previa[1], previa[0] + previa[1])
    return ciudad.Medido(Hallazgo(r, {}, antes, 0, 0, pruebas, 24, {}, {}, {}), r, r, valor, {"previas": antes}, (), ())


@pytest.mark.parametrize("m,pasa_2026,dice", [
    (_medido(), True, "efecto"), (_medido(), None, "asociacion"), (_medido(), False, "asociacion"),
    (_medido(E2=None), True, "asociacion"), (_medido(E2=False), True, "nada"),
    (_medido(E2=None, previa=(3.1, 4)), True, "nada"), (_medido(E2=None, previa=(-3.1, 4)), True, "nada"), (_medido(E2=None, previa=(2, 1)), True, "nada"),
    (_medido(E3=None), True, "nada"), (_medido(E5=False), True, "nada"), (_medido(E6=None), True, "nada"), (_medido(E1=False), True, "nada"),
    (_medido(E4=False), True, "no-se-ve"), (_medido(E7=False), True, "no-se-ve"), (_medido(li95=-0.1), True, "no-se-ve")])
def test_la_palabra_sigue_la_regla_escrita_antes_de_abrir(m, pasa_2026, dice):
    assert ciudad.palabra(m, pasa_2026) == dice


def test_con_pocos_casos_el_rango_es_mas_ancho():
    t = ciudad.Todo(_mercado(np.zeros((SEMANAS, CIUDADES))), [], *[ciudad.Vias(CORTE, CORTE, CORTE)] * 2, PRIMERA, DESDE)
    pocos, muchos = ciudad.ancho_de_un_anio(t, [(400, 1)]), ciudad.ancho_de_un_anio(t, [(400 + 3 * n, n) for n in range(8)])
    assert pocos == pytest.approx(1.96 * 100 * 0.01 / math.sqrt(3) * math.sqrt(1 + 1 / 15), rel=0.15) and muchos == pytest.approx(pocos / math.sqrt(8), rel=0.25)


def test_lo_que_falta_no_cuenta_como_cero():
    x, corte = _mercado(np.zeros((SEMANAS, CIUDADES)), 0), np.zeros((SEMANAS, CIUDADES), bool)
    corte[50, 0] = True
    x.precio[50:52, 0] += 0.1
    x.precio[:, 0, 1] = np.nan
    x.precio[50, 0, 2] = np.nan
    assert ciudad.cambio(x, corte, (50, 0)) == pytest.approx(0.1)
    x.precio[50:52, 0] = np.nan
    assert math.isnan(ciudad.cambio(x, corte, (50, 0))), "la ciudad calló"


def test_un_paro_de_varias_ciudades_es_un_episodio():
    assert ciudad.episodios_de([(10, 1), (12, 2), (10, 3), (16, 1), (21, 1)]) == [0, 0, 0, 0, 1] and ciudad.episodios_de([]) == []


def test_lo_que_no_debe_moverse_son_semanas_libres_con_corte_en_el_camino_de_otra():
    corte = np.zeros((60, 3), bool)
    corte[[10, 30], 1] = corte[28, 0] = True
    v = ciudad.Vias(corte, corte, corte)
    assert ciudad.prestados(v, [1, None, None]) == [(10, 0)], "en la 30 la propia había tenido un corte dos semanas antes"


# --- De los archivos -------------------------------------------------------------------------------------------------------

def _gz(ruta, texto: str) -> None:
    with gzip.open(ruta, "wt", encoding="utf-8") as f:
        f.write(texto)


def test_manda_quien_pone_cinco_de_cada_cien_y_sin_origen_se_detiene(tmp_path):
    filas = ["serie,lugar,fecha,valor,publicado"] + [f"origen.{a},04,2020-01-01,95,2020-01-02" for a in ciudad.ALIMENTOS]
    filas += ["origen.papa,12,2020-01-01,3,2020-01-02", "origen.papa,12,2020-01-02,2,2020-01-03", "origen.limon,20,2020-01-01,4,2020-01-02", "origen.limon,2001,2020-01-01,4,2020-01-02",
              "origen.tomate,11,2026-01-01,900,2026-01-02"]
    _gz(tmp_path / "siea-origen.csv.gz", "\n".join(filas) + "\n")
    assert ciudad.lo_que_manda(tmp_path) == {(a, "04") for a in ciudad.ALIMENTOS} | {("papa", "12")}, "los días se suman; la provincia ya está en su departamento; 2026 no se lee"
    _gz(tmp_path / "siea-origen.csv.gz", "\n".join(f for f in filas if "zanahoria" not in f) + "\n")
    with pytest.raises(DatosNoSirven, match="zanahoria"):
        ciudad.lo_que_manda(tmp_path)


def _precios(tmp_path) -> list[str]:
    _gz(tmp_path / "siea-origen.csv.gz", "serie,lugar,fecha,valor,publicado\n" + "".join(f"origen.{a},{'12' if a == 'ajo' else '04'},2020-01-01,95,x\n" for a in ciudad.ALIMENTOS))
    filas = [f"precio-consumidor.{a},{c},2019-01-08,2,2019-01-09" for a in ciudad.ALIMENTOS for c in ("04", "23")]
    filas += ["precio-consumidor.papa,23,2019-01-08,8,2019-02-01", "precio-consumidor.papa,23,2019-01-08,3,2019-01-10", "precio-consumidor.papa,23,2019-01-10,2,2019-01-11", "precio-consumidor.papa,15,2019-01-08,9,2019-01-09",
              "precio-consumidor.papa,23,2019-01-20,0,2019-01-21", "precio-consumidor.ajo,23,2020-04-14,5,2020-04-15"]
    _gz(tmp_path / "siea-precio-ciudad.csv.gz", "serie,lugar,fecha,valor,publicado\n" + "\n".join(filas) + "\n")
    return filas


def test_de_un_dia_vale_lo_ultimo_y_lo_que_la_ciudad_manda_queda_en_blanco(tmp_path):
    _precios(tmp_path)
    x = ciudad.precios(tmp_path, PRIMERA, 80)
    tacna, arequipa, papa, ajo = ciudad.CIUDADES.index("23"), ciudad.CIUDADES.index("04"), ciudad.ALIMENTOS.index("papa"), ciudad.ALIMENTOS.index("ajo")
    assert x[0, tacna, papa] == pytest.approx(math.log(4)), "el 8 corrige al 2 del mismo día, y se promedia con el otro día"
    assert math.isnan(x[1, tacna, papa]) and math.isnan(x[0, arequipa, papa]) and x[0, arequipa, ajo] == pytest.approx(math.log(2))
    assert np.isnan(x[65:70]).all(), "la cuarentena no cuenta"


def test_un_alimento_que_no_esta_en_ninguna_ciudad_detiene_la_cuenta(tmp_path):
    filas = [f for f in _precios(tmp_path) if ".yuca," not in f]
    _gz(tmp_path / "siea-precio-ciudad.csv.gz", "serie,lugar,fecha,valor,publicado\n" + "\n".join(filas) + "\n")
    with pytest.raises(DatosNoSirven, match="yuca"):
        ciudad.precios(tmp_path, PRIMERA, 80)


def _rutas(tmp_path) -> None:
    """Todas las ciudades salen por su capital, pasan por Ica (1101) y llegan a Lima. Tacna tiene una segunda por Puno, de 1,4 veces las horas; Moquegua, una de 1,6."""
    filas = ["origen,ruta,orden,provincia,km,vias,horas,tope"]
    for c in ciudad.CIUDADES:
        o = ciudad.capital(c)
        filas += [f"{o},1,{n},{p},9,PE-1S,10,no" for n, p in enumerate(dict.fromkeys((o, "1101", "1501")))]
    filas += ["2301,2,1,2101,9,PE-3S,14,no", "1801,2,1,2101,9,PE-3S,16,no"]
    (tmp_path / "rutas-a-lima.csv").write_text("\n".join(filas) + "\n", encoding="utf-8")
    _gz(tmp_path / "rutas-a-lima.json.gz", json.dumps({f"{ciudad.capital(c)}-1": [[-70.0 - n, -18.0], [0, 0]] for n, c in enumerate(ciudad.CIUDADES)}))


def test_las_vias_dicen_donde_fue_el_corte_y_si_quedaba_otra(tmp_path):
    _rutas(tmp_path)
    fila = "1,{0},x,interrumpido,{1},{2},1,1,0,0,protesta,x,x,no\n"
    _gz(tmp_path / "provias-emergencias.csv.gz", "codigo,inicio,fin,transito_al_empezar,lugar,via,km,km_fin,lat,lon,causa,tipo,infraestructura,concesionada\n"
        + fila.format("2019-01-07", "1101", "PE-1S") + fila.format("2019-01-14", "2301", "PE-1S") + fila.format("2019-01-21", "1501", "PE-1S") + fila.format("2019-02-11", "2101", "PE-3S"))
    v = ciudad.vias(tmp_path, PRIMERA, 8)
    ica, tacna, moquegua = (ciudad.CIUDADES.index(c) for c in ("11", "23", "18"))
    assert v.corte[:, tacna].nonzero()[0].tolist() == [0, 1] and v.en_otro[:, tacna].nonzero()[0].tolist() == [0], "lo de Lima no deja atrás a nadie"
    assert v.corte[:, ica].tolist()[0] is True and not v.en_otro[:, ica].any(), "para Ica fue en su propio departamento"
    assert v.sin_otra_ruta[:, moquegua].all(), "la suya tarda 1,6 veces"
    assert v.sin_otra_ruta[:, tacna].nonzero()[0].tolist() == [4, 5], "la de Puno se cortó en la 5: tampoco servía al final de la 4"
    assert not ciudad.vias(tmp_path, PRIMERA, 8, "naturaleza").corte.any(), "todos estos fueron por protesta"


def test_la_defensoria_pide_dos_dias_y_las_distancias_van_en_kilometros(tmp_path):
    _rutas(tmp_path)
    _gz(tmp_path / "via-bloqueos.csv.gz", "serie,lugar,fecha,valor,publicado\n" + "".join(f"via.bloqueos,{p},{d},1,x\n" for p, d in (("1101", "2019-01-08"), ("1101", "2019-01-09"), ("1101", "2019-01-15"), ("2301", "2019-01-22"), ("2301", "2019-01-23"))))
    v, tacna = ciudad.defensoria(tmp_path, PRIMERA, 4), ciudad.CIUDADES.index("23")
    assert v.corte[:, tacna].tolist() == [True, False, True, False] and v.en_otro[:, tacna].tolist() == [True, False, False, False]
    assert ciudad.distancias(tmp_path)[0, 1] == pytest.approx(111.2 * math.cos(math.radians(18)), rel=0.01)
    assert ciudad.ajenas(tmp_path) == [None] * len(ciudad.CIUDADES), "todas pasan por Ica"


def test_el_azar_no_deja_ninguna_campania_en_su_lugar():
    """Con un efecto enorme, los cortes de otras campañas no lo ven: si alguna quedara en su sitio, lo verían."""
    t = ciudad.Todo(_mercado(_en(range(2), 1.0)), [None] * CIUDADES, *[ciudad.Vias(CORTE, CORTE, CORTE)] * 2, PRIMERA, DESDE)
    assert np.abs(ciudad.sorteo(t, 3, 40)["cifra"]).max() < 25 and ciudad.todo(t.ciudades, t.suyas()[0], t.ajena, t.suyas()[1])["cifra"] > 150
