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
