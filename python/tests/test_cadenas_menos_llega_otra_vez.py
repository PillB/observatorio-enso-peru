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
    assert {*o.VARIEDAD} - {*o.OTRA_VEZ} == {"papa", "cebolla", "limon", "tomate", "zanahoria"}


def _escribe(carpeta, filas):
    with gzip.open(carpeta / o.ARCHIVO, "wt", encoding="utf-8", newline="") as f:
        csv.writer(f).writerows([["serie", "lugar", "fecha", "valor", "publicado"], *filas])


def test_lee_la_suma_de_la_semana_y_el_precio_de_su_variedad(tmp_path):
    """Siete días de 10 toneladas son 70 y no 10: con el nombre de la otra fuente, la regla de juntar daría el promedio."""
    dias = [date(2012, 11, 5) + timedelta(days=n) for n in range((date(2019, 1, 6) - date(2012, 11, 5)).days + 1)]
    _escribe(tmp_path, [[serie, "lima-mayor", d, v + 900 * (d < o.DESDE), d] for d in dias for serie, v in (("emmsa-ingreso.ajo", 10), ("emmsa-precio.ajo.criollo", 4), ("emmsa-precio.ajo.otro", 99), ("emmsa-ingreso.ajo.criollo", 7))])
    (a,) = o.lee(tmp_path, ["ajo"]).values()
    assert len(a.llega) == len(a.precio) == 320 and {*a.llega} == {70.0} and {*a.precio} == {4.0} and a.dias_llega.shape == (320, 7)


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
    return {"cifra": cifra, "sin paradas": cifra.sube, "sin lo de todos": Cifra(4.0, (2.5, 5.5)), "lunes y martes": Cifra(2.0, (-5, 9)), "las dos semanas de antes": Cifra(0.2, (-0.8, 1.2)), "sin cada": {"sin papa": 2.0}, **cambia}


@pytest.mark.parametrize(("cifra", "dice"), [
    (Cifra(4.0, (2.8, 5.2), 0.01), "se repite"), (Cifra(4.0, (2.8, 5.2), 0.051), "no alcanza"), (Cifra(4.0, (-0.1, 8.1), 0.01), "no alcanza"), (Cifra(1.5, (0.1, 2.9), 0.01), "la desmiente"),
    (Cifra(1.6, (0.1, 3.1), 0.01), "no alcanza"), (Cifra(3.4, (2.2, 4.6), 0.01), "se repite"), (Cifra(3.2, (2.0, 4.4), 0.01), "no alcanza"), (Cifra(9.0, (8.0, 10.0), 0.01), "no alcanza")])
def test_se_repite_la_desmiente_o_no_alcanza(cifra, dice):
    """Las dos caben si se apartan menos que la raíz de la suma de los cuadrados de sus lados: con 1,2 y 1,7, 2,08 puntos."""
    assert o.las_verduras(_r(cifra)) == dice


@pytest.mark.parametrize(("previas", "dice"), [
    (Cifra(1.4, (0.1, 2.7)), "no alcanza"), (Cifra(1.2, (0.1, 2.3)), "se repite"), (Cifra(-1.4, (-2.7, -0.1)), "no alcanza"), (Cifra(0.0, (-1.3, 1.3)), "se repite"), (Cifra(0.0, (-1.4, 1.4)), "no alcanza")])
def test_el_precio_no_venia_subiendo_y_se_alcanza_a_ver(previas, dice):
    """Con una cifra de 4, hay que poder ver 1,33. Un cero con un rango más ancho que eso no dice nada, y no pasa."""
    assert o.las_verduras(_r(**{"las dos semanas de antes": previas})) == dice


def test_si_sale_de_las_semanas_paradas_no_se_repite():
    assert [o.las_verduras(_r(Cifra(4.2, (2.8, 5.6), 0.01), **{"sin paradas": v})) for v in (2.7, 2.9)] == ["no alcanza", "se repite"]


@pytest.mark.parametrize(("cifra", "numero"), [
    (Cifra(5.4, (3.7, 7.1)), 3), (Cifra(9.0, (8.0, 10.0)), 3), (Cifra(3.0, (1.3, 4.7)), 2), (Cifra(1.5, (0.5, 2.5)), 1), (Cifra(4.0, (2.3, 5.7)), 2), (Cifra(5.4, (2.4, 8.4)), 3)])
def test_el_numero_de_la_frase_baja_o_se_queda(cifra, numero):
    """Con dos cuentas iguales de 1,7 de lado, el rango de las dos juntas es de 1,2: 5,4 menos 1,2, por 0,85, son 3,6. Con 5,4 y 3,0: 4,2 menos 1,2, por 0,85, son 2,5."""
    assert o.el_numero(cifra) == numero
