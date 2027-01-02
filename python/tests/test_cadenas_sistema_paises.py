"""Los mismos modelos en otros países: que las series que faltan no estorben, que las regiones pesen lo mismo y que nada mire adelante."""
import pytest

np = pytest.importorskip("numpy")

from enso.cadenas import macro_pronostico as pr  # noqa: E402
from enso.cadenas import sistema_mercados as sm  # noqa: E402
from tools import cadenas_sistema_paises as t  # noqa: E402

FALTAN = [sm.NOMBRES.index(k) for k in ("urea", "luz", "gwh", "cosecha", "pbi")]


def _panel(semilla=0, largo=200):
    y = np.cumsum(np.random.default_rng(semilla).normal(0.003, 0.01, (largo, len(sm.NOMBRES))), axis=0)
    y[:, FALTAN] = 0
    return sm.Panel(t.DESDE, y, np.zeros(largo))


def test_lo_que_falta_no_tiene_ecuacion_y_se_queda_quieto():
    p = _panel().hasta(t.DESDE + 180)
    s = sm.aprende(p)
    assert set(s.pesos) == {"combustible", "comida", "resto"}
    camino = sm.camino(s, p, 191)
    assert np.isfinite(camino).all()
    assert camino[:, FALTAN] == pytest.approx(0)
    assert np.isfinite(sm.camino_vecm(p, 191)[:, sm.NOMBRES.index("comida")]).all()


def test_ningun_centro_mira_adelante():
    p = _panel()
    otro = p._replace(y=p.y.copy())
    otro.y[150:] += 1
    assert t.centros(p, t.DESDE + 150) == t.centros(otro, t.DESDE + 150)
    assert t.centros(p, t.DESDE + 151) != t.centros(otro, t.DESDE + 151)


def _notas(falla, modelo_falla, origenes):
    q = np.linspace(-3, 3, 7)
    return [pr.Nota(o, m, 2, h, v, q) for o in origenes for h in pr.DISTANCIAS for m, v in (("arrastre", falla), ("vecm", modelo_falla))]


def test_cada_region_pesa_lo_mismo_por_mas_paises_que_tenga():
    o = range(pr.ELEGIR, pr.ELEGIR + 24)
    notas = {"AUT": _notas(5, 5, o), "BEL": _notas(5, 5, o), "DEU": _notas(5, 5, o), "COL": _notas(5, 0, o)}
    _, regiones = t.por_region(notas, "arrastre", 2)
    una = regiones["América"]["vecm"][0]
    assert una < 0.5
    assert t._junta_regiones(regiones)["vecm"] == pytest.approx((1 + una) / 2)
    assert t._junta_regiones(regiones, "América")["vecm"] == pytest.approx(1)


def test_una_hoja_con_un_mes_vacio_no_entra():
    meses = [f"{m // 12}{m % 12 + 1:02d}" for m in range(t.DESDE, t.FIN)]
    completo, hueco = [100.0] * len(meses), [100.0] * 7 + [None] + [100.0] * (len(meses) - 8)
    assert list(t._hoja([("Country Code", *meses), ("AAA", *completo), ("BBB", *hueco)])) == ["AAA"]
