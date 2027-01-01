"""La apuesta de 2027. Mundos inventados y cuentas a mano: nada de aquí mira un precio verdadero."""

from datetime import date, timedelta

import pytest

np = pytest.importorskip("numpy")

from enso.cadenas import menos_llega_apuesta as x  # noqa: E402
from enso.cadenas.menos_llega import Alimento, Limpio, calendario  # noqa: E402

HASTA = date(2021, 11, 1)
CAL = calendario(hasta=HASTA)
EN_2021 = x.del_anio(2021, HASTA)


def _mundo(nombres, en_2021, antes=lambda n: 0, semilla=1):
    """Una semana con 10 % menos sube el precio de la siguiente lo que se pida, en %, y vuelve. En 2021 una cosa y antes otra."""
    rng, semanas = np.random.default_rng(semilla), len(CAL.mes)
    salen = {}
    for n in nombres:
        b = np.where(EN_2021, np.log(1 + en_2021(n) / 100), np.log(1 + antes(n) / 100)) / -np.log(0.9)
        z = 0.15 * rng.standard_normal(semanas)
        subio = np.r_[0, -(b * z)[:-1]]
        precio = np.exp(subio + 0.005 * rng.standard_normal(semanas))
        dias = np.tile(precio[:, None], (1, 7))
        dias[:, 6] = np.nan
        salen[n] = Alimento(1000 * np.exp(z), precio, precio, np.zeros(0), np.tile(1000 * np.exp(z)[:, None] / 7, (1, 7)), dias)
    return salen


@pytest.mark.parametrize(("anio", "primera", "ultima", "precio"), [
    (2020, date(2019, 12, 30), date(2020, 10, 26), date(2020, 11, 2)),  # el jueves dice el mes: esa primera semana es de enero
    (2026, date(2025, 12, 29), date(2026, 10, 26), date(2026, 11, 2)),
    (2027, date(2027, 1, 4), date(2027, 10, 25), date(2027, 11, 1)),
])
def test_el_anio_va_de_enero_a_octubre_y_el_precio_es_el_de_la_semana_siguiente(anio, primera, ultima, precio):
    semanas = [date(2019, 1, 7) + timedelta(days=7 * n) for n in np.flatnonzero(x.del_anio(anio, x.hasta(anio))).tolist()]
    assert (semanas[0], semanas[-1], x.hasta(anio)) == (primera, ultima, precio) and len(semanas) == (ultima - primera).days // 7 + 1


def test_la_pendiente_sale_solo_de_las_semanas_de_ese_anio():
    """A mano: en las que entran, 10 % menos sube 10 %; en las otras, baja."""
    causa = np.array([[0.1], [-0.1], [0.2], [-0.2]])
    l = Limpio(np.array([0, 1, 2, 3]), np.array([0.1, -0.1, -0.2, 0.2]), causa)
    assert x._sube(l, np.array([False, False, True, True])) == pytest.approx(100 * (1 / 0.9 - 1)) and x._sube(l, np.array([True, True, False, False])) == pytest.approx(-10)


def test_las_tres_cifras_con_un_mundo_donde_se_sabe_la_verdad():
    """Lo que no se guarda sube 6 y lo que se guarda 2: 17 y 8 verduras dan 4,7 en promedio y 4 de diferencia. Los cinco, 9."""
    de = lambda n: 6 if n in x.NO_SE_GUARDAN else 2  # noqa: E731
    salen = x.un_anio(_mundo(x.VERDURAS, de, de), _mundo(x.ALIMENTOS, lambda n: 9, lambda n: 9, semilla=2), CAL, EN_2021)
    assert list(salen) == list(x.RAYAS) and list(salen.values()) == pytest.approx([4.72, 4.0, 9.0], abs=0.4)


def test_habla_del_anio_que_se_pide_y_no_de_los_otros():
    """Solo en 2021 hay algo. El tamaño no sale justo, porque lo que se descuenta es un promedio de los tres años; que cada año diga lo suyo, sí."""
    verduras, cinco = _mundo(x.VERDURAS, lambda n: 9), _mundo(x.ALIMENTOS, lambda n: 9, semilla=2)
    en_2021, en_2020 = (x.un_anio(verduras, cinco, CAL, x.del_anio(a, HASTA)) for a in (2021, 2020))
    assert min(en_2021["las 25"], en_2021["los cinco"]) > 6 and max(en_2020["las 25"], en_2020["los cinco"]) < 2


@pytest.mark.parametrize(("salen", "se_dicen"), [
    ((1.4, 2.6, 3.7), [True, True, True]),
    ((9.0, 2.5, 30.0), [True, False, True]),  # sin techo: la frase dice «o más»
    ((4.0, 5.0, 3.6), [True, True, False]),
    ((1.3, 5.0, 9.0), [False, False, False]),
])
def test_cada_una_se_gana_sola_y_si_las_25_no_pasan_no_se_dice_nada(salen, se_dicen):
    assert [d["se dice"] for d in x.dice(dict(zip(x.RAYAS, salen))).values()] == se_dicen


def test_antes_de_noviembre_no_lee_nada(tmp_path):
    def lee(*a, **k):
        pytest.fail("abrió los datos antes de tiempo")
    assert x.corre(tmp_path, 2027, date(2027, 11, 7), lee) == {"falta": "Se abre el 2027-11-08. Antes no se mira."}


def test_cuando_toca_lee_las_25_y_los_cinco_hasta_esa_semana(tmp_path):
    vio = []
    def lee(carpeta, cuales, hasta):
        vio.append((carpeta, tuple(cuales), hasta))
        return _mundo(cuales, lambda n: 8, lambda n: 8)
    sale = x.corre(tmp_path, 2021, HASTA + timedelta(days=7), lee)
    assert vio == [(tmp_path, tuple(x.VERDURAS), HASTA), (tmp_path, tuple(x.ALIMENTOS), HASTA)]
    assert [d["se dice"] for d in sale.values()] == [True, False, True] and sale["las 25"]["salió"] == pytest.approx(8, abs=0.5)
