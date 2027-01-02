"""El Niño en caminos enteros: que devuelvan los porcentajes de cada mes sin cambiar cómo se pasa de un mes a otro."""

from datetime import date

import pytest

np = pytest.importorskip("numpy")

from enso.cadenas import caminos_nino as cn  # noqa: E402
from enso.cadenas import caminos_nino_prueba as prueba  # noqa: E402
from enso.cadenas.refresco import FuenteCambio  # noqa: E402


@pytest.fixture(scope="module")
def icen():
    """Setenta años que suben y bajan despacio, como el índice: cada mes guarda 9 décimos de lo que traía el anterior."""
    azar, v, sale = np.random.default_rng(5), 0.0, {}
    for k in range(12 * 70):
        v = 0.9 * v + azar.normal(0, 0.35)
        sale[date(1950 + k // 12, k % 12 + 1, 1)] = float(v)
    return sale


def _tabla(*renglones):
    return {"meses": [{"mes": f"2027-{i:02d}", **dict(zip(cn.INTENSIDADES, r, strict=True))} for i, r in enumerate(renglones, 1)]}


#: De extraordinario a repartido en cuatro meses. Escrita a mano: no sale del programa.
TABLA = _tabla((0, 0, 0, 0, 0, 100), (0, 0, 0, 0, 55, 45), (0, 0, 5, 20, 50, 25), (0, 10, 20, 30, 30, 10))


@pytest.fixture(scope="module")
def hechos(icen):
    metas = cn.metas_de(TABLA)
    return metas, cn.caminos(icen, metas, tandas=4)


@pytest.mark.parametrize("cuantos", [cn.PRIMEROS, cn.CAMINOS])
def test_devuelven_los_porcentajes_de_cada_mes(hechos, cuantos):
    """Contado aquí, intensidad por intensidad, con los cortes de la Nota Técnica escritos a mano."""
    _, c = hechos
    assert c.shape == (1000, 12)
    de = ((-99, -0.7), (-0.7, 0.5), (0.5, 1.3), (1.3, 2.1), (2.1, 3.5), (3.5, 99))
    for m, mes in enumerate(TABLA["meses"]):
        for (bajo, alto), i in zip(de, cn.INTENSIDADES, strict=True):
            hay = 100 * ((c[:cuantos, m] > bajo) & (c[:cuantos, m] <= alto)).mean()
            assert abs(hay - mes[i]) <= cn.TOLERA, (mes["mes"], i)


def test_en_orden_guarda_los_porcentajes_y_ningun_camino_se_cruza(hechos):
    metas, c = hechos
    o = cn.en_orden(c)
    assert all(sorted(o[:, m]) == sorted(c[:, m]) for m in range(12))
    assert (np.diff(o[: cn.PRIMEROS], axis=0) >= 0).all() and cn.apartados(o[: cn.PRIMEROS], metas) <= cn.TOLERA


def test_los_meses_van_enlazados_y_no_sueltos(hechos):
    """El camino más caliente de marzo sigue entre los más calientes en abril. Sueltos, la relación sería cero."""
    _, c = hechos
    assert np.corrcoef(c[:, 2].argsort().argsort(), c[:, 3].argsort().argsort())[0, 1] > 0.6


def test_el_freno_quita_los_pasos_que_nunca_se_vieron(icen, hechos, monkeypatch):
    metas, c = hechos
    monkeypatch.setattr(cn, "FRENO", 0.0)
    assert cn.saltos(c[:, :4]) < cn.saltos(cn.caminos(icen, metas, tandas=4)[:, :4]) / 2


def test_si_la_historia_no_llega_a_lo_que_pide_la_tabla_lo_dice(icen):
    """Frío en enero, cuando todos los caminos parten de un diciembre muy caliente: no se reparte entre los demás en silencio."""
    with pytest.raises(FuenteCambio, match="ningún camino llega a .*fria.* en el mes 1"):
        cn.rastrilla(np.full((50, 1), 5), np.array([[0.1, 0, 0, 0, 0, 0.9]]), np.ones(50))


def test_la_tabla_tiene_que_empezar_en_enero():
    corrida = {"meses": [{**x, "mes": f"2027-{i:02d}"} for i, x in enumerate(TABLA["meses"], 2)]}
    with pytest.raises(FuenteCambio, match="ya no empieza en enero"):
        cn.metas_de(corrida)


def test_lo_calido_empieza_pasando_medio_grado():
    assert cn.clases(np.array([[0.5, 0.51, 3.5, 3.51, -0.7, -0.71]])).tolist() == [[1, 2, 4, 5, 0, 0]]


def test_el_resumen_separa_seguir_calido_de_volver_a_calentarse():
    """Dos caminos de tres meses: los dos cálidos en el tercero, y solo uno sin haberse enfriado."""
    r = cn.resumen(np.array([[1.0, 1.0, 1.0], [1.0, 0.0, 1.0]]), 3)
    assert r["calido"] == [100.0, 50.0, 100.0] and r["sinCortarse"] == [100.0, 50.0, 50.0] and r["vuelve"] == 50.0


def test_el_error_es_cero_solo_si_todos_aciertan():
    """CRPS a mano: con 2 y 4, y 3 de verdad, la distancia media es 1 y lo abierto resta medio."""
    assert prueba.crps(np.array([3.0, 3.0]), 3) == 0 and prueba.crps(np.array([4.0, 2.0]), 3) == pytest.approx(0.5)


def test_el_ano_que_se_prueba_no_entra_en_la_cuenta(icen):
    """Si entrara, cambiarlo cambiaría la historia con que se pronostica."""
    raro = {d: (v + 30 if d.year == 1990 and d.month < 12 else v) for d, v in icen.items()}
    assert np.allclose(cn.historia(raro, sin=1990).resto[:, :11], cn.historia(icen, sin=1990).resto[:, :11])
    assert len(cn.historia(icen, sin=1990).resto) == len(cn.historia(icen).resto) - 1
