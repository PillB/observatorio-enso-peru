"""«Una semana después de que llega menos, ¿cuánto más arriba está el precio?» Mundos inventados donde se sabe la verdad, y cuentas hechas a mano. Nada de aquí mira un precio verdadero."""

import gzip
import json
import re
from datetime import date, timedelta
from pathlib import Path

import pytest

np = pytest.importorskip("numpy")

from enso.cadenas import menos_llega_semana as s  # noqa: E402
from enso.cadenas.alzas import OTRAS  # noqa: E402
from enso.cadenas.menos_llega import Alimento, Cifra, Limpio, calendario, causa, con_los_demas, junta, por10  # noqa: E402

CAL = calendario()
SEMANAS = len(CAL.mes)
REPARTO = np.array([0.1, 0.17, 0.13, 0.15, 0.15, 0.17, 0.13])
#: El precio se entera en cinco días: qué parte cada día.
TARDA = np.array([0.6, 0.13, 0.1, 0.1, 0.07])


def mundo(n=8, semilla=1, efecto=0.6, olvida=0.97, guardan=0.0, de_menos=0.0):
    """Por día. ``olvida``: cuánto queda al día siguiente de lo que subió. ``guardan``: con el precio de ayer más alto que el de la semana pasada, mandan menos.
    ``de_menos``: cuánto más pesa lo que falta que lo que sobra."""
    rng = np.random.default_rng(semilla)
    va, golpe = np.zeros((SEMANAS + 1, n)), 0.18 * rng.standard_normal((SEMANAS + 1, n))
    llega, precio, cola, nivel, pasada, ayer = np.empty((SEMANAS, 7, n)), np.empty((SEMANAS, 7, n)), np.zeros((5, n)), np.zeros(n), np.zeros(n), np.zeros(n)
    for w in range(SEMANAS):
        va[w + 1] = 0.35 * va[w] + golpe[w]
        for d in range(7):
            manda = np.maximum(0.05, 1 + va[w + 1] - guardan * (ayer - pasada)) * REPARTO[d] * np.exp(0.2 * rng.standard_normal(n))
            falta = REPARTO[d] * (1 + 0.35 * va[w]) - manda
            cola = np.vstack([cola[1:], np.zeros(n)]) + TARDA[:, None] * efecto * (1 + de_menos * (golpe[w] < 0)) * falta
            nivel = olvida * nivel + cola[0] + 0.05 * rng.standard_normal(n)
            llega[w, d], precio[w, d], ayer = 1000 * manda, np.exp(nivel), nivel
        pasada = np.log(precio[w, :6]).mean(0)
    precio[:, 6] = np.nan
    return con_los_demas([Alimento(llega[:, :, k].sum(1), np.nanmean(precio[:, :, k], 1), np.zeros(0), np.zeros(0), llega[:, :, k], precio[:, :, k]) for k in range(n)], CAL)


def _verdad(efecto=0.6, olvida=0.97):
    """A mano: una semana con 10 % menos, el precio medio de la siguiente."""
    cola, nivel, dias = np.zeros(5), 0.0, []
    for d in range(14):
        cola = np.append(cola[1:], 0.0) + TARDA * efecto * (0.1 * REPARTO[d] if d < 7 else 0)
        nivel = olvida * nivel + cola[0]
        dias.append(nivel)
    return 100 * np.mean(dias[7:13])


def _sube(limpios):
    return s._centro(limpios)


def _empujada(limpios):
    return por10(float(np.mean([s._pendientes(l.empuja.T @ l.x, l.empuja.T @ l.y)[0] for l in limpios])))


@pytest.fixture(autouse=True)
def pocos_sorteos(monkeypatch):
    """Cien sorteos en vez de dos mil: aquí se prueba la cuenta, no el último decimal del rango."""
    monkeypatch.setattr(s, "junta", lambda limpios, cal, pesa=None: junta(limpios, cal, pesa, 100))


@pytest.fixture(scope="module")
def limpio():
    return mundo()


# --- Las definiciones, a mano ----------------------------------------------------------------------------------------------

def test_las_25_no_son_los_cinco_de_donde_salio_la_idea():
    assert len(s.VERDURAS) == len({*s.VERDURAS}) == 25 == len(s.NO_SE_GUARDAN) + len(s.SE_GUARDAN)
    assert not {*s.VERDURAS} & {*s.ALIMENTOS} and {*s.SE_PASAN} < {*s.NO_SE_GUARDAN} and {*s.VERDURAS} < {*OTRAS}


def test_como_cerro_la_semana_de_antes():
    """La primera cerró el sábado a 4 con un promedio de 2; la segunda, el viernes, porque el sábado no hubo precio."""
    dias = np.array([[1, 1, 2, 2, 2, 4, np.nan], [2, 2, 2, 2, 1, np.nan, np.nan], [3, 3, 3, 3, 3, 3, np.nan]])
    sale = s.cierre(Alimento(np.ones(3), np.nanmean(dias, 1), None, None, None, dias))
    assert np.isnan(sale[0]) and sale[1:] == pytest.approx([np.log(4 / 2), np.log(1 / 1.8)])


def test_el_precio_de_la_siguiente_contra_el_de_la_de_antes_y_no_si_es_de_fiesta():
    a = mundo(2)[0]._replace(precio=np.exp(np.arange(SEMANAS) ** 2 / 1e4))
    sale, normal, doce = s.cambia(a, CAL), (date(2022, 5, 16) - s.DESDE).days // 7, (date(2022, 12, 12) - s.DESDE).days // 7
    assert sale[normal] == pytest.approx(((normal + 1) ** 2 - (normal - 1) ** 2) / 1e4)
    assert np.isnan(sale[doce]), "la que sigue a la del 12 de diciembre de 2022 es la del 19, y Navidad cayó domingo"
    assert np.isfinite(sale[doce - 1])


def test_la_noticia_que_haria_falta():
    """Precio y carga que se mueven 10 % y nada más, siempre al revés: una noticia de 10 % cada semana."""
    y = 0.1 * np.tile([1.0, -1.0], 50)
    assert s.noticia([Limpio(np.arange(100), y, -y[:, None])]) == pytest.approx(10)
    assert s.noticia([Limpio(np.arange(100), y, y[:, None])]) == 0


def test_la_fuerza_es_la_f_de_la_regresion(limpio):
    l = s.temprano(limpio[0], CAL)
    x, z = l.x[:, 0], l.empuja[:, 0]
    b = (x @ z) / (z @ z)
    t = b / np.sqrt(((x - b * z) ** 2).sum() / (len(x) - 1) / (z @ z))
    assert s.fuerza(limpio[0], CAL) == pytest.approx(t ** 2) and t ** 2 > 40


def test_el_error_de_las_verduras_cada_una_con_su_grupo():
    """Pendientes 1, 2, 3 contra 10 y 14. A mano: varianzas 1 y 8, entre 3 y entre 2. Con dos en un grupo queda un grado libre: 7,13."""
    x = np.array([[1.0], [-1.0]])
    limpios = [Limpio(np.arange(2), -b * x[:, 0], x) for b in (1, 2, 3, 10, 14)]
    pesa = np.array([[1 / 3]] * 3 + [[-1 / 2]] * 2)
    assert s._por_alimento(limpios, pesa) == pytest.approx(s._student(1) * np.sqrt(1 / 3 + 8 / 2))
    assert s._student(24) == pytest.approx(2.064, abs=0.002) and s._student(7) == pytest.approx(2.365, abs=0.01)


def test_si_las_verduras_no_se_parecen_el_rango_se_ensancha(limpio):
    """La mitad de las verduras sube mucho y la otra nada: las semanas solas no lo notan."""
    quietas = mundo(semilla=2, efecto=0.0)
    ls = [s.simple(a, CAL) for a in (*limpio[:4], *quietas[:4])]
    angosta, ancha = s.junta(ls, CAL), s.ancha(ls, CAL)
    assert ancha.sube == angosta.sube and ancha.rango[0] < angosta.rango[0] - 0.5 and ancha.rango[1] > angosta.rango[1] + 0.5


# --- ¿Dice la verdad? ------------------------------------------------------------------------------------------------------

def test_con_un_efecto_lo_encuentra_una_semana_despues_y_esa_misma_solo_la_mitad(limpio):
    sale = _sube([s.simple(a, CAL) for a in limpio])
    assert 4.5 < _verdad() < 5.5 and abs(sale - _verdad()) < 1.2
    assert _sube([s.simple(a, CAL, 0) for a in limpio]) < 0.6 * sale
    temprana = [s.temprano(a, CAL) for a in limpio]
    assert abs(_empujada(temprana) - _verdad()) < 1.5 and s.ancha(temprana, CAL).sube == pytest.approx(_empujada(temprana))


def test_sin_efecto_no_inventa():
    c = s._con_azar([s.simple(a, CAL) for a in mundo(efecto=0.0)], CAL)
    assert abs(c.sube) < 0.8 and c.rango[0] < 0 < c.rango[1] and c.p > 0.05


def test_si_guardan_al_ver_el_precio_la_simple_se_pasa_y_la_de_lunes_y_martes_casi_no():
    varias = mundo(16, efecto=0.0, guardan=1.5)
    simple, temprana = _sube([s.simple(a, CAL) for a in varias]), _empujada([s.temprano(a, CAL) for a in varias])
    assert simple > 1 and temprana < simple / 2


def test_la_falta_vieja_pesa_menos_si_el_precio_vuelve_y_lo_mismo_si_no_vuelve(limpio):
    vuelve, queda = s.se_olvida(limpio, CAL), s.se_olvida(mundo(olvida=1.0), CAL)
    assert vuelve[0].sube > 3.5 and queda[0].sube > 3.5
    partes = [s.lo_que_queda(varias, CAL, 100) for varias in (limpio, mundo(olvida=1.0))]
    for parte, x in zip(partes, (vuelve, queda)):
        pendiente = [np.log1p(c.sube / 100) for c in (x[-1], x[0])]
        assert parte.vale == pytest.approx(pendiente[0] / pendiente[1]) and parte.rango[0] < parte.vale < parte.rango[1]
    assert s.vuelve({"lo que queda": partes[0]}) and not s.vuelve({"lo que queda": partes[1]}), "si la falta dura, la vieja pesa menos aunque el precio no vuelva nunca"


# --- Lo que tiene que poder fallar -----------------------------------------------------------------------------------------

def test_lo_de_antes_sale_cero_con_todo_en_orden_y_no_por_algebra(limpio):
    """Sin descontar lo que llegó en cada una de las semanas de antes saldría −0,36: llegar menos que antes es también que antes llegó más."""
    assert abs(_sube([s.antes(a, CAL) for semilla in (2, 3) for a in mundo(25, semilla)])) < 0.2
    rng = np.random.default_rng(5)
    def adelanta(a):
        """El precio sube la semana anterior a la falta."""
        sabe = np.append(np.nan_to_num(causa(a.llega, CAL.sirve))[1:], 0.0)
        precio = np.exp(np.cumsum(0.03 * rng.standard_normal(SEMANAS) - 0.5 * sabe))
        return a._replace(precio=precio, dias_precio=np.repeat(precio[:, None], 7, 1))
    assert _sube([s.antes(adelanta(a), CAL) for a in limpio]) > 3


def test_si_un_susto_mueve_a_todas_las_otras_lo_notan(limpio):
    assert abs(_sube([s.de_las_otras(limpio, k, CAL) for k in range(8)])) < 0.5
    empuja = np.cumsum(-np.nan_to_num(np.sum([causa(a.llega, CAL.sirve) for a in limpio], 0)) / 2)
    asustadas = [a._replace(precio=a.precio * np.exp(empuja), dias_precio=a.dias_precio * np.exp(empuja)[:, None]) for a in limpio]
    assert _sube([s.de_las_otras(asustadas, k, CAL) for k in range(8)]) > 2


def test_sin_cada_cosa_cada_una_con_su_nombre(limpio):
    """La verdura que más pesa no sube, y se nota en la que va por toneladas y no en la del medio."""
    quieta = mundo(semilla=3, efecto=0.0)[0]
    varias = con_los_demas([*limpio, quieta._replace(llega=100 * quieta.llega)], CAL)
    sin, todas = s.sin_cada(varias, CAL), _sube([s.simple(a, CAL) for a in varias])
    assert list(sin) == [*(f"sin {c - 1}-{c}" for c in range(2019, 2027)), "sin las semanas en que faltaron nueve o más", "la verdura del medio", "cada una con lo que pesa", "solo las semanas de menos"]
    assert sin["la verdura del medio"] > todas + 0.2 and sin["cada una con lo que pesa"] < 0.4 * todas
    queda = [Limpio(l.semana[q], l.y[q], l.x[q]) for l in (s.simple(a, CAL) for a in varias) if (q := CAL.campania[l.semana] != 2022).any()]
    assert sin["sin 2021-2022"] == pytest.approx(_sube(queda)) != pytest.approx(todas)


def test_lo_que_falta_pesa_mas_que_lo_que_sobra_y_se_ve():
    varias = mundo(20, de_menos=1.5)
    una = [s.acelera(a, CAL, [causa(a.llega, CAL.sirve) < 0]) for a in varias]
    c = s._con_azar(una, CAL, s._iguales(20, 2, 1))
    assert c.rango[0] > 0 and c.p < 0.0125
    de_menos = s._centro_de_menos(varias, CAL)
    assert de_menos > 1.15 * _sube([s.simple(a, CAL) for a in varias]) > 1.15 * 5


def test_los_cuatro_aceleradores_y_el_de_las_verduras():
    """Las que no se guardan suben el doble que las que se guardan: la diferencia es la mitad de lo que suben."""
    con, sin = mundo(17, efecto=1.0), mundo(8, semilla=2, efecto=0.5)
    r = s.aceleradores({**dict(zip(s.NO_SE_GUARDAN, con)), **dict(zip(s.SE_GUARDAN, sin))}, CAL)
    assert list(r) == [s.FALTABA, s.SOBRA, s.MUCHAS, s.NO_DURA] and r[s.NO_DURA].rango[0] > 2 and r[s.NO_DURA].sube < 6 and r[s.NO_DURA].p < 0.0125
    assert all(r[k].p > 0.0125 or r[k].rango[0] < 0 for k in (s.FALTABA, s.SOBRA, s.MUCHAS))


# --- Lo que se decide ------------------------------------------------------------------------------------------------------

def _resultado(**cambia):
    """Uno que pasa todo. Los tres bordes de abajo: 4, 3 y 3,5."""
    acelera = {s.FALTABA: Cifra(2.0, (1, 3), 0.01), s.SOBRA: Cifra(-2.0, (-3, -1), 0.003), s.MUCHAS: Cifra(2.0, (1, 3), 0.02), s.NO_DURA: Cifra(2.0, (-1, 3), 0.01)}
    r = {"cifra": Cifra(6.0, (4, 8), 0.0032), "lunes y martes": Cifra(7.0, (3, 11)), "sin lo de todas": Cifra(5.5, (3.5, 8)), "E1": {"ajo": 8}, "E2": Cifra(0.5, (-1, 1.5)), "E3": Cifra(-0.5, (-1, 0.5)),
         "E5": {"sin una": 3.0}, "sin paros ni vías cortadas": 4.0, "no se guardan": Cifra(3.0, (0.1, 6)), "se pasan en la planta": Cifra(3.0, (0.1, 6)),
         "F de lunes y martes": {"ajo": 10.0}, "aceleradores": acelera}
    return {**r, **cambia}


def test_lo_mas_que_puede_decir_es_que_van_juntos():
    assert s.fallas(_resultado()) == [] and s.palabra(_resultado()) == "asociacion" and s.piso(_resultado()) == 3


@pytest.mark.parametrize(("cambia", "falla"), [
    ({"E1": {"ajo": 9, "nabo": 7}}, "E1"),
    ({"E2": Cifra(-2.1, (-3, -1))}, "E2"),
    ({"E2": Cifra(0.0, (-2.1, 2.1))}, "E2"),
    ({"E3": Cifra(1.9, (0.1, 6.1))}, "E3"),
    ({"cifra": Cifra(6.0, (4, 8), 0.0064)}, "E4"),
    ({"E5": {"sin una": 3.0, "sin otra": 2.9}}, "E5"),
    ({"sin paros ni vías cortadas": 3.9}, "sin paros"),
    ({"no se guardan": Cifra(2.9, (1, 6))}, "E6"),
    ({"se pasan en la planta": Cifra(4.0, (-0.1, 6))}, "E6"),
    ({"F de lunes y martes": {"ajo": 50.0, "nabo": 9.9}}, "F"),
    ({"sin lo de todas": Cifra(5.5, (1.9, 8))}, "piso"),
])
def test_cada_prueba_puede_fallar_sola_y_con_una_basta(cambia, falla):
    r = _resultado(**cambia)
    assert s.fallas(r) == [falla] and s.palabra(r) == "no-se-ve" and s.se_ven(r) == []


def test_que_el_precio_vuelve_solo_se_dice_si_todo_el_rango_esta_debajo_de_la_mitad():
    assert s.vuelve({"lo que queda": s.Parte(0.3, (0.2, 0.49))}) and not s.vuelve({"lo que queda": s.Parte(0.3, (0.2, 0.51))})


def test_un_acelerador_se_dice_si_sube_con_p_corregida_y_rango_fuera_del_cero():
    assert s.se_ven(_resultado()) == [s.FALTABA]


# --- Los archivos ----------------------------------------------------------------------------------------------------------

def _escribe(ruta, filas):
    with gzip.open(ruta, "wt", encoding="utf-8") as f:
        f.write("serie,lugar,fecha,valor,publicado\n" + "".join(f"{x},{s.LIMA},{d},{v},{d}\n" for x, d, v in filas))


def _filas(clave, vale, abre):
    """Cuatro semanas, los días que abre. La última no se puede usar."""
    dias = [date(2025, 9, 1) + timedelta(days=n) for n in range(28) if n % 7 < abre]
    return [(f"{clave}.{a}", d, vale if d < date(2025, 9, 22) else 9999) for a in s.VERDURAS for d in dias]


def test_lee_por_semana_y_por_dia_y_nada_de_despues(tmp_path, monkeypatch):
    _escribe(tmp_path / "siea-ingreso.csv.gz", _filas("ingreso", 10, 7))
    _escribe(tmp_path / "siea-precio-lima.csv.gz", _filas("precio-mayor", 2, 6))
    vio, tabla = [], s.Tabla
    monkeypatch.setattr(s, "Tabla", lambda filas, uso: vio.append(max(f[2] for f in filas)) or tabla(filas, uso))
    ajo = s.lee(tmp_path, desde=date(2025, 9, 1), hasta=date(2025, 9, 15))["ajo"]
    assert vio == [date(2025, 9, 21), date(2025, 9, 20)]
    assert ajo.llega.tolist() == [70] * 3 and ajo.precio.tolist() == [2] * 3 and ajo.dias_llega.shape == (3, 7) and np.isnan(ajo.dias_precio[:, 6]).all()


def test_antes_de_abrir_los_precios_van_corridos_medio_ano_o_mas_y_no_sale_ninguna_cifra(monkeypatch):
    varias, vistas = dict(zip(s.VERDURAS, mundo(3))), []
    monkeypatch.setattr(s, "lee", lambda carpeta: varias)
    monkeypatch.setattr(s, "antes", lambda a, cal: vistas.append(a) or s.simple(a, cal))
    sale = s.antes_de_abrir(None, CAL, (26, 78))
    assert list(sale) == ["F de lunes y martes", "E2", "E3"] and all(v > 0 for k in ("E2", "E3") for v in sale[k])
    primera = varias[s.VERDURAS[0]]
    for vista, corre in ((vistas[0], 26), (vistas[3], 78)):
        assert (vista.precio == np.roll(primera.precio, corre)).all() and np.array_equal(vista.dias_precio, np.roll(primera.dias_precio, corre, 0), equal_nan=True) and (vista.llega == primera.llega).all()


def _firmado():
    return json.loads((Path(s.__file__).parents[1] / "data" / "cadenas" / "partes" / "menos-llega.json").read_text(encoding="utf-8"))["menosLlega"]


def test_lo_firmado_dice_lo_que_se_midio():
    """La frase lleva el borde de abajo, no el centro: 3 y no 4,6."""
    f = _firmado()
    abajo, arriba = f["sube"]["rango"]
    assert [int(n) for n in re.findall(r"\d+", f["frase"])] == [len(s.VERDURAS), f["menos"], int(abajo)]
    assert s.PISO <= abajo <= f["en2026"] <= arriba
    assert (f["desde"], f["hasta"]) == (str(s.DESDE), str(s.HASTA)), "lo que se abrió, sin 2026"


def test_ya_no_se_nota_pide_que_lo_que_queda_incluya_el_cero_y_sea_poco():
    f = _firmado()
    abajo, arriba = f["semanas"][-1]["rango"]
    assert abajo < 0 < arriba < f["sube"]["rango"][0] / 2


def test_lo_firmado_habla_de_otras_y_no_nombra_a_ninguna():
    """Quien la lea al lado de la papa tiene que ver que no habla de ella."""
    f = _firmado()
    palabras = (f["frase"] + " " + f["vuelve"]["frase"]).lower().split()
    assert {"otras", "suele"} <= set(palabras) and f["evidencia"] == "asociacion"
    assert not [v for v in (*s.VERDURAS, *s.ALIMENTOS) if v.split("-")[0] in palabras]
