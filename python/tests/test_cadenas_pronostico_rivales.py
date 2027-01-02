"""La comparación de todos los modelos: cada uno en su archivo, el rival es la mejor regla simple y cada ayuda se mide contra el mismo modelo sin ella."""

from __future__ import annotations

import gzip
import math
import pickle
from datetime import date, timedelta

import pytest

np = pytest.importorskip("numpy")
pytest.importorskip("statsforecast")

from enso.cadenas import pronostico_banco as banco  # noqa: E402
from enso.cadenas import pronostico_rivales as rivales  # noqa: E402
from enso.cadenas.pronostico_cuestiones import pregunta  # noqa: E402
from enso.cadenas.pronostico_panel import DatosNoSirven, Tabla  # noqa: E402

UN_DIA, INICIO = timedelta(days=1), date(2021, 1, 4)
LUNES = [date(2022, 1, 3) + n * timedelta(weeks=1) for n in range(-12, 40)]
GRUPOS = ("precio-mayor", "ingreso")


def _tabla():
    """Cinco alimentos con precio y toneladas todos los días hasta fines de 2022."""
    filas = [(serie, lugar, INICIO + n * UN_DIA, 100 + 20 * math.sin(n / 17 + k) + 3 * math.sin(n * (k + 2)), INICIO + (n + 1) * UN_DIA)
             for g in GRUPOS for k, (serie, lugar) in enumerate(pregunta(g).objetivos) for n in range(7 * 104)]
    return Tabla(filas)


@pytest.fixture
def t(monkeypatch):
    sale = _tabla()
    monkeypatch.setattr(rivales, "tabla", lambda _: sale)
    monkeypatch.setattr(banco, "origenes", lambda: LUNES)
    return sale


#: Cuánto se aparta de lo que pasó el centro de cada uno, en %. ``ets`` es la mejor regla simple; las causas empeoran a ``lineal``.
ERRA = {"ultimo": 6, "ultimo-dia": 7, "estacional": 9, "ets": 3, "arima": 5, "lineal-P": 4, "lineal-PI": 1, "lineal-PIC": 2}


def _guarda(t, corridas, grupo):
    """Una corrida inventada por modelo: el centro erra lo de ``ERRA``, hacia un lado o el otro, y el rango de 80 % tiene el ancho de un error común."""
    p = pregunta(grupo)
    y = banco.lo_que_paso(t.verdad(), LUNES, p)
    signo = np.where(np.random.default_rng(0).random(y.shape) < 0.5, -1, 1) * np.random.default_rng(1).exponential(1, y.shape)
    for modelo, erra in ERRA.items():
        q = np.exp(np.log(np.where(np.isfinite(y), y, 100.0))[..., None] + erra / 100 * (signo[..., None] + 3 * (np.array(p.niveles) - 0.5)))
        c = banco.Corrida([modelo], LUNES, p, q[None], np.full(y.shape[:2], 100.0), [])
        (corridas / f"{grupo}~{modelo}.pkl").write_bytes(pickle.dumps(c))


@pytest.fixture(params=[("precio-mayor", "+corrige"), ("ingreso", "+propio")], ids=lambda x: x[0])
def comparado(t, tmp_path, capsys, request):
    """El ancho que toca, lo que dijo y lo que dejó anotado. En la carpeta están las corridas de los dos grupos."""
    grupo, ancho = request.param
    for g in GRUPOS:
        _guarda(t, tmp_path, g)
    rivales.compara(tmp_path, tmp_path, grupo, tmp_path / "intentos")
    return ancho, [x.split() for x in capsys.readouterr().out.splitlines()], banco.intentos(tmp_path / "intentos")


def test_el_rival_es_la_mejor_regla_simple_con_el_ancho_de_su_grupo(comparado):
    ancho, dijo, _ = comparado
    assert [x[0] for x in dijo if x[2:4] == ["el", "rival"]] == [f"ets{ancho}"]


def test_van_todos_ordenados_y_queda_anotado_cada_uno_con_los_lunes_que_llevan_nota(comparado):
    ancho, _, anotados = comparado
    orden = [x["modelo"].removesuffix(ancho) for x in anotados]
    assert orden[:3] == ["lineal-PI", "lineal-PIC", "ets"] and set(orden) == {*ERRA, "promedio-4"}
    assert {x["origenes"] for x in anotados} == {"40"}  # los 12 de antes de 2022 solo corrigen el ancho


def test_la_junta_es_de_los_cinco_propios_y_no_de_todo_lo_que_corrio():
    """Así se escribió antes de la primera nota. El 1 de enero de 2027 entraban también los grandes, hasta el que vio series públicas de esos años."""
    cinco = [f"{m}-PI" for m in ("lineal", "var", "arboles", "red", "tabpfn")]
    hechos = ["ultimo", *cinco, "toto-2-PI", "chronos-2-PI", "chronos-2-synth-PI", "lineal-P", "var-P"]
    juntas = rivales.medias(hechos)
    assert {*juntas} == {"promedio-4", "junta-PI"} and sorted(juntas["junta-PI"]) == sorted([*cinco, "promedio-4"])
    assert "junta-PI" not in rivales.medias([m for m in hechos if m != "red-PI"])  # con cuatro no es la misma


def test_cada_ayuda_se_mide_contra_el_mismo_modelo_sin_ella(comparado):
    ayuda = {tuple(x[:4]): float(x[4]) for x in comparado[1] if "contra" in x}
    assert ayuda["lineal", "PI", "contra", "P:"] == pytest.approx(75, abs=6) and ayuda["lineal", "PIC", "contra", "PI:"] < -50


def test_los_anios_de_antes_se_miden_contra_el_mismo_modelo_y_arima_con_ellos_tambien_es_rival(t, tmp_path, capsys, monkeypatch):
    monkeypatch.setitem(ERRA, "lineal-largo", 2)
    monkeypatch.setitem(ERRA, "arima-largo", 2.5)
    _guarda(t, tmp_path, "ingreso")
    rivales.compara(tmp_path, tmp_path, "ingreso", tmp_path / "intentos")
    dijo = [x.split() for x in capsys.readouterr().out.splitlines()]
    assert [x[0] for x in dijo if x[2:4] == ["el", "rival"]] == ["arima-largo+propio"]
    assert [float(x[4]) for x in dijo if x[:4] == ["lineal", "largo", "contra", "P:"]] == [pytest.approx(50, abs=8)]


@pytest.mark.parametrize("juego, pide", [("PIC", "causa.lluvia»"), ("ESTACIONES", "causa.lluvia-estaciones»")])
def test_cada_juego_pide_su_lluvia_y_sin_causas_no_pide_ninguna(t, juego, pide):
    p, vista = pregunta("ingreso"), t.vista(date(2022, 12, 5))
    with pytest.raises(DatosNoSirven, match=pide):
        rivales.modelos("ingreso")[f"lineal-{juego}"](vista, p)
    with pytest.raises(DatosNoSirven, match="filas para aprender"):  # dos años no alcanzan: llegó hasta ahí sin pedir lluvia
        rivales.modelos("ingreso")["lineal-PI"](vista, p)


def test_las_variedades_no_entran_ademas_de_su_alimento(tmp_path):
    with gzip.open(tmp_path / "x.csv.gz", "wt", encoding="utf-8") as f:
        f.write("serie,lugar\nprecio-mayor.papa,lima-mayor\nprecio-mayor.papa.yungay,lima-mayor\n")
    assert rivales._series(tmp_path / "x.csv.gz") == {"precio-mayor.papa"}


def test_cada_modelo_se_corre_solo_y_al_juntarlos_es_lo_mismo_que_correrlos_a_la_vez(t, tmp_path, monkeypatch):
    p = pregunta("precio-mayor")
    monkeypatch.setattr(rivales, "PROMEDIO", ("ultimo", "quieto"))
    monkeypatch.setattr(rivales, "modelos", lambda _: hay)
    hay = {"ultimo": lambda v, p: np.full((5, 4, len(p.niveles)), 50.0), "quieto": lambda v, p: np.full((5, 4, len(p.niveles)), 70.0 + v.origen.day)}
    rivales.corre(tmp_path, tmp_path / "c", "precio-mayor", ["ultimo"], procesos=1)
    rivales.corre(tmp_path, tmp_path / "c", "precio-mayor", ["quieto"], procesos=1)
    junta, una = rivales.junta(tmp_path / "c", "precio-mayor"), banco.repite(t, hay, LUNES, p)
    de = {m: junta.cuantiles[k] for k, m in enumerate(junta.modelos)}
    assert all(np.array_equal(de[m], una.cuantiles[k]) for k, m in enumerate(una.modelos))
    assert de["promedio-4"][0, 0, 0, 0] == (50 + 70 + LUNES[0].day) / 2


@pytest.mark.parametrize("pide", [[], ["corre", "a", "b"], ["borra", "a", "b", "precio-mayor"], ["corre", "a", "b", "precio-chacra"]])
def test_con_otra_orden_dice_como_se_usa(capsys, pide):
    assert rivales.main(pide) == 2 and "compara datos/" in capsys.readouterr().out
