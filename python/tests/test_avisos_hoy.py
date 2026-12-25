"""La franja de avisos de la portada: las funciones con ``node --test`` y, en el navegador, que la persona la vea sin
desplazarse."""

import json
import subprocess
from pathlib import Path

import pytest

from test_browser import browser, expect, site  # noqa: F401 — fixtures
from test_geo_console import JS, _need_node

NAVIDAD = Path(__file__).parent / "fixtures" / "alertas-mapa" / "avisos-rojos-2026-12-24.json"
AVISO = Path(__file__).parent / "fixtures" / "alertas-mapa" / "aviso-senamhi-522-2026-zonas.json"


def test_funciones_con_node():
    r = subprocess.run([_need_node(), "--test", str(JS / "avisos-hoy.test.mjs")], capture_output=True, text=True, timeout=120)
    assert r.returncode == 0, r.stdout + r.stderr


@pytest.mark.browser
def test_la_portada_dice_el_rojo_en_la_primera_pantalla_del_telefono(site, browser):  # noqa: F811
    """Con el aviso N° 522 del SENAMHI (real) y la hora de esa noche: los cuatro departamentos en rojo, a la vista, y
    debajo el estado del ENFEN sigue en la primera pantalla. Quién lo dio y hasta cuándo, a un toque."""
    base, root = site
    feed = json.loads((root / "data" / "feed.json").read_text(encoding="utf-8"))
    otros = [g for g in feed["groups"] if g["id"] != "alertas"]
    feed["groups"] = [{"id": "alertas", "label": "Avisos", "items": [json.loads(AVISO.read_text(encoding="utf-8"))], "sources": [{"ok": True}]}, *otros]
    ctx = browser.new_context(viewport={"width": 390, "height": 664}, is_mobile=True, has_touch=True, locale="es-PE")
    ctx.route("**/data/feed.json*", lambda r: r.fulfill(status=200, content_type="application/json", body=json.dumps(feed)))
    try:
        pg = ctx.new_page()
        pg.clock.set_fixed_time("2026-12-21T01:50:00Z")
        pg.goto(f"{base}#/")
        rojo = pg.locator("#hoy-slot .notice-alert")
        rojo.wait_for(timeout=15000)
        assert "Lluvias: Cajamarca, Lambayeque, Piura y Tumbes." in rojo.inner_text().replace("\n", " ")
        caja = rojo.bounding_box()
        assert caja["y"] + caja["height"] <= 664, f"el rojo termina a {caja['y'] + caja['height']:.0f} px: hay que desplazarse para leerlo"
        enfen = pg.locator('[data-tour-id="official-status"] > *').first.bounding_box()
        assert enfen["y"] + 120 < 664, enfen
        assert not rojo.locator("li").first.is_visible()
        rojo.locator("summary").click()
        expect(rojo.locator("li").first).to_have_text("Lluvias, SENAMHI (Nivel 4): Cajamarca, Lambayeque, Piura y Tumbes, hasta el domingo 20, 23:59.")
    finally:
        ctx.close()


@pytest.mark.browser
def test_la_portada_abierta_toda_la_noche_avanza_con_la_hora(site, browser):  # noqa: F811
    """El aviso N° 533 real sin su primer día: abierta a las 22:34 del 24 anuncia el rojo de mañana; a las 6:34, sin
    recargar, ya está en rojo; y pasadas doce horas de la lectura dice que puede haber más. Abrir el detalle no la vuelve a
    pintar; cuando sí cambia, el detalle queda como la persona lo dejó y el foco sigue en el mismo enlace."""
    base, root = site
    feed = json.loads((root / "data" / "feed.json").read_text(encoding="utf-8"))
    aviso = json.loads(NAVIDAD.read_text(encoding="utf-8"))[0]
    aviso["detail"]["zones"] = aviso["detail"]["zones"][1:]
    feed["generatedAt"] = "2026-12-25T03:29:16+00:00"
    feed["groups"] = [{"id": "alertas", "label": "Avisos", "items": [aviso], "sources": [{"ok": True}]}, *[g for g in feed["groups"] if g["id"] != "alertas"]]
    ctx = browser.new_context(viewport={"width": 390, "height": 664}, is_mobile=True, has_touch=True, locale="es-PE")
    ctx.route("**/data/feed.json*", lambda r: r.fulfill(status=200, content_type="application/json", body=json.dumps(feed)))
    try:
        pg = ctx.new_page()
        pg.add_init_script("localStorage.setItem('enso-mi-zona', '20'); localStorage.setItem('enso-mi-zona-nombre', 'Piura')")
        pg.clock.install(time="2026-12-25T03:34:00Z")
        pg.goto(f"{base}#/")
        franja, lugar = pg.locator("#hoy-slot .notice"), pg.locator("#mine-slot")
        expect(franja).to_contain_text("Llega a rojo en los próximos días: Lluvias: Lambayeque, Piura y Tumbes.", timeout=15000)
        expect(lugar).to_contain_text("Nivel más alto en los próximos días: Rojo")
        franja.evaluate("e => { e.dataset.marca = 'la misma'; }")
        franja.locator("summary").click()
        mapa = franja.locator('a[href="#/noticias"]')
        mapa.focus()
        pg.clock.fast_forward("00:05:00")
        expect(franja).to_have_attribute("data-marca", "la misma")
        pg.clock.fast_forward("07:55:00")
        expect(franja).to_contain_text("Avisos oficiales en rojo ahora, en zonas de: Lluvias: Lambayeque, Piura y Tumbes.")
        expect(franja.locator("li").first).to_be_visible()
        expect(mapa).to_be_focused()
        expect(lugar).to_contain_text("Nivel más alto hoy: Rojo aquí")
        assert "Puede haber más" not in franja.inner_text()
        franja.locator("summary").focus()
        pg.clock.fast_forward("05:00:00")
        expect(franja).to_contain_text("Puede haber más: la última lectura es del jueves 24, 22:29")
        expect(franja.locator("summary")).to_be_focused()
        # Vencido el aviso, el texto trae enlaces antes del título del detalle: el foco no salta a uno de ellos.
        pg.clock.fast_forward(60 * 3600 * 1000)
        expect(franja).to_contain_text("No sabemos si hay avisos oficiales en rojo ahora")
        expect(franja.locator("summary")).to_be_focused()
    finally:
        ctx.close()
