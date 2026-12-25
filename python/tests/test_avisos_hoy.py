"""La franja de avisos de la portada y el orden de «Mi zona»: las funciones con ``node --test`` y, en el navegador, que la
persona las vea sin desplazarse."""

import json
import subprocess
from pathlib import Path

import pytest

from test_browser import browser, site  # noqa: F401 — fixtures
from test_geo_console import JS, _need_node

AVISO = Path(__file__).parent / "fixtures" / "alertas-mapa" / "aviso-senamhi-522-2026-zonas.json"


def test_funciones_con_node():
    r = subprocess.run([_need_node(), "--test", str(JS / "avisos-hoy.test.mjs")], capture_output=True, text=True, timeout=120)
    assert r.returncode == 0, r.stdout + r.stderr


@pytest.mark.browser
def test_la_portada_dice_el_rojo_en_la_primera_pantalla_del_telefono(site, browser):  # noqa: F811
    """Con el aviso N° 522 del SENAMHI (real) y la hora de esa noche: los cuatro departamentos en rojo, a la vista."""
    base, root = site
    feed = json.loads((root / "data" / "feed.json").read_text(encoding="utf-8"))
    otros = [g for g in feed["groups"] if g["id"] != "alertas"]
    feed["groups"] = [{"id": "alertas", "label": "Avisos", "items": [json.loads(AVISO.read_text(encoding="utf-8"))], "sources": [{"ok": True}]}, *otros]
    ctx = browser.new_context(viewport={"width": 390, "height": 844}, is_mobile=True, has_touch=True, locale="es-PE")
    ctx.route("**/data/feed.json*", lambda r: r.fulfill(status=200, content_type="application/json", body=json.dumps(feed)))
    try:
        pg = ctx.new_page()
        pg.clock.set_fixed_time("2026-12-21T01:50:00Z")
        pg.goto(f"{base}#/")
        rojo = pg.locator("#hoy-slot .notice-alert")
        rojo.wait_for(timeout=15000)
        assert "Lluvias: Cajamarca, Lambayeque, Piura y Tumbes." in rojo.inner_text().replace("\n", " ")
        caja = rojo.bounding_box()
        assert caja["y"] + caja["height"] <= 844, f"el rojo termina a {caja['y'] + caja['height']:.0f} px: hay que desplazarse para leerlo"
    finally:
        ctx.close()
