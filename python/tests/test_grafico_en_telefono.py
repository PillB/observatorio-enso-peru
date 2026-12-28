"""Tocar un gráfico en un teléfono: el cuadro dice el mes tocado y cabe en la pantalla."""

import re

import pytest

from test_browser import browser, go, site  # noqa: F401 — fixtures

pytestmark = pytest.mark.browser


def test_el_cuadro_dice_el_mes_tocado_y_cabe(site, browser):  # noqa: F811
    base, _ = site
    ctx = browser.new_context(viewport={"width": 390, "height": 844}, is_mobile=True, has_touch=True, locale="es-PE", reduced_motion="reduce")
    try:
        pg = ctx.new_page()
        go(pg, base, "datos")
        svg = pg.locator("#ex-chart svg.chart")
        svg.scroll_into_view_if_needed()
        anios = []
        for fraccion in (0.25, 0.6, 0.97):
            c = svg.bounding_box()
            pg.touchscreen.tap(c["x"] + c["width"] * fraccion, c["y"] + c["height"] / 2)
            tip = pg.locator("#ex-chart .tooltip")
            tip.wait_for(state="visible")
            anios.append(int(re.search(r"\b(19|20)\d\d\b", tip.inner_text()).group()))
            ancho = pg.evaluate("document.documentElement.scrollWidth")
            assert ancho <= 390, f"al tocar en {fraccion:.0%} del gráfico, la página mide {ancho} px"
            caja = tip.bounding_box()
            assert caja["x"] >= 0 and caja["x"] + caja["width"] <= 390, f"el cuadro va de {caja['x']:.0f} a {caja['x'] + caja['width']:.0f} px"
        # La serie va de 1950 a hoy: un cuarto del ancho es de antes de 1985, y el último toque, de esta década.
        assert anios[0] < 1985 < anios[1] < 2015 < anios[2], anios
    finally:
        ctx.close()
