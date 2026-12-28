"""La cabecera fija en el teléfono (informe UX del 21-12-2026): marca, botones y menú ocupaban 115 px fijos de unos
650 visibles. Ahora en el teléfono solo queda fijo el menú; en la computadora no cambia nada."""

from __future__ import annotations

import pytest

from tests.test_browser import PIN_VIEWS, browser, site  # noqa: F401  (fixtures compartidas)

pytestmark = pytest.mark.browser

pw = pytest.importorskip("playwright.sync_api")
expect = pw.expect

NO_TRACK = "try { localStorage.setItem('enso-medicion-no', '1'); } catch (e) {}"
BOXES = """() => {
  const r = (s) => document.querySelector(s).getBoundingClientRect();
  return { header: r('.site-header').bottom, row: r('.header-inner').bottom, nav: r('.nav').top };
}"""


def _scrolled(browser, base, width, height):
    ctx = browser.new_context(viewport={"width": width, "height": height}, locale="es-PE", reduced_motion="reduce")
    ctx.add_init_script(PIN_VIEWS + NO_TRACK)
    pg = ctx.new_page()
    pg.goto(f"{base}#/noticias")
    expect(pg.locator("main h1")).to_have_count(1, timeout=20000)
    top = pg.evaluate(BOXES)
    pg.evaluate("window.scrollTo(0, 1500)")
    pg.wait_for_timeout(100)
    down = pg.evaluate(BOXES)
    ctx.close()
    return top, down


def test_on_a_phone_only_the_menu_stays_fixed(site, browser):
    top, down = _scrolled(browser, site[0], 390, 844)
    assert top["header"] > 100  # arriba se ven la marca y el menú
    assert down["row"] <= 1 and abs(down["nav"]) <= 1 and down["header"] <= 60, down


def test_on_a_computer_the_whole_header_stays_fixed(site, browser):
    top, down = _scrolled(browser, site[0], 1280, 900)
    assert down == top and down["row"] > 50, (top, down)


@pytest.mark.parametrize("font", ["", "DejaVu Sans"])
def test_el_nombre_no_queda_bajo_los_botones_ni_la_cabecera_crece_cuando_llegan(site, browser, font):
    """El 25-12-2026: a 360 px el nombre pasaba a tres líneas al llegar los botones (24 px que empujaban la página), y a
    320 y 370 px el botón de la versión tapaba parte de «Observatorio». También con una letra ancha (la de los servidores
    de GitHub, 10 % más que la de este equipo), y entre 561 y 768 px, donde lo tapaban los botones con su texto."""
    ctx = browser.new_context(viewport={"width": 320, "height": 640}, locale="es-PE", bypass_csp=True)
    ctx.add_init_script(PIN_VIEWS + NO_TRACK)
    pg = ctx.new_page()
    try:
        pg.goto(f"{site[0]}#/")
        expect(pg.locator("main h1")).to_have_count(1, timeout=20000)
        if font:
            pg.add_style_tag(content=f'* {{ font-family: "{font}" !important; }}')
        # A 320 px (o con la página al 400 %) se ve «ENSO Perú», en uno o dos renglones; el nombre entero se oye (abajo).
        assert pg.locator(".brand-name").bounding_box()["width"] > 30
        for w in (320, 350, 360, 370, 374, 375, 390, 399, 400, 412, 430, 480, 560, 561, 600, 768, 820, 880, 881, 900):
            pg.set_viewport_size({"width": w, "height": 640})
            name, actions = pg.locator(".brand-name").bounding_box(), pg.locator(".header-actions").bounding_box()
            assert name["x"] + name["width"] <= actions["x"], (w, name, actions)
            # Si el nombre es más alto que los botones, la cabecera crece cuando ellos llegan y lo parten en dos.
            assert pg.locator(".brand").bounding_box()["height"] <= actions["height"], w
        pg.set_viewport_size({"width": 320, "height": 640})
        expect(pg.locator("a.brand")).to_have_accessible_name("Observatorio ENSO Perú")
    finally:
        ctx.close()
