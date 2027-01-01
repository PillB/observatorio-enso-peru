"""Las dos columnas de las tarjetas en el navegador: se ven enteras en cada pantalla, no se pisan, y la ventana dice lo mismo que la tarjeta."""
from __future__ import annotations

import pytest

from test_tablero_maqueta import ENCIMADOS, _se_salen
from test_tablero_pantallas import abre, sitio  # noqa: F401
from test_tablero_periodo import _con_historia
from test_tablero_personal import dia_con_modelos, dia_real  # noqa: F401

pytestmark = pytest.mark.browser
# Cada tarjeta con columnas: dónde está el total, dónde la otra columna, y qué letra de ella queda cortada.
COLUMNAS = """() => [...document.querySelectorAll('.tb-dos')].filter((d) => d.checkVisibility()).map((d) => {
  const kpi = d.closest('button'), total = kpi.querySelector('b').getBoundingClientRect(), c = d.getBoundingClientRect(), k = kpi.getBoundingClientRect();
  return { id: kpi.dataset.kpi, partes: [...d.querySelectorAll('.tb-dos-f > b')].map((b) => b.textContent), aLaDerecha: c.left >= total.right - 1,
    dentro: c.right <= k.right + 1 && c.bottom <= k.bottom + 1, letra: Math.min(...[...d.querySelectorAll('b')].map((b) => parseFloat(getComputedStyle(b).fontSize))) };
})"""


def _bien_puesta(x: dict, partes: int) -> bool:
    con_cifra = [p for p in x["partes"] if "%" in p or p == "s/d"]
    return x["aLaDerecha"] and x["dentro"] and x["letra"] >= 10.5 and len(con_cifra) == len(x["partes"]) == partes


@pytest.mark.parametrize("letra", ["browser", "browser_letras_anchas"])
@pytest.mark.parametrize("periodo, partes", [("temporada", 2), ("semana", 1)])
@pytest.mark.parametrize("ancho, alto", [(1366, 600), (1366, 768), (1536, 730), (1920, 1080), (390, 844)])
def test_las_dos_columnas_se_ven_enteras_en_cada_pantalla(abre, request, dia_con_modelos, letra, ancho, alto, periodo, partes):  # noqa: F811
    page, _ = abre(_con_historia(dia_con_modelos), ancho=ancho, alto=alto, nav=request.getfixturevalue(letra), periodo=periodo)
    son = page.evaluate(COLUMNAS)
    assert {"dengue", "leptospirosis"} <= {x["id"] for x in son}
    assert [x for x in son if not _bien_puesta(x, partes)] == []
    assert [page.evaluate(ENCIMADOS), _se_salen(page, ancho, False)] == [[], []]
    assert ancho < 640 or page.evaluate("document.documentElement.scrollHeight - innerHeight") <= 0


def test_la_ventana_de_la_tarjeta_repite_el_total_y_sus_partes(abre, dia_con_modelos):  # noqa: F811
    page, _ = abre(_con_historia(dia_con_modelos), periodo="temporada")
    dengue = next(x for x in page.evaluate(COLUMNAS) if x["id"] == "dengue")
    total = page.locator("[data-kpi='dengue'] > b").first.inner_text()
    page.locator("[data-lista='dengue']").first.click()
    dice = page.locator("dialog[open]").inner_text()
    assert "El total y qué parte es reciente" in dice
    assert all(p in dice for p in (total, *dengue["partes"]))
