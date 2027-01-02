"""El sistema de combustible, luz y comida, con economías inventadas donde se sabe qué mueve a qué."""

from __future__ import annotations

import pytest

np = pytest.importorskip("numpy")

from enso.cadenas import sistema_mercados as sm  # noqa: E402
from enso.cadenas.macro_datos import mes  # noqa: E402

DESDE, LARGO = mes(1994, 1), 276


def _panel(semilla=0, pasa=0.5, cosecha=-0.3, ruido=0.004, golpe=0.05, al_plato=0.0):
    """``pasa``: cuánto del petróleo llega al grifo. ``cosecha``: cuánto sube la comida si hay menos."""
    r = np.random.default_rng(semilla)
    n = len(sm.NOMBRES)
    y = np.zeros((LARGO, n))
    golpes = r.standard_normal((LARGO, n)) * np.array([0.08, 0.05, 0.08, 0.012, ruido, ruido, 0.02, golpe, ruido, 0.002, 0.01])
    i = {k: j for j, k in enumerate(sm.NOMBRES)}
    for t in range(1, LARGO):
        y[t] = y[t - 1] + golpes[t]
        y[t, i["combustible"]] += pasa * (y[t, i["petroleo"]] + y[t, i["dolar"]] - y[t - 1, i["petroleo"]] - y[t - 1, i["dolar"]])
        y[t, i["comida"]] += al_plato * (y[t, i["combustible"]] - y[t - 1, i["combustible"]])
        y[t, i["cosecha"]] -= 0.3 * y[t - 1, i["cosecha"]]
        y[t, i["comida"]] += cosecha * (y[t, i["cosecha"]] - y[t - 1, i["cosecha"]])
    estacion = 0.05 * np.sin(2 * np.pi * np.arange(LARGO) / 12)
    y[:, i["cosecha"]] += estacion
    mar = np.convolve(r.standard_normal(LARGO + 11), np.ones(12) / 3.5, "valid")
    return sm.Panel(DESDE, y + 4, mar)


def _peso(s, ecuacion, k):
    return s.pesos[ecuacion][2 + k]


def test_cambiar_el_futuro_no_cambia_ningun_pronostico():
    p, o = _panel(), DESDE + 200
    otro = p._replace(y=p.y.copy(), mar=p.mar.copy())
    otro.y[200:] += 3
    for k, n in sm.TARDA.items():
        otro.y[200 - n + 1:, sm.NOMBRES.index(k)] += 3
    otro.mar[198:] += 3
    a, b = sm.centros(p, o, (3, 12)), sm.centros(otro, o, (3, 12))
    for k in a:
        if k[0] != "sistema-sabiendo":
            assert a[k] == pytest.approx(b[k]), k
    assert a["sistema-sabiendo", "combustible", 3] != pytest.approx(b["sistema-sabiendo", "combustible", 3])


def test_aprende_cuanto_pasa_del_petroleo_al_grifo():
    for pasa in (0.1, 0.8):
        s = sm.aprende(_panel(pasa=pasa))
        assert _peso(s, "combustible", 0) == pytest.approx(pasa, abs=0.1)


def test_sin_datos_que_digan_nada_manda_la_teoria():
    usados = sm.ECUACIONES["combustible"]
    x = np.random.default_rng(1).standard_normal((60, 2 + len(usados))) * 1e-6
    x[:, 0] = 1
    b = sm._hacia_la_teoria(x, np.random.default_rng(2).standard_normal(60), usados)
    assert b[2:] == pytest.approx([u.media for u in usados], abs=1e-3)


def test_un_golpe_del_petroleo_llega_a_la_comida_solo_con_enlaces():
    p = _panel(al_plato=0.3)
    golpe = p._replace(y=p.y.copy())
    golpe.y[-1, 0] += 0.5
    def llega(enlazado, cual):
        s = sm.aprende(p, enlazado)
        a, b = (sm.camino(s, x.hasta(DESDE + LARGO), LARGO + 12) for x in (p, golpe))
        return (b - a)[LARGO + 6, sm.NOMBRES.index(cual)]
    assert llega(True, "combustible") > 0.1
    assert llega(True, "comida") > 0.02
    assert llega(False, "comida") == pytest.approx(0, abs=1e-12)
    assert llega(False, "combustible") > 0.1


def test_aprende_cuanto_sube_la_comida_si_hay_menos():
    cual = next(k for k, u in enumerate(sm.ECUACIONES["comida"]) if u.enlace)
    mucho, nada = (np.mean([_peso(sm.aprende(_panel(s, cosecha=c)), "comida", cual) for s in range(6)]) for c in (-0.3, 0.0))
    assert mucho < -0.2
    assert abs(nada) < 0.1


def test_lo_ya_conocido_se_respeta():
    p = _panel().hasta(DESDE + 200)
    s = sm.aprende(p)
    for c in (sm.camino(s, p, 210), sm.camino(s, p, 210, corrige=True), sm.camino_bvar(p, 210), sm.camino_vecm(p, 210)):
        for k in ("combustible", "comida"):
            i = sm.NOMBRES.index(k)
            assert c[:200, i] == pytest.approx(p.y[:200, i])
            assert np.isfinite(c[200:, i]).all()


def test_la_estacion_vuelve_y_suma_cero():
    p = _panel(golpe=0.005)
    s = sm.aprende(p)
    c = sm.NOMBRES.index("cosecha")
    assert s.estacion.sum(axis=0) == pytest.approx(0)
    de_verdad = 0.05 * np.diff(np.sin(2 * np.pi * np.arange(13) / 12))
    assert np.corrcoef(s.estacion[np.arange(1, 13) % 12, c], de_verdad)[0, 1] > 0.9


def test_saber_el_petroleo_ayuda_si_el_petroleo_manda():
    p = _panel(pasa=0.8)
    fallas = {"sistema": [], "sistema-sabiendo": []}
    for o in range(DESDE + 150, DESDE + 250, 10):
        c = sm.centros(p, o, (6,))
        for k in fallas:
            fallas[k].append(abs(c[k, "combustible", 6] - sm.en_un_anio(p.y, "combustible", o - DESDE + 6)))
    assert np.mean(fallas["sistema-sabiendo"]) < 0.5 * np.mean(fallas["sistema"])


def test_el_vecm_junta_lo_que_vuelve_junto():
    r = np.random.default_rng(5)
    p = _panel()
    y = p.y.copy()
    i = {k: j for j, k in enumerate(sm.NOMBRES)}
    y[:, i["combustible"]] = 0.5 * (y[:, i["petroleo"]] + y[:, i["dolar"]]) + 0.01 * r.standard_normal(LARGO)
    y[-1, i["combustible"]] -= 0.2
    c = sm.camino_vecm(sm.Panel(DESDE, y, p.mar).hasta(DESDE + LARGO), LARGO + 6)
    assert c[LARGO + 6, i["combustible"]] - y[-1, i["combustible"]] > 0.12


def test_la_correccion_quita_lo_que_una_ecuacion_venia_fallando():
    q = _panel().hasta(DESDE + LARGO)
    s, i = sm.aprende(q), sm.NOMBRES.index("resto")
    torcido = s._replace(pesos=s.pesos | {"resto": s.pesos["resto"] + np.eye(len(s.pesos["resto"]))[0] * 0.01})
    bien, sin, con = (sm.camino(x, q, LARGO + 6, corrige=k)[LARGO + 6, i] for x, k in ((s, False), (torcido, False), (torcido, True)))
    assert sin - bien > 0.05
    assert abs(con - bien) < 0.5 * abs(sin - bien)


def test_la_autorregresion_es_la_de_siempre():
    from enso.cadenas import macro_pronostico as pr

    y = _panel(3).y
    viejo = pr.Mundo(DESDE, np.column_stack([y[:, 8]] * 6), np.zeros(LARGO), DESDE)
    for h in (3, 12):
        assert sm.autorregresion(y, "comida", LARGO + h) == pytest.approx(pr.autorregresion(viejo, 4, LARGO + h), rel=1e-6)


def _solo_petroleo(pasa, salto):
    """El grifo sigue al petróleo en tres partes, y el petróleo da un salto el último mes."""
    dx = np.random.default_rng(4).normal(0, 0.05, 160)
    dx[-1] = salto
    d = 0.002 + sum(w * np.r_[np.zeros(k), dx[:len(dx) - k]] for k, w in enumerate(pasa))
    y = np.zeros((161, len(sm.NOMBRES)))
    y[1:, sm.NOMBRES.index("petroleo")], y[1:, sm.NOMBRES.index("combustible")] = np.cumsum(dx), np.cumsum(d)
    return sm.Panel(DESDE, y, np.zeros(161)), d


def test_el_grifo_cobra_lo_que_debe_y_nada_mas():
    p, d = _solo_petroleo((0.3, 0.2, 0.1), 0.4)
    def falta(h, debe):
        return 100 * (np.exp(d[len(d) - 12 + h:].sum() + 0.002 * h + debe) - 1)
    assert sm.grifo(p, 161) == pytest.approx(falta(1, 0.4 * 0.2 + dx_antes(p) * 0.1), abs=0.01)
    assert sm.grifo(p, 160 + 12) == pytest.approx(100 * (np.exp(0.024 + 0.4 * 0.3 + dx_antes(p) * 0.1) - 1), abs=0.01)


def dx_antes(p):
    x = p.y[:, sm.NOMBRES.index("petroleo")]
    return x[-2] - x[-3]


def test_cada_precio_usa_su_regla_y_ninguna_mira_adelante():
    entero = _panel()
    p = entero.hasta(DESDE + LARGO - 20)
    despues = entero._replace(y=entero.y.copy())
    despues.y[LARGO - 20:] += 1
    for cual in ("combustible", "comida", "luz"):
        assert sm.regla(p, cual, len(p.y) + 3) == sm.regla(despues.hasta(DESDE + LARGO - 20), cual, len(p.y) + 3)
    assert sm.regla(p, "combustible", len(p.y) + 3) == sm.grifo(p, len(p.y) + 3)
