"""Cuánto ayuda cada señal, de una en una. Los datos son inventados, y cada caso dice de antemano qué señal sirve."""

from __future__ import annotations

from datetime import date, timedelta

import pytest

np = pytest.importorskip("numpy")
pytest.importorskip("statsforecast")

from enso.cadenas import pronostico_banco as banco  # noqa: E402
from enso.cadenas import pronostico_rivales as rivales  # noqa: E402
from enso.cadenas import pronostico_senales as senales  # noqa: E402
from enso.cadenas.pronostico_cuestiones import pregunta  # noqa: E402
from enso.cadenas.pronostico_panel import Tabla  # noqa: E402

UN_DIA, SEMANA = timedelta(days=1), timedelta(weeks=1)
INICIO, SEMANAS = date(2018, 12, 31), 220
ALIMENTOS = [s.split(".")[1] for s, _ in pregunta("ingreso").objetivos]
TODOS = [*ALIMENTOS, *(f"otro-{n}" for n in range(4))]


def _tabla(pega: float) -> Tabla:
    """Cada cierre en el camino de un alimento quita ``pega`` de lo que llega la semana siguiente. La lluvia y el diésel no le hacen nada a nadie."""
    azar, filas = np.random.default_rng(3), []
    for a in TODOS:
        cierres, llueve, fijo = azar.poisson(0.5, SEMANAS), azar.normal(0, 10, SEMANAS), azar.normal(0, 0.05, SEMANAS)
        for s in range(SEMANAS):
            lunes = INICIO + s * SEMANA
            llega = 100 * np.exp(fijo[s] - pega * cierres[s - 1] * (s > 0))
            filas += [("causa.cortes", a, lunes, float(cierres[s]), lunes + 6 * UN_DIA), ("causa.lluvia", a, lunes, llueve[s], lunes + 6 * UN_DIA)]
            filas += [x for d in range(7) for x in ((f"ingreso.{a}", "lima-mayor", lunes + d * UN_DIA, llega, lunes + (d + 1) * UN_DIA),
                                                    (f"precio-mayor.{a}", "lima-mayor", lunes + d * UN_DIA, float(np.exp(azar.normal(0, 0.05))), lunes + (d + 1) * UN_DIA))]
    filas += [("causa.diesel", "lima-mayor", INICIO + s * SEMANA, 15 + float(azar.normal()), INICIO + s * SEMANA + 6 * UN_DIA) for s in range(SEMANAS)]
    return Tabla(filas)


LUNES = [INICIO + s * SEMANA for s in range(170, 216)]


@pytest.fixture(scope="module")
def hecho(tmp_path_factory):
    """Los cierres sí pegan. Corre ``lineal`` con cada señal, y con los cierres de otro alimento."""
    carpeta, t, repite = tmp_path_factory.mktemp("senales"), _tabla(0.3), banco.repite
    with pytest.MonkeyPatch.context() as parche:
        parche.setattr(rivales, "tabla", lambda _: t)
        parche.setattr(banco, "origenes", lambda: LUNES)
        parche.setattr(banco, "repite", lambda *a: repite(*a[:4], 1))
        parche.setattr(banco, "desde", lambda c: c)
        parche.setattr(senales, "FAMILIAS", {"lineal": senales.lineal})
        senales.corre(carpeta, carpeta, "ingreso", [f"lineal-{j}" for j in ("P", "PI", "lluvia", "cortes", "diesel", "cortes-girada")])
        salen = senales.compara(carpeta, carpeta, "ingreso", carpeta / "intentos")
    return {a.senal: a for a in salen}, salen, banco.intentos(carpeta / "intentos")


def test_solo_ayuda_la_senal_que_de_verdad_empuja(hecho, monkeypatch):
    monkeypatch.setattr(senales, "FAMILIAS", {"lineal": senales.lineal})
    assert senales.ayudan(hecho[1]) == ["cortes"]


def test_la_ruta_de_otro_alimento_no_sirve(hecho):
    ayudas = hecho[0]
    assert ayudas["cortes"].toda.valor > 0.08 and ayudas["cortes-girada"].toda.valor < 0.01


@pytest.mark.parametrize("con, sin", [("PI", "P"), ("lluvia", "PI"), ("cortes", "PI"), ("diesel", "PI"), ("cortes-girada", "PI")])
def test_cada_senal_se_mide_contra_el_mismo_modelo_sin_ella(hecho, con, sin):
    pierde = {x["modelo"]: float(x["perdida"]) for x in hecho[2]}
    assert hecho[0]["mitad" if con == "PI" else con].toda.valor == pytest.approx(1 - pierde[f"lineal-{con}+propio"] / pierde[f"lineal-{sin}+propio"], abs=1e-4)


def test_se_ve_a_una_semana_y_no_despues(hecho):
    """El cierre de la semana que terminó pega en la que empieza, y nada más."""
    primera, *otras = (v.valor for v in hecho[0]["cortes"].semanas)
    assert primera > 0.3 and max(map(abs, otras)) < 0.05


def test_ayuda_mas_cuando_esta_encendida(hecho):
    cortes = hecho[0]["cortes"]
    assert cortes.encendida.valor > cortes.apagada.valor and 0 < cortes.casos < 0.3 * len(LUNES) * 5


def test_todo_lo_que_recibio_nota_queda_anotado(hecho):
    assert {x["modelo"] for x in hecho[2]} == {f"lineal-{j}+propio" for j in ("P", "PI", "lluvia", "cortes", "diesel", "cortes-girada")}


def test_una_senal_ayuda_si_mejora_a_las_dos_familias_y_no_a_una():
    def de(senal, familia, li):
        v = senales.Ventaja(0.02, li, 0.05, 104)
        return senales.Ayuda(familia, senal, v, (v,), v, v, 9)
    dos = [de("lluvia", "lineal", 0.001), de("lluvia", "arboles", 0.002), de("cortes", "lineal", 0.01), de("cortes", "arboles", -0.001), de("diesel-girada", "lineal", 0.01), de("diesel-girada", "arboles", 0.01)]
    assert senales.ayudan(dos) == ["lluvia"]


@pytest.mark.parametrize("ultimo, prende", [(0.0, False), (2.0, False), (4.0, True), (-4.0, True)])
def test_encendida_es_lejos_de_su_media_del_anio_para_cualquier_lado(ultimo, prende):
    """Un año con 36 semanas a 1 de la media y 16 a 3: hay que apartarse más de 3 para pasar a cuatro de cada cinco."""
    anio = [1.0, -1.0] * 18 + [3.0, -3.0] * 8
    assert senales.encendida(np.array([50.0] * 5 + anio + [ultimo, np.nan])) is prende  # lo de hace más de un año no cuenta, y un hueco tampoco


def test_cada_alimento_mira_su_ruta_y_el_diesel_es_uno_para_todos():
    lunes = LUNES[-1]
    filas = [("causa.cortes", a, INICIO + s * SEMANA, 9.0 if (a, INICIO + s * SEMANA) == ("limon", lunes - SEMANA) else float(s % 2), lunes - UN_DIA) for a in ALIMENTOS for s in range(216)]
    filas += [("causa.diesel", "lima-mayor", INICIO + s * SEMANA, 9.0 if INICIO + s * SEMANA == lunes - SEMANA else float(s % 2), lunes - UN_DIA) for s in range(216)]
    t = Tabla(filas)
    assert senales.encendidas(t, "ingreso", "cortes", [lunes]).tolist() == [[a == "limon" for a in ALIMENTOS]]
    assert senales.encendidas(t, "ingreso", "diesel", [lunes]).all()


def test_con_menos_de_un_anio_no_se_dice_que_este_encendida():
    assert senales.encendida(np.array([0.0] * 51 + [9.0])) is False


def test_cada_caso_pesa_lo_mismo_aunque_caigan_juntos_en_un_lunes():
    con, sin = np.ones((40, 2, 1)), np.ones((40, 2, 1))
    prendida = np.zeros((40, 2), bool)
    prendida[0], prendida[1, 0] = True, True
    con[0] = 0.0  # dos de los tres casos encendidos salen perfectos
    a = senales.ayuda(con, sin, prendida, "lineal", "cortes")
    assert a.encendida.valor == pytest.approx(2 / 3) and a.apagada.valor == 0 and a.toda.valor == pytest.approx(2 / 80) and a.casos == 3


def test_con_la_mitad_girada_el_precio_ve_las_toneladas_de_otro():
    t = _tabla(0.0)
    g = senales.girada(t, "precio-mayor", "mitad").vista(LUNES[0])
    orden = sorted(TODOS)
    antes = t.vista(LUNES[0])
    assert all(np.array_equal(g.de(f"ingreso.{a}", "lima-mayor"), antes.de(f"ingreso.{b}", "lima-mayor")) for a, b in zip(orden, [*orden[1:], orden[0]]))
    assert all(np.array_equal(g.de(f"precio-mayor.{a}", "lima-mayor"), antes.de(f"precio-mayor.{a}", "lima-mayor")) for a in orden)


@pytest.mark.parametrize("pide", [[], ["corre", "a", "b", "ingreso"], ["borra", "a", "b", "ingreso", "x"], ["corre", "a", "b", "precio-chacra", "x"]])
def test_con_otra_orden_dice_como_se_usa(capsys, pide):
    assert senales.main(pide) == 2 and "compara datos/" in capsys.readouterr().out
