"""La próxima semana de cada número en «Lo que viene»: está en la tarjeta de su tema, entra en cada pantalla y se abre entera."""
from __future__ import annotations

from datetime import datetime, timezone

import pytest

from test_tablero_camas import dia_29, dia_real  # noqa: F401
from test_tablero_maqueta import ENCIMADOS, _se_salen
from test_tablero_pantallas import abre, sitio  # noqa: F401

pytestmark = pytest.mark.browser
EL_29 = datetime(2026, 12, 29, 18, 20, tzinfo=timezone.utc)


@pytest.mark.parametrize("letra", ["browser", "browser_letras_anchas"])
@pytest.mark.parametrize("ancho, alto", [(1366, 600), (1366, 768), (1536, 730), (1920, 1080), (390, 844)])
def test_lo_que_viene_lleva_la_proxima_semana_y_entra_en_cada_pantalla(abre, request, dia_29, letra, ancho, alto):  # noqa: F811
    page, _ = abre(dia_29, ancho=ancho, alto=alto, nav=request.getfixturevalue(letra), ahora=EL_29)
    page.goto(page.url.split("#")[0] + "#/viene")
    tarjeta = page.locator(".tb-tema", has=page.locator("[data-previstos=sanitario]"))
    tarjeta.wait_for()
    dice = " ".join(tarjeta.inner_text().split())
    assert "Próxima semana: camas ocupadas ≈ 72 %; libres para dengue ≈ 206 por día" in dice, dice
    assert [page.evaluate(ENCIMADOS), _se_salen(page, ancho, False)] == [[], []]
    assert page.evaluate("document.documentElement.scrollWidth") <= ancho
    assert ancho < 640 or page.evaluate("document.documentElement.scrollHeight - innerHeight") <= 0
    page.locator("[data-previstos=sanitario]").click()
    ventana = page.locator("dialog[open]")
    assert "La próxima semana" in ventana.inner_text() and ventana.locator("tbody tr", has_text="Camas de hospital ocupadas").count() == 1
