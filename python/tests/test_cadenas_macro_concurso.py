"""Los modelos nuevos contra la autorregresión: que ninguno mire el futuro, que cada uno haga su cuenta, y que el juicio no regale premios.

Los datos son inventados.
"""

from __future__ import annotations

import pytest

np = pytest.importorskip("numpy")

from enso.cadenas import macro_concurso as co  # noqa: E402
from enso.cadenas import macro_pronostico as pr  # noqa: E402

DESDE, MESES = pr.mes(1994, 1), 200
PESOS = {"campo": 0.06, "pesca": 0.01, "industria": 0.04}


def _mundo(semilla=0, ruido=0.01):
    r = np.random.default_rng(semilla)
    estacion = 0.05 * np.sin(2 * np.pi * np.arange(MESES) / 12)[:, None]
    y = np.log(100) + np.cumsum(0.003 + ruido * r.standard_normal((MESES, 6)), axis=0) + estacion
    return pr.Mundo(DESDE, y, r.standard_normal(MESES + 60), DESDE - 60)


def _panel(semilla=1):
    return np.vstack([np.full((12, 9), np.nan), np.random.default_rng(semilla).standard_normal((MESES - 12, 9))])


# --- Lo que se conoce ----------------------------------------------------------------------------------------------------------

def test_cambiar_el_futuro_no_cambia_ningun_pronostico():
    m, panel, origen = _mundo(), _panel(), DESDE + 150
    m2 = m._replace(y=m.y.copy(), indice=m.indice.copy())
    panel2 = panel.copy()
    m2.y[150:] += 5
    m2.y[148:, :4] += 5
    m2.indice[60 + 148:] += 5
    panel2[148:] += 5
    a, b = (co.centros(co.sabe(x, p, origen), PESOS, (0, 1, 4)) for x, p in ((m, panel), (m2, panel2)))
    assert a == b


def test_el_ultimo_dato_conocido_si_cuenta():
    m, panel, origen = _mundo(), _panel(), DESDE + 150
    base = co.centros(co.sabe(m, panel, origen), PESOS, (0, 4))
    m.y[147, 0] += 0.05
    nuevo = co.centros(co.sabe(m, panel, origen), PESOS, (0, 4))
    assert all(nuevo[k, 0, 3] != base[k, 0, 3] for k in ("estable", "factores", "cresta", "sectores"))


def test_cada_fila_va_con_lo_que_paso_a_esa_distancia():
    m, origen = _mundo(), DESDE + 120
    s = co.sabe(m, _panel(), origen)
    x, y, hoy = co.tabla(s, 4, 6)
    visto = m.hasta(origen)
    assert y[-1] == pytest.approx(pr.resultado(visto.y, 4, 119))
    assert x[-1][0] == pytest.approx(pr.resultado(visto.y, 4, 119 - 6 - 1))
    assert hoy[0] == pytest.approx(pr.resultado(visto.y, 4, 119))
    assert co.tabla(s, 0, 6)[1][-1] == pytest.approx(pr.resultado(visto.y, 0, 117))
    assert hoy[-4] == m.indice[60 + 117]
    assert len(co.tabla(s, 4, 6, False)[2]) == len(hoy) - 4


# --- Cada cuenta ---------------------------------------------------------------------------------------------------------------

def test_los_tres_tratos():
    v = np.linspace(100, 123, 24)
    assert co.trata(v, "vol")[12] == pytest.approx(12)
    assert co.trata(v, "tasa")[23] == pytest.approx(12)
    assert co.trata(v, "ya").tolist() == v.tolist()
    with pytest.raises(ValueError, match="otro"):
        co.trata(v, "otro")


def test_los_factores_encuentran_lo_que_mueve_a_todas():
    r = np.random.default_rng(3)
    comun = r.standard_normal(100)
    panel = np.vstack([np.full((12, 30), np.nan), comun[:, None] * r.uniform(1, 3, 30) + 0.3 * r.standard_normal((100, 30))])
    panel[40, 0] = np.nan
    f = co.factores(panel)
    assert f.shape == (112, 4)
    assert abs(np.corrcoef(f[12:, 0], comun)[0, 1]) > 0.98


def test_la_cresta_encuentra_una_recta_y_encoge_el_ruido():
    r = np.random.default_rng(4)
    x = r.standard_normal((150, 12))
    hoy = np.full(12, 1.0)
    assert co.cresta(x, 2 + 3 * x[:, 0] + 0.1 * r.standard_normal(150), hoy) == pytest.approx(5, abs=0.2)
    solo_ruido = r.standard_normal(150)
    suelta = co._cresta(x, solo_ruido, 3 * hoy, 1e-6)
    assert abs(co.cresta(x, solo_ruido, 3 * hoy) - solo_ruido.mean()) < abs(suelta - solo_ruido.mean())


def test_el_var_estable_sigue_la_tendencia_y_la_estacion():
    m = _mundo(ruido=1e-6)
    camino = co.camino_estable(m.hasta(DESDE + 150), 165)
    assert camino[:166] == pytest.approx(m.y[:166], abs=2e-3)


def test_el_var_estable_respeta_los_precios_ya_conocidos():
    visto = _mundo().hasta(DESDE + 150)
    camino = co.camino_estable(visto, 160)
    assert camino[148:150, 4].tolist() == pytest.approx(visto.y[148:150, 4].tolist())


@pytest.mark.parametrize("distancia", pr.DISTANCIAS)
def test_los_sectores_suman_el_total(distancia):
    """El campo crece 10 % al año y el resto nada: el PBI crece lo que el campo pesa."""
    y = np.full((MESES, 6), np.log(100.0))
    y[:, 1] += np.log(1.1) * np.arange(MESES) / 12
    campo = np.exp(y[:, 1])
    y[:, 0] = np.log(94 + 0.06 * campo)
    visto = pr.Mundo(DESDE, y, np.zeros(MESES + 60), DESDE - 60).hasta(DESDE + 150)
    destino = 150 + distancia
    antes = [destino - 12 - k - (12 if distancia == 12 else 0) for k in range(3)]
    debe = 10 * 0.06 * campo[antes].sum() / (94 + 0.06 * campo[antes]).sum()
    assert co.por_sectores(visto, PESOS | {"pesca": 0.0, "industria": 0.0}, destino) == pytest.approx(debe, rel=1e-3)


def test_el_rango_se_estira_con_el_vaiven():
    errores = [(x, 1.0) for x in np.linspace(-1, 1, 41)]
    calmo, inquieto = (co.rango_que_cambia(0.0, errores, v) for v in (1.0, 2.0))
    assert inquieto == pytest.approx(2 * calmo)
    assert co.rango_que_cambia(0.0, errores[:10], 1.0) is None


def test_el_vaiven_pesa_mas_lo_nuevo():
    m = _mundo()
    s = co.sabe(m, _panel(), DESDE + 150)
    al_final, al_inicio = s.g.copy(), s.g.copy()
    al_final[140:145, 0] += [3, -3, 3, -3, 3]
    al_inicio[30:35, 0] += [3, -3, 3, -3, 3]
    assert co.vaiven(s._replace(g=al_final), 0) > 2 * co.vaiven(s._replace(g=al_inicio), 0)


# --- El juicio -----------------------------------------------------------------------------------------------------------------

def _nota(modelo, origen=pr.ELEGIR, serie=0, distancia=3, real=0.0, centro=0.0):
    return pr.Nota(origen, modelo, serie, distancia, real, centro + np.array([-3, -2, -1, 0, 1, 2, 3.0]))


def test_la_media_promedia_cuantiles_y_pide_que_esten_todos():
    sale = co.media([_nota("a", centro=0), _nota("b", centro=4), _nota("a", origen=pr.ELEGIR + 1)], ("a", "b"))
    assert [(n.modelo, n.origen, n.cuantiles[3]) for n in sale] == [("media", pr.ELEGIR, 2.0)]


def test_cada_pregunta_pesa_igual_aunque_una_falle_diez_veces_mas():
    notas = [_nota(k, o, s, h, centro=c * (10 if s else 1)) for o in range(pr.ELEGIR, pr.ELEGIR + 3) for s in (0, 1) for h in pr.DISTANCIAS for k, c in (("r", 20), ("x", 10))]
    notas.append(_nota("r", pr.ELEGIR + 9))
    origenes, p = co.por_origen(notas, "r", (0, 1))
    assert origenes == [pr.ELEGIR, pr.ELEGIR + 1, pr.ELEGIR + 2]
    assert p["r"] == pytest.approx(1)
    una, otra = (_nota("x", serie=s, centro=c).perdida / _nota("r", serie=s, centro=2 * c).perdida for s, c in ((0, 10), (1, 100)))
    assert p["x"] == pytest.approx((una + otra) / 2)


def test_abrir_el_rango_no_mejora_el_medio():
    angosto = [_nota("r", h, 0, d, real=8) for h in range(pr.ELEGIR, pr.ELEGIR + 2) for d in pr.DISTANCIAS]
    ancho = [n._replace(modelo="x", cuantiles=3 * n.cuantiles) for n in angosto]
    assert co.por_origen(angosto + ancho, "r", (0,))[1]["x"][0] < 1
    assert co.por_origen(angosto + ancho, "r", (0,), solo_el_medio=True)[1]["x"] == pytest.approx(1)


def _series(semilla, mejora, n=132, modelos=9):
    """Diferencias que se parecen de un mes a otro, como las de pronósticos que se enciman."""
    r = np.random.default_rng(semilla)
    ruido = np.array([np.convolve(r.standard_normal(n + 11), np.ones(12) / 12 ** 0.5, "valid") for _ in range(modelos)])
    return list(range(pr.ELEGIR, pr.ELEGIR + n)), {"r": np.ones(n), **{f"m{j}": 1 - 0.1 * ruido[j] - (mejora if j == 0 else 0) for j in range(modelos)}}


def test_si_nadie_gana_casi_nunca_hay_premio():
    premios = 0
    for semilla in range(300):
        o, p = _series(semilla, 0)
        premios += any(j.p <= co.CORTE for j in co.juzga(o, p, "r", [k for k in p if k != "r"]).values())
    assert premios <= 300 * 0.09


def test_el_que_gana_de_verdad_se_lleva_el_premio():
    o, p = _series(1, 0.4)
    j = co.juzga(o, p, "r", [k for k in p if k != "r"])
    assert j["m0"].gana == pytest.approx(40, abs=8)
    assert j["m0"].rango[0] < j["m0"].gana < j["m0"].rango[1]
    assert co.pasa(j["m0"], 80)
    assert not co.pasa(j["m0"], 60)
    assert not any(co.pasa(j[f"m{k}"], 80) for k in range(1, 9))


def test_una_ganancia_de_un_solo_anio_se_nota():
    o, p = _series(1, 0, modelos=1)
    p["m0"] = np.ones(132) + 0.001
    p["m0"][24:36] = 0
    j = co.juzga(o, p, "r", ["m0"])["m0"]
    assert j.gana > 5
    assert j.sin_su_mejor_anio < 0
    assert [x > 0 for x in j.por_tramo] == [True, False, False]
    assert not co.pasa(j._replace(p=0.0), 80)
