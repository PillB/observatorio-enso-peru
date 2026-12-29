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


def _aviso(i: int, hazard: str, deps: list[str], days: tuple[int, int]) -> dict:
    """Un aviso rojo sintético, de ``days[0]`` a ``days[1]`` días desde el 30 de julio de 2025 (hay una alerta de la DHN)."""
    from datetime import datetime, timedelta, timezone
    day = lambda n: (datetime(2025, 7, 30, 4, 24, tzinfo=timezone.utc) + timedelta(days=n)).isoformat()  # noqa: E731
    return {"id": f"x{i}", "kind": "pronostico", "institution": "SENAMHI", "title": f"Aviso {i}", "hazards": [hazard], "date": day(-1),
            "url": f"https://www.senamhi.gob.pe/{i}", "severity": {"rank": 3, "label": "Rojo"}, "valid": {"from": day(days[0]), "until": day(days[1])},
            "geo": {"places": [{"code": d} for d in deps]}}


TODOS = [f"{d:02d}" for d in range(1, 26)]
HOY_, MANANA_ = (-1, 1), (1.5, 2)
#: Las noches más cargadas: la del 25-12-2026 (cinco peligros en rojo) detuvo la publicación por esta medida.
NOCHES = {
    "como-el-25-de-diciembre": ([("lluvias", ["04", "14", "18", "20", "23", "24"], HOY_), ("calor", TODOS[:14], HOY_), ("inundacion", ["20"], HOY_),
                                 ("incendio", ["01", "15", "21"], HOY_), ("viento", ["04", "18", "23"], MANANA_)], 0, 15),
    "muchos-peligros-y-faltan-fuentes": ([(h, TODOS, HOY_) for h in ("lluvias", "calor", "oleaje", "viento", "incendio", "inundacion", "sequia")]
                                         + [("frio", TODOS, MANANA_)], 0, 11),
    "nombres-largos": ([("viento", ["03", "14", "17"], HOY_), ("incendio", TODOS[:4], HOY_), ("sismo", ["08", "11", "19"], MANANA_), ("frio", ["12"], MANANA_)], 0, 15),
    "alerta-de-tsunami-y-mas": ([(h, TODOS, HOY_) for h in ("inundacion", "viento", "incendio", "calor")] + [("frio", TODOS, MANANA_)], 4, 11),
    "evaluacion-de-tsunami-y-mas": ([(h, TODOS, HOY_) for h in ("inundacion", "lluvias", "oleaje", "viento", "incendio")] + [("calor", TODOS, MANANA_)], 1, 11),
    "alerta-de-tsunami-sin-leer": ([("frio", TODOS, MANANA_)], 4, 3),
}


@pytest.mark.browser
@pytest.mark.parametrize("noche", NOCHES)
def test_la_franja_cabe_en_un_telefono(site, browser, noche):  # noqa: F811
    """Con cualquier cantidad de avisos en rojo, la franja se ve entera y deja el estado del ENFEN en la primera pantalla. La
    medida se hace con noches fijas y no solo con la del día: un país lleno de avisos no puede detener la publicación."""
    base, root = site
    avisos, boletines, ok = NOCHES[noche]
    dhn = json.loads((NAVIDAD.parent / "boletines-dhn-tsunami.json").read_text(encoding="utf-8"))
    items = [_aviso(i, *a) for i, a in enumerate(avisos)] + [b for b in dhn if "#31-2025-" in b["url"] and int(b["url"][-1]) <= boletines]
    feed = json.loads((root / "data" / "feed.json").read_text(encoding="utf-8"))
    feed["generatedAt"] = "2025-07-30T04:20:00+00:00"
    feed["groups"] = [{"id": "alertas", "label": "Avisos", "items": items, "sources": [{"id": f"s{i}", "name": f"Fuente {i}", "ok": i < ok} for i in range(15)]},
                      *[g for g in feed["groups"] if g["id"] != "alertas"]]
    ctx = browser.new_context(viewport={"width": 390, "height": 664}, is_mobile=True, has_touch=True, locale="es-PE")
    ctx.route("**/data/feed.json*", lambda r: r.fulfill(status=200, content_type="application/json", body=json.dumps(feed)))
    try:
        pg = ctx.new_page()
        pg.clock.set_fixed_time("2025-07-30T04:24:00Z")
        pg.goto(f"{base}#/")
        franja = pg.locator("#hoy-slot .notice:not(.hoy-lee)")
        franja.wait_for(timeout=15000)
        enfen = pg.locator('[data-tour-id="official-status"] > *').first.bounding_box()
        assert enfen["y"] + 120 < 664, (enfen, franja.bounding_box(), franja.inner_text())
        assert franja.locator("summary").is_visible()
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
        mapa = franja.locator('a[href="#/noticias?ver=mapa"]')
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
