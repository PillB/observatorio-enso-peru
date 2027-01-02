"""El concurso con todos los alimentos: quién entra, que uno sin datos no calle a los demás y que nadie gane por haber callado."""

from __future__ import annotations

from datetime import date, timedelta

import pytest

np = pytest.importorskip("numpy")

from enso.cadenas import pronostico_banco as banco  # noqa: E402
from enso.cadenas import pronostico_todos as todos  # noqa: E402
from enso.cadenas.pronostico_bases import Pregunta  # noqa: E402


@pytest.mark.parametrize("nombre, y, sale", [
    ("papa", np.exp(np.tile([0.0, 0.02], 60)), "entra"),
    ("aceite", np.exp(np.tile([0.0, 0.002], 60)), "casi no cambia"),
    ("nispero", np.where(np.arange(120) % 5 == 0, np.nan, np.exp(np.tile([0.0, 0.02], 60))), "no alcanza"),  # le falta una semana de cada cinco
    ("nuevo", np.exp(np.tile([0.0, 0.02], 40)), "no alcanza"),  # 80 semanas
    ("otros-cereales", np.exp(np.tile([0.0, 0.02], 60)), "no alcanza"),
    ("con-ceros", np.where(np.arange(120) % 5 == 0, 0.0, np.exp(np.tile([0.0, 0.02], 60))), "no alcanza"),
])
def test_quien_entra(nombre, y, sale):
    assert todos.grupo_de(nombre, y) == sale


def _pregunta(n: int) -> Pregunta:
    return Pregunta(tuple((f"precio-mayor.a{k}", "lima-mayor") for k in range(n)))


def test_el_que_falla_calla_solo():
    p = _pregunta(3)

    def modelo(_, uno):
        if uno.objetivos[0][0].endswith("a1"):
            raise ValueError("sin datos")
        return np.full((1, len(p.horizontes), len(p.niveles)), float(uno.objetivos[0][0][-1]))

    q = todos.de_a_uno(modelo, None, p)
    assert np.isnan(q[1]).all() and (q[0] == 0).all() and (q[2] == 2).all()


def test_donde_un_modelo_calla_lleva_la_regla_simple_y_donde_calla_ella_no_hay_nota():
    p = _pregunta(2)
    forma = (1, 1, 2, len(p.horizontes), len(p.niveles))
    de = lambda nombre, valor: banco.Corrida([nombre], [date(2022, 1, 3) + timedelta(weeks=0)], p, np.full(forma, valor), np.ones((1, 2)), [])  # noqa: E731
    simple, solo, red = de("arima", 5.0), de("chronos-solo", 7.0), de("red", 9.0)
    simple.cuantiles[0, 0, 1] = np.nan  # la simple no contesta por el segundo
    red.cuantiles[0, 0, 0] = np.nan  # la red no contesta por el primero
    c, hay = todos.junta([simple, solo, red], "arima")
    assert hay.tolist() == [[True, False]]
    primero = {m: c.cuantiles[k, 0, 0, 0, 0] for k, m in enumerate(c.modelos)}
    assert primero == {"arima": 5.0, "chronos-solo": 7.0, "red": 5.0, "mediana": 5.0}
    assert np.isfinite(c.cuantiles).all()
