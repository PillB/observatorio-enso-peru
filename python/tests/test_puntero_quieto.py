"""Un tooltip de mapa se abre cuando la persona mueve el puntero, no cuando la página se mueve debajo de un puntero
quieto (``pointerMoved`` en lib/dom.js).

El 14 dic 2026 la prueba ``test_tours_fit_every_reference_device[webkit]`` falló en dos ramas (una sin cambios en el
código del sitio): en el iPhone SE, paso 7 del tutorial de la Memoria, el tooltip del mapa tapaba la ventana del
tutorial. WebKit manda un ``pointermove`` de verdad (``isTrusted``) en el punto donde se tocó «Siguiente» cuando el
mapa se redibuja debajo; el mapa lo tomaba como «pasar el puntero». Chromium hace lo mismo al recibir un movimiento
sin desplazamiento, que es como lo reproduce la prueba de navegador.
"""

import re
import subprocess

import pytest

from test_geo_console import JS, _need_node
from tests.test_browser import PIN_VIEWS, browser, site  # noqa: F401  (fixtures compartidas)


def test_pointer_moved_with_node():
    r = subprocess.run([_need_node(), "--test", str(JS / "dom-pointer.test.mjs")], capture_output=True, text=True, timeout=120)
    assert r.returncode == 0, r.stdout + r.stderr


@pytest.mark.browser
def test_a_still_pointer_does_not_open_the_memoria_tooltip(site, browser):
    pw = pytest.importorskip("playwright.sync_api")
    expect = pw.expect
    base, _ = site
    ctx = browser.new_context(viewport={"width": 1280, "height": 900}, locale="es-PE")
    ctx.add_init_script(PIN_VIEWS + "try { localStorage.setItem('enso-medicion-no', '1'); } catch (e) {}")
    try:
        pg = ctx.new_page()
        pg.goto(f"{base}#/memoria?nivel=departamento")
        area = pg.locator(".hz-mapbox .hz-svg [data-code='20']").first
        area.scroll_into_view_if_needed(timeout=30000)
        bb = area.bounding_box()
        x, y = bb["x"] + bb["width"] / 2, bb["y"] + bb["height"] / 2
        tip = pg.locator("#hz-root .hz-tip:not([hidden])")
        # Llegar moviendo el puntero sí abre el tooltip (la prueba no pasa porque el tooltip no exista).
        pg.mouse.move(x - 40, y - 40)
        pg.mouse.move(x, y)
        expect(tip).to_have_count(1)
        expect(tip).to_contain_text("Piura")
        # Tocar abre la ficha y redibuja el mapa debajo del puntero, que no se mueve.
        pg.mouse.down()
        pg.mouse.up()
        expect(pg.locator("#hz-side")).to_contain_text("Piura", timeout=20000)
        expect(tip).to_have_count(0)
        pg.mouse.move(x, y)  # mismo punto: lo que WebKit manda solo
        pg.wait_for_timeout(300)
        expect(tip).to_have_count(0)
        # Y en cuanto el puntero se mueve, vuelve.
        pg.mouse.move(x + 3, y)
        expect(tip).to_have_count(1)
    finally:
        ctx.close()
