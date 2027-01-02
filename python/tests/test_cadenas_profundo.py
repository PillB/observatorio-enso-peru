"""Cuánto falta para entrenar cada red: las cuentas, con series hechas a mano, y las redes nuevas, que no pueden ver el futuro."""

from __future__ import annotations

import csv
import gzip
from datetime import date, timedelta

import numpy as np
import pytest

from enso.cadenas import profundo as p

LUNES = date(2024, 1, 1)


def test_dos_grupos_de_series_iguales_valen_por_dos():
    azar = np.random.default_rng(1)
    a, b = azar.normal(size=(2, 4000))
    juntas = np.array([a, 2 * a, -a, b, b + 5])  # el signo, la unidad y el nivel no hacen otra serie
    # Valores propios 3, 2 y tres ceros: 5² / (3² + 2²) = 1,92
    assert p.independientes(juntas) == pytest.approx(25 / 13, abs=0.02)


def test_un_hueco_no_vuelve_independiente_a_una_serie():
    x = np.random.default_rng(2).normal(size=3000)
    con_huecos = np.array([x, np.where(np.arange(3000) % 3 == 0, np.nan, x)])
    assert p.independientes(con_huecos) == pytest.approx(1.0, abs=0.01)


def test_cuando_se_cumple_solo_con_esperar():
    c = p.Condicion("semanas", 110, 100, 1, "")
    assert not c.cumple and c.cuando(LUNES) == LUNES + timedelta(weeks=10)
    assert c._replace(hay=110).cumple and c._replace(hay=110).cuando(LUNES) is None
    assert c._replace(por_semana=0).cuando(LUNES) is None  # un Niño más no llega por esperar semanas
    assert c._replace(pide=100 + 30 * 52).cuando(LUNES) is not None and c._replace(pide=101 + 30 * 52).cuando(LUNES) is None


def _escribe(ruta, filas):
    with gzip.open(ruta, "wt", encoding="utf-8", newline="") as f:
        csv.writer(f).writerows([["serie", "lugar", "fecha", "valor", "publicado"], *filas])


def test_las_semanas_crecen_cada_dia_y_las_variedades_no_cuentan(tmp_path):
    azar, dias = np.random.default_rng(3), [LUNES + timedelta(days=n) for n in range(7 * 120 + 3)]
    de = lambda serie: [(serie, "lima-mayor", d, f"{np.exp(v):.5f}", d) for d, v in zip(dias, np.cumsum(azar.normal(0, 0.05, len(dias))))]  # noqa: E731
    _escribe(tmp_path / "siea-precio-lima.csv.gz", de("precio-mayor.papa") + de("precio-mayor.limon") + de("precio-mayor.papa.blanca"))
    _escribe(tmp_path / "siea-precio-ciudad.csv.gz", de("precio-consumidor.papa"))
    _escribe(tmp_path / "siea-ingreso.csv.gz", de("ingreso.papa"))
    c = p.cuentas(tmp_path)
    assert c["precio"].series == 2 and c["precios"].series == 3 and c["toneladas"].series == 1
    assert c["precio"].semanas == pytest.approx(120 + 3 / 7)
    assert c["toneladas"].historias == pytest.approx((120 + 3 / 7) / 56)


def test_repetir_el_dia_no_borra_la_historia_ni_la_duplica(tmp_path):
    ruta, t = tmp_path / "historia.csv", {"red": [p.Condicion("semanas", 10, 4, 1, "")]}
    p.anota(ruta, t, LUNES)
    for hay in (5, 6):
        p.anota(ruta, {"red": [t["red"][0]._replace(hay=hay)]}, LUNES + timedelta(days=1))
    assert p.lo_de_ayer(ruta, LUNES + timedelta(days=1)) == {"red|semanas": 4.0}
    assert p.lo_de_ayer(ruta, LUNES + timedelta(days=5)) == {"red|semanas": 6.0}
    assert len(ruta.read_text().splitlines()) == 3


# --- Las redes -------------------------------------------------------------------------------------------------------------

torch = pytest.importorskip("torch")
from enso.cadenas import pronostico_curva as curva  # noqa: E402
from enso.cadenas import pronostico_energia as energia  # noqa: E402
from enso.cadenas import pronostico_gan as gan  # noqa: E402
from enso.cadenas import pronostico_inventa as inventa  # noqa: E402
from enso.cadenas import pronostico_red as chica  # noqa: E402
from enso.cadenas.pronostico_cuestiones import pregunta  # noqa: E402


@pytest.fixture(scope="module")
def lote():
    from enso.cadenas.pronostico_rasgos import filas

    q, vista = pregunta("precio-mayor"), inventa.panel("precio-mayor", 7, 200)
    return q, chica._todo(filas(vista, q._replace(objetivos=tuple(vista.claves[:5])), "P"))


@pytest.mark.parametrize("semanas", [None, 26])
def test_ningun_brazo_aprende_de_lo_que_no_se_sabia(lote, semanas):
    q, t = lote
    corte, van = 180, np.ones(len(t.z), bool)
    revuelto = t._replace(z=np.where(t.semana[..., None] + np.array(q.horizontes) > corte, 99.0, t.z))
    antes, despues = (curva.parte(x, corte, q, curva.Brazo(None, semanas), van) for x in (t, revuelto))
    for a, b in zip(antes, despues):
        np.testing.assert_array_equal(a.z, b.z)
    ajusta, prueba = antes
    assert prueba.semana.min() - ajusta.semana.max() > max(q.horizontes)  # ninguna respuesta del ajuste cae en las semanas que deciden
    if semanas:
        assert len(np.unique(ajusta.semana)) == semanas


def test_los_grupos_de_alimentos_van_uno_dentro_del_otro():
    nombres = [f"a{n}" for n in range(60)]
    cinco, quince, mas = (curva.elegidos(nombres, 5, n) for n in (5, 15, 45))
    assert [x.sum() for x in (cinco, quince, mas)] == [5, 15, 45] and cinco[:5].all()
    assert (cinco <= quince).all() and (quince <= mas).all()


def test_que_alimentos_entran_no_depende_del_orden_en_que_vienen():
    nombres = [f"a{n}" for n in range(60)]
    quince, otro_orden = curva.elegidos(nombres, 5, 15), nombres[:5] + nombres[:4:-1]
    assert {n for n, v in zip(otro_orden, curva.elegidos(otro_orden, 5, 15)) if v} == {n for n, v in zip(nombres, quince) if v}


@pytest.mark.parametrize("red", [gan, energia], ids=["gan", "energia"])
def test_la_que_inventa_finales_aprende_el_centro_y_el_ancho(red):
    """Lo que sigue es el rasgo más un ruido de desviación 0,5: el de 10 % y el de 90 % quedan a 1,28 × 0,5 = 0,64 del centro."""
    torch.set_num_threads(1)
    torch.manual_seed(0)
    x, pasado = torch.randn(1400, 2), torch.zeros(1400, 1, 26)
    z = x[:, :1] + 0.5 * torch.randn(1400, 1)
    responde = red.entrena([pasado[:1200], x[:1200], z[:1200]], [pasado[1200:], x[1200:], z[1200:]], (0.1, 0.5, 0.9), 0)
    q = responde(torch.zeros(2, 1, 26), torch.tensor([[-1.0, 0.0], [1.0, 0.0]])).detach().numpy()[:, 0]
    assert np.abs(q[:, 1] - [-1, 1]).max() < 0.3
    assert (0.64 * 2 * 0.6 < q[:, 2] - q[:, 0]).all() and (q[:, 2] - q[:, 0] < 0.64 * 2 * 1.5).all()


def test_lo_inventado_no_se_repite_entre_mercados_y_es_igual_cada_vez():
    a, b, otra = (next(iter(inventa.panel("ingreso", k, 80)._cubos.values())) for k in (1, 2, 1))
    np.testing.assert_array_equal(a, otra)
    assert not np.allclose(a[:-1], b[:-1])


def test_la_curva_dice_cuantas_semanas_faltan_o_que_no_llega_nunca():
    semanas = np.array([25.0, 100.0, 400.0])
    perdida = 0.04 + 0.1 / np.sqrt(semanas)  # 0,06, 0,05 y 0,045
    assert curva.hacen_falta(semanas, perdida, 0.0425) == pytest.approx(1600, rel=0.01)  # 0,1 / √1600 = 0,0025
    assert curva.hacen_falta(semanas, perdida, 0.0399) == float("inf")
    assert curva.hacen_falta(semanas, perdida[::-1], 0.01) == float("inf")  # si con más semanas pierde más, esperar no es la salida


def test_lo_que_inventa_la_difusion_guarda_la_relacion_entre_columnas():
    """La respuesta es el rasgo más un ruido de 0,5: entre las inventadas, la pendiente tiene que ser 1 y lo que sobra, 0,5."""
    from enso.cadenas import pronostico_difusion as difusion

    torch.set_num_threads(1)
    torch.manual_seed(0)
    x, pasado = torch.randn(1500, 2), torch.randn(1500, 1, 4)
    filas = [pasado, x, x[:, :1] + 0.5 * torch.randn(1500, 1)]
    salen = difusion.multiplica(filas, 0)
    for antes, ahora in zip(filas, salen):
        torch.testing.assert_close(ahora[:1500], antes)
        assert len(ahora) == 3000
    a, b = (v[1500:].numpy()[:, 0] for v in salen[1:])
    pendiente, _ = np.polyfit(a, b, 1)
    assert pendiente == pytest.approx(1, abs=0.15) and np.std(b - pendiente * a) == pytest.approx(0.5, abs=0.1)
    assert a.std() == pytest.approx(1, abs=0.15)


def test_el_ajuste_no_ve_las_semanas_de_despues_del_corte():
    from enso.cadenas import pronostico_ajusta as ajusta

    q, vista = pregunta("ingreso"), inventa.panel("ingreso", 7, 200)
    q = q._replace(objetivos=tuple(vista.claves[:5]))
    antes = ajusta.tareas(vista, q, 150)
    for cubo in vista._cubos.values():
        cubo[151:] = 1e6
    for a, b in zip(antes, ajusta.tareas(vista, q, 150)):
        assert len(a["target"]) == 151 == len(a["past_covariates"]["feriados"])
        np.testing.assert_array_equal(a["target"], b["target"])
