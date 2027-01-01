"""La pregunta de la lluvia con los siete años de EMMSA. Todo con lluvias, provincias y toneladas inventadas."""

from __future__ import annotations

import gzip
import json
import re
from datetime import date, timedelta
from pathlib import Path

import pytest

np = pytest.importorskip("numpy")

from enso.cadenas import efectos_azar as suerte  # noqa: E402
from enso.cadenas import efectos_lluvia as campo  # noqa: E402
from enso.cadenas import efectos_lluvia_larga as larga  # noqa: E402
from enso.cadenas.efectos import examina, mide  # noqa: E402
from enso.cadenas.efectos_enlaces import muestra  # noqa: E402
from enso.cadenas.pronostico_panel import lunes_de, semana_de  # noqa: E402

NADA = Path("no-existe")
ANTES = larga.REZAGOS_CAUSA + larga.ANTES
SOLA = larga.Corte(larga.PISCO)


@pytest.fixture(autouse=True)
def sin_recuerdos():
    """Cada prueba inventa sus datos: nada de lo que otra dejó guardado."""
    yield
    for f in (larga.llega, larga.de_donde, campo.partes_de, campo.lluvia, campo._toda_la_lluvia):
        getattr(f, "cache_clear", lambda: None)()


# --- Las series ------------------------------------------------------------------------------------------------------------

def _escribe(ruta, serie, desde, hasta, toneladas):
    dias = [desde + timedelta(days=k) for k in range((hasta - desde).days + 1)]
    with gzip.open(ruta, "wt", encoding="utf-8", newline="") as f:
        f.write("serie,lugar,fecha,valor,publicado\n" + "".join(f"{serie}.papa,lima-mayor,{d},{toneladas},{d + timedelta(days=1)}\n" for d in dias))


def test_las_toneladas_se_suman_por_semana_y_las_dos_fuentes_se_siguen(tmp_path, monkeypatch):
    """700 por semana de EMMSA y 1 400 del SIEA. Lo de la mudanza del mercado no entra, aunque la fuente lo traiga."""
    monkeypatch.setattr(larga, "ALIMENTOS", ("papa",))
    _escribe(tmp_path / "emmsa.csv.gz", "emmsa-ingreso", date(2012, 7, 2), date(2018, 12, 31), 100)
    _escribe(tmp_path / "siea-ingreso.csv.gz", "ingreso", date(2019, 1, 1), date(2026, 2, 1), 200)
    t, m = larga.llega(tmp_path)[:, 0], larga.larga()
    assert lunes_de(m.primera + ANTES) == larga.DESDE and lunes_de(m.primera + m.semanas - 1).year == 2025
    siea, paro = semana_de(date(2019, 1, 7)) - m.primera, np.zeros(len(t), dtype=bool)
    paro[[semana_de(d) - m.primera for d in (date(2013, 8, 21), date(2015, 8, 12), *(date(2018, 1, 9 + 7 * k) for k in range(4)), date(2018, 2, 6))]] = True
    assert np.isnan(t[:ANTES]).all() and np.isnan(t[paro]).all()
    assert np.allclose(t[ANTES:siea - 1][~paro[ANTES:siea - 1]], 700) and np.allclose(t[siea:], 1400)


# --- De dónde venía --------------------------------------------------------------------------------------------------------

def test_lo_usual_de_un_mes_cuenta_cada_anio_una_vez():
    """Enero de 2020 tiene tres semanas de 30 % y el de 2021 una de 10 %: lo usual es 20, no 25."""
    partes, mes, anio = np.array([[.3], [.3], [.3], [.1], [.9]]), np.array([1, 1, 1, 1, 2]), np.array([2020, 2020, 2020, 2021, 2021])
    assert np.allclose(larga.usual(partes, mes, anio, np.array([2, 1]))[:, 0], [.9, .2])


@pytest.fixture
def origenes(monkeypatch):
    """Un alimento de una provincia, que manda 50 % en 2019, y desde 2020 un 10 % en 2020, 20 % en 2021… y 60 % en 2025."""
    anio = muestra().calendario.anio
    monkeypatch.setattr(larga, "ALIMENTOS", ("papa",))
    monkeypatch.setattr(larga, "partes_de", lambda *a: (np.where(anio == 2019, 0.5, (anio - 2019) / 10)[:, None],))
    return larga.larga().calendario.anio


def test_hasta_2019_va_lo_usual_de_los_anios_de_despues_y_desde_2020_lo_suyo(origenes):
    parte = larga.de_donde(NADA, campo.DUDOSAS)[0][:, 0]
    assert np.allclose(parte[origenes < 2020], 0.35) and np.allclose(parte[origenes >= 2020], (origenes[origenes >= 2020] - 2019) / 10)


def _llueve(monkeypatch, categoria, primera):
    """``categoria``: la de todos, o una por alimento, o una por satélite, que entonces trae también su primera semana."""
    def lluvia(d, a, c=None):
        de, desde = categoria.get(c.fuente, categoria.get(a)) if isinstance(categoria, dict) else categoria, primera
        return campo.Lluvia(("0101",), *(de if isinstance(de, tuple) else (de, desde)))
    monkeypatch.setattr(larga, "lluvia", lluvia)


def test_la_lluvia_de_cada_semana_es_la_suya_o_la_de_la_semana_que_se_le_ponga(origenes, monkeypatch):
    m, historia = larga.larga(), 100
    categoria = np.zeros((historia + m.semanas + 5, 1, 2))
    categoria[historia + 40, 0, 0] = categoria[7, 0, 0] = 1
    _llueve(monkeypatch, categoria, m.primera - historia)
    assert np.flatnonzero(larga.expuesto(NADA, SOLA)[:, 0, 0]).tolist() == [40]
    otras = np.full(m.semanas, m.primera - historia + 3)
    otras[12] += 4
    assert np.flatnonzero(larga.expuesto(NADA, SOLA, otras)[:, 0, 0]).tolist() == [12]


def test_dos_satelites_se_promedian_aunque_empiecen_en_otro_anio(origenes, monkeypatch):
    """PISCO empieza 200 semanas antes y el otro 50. En la 9 llueve en los dos; en la 30, solo en uno: vale la mitad."""
    m, cada = larga.larga(), {}
    for f, antes, cuando in (("pisco", 200, (9,)), ("imerg", 50, (9, 30))):
        cada[f] = np.zeros((antes + m.semanas, 1, 2)), m.primera - antes
        cada[f][0][[antes + k for k in cuando], 0, 0] = 1
    _llueve(monkeypatch, cada, None)
    sale = larga.expuesto(NADA, larga.Corte(larga.LAS_DOS))[:, 0, 0]
    assert np.flatnonzero(sale).tolist() == [9, 30] and sale[30] == pytest.approx(sale[9] / 2)


def _cada_semana_dice_su_campania(primera, fin):
    campania = larga.calendario(primera, fin - primera).campania
    return np.stack([campania, campania], axis=-1)[:, None].astype(float), primera


def test_al_azar_ninguna_campania_se_queda_con_su_propia_lluvia_y_las_dos_llevan_la_misma(origenes, monkeypatch):
    """Cada semana lleva de lluvia el año de su campaña: si sale el suyo, es la verdadera; si sale a medias, cada satélite puso la de otro año."""
    m = larga.larga()
    fin = m.primera + m.semanas
    _llueve(monkeypatch, {"pisco": _cada_semana_dice_su_campania(semana_de(date(1990, 7, 2)), fin), "imerg": _cada_semana_dice_su_campania(semana_de(date(2000, 7, 3)), fin + 30)}, None)
    parte = larga.de_donde(NADA, campo.DUDOSAS)[0][:, 0]
    for fuentes, desde in ((larga.PISCO, 1991), (larga.LAS_DOS, 2001)):
        puestas = np.array([causa[:, 0, 0] / parte for causa in larga.causas(NADA, fuentes, 3, 8)])
        enteras = np.round(puestas).astype(int)
        assert np.allclose(puestas, enteras) and (enteras != m.calendario.campania).all()
        assert desde <= enteras.min() < desde + 4 and len(np.unique(enteras)) > 15


# --- La cuenta entera ------------------------------------------------------------------------------------------------------

COMIDAS = ("papa", "limon", "ajo")


def _mundo(monkeypatch, en_la_semana, en_la_siguiente, solo=None):
    """Tres alimentos de una provincia cada uno. Si llueve fuerte, llega ese tanto más o menos esa semana y la siguiente. ``solo``: en qué semanas pasa."""
    m, azar, historia = larga.larga(), np.random.default_rng(8), 1100
    categoria = {a: np.zeros((historia + m.semanas, 1, 2)) for a in COMIDAS}
    for x in categoria.values():
        x[azar.choice(len(x), len(x) // 25, replace=False), 0, 0] = 1
    cae = np.stack([categoria[a][historia:, 0, 0] for a in COMIDAS], axis=1)
    vale = 1.0 if solo is None else solo(m.calendario)[:, None]
    efecto = en_la_semana * cae * vale + en_la_siguiente * np.roll(cae * vale, 1, axis=0)
    t = np.array([1000, 400, 50]) * (1 + efecto + azar.normal(0, 0.05, cae.shape))
    monkeypatch.setattr(larga, "ALIMENTOS", COMIDAS)
    monkeypatch.setattr(larga, "llega", lambda d: np.where(np.arange(m.semanas)[:, None] < ANTES, np.nan, t))
    monkeypatch.setattr(larga, "partes_de", lambda *a: tuple(np.ones((muestra().semanas, 1)) for _ in COMIDAS))
    _llueve(monkeypatch, categoria, m.primera - historia)


def _juzga(cual, pregunta):
    p = larga.panel(NADA, cual, np.zeros((larga.larga().semanas, len(COMIDAS), 2)))
    z = suerte.sortea(suerte.prepara(p, larga.tramos(p)), larga.causas(NADA, larga.PISCO, 1, 40), {pregunta: larga.PREGUNTAS[pregunta].medida})
    return examina(larga.encargo(NADA, cual, pregunta, z), pregunta)


def _cifra(cual, pregunta):
    """La cifra sola, sin su prueba de azar."""
    return mide(larga.panel(NADA, cual, larga.expuesto(NADA, SOLA)), larga.PREGUNTAS[pregunta].medida).valor


@pytest.mark.parametrize("siguiente,menos,tarde", [(0.2, 0, -40), (-0.2, -20, 0)])
def test_atrasarse_no_es_llegar_menos_ni_al_reves(monkeypatch, siguiente, menos, tarde):
    """Veinte de cada cien no llegan esa semana: o llegan la siguiente, o tampoco llegan."""
    _mundo(monkeypatch, -0.2, siguiente)
    assert _cifra("nuevo", larga.NOMBRE) == pytest.approx(menos, abs=2) and _cifra("nuevo", larga.TARDE) == pytest.approx(tarde, abs=4)


def test_los_anios_nuevos_no_saben_nada_de_los_ya_vistos(monkeypatch):
    """La caída está solo de 2020 a 2025. En los nuevos no sale, y juntos sale a medias."""
    _mundo(monkeypatch, -0.3, -0.3, lambda c: c.anio >= 2020)
    nuevo, visto, junto = (_cifra(k, larga.NOMBRE) for k in ("nuevo", "visto", "junto"))
    assert abs(nuevo) < 2 and visto < -25 and visto < junto < nuevo


def test_la_campania_de_el_ninio_costero_va_aparte(monkeypatch):
    """Solo cae de julio de 2016 a junio de 2017. No entra a los años nuevos ni a la cuenta de todos, salvo en la que la pide."""
    _mundo(monkeypatch, -0.9, -0.9, lambda c: c.campania == 2017)
    nuevo, junto, con = (_cifra(k, larga.NOMBRE) for k in ("nuevo", "junto", "junto, con 2016-17"))
    assert abs(nuevo) < 1 and abs(junto) < 1 and con < junto - 1


def test_lo_que_depende_de_un_solo_anio_no_pasa(monkeypatch):
    _mundo(monkeypatch, -0.5, -0.5, lambda c: c.anio == 2014)
    h = _juzga("nuevo", larga.NOMBRE)
    assert abs(h.sin_uno["año 2014"]) < abs(h.cifra.valor) / 2 and {x.id: x.pasa for x in h.pruebas}["E5"] is False


def test_los_episodios_son_los_de_los_anios_que_se_preguntan(monkeypatch):
    _mundo(monkeypatch, 0, 0)
    c = larga.larga().calendario
    for cual, p in larga.PERIODOS.items():
        anios = {int(c.anio[s]) for x in larga.encargo(NADA, cual, larga.NOMBRE, None).episodios for s in (x.desde, x.hasta)}
        assert anios == set(range(p.primero, p.ultimo + 1))
        campanias = {int(c.campania[s]) for x in larga.encargo(NADA, cual, larga.NOMBRE, None).episodios for s in (x.desde, x.hasta)}
        assert (2017 in campanias) is (cual == "junto, con 2016-17")


@pytest.mark.parametrize("pregunta,suya,otras", [(larga.NOMBRE, larga.LAS_DOS, [larga.PISCO, larga.SATELITE]), (larga.TARDE, larga.PISCO, [larga.SATELITE, larga.LAS_DOS])])
def test_cada_otra_manera_cambia_lo_que_dice_y_nada_mas(monkeypatch, pregunta, suya, otras):
    """Con otro corte cambia la lluvia, no las toneladas; sin comparar en la misma semana cambia solo con quién se compara."""
    _mundo(monkeypatch, -0.2, -0.2)
    de_verdad, pedidos = larga.expuesto, []
    monkeypatch.setattr(larga, "expuesto", lambda d, corte, semanas=None: pedidos.append(corte) or de_verdad(d, corte, semanas) * (1 + len(pedidos)))
    e = larga.encargo(NADA, "nuevo", pregunta, None)
    propia = larga.Corte(suya)
    assert pedidos == [propia, *(larga.Corte(f) for f in otras), propia._replace(dano="mm_bajo"), propia._replace(dano="mm_alto"), propia._replace(cuales=campo.SIRVEN)]
    assert [np.nanmax(p.causa) for p in e.otros.values()] == [3, 4, 5, 6, 7, 2] and np.nanmax(e.panel.causa) == 2
    assert [len(p.fijos) for p in (e.panel, *e.otros.values())] == [3, 3, 3, 3, 3, 3, 2] and e.medida == larga.PREGUNTAS[pregunta].medida


def test_la_fuente_la_cantidad_y_las_provincias_llegan_a_cada_lluvia(origenes, monkeypatch):
    pedidas, m = [], larga.larga()
    monkeypatch.setattr(larga, "lluvia", lambda d, a, c: pedidas.append(c) or campo.Lluvia(("0101",), np.zeros((m.semanas, 1, 2)), m.primera))
    larga.expuesto(NADA, larga.Corte(larga.LAS_DOS, "mm_alto", campo.SIRVEN))
    assert pedidas == [campo.Corte("pisco", "mm_alto", campo.SIRVEN), campo.Corte("imerg", "mm_alto", campo.SIRVEN)]


def test_una_lluvia_en_pleno_paro_no_es_un_episodio(monkeypatch):
    _mundo(monkeypatch, 0, 0)
    con, t = larga.encargo(NADA, "nuevo", larga.NOMBRE, None).episodios, larga.llega(NADA)
    quita = con[3]
    t[quita.desde:quita.hasta + 1] = np.nan
    monkeypatch.setattr(larga, "llega", lambda d: t)
    assert larga.encargo(NADA, "nuevo", larga.NOMBRE, None).episodios == [x for x in con if x != quita]


# --- Lo que sale -----------------------------------------------------------------------------------------------------------

def test_lo_tipico_es_la_semana_del_medio_entre_las_expuestas(monkeypatch):
    monkeypatch.setattr(larga, "ALIMENTOS", ("papa", "tomate"))
    causa = np.zeros((6, 2, 2))
    causa[:, 0, 0], causa[:, 1, 0] = [0, 0.05, 0.10, 0.2, 0.6, 0], 0.09
    assert larga.tipico(causa) == {"papa": pytest.approx(0.2)}


def test_lo_escrito_se_puede_leer_y_lleva_la_correccion_por_quince(monkeypatch):
    _mundo(monkeypatch, -0.2, -0.2)
    h = _juzga("nuevo", larga.TARDE)
    leido = json.loads(json.dumps(larga.escribe(h)))
    assert leido["cifra"]["valor"] == pytest.approx(h.cifra.valor) and abs(h.cifra.valor) < 4 and leido["curva"]["1"]["valor"] < -15 and leido["pruebas"][0]["id"] == "E1"
    assert [larga.escribe(h._replace(p_azar=p))["con_la_correccion"] for p in (0.003, 0.004)] == [True, False]


def test_sin_salida_solo_dice_que_se_veria_y_no_abre_nada(monkeypatch, capsys, tmp_path):
    """Con los repartos hechos, pedir el encargo es abrir la pregunta."""
    z = suerte.Azar(("semanas-0-1", "semana-tarde"), np.random.default_rng(1).normal(0, 3, (200, 2)), np.full((200, 2), 3.0))
    pedidos = []
    monkeypatch.setattr(larga, "reparte", lambda d, cual, pregunta: pedidos.append((cual, pregunta)) or z)
    monkeypatch.setattr(larga, "encargo", lambda *a: pytest.fail("abrió la pregunta"))
    assert larga.main([str(tmp_path)]) == 0
    dicho = [int(x) for x in re.findall(r"(?:desde|corrección,) (\d+)", capsys.readouterr().out)]
    assert len(dicho) == 16 and len(set(pedidos)) == 8 and all(a < b for a, b in zip(dicho[::2], dicho[1::2]))
