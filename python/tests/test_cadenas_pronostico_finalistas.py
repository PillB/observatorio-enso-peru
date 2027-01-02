"""Los finalistas y el programa de su examen: qué lunes corre, que no ponga nota a nadie más y cuándo calla en fin de año."""

from __future__ import annotations

import math
import pickle
from datetime import date, timedelta
from statistics import NormalDist

import pytest

np = pytest.importorskip("numpy")
pytest.importorskip("statsforecast")

from enso.cadenas import pronostico_banco as banco  # noqa: E402
from enso.cadenas import pronostico_finalistas as finalistas  # noqa: E402
from enso.cadenas import pronostico_rivales as rivales  # noqa: E402
from enso.cadenas.pronostico_cuestiones import pregunta  # noqa: E402
from enso.cadenas.pronostico_panel import Uso, lunes_entre  # noqa: E402

UN_DIA, INICIO, FIN = timedelta(days=1), date(2021, 1, 4), date(2023, 2, 20)
CUANDO = finalistas.Lunes(Uso.ELEGIR, date(2021, 10, 11), date(2022, 1, 31), date(2023, 1, 23))
LUNES = lunes_entre(CUANDO.previo, CUANDO.ultimo)
SIMPLES = (*finalistas.BASES, *finalistas.CLASICOS)
PARTE = {"arima": 4.0, "ultimo-dia": 4.0}  # lo que erra cada uno, en %; los demás, 8


def _filas():
    return [(serie, lugar, INICIO + n * UN_DIA, 100 + 20 * math.sin(n / 17 + k), INICIO + (n + 1) * UN_DIA)
            for g in finalistas.FINALISTAS for k, (serie, lugar) in enumerate(pregunta(g).objetivos) for n in range((FIN - INICIO).days)]


@pytest.fixture
def filas(monkeypatch):
    monkeypatch.setattr(rivales, "filas", lambda _: _filas())


def _inventa(corridas, grupo, modelos, erra_en_fin_de_anio=1.0, finalista=2.0):
    """Cada uno erra lo suyo, a un lado o al otro, con un rango del tamaño de un error común. En fin de año, ``erra_en_fin_de_anio`` veces más."""
    p = pregunta(grupo)
    y = banco.lo_que_paso(rivales.Tabla(_filas()).verdad(), LUNES, p)
    signo = np.random.default_rng(0).standard_normal(y.shape) * np.where(finalistas.en_fin_de_anio(LUNES), erra_en_fin_de_anio, 1.0)[:, None, None]
    for m in modelos:
        erra = PARTE.get(m, finalista if m in finalistas.FINALISTAS[grupo] else 8.0)
        q = np.exp(np.log(y)[..., None] + erra / 100 * (signo[..., None] + np.array([NormalDist().inv_cdf(n) for n in p.niveles])))
        (corridas / f"{grupo}~{m}.pkl").write_bytes(pickle.dumps(banco.Corrida([m], LUNES, p, q[None], np.full(y.shape[:2], 100.0), [])))


def test_el_examen_son_los_150_lunes_que_nadie_miro_y_medio_anio_antes_sin_nota():
    e, a = finalistas.DEL_EXAMEN, finalistas.DE_ENSAYO
    assert len(lunes_entre(e.primero, e.ultimo)) == 150 and len(lunes_entre(a.primero, a.ultimo)) == 104
    assert len(lunes_entre(e.previo, e.primero)) == len(lunes_entre(a.previo, a.primero)) == 27
    assert (e.uso, a.uso) == (Uso.EXAMEN, Uso.ELEGIR)


@pytest.mark.parametrize("dia, es", [((2022, 11, 28), False), ((2022, 11, 29), True), ((2023, 1, 23), True), ((2023, 1, 24), False), ((2022, 7, 4), False)])
def test_fin_de_anio_va_del_29_de_noviembre_al_23_de_enero(dia, es):
    assert finalistas.en_fin_de_anio([date(*dia)]).tolist() == [es]


def test_corre_solo_las_simples_y_los_finalistas_y_no_repite_lo_hecho(filas, tmp_path, monkeypatch):
    pedidos = []
    hay = {m: (lambda v, p, m=m: pedidos.append((m, v.origen)) or np.full((5, 4, len(p.niveles)), 100.0)) for m in (*SIMPLES, "chronos-2-synth-P", "red-P")}
    monkeypatch.setattr(rivales, "modelos", lambda _: hay)
    finalistas.corre(tmp_path, tmp_path / "c", "ingreso", CUANDO, procesos=1)
    assert {m for m, _ in pedidos} == {*SIMPLES, "chronos-2-synth-P"}
    assert sorted(o for m, o in pedidos if m == "arima") == LUNES
    (tmp_path / "c" / "ingreso~arima.pkl").unlink()
    pedidos.clear()
    finalistas.corre(tmp_path, tmp_path / "c", "ingreso", CUANDO, procesos=1)
    assert {m for m, _ in pedidos} == {"arima"}


def _juzga_con_otro(carpeta, grupo):
    """Hay corridas de las simples, de los finalistas y de una red que no lo es."""
    _inventa(carpeta, grupo, (*SIMPLES, *finalistas.FINALISTAS[grupo], "red-P"))
    return finalistas.juzga(carpeta, carpeta, grupo, carpeta / "intentos", CUANDO)


@pytest.mark.parametrize("grupo", finalistas.FINALISTAS)
def test_dice_cuanto_gana_cada_finalista(filas, tmp_path, grupo):
    salen = _juzga_con_otro(tmp_path, grupo)
    assert [x["modelo"] for x in salen] == [m + finalistas.ANCHO[grupo] for m in finalistas.FINALISTAS[grupo]]
    assert all(x["gana"] and x["ventaja"].valor == pytest.approx(0.5, abs=0.05) for x in salen)  # erra la mitad que el rival fijado, y no la cuarta parte que las otras


@pytest.mark.parametrize("grupo", finalistas.FINALISTAS)
def test_no_pone_nota_a_nadie_mas(filas, tmp_path, capsys, grupo):
    _juzga_con_otro(tmp_path, grupo)
    anotados = banco.intentos(tmp_path / "intentos")
    assert {x["origenes"] for x in anotados} == {"52"}  # los lunes sin nota solo corrigen el ancho
    assert not any("red-P" in x["modelo"] for x in anotados) and {x["cambio"] for x in anotados} == {"finalistas, elegir"}
    assert "red-P" not in capsys.readouterr().out


def test_el_que_erra_casi_lo_mismo_que_la_regla_no_gana(filas, tmp_path):
    _inventa(tmp_path, "ingreso", (*SIMPLES, "chronos-2-synth-P"), finalista=3.9)
    x, = finalistas.juzga(tmp_path, tmp_path, "ingreso", tmp_path / "intentos", CUANDO)
    assert x["gana"] is False and 0 < x["ventaja"].valor < 0.05


@pytest.mark.parametrize("veces, calla", [(1.0, False), (1.5, True), (4.0, True)])
def test_calla_en_fin_de_anio_solo_si_ahi_su_rango_no_alcanza(filas, tmp_path, veces, calla):
    _inventa(tmp_path, "ingreso", (*SIMPLES, "chronos-2-synth-P"), veces)
    x, = finalistas.juzga(tmp_path, tmp_path, "ingreso", tmp_path / "intentos", CUANDO)
    assert x["callaEnFinDeAnio"] is calla and (x["finDeAnio"] < 70) is calla


@pytest.mark.parametrize("pide, cuando", [([], "DE_ENSAYO"), (["examen"], "DEL_EXAMEN")])
def test_solo_con_la_palabra_examen_se_abre_el_examen(monkeypatch, pide, cuando):
    vistos = []
    monkeypatch.setattr(finalistas, "corre", lambda *a: vistos.append(a[-1]))
    monkeypatch.setattr(finalistas, "juzga", lambda *a: vistos.append(a[-1]) or [])
    assert finalistas.main(["corre", "d", "c", "ingreso", *pide]) == finalistas.main(["juzga", "d", "c", "ingreso", "i", *pide]) == 0
    assert vistos == [getattr(finalistas, cuando)] * 2


@pytest.mark.parametrize("pide", [[], ["corre", "d", "c"], ["juzga", "d", "c", "ingreso"], ["corre", "d", "c", "precio-chacra"], ["abre", "d", "c", "ingreso"]])
def test_con_otra_orden_dice_como_se_usa(capsys, pide):
    assert finalistas.main(pide) == 2 and "juzga datos/" in capsys.readouterr().out
