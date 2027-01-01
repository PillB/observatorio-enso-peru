"""La misma cuenta en los años de antes. Mundos inventados donde se sabe la verdad; nada de aquí mira un precio verdadero."""

import csv
import gzip
from datetime import date, timedelta

import pytest

np = pytest.importorskip("numpy")

from test_cadenas_menos_llega_semana import CAL, SEMANAS, _verdad, mundo  # noqa: E402

from enso.cadenas import menos_llega_otra_vez as o  # noqa: E402
from enso.cadenas import menos_llega_semana as s  # noqa: E402
from enso.cadenas.menos_llega import Calendario, Cifra, Limpio, con_los_demas, junta  # noqa: E402

#: Dos años sin precio, como 2015 y 2016.
HUECO = slice(120, 224)
NINGUNA = np.zeros(SEMANAS, bool)


@pytest.fixture(autouse=True)
def pocos_sorteos(monkeypatch):
    monkeypatch.setattr(s, "junta", lambda limpios, cal, pesa=None: junta(limpios, cal, pesa, 100))


def _con_hueco(alimentos):
    salen = []
    for a in alimentos:
        precio, dias = a.precio.copy(), a.dias_precio.copy()
        precio[HUECO], dias[HUECO] = np.nan, np.nan
        salen.append(a._replace(precio=precio, dias_precio=dias))
    return salen


@pytest.fixture(scope="module")
def cortado():
    return _con_hueco(mundo())


# --- Qué entra --------------------------------------------------------------------------------------------------------------

def test_son_las_mismas_verduras_y_no_los_cinco():
    assert len(o.OTRA_VEZ) == 18 and {*o.OTRA_VEZ} < {*s.VERDURAS} and "coliflor" not in o.OTRA_VEZ
    assert not {*o.OTRA_VEZ} & {*o.ALIMENTOS} and {*o.ALIMENTOS} < {*o.VARIEDAD}


def _escribe(carpeta, filas):
    with gzip.open(carpeta / o.ARCHIVO, "wt", encoding="utf-8", newline="") as f:
        csv.writer(f).writerows([["serie", "lugar", "fecha", "valor", "publicado"], *filas])


def test_lee_la_suma_de_la_semana_y_el_precio_de_su_variedad(tmp_path):
    """Siete días de 10 toneladas son 70 y no 10: con el nombre de la otra fuente, la regla de juntar daría el promedio."""
    dias = [date(2012, 11, 5) + timedelta(days=n) for n in range((date(2019, 1, 6) - date(2012, 11, 5)).days + 1)]
    _escribe(tmp_path, [[serie, "lima-mayor", d, v + 900 * (d < o.DESDE), d] for d in dias for serie, v in (("emmsa-ingreso.ajo", 10), ("emmsa-precio.ajo.criollo", 4), ("emmsa-precio.ajo.otro", 99), ("emmsa-ingreso.ajo.criollo", 7))])
    (a,) = o.lee(tmp_path, ["ajo"]).values()
    assert len(a.llega) == len(a.precio) == 320 and {*a.llega} == {70.0} and {*a.precio} == {4.0} and a.dias_llega.shape == (320, 7)


def test_lo_que_llega_de_los_demas_no_se_pierde_cuando_falta_uno():
    """El tomate empieza después: hasta entonces, el promedio es de los otros."""
    todos = mundo(4)
    assert all(np.allclose(a.otros, b.otros, equal_nan=True) for a, b in zip(o.con_los_que_hay(todos, CAL), con_los_demas(todos, CAL)))
    tarde = [*todos[:3], todos[3]._replace(llega=np.where(np.arange(SEMANAS) < 100, np.nan, todos[3].llega))]
    sale, tres = o.con_los_que_hay(tarde, CAL)[0].otros, con_los_demas(todos[:3], CAL)[0].otros
    assert np.allclose(sale[:100], tres[:100], equal_nan=True) and np.allclose(sale[110:], todos[0].otros[110:], equal_nan=True)


def test_los_huecos_se_cierran_y_cada_caso_sigue_en_su_mes():
    cal = Calendario(np.array([1, 2, 3, 4, 5]), np.array([1, 1, 2, 2, 3]), np.ones(5, bool))
    uno, otro = (Limpio(np.array(semana), np.ones(len(semana)), np.ones((len(semana), 1))) for semana in ([0, 4], [0, 3, 4]))
    c = o._sin_huecos([[uno, otro], [otro, uno], [uno, Limpio(np.arange(5), np.arange(5.0), np.ones((5, 1)))]], cal, np.array([True, False, False, False, True]))
    assert [*c.cal.mes] == [1, 4, 5] and [*c.cal.campania] == [1, 2, 3] and [[*l.semana] for l in c.simples] == [[0, 2], [0, 1, 2]]
    assert [*c.previas[1].semana] == [0, 1, 2] and [*c.previas[1].y] == [0, 3, 4] and [*c.paradas] == [True, False, True]


# --- La cuenta --------------------------------------------------------------------------------------------------------------

def test_con_dos_anos_sin_precio_encuentra_lo_mismo(cortado):
    r = o.resume(dict(zip("abcdefgh", cortado)), CAL, NINGUNA)
    assert r["cifra"].sube == pytest.approx(_verdad(), rel=0.25) and r["cifra"].rango[0] > 0 and r["cifra"].p < 0.01
    assert abs(r["las dos semanas de antes"].sube) < r["cifra"].sube / 3 < r["lunes y martes"].sube


def test_dice_cada_parte_con_su_nombre(cortado):
    """Las campañas de 2021-22 y 2022-23 no quedan: una está en el hueco y la otra se gasta en saber cómo venía el precio."""
    r = o.resume(dict(zip("abcdefgh", cortado)), CAL, NINGUNA)
    assert r["semanas"] < SEMANAS - 104 and {*r["por alimento"]} == {*"abcdefgh"} and [n for n in r["sin cada"] if "-" in n] == [f"sin {c - 1}-{c}" for c in (2019, 2020, 2021, 2024, 2025, 2026)]


def test_sin_cada_alimento_y_sin_cada_campania():
    """Uno sube 1 por cada punto que falta y el otro 3, y en la segunda campaña los dos suben 5."""
    x, cal = np.tile([1.0, -1.0], 4)[:, None], Calendario(np.ones(8), np.repeat([2014, 2015], 4), np.ones(8, bool))
    dos = [Limpio(np.arange(8), -x[:, 0] * np.repeat([b, 5.0], 4), x) for b in (1.0, 3.0)]
    sale = o._sin_cada(o.Cuenta(dos, dos, dos, cal, np.zeros(8, bool)), ["uno", "tres"])
    assert sale == pytest.approx({"sin uno": o.por10(4.0), "sin tres": o.por10(3.0), "sin 2013-2014": o.por10(5.0), "sin 2014-2015": o.por10(2.0)})


def test_las_semanas_paradas_llevan_la_de_antes_y_la_de_despues():
    """Se escriben los números de semana contados en un calendario: la 40 es la del 19 de agosto de 2013."""
    salen = o.semanas_paradas()
    assert len(salen) == 320 and [*np.flatnonzero(salen)] == [39, 40, 41, 229, 230, 231, 232, 233, 268, 269, 270, 271, 272, 273, 274]


def test_lo_que_sale_solo_de_una_parada_no_queda_sin_ella():
    """Falta y sube 5 en la semana parada; en las otras, nada."""
    x, cal = np.tile([1.0, -1.0], 4)[:, None], Calendario(np.ones(8), np.ones(8), np.ones(8, bool))
    solo_ahi = [Limpio(np.arange(8), np.where(np.arange(8) < 4, -5.0, 0.0) * x[:, 0], x)]
    c = o.Cuenta(solo_ahi, solo_ahi, solo_ahi, cal, np.arange(8) < 4)
    assert o._solo_en(c, ~c.paradas) == pytest.approx(0) and o._solo_en(c, c.paradas) == pytest.approx(o.por10(5.0))


def test_la_cifra_sin_paradas_deja_fuera_las_paradas(cortado):
    una = CAL.campania == 2025
    c = o.cuenta(cortado, CAL, NINGUNA)
    assert o.resume(dict(zip("abcdefgh", cortado)), CAL, ~una)["sin paradas"] == pytest.approx(o._solo_en(c, c.cal.campania == 2025))


def test_la_segunda_cuenta_la_empuja_lo_de_lunes_y_martes(cortado):
    c = o.cuenta(cortado, CAL, NINGUNA)
    assert all(l.z is None for l in c.simples) and not any(np.allclose(l.z, l.x) for l in c.lunes)


def test_sin_efecto_no_inventa_y_el_precio_corrido_tampoco(cortado):
    nada = o.resume(dict(zip("abcdefgh", _con_hueco(mundo(efecto=0.0, semilla=3)))), CAL, NINGUNA)
    assert abs(nada["cifra"].sube) < 0.6 and o.las_verduras(nada) != "se repite"
    c = o.cuenta([o._corrido(a, 60) for a in cortado], CAL, NINGUNA)
    assert abs(o._centro(c.simples)) < 0.6


def test_el_precio_se_corre_sin_llenar_los_huecos(cortado):
    a, b = cortado[0], o._corrido(cortado[0], 30)
    hay = np.flatnonzero(np.isfinite(a.precio))
    assert np.isnan(b.precio[HUECO]).all() and np.isnan(b.dias_precio[HUECO]).all() and b.precio[hay[30]] == a.precio[hay[0]] and np.allclose(b.dias_precio[hay[30], :6], a.dias_precio[hay[0], :6])


def test_antes_de_abrir_no_da_ninguna_cifra(cortado):
    r = o.lo_que_se_veria(dict(zip("abcdefgh", cortado)), CAL, (60, 90))
    assert {*r} == {"fuerza de lunes y martes", "semanas", "casos", "medio rango", "lo que se aparta de cero", "medio rango, lunes y martes", "medio rango, sin lo de todos", "medio rango, antes"}
    assert 0 < r["medio rango"] < 2 and r["casos"]["a"] == r["semanas"] < SEMANAS - 104


# --- Lo que se decide -------------------------------------------------------------------------------------------------------

def _r(cifra=Cifra(4.0, (2.8, 5.2), 0.01), **cambia):
    return {"cifra": cifra, "sin paradas": cifra.sube, "sin lo de todos": Cifra(4.0, (2.5, 5.5)), "lunes y martes": Cifra(2.0, (-5, 9)), "las dos semanas de antes": Cifra(0.2, (-1, 1.4)), "sin cada": {"sin papa": 2.0}, **cambia}


@pytest.mark.parametrize(("cifra", "dice"), [
    (Cifra(4.0, (2.8, 5.2), 0.01), "se repite"), (Cifra(4.0, (2.8, 5.2), 0.026), "no alcanza"), (Cifra(4.0, (-0.1, 8.1), 0.01), "no alcanza"), (Cifra(1.5, (0.1, 2.9), 0.01), "la desmiente"),
    (Cifra(1.6, (0.1, 3.1), 0.01), "no alcanza"), (Cifra(2.6, (1.1, 4.1), 0.01), "se repite"), (Cifra(2.0, (0.5, 3.5), 0.01), "no alcanza"), (Cifra(9.0, (8.0, 10.0), 0.01), "no alcanza")])
def test_se_repite_la_desmiente_o_no_alcanza(cifra, dice):
    """Las dos caben si se apartan menos que los dos rangos juntos: con 1,5 y 1,4 de lado, 2,05 puntos."""
    assert o.las_verduras(_r(cifra)) == dice


def test_si_el_precio_ya_venia_subiendo_no_se_repite():
    assert o.las_verduras(_r(**{"las dos semanas de antes": Cifra(1.4, (0.1, 2.7))})) == "no alcanza"
    assert o.las_verduras(_r(**{"las dos semanas de antes": Cifra(1.2, (0.1, 2.3))})) == "se repite", "menos de un tercio de la cifra"
    assert o.las_verduras(_r(**{"las dos semanas de antes": Cifra(1.5, (-0.1, 3.1))})) == "se repite", "no se distingue de cero"


def test_si_sale_de_las_semanas_paradas_no_se_repite():
    assert [o.las_verduras(_r(Cifra(4.2, (2.8, 5.6), 0.01), **{"sin paradas": v})) for v in (2.7, 2.9)] == ["no alcanza", "se repite"]


@pytest.mark.parametrize(("cambia", "falla"), [
    ({}, []), ({"cifra": Cifra(4.0, (1.9, 5.2), 0.01)}, ["piso"]), ({"sin lo de todos": Cifra(4.0, (1.9, 6.1))}, ["piso"]), ({"cifra": Cifra(4.0, (2.8, 5.2), 0.025)}, ["azar"]),
    ({"las dos semanas de antes": Cifra(1.4, (0.1, 2.7))}, ["antes"]), ({"sin paradas": 2.6}, ["paradas"]), ({"lunes y martes": Cifra(1.9, (-5, 9))}, ["lunes y martes"]), ({"sin cada": {"sin papa": 1.9, "sin 2016-2017": 4.0}}, ["sin cada uno"])])
def test_de_los_cinco_no_se_dice_nada_si_falla_una_sola(cambia, falla):
    assert o.los_cinco(_r(**cambia)) == falla
