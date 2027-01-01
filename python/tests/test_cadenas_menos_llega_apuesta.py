"""La apuesta de 2027. Mundos inventados y cuentas a mano: nada de aquí mira un precio verdadero."""

from datetime import date, timedelta

import pytest

np = pytest.importorskip("numpy")

from enso.cadenas import menos_llega_apuesta as x  # noqa: E402
from enso.cadenas.menos_llega import Alimento, Cifra, Limpio, calendario  # noqa: E402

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


# --- Si el año contesta ----------------------------------------------------------------------------------------------------

def _corta(alimentos, hasta_semana, cuales=None):
    """Desde esa semana del año no hay toneladas de esas."""
    semana = np.flatnonzero(EN_2021)[0] + hasta_semana
    return {n: a._replace(llega=np.where((np.arange(len(a.llega)) >= semana) & (cuales is None or n in cuales), np.nan, a.llega)) for n, a in alimentos.items()}


@pytest.fixture(scope="module")
def parejos():
    return _mundo(x.VERDURAS, lambda n: 5, lambda n: 5), _mundo(x.ALIMENTOS, lambda n: 9, lambda n: 9, semilla=2)


@pytest.mark.parametrize(("verduras", "cinco", "contesta"), [
    ({"hasta_semana": 35}, {"hasta_semana": 30}, True),
    ({"hasta_semana": 34}, {"hasta_semana": 43}, False),
    ({"hasta_semana": 0, "cuales": x.VERDURAS[:5]}, {"hasta_semana": 43}, True),
    ({"hasta_semana": 0, "cuales": x.VERDURAS[:6]}, {"hasta_semana": 43}, False),
    ({"hasta_semana": 43}, {"hasta_semana": 29, "cuales": ("papa",)}, False),
])
def test_un_anio_cortado_no_contesta(parejos, verduras, cinco, contesta):
    assert x.alcanza(_corta(parejos[0], **verduras), _corta(parejos[1], **cinco), EN_2021) is contesta


def test_sin_el_precio_de_la_semana_siguiente_esa_semana_no_cuenta(parejos):
    sin_precio = {n: a._replace(precio=np.where(np.arange(len(a.precio)) >= np.flatnonzero(EN_2021)[0] + 30, np.nan, a.precio)) for n, a in parejos[0].items()}
    assert set(x._con_dato(sin_precio, EN_2021).sum(1).tolist()) == {29}


# --- Lo que puede cambiar ese día, y hacia dónde ----------------------------------------------------------------------------

def test_si_ese_anio_no_es_raro_valen_las_rayas_firmadas_antes_de_2027(monkeypatch, parejos):
    monkeypatch.setattr(x, "un_anio", lambda *a: dict.fromkeys(x.RAYAS, 4.4))
    assert list(x.rayas(*parejos, CAL, EN_2021, 2021).values()) == [1.4, 2.6, 3.7]


def test_las_rayas_salen_de_cruzar_con_los_otros_anos_y_solo_suben(monkeypatch):
    """24 cruces: ocho años por tres corridas. La primera no se mueve, la segunda va de -2 a 2 (1,96 desvíos son 3,92) y la tercera de -1 a 1."""
    vistos = []
    def una(verduras, cinco, cal, entra):
        vistos.append((int(verduras["ajo"].precio[0]), int(cinco["papa"].dias_precio[0, 0])))
        lado = (-1) ** len(vistos)
        return dict(zip(x.RAYAS, (0.0, 2.0 * lado, 1.0 * lado)))
    monkeypatch.setattr(x, "un_anio", una)
    semanas = np.arange(500)
    dias = np.tile(semanas[:, None], (1, 7))
    a = Alimento(semanas, semanas, semanas, semanas, dias, dias)
    assert list(x.rayas({"ajo": a}, {"papa": a}, None, None, 2027).values()) == pytest.approx([1.4, 3.92, 3.7])
    assert sorted(vistos) == sorted((500 - k, 500 - k) for otro in range(2019, 2027) for k in (52 * (2027 - otro) + d for d in (-4, 0, 4)))


@pytest.mark.parametrize(("borde", "numero"), [(5.8, 3), (3.2, 3), (2.4, 2), (2.0, 2), (1.9, None), (-1.0, None)])
def test_el_numero_de_la_frase_puede_bajar_y_no_subir_y_con_menos_de_dos_no_hay_frase(monkeypatch, parejos, borde, numero):
    monkeypatch.setattr(x, "ancha", lambda ls, cal: Cifra(6.0, (borde, 9.0)) if len(ls) == 25 else pytest.fail("no son las 25"))
    assert x.el_numero(parejos[0], CAL) == numero


PIDE = {"las 25": 1.4, "lo que no se guarda menos lo que se guarda": 2.6, "los cinco": 4.0}


@pytest.mark.parametrize(("salen", "numero", "frase", "se_dicen"), [
    ((1.4, 2.6, 4.0), 3, 3, [True, True, True]),
    ((9.0, 2.5, 30.0), 2, 2, [True, False, True]),  # sin techo: la frase dice «o más»
    ((4.0, 5.0, 3.9), 3, 3, [True, True, False]),
    ((1.3, 5.0, 9.0), 3, None, [False, False, False]),
    ((4.0, 5.0, 9.0), None, None, [False, False, False]),
])
def test_cada_una_se_gana_sola_y_si_las_25_no_pasan_no_se_dice_nada(salen, numero, frase, se_dicen):
    sale = x.dice(dict(zip(x.RAYAS, salen)), PIDE, numero)
    assert sale["la frase dice"] == frase and [sale[n]["se dice"] for n in x.RAYAS] == se_dicen


# --- El día -----------------------------------------------------------------------------------------------------------------

@pytest.fixture
def carpeta(tmp_path, monkeypatch):
    """El mundo inventado dura tres años y el rango pide más campañas: aquí se da hecho."""
    monkeypatch.setattr(x, "ancha", lambda ls, cal: Cifra(5.0, (3.4, 6.6)))
    for n, a in enumerate(x.ARCHIVOS):
        (tmp_path / a).write_bytes(b"abc" * n)
    return tmp_path


def test_antes_de_noviembre_no_lee_nada(tmp_path):
    def lee(*a, **k):
        pytest.fail("abrió los datos antes de tiempo")
    assert x.corre(tmp_path, 2027, date(2027, 11, 7), lee) == {"falta": "Se abre el 2027-11-08. Antes no se mira."}


def test_cuando_toca_lee_las_25_y_los_cinco_hasta_esa_semana_y_guarda_la_huella(carpeta, parejos):
    vio = []
    def lee(de, cuales, hasta):
        vio.append((de, tuple(cuales), hasta))
        return parejos[len(vio) - 1]
    sale = x.corre(carpeta, 2021, HASTA + timedelta(days=7), lee)
    assert vio == [(carpeta, tuple(x.VERDURAS), HASTA), (carpeta, tuple(x.ALIMENTOS), HASTA)]
    assert list(sale["archivos"].values()) == ["e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855", "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad"]
    assert (sale["la frase dice"], [sale[n]["se dice"] for n in x.RAYAS]) == (3, [True, False, True]) and sale["las 25"]["salió"] == pytest.approx(5, abs=0.4)


def test_una_verdura_sin_dato_no_lo_detiene_y_un_anio_cortado_sale_sin_dato(carpeta, parejos):
    def con(verduras):
        return x.corre(carpeta, 2021, HASTA + timedelta(days=7), lambda de, cuales, hasta: verduras if len(cuales) == 25 else parejos[1])
    assert con(_corta(parejos[0], 0, ("ajo",)))["la frase dice"] == 3
    cortado = con(_corta(parejos[0], 20))
    assert list(cortado) == ["archivos", "sin-dato"]
