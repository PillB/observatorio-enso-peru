"""La herramienta del sistema de mercados: que la luz no mezcle dos series y que ningún rango conozca errores futuros."""
import pytest

np = pytest.importorskip("numpy")

from enso.cadenas import macro_pronostico as pr  # noqa: E402
from enso.cadenas import sistema_mercados as sm  # noqa: E402
from tools import cadenas_sistema as t  # noqa: E402


def _panel(semilla=0):
    largo = pr.EXAMEN - t.DESDE + 24
    pasos = np.random.default_rng(semilla).normal(0.003, 0.01, (largo, len(sm.NOMBRES)))
    return sm.Panel(t.DESDE, np.cumsum(pasos, axis=0), np.zeros(largo))


def _centros(mercado, h=3):
    return {("autorregresion", mercado, h): {o: 3.0 for o in t.ORIGENES}}


def test_la_luz_empalma_sin_salto_y_la_tarifa_recupera_la_inflacion():
    largo, corte = 240, t.TARIFA - t.DESDE
    servicios, precios = np.arange(largo) * 0.01, np.arange(largo) * 0.002
    tarifa = np.where(np.arange(largo) >= corte, 7.0, np.nan)
    luz = t._luz({"servicios": servicios, "tarifa": tarifa, "precios": precios})
    assert luz[corte] == pytest.approx(servicios[corte])
    assert np.diff(luz)[corte:] == pytest.approx(0.002)
    assert np.diff(luz)[:corte] == pytest.approx(0.01)


def test_ningun_anio_de_luz_mezcla_las_dos_series():
    resultados = [n.origen + 3 for n in t.notas(_panel(), _centros("luz"))]
    assert not set(resultados) & set(range(t.TARIFA, t.TARIFA + 12))
    assert {t.TARIFA - 1, t.TARIFA + 12} <= set(resultados)
    assert set(range(t.TARIFA, t.TARIFA + 12)) <= {n.origen + 3 for n in t.notas(_panel(), _centros("comida"))}


def test_lo_que_pasa_despues_no_cambia_el_rango_de_antes():
    p, corte = _panel(), pr.ELEGIR + 60
    otro = p._replace(y=p.y.copy())
    otro.y[corte - t.DESDE:] += 0.5
    def rangos(q):
        return {n.origen: tuple(n.cuantiles) for n in t.notas(q, _centros("comida")) if n.origen <= corte}
    assert rangos(p) == rangos(otro)
    assert len(rangos(p)) > 50


def test_nada_de_2017_entra():
    assert max(n.origen + n.distancia for n in t.notas(_panel(), _centros("combustible", 12))) < pr.EXAMEN


def test_el_arrastre_usa_los_meses_que_ya_pasaron():
    estacion = np.tile(np.r_[np.full(6, 0.02), np.full(6, -0.01)], 10)
    y = np.concatenate([[0.0], np.cumsum(estacion)])
    salto = y.copy()
    salto[-4:] += 0.1
    def dice(v, h):
        return pr.arrastre(v, t.DESDE, t.DESDE + len(v) - 1 + h)
    assert dice(y, 3) == pytest.approx(100 * (np.exp(0.06) - 1), abs=0.01)
    assert dice(salto, 3) > dice(y, 3) + 8
    assert abs(dice(salto, 12) - dice(y, 12)) < 3
