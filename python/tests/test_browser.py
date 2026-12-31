"""Recorridos de usuario en Chromium sobre el sitio construido.

Se ejecutan con ``pytest -m browser --site-dir=../public`` después de
generar ``public/data`` (en CI, con las fuentes capturadas). Se usan
roles y textos visibles, no funciones internas de la aplicación.
"""

from __future__ import annotations

import copy
import functools
import http.server
import json
import os
import re
import threading
from datetime import datetime, timedelta, timezone
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

import mi_zona_regla as regla
import pytest

pytestmark = pytest.mark.browser

pw = pytest.importorskip("playwright.sync_api")
expect = pw.expect

ROUTES = ["", "costero", "pacifico", "oceano", "mapa", "historia", "memoria", "noticias", "datos", "metodologia", "asistente", "boletin"]
VIEWPORTS = {"telefono-320": (320, 640), "telefono-390": (390, 844), "tableta": (820, 1180), "escritorio": (1366, 900)}


@pytest.fixture(scope="session")
def site(request):
    d = request.config.getoption("--site-dir")
    if not d:
        pytest.skip("requiere --site-dir")
    root = Path(d).resolve()
    if not (root / "data" / "dashboard.json").exists():
        pytest.fail(f"{root}/data/dashboard.json no existe: genere la publicación antes")
    handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=str(root))
    handler.log_message = lambda *a, **k: None
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{srv.server_address[1]}/", root
    srv.shutdown()


# ``playwright`` y ``browser`` están en conftest.py (los comparte la consola de lugares).

# Los mapas de la memoria y de Noticias abren con una vista sorteada (ab.js): las pruebas que no son de las vistas
# de detalle fijan el resumen, salvo que la página ya tenga una elegida (una prueba que la cambia y recarga).
PIN_VIEWS = ("for (const k of ['enso-vista-memoria', 'enso-vista-noticias']) if (!localStorage.getItem(k)) "
             "localStorage.setItem(k, JSON.stringify({v: 'resumen', chosen: false, at: '2000-01-01'}));")


class _Pinned:
    """Un navegador cuyos contextos abren los mapas en el resumen."""

    def __init__(self, b):
        self._b = b

    def __getattr__(self, k):
        return getattr(self._b, k)

    def new_context(self, **kw):
        ctx = self._b.new_context(**kw)
        ctx.add_init_script(PIN_VIEWS)
        return ctx


@pytest.fixture(scope="session")
def browser(browser):
    return _Pinned(browser)


@pytest.fixture
def page(browser, request):
    ctx = browser.new_context(viewport={"width": 1280, "height": 900}, locale="es-PE")
    pg = ctx.new_page()
    pg.errors = []
    pg.on("pageerror", lambda e: pg.errors.append(str(e)))
    pg.on("console", lambda m: pg.errors.append(m.text) if m.type == "error" else None)
    yield pg
    if request.node.rep_call.failed if hasattr(request.node, "rep_call") else False:
        Path("test-results").mkdir(exist_ok=True)
        pg.screenshot(path=f"test-results/{request.node.name}.png", full_page=True)
    ctx.close()


@pytest.hookimpl(hookwrapper=True)
def pytest_runtest_makereport(item, call):
    out = yield
    rep = out.get_result()
    setattr(item, "rep_" + rep.when, rep)


def go(page, base, route=""):
    page.goto(f"{base}#/{route}")
    expect(page.locator("main h1")).to_have_count(1, timeout=15000)
    expect(page.locator("main .skeleton")).to_have_count(0, timeout=15000)


# Las letras del sistema cambian de una máquina a otra: el runner de la corrida diaria cae en DejaVu Sans, más
# ancha que la del contenedor de ci.yml, y el selector de nivel de la memoria se salía 16 px a 320 px (issue #63)
# aunque aquí pasaba. Con algo de espacio entre letras, cualquier máquina ve un texto tan ancho como ese.
WIDE_TEXT = "html, html * { letter-spacing: 0.06em !important; }"


@pytest.mark.parametrize("w", [320, 360])
def test_phone_layout_survives_wider_system_fonts(site, browser, w):
    base, _ = site
    ctx = browser.new_context(viewport={"width": w, "height": 800})
    ctx.add_init_script(f"addEventListener('DOMContentLoaded', () => document.head.append(Object.assign("
                        f"document.createElement('style'), {{textContent: {json.dumps(WIDE_TEXT)}}})));")
    pg = ctx.new_page()
    try:
        for r in ROUTES:
            go(pg, base, r)
            overflow = pg.evaluate("document.documentElement.scrollWidth - document.documentElement.clientWidth")
            assert overflow <= 1, f"desbordamiento horizontal de {overflow}px en #{r} a {w}px con letras más anchas"
    finally:
        ctx.close()


@pytest.mark.parametrize("vp", VIEWPORTS, ids=list(VIEWPORTS))
def test_every_section_renders_without_errors_or_overflow(site, browser, vp):
    base, _ = site
    w, h = VIEWPORTS[vp]
    ctx = browser.new_context(viewport={"width": w, "height": h})
    pg = ctx.new_page()
    errors = []
    pg.on("pageerror", lambda e: errors.append(str(e)))
    pg.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
    for r in ROUTES:
        go(pg, base, r)
        assert pg.locator("main h1").count() == 1, r
        overflow = pg.evaluate("document.documentElement.scrollWidth - document.documentElement.clientWidth")
        assert overflow <= 1, f"desbordamiento horizontal de {overflow}px en #{r} a {w}px"
    assert not errors, errors
    ctx.close()


LONG = "https://www.dhn.mil.pe/Archivos/oceanografia/enfen/comunicado-oficial/" + "sin-cortes-" * 12 + "18-2026.pdf"
TEXT_KEYS = {"message", "title", "summary", "error", "text", "outlet", "note", "statusEs", "product", "institution"}


def _stretch(v):
    """Agrega una URL larga sin espacios a cada texto que viene de las fuentes o del registro de incidencias."""
    if isinstance(v, dict):
        return {k: (f"{x} {LONG}" if k in TEXT_KEYS and isinstance(x, str) and x else _stretch(x)) for k, x in v.items()}
    if isinstance(v, list):
        return [_stretch(x) for x in v]
    return v


def _with_an_incident(report: dict, clean: bool) -> dict:
    """El informe de la corrida con al menos una incidencia que estirar. Una corrida sin incidencias es la
    situación normal en producción: sin esto la prueba fallaba justo cuando todo respondía bien, y detenía el
    despliegue (21 de octubre de 2026). ``clean`` simula esa corrida quitando las incidencias del sitio armado."""
    events = [e for e in report.get("events") or [] if not clean or e.get("severity") == "info"]
    if not any(e.get("severity") != "info" for e in events):
        events.append({"severity": "warning", "source": "prueba", "stage": "fetch", "code": "fetch-failed",
                       "message": "sin respuesta válida para", "fingerprint": "prueba"})
    return {**report, "events": events}


@pytest.mark.parametrize("w,clean", [(320, False), (390, False), (320, True)])
def test_long_unbroken_text_from_the_sources_never_widens_the_page(site, browser, w, clean):
    """Revisión 8: una incidencia con una URL larga (p. ej. «sin respuesta válida para https://…») ensanchaba
    Metodología en un teléfono, y la comprobación del navegador detenía el despliegue de los datos oficiales.
    Ningún texto que venga de una fuente o del registro de incidencias puede ensanchar la página, haya o no
    incidencias en la corrida real."""
    from urllib.parse import urlsplit

    base, root = site
    ctx = browser.new_context(viewport={"width": w, "height": 800})

    def stretched(route):
        rel = urlsplit(route.request.url).path.split("/data/", 1)[1]
        f = root / "data" / rel
        if not f.is_file():
            return route.continue_()
        data = json.loads(f.read_text(encoding="utf-8"))
        if rel == "run-report.json":
            data = _with_an_incident(data, clean)
        route.fulfill(status=200, content_type="application/json", body=json.dumps(_stretch(data)))

    ctx.route("**/data/**/*.json*", stretched)
    pg = ctx.new_page()
    try:
        for r in ROUTES:
            go(pg, base, r)
            overflow = pg.evaluate("document.documentElement.scrollWidth - document.documentElement.clientWidth")
            assert overflow <= 1, f"desbordamiento horizontal de {overflow}px en #{r} a {w}px"
        go(pg, base, "metodologia")
        expect(pg.locator(".incidents li").first).to_contain_text("sin-cortes-")
    finally:
        ctx.close()


@pytest.mark.parametrize("w", [320, 390, 820, 1000, 1100, 1366])
def test_indicator_values_never_split_across_lines(site, browser, w):
    """El corte de textos largos (revisión 8) dejaba que la tarjeta partiera «+3,98 °C» en «+3,98 °» y «C», o
    «−20,3» tras la coma, a unos 1100 px. Un valor con su unidad ocupa una sola línea y no sale de su tarjeta."""
    base, _ = site
    ctx = browser.new_context(viewport={"width": w, "height": 900})
    pg = ctx.new_page()
    try:
        for r in ("", "oceano"):
            go(pg, base, r)
            expect(pg.locator(".metric-value").first).to_be_visible()
            bad = pg.evaluate("""() => [...document.querySelectorAll('.metric-value:not(.na)')].filter((e) => e.offsetParent)
              .map((e) => { const rg = document.createRange(); rg.selectNodeContents(e);
                const lines = new Set([...rg.getClientRects()].map((x) => Math.round(x.top))).size;
                const out = e.getBoundingClientRect().right - e.closest('.card').getBoundingClientRect().right;
                return { text: e.textContent, lines, out }; })
              .filter((x) => x.lines > 1 || x.out > 0.5)""")
            assert not bad, f"#{r} a {w}px: {bad}"
    finally:
        ctx.close()


def test_home_shows_official_status_and_dates(site, page):
    base, root = site
    dash = json.loads((root / "data" / "dashboard.json").read_text(encoding="utf-8"))
    go(page, base)
    cards = page.locator("[data-tour-id=official-status] .status-card")
    assert cards.count() == 2
    noaa = dash["official"]["noaa"]
    if not noaa.get("stale"):
        assert page.get_by_text(noaa["statusEs"]).first.is_visible()
    enfen = dash["official"].get("enfen", {})
    if enfen.get("stale"):
        # Un estado vencido no se muestra como vigente.
        assert cards.nth(0).get_by_text("Dato actual no disponible").is_visible()
    # La señal GRD está separada de lo oficial y lo dice.
    grd = page.locator("[data-tour-id=grd]")
    assert grd.get_by_text("No equivale al sistema oficial").is_visible()


def test_values_shown_match_publication(site, page):
    """Paridad tarjeta ↔ datos: el ICEN mostrado es el publicado."""
    base, root = site
    dash = json.loads((root / "data" / "dashboard.json").read_text(encoding="utf-8"))
    icen = dash["series"]["icen"]["latest"]
    go(page, base)
    card = page.locator(".metric", has_text="ICEN oficial").first
    if icen["stale"]:
        assert card.get_by_text("Dato actual no disponible").is_visible()
    else:
        shown = f"{abs(icen['value']):.2f}".replace(".", ",")  # coma decimal
        assert shown in card.inner_text()


def test_navigation_and_keyboard(site, page):
    base, _ = site
    go(page, base)
    page.get_by_role("link", name="Historia").click()
    page.wait_for_selector("#ev-table")
    assert page.locator("nav a[aria-current=page]").inner_text().strip() == "Historia"
    page.get_by_role("button", name="El Niño", exact=True).click()
    hidden = page.locator("#ev-table tbody tr[data-phase=cool]").first
    assert hidden.is_hidden()
    # Saltar al contenido: primer elemento enfocable de la página.
    page.reload()
    go(page, base, "historia")
    page.keyboard.press("Tab")
    assert page.evaluate("document.activeElement.textContent").strip() == "Saltar al contenido"


def test_theme_persists_after_reload(site, page):
    base, _ = site
    go(page, base)
    page.locator("#theme-btn").click()
    theme = page.evaluate("document.documentElement.dataset.theme")
    page.reload()
    go(page, base)
    assert page.evaluate("document.documentElement.dataset.theme") == theme


def test_tutorial_start_pause_resume_and_clear(site, page):
    base, _ = site
    go(page, base)
    page.get_by_role("button", name="Ayuda y tutorial").click()
    dlg = page.get_by_role("dialog", name="Ayuda y tutorial")
    expect(dlg.locator(".tour-menu li")).to_have_count(15)
    dlg.get_by_role("button", name=re.compile("^Inicio rápido")).click()
    pop = page.locator(".tour-pop")
    expect(pop.get_by_text("paso 1 de")).to_be_visible()
    pop.get_by_role("button", name="Siguiente").click()
    expect(pop.get_by_text("paso 2 de")).to_be_visible()
    pop.get_by_role("button", name=re.compile("^Cerrar el tutorial")).click()
    expect(pop).to_have_count(0)
    page.reload()
    go(page, base)
    page.get_by_role("button", name="Ayuda y tutorial").click()
    dlg.get_by_role("button", name="Reanudar").click()
    expect(page.locator(".tour-pop").get_by_text("paso 2 de")).to_be_visible()
    page.keyboard.press("Escape")
    page.get_by_role("button", name="Ayuda y tutorial").click()
    dlg.get_by_role("button", name="Borrar progreso del tutorial").click()
    expect(dlg.get_by_role("button", name="Reanudar")).to_have_count(0)


def test_full_tour_visits_every_target(site, page):
    base, _ = site
    go(page, base)
    page.get_by_role("button", name="Ayuda y tutorial").click()
    page.get_by_role("button", name=re.compile("^Recorrido completo")).click()
    for _ in range(13):
        pop = page.locator(".tour-pop")
        expect(pop).to_have_attribute("data-state", "ready", timeout=30000)
        assert pop.get_by_text("no está disponible en esta publicación").count() == 0, pop.inner_text()
        pop.get_by_role("button", name=re.compile("Siguiente|Terminar")).click()
    expect(page.locator(".tour-pop")).to_have_count(0)


def test_assistant_answers_with_evidence_and_refuses_alerts(site, page):
    base, _ = site
    go(page, base, "asistente")
    page.get_by_role("button", name="¿Cuál es el último valor de Niño 1+2?").click()
    ans = page.locator(".qa-a").first  # la respuesta nueva va arriba de las otras, junto a la caja
    assert "Evidencia:" in ans.inner_text() and "serie:nino12_oisst@" in ans.inner_text()
    page.get_by_label("Su pregunta").fill("¿Cuál es el SOI costero?")
    page.get_by_role("button", name="Preguntar").click()
    assert "No existe un «SOI costero»" in page.locator(".qa-a").first.inner_text()
    page.get_by_label("Su pregunta").fill("<img src=x onerror=alert(1)> ¿debo evacuar?")
    page.get_by_role("button", name="Preguntar").click()
    assert page.locator(".qa-q img").count() == 0
    assert "no emite alertas" in page.locator(".qa-a").first.inner_text()


def test_assistant_answers_d20_with_the_published_values(site, page):
    base, root = site
    dash = json.loads((root / "data" / "dashboard.json").read_text(encoding="utf-8"))
    sig = next(s for s in dash["grd"]["signals"] if s["id"] == "d20_coastal")
    go(page, base, "asistente")
    page.get_by_label("Su pregunta").fill("¿Cuál es la profundidad del D20?")
    page.get_by_role("button", name="Preguntar").click()
    ans = page.locator(".qa-a").last.inner_text()
    assert "no publica" not in ans and "GODAS" in ans
    assert f"{abs(sig['value']):.1f}".replace(".", ",") in ans and f"grd:d20_coastal@{sig['period']}" in ans


def test_map_animation_and_table(site, page):
    base, _ = site
    go(page, base, "mapa")
    page.wait_for_selector("#map-svg svg")
    assert page.locator("#map-svg .land").count() == 1, "el mapa debe tener costa"
    transparencia = page.locator("#map-svg .region").evaluate_all("l => l.map((x) => x.getAttribute('fill-opacity'))")
    assert len(transparencia) == 4 and len(set(transparencia)) == 1, "Niño 3.4 mezclaba su color con el de las cajas de abajo y no era el de la leyenda"
    first = page.locator("#map-date").inner_text()
    page.locator("#map-range").fill("0")
    assert page.locator("#map-date").inner_text() != first
    page.get_by_role("button", name="Reproducir animación").click()
    page.get_by_role("button", name="Pausar animación").click()
    page.get_by_text("Ver los valores de esta semana en una tabla").click()
    assert page.locator("#map-table tbody tr").count() == 4


def expect_list(page, total):
    """La lista de noticias crea las primeras 20 y dice cuántas son en total (lib/lista-larga.js)."""
    expect(page.locator("#news-body [data-lista-n]")).to_contain_text(f"Se muestran {min(20, total)} de {_miles(total)} ")
    expect(page.locator("#news-body .feed-item")).to_have_count(min(20, total))


def _miles(n):
    """Como lo escribe la página: el español separa los miles desde diez mil."""
    return f"{n:,}".replace(",", "\u202f") if n >= 10_000 else str(n)


def test_news_view_shows_official_feed_and_news(site, page):
    base, root = site
    feed = json.loads((root / "data" / "feed.json").read_text(encoding="utf-8"))
    go(page, base, "noticias")
    expect(page.locator("[data-tab]")).to_have_count(3)
    expect(page.locator("#news-body section.card")).to_have_count(len(feed["groups"]), timeout=10000)
    first = next(g["items"] for g in feed["groups"] if g["items"])  # el grupo de alertas puede no tener avisos
    # Los avisos van por su nivel (test_mapa_y_noticias.py), no en el orden del archivo: es uno de ese grupo.
    assert page.locator("#news-body .feed-title").first.inner_text() in {re.sub(r"\s+", " ", i["title"]).strip() for i in first}
    page.locator("[data-tab=peru]").click()
    expect(page.locator("[data-tab=peru]")).to_have_attribute("aria-selected", "true")
    assert "tab=peru" in page.url
    clusters = root / "data" / "news" / "clusters.json"
    if clusters.exists():
        peru = [c for c in json.loads(clusters.read_text(encoding="utf-8"))["clusters"] if c["region"] == "peru"]
        expect_list(page, len(peru))
    page.locator("#feeds-status summary").click()
    expect(page.locator("#feeds-status")).to_have_attribute("open", "")
    go(page, base, "metodologia")
    expect(page.locator("#arch-fig svg")).to_have_count(1, timeout=10000)


def test_methodology_switches_between_the_two_architecture_diagrams(site, page):
    """Metodología abre el diagrama simplificado, cambia al completo y, al tocar una caja o una conexión, escribe
    debajo su explicación (en el teléfono no hay «hover» que muestre el <title> del SVG)."""
    base, _ = site
    go(page, base, "metodologia")
    fig = page.locator("#arch-fig")
    expect(fig.locator("svg[aria-labelledby^='as-']")).to_have_count(1, timeout=10000)
    expect(page.locator("[data-arch=simple]")).to_have_attribute("aria-pressed", "true")
    note = page.locator("#arch-note")
    expect(note).to_be_hidden()
    fig.locator("[data-edge=A] text").first.click()
    expect(note).to_be_visible()
    assert note.inner_text().startswith("A. ")
    page.locator("[data-arch=full]").click()
    expect(fig.locator("svg[aria-labelledby^='af-']")).to_have_count(1, timeout=10000)
    expect(page.locator("#arch-open")).to_have_attribute("href", "assets/arquitectura.svg")
    expect(note).to_be_hidden()
    fig.locator("[data-node=fetch] text").first.click()
    expect(note).to_contain_text("GitHub Actions")


def test_architecture_explorer_navigates_from_the_diagrams_to_their_annexes(site, page):
    """arquitectura.html: tocar una caja del simplificado abre su anexo (o deja elegir entre sus anexos), la
    etiqueta A4 del completo abre el A4, «Volver» regresa al completo, hay versión en inglés y Metodología enlaza
    cada etiqueta al explorador. Ningún texto de un anexo se sale de su caja."""
    base, _ = site
    page.goto(f"{base}arquitectura.html")
    fig = page.locator("#ax-fig")
    expect(fig.locator("svg[aria-labelledby^='as-']")).to_have_count(1, timeout=10000)
    # La consola del simplificado tiene un solo anexo (A7): se abre directamente.
    fig.locator("[data-node=s-consola] text").first.click()
    expect(page).to_have_url(re.compile(r"#a7$"))
    expect(fig.locator("svg[aria-labelledby^='a7-']")).to_have_count(1, timeout=10000)
    expect(page.locator("#ax-title")).to_contain_text("A7")
    # Las cajas del anexo explican qué son y enlazan a sus vecinos.
    fig.locator("[data-node=login] text").first.click()
    expect(page.locator("#ax-note")).to_contain_text("SameSite=Strict")
    fig.locator('a[data-annex="full"]').click()
    expect(fig.locator("svg[aria-labelledby^='af-']")).to_have_count(1, timeout=10000)
    fig.locator('[data-node=fetch] a[data-annex="a4"]').click()
    expect(page).to_have_url(re.compile(r"#a4$"))
    expect(fig.locator("svg[aria-labelledby^='a4-']")).to_have_count(1, timeout=10000)
    page.locator("[data-lang=en]").click()
    expect(page).to_have_url(re.compile(r"#a4-en$"))
    expect(fig.locator("svg title").first).to_contain_text("Annex A4", timeout=10000)
    expect(page.locator("html")).to_have_attribute("lang", "en")
    page.locator("#ax-next").click()
    expect(page).to_have_url(re.compile(r"#a5-en$"))
    # Una caja del simplificado con varios anexos deja elegir.
    page.goto(f"{base}arquitectura.html#simple")
    expect(fig.locator("svg[aria-labelledby^='as-']")).to_have_count(1, timeout=10000)
    fig.locator("[data-node=s-recolectores] text").first.click()
    expect(page.locator("#ax-note .ax-go")).to_have_count(3)
    page.locator("#ax-note .ax-go").nth(1).click()
    expect(page).to_have_url(re.compile(r"#a3$"))
    outside = page.evaluate("""() => {
      const bad = [];
      for (const g of document.querySelectorAll('#ax-fig g[data-node]')) {
        const r = g.querySelector('rect').getBBox();
        for (const t of g.querySelectorAll('text')) {
          const b = t.getBBox();
          if (b.x < r.x - 0.5 || b.y < r.y - 0.5 || b.x + b.width > r.x + r.width + 0.5 || b.y + b.height > r.y + r.height + 0.5)
            bad.push(`${g.dataset.node}: ${t.textContent}`);
        }
      }
      return bad;
    }""")
    assert not outside, outside
    # El menú es más alto que una pantalla de portátil: al abrir el último anexo, su entrada queda a la vista.
    page.set_viewport_size({"width": 1440, "height": 720})
    last = page.locator(".ax-nav [data-view^=a]").last
    page.goto(f"{base}arquitectura.html#{last.get_attribute('data-view')}")
    page.reload()
    expect(last).to_have_attribute("aria-current", "page", timeout=10000)
    expect(last).to_be_in_viewport(ratio=0.9)  # sin la corrección: 0; con ella, 0,99 por el redondeo
    assert not page.errors, page.errors
    # Desde Metodología, la etiqueta de una caja abre su anexo en el explorador.
    go(page, base, "metodologia")
    page.locator("[data-arch=full]").click()
    page.locator('#arch-fig [data-node=fetch] a[data-annex="a4"]').click()
    expect(page).to_have_url(re.compile(r"arquitectura\.html#a4$"))


def test_alerts_card_says_when_no_alert_source_was_read(site, page):
    """Una corrida que no leyó ninguna fuente de alertas muestra las últimas conocidas: el aviso lo dice, haya
    avisos o no (la línea «0 de N fuentes» sola no alcanza)."""
    base, root = site
    feed = json.loads((root / "data" / "feed.json").read_text(encoding="utf-8"))
    sample = dict(next(i for g in feed["groups"] for i in g["items"]), group="alertas")
    alerts = next((g for g in feed["groups"] if g["id"] == "alertas"), None)
    if alerts is None:
        alerts = {"id": "alertas", "label": "Alertas oficiales", "items": []}
        feed["groups"].insert(0, alerts)
    alerts["sources"] = [{**s, "ok": False, "error": "no se leyeron las noticias en esta corrida"}
                         for s in alerts.get("sources") or [{"id": "indeci", "name": "INDECI", "url": "https://www.gob.pe/indeci"}]]
    body = {}
    page.route("**/data/feed.json*", lambda r: r.fulfill(status=200, content_type="application/json", body=body["v"]))
    for items, text in (([sample], "los avisos de abajo son los últimos conocidos"),
                        ([], "Ninguna fuente de alertas respondió")):
        alerts["items"] = items
        body["v"] = json.dumps(feed)
        page.goto("about:blank")  # la vista guarda el feed ya leído
        go(page, base, "noticias")
        expect(page.locator("#news-body section.card").first.locator(".notice-alert")).to_contain_text(text, timeout=10000)


def test_feeds_table_names_why_a_feed_was_not_asked(site, page):
    """Revisión 7: todo feed omitido decía «Omitido (robots.txt)», también los que se leen una vez al día y no se
    pidieron porque no se sabía cuándo se habían pedido; y uno arrastrado decía «Lectura del…» sin haberse leído."""
    base, root = site
    feeds = json.loads((root / "data" / "news" / "feeds.json").read_text(encoding="utf-8"))
    a, b, c = feeds["feeds"][:3]
    a.update(ok=False, skipped="robots", error="omitido: su robots.txt no permite pedir este feed")
    b.update(ok=False, skipped="reader-unknown", httpStatus=None, error="no se pidió: no se sabía cuándo se pidió")
    c.update(ok=False, skipped="reader-unknown", httpStatus=None, carried=True, checkedAt="2026-10-20T04:40:00+00:00",
             error="no se pidió: no se sabía cuándo se pidió")
    page.route("**/data/news/feeds.json*", lambda r: r.fulfill(status=200, content_type="application/json",
                                                               body=json.dumps(feeds)))
    go(page, base, "noticias")
    page.locator("#feeds-status summary").click()
    rows = page.locator("#feeds-status tbody tr")
    expect(rows.nth(0)).to_contain_text("Omitido (robots.txt)", timeout=10000)
    for row in (rows.nth(1), rows.nth(2)):
        expect(row).to_contain_text("Omitido")
        expect(row).not_to_contain_text("robots.txt")
    expect(rows.nth(2)).to_contain_text("Corrida del")
    expect(rows.nth(2)).not_to_contain_text("Lectura del")


def test_items_link_to_live_source_and_archived_copy(site, page):
    """Cada noticia y cada dato oficial enlaza a su fuente en vivo y a una copia servida por el sitio."""
    base, root = site
    go(page, base, "noticias?tab=peru")
    items = page.locator("#news-body .feed-item")
    expect(items.first).to_be_visible(timeout=10000)
    # Una nota enlaza a sí misma; un aviso que solo existe como datos, a la página de quien lo publica y a esos datos.
    # Cuál sale primero depende de las noticias del día (el 29-12-2026 fue un aviso hidrológico del SENAMHI).
    nota = page.get_by_role("link", name="Nota original", exact=True)
    institucion = page.get_by_role("link", name=re.compile(r"^Página del? "))
    datos = page.get_by_role("link", name=re.compile(r"\(archivo de datos\)$"))
    fuentes = page.locator(".src-links")
    con_nota = items.filter(has=fuentes.filter(has=nota))
    sin_nota = items.filter(has=fuentes.filter(has=institucion).filter(has=datos))
    expect(con_nota.first).to_be_visible()
    expect(con_nota.or_(sin_nota)).to_have_count(items.count())
    item = con_nota.first
    arch = item.get_by_role("link", name="Copia archivada")
    assert item.get_by_role("link", name="Nota original", exact=True).get_attribute("href").startswith("http")
    href = arch.get_attribute("href")
    assert href.startswith("data/archive/news/") and "#" in href, href
    page_file, anchor = href.split("#")
    assert f'id="{anchor}"' in (root / page_file).read_text(encoding="utf-8")
    # Filtro por peligro: la cuenta del filtro coincide con la lista.
    sel = page.locator("#news-haz")
    opt = sel.locator("option").nth(1)
    value, label = opt.get_attribute("value"), opt.inner_text()
    sel.select_option(value)
    expect(page).to_have_url(re.compile(rf"peligro={value}"))
    n = int(re.search(r"\((\d+)\)", label).group(1))
    expect_list(page, n)
    expect(page.locator("#news-live")).to_contain_text(str(n))
    go(page, base, "noticias?tab=oficial")
    off = page.locator("#news-body .feed-item").first
    expect(off.get_by_role("link", name="Copia archivada")).to_have_count(1, timeout=10000)
    a = off.get_by_role("link", name="Copia archivada").get_attribute("href")
    assert (root / a.split("#")[0]).exists(), a  # las alertas enlazan a su entrada en la página del día
    snap = off.get_by_role("link", name="Respuesta original bajada")
    if snap.count():  # la respuesta de la fuente tal como se bajó en esta corrida
        assert (root / snap.get_attribute("href")).exists()
    go(page, base, "")
    doc = page.locator(".status-card").get_by_role("link", name="Copia archivada").first
    assert (root / doc.get_attribute("href")).exists()


def test_grd_wind_rows_show_the_value_without_a_colour(site, page):
    """La regla de vientos está por confirmar: con +3,0 m/s la fila salía verde («rango normal») con El Niño en curso."""
    base, _ = site
    go(page, base)
    rows = page.locator("[data-tour-id=grd] table.grd tbody tr", has_text="Vientos alisios")
    expect(rows).to_have_count(2)
    for i in range(2):
        row = rows.nth(i)
        expect(row).to_contain_text("Sin color: regla por confirmar")
        expect(row).to_contain_text(re.compile(r"(Este a oeste|Oeste a este)\s*[−+-]?\d+,\d+\sm/s"))
        expect(row).to_contain_text("Regla sin aplicar: este a oeste, normal; oeste a este, rojo")
        assert row.locator(".chip-ok, .chip-watch, .chip-alert").count() == 0
        # La tabla sí define las dos direcciones: el globo no puede decir solo que el intervalo no está definido.
        assert "la regla está por confirmar" in row.locator(".chip").first.get_attribute("title")


def test_mi_zona_does_not_sound_reassuring_where_the_years_are_not_enough(site, page):
    """«Sin diferencia clara», en grande, salía en Piura, Trujillo, Chiclayo y Tumbes con El Niño en curso: es una frase sobre
    el tamaño de la muestra que se lee como «aquí no pasa nada». Y «entre 100 % y 100 %» no dice nada."""
    base, _ = site
    go(page, base, "zona?area=200101")
    card = page.locator(".metric", has_text="Con El Niño costero")
    expect(card).to_contain_text("Faltan años para saberlo", timeout=20000)
    expect(card).to_contain_text(re.compile(r"En las temporadas 1970 a \d{4} \(de julio a junio\), DesInventar registra daños en \d de 6 con El Niño y en \d+ de 39 de las demás\. "
                                            r"En la provincia de Piura hubo más lugares con daños"))
    assert "Sin diferencia clara" not in page.locator("main").inner_text()
    go(page, base, "zona?area=20")
    stats = page.locator(".zn-stats")
    stats.locator("summary").click(timeout=20000)
    expect(stats).to_contain_text("más del 99 % (IC 95 %)")
    expect(stats).to_contain_text("en provincias y departamentos no se ha probado")
    expect(stats.get_by_role("link", name="Ver la prueba en Memoria de desastres")).to_have_attribute("href", "#/memoria?vista=resumen")


def _dec(v):
    """Dos decimales como el navegador: 0,605 sale «0,61», y el formato de Python daría 0,60."""
    return str(Decimal(str(v)).quantize(Decimal("0.01"), ROUND_HALF_UP)).replace(".", ",").replace("-0,00", "0,00")


INVENTORY_COLUMNS = {"AUC del inventario": "aucInventario", "AUC de la frecuencia": "aucFrecuencia", "AUC de la superficie": "aucSuperficie",
                     "Inventario menos frecuencia (IC 95 %)": "diferencia", "Inventario menos superficie (IC 95 %)": "diferenciaSuperficie"}


def _inventory_row(r):
    """Cada cifra en su columna: con dos cruzadas, la tabla decía lo contrario y ninguna prueba caía."""
    ends = {k: f" ({_dec(r[f'{k}IC'][0])} a {_dec(r[f'{k}IC'][1])})" for k in ("diferencia", "diferenciaSuperficie")}
    return {head: _dec(r[key]) + ends.get(key, "") for head, key in INVENTORY_COLUMNS.items()}


def _table_rows(table):
    heads = [h.strip() for h in table.locator("thead th").all_inner_texts()]
    cells = [dict(zip(heads[1:], tr.locator("td").all_inner_texts())) for tr in table.locator("tbody tr").all()]
    return [{k: c[k] for k in INVENTORY_COLUMNS} for c in cells]


def test_memoria_profile_compares_el_nino_only_without_filters(site, page):
    """Con un filtro las frases sobre El Niño quedaban falsas: Lurigancho con «Vientos fuertes» decía «Sin daños registrados
    aquí» y tuvo daños en 30 de 45 temporadas; desde 1998, «solo hay daños en uno de los dos grupos», y no hay grupo con Niño;
    y lo ocurrido en 2017 (91 % y 76 %) es de todos los peligros. La ficha dice qué cuenta, y esas frases no salen."""
    base, _ = site
    prof = page.locator(".hz-prof")
    go(page, base, "memoria?nivel=distrito&area=150118")
    expect(prof).to_contain_text("¿Hay más daños aquí con El Niño costero? Faltan años para saberlo", timeout=20000)
    expect(prof).to_contain_text("Este distrito tuvo registros en los dos")
    expect(prof.locator(".hz-prof-filter")).to_have_count(0)
    for link, words in (("area=150118&peligro=viento", "Vientos fuertes"), ("area=200101&desde=1998", "temporadas 1998 a hoy"),
                        ("area=130701&evento=nino", "cualquier Niño costero")):
        go(page, base, f"memoria?nivel=distrito&{link}")
        expect(prof.locator(".hz-prof-filter")).to_contain_text(f"son solo los del filtro: {words}.", timeout=20000)
        text = prof.inner_text()
        for wrong in ("¿Hay más daños aquí", "no registra daños", "Este distrito tuvo registros", "Sin razón"):
            assert wrong not in text, (link, wrong)
        assert "Quite los filtros para verlo" in text, link
    # Donde el efecto es claro (Piura, departamento), la razón tampoco sale con un filtro.
    go(page, base, "memoria?nivel=departamento&area=20")
    expect(prof).to_contain_text("lugares con daños por año que en las demás (IC 95 %:", timeout=20000)
    go(page, base, "memoria?nivel=departamento&area=20&peligro=agua")
    expect(prof).to_contain_text("Quite los filtros para verlo", timeout=20000)
    assert "que en las demás" not in prof.inner_text()
    # En el mapa sí se compara por peligro; por evento o por temporadas no: desde 1996 queda un solo Niño.
    piura = page.locator('.hz-a[data-code="20"][role="button"]')
    for link, words in (("peligro=agua", "(IC 95 %:"), ("desde=1996", "No aplica"), ("hasta=1996", "No aplica"), ("evento=nino", "No aplica")):
        go(page, base, f"memoria?nivel=departamento&metrica=razon&{link}")
        expect(piura.first).to_have_attribute("aria-label", re.compile(re.escape(words)), timeout=20000)
    go(page, base, "memoria?nivel=departamento&area=20&hasta=1981")
    expect(prof).to_contain_text("Con este filtro no hay registros de los grandes Niños aquí", timeout=20000)
    go(page, base, "memoria?nivel=distrito&area=130701")
    expect(prof).to_contain_text("DesInventar registra daños en 4 de 6 con El Niño y en 0 de 39", timeout=20000)
    expect(prof).to_contain_text("Sin razón: solo hay daños en uno de los dos grupos de temporadas")
    go(page, base, "zona?area=130701")
    stats = page.locator(".zn-stats")
    stats.locator("summary").click(timeout=20000)
    expect(stats).to_contain_text("Con El Niño costero: sin razón: solo hay daños en uno de los dos grupos de temporadas")
    expect(stats).to_contain_text("donde daba 20-40 % (aquí da 37 %, sin contar el intervalo)")


def test_cut_lists_open_and_hold_what_was_missing(site, page):
    """En Piura «Huayco o alud» es el noveno peligro: ni la ficha de Memoria (seis) ni la tabla de meses de Mi zona (ocho)
    lo nombraban, y las dos se leían como listas completas."""
    base, _ = site
    huaico = page.locator(".hz-prof .hz-bars li", has_text=re.compile("^Huayco o alud"))
    go(page, base, "memoria?vista=resumen&nivel=departamento&area=20")
    expect(page.locator(".hz-prof")).to_contain_text("Peligros registrados", timeout=20000)
    expect(huaico).to_be_hidden()
    page.locator(".hz-prof details.more > summary", has_text=re.compile(r"^Ver los otros \d+$")).first.click()
    expect(huaico).to_be_visible()
    go(page, base, "zona?area=20")
    # Los huaicos, siempre a la vista; los demás se nombran en el botón que los abre.
    expect(page.locator(".zn-season tbody tr", has_text="Huayco o alud")).to_be_visible(timeout=20000)
    otros = page.locator(".zn-otros")
    otros.locator("summary").click()
    nombres = otros.locator("tbody th").all_inner_texts()
    assert nombres and all(n in otros.locator("summary").inner_text() for n in nombres)
    row = otros.locator("tbody tr").first
    expect(row).to_be_visible()
    otros.locator("summary").click()
    expect(row).to_be_hidden()
    page.emulate_media(media="print")
    expect(row).to_be_visible()
    page.emulate_media(media="screen")


def _con_avisos_del_10_de_noviembre(site, page) -> dict:
    """Sirve las novedades del sitio con los avisos del 10-11-2026, a esa hora. Devuelve el aviso que toca más lugares."""
    from datetime import timezone

    group = json.loads((BOL_FIX / "feed-alertas-2026-11-10.json").read_text(encoding="utf-8"))["groups"][0]
    feed = json.loads((site[1] / "data" / "feed.json").read_text(encoding="utf-8"))
    feed["groups"] = [group, *(g for g in feed["groups"] if g["id"] != "alertas")]
    body = json.dumps(feed, ensure_ascii=False)
    page.route("**/data/feed.json*", lambda r: r.fulfill(status=200, content_type="application/json", body=body))
    page.clock.install(time=datetime(2026, 11, 10, 15, 32, 50, tzinfo=timezone.utc))
    return max(group["items"], key=lambda i: len((i.get("geo") or {}).get("places") or []))


def test_an_alert_shows_the_chosen_department_and_how_many_more(site, page):
    """Un aviso de 24 departamentos mostraba los tres primeros por orden alfabético: con el filtro en Tumbes, ocho de
    dieciocho avisos no decían Tumbes en ninguna etiqueta."""
    page.set_viewport_size({"width": 390, "height": 900})
    wide = _con_avisos_del_10_de_noviembre(site, page)
    go(page, site[0], "noticias?tab=oficial&dep=24")
    cards = page.locator("#fg-alertas-list .feed-item")
    expect(cards.first).to_be_visible(timeout=20000)
    assert cards.count() >= 10
    # A la vista: en una etiqueta suelta, no dentro de «y N más».
    assert cards.filter(has=page.locator(".feed-tags > .tag", has_text="Tumbes")).count() == cards.count()
    card = cards.filter(has_text=wide["title"]).first
    card.locator(".tag-more summary").first.click()
    shown = card.locator(".feed-tags").inner_text()
    places = {p["name"] for p in wide["geo"]["places"]}
    assert len(places) > 15 and {p for p in places if p in shown} == places
    assert _overflow(page) <= 1
    assert not page.errors, page.errors


def test_a_story_with_many_notes_says_how_many_it_lists_and_where_the_rest_are(site, page):
    """De una noticia con 17 notas se abrían 8 enlaces bajo «Ver las 17 notas»."""
    doc = json.loads((site[1] / "data/news/clusters.json").read_text(encoding="utf-8"))
    link = {"id": "x", "url": "https://medio.example/nota", "outlet": "Medio de ejemplo", "published": None, "kind": None, "archive": None}
    base = {**doc["clusters"][0], "region": "peru", "summary": "", "hazards": [], "outlets": ["Medio de ejemplo"], "departments": [], "places": []}
    doc["clusters"] = [{**base, "id": f"c{n}", "title": f"Noticia de {n} notas", "count": n, "links": [{**link, "title": f"Nota {i}"} for i in range(min(n, 8))]} for n in (17, 8, 1)]
    page.route("**/data/news/clusters.json*", lambda r: r.fulfill(status=200, content_type="application/json", body=json.dumps(doc, ensure_ascii=False)))
    go(page, site[0], "noticias?tab=peru")
    tarjeta = lambda n: page.locator(".feed-item", has_text=f"Noticia de {n} notas")  # noqa: E731
    tarjeta(17).get_by_text("Ver 8 de las 17 notas").click(timeout=20000)
    expect(tarjeta(17).get_by_role("link", name=re.compile(r"^Nota \d$"))).to_have_count(8)
    expect(tarjeta(17)).to_contain_text("Las otras 9 están en el histórico de noticias (CSV).")
    expect(tarjeta(17).get_by_role("link", name="histórico de noticias (CSV)")).to_have_attribute("href", re.compile(r"news/items\.csv$"))
    tarjeta(8).get_by_text("Ver las 8 notas").click()
    expect(tarjeta(8)).not_to_contain_text("histórico de noticias")
    expect(tarjeta(1).locator("details")).to_have_count(0)


def test_memoria_lists_that_do_not_fit_say_how_many_there_are(site, page):
    base, _ = site
    ranking = page.locator("section", has=page.locator("#hz-rank-h"))
    go(page, base, "memoria?vista=resumen&nivel=distrito")
    expect(ranking).to_contain_text(re.compile(r"Los 40 primeros de 1\s?\d{3} con los filtros elegidos"), timeout=20000)
    expect(ranking.locator("tbody tr")).to_have_count(40)
    grandes = page.locator("section", has=page.locator("#hz-great-h"))
    resto = grandes.locator("details.more")
    expect(resto.locator("summary")).to_have_text(re.compile(r"^Ver los otros \d[\d\s]* lugares \(son \d[\d\s]* en total\)$"))
    otros, total = (int(re.sub(r"\s", "", n)) for n in re.findall(r"\d[\d\s]*\d", resto.locator("summary").inner_text()))
    assert resto.locator("tbody tr").count() == otros and grandes.locator("tbody tr").count() == total
    go(page, base, "memoria?vista=puntos&nivel=distrito")
    for que in ("Ríos, quebradas y lagunas", "Centros poblados"):
        expect(page.locator(".hz-prof")).to_contain_text(re.compile(rf"{que} más nombrados \(10 de \d[\d\s]*\)"), timeout=20000)
    expect(page.locator(".hz-prof [data-foco]")).to_have_count(20)
    expect(page.locator(".hz-prof")).to_contain_text("Los que no están en estas listas se ven en el mapa al elegir su departamento.")


def test_memoria_says_which_seasons_have_no_records(site, page):
    """El distrito 120207 tiene un registro de DesInventar del 16 de enero de 1970, que es de la temporada 1969: «sin registros
    1970-2015» era falso. Sin filtro, lo que falta se dice de las fuentes y no del filtro."""
    base, _ = site
    prof = page.locator(".hz-prof")
    go(page, base, "memoria?nivel=distrito&area=120207")
    expect(prof).to_contain_text("Sin registros en DesInventar, temporadas 1970 a 2014", timeout=20000)
    expect(prof).to_contain_text("Los grandes Niños no dejaron registros aquí en las fuentes del catálogo")
    go(page, base, "memoria?nivel=distrito&metrica=anios")
    expect(page.locator("div.hz-legend")).to_contain_text("Sin registros en DesInventar, temporadas 1970 a 2014", timeout=20000)
    go(page, base, "memoria?nivel=departamento&desde=1996")
    expect(prof).to_contain_text("razón de El Niño: no aplica con un filtro de evento o de temporadas, o faltan datos", timeout=20000)


def test_memoria_with_a_filter_says_what_the_filter_leaves_out(site, page):
    """Con «desde 2000» el mapa decía «sin registros … 1970 a 2014» en 405 distritos que sí los tienen antes; con la razón de El
    Niño y un filtro de temporadas quedaba gris, y el ranking vacío, sin decir por qué; y con el enlace a FEN 1972-73 el
    selector decía «Todos los registros»."""
    base, _ = site
    go(page, base, "memoria?nivel=distrito&metrica=anios&desde=2000")
    legend = page.locator("div.hz-legend")
    expect(legend).to_contain_text("Con este filtro, sin registros en DesInventar", timeout=20000)
    expect(legend).not_to_contain_text("temporadas 1970 a 2014")
    go(page, base, "memoria?vista=cuencas&desde=2000")
    expect(legend).to_contain_text("Con este filtro, sin registros en DesInventar", timeout=20000)
    go(page, base, "memoria?nivel=departamento&metrica=razon&desde=1996")
    expect(page.locator(".hz-mapbox")).to_contain_text("Con un filtro de evento o de temporadas la razón de El Niño no aplica.", timeout=20000)
    ranking = page.locator("section", has=page.locator("#hz-rank-h"))
    expect(ranking).to_contain_text("Ningún lugar tiene un valor que ordenar con los filtros elegidos.")
    expect(ranking.locator("table")).to_be_hidden()
    go(page, base, "memoria?nivel=departamento&evento=FEN%201972-73")
    chosen = page.locator('#hz-filters select[name="evento"]')
    expect(chosen).to_have_value("FEN 1972-73", timeout=20000)
    chosen.select_option("")
    expect(page.locator(".hz-head .muted")).not_to_contain_text("796 de", timeout=20000)
    go(page, base, "memoria?nivel=departamento&metrica=razon")
    expect(ranking.locator("table")).to_be_visible(timeout=20000)
    expect(ranking).not_to_contain_text("Ningún lugar tiene un valor")


@pytest.mark.parametrize("link, words", [("peligro=Deslizamiento", "Deslizamiento"), ("evento=FEN%201997-98", "FEN 1997-98"), ("evento=FEN%201972-73", "FEN 1972-73")])
def test_memoria_keeps_the_filters_of_old_links(site, page, link, words):
    """Un peligro suelto, un gran Niño y un evento del catálogo que ya no está en la lista (FEN 1972-73)."""
    base, _ = site
    go(page, base, f"memoria?nivel=distrito&area=150118&{link}")
    expect(page.locator(".hz-prof-filter")).to_contain_text(f"son solo los del filtro: {words}.", timeout=20000)


@pytest.mark.parametrize("name", ["peligro", "evento", "desde", "hasta"])
def test_memoria_never_writes_a_filter_that_is_not_an_option(site, page, name):
    """Los filtros de la Memoria viajan en la dirección. Un valor que no es una opción se descarta: la página solo escribe
    sus propias palabras. Un filtro válido sí se aplica."""
    base, _ = site
    good = {"peligro": "viento", "evento": "grandes", "desde": "1998", "hasta": "1998"}[name]
    go(page, base, f"memoria?nivel=distrito&area=150118&{name}={good}")
    expect(page.locator(".hz-prof-filter")).to_have_count(1, timeout=20000)
    go(page, base, f"memoria?nivel=distrito&area=150118&{name}=zorzal%20azul")
    expect(page.locator(".hz-prof")).to_contain_text("Lurigancho", timeout=20000)
    expect(page.locator(".hz-prof-filter")).to_have_count(0)
    assert "zorzal" not in page.locator("body").inner_text().lower() and "zorzal" not in page.content().lower()


def test_memoria_says_only_what_the_validation_supports(site, page):
    """«El efecto se repitió en 2016-2025» (razón 1,21; 0,92–1,61) y «los puntos del INGEMMET anticipan las emergencias
    graves mejor» (sin prueba) estaban escritos a mano al lado de las tablas que decían otra cosa."""
    base, root = site
    go(page, base, "memoria?vista=resumen")
    val = page.locator("section[aria-labelledby=hz-val-h]")
    expect(val).to_contain_text("En los 8 departamentos donde fue claro, los datos de 2016-2025")
    expect(val).to_contain_text("no alcanzan para saber si el efecto se repitió")
    expect(val).to_contain_text("con la regla anterior, solo en Piura y Tumbes")
    summary = json.loads((root / "assets" / "historico" / "resumen.json").read_text(encoding="utf-8"))["validacion"]
    inv = summary["inventario"]
    assert _table_rows(val.locator("table", has_text="AUC del inventario")) == [_inventory_row(r) for r in inv["pruebas"]]
    expect(val.locator(".hz-inv tbody tr").first).to_contain_text("Mejor que la frecuencia; sin diferencia clara con la superficie")
    # Y cada peligro junto a su AUC en la guía de lectura.
    prov = sorted((d["auc"], d["peligros"]) for d in summary["discriminacion"]
                  if d["nivel"] == "provincia" and d["peligros"] != "todos")
    expect(page.locator(".hz-howto")).to_contain_text(" a ".join(f"{_dec(v)} para {name}" for v, name in (prov[0], prov[-1])))
    text = page.locator("main").inner_text()
    assert "-0,00" not in text
    assert "anticipan las emergencias graves" not in text and "se repitió en 2016" not in text


def test_grd_rows_link_to_live_source_and_archived_copy(site, page):
    """Revisión del 22-10-2026: la tabla GRD, la de las decisiones, era la única sin enlace a la fuente en vivo ni a la
    copia archivada. Cada fila con fuente enlaza su origen y, si la publicación tiene copia, la copia que sirve el
    sitio (data/archive/…), como las demás tarjetas. El SOI Troup se calcula con Tahití y Darwin: enlaza los dos."""
    base, root = site
    dash = json.loads((root / "data" / "dashboard.json").read_text(encoding="utf-8"))
    signals = dash["grd"]["signals"]
    inputs = {"soi_troup": ["cpc-tahiti", "cpc-darwin"]}  # GRD_INPUTS en app.js
    go(page, base)
    rows = page.locator("[data-tour-id=grd] table.grd tbody tr")
    expect(rows).to_have_count(len(signals))
    with_source = [(i, x, [dash["sources"][sid] for sid in inputs.get(x["id"], [x["source"]]) if sid in dash["sources"]])
                   for i, x in enumerate(signals) if x.get("source") in dash["sources"]]
    assert with_source, "ninguna fila de la tabla GRD trae su fuente"
    assert any(x["id"] == "soi_troup" and len(ms) == 2 for _, x, ms in with_source), "falta la fila del SOI Troup"
    for i, x, ms in with_source:
        row = rows.nth(i)
        live = row.get_by_role("link", name="Fuente en vivo")
        expect(live).to_have_count(len(ms))
        assert [live.nth(k).get_attribute("href") for k in range(len(ms))] == [m["live"] for m in ms], x["name"]
        assert all(m["live"].startswith("http") for m in ms), x["name"]
        arch = row.locator("a[href^='data/archive/']")
        expected = [f"data/{m['archive']}" for m in ms if m.get("archive")]
        # sin copia en esta publicación (la fuente no respondió y no quedó la anterior): no hay enlace
        expect(arch).to_have_count(len(expected))
        hrefs = [arch.nth(k).get_attribute("href") for k in range(len(expected))]
        assert hrefs == expected and all((root / h).exists() for h in hrefs), hrefs


def test_sources_table_names_the_relay_instead_of_direct(site, page):
    """Revisión del 22-10-2026: una copia del recolector del Perú (hasta 7 días) o de n8n (hasta 72 h) salía como
    «Directa». El estado sigue siendo «ok», pero la tabla dice por dónde llegó el dato. El listado del ENFEN de la
    publicación anterior con su comunicado ya leído (``enfen_latest`` deja «ok») es el último dato válido."""
    base, root = site
    src = json.loads((root / "data" / "sources.json").read_text(encoding="utf-8"))
    rows = src["sources"]
    assert len(rows) >= 6
    relayed = {rows[0]["id"]: ("relay-peru", "recolector en el Perú"), rows[1]["id"]: ("relay-n8n", "n8n"),
               rows[2]["id"]: ("relay-manual", "consola de documentos"), rows[3]["id"]: ("mirror", "otra dirección oficial")}
    for r in rows:
        if r["id"] in relayed:
            r.update(status="ok", channel=relayed[r["id"]][0], archivedAt="2026-10-20T02:10:00+00:00")
    direct = rows[4]
    direct.update(status="ok", channel="direct")
    carried = rows[5]
    carried.update(status="ok", channel="previous-publication", carried=True)
    page.route("**/data/sources.json*", lambda r: r.fulfill(status=200, content_type="application/json",
                                                           body=json.dumps(src)))
    go(page, base, "metodologia")
    table = page.locator("#sources-table")
    expect(table.locator("tbody tr")).to_have_count(len(rows), timeout=10000)
    for sid, (_, via) in relayed.items():
        status = table.locator(f'tr[data-source="{sid}"] td').first
        expect(status).to_contain_text(via)
        expect(status).not_to_contain_text("Directa")
    expect(table.locator(f'tr[data-source="{rows[0]["id"]}"] td').first).to_contain_text("copia del")
    expect(table.locator(f'tr[data-source="{direct["id"]}"] td').first).to_contain_text("Directa")
    kept = table.locator(f'tr[data-source="{carried["id"]}"] td').first
    expect(kept).to_contain_text("Último dato válido")
    expect(kept).not_to_contain_text("Directa")
    expect(kept.locator(".chip")).to_have_class(re.compile(r"\bchip-watch\b"))


def test_downloads_exist_and_csv_is_safe(site, page):
    base, root = site
    go(page, base, "datos")
    hrefs = page.locator("[data-tour-id=downloads] a").evaluate_all("els => els.map(a => a.getAttribute('href'))")
    assert len(hrefs) > 10
    for h in hrefs:
        assert (root / h).exists(), h
    with page.expect_download() as dl:
        page.get_by_role("link", name="Descargar CSV").click()
    assert dl.value.suggested_filename.endswith(".csv")


def test_mismatched_publication_is_not_mixed(site, page):
    base, root = site
    series = json.loads((root / "data" / "series.json").read_text(encoding="utf-8"))
    series["publicationId"] = "otra-publicacion"
    page.route("**/data/series.json*", lambda r: r.fulfill(status=200, content_type="application/json", body=json.dumps(series)))
    go(page, base, "costero")
    page.wait_for_selector("#banner .notice-alert")
    assert "otra publicación" in page.locator("#banner").inner_text()


def test_data_failure_shows_containment_text(site, page):
    base, _ = site
    page.route("**/data/dashboard.json*", lambda r: r.fulfill(status=503, body="no"))
    page.goto(base)
    page.wait_for_selector("text=Datos actuales en proceso de validación")


@pytest.mark.nucleo
def test_no_inline_scripts_and_strict_csp(site):
    _, root = site
    html = (root / "index.html").read_text(encoding="utf-8")
    assert "script-src 'self'" in html and "unsafe-eval" not in html
    # «'unsafe-inline'» en script-src deja correr lo que traiga un titular; en style-src lo usan los gráficos.
    assert "'unsafe-inline'" not in re.search(r"script-src([^;\"]*)", html)[1]
    assert not re.search(r"<script(?![^>]*\bsrc=)[^>]*>", html), "no debe haber scripts en línea"


# --- Dispositivos de referencia (tools/devices.py) ----------------------------

@pytest.fixture(scope="module", params=["chromium", "webkit", "firefox"])
def engine(request, playwright, browser):
    """El motor pedido si está instalado (WebKit = Safari de iPhone y Mac); si no, la prueba se omite."""
    name = request.param
    if name == "chromium":
        yield playwright, browser
        return
    exe = os.environ.get(f"PW_{name.upper()}")
    try:
        b = getattr(playwright, name).launch(executable_path=exe) if exe else getattr(playwright, name).launch()
    except Exception as exc:  # motor no instalado en este equipo
        if os.environ.get("CI"):  # en CI se instalan los tres motores: si uno no arranca, es una falla
            raise
        pytest.skip(f"{name} no está instalado: {str(exc).splitlines()[0]}")
    yield playwright, _Pinned(b)
    b.close()


def test_news_fits_every_reference_device(site, engine):
    """Noticias (pestaña Perú) sin desborde horizontal ni errores en cada dispositivo de su motor."""
    from tools.devices import DEVICES, context_options

    base, _ = site
    p, b = engine
    name = b.browser_type.name
    checked = 0
    for dev_id, label, eng, desc, extra in DEVICES:
        if eng != name and not (name == "chromium" and os.environ.get("ENSO_ALL_DEVICES_ON_CHROMIUM", "1") == "1"):
            continue
        ctx = b.new_context(**context_options(p, name, desc, extra))
        pg = ctx.new_page()
        errors = []
        pg.on("pageerror", lambda e: errors.append(str(e)))
        pg.goto(f"{base}#/noticias?tab=peru")
        expect(pg.locator(".news-filters")).to_be_visible(timeout=15000)
        # clientWidth, no innerWidth: con la emulación móvil innerWidth crece con el desborde.
        dims = pg.evaluate("() => [document.scrollingElement.scrollWidth, document.documentElement.clientWidth]")
        assert dims[0] <= dims[1] + 1, f"{label}: la página mide {dims[0]} px en una pantalla de {dims[1]} px"
        assert not errors, f"{label}: {errors}"
        if dev_id not in ("kaios-flip",):
            pg.get_by_role("button", name=re.compile("^Radio y TV")).click()
            expect(pg).to_have_url(re.compile(r"tipo=radiotv"))
        ctx.close()
        checked += 1
    if not checked:
        pytest.skip(f"ningún dispositivo de referencia usa {name}")


# Anillo del área elegida: va después de todas las áreas y bordes del SVG (ningún vecino lo tapa), dibuja la
# forma esperada, deja pasar el clic al área de abajo y su brillo late salvo que se pida menos movimiento.
RING_CHECK = """({ svg, shape, d }) => {
  const root = document.querySelector(svg), ring = root.querySelector('.sel-ring');
  if (!ring) return null;
  const line = ring.querySelector('.sel-line'), want = d || root.querySelector(shape).getAttribute('d');
  const below = [...root.querySelectorAll('path:not(.sel-ring *)')];
  const p = line.getPointAtLength(0), m = line.getScreenCTM(), x = m.a * p.x + m.c * p.y + m.e, y = m.b * p.x + m.d * p.y + m.f;
  return {
    above: below.every((e) => e.compareDocumentPosition(ring) & Node.DOCUMENT_POSITION_FOLLOWING),
    shape: line.getAttribute('d') === want,
    clickThrough: !document.elementFromPoint(x, y)?.closest('.sel-ring'),
    glow: getComputedStyle(ring.querySelector('.sel-glow')).animationName,
  };
}"""
RING_OK = {"above": True, "shape": True, "clickThrough": True, "glow": "sel-glow"}


def test_memory_map_ring_marks_the_selected_area_above_every_border(site, browser):
    """Mapa de la memoria: el área elegida lleva un anillo encima de los bordes vecinos y del contorno de los
    departamentos, con su propia forma aunque el mapa muestre un nivel más fino (una provincia entre distritos),
    y se queda quieto si se pide menos movimiento."""
    base, root = site
    geo = json.loads((root / "assets" / "historico" / "mapa.json").read_text(encoding="utf-8"))
    deps = {d["code"]: d["d"] for d in json.loads((root / "assets" / "peru-map.json").read_text(encoding="utf-8"))["departments"]}
    cases = [("1501", "distrito", geo["provinces"]["1501"]["d"]), ("1501", "provincia", geo["provinces"]["1501"]["d"]),
             ("20", "departamento", deps["20"]), ("200101", "distrito", geo["districts"]["200101"]["d"])]
    for motion in ("no-preference", "reduce"):
        ctx = browser.new_context(viewport={"width": 1280, "height": 900}, locale="es-PE", reduced_motion=motion)
        pg = ctx.new_page()
        errors = []
        pg.on("pageerror", lambda e: errors.append(str(e)))
        try:
            for area, nivel, d in cases:
                pg.goto(f"{base}#/memoria?area={area}&nivel={nivel}")
                expect(pg.locator(".hz-mapbox .sel-ring")).to_have_count(1)
                got = pg.evaluate(RING_CHECK, {"svg": ".hz-mapbox .hz-svg", "d": d})
                assert got == {**RING_OK, "glow": "none" if motion == "reduce" else "sel-glow"}, (area, nivel, got)
            pg.locator(".hz-prof-top [data-area='']").click()
            expect(pg.locator(".hz-mapbox .sel-ring")).to_have_count(0)
            assert not errors, errors
        finally:
            ctx.close()


@pytest.mark.parametrize("variant", ["A", "B", "C", "D"])
def test_alert_map_filters_the_news_and_remembers_the_version(site, browser, variant):
    """Mapa de alertas sobre las noticias: cada versión se dibuja sin errores ni desbordes en un teléfono, un
    departamento filtra los avisos (y queda en la URL), y la versión elegida se recuerda al volver."""
    base, root = site
    feed = json.loads((root / "data" / "feed.json").read_text(encoding="utf-8"))
    alerts = next((g["items"] for g in feed["groups"] if g["id"] == "alertas"), [])
    with_dep = [a for a in alerts if (a.get("geo") or {}).get("places")]
    for w in (320, 1366):
        ctx = browser.new_context(viewport={"width": w, "height": 900}, locale="es-PE")
        ctx.add_init_script(f"if (!sessionStorage.getItem('t')) {{ sessionStorage.setItem('t', 1); localStorage.setItem('enso-mapa-version', JSON.stringify({{v: '{variant}', chosen: false, at: '2000-01-01'}})); }}")
        pg = ctx.new_page()
        errors = []
        pg.on("pageerror", lambda e: errors.append(str(e)))
        pg.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
        try:
            pg.goto(f"{base}#/noticias")
            expect(pg.locator(f".amap.amap-v{variant}")).to_be_visible()
            expect(pg.locator("#amap-ver")).to_have_value(variant)
            assert pg.locator(".amap-svg path.dep").count() == 25
            overflow = pg.evaluate("document.documentElement.scrollWidth - document.documentElement.clientWidth")
            assert overflow <= 1, f"desbordamiento de {overflow}px a {w}px"
            if with_dep and w == 1366:
                dep = with_dep[0]["geo"]["places"][0]["code"][:2]
                pg.locator(f'path.dep[data-dep="{dep}"]').focus()
                expect(pg.locator(".amap-tip")).to_be_visible()
                pg.keyboard.press("Enter")
                expect(pg).to_have_url(re.compile(rf"dep={dep}"))
                expect(pg.locator(".amap-filtered")).to_contain_text("según el filtro del mapa")
                assert pg.evaluate(RING_CHECK, {"svg": ".amap-svg", "shape": f'path.dep[data-dep="{dep}"]'}) == RING_OK
                n = pg.locator("#fg-alertas-list .feed-item").count()
                assert 1 <= n <= len(alerts)
                pg.locator(".amap-filtered [data-clear-map]").click()
                expect(pg.locator(".amap-filtered")).to_have_count(0)
                expect(pg.locator(".amap-svg .sel-ring")).to_have_count(0)
                pg.select_option("#amap-ver", "C" if variant != "C" else "A")
                pg.reload()
                expect(pg.locator("#amap-ver")).to_have_value("C" if variant != "C" else "A")
            assert not errors, errors
        finally:
            ctx.close()


def _muestra_su_cuadro(pg, punto) -> None:
    """Al cargar, el mapa se arma dos o tres veces en un segundo; en una máquina lenta la segunda se llevaba el cuadro."""
    for _ in range(20):
        punto.hover(force=True)
        if pg.locator(".amap-tip").is_visible():
            break
        pg.mouse.move(0, 0)
        pg.wait_for_timeout(250)
    expect(pg.locator(".amap-tip")).to_be_visible()


def test_maps_draw_what_is_known_finer_than_the_area(site, browser):
    """Los dos mapas dibujan lo que se sabe más fino que el departamento o el distrito: en el de alertas, las zonas,
    los distritos con quebradas y los puntos de los avisos (con su cuadro); en el de la memoria, los registros con
    punto propio o de centro poblado. La capa de cuencas de la ANA se prende y se apaga, y nada tapa el anillo."""
    base, root = site
    feed = json.loads((root / "data" / "feed.json").read_text(encoding="utf-8"))
    alerts = next((g["items"] for g in feed["groups"] if g["id"] == "alertas"), [])
    if not any(a.get("detail") for a in alerts):
        pytest.skip("la publicación no trae avisos con detalle")
    # El reloj, poco después del último aviso: así los avisos de la publicación siguen vigentes o recientes.
    last = max(datetime.fromisoformat(a["date"].replace("Z", "+00:00")) for a in alerts if a.get("date"))
    ctx = browser.new_context(viewport={"width": 1280, "height": 900}, locale="es-PE")
    pg = ctx.new_page()
    errors = []
    pg.on("pageerror", lambda e: errors.append(str(e)))
    pg.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
    try:
        pg.clock.install(time=last + timedelta(minutes=90))
        pg.goto(f"{base}#/noticias")
        expect(pg.locator(".amap-svg .amap-detail")).to_have_count(1)
        assert pg.locator(".amap-svg .amap-pt").count() > 0
        _muestra_su_cuadro(pg, pg.locator(".amap-svg .amap-pt").first)
        expect(pg.locator(".amap-tip strong").first).to_have_text(re.compile(r"\S"))
        pg.locator('.amap [data-layer="cuencas"]').click()
        expect(pg.locator(".amap-svg .amap-basins path")).to_have_count(231)
        pg.locator('.amap [data-layer="detalle"]').click()
        expect(pg.locator(".amap-svg .amap-detail")).to_have_count(0)
        dep = next(a["geo"]["places"][0]["code"][:2] for a in alerts if (a.get("geo") or {}).get("places"))
        pg.locator(f'path.dep[data-dep="{dep}"]').focus()
        pg.keyboard.press("Enter")
        assert pg.evaluate(RING_CHECK, {"svg": ".amap-svg", "shape": f'path.dep[data-dep="{dep}"]'}) == RING_OK

        pg.goto(f"{base}#/memoria?nivel=distrito&area=20&cuencas=1")
        expect(pg.locator(".hz-mapbox .hz-basins path")).to_have_count(231)
        expect(pg.locator(".hz-mapbox .hz-pts circle").first).to_be_attached()
        expect(pg.locator("#hz-pts-note")).to_contain_text("registros de esta área tienen un punto más fino que su distrito")
        layers = pg.evaluate("[...document.querySelector('.hz-mapbox .hz-svg').children].map((e) => e.getAttribute('class'))")
        assert layers[-3:] == ["hz-basins", "hz-pts", "sel-ring"], layers
        deps = {d["code"]: d["d"] for d in json.loads((root / "assets" / "peru-map.json").read_text(encoding="utf-8"))["departments"]}
        assert pg.evaluate(RING_CHECK, {"svg": ".hz-mapbox .hz-svg", "d": deps["20"]}) == RING_OK
        assert pg.locator(".hz-ev-fine").count() > 0
        pg.locator('.hz-layers [data-layer="cuencas"]').click()
        expect(pg.locator(".hz-mapbox .hz-basins")).to_have_count(0)
        expect(pg).not_to_have_url(re.compile(r"cuencas=1"))
        assert not errors, errors
    finally:
        ctx.close()


def test_variant_results_view_without_backend(page, site):
    """#/variantes en un sitio sin Functions (GitHub Pages, servidor local) dice que no hay datos, sin romperse."""
    base, _ = site
    page.goto(f"{base}#/variantes")
    expect(page.locator("#ab-stats")).to_contain_text("No se pudo leer la analítica")


def _errors(pg):
    errors = []
    pg.on("pageerror", lambda e: errors.append(str(e)))
    pg.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
    return errors


def _overflow(pg):
    return pg.evaluate("document.scrollingElement.scrollWidth - document.documentElement.clientWidth")


def _view(pg, key):
    return pg.evaluate(f"JSON.parse(localStorage.getItem('{key}') || 'null')")


@pytest.mark.parametrize("w", [320, 1366])
def test_memory_detail_views_open_from_the_map_header(site, browser, w):
    """Mapa de la memoria, vistas de detalle: se abren con los botones de arriba del mapa (no hay otro tablero
    debajo), cada una se dibuja sin errores ni desbordes, lo que se toca abre su ficha y queda en la URL, y la vista
    elegida es la que abre la próxima visita."""
    base, root = site
    units = json.loads((root / "assets" / "cuencas-mapa.json").read_text(encoding="utf-8"))["units"]
    ctx = browser.new_context(viewport={"width": w, "height": 900}, locale="es-PE")
    pg = ctx.new_page()
    errors = _errors(pg)
    try:
        pg.goto(f"{base}#/memoria")
        views = pg.locator("section[aria-labelledby='hz-map-h'] .hz-views")
        expect(views.locator("[data-vista='resumen']")).to_have_attribute("aria-pressed", "true")
        cards = pg.locator("main section.card").count()

        views.locator("[data-vista='cuencas']").click()
        expect(pg).to_have_url(re.compile(r"vista=cuencas"))
        expect(pg.locator(".hz-mapbox svg.hz-det path[data-basin]")).to_have_count(len(units))
        assert pg.locator(".hz-mapbox .hz-rivers path").count() > 50
        assert pg.locator("main section.card").count() == cards  # el detalle cambia el mapa, no agrega tableros
        assert _overflow(pg) <= 1
        pg.locator("#hz-side [data-cuenca]").first.click()
        expect(pg).to_have_url(re.compile(r"cuenca=\d+"))
        expect(pg.locator(".hz-mapbox .sel-ring")).to_have_count(1)
        river = pg.locator("#hz-side [data-foco^='r:']").first
        if river.count():
            river.click()
            expect(pg).to_have_url(re.compile(r"foco=r"))
            expect(pg.locator(".hz-mapbox .hz-river.on")).to_have_count(1)
            pg.locator("#hz-side [data-foco='']").first.click()
            expect(pg).not_to_have_url(re.compile(r"foco="))
        pg.locator("#hz-side [data-cuenca='']").first.click()
        expect(pg).not_to_have_url(re.compile(r"cuenca="))

        views.locator("[data-vista='puntos']").click()
        expect(pg).to_have_url(re.compile(r"vista=puntos"))
        assert pg.locator(".hz-mapbox .hz-hx").count() > 100
        expect(pg.locator("#hz-side")).to_contain_text("registros tienen un punto")
        assert _overflow(pg) <= 1
        pg.locator("#hz-side [data-foco^='r:']").first.click()
        expect(pg).to_have_url(re.compile(r"foco=r"))
        expect(pg.locator(".hz-mapbox .hz-river.on")).to_have_count(1)
        expect(pg.locator("#hz-side .hz-prof-h").first).to_be_visible()

        views.locator("[data-vista='riesgo']").click()
        expect(pg).to_have_url(re.compile(r"vista=riesgo"))
        expect(pg).not_to_have_url(re.compile(r"foco="))
        expect(pg.locator("[data-celda]")).to_have_count(9)
        assert pg.locator(".hz-mapbox .hz-mz").count() > 0
        assert _overflow(pg) <= 1
        pg.locator("[data-celda='22']").click()
        expect(pg).to_have_url(re.compile(r"celda=22"))
        expect(pg.locator("[data-celda='22']")).to_have_attribute("aria-pressed", "true")
        pg.locator("[data-mz]").click()
        expect(pg).to_have_url(re.compile(r"mz=0"))
        expect(pg.locator(".hz-mapbox .hz-mz")).to_have_count(0)

        assert _view(pg, "enso-vista-memoria")["v"] == "riesgo" and _view(pg, "enso-vista-memoria")["chosen"]
        pg.goto(f"{base}#/historia")
        pg.goto(f"{base}#/memoria")
        expect(views.locator("[data-vista='riesgo']")).to_have_attribute("aria-pressed", "true")
        # Un enlace con otros filtros (un área) abre el resumen, sin cambiar la vista elegida.
        pg.goto(f"{base}#/memoria?nivel=distrito&area=200101")
        expect(views.locator("[data-vista='resumen']")).to_have_attribute("aria-pressed", "true")
        assert _view(pg, "enso-vista-memoria")["v"] == "riesgo"
        assert not errors, errors
    finally:
        ctx.close()


def test_memory_area_figures_count_in_their_area_not_in_the_district(site, browser):
    """Una cifra de un área mayor (``AreaCifras``: DesInventar puso en Subtanjalla los 10 000 afectados de la provincia
    de Ica en 1976) no se suma al distrito, y su registro dice de qué área es."""
    base, root = site
    ev = json.loads((root / "assets" / "historico" / "eventos.json").read_text(encoding="utf-8"))
    cols = {c: i for i, c in enumerate(ev["cols"])}
    rows = [r for r in ev["rows"] if r[cols["Ubigeo"]] == "110112"]
    mine = sum(r[cols["Afectados"]] for r in rows if str(r[cols["i"]]) not in ev["areaCifras"])
    theirs = [r for r in rows if ev["areaCifras"].get(str(r[cols["i"]])) == "1101"]
    assert theirs and mine
    ctx = browser.new_context(viewport={"width": 1366, "height": 900}, locale="es-PE")
    pg = ctx.new_page()
    errors = _errors(pg)
    try:
        pg.goto(f"{base}#/memoria?nivel=distrito&area=110112")
        kv = pg.locator(".hz-kv div", has_text="Afectados, damnificados o desplazados").locator("dd")
        expect(kv).to_have_text(re.compile(rf"^{mine // 1000}\D?{mine % 1000:03d}$"))
        expect(pg.locator(".hz-ev", has_text="cifras de Ica")).to_have_count(len(theirs))
        assert not errors, errors
    finally:
        ctx.close()


@pytest.mark.parametrize("area, has, says", [
    # Quiquijana, julio de 2025: 110 hectáreas de toda la provincia de Quispicanchi.
    ("081212", "cobertura natural 110", "Cifras de daños de un área mayor: Quispicanchi (Cusco)"),
    # Andabamba, 1974: los fallecidos sí son del distrito; las demás cifras, de todo Huancavelica.
    ("090202", "300 fallecidos", "Las demás cifras de daños son de un área mayor: Huancavelica"),
    # Celendín, octubre de 2026: la corrección está después de donde la ficha corta la descripción.
    ("060301", "KmVias 350 → 0.35", "El observatorio lee 350 metros; el INDECI no lo ha confirmado"),
    # Carapo, 1997: la ficha declara miles de víctimas que ninguna otra fuente cuenta, y no están en los totales.
    ("050302", "141 fallecidos y 2 342 desaparecidos", "Se buscó con cinco cruces y ninguno la confirma")])
def test_memory_record_says_what_its_figures_are(site, browser, area, has, says):
    base, _ = site
    ctx = browser.new_context(viewport={"width": 360, "height": 800}, locale="es-PE")
    pg = ctx.new_page()
    try:
        pg.goto(f"{base}#/memoria?nivel=distrito&area={area}")
        expect(pg.locator(".hz-ev").first).to_be_visible()
        record = pg.locator(".hz-ev", has_text=has)
        while not record.count():  # la lista empieza por las fichas con más víctimas; al final ya no hay botón y falla
            pg.locator("#hz-more").click(timeout=5000)
        expect(record).to_contain_text(says)
    finally:
        ctx.close()


@pytest.mark.parametrize("w", [320, 1366])
def test_news_detail_views_show_alerts_by_basin_and_district_with_their_history(site, browser, w):
    """Mapa de Noticias, vistas de detalle: avisos por cuenca y distritos en aviso con su memoria de desastres. Se
    abren desde la cabecera del mapa, sin errores ni desbordes; una cuenca o un distrito abre su ficha con el enlace
    a su memoria, y la vista elegida se recuerda."""
    base, root = site
    feed = json.loads((root / "data" / "feed.json").read_text(encoding="utf-8"))
    alerts = next((g["items"] for g in feed["groups"] if g["id"] == "alertas"), [])
    if not alerts:
        pytest.skip("la publicación no trae avisos")
    last = max(datetime.fromisoformat(a["date"].replace("Z", "+00:00")) for a in alerts if a.get("date"))
    units = json.loads((root / "assets" / "cuencas-mapa.json").read_text(encoding="utf-8"))["units"]
    ctx = browser.new_context(viewport={"width": w, "height": 900}, locale="es-PE")
    pg = ctx.new_page()
    errors = _errors(pg)
    try:
        pg.clock.install(time=last + timedelta(minutes=90))
        pg.goto(f"{base}#/noticias")
        expect(pg.locator(".amap .amap-views [data-vista='resumen']")).to_have_attribute("aria-pressed", "true")
        expect(pg.locator("#amap-ver")).to_be_visible()
        for vista, attr in (("cuencas", "data-basin"), ("distritos", "data-dist")):
            pg.locator(f".amap .amap-views [data-vista='{vista}']").click()
            expect(pg).to_have_url(re.compile(rf"vista={vista}"))
            expect(pg.locator(f".amap.amap-v{vista} svg.amap-det")).to_be_visible()
            expect(pg.locator("#amap-ver")).to_have_count(0)  # la versión A–D es del resumen
            if vista == "cuencas":
                expect(pg.locator(f".amap-det path[{attr}]")).to_have_count(len(units))
            assert _overflow(pg) <= 1, f"{vista} a {w}px"
            rows = pg.locator(f".amap-side .rank-row[{attr}]")
            if rows.count():
                rows.first.click()
                expect(pg.locator(".amap-det .sel-ring")).to_have_count(1)
                expect(pg.locator(".amap-side .amap-memo")).to_contain_text("Memoria")
                link = pg.locator(".amap-side .amap-memo a[data-memoria]")
                expect(link).to_have_attribute("href", re.compile(r"^#/memoria\?(vista=cuencas&cuenca=\d+|nivel=distrito&area=\d{6})$"))
                pg.locator(f".amap-side .amap-sel-top [{attr}='']").click()
                expect(pg.locator(".amap-det .sel-ring")).to_have_count(0)
            else:
                expect(pg.locator(".amap-side")).to_contain_text("Ningún aviso de este filtro")
        assert _view(pg, "enso-vista-noticias") == {"v": "distritos", "chosen": True, "at": _view(pg, "enso-vista-noticias")["at"]}
        pg.goto(f"{base}#/datos")
        pg.goto(f"{base}#/noticias")
        expect(pg.locator(".amap.amap-vdistritos")).to_be_visible()
        pg.locator(".amap .amap-views [data-vista='resumen']").click()
        expect(pg.locator(".amap .amap-svg path.dep")).to_have_count(25)
        expect(pg).to_have_url(re.compile(r"vista=resumen"))
        assert not errors, errors
    finally:
        ctx.close()


def test_a_shared_link_shows_its_view_without_changing_the_chosen_one(site, browser):
    """Un enlace con ?vista= (alguien lo compartió) muestra esa vista sin cambiar la que la persona eligió."""
    base, _ = site
    ctx = browser.new_context(viewport={"width": 1280, "height": 900}, locale="es-PE")
    pg = ctx.new_page()
    errors = _errors(pg)
    try:
        pg.goto(f"{base}#/memoria?vista=puntos")
        expect(pg.locator(".hz-views [data-vista='puntos']")).to_have_attribute("aria-pressed", "true")
        assert _view(pg, "enso-vista-memoria")["v"] == "resumen"
        pg.goto(f"{base}#/noticias?vista=cuencas")
        expect(pg.locator(".amap.amap-vcuencas")).to_be_visible()
        assert _view(pg, "enso-vista-noticias")["v"] == "resumen"
        pg.goto(f"{base}#/datos")
        pg.goto(f"{base}#/noticias")
        expect(pg.locator(".amap .amap-views [data-vista='resumen']")).to_have_attribute("aria-pressed", "true")
        assert not errors, errors
    finally:
        ctx.close()


# --- Los datos de un detalle no llegan, y el enlace dice siempre la vista ---

class _Red:
    """Una red que corta los archivos de ``corta`` mientras estén ahí; ``pedidos`` es lo que se pidió de ellos."""

    def __init__(self, pg, *archivos):
        self.corta, self.pedidos = set(archivos), []
        pg.route(re.compile("|".join(re.escape(a) for a in archivos)), self._maneja)

    def _maneja(self, r):
        self.pedidos.append(r.request.url.rsplit("/", 1)[-1].split("?")[0])
        (r.abort if any(a in r.request.url for a in self.corta) else r.continue_)()


#: Pestaña -> (clave de la vista propia, el dibujo de un detalle)
CON_VISTAS = {"noticias": ("enso-vista-noticias", ".amap-mapbox > svg.amap-det"), "memoria": ("enso-vista-memoria", ".hz-mapbox > svg.hz-det")}
#: Cuántas veces se pide un archivo antes de decir que no llegó: Noticias insiste una vez sola (lib/archivo.js).
INTENTOS = {"noticias": 2, "memoria": 1}


def _sin_avisos(root) -> bool:
    feed = json.loads((root / "data" / "feed.json").read_text(encoding="utf-8"))
    return not any(g["items"] for g in feed["groups"] if g["id"] == "alertas")


@pytest.mark.parametrize("ruta,vista,archivo", [
    ("noticias", "cuencas", "historico/mapa.json"), ("noticias", "cuencas", "assets/cuencas-mapa.json"), ("noticias", "distritos", "historico/historia.json"),
    ("memoria", "cuencas", "historico/finos.json"), ("memoria", "puntos", "capas/rios-mapa.json"), ("memoria", "cuencas", "assets/cuencas-mapa.json")])
def test_a_detail_whose_data_does_not_arrive_says_so_and_a_retry_loads_it(site, browser, ruta, vista, archivo):
    """Si faltaba un solo archivo de un detalle, la página pasaba a «Resumen» sin decir nada; en la Memoria borraba la
    vista del enlace, y en Noticias el segundo intento quedaba en «Cargando…» para siempre. Todo con el teclado."""
    base, root = site
    if ruta == "noticias" and _sin_avisos(root):
        pytest.skip("la publicación no trae avisos")
    clave, dibujo = CON_VISTAS[ruta]
    ctx = browser.new_context(viewport={"width": 1280, "height": 900}, locale="es-PE")
    pg = ctx.new_page()
    errors = []
    pg.on("pageerror", lambda e: errors.append(str(e)))
    red = _Red(pg, archivo)
    try:
        pg.goto(f"{base}#/{ruta}")
        boton = pg.locator(f"[data-vista='{vista}']")
        boton.focus()
        pg.keyboard.press("Enter")
        aviso, otra = pg.get_by_role("alert"), pg.get_by_role("button", name="Reintentar")
        expect(aviso).to_contain_text("No llegaron los datos de esta vista")
        expect(aviso).to_contain_text("Revise su conexión y pulse «Reintentar»")
        expect(boton).to_have_attribute("aria-pressed", "true")
        expect(boton).to_be_focused()
        expect(pg).to_have_url(re.compile(f"vista={vista}"))

        otra.focus()
        pg.keyboard.press("Enter")
        expect(aviso).to_contain_text("El último intento tampoco funcionó")
        expect(otra).to_be_focused()

        antes = len(red.pedidos)
        red.corta.clear()
        pg.keyboard.press("Enter")
        expect(pg.locator(dibujo)).to_be_visible()
        expect(otra).to_have_count(0)
        expect(aviso).to_have_count(0)
        expect(boton).to_be_focused()
        assert len(red.pedidos) == antes + 1, "«Reintentar» no volvió a pedir el archivo"
        expect(pg).to_have_url(re.compile(f"vista={vista}"))
        assert _view(pg, clave)["v"] == vista
        assert not errors, errors
    finally:
        ctx.close()


@pytest.mark.parametrize("ruta", ["noticias", "memoria"])
def test_while_it_retries_it_says_so_and_a_second_press_does_not_ask_again(site, browser, ruta):
    base, root = site
    if ruta == "noticias" and _sin_avisos(root):
        pytest.skip("la publicación no trae avisos")
    ctx = browser.new_context(viewport={"width": 1280, "height": 900}, locale="es-PE")
    pg = ctx.new_page()
    pedidos = []

    def la_primera_carga_no_y_la_segunda_queda_abierta(r):
        pedidos.append(r)
        if len(pedidos) != INTENTOS[ruta] + 1:
            r.abort()

    pg.route(re.compile(r"assets/cuencas-mapa\.json"), la_primera_carga_no_y_la_segunda_queda_abierta)
    try:
        pg.goto(f"{base}#/{ruta}?vista=cuencas")
        otra, aviso = pg.get_by_role("button", name="Reintentar"), pg.get_by_role("alert")
        otra.focus()
        pg.keyboard.press("Enter")
        expect(aviso).to_have_text("Intentando de nuevo…")
        expect(otra).to_be_focused()
        pg.keyboard.press("Enter")
        pg.wait_for_timeout(500)
        assert len(pedidos) == INTENTOS[ruta] + 1
        pedidos[-1].abort()
        expect(aviso).to_contain_text("El último intento tampoco funcionó")
        expect(otra).to_be_focused()
    finally:
        ctx.close()


@pytest.mark.parametrize("ruta", ["noticias", "memoria"])
def test_a_shared_detail_that_fails_keeps_the_link_and_the_readers_own_view(site, browser, ruta):
    """Un enlace a un detalle que no carga: el enlace sigue diciendo esa vista, la preferencia de quien lo abre no cambia, un
    redibujo no repite la alerta ni pide otra vez, «Resumen» sigue sirviendo y volver a elegir el detalle lo carga."""
    base, root = site
    if ruta == "noticias" and _sin_avisos(root):
        pytest.skip("la publicación no trae avisos")
    clave, dibujo = CON_VISTAS[ruta]
    ctx = browser.new_context(viewport={"width": 1280, "height": 900}, locale="es-PE")
    pg = ctx.new_page()
    red = _Red(pg, "assets/cuencas-mapa.json")
    try:
        pg.goto(f"{base}#/{ruta}?vista=cuencas")
        alerta, otra = pg.get_by_role("alert"), pg.get_by_role("button", name="Reintentar")
        expect(alerta).to_contain_text("No llegaron los datos")
        expect(pg).to_have_url(re.compile("vista=cuencas"))
        propia = _view(pg, clave)
        assert (propia["v"], propia["chosen"]) == ("resumen", False)
        assert pg.evaluate("document.activeElement === document.body"), "nadie había enfocado el mapa: el foco no se mueve"

        antes = len(red.pedidos)
        if ruta == "noticias":
            pg.locator(".amap-filters [data-f='nivel'][data-v='3']").click()
            expect(pg).to_have_url(re.compile("nivel=3"))
        else:
            pg.locator("#hz-filters [name='peligro']").select_option("agua")
            expect(pg).to_have_url(re.compile("peligro=agua"))
        expect(otra).to_have_count(1)
        expect(alerta).to_have_count(0)
        expect(pg).to_have_url(re.compile("vista=cuencas"))
        assert len(red.pedidos) == antes
        pg.locator("[data-vista='cuencas']").click()  # elegirla otra vez también la pide
        expect(alerta).to_contain_text("El último intento tampoco funcionó")
        assert len(red.pedidos) == antes + INTENTOS[ruta]

        pg.locator("[data-vista='resumen']").click()
        expect(otra).to_have_count(0)
        expect(pg.locator(".amap-mapbox svg.amap-svg path.dep, .hz-mapbox > svg.hz-svg:not(.hz-det) path").first).to_be_visible()
        red.corta.clear()
        pg.locator("[data-vista='cuencas']").click()
        expect(pg.locator(dibujo)).to_be_visible()
    finally:
        ctx.close()


def test_the_poverty_view_still_draws_and_says_that_the_blocks_are_missing(site, browser):
    """«Daños y pobreza» solo usa el archivo de las manzanas: sin él se dibujaba igual y no lo decía, y sin los de los ríos,
    que no usa, no se dibujaba."""
    base, _ = site
    ctx = browser.new_context(viewport={"width": 1280, "height": 900}, locale="es-PE")
    pg = ctx.new_page()
    red = _Red(pg, "capas/manzanas-riesgo.json", "historico/finos.json", "capas/rios-mapa.json")
    try:
        pg.goto(f"{base}#/memoria?vista=riesgo")
        expect(pg.get_by_role("alert")).to_contain_text("No llegaron las manzanas en riesgo del CENEPRED")
        expect(pg.locator("[data-celda]")).to_have_count(9)
        expect(pg.locator(".hz-mapbox .hz-mz")).to_have_count(0)
        red.corta.discard("capas/manzanas-riesgo.json")
        pg.get_by_role("button", name="Reintentar").click()
        expect(pg.locator(".hz-mapbox .hz-mz")).to_have_count(1)
        expect(pg.get_by_role("button", name="Reintentar")).to_have_count(0)
        assert set(red.pedidos) == {"manzanas-riesgo.json"}
    finally:
        ctx.close()


def test_a_late_failure_of_one_detail_is_not_blamed_on_the_one_in_view(site, browser):
    """Mientras «Cuencas» carga, la persona pasa a «Daños y pobreza»: que falle lo de «Cuencas» no la devuelve a «Resumen»,
    no le dice que falta algo en la que mira y no le quita el foco."""
    base, _ = site
    ctx = browser.new_context(viewport={"width": 1280, "height": 900}, locale="es-PE")
    pg = ctx.new_page()
    abiertas = []
    pg.route(re.compile(r"historico/finos\.json"), lambda r: abiertas.append(r))
    try:
        pg.goto(f"{base}#/memoria")
        with pg.expect_request(re.compile(r"finos\.json")):
            pg.locator("[data-vista='cuencas']").click()
        riesgo = pg.locator("[data-vista='riesgo']")
        riesgo.click()
        for r in abiertas:
            r.abort()
        expect(pg.locator(".hz-mapbox .hz-mz")).to_have_count(1)
        expect(pg.get_by_role("button", name="Reintentar")).to_have_count(0)
        expect(riesgo).to_have_attribute("aria-pressed", "true")
        expect(riesgo).to_be_focused()
        expect(pg).to_have_url(re.compile("vista=riesgo"))
    finally:
        ctx.close()


def _OTRA_FORMA(r):
    r.fulfill(status=200, content_type="application/json", body="{}")


@pytest.mark.parametrize("ruta,vista,archivo", [("noticias", "cuencas", "assets/cuencas-mapa.json"), ("noticias", "distritos", "historico/mapa.json"),
                                                ("memoria", "cuencas", "assets/cuencas-mapa.json"), ("memoria", "riesgo", "capas/manzanas-riesgo.json")])
def test_a_file_that_arrives_with_another_shape_is_said_and_not_waited_for(site, browser, ruta, vista, archivo):
    """Un JSON válido sin lo que la vista dibuja (una publicación a medias, un proxy) dejaba «Cargando…» para siempre."""
    base, root = site
    if ruta == "noticias" and _sin_avisos(root):
        pytest.skip("la publicación no trae avisos")
    ctx = browser.new_context(viewport={"width": 1280, "height": 900}, locale="es-PE")
    pg = ctx.new_page()
    errors = []
    pg.on("pageerror", lambda e: errors.append(str(e)))
    pg.route(re.compile(re.escape(archivo)), _OTRA_FORMA)
    try:
        pg.goto(f"{base}#/{ruta}?vista={vista}")
        expect(pg.locator(".notice-warn", has_text="No llegaron l")).to_be_visible()
        otra = pg.get_by_role("button", name="Reintentar")
        expect(otra).to_be_visible()
        # El archivo ya sale bien: «Reintentar» lo pide de verdad, no usa el que llegó mal.
        pg.unroute(re.compile(re.escape(archivo)))
        otra.click()
        expect(otra).to_have_count(0)
        expect(pg.locator(".hz-mapbox .hz-mz" if vista == "riesgo" else CON_VISTAS[ruta][1])).to_have_count(1)
        assert not errors, errors
    finally:
        ctx.close()


@pytest.mark.parametrize("archivo", ["assets/historico/mapa.json", "assets/peru-map.json"])
def test_the_memoria_says_that_a_base_map_arrived_with_another_shape(site, browser, archivo):
    """Con ``{}`` en uno de los mapas de base la Memoria se quedaba en «Cargando el catálogo histórico…» sin decir nada."""
    ctx = browser.new_context(viewport={"width": 1280, "height": 900}, locale="es-PE")
    pg = ctx.new_page()
    pg.route(re.compile(re.escape(archivo)), _OTRA_FORMA)
    try:
        pg.goto(f"{site[0]}#/memoria")
        expect(pg.locator(".notice-warn", has_text="No se pudo cargar el catálogo histórico")).to_be_visible()
        # Al volver a la pestaña se pide otra vez.
        pg.unroute(re.compile(re.escape(archivo)))
        pg.goto(f"{site[0]}#/datos")
        pg.goto(f"{site[0]}#/memoria")
        expect(pg.locator(".hz-mapbox svg.hz-svg")).to_be_visible()
    finally:
        ctx.close()


@pytest.mark.parametrize("responde", ["{}", None])
def test_the_official_list_does_not_depend_on_the_map(site, browser, responde):
    """Sin los contornos de los departamentos (otra forma, o sin red) Noticias quedaba con el esqueleto para siempre, o sin mapa
    y sin decirlo. La lista de avisos oficiales sale igual."""
    base, root = site
    if _sin_avisos(root):
        pytest.skip("la publicación no trae avisos")
    ctx = browser.new_context(viewport={"width": 1280, "height": 900}, locale="es-PE")
    pg = ctx.new_page()
    pg.route(re.compile(r"assets/peru-map\.json"), _OTRA_FORMA if responde else lambda r: r.abort())
    try:
        pg.goto(f"{base}#/noticias")
        expect(pg.locator("#news-body .feed li").first).to_be_visible()
        # En cualquiera de las tres pestañas, dice en cuál están los avisos; y el lector de pantalla lo dice al fallar.
        expect(pg.locator("#alert-map").get_by_role("alert")).to_contain_text("No llegó el mapa de alertas. Los avisos están más abajo, en «Fuentes oficiales»")
        expect(pg.get_by_role("tab", name="Fuentes oficiales")).to_be_visible()
        # Al volver a la pestaña se pide otra vez.
        pg.unroute(re.compile(r"assets/peru-map\.json"))
        pg.goto(f"{base}#/datos")
        pg.goto(f"{base}#/noticias")
        expect(pg.locator("#alert-map path.dep").first).to_be_visible()
    finally:
        ctx.close()


def test_the_official_list_does_not_wait_for_a_map_that_hangs(site, browser):
    """Una petición que ni llega ni falla (un proxy, una red que se corta a medias) dejaba la página sin mapa y sin avisos."""
    base, root = site
    if _sin_avisos(root):
        pytest.skip("la publicación no trae avisos")
    ctx = browser.new_context(viewport={"width": 1280, "height": 900}, locale="es-PE")
    pg = ctx.new_page()
    abiertas = []
    pg.route(re.compile(r"assets/peru-map\.json"), abiertas.append)
    try:
        pg.goto(f"{base}#/noticias")
        expect(pg.locator("#news-body .feed li").first).to_be_visible(timeout=10000)
        expect(pg.locator("#alert-map")).to_have_text("Cargando el mapa de alertas…")
        abiertas.pop().continue_()
        expect(pg.locator("#alert-map path.dep").first).to_be_visible()
        # El mapa llegó tarde y queda conectado con la lista; la dirección sigue diciendo qué vista se ve.
        expect(pg).to_have_url(re.compile("vista=resumen"))
        pg.locator(".amap-filters [data-f='nivel'][data-v='3']").click()
        expect(pg).to_have_url(re.compile("nivel=3"))
        expect(pg).to_have_url(re.compile("vista=resumen"))
        expect(pg.locator("#news-body")).to_contain_text("según el filtro del mapa")
        expect(pg.locator(".amap-filters [data-f='nivel'][data-v='3']")).to_have_attribute("aria-pressed", "true")
        pg.locator("[data-clear-map]").click()  # un filtro de la lista, no del mapa
        expect(pg).not_to_have_url(re.compile("nivel="))
        expect(pg).to_have_url(re.compile("vista=resumen"))
    finally:
        ctx.close()


def test_a_filter_of_a_list_painted_before_the_map_keeps_the_view_in_the_address(site, browser):
    """La lista de los medios se pintó sin mapa: sus filtros copiaban la dirección de ese momento, todavía sin «vista=»."""
    base, root = site
    if _sin_avisos(root) or not (root / "data/news/clusters.json").exists():
        pytest.skip("la publicación no trae avisos o noticias")
    ctx = browser.new_context(viewport={"width": 1280, "height": 900}, locale="es-PE")
    pg = ctx.new_page()
    abiertas = []
    pg.route(re.compile(r"assets/peru-map\.json"), abiertas.append)
    try:
        pg.goto(f"{base}#/noticias?tab=peru")
        diarios = pg.locator(".kind-chip[data-kind='diario']")
        expect(diarios).to_be_visible(timeout=10000)
        abiertas.pop().continue_()
        # El mapa espera hasta 2 s sus distritos: con la máquina ocupada (3 de 8 corridas del 29-12) no alcanzaban 5 s.
        expect(pg).to_have_url(re.compile("vista=resumen"), timeout=20000)
        diarios.click()
        expect(pg).to_have_url(re.compile("tipo=diario"))
        expect(pg).to_have_url(re.compile("vista=resumen"))
    finally:
        ctx.close()


@pytest.mark.parametrize("tab", ["oficial", "peru"])
def test_the_official_warnings_do_not_wait_for_the_press(site, browser, tab):
    """Con las noticias de los medios colgadas, ni el mapa ni los avisos oficiales salían nunca, sin decir por qué."""
    base, root = site
    if _sin_avisos(root) or not (root / "data/news/clusters.json").exists():
        pytest.skip("la publicación no trae avisos o noticias")
    ctx = browser.new_context(viewport={"width": 1280, "height": 900}, locale="es-PE")
    pg = ctx.new_page()
    abiertas = []
    pg.route(re.compile(r"data/news/clusters\.json"), abiertas.append)
    try:
        pg.goto(f"{base}#/noticias?tab={tab}")
        expect(pg.locator("#alert-map path.dep").first).to_be_visible()
        cuerpo = pg.locator("#news-body")
        if tab == "peru":
            expect(cuerpo).to_contain_text("Cargando las noticias de los medios…")
            pg.get_by_role("tab", name="Fuentes oficiales").click()
        expect(cuerpo.locator(".feed li").first).to_be_visible()
        pg.get_by_role("tab", name="Perú").click()
        expect(cuerpo).to_contain_text("Cargando las noticias de los medios…")
        abiertas.pop().continue_()
        expect(cuerpo.locator(".kind-chip").first).to_be_visible()
        expect(pg.locator("#feeds-status th[scope='row']").first).to_be_attached()
    finally:
        ctx.close()


def test_the_press_arriving_late_leaves_the_map_as_it_was(site, browser):
    """Cambia la lista de abajo, no el filtro del mapa: redibujarlo cerraba «Ver el mapa como lista» y soltaba el foco."""
    base, root = site
    if _sin_avisos(root) or not (root / "data/news/clusters.json").exists():
        pytest.skip("la publicación no trae avisos o noticias")
    ctx = browser.new_context(viewport={"width": 1280, "height": 900}, locale="es-PE")
    pg = ctx.new_page()
    abiertas = []
    pg.route(re.compile(r"data/news/clusters\.json"), abiertas.append)
    try:
        pg.goto(f"{base}#/noticias?tab=peru")
        expect(pg.locator("#alert-map path.dep").first).to_be_visible()
        expect(pg.locator("#news-body")).to_contain_text("Cargando las noticias de los medios…")
        pg.locator(".amap-a11y > summary").click()
        pg.locator(".amap-a11y [data-dep]").first.focus()
        abiertas.pop().continue_()
        expect(pg.locator("#news-body .kind-chip").first).to_be_visible()
        expect(pg.locator(".amap-a11y")).to_have_attribute("open", "")
        expect(pg.locator(".amap-a11y [data-dep]").first).to_be_focused()
    finally:
        ctx.close()


@pytest.mark.parametrize("sitio", ["A", "B"])
def test_a_late_press_list_does_not_move_what_the_person_is_reading(site, browser, sitio):
    """La lista de «Perú» mide muchas pantallas: al llegar, quien leía «Descargas» quedaba en medio de las noticias en un navegador
    que no compensa. La versión B recorta además esa lista un momento después. Y no espera al estado de los feeds, que es la tabla
    del final."""
    base, root = site
    if _sin_avisos(root) or not (root / "data/news/clusters.json").exists():
        pytest.skip("la publicación no trae avisos o noticias")
    ctx = browser.new_context(viewport={"width": 390, "height": 844}, locale="es-PE")
    pg = ctx.new_page()
    abiertas, estado = [], []
    pg.route(re.compile(r"data/news/clusters\.json"), abiertas.append)
    pg.route(re.compile(r"data/news/feeds\.json"), estado.append)
    try:
        pg.goto(f"{base}?sitio={sitio}#/noticias?tab=peru")
        expect(pg.locator("#alert-map path.dep").first).to_be_visible()
        expect(pg.locator("#news-body")).to_contain_text("Cargando las noticias de los medios…")
        pg.evaluate("() => { document.documentElement.style.overflowAnchor = 'none'; document.body.style.overflowAnchor = 'none'; }")
        leo = pg.locator("#nd-h")
        pg.locator("section:has(> #nd-h) .fold-btn").evaluate_all("(all) => all.forEach((x) => x.click())")  # solo en la B va plegada
        pg.wait_for_timeout(200)
        leo.evaluate("el => scrollTo({ top: scrollY + el.getBoundingClientRect().top - 120, behavior: 'instant' })")
        pg.wait_for_timeout(300)
        antes = leo.bounding_box()["y"]
        assert abs(antes - 120) < 2
        abiertas.pop().continue_()
        expect(pg.locator("#news-body .kind-chip").first).to_be_attached()
        pg.wait_for_timeout(300)  # más que los 80 ms que ``sitio.js`` espera para recortar y plegar
        assert abs(leo.bounding_box()["y"] - antes) < 3, "lo que leía se movió"
        estado.pop().continue_()
        expect(pg.locator("#feeds-status th[scope='row']").first).to_be_attached()
    finally:
        ctx.close()


def test_leaving_and_returning_while_the_news_load_keeps_the_filters_in_the_address(site, browser):
    """La vista que se dejó seguía al llegar sus datos y ataba sus botones a las pestañas de la nueva, que ya no podía anotar."""
    base, root = site
    if _sin_avisos(root) or not (root / "data/news/clusters.json").exists():
        pytest.skip("la publicación no trae avisos o noticias")
    ctx = browser.new_context(viewport={"width": 1280, "height": 900}, locale="es-PE")
    pg = ctx.new_page()
    feed, mapa = [], []
    pg.route(re.compile(r"data/feed\.json"), feed.append)
    pg.route(re.compile(r"assets/peru-map\.json"), mapa.append)
    try:
        pg.goto(f"{base}#/noticias")
        expect(pg.locator("#news-body")).to_be_visible()
        pg.goto(f"{base}#/datos")
        expect(pg.locator("#news-body")).to_have_count(0)
        pg.goto(f"{base}#/noticias")
        expect(pg.locator("#news-body")).to_be_visible()
        with pg.expect_request(re.compile(r"assets/peru-map\.json")):
            for ruta in feed:
                ruta.continue_()
        pg.get_by_role("tab", name="Perú").click()
        pg.locator("#news-dep").select_option("20")
        expect(pg).to_have_url(re.compile("dep=20"))
    finally:
        ctx.close()


def test_the_press_shows_when_it_arrives_even_if_the_map_hangs(site, browser):
    """Quien eligió «Perú» mientras el mapa cargaba leía «Cargando las noticias…» hasta que se dejaba de esperar al mapa.
    Y cuando se deja de esperar, la lista ya pintada no se vuelve a pintar: quien estaba en un filtro lo perdía."""
    base, root = site
    if _sin_avisos(root) or not (root / "data/news/clusters.json").exists():
        pytest.skip("la publicación no trae avisos o noticias")
    ctx = browser.new_context(viewport={"width": 1280, "height": 900}, locale="es-PE")
    pg = ctx.new_page()
    abiertas = []
    pg.route(re.compile(r"data/news/clusters\.json"), abiertas.append)
    pg.route(re.compile(r"assets/peru-map\.json"), lambda ruta: None)
    try:
        with pg.expect_request(re.compile(r"assets/peru-map\.json")):  # desde aquí, las pestañas ya responden
            pg.goto(f"{base}#/noticias")
        cuerpo, espera = pg.locator("#news-body"), pg.locator("#alert-map")
        pg.get_by_role("tab", name="Perú").click()
        expect(cuerpo).to_contain_text("Cargando las noticias de los medios…")
        abiertas.pop().continue_()
        chip = cuerpo.locator(".kind-chip").first
        expect(chip).to_be_visible(timeout=2500)
        expect(espera).not_to_contain_text("Cargando el mapa de alertas…")
        chip.focus()
        expect(espera).to_have_text("Cargando el mapa de alertas…", timeout=6000)
        expect(chip).to_be_focused()
    finally:
        ctx.close()


@pytest.mark.parametrize("w, ancla", [(390, "none"), (390, "auto"), (1280, "none")])
def test_a_late_map_does_not_move_what_the_person_is_reading(site, browser, w, ancla):
    """El mapa aparecía encima de la lista que la persona ya leía y en un teléfono la bajaba más de dos pantallas. Sin la
    compensación del navegador (``overflow-anchor: none``), que no todos tienen, y con ella, para que no se sumen."""
    base, root = site
    if _sin_avisos(root):
        pytest.skip("la publicación no trae avisos")
    ctx = browser.new_context(viewport={"width": w, "height": 800}, locale="es-PE")
    pg = ctx.new_page()
    abiertas = []
    pg.route(re.compile(r"assets/peru-map\.json"), abiertas.append)
    try:
        pg.goto(f"{base}#/noticias")
        leo = pg.locator("#news-body .feed li").nth(2)
        expect(leo).to_be_visible(timeout=10000)
        leo.evaluate("el => scrollTo({ top: scrollY + el.getBoundingClientRect().top - 200, behavior: 'instant' })")
        pg.wait_for_timeout(300)
        antes = leo.bounding_box()["y"]
        assert abs(antes - 200) < 2 and pg.locator("#alert-map").bounding_box()["y"] < 0
        pg.evaluate("v => { document.documentElement.style.overflowAnchor = v; document.body.style.overflowAnchor = v; }", ancla)
        alto = pg.locator("#alert-map").bounding_box()["height"]
        abiertas.pop().continue_()
        expect(pg.locator("#alert-map path.dep").first).to_be_attached()
        pg.wait_for_timeout(400)
        assert pg.locator("#alert-map").bounding_box()["height"] > alto + 300
        assert abs(leo.bounding_box()["y"] - antes) < 3, "lo que leía se movió"
    finally:
        ctx.close()


def test_a_late_map_does_not_scroll_who_has_not_gone_down(site, browser):
    """Quien ve «Cargando el mapa…» ve aparecer el mapa en ese lugar: la página no se desplaza."""
    base, root = site
    if _sin_avisos(root):
        pytest.skip("la publicación no trae avisos")
    ctx = browser.new_context(viewport={"width": 390, "height": 800}, locale="es-PE")
    pg = ctx.new_page()
    abiertas = []
    pg.route(re.compile(r"assets/peru-map\.json"), abiertas.append)
    try:
        pg.goto(f"{base}#/noticias")
        espera = pg.locator("#alert-map", has_text="Cargando el mapa de alertas…")
        expect(espera).to_be_visible(timeout=10000)
        espera.evaluate("el => scrollTo({ top: scrollY + el.getBoundingClientRect().top - 300, behavior: 'instant' })")
        pg.wait_for_timeout(300)
        abiertas.pop().continue_()
        expect(pg.locator("#alert-map path.dep").first).to_be_visible()
        pg.wait_for_timeout(400)
        assert abs(pg.locator("#alert-map").bounding_box()["y"] - 300) < 3
    finally:
        ctx.close()


def _con_aviso_522(browser, root, **detalle):
    """Una página cuyo único aviso oficial es el N° 522 del SENAMHI, con sus zonas y vigente. ``detalle`` agrega partes al aviso."""
    feed = json.loads((root / "data" / "feed.json").read_text(encoding="utf-8"))
    aviso = json.loads((Path(__file__).parent / "fixtures/alertas-mapa/aviso-senamhi-522-2026-zonas.json").read_text(encoding="utf-8"))
    aviso["detail"].update(detalle)
    feed["groups"] = [{"id": "alertas", "label": "Avisos", "items": [aviso], "sources": [{"ok": True}]}, *[g for g in feed["groups"] if g["id"] != "alertas"]]
    ctx = browser.new_context(viewport={"width": 1280, "height": 900}, locale="es-PE")
    pg = ctx.new_page()
    pg.clock.set_fixed_time("2026-12-21T01:50:00Z")
    pg.route("**/data/feed.json*", lambda r: r.fulfill(status=200, content_type="application/json", body=json.dumps(feed)))
    return ctx, pg


@pytest.mark.parametrize("cuelga", [r"historico/mapa\.json", r"historico/historia\.json"])
def test_the_map_by_department_does_not_wait_for_the_districts(site, browser, cuelga):
    """Con el contorno de los distritos (o sus nombres) colgado, el mapa por departamento, que no los usa, no salía nunca."""
    base, root = site
    ctx, pg = _con_aviso_522(browser, root)
    abiertas = []
    pg.route(re.compile(cuelga), abiertas.append)
    try:
        pg.goto(f"{base}#/noticias?dep=20")
        expect(pg.locator(".amap-mapbox path.dep[data-dep='20']")).to_be_visible(timeout=10000)
        coming, distritos = pg.locator(".amap [role='status']", has_text="Cargando el contorno de los distritos…"), pg.locator(".amap-mapbox path.amap-area")
        zonas = pg.locator(".amap-side .amap-sel")
        mapa = "mapa" in cuelga
        expect(coming).to_have_count(1 if mapa else 0)
        # Mientras tanto abre la lista de departamentos, una guía y una provincia, y sigue con el teclado en la lista.
        lista, guia, provincia = pg.locator("details.amap-a11y"), pg.locator(".amap details.leer").first, pg.locator(".amap-zones details").first
        for d in (guia, provincia, lista):
            d.locator("summary").first.click()
        lista.locator("[data-dep='02']").focus()
        expect(distritos).to_have_count(0) if mapa else expect(distritos.first).to_be_visible()
        (expect(zonas).not_to_contain_text if mapa else expect(zonas).to_contain_text)("ubigeo 20")
        for r in abiertas:
            r.continue_()
        expect(distritos.first).to_be_visible()
        expect(coming).to_have_count(0)
        expect(zonas).not_to_contain_text("ubigeo 20")
        expect(pg.get_by_role("button", name="Reintentar")).to_have_count(0)
        pg.wait_for_timeout(300)
        for d in (guia, provincia, lista):
            expect(d).to_have_attribute("open", "")
        expect(pg.locator(".amap-zones details[open]")).to_have_count(1)
        expect(lista.locator("[data-dep='02']")).to_be_focused()
    finally:
        ctx.close()


def test_a_province_that_the_map_never_draws_is_not_missing(site, browser):
    """El boletín del COEN nombra provincias; si el aviso ya trae sus zonas, el mapa no las dibuja: sin ``mapa.json`` no falta nada."""
    base, root = site
    for zonas, falta in ({}, 0), ({"zones": []}, 1):
        ctx, pg = _con_aviso_522(browser, root, areas=[{"kind": "provincia", "code": "2001", "name": "Piura"}], **zonas)
        _Red(pg, "historico/mapa.json")
        try:
            pg.goto(f"{base}#/noticias")
            expect(pg.locator(".amap-mapbox path.dep[data-dep='20']")).to_be_visible()
            expect(pg.locator(".amap .notice-warn", has_text="No llegó el contorno")).to_have_count(falta)
        finally:
            ctx.close()


def test_the_summary_of_noticias_says_that_the_districts_did_not_arrive(site, browser):
    """Sin ``mapa.json``, el departamento elegido salía sin los distritos del aviso y no lo decía; y reintentar en un detalle
    no lo completaba. Con el aviso N° 522 del SENAMHI y sus zonas."""
    base, root = site
    ctx, pg = _con_aviso_522(browser, root)
    red = _Red(pg, "historico/mapa.json")
    try:
        pg.goto(f"{base}#/noticias")
        distritos, otra = pg.locator(".amap-mapbox path.amap-area"), pg.get_by_role("button", name="Reintentar")
        piura, aviso = pg.locator(".amap-mapbox path.dep[data-dep='20']"), pg.locator(".amap .notice-warn")
        expect(piura).to_be_visible()
        expect(aviso).to_have_count(0)  # el país entero no pinta distritos: no le falta nada
        # Ni a un departamento sin zonas del aviso (Arequipa), ni a Piura cuando el filtro esconde el aviso.
        pg.goto(f"{base}#/noticias?dep=04")
        expect(pg.locator(".amap-mapbox path.dep[data-dep='04']")).to_have_attribute("aria-pressed", "true")
        expect(aviso).to_have_count(0)
        pg.goto(f"{base}#/noticias?dep=20&nivel=0")
        expect(piura).to_have_attribute("aria-pressed", "true")
        expect(aviso).to_have_count(0)
        pg.goto(f"{base}#/noticias")
        expect(piura).to_be_visible()
        antes = len(red.pedidos)
        piura.click()
        expect(aviso).to_contain_text("No llegó el contorno de los distritos")
        expect(distritos).to_have_count(0)
        assert len(red.pedidos) == antes, "ya se sabía que no llegó: se dice sin pedirlo otra vez a escondidas"
        otra.click()
        expect(aviso).to_contain_text("El último intento tampoco funcionó")
        # Vuelve la red: al elegir de nuevo «Resumen» queda completo sin otro «Reintentar».
        red.corta.clear()
        pg.locator("[data-vista='cuencas']").click()
        expect(pg.locator(CON_VISTAS["noticias"][1])).to_be_visible()
        pg.locator("[data-vista='resumen']").click()
        expect(distritos.first).to_be_visible()
        expect(otra).to_have_count(0)
    finally:
        ctx.close()


def test_finished_alerts_are_not_missing_their_districts(site, browser):
    """Un aviso de quebradas ya terminado no pinta distritos: sin ``mapa.json`` no falta nada, y no se dice que falta."""
    base, root = site
    feed = json.loads((root / "data" / "feed.json").read_text(encoding="utf-8"))
    item = {"group": "alertas", "id": "a1", "kind": "pronostico", "source": "senamhi", "institution": "SENAMHI", "title": "Quebradas", "date": "2026-12-18T05:00:00Z",
            "url": "https://example.org/a1", "hazards": ["quebrada"], "geo": {"places": [{"code": "20", "level": "departamento", "name": "Piura"}]},
            "severity": {"rank": 2, "label": "Naranja"}, "valid": {"from": "2026-12-18T05:00:00Z", "until": "2026-12-21T04:59:00Z"},
            "detail": {"areas": [{"kind": "quebradas", "code": "200101", "name": "Piura", "n": 3, "rank": 2}]}}
    feed["groups"] = [{"id": "alertas", "label": "Avisos", "items": [item], "sources": [{"ok": True}]}, *[g for g in feed["groups"] if g["id"] != "alertas"]]
    for hora, dice in (("2026-12-19T12:00:00Z", 1), ("2026-12-22T12:00:00Z", 0)):
        ctx = browser.new_context(viewport={"width": 1280, "height": 900}, locale="es-PE")
        pg = ctx.new_page()
        pg.clock.set_fixed_time(hora)
        pg.route("**/data/feed.json*", lambda r: r.fulfill(status=200, content_type="application/json", body=json.dumps(feed)))
        _Red(pg, "historico/mapa.json")
        try:
            pg.goto(f"{base}#/noticias")
            expect(pg.locator(".amap-mapbox path.dep[data-dep='20']")).to_be_visible()
            expect(pg.locator(".amap .notice-warn", has_text="No llegó el contorno")).to_have_count(dice)
        finally:
            ctx.close()


def test_a_late_answer_applies_the_year_being_typed_and_keeps_what_was_open(site, browser):
    """Al llegar los datos de «Cuencas», el año a medio escribir quedaba en el campo y en la dirección pero no en el mapa ni en la
    cuenta; una guía abierta se cerraba, y el foco de un control sin nombre saltaba al botón de la vista."""
    base, _ = site
    ctx = browser.new_context(viewport={"width": 1280, "height": 900}, locale="es-PE")
    pg = ctx.new_page()
    abiertas = []
    pg.route(re.compile(r"assets/cuencas-mapa\.json|capas/manzanas-riesgo\.json"), abiertas.append)
    try:
        pg.goto(f"{base}#/memoria?desde=1990&vista=resumen")
        cuenta = pg.locator("text=/^[\\d.\\s]+ de [\\d.\\s]+ registros$/")
        expect(cuenta).to_be_visible()
        con_1990 = cuenta.inner_text()
        pg.goto(f"{base}#/memoria?vista=resumen")
        expect(cuenta).not_to_have_text(con_1990)
        with pg.expect_request(re.compile(r"cuencas-mapa\.json")):
            pg.locator("[data-vista='cuencas']").click()
        guia = pg.locator("details", has=pg.locator("summary", has_text="Cómo usar esta pestaña"))
        guia.locator("summary").first.click()
        expect(guia).to_have_attribute("open", "")
        desde = pg.locator("#hz-filters [name='desde']")
        desde.click()
        desde.press_sequentially("1990")
        abiertas.pop().continue_()
        expect(pg.locator(CON_VISTAS["memoria"][1])).to_be_visible()
        expect(desde).to_have_value("1990")
        expect(desde).to_be_focused()
        expect(cuenta).to_have_text(con_1990)
        expect(guia).to_have_attribute("open", "")
        # Un control sin nombre: una casilla de la leyenda de «Daños y pobreza».
        with pg.expect_request(re.compile(r"manzanas-riesgo\.json")):
            pg.locator("[data-vista='riesgo']").click()
        abiertas.pop().abort()
        with pg.expect_request(re.compile(r"manzanas-riesgo\.json")):
            pg.get_by_role("button", name="Reintentar").click()
        casilla = pg.locator("[data-celda='22']")
        casilla.focus()
        abiertas.pop().continue_()
        expect(pg.locator(".hz-mapbox .hz-mz")).to_have_count(1)
        expect(casilla).to_be_focused()
    finally:
        ctx.close()


@pytest.mark.parametrize("sitio", ["A", "B"])
def test_a_late_answer_keeps_open_every_kind_of_box(site, browser, sitio):
    """Las guías «Cómo leer esto» (se llaman todas igual), lo que se llena después del dibujo («Tabla por año»), una descripción
    larga de la tabla y, en la versión agrupada, la sección que la persona abrió."""
    base, _ = site
    ctx = browser.new_context(viewport={"width": 1280, "height": 900}, locale="es-PE")
    pg = ctx.new_page()
    abiertas = []
    pg.route(re.compile(r"assets/cuencas-mapa\.json"), abiertas.append)
    try:
        pg.goto(f"{base}?sitio={sitio}#/memoria?vista=resumen&area=20")
        with pg.expect_request(re.compile(r"cuencas-mapa\.json")):
            pg.locator("[data-vista='cuencas']").click()
        seccion = pg.locator("section:has(#hz-prev-h)")
        if sitio == "B":
            expect(seccion).to_have_class(re.compile("folded"))
            seccion.locator(".fold-btn").click()
            expect(seccion).not_to_have_class(re.compile("folded"))
        por_anio = pg.locator("#hz-prev details", has=pg.locator("summary", has_text="Tabla por año"))
        por_anio.locator("summary").first.click()
        guias = pg.locator("details.leer")
        expect(guias.nth(2)).to_be_attached()                        # se ponen un momento después del dibujo
        n = guias.count()
        assert n >= 3
        guias.nth(1).locator("summary").click()
        larga = pg.locator("#hz-tbl-body details").first
        pg.locator("#hz-tbl").scroll_into_view_if_needed()
        larga.locator("summary").click()
        texto = larga.locator("summary").inner_text()
        guias.nth(1).locator("summary").focus()
        clave = guias.nth(1).get_attribute("data-leer")
        abiertas.pop().continue_()
        expect(pg.locator(CON_VISTAS["memoria"][1])).to_be_visible()
        pg.wait_for_timeout(600)  # el repaso del sitio (guías y secciones plegadas) corre con una pausa
        expect(por_anio).to_have_attribute("open", "")
        assert guias.evaluate_all("els => els.filter((e) => e.open).map((e) => e.dataset.leer)") == [clave]
        expect(pg.locator(f"details[data-leer='{clave}'] > summary")).to_be_focused()
        # La tabla vuelve a dibujarse cuando está por verse (pide las coordenadas): la descripción sigue abierta.
        pg.locator("#hz-tbl").scroll_into_view_if_needed()
        pg.wait_for_timeout(400)
        expect(pg.locator("#hz-tbl-body details[open] summary", has_text=texto[:60]).first).to_be_visible()
        if sitio == "B":
            expect(seccion).to_have_class(re.compile("foldable"))
            expect(seccion).not_to_have_class(re.compile("folded"))
            expect(pg.locator("section:has(#hz-m-h)")).to_have_class(re.compile("folded"))
    finally:
        ctx.close()


@pytest.mark.parametrize("sitio, w, lee", [("A", 390, "#hz-past-h"), ("B", 1280, "#hz-prev-h")])  # la primera, debajo de lo que se llena al final
def test_in_the_memoria_a_late_map_does_not_move_what_the_person_is_reading(site, browser, sitio, w, lee):
    """La vista entera se redibuja, y el navegador no puede compensarlo: en un teléfono la persona quedaba dos pantallas más allá.
    Con la versión B, además, el foco pasaba del botón de la sección al de la vista."""
    base, _ = site
    ctx = browser.new_context(viewport={"width": w, "height": 800}, locale="es-PE")
    pg = ctx.new_page()
    abiertas = []
    pg.route(re.compile(r"assets/cuencas-mapa\.json"), abiertas.append)
    try:
        pg.goto(f"{base}?sitio={sitio}#/memoria?vista=resumen&area=20")
        with pg.expect_request(re.compile(r"cuencas-mapa\.json")):
            pg.locator("[data-vista='cuencas']").click()
        expect(pg.locator("#hz-prev summary", has_text="Tabla por año")).to_be_attached()
        titulo, plegar = pg.locator(lee), pg.locator("#hz-prev .fold-btn")
        if sitio == "B":
            plegar.focus()
            pg.keyboard.press("Enter")
            expect(plegar).to_have_text("Plegar la sección")
        titulo.evaluate("el => scrollTo({ top: scrollY + el.getBoundingClientRect().top - 200, behavior: 'instant' })")
        pg.wait_for_timeout(500)
        antes = titulo.bounding_box()["y"]
        assert abs(antes - 200) < 2
        abiertas.pop().continue_()
        expect(pg.locator(CON_VISTAS["memoria"][1])).to_be_attached()
        pg.wait_for_timeout(600)
        assert abs(titulo.bounding_box()["y"] - antes) < 3, "lo que leía se movió"
        if sitio == "B":
            expect(plegar).to_be_focused()
            expect(plegar).to_have_text("Plegar la sección")
    finally:
        ctx.close()


def test_a_redraw_restores_what_was_open_and_the_focus_before_the_page_is_painted(site, browser):
    """En el mismo paso, no un momento después: el lector de pantalla y la vista no pasan por la página cerrada."""
    base, _ = site
    ctx = browser.new_context(viewport={"width": 1280, "height": 900}, locale="es-PE")
    pg = ctx.new_page()
    try:
        pg.goto(f"{base}#/datos")
        assert pg.evaluate("""async (src) => {
          const { keepingPlace } = await import(src);
          const root = document.querySelector('#main').appendChild(document.createElement('div'));
          const paint = () => { root.innerHTML = '<details><summary>Uno</summary><button data-x="1">Ir</button></details><button data-vista="a">Vista</button>'; };
          paint();
          root.querySelector('details').open = true;
          root.querySelector('[data-x]').focus();
          keepingPlace(root, '[data-vista]', () => {}, paint);
          return [root.querySelector('details').open, document.activeElement.dataset.x];
        }""", f"{base}assets/js/lib/redibujo.js") == [True, "1"]
    finally:
        ctx.close()


def test_who_waits_for_the_map_of_the_memoria_sees_it_appear_in_its_place(site, browser):
    base, _ = site
    ctx = browser.new_context(viewport={"width": 390, "height": 800}, locale="es-PE")
    pg = ctx.new_page()
    abiertas = []
    pg.route(re.compile(r"assets/cuencas-mapa\.json"), abiertas.append)
    try:
        pg.goto(f"{base}#/memoria?vista=resumen")
        with pg.expect_request(re.compile(r"cuencas-mapa\.json")):
            pg.locator("[data-vista='cuencas']").click()
        titulo = pg.locator("#hz-map-h")
        titulo.evaluate("el => scrollTo({ top: scrollY + el.getBoundingClientRect().top - 90, behavior: 'instant' })")
        pg.wait_for_timeout(300)
        abiertas.pop().continue_()
        expect(pg.locator(CON_VISTAS["memoria"][1])).to_be_visible()
        pg.wait_for_timeout(400)
        assert abs(titulo.bounding_box()["y"] - 90) < 3
    finally:
        ctx.close()


def test_the_sections_that_the_tutorial_opens_are_folded_again_on_return(site, browser):
    """Siguen abiertas las que abrió la persona, no las que abrió el recorrido para mostrarlas."""
    base, _ = site
    ctx = browser.new_context(viewport={"width": 1280, "height": 900}, locale="es-PE")
    pg = ctx.new_page()
    abiertas = []
    pg.route(re.compile(r"historico/prevencion\.json"), abiertas.append)
    try:
        pg.goto(f"{base}?sitio=B#/memoria?vista=resumen")
        suya, del_tutorial = pg.locator("#hz-prev"), pg.locator("section:has(#hz-m-h)")
        expect(del_tutorial).to_have_class(re.compile("folded"))
        # Lo que llena esta sección tarda más que plegarla: el botón se borraba y quedaba plegada, sin forma de abrirla.
        expect(suya).to_have_class(re.compile("folded"))
        abiertas.pop().continue_()
        expect(suya.locator("summary", has_text="Tabla por año")).to_be_attached()
        suya.locator(".fold-btn").click()
        pg.evaluate("document.dispatchEvent(new CustomEvent('fold:reveal', { detail: document.querySelector('#hz-m-h') }))")
        expect(del_tutorial).not_to_have_class(re.compile("folded"))
        pg.goto(f"{base}?sitio=B#/noticias")
        expect(pg.locator("#news-body")).to_be_visible()
        pg.goto(f"{base}?sitio=B#/memoria?vista=resumen")
        expect(del_tutorial).to_have_class(re.compile("folded"))
        expect(suya).to_have_class(re.compile("foldable"))
        expect(suya).not_to_have_class(re.compile("folded"))
    finally:
        ctx.close()


def test_in_the_memoria_a_late_answer_does_not_take_what_the_person_is_doing(site, browser):
    """Al llegar (o fallar) los datos de «Cuencas», el foco saltaba al botón de la vista y se borraba lo escrito en el buscador."""
    base, _ = site
    ctx = browser.new_context(viewport={"width": 1280, "height": 900}, locale="es-PE")
    pg = ctx.new_page()
    abiertas = []
    pg.route(re.compile(r"assets/cuencas-mapa\.json"), abiertas.append)
    try:
        pg.goto(f"{base}#/memoria")
        with pg.expect_request(re.compile(r"cuencas-mapa\.json")):
            pg.locator("[data-vista='cuencas']").click()
        q = pg.locator("#hz-q")
        q.press_sequentially("Pai")
        abiertas.pop().abort()
        expect(pg.get_by_role("alert")).to_contain_text("No llegaron los datos")
        expect(q).to_be_focused()
        q.press_sequentially("ta")
        expect(q).to_have_value("Paita")
        # Elegir otra vez la vista que falló también la pide; y si llega con el foco en un filtro, ahí se queda.
        with pg.expect_request(re.compile(r"cuencas-mapa\.json")):
            pg.locator("[data-vista='cuencas']").click()
        pg.locator("#hz-filters [name='peligro']").focus()
        abiertas.pop().continue_()
        expect(pg.locator(CON_VISTAS["memoria"][1])).to_be_visible()
        expect(pg.locator("#hz-filters [name='peligro']")).to_be_focused()
    finally:
        ctx.close()


def test_the_poverty_view_neither_waits_for_the_rivers_nor_disappears_while_it_retries(site, browser):
    base, _ = site
    ctx = browser.new_context(viewport={"width": 1280, "height": 900}, locale="es-PE")
    pg = ctx.new_page()
    manzanas = []
    pg.route(re.compile(r"historico/finos\.json"), lambda r: None)  # los ríos nunca llegan
    pg.route(re.compile(r"capas/manzanas-riesgo\.json"), manzanas.append)
    try:
        pg.goto(f"{base}#/memoria?vista=cuencas")
        with pg.expect_request(re.compile(r"manzanas-riesgo\.json")):
            pg.locator("[data-vista='riesgo']").click()
        manzanas.pop().abort()
        celdas, aviso = pg.locator("[data-celda]"), pg.locator(".hz-mapbox .notice-warn")
        expect(aviso).to_contain_text("No llegaron las manzanas")
        expect(celdas).to_have_count(9)
        with pg.expect_request(re.compile(r"manzanas-riesgo\.json")):
            pg.get_by_role("button", name="Reintentar").click()
        pg.locator("#hz-filters [name='peligro']").select_option("agua")
        expect(pg).to_have_url(re.compile("peligro=agua"))
        expect(aviso).to_contain_text("Intentando de nuevo…")
        expect(celdas).to_have_count(9)
        manzanas.pop().continue_()
        expect(pg.locator(".hz-mapbox .hz-mz")).to_have_count(1)
        expect(aviso).to_have_count(0)
    finally:
        ctx.close()


def _lector(browser, vista):
    """Un navegador de otra persona: con su vista ya elegida en los dos mapas o, sin ``vista``, que llega por primera vez (el
    sorteo de ab.js queda fijo en una vista que no es «Resumen»)."""
    crudo = browser if vista else browser._b
    ctx = crudo.new_context(viewport={"width": 1280, "height": 900}, locale="es-PE")
    if vista:
        guarda = " ".join(f"localStorage.setItem('{k}', JSON.stringify({{v: '{vista}', chosen: true, at: '2000-01-01'}}));" for k, _ in CON_VISTAS.values())
        ctx.add_init_script(f"if (!sessionStorage.getItem('lector')) {{ sessionStorage.setItem('lector', 1); {guarda} }}")
    else:
        ctx.add_init_script("Math.random = () => 0.5;")
    return ctx, ctx.new_page()


def _puesta(pg, vista):
    expect(pg.locator(f"[data-vista='{vista}']")).to_have_attribute("aria-pressed", "true", timeout=15000)


@pytest.mark.parametrize("ruta", ["memoria", "noticias"])
@pytest.mark.parametrize("envia,recibe", [("resumen", "cuencas"), ("cuencas", "resumen"), ("resumen", None)])
def test_a_copied_link_opens_the_same_view_in_another_browser(site, browser, ruta, envia, recibe):
    """Quien copia la dirección comparte lo que ve. Con «Resumen» a la vista el enlace no lo decía, y quien lo abría veía su
    propia vista; en Noticias tampoco decía el detalle propio. La preferencia de quien lo recibe no cambia."""
    base, root = site
    if ruta == "noticias" and _sin_avisos(root):
        pytest.skip("la publicación no trae avisos")
    clave = CON_VISTAS[ruta][0]
    una, pg = _lector(browser, envia)
    otra, su = _lector(browser, recibe)
    try:
        pg.goto(f"{base}#/{ruta}")  # como desde el menú
        _puesta(pg, envia)
        copiado = pg.evaluate("location.href")
        su.goto(copiado)
        _puesta(su, envia)
        propia = _view(su, clave)
        assert propia["v"] != envia and propia["chosen"] is bool(recibe)
        su.goto(f"{base}#/{ruta}")
        _puesta(su, propia["v"])
        assert _view(su, clave)["v"] == propia["v"]
    finally:
        una.close()
        otra.close()


def _toca_pestana(pg, ruta):
    """Como una persona: la pestaña que no cabe en la fila (depende del ancho y de la letra) está dentro de «Más»."""
    enlace = pg.locator(f"#nav a[data-route='{ruta}']")
    if not enlace.is_visible():
        pg.locator("#nav .nav-more > .nav-gbtn").click()
    enlace.click()


def test_stating_the_view_keeps_the_rest_of_the_address_and_the_history(site, browser):
    """La vista se anota sin sumar un paso a «Atrás», sin tocar los demás filtros y sin que Noticias deje de anotar los suyos
    (la dirección tiene un solo dueño, E26)."""
    base, root = site
    ctx = browser.new_context(viewport={"width": 1280, "height": 900}, locale="es-PE")
    pg = ctx.new_page()
    try:
        go(pg, base, "costero")
        pasos = pg.evaluate("history.length")
        pg.evaluate("location.hash = '#/memoria'")
        expect(pg).to_have_url(re.compile(r"#/memoria\?vista=resumen$"), timeout=15000)
        assert pg.evaluate("history.length") == pasos + 1
        pg.go_back()
        expect(pg).to_have_url(re.compile("#/costero$"))
        if _sin_avisos(root):
            pytest.skip("la publicación no trae avisos")
        pg.evaluate("location.hash = '#/noticias?tab=mundo'")
        expect(pg).to_have_url(re.compile(r"#/noticias\?tab=mundo&vista=resumen$"), timeout=15000)
        expect(pg.locator("[data-tab='mundo']")).to_have_attribute("aria-selected", "true")
        pg.locator("[data-tab='peru']").click()
        expect(pg).to_have_url(re.compile(r"tab=peru&vista=resumen$"))
        # Una vista que no existe: se ve la propia, y el enlace dice esa.
        pg.goto(f"{base}#/noticias?vista=otra")
        _puesta(pg, "resumen")
        expect(pg).to_have_url(re.compile("vista=resumen$"))
        # Ir a un detalle y volver no deja un filtro en la dirección.
        pg.locator("[data-vista='cuencas']").click()
        _puesta(pg, "cuencas")
        pg.locator("[data-vista='resumen']").click()
        expect(pg).to_have_url(re.compile(r"#/noticias\?vista=resumen$"))
        # Tocar en el menú la pestaña en la que ya se está no suma pasos; con un filtro puesto, «Atrás» lo devuelve.
        pasos = pg.evaluate("history.length")
        for _ in range(3):
            _toca_pestana(pg, "noticias")
            _puesta(pg, "resumen")
            expect(pg).to_have_url(re.compile(r"#/noticias\?vista=resumen$"))
        assert pg.evaluate("history.length") == pasos
        pg.locator(".amap-filters [data-f='nivel'][data-v='3']").click()
        expect(pg).to_have_url(re.compile("nivel=3"))
        _toca_pestana(pg, "noticias")
        expect(pg).to_have_url(re.compile(r"#/noticias\?vista=resumen$"))
        pg.go_back()
        expect(pg).to_have_url(re.compile("nivel=3"))
    finally:
        ctx.close()


@pytest.mark.parametrize("ruta", ["memoria", "noticias"])
def test_back_returns_the_view_of_a_link_after_touching_the_same_tab(site, browser, ruta):
    """Tocar en el menú la pestaña en la que ya se está pasa a la vista propia: la que traía el enlace vuelve con «Atrás»."""
    base, root = site
    if ruta == "noticias" and _sin_avisos(root):
        pytest.skip("la publicación no trae avisos")
    ctx, pg = _lector(browser, "resumen")
    try:
        go(pg, base, "costero")
        pg.goto(f"{base}#/{ruta}?vista=cuencas")
        _puesta(pg, "cuencas")
        _toca_pestana(pg, ruta)
        _puesta(pg, "resumen")
        pg.go_back()
        expect(pg).to_have_url(re.compile(rf"#/{ruta}\?vista=cuencas$"))
        _puesta(pg, "cuencas")
    finally:
        ctx.close()


def test_a_link_without_the_view_still_means_what_it_meant(site, browser):
    """Los enlaces de antes y los que arma el sitio: en la Memoria, con filtros y sin vista abren «Resumen» (son de antes de las
    vistas); en Noticias abren la vista de quien los sigue. La dirección pasa a decir cuál fue."""
    base, root = site
    ctx, pg = _lector(browser, "cuencas")
    try:
        pg.goto(f"{base}#/memoria?area=20")
        _puesta(pg, "resumen")
        expect(pg).to_have_url(re.compile(r"area=20&vista=resumen$"))
        assert _view(pg, "enso-vista-memoria")["v"] == "cuencas"
        if _sin_avisos(root):
            pytest.skip("la publicación no trae avisos")
        pg.goto(f"{base}#/noticias?nivel=3")
        _puesta(pg, "cuencas")
        expect(pg).to_have_url(re.compile(r"nivel=3&vista=cuencas$"))
    finally:
        ctx.close()


def test_memory_records_table_follows_the_filter_and_downloads_it(site, browser, tmp_path):
    """Tabla de registros al final de la memoria: sigue el filtro del mapa, muestra 25 filas y agrega más sin cambiar
    de página, ordena con aria-sort, pide las fichas solo de los departamentos visibles y descarga el filtro con las
    columnas del equipo, con los mismos valores que eventos.csv."""
    import csv
    import io
    import zipfile

    base, root = site
    ctx = browser.new_context(viewport={"width": 1280, "height": 900}, locale="es-PE", accept_downloads=True)
    pg = ctx.new_page()
    errors, asked = [], []
    pg.on("pageerror", lambda e: errors.append(str(e)))
    pg.on("request", lambda r: asked.append(r.url.rsplit("/", 2)[-2:]))
    try:
        pg.goto(f"{base}#/memoria?vista=resumen&nivel=distrito&area=200101&peligro=agua")
        sec = pg.locator("#hz-tbl")
        expect(sec.locator(".section-head")).to_contain_text("Piura")
        # Las coordenadas se piden recién al acercarse a la tabla (la ficha del área ya pidió la de su departamento).
        pg.wait_for_load_state("networkidle")
        assert not any(a[1] == "coordenadas.json" for a in asked)
        sec.scroll_into_view_if_needed()
        expect(sec.locator("tbody tr")).to_have_count(25)
        expect(sec.locator("[aria-label=cargando]")).to_have_count(0)
        assert {a[1] for a in asked if a[0] == "detalle"} == {"20.json"}
        n = int(re.search(r"de (\d+) registros", sec.locator(".hz-tbl-foot").inner_text().replace(".", "")).group(1))
        sec.locator("[data-tbl-more]").first.click()
        expect(sec.locator("tbody tr")).to_have_count(min(n, 50))
        sec.locator("[data-sort='muertos']").click()
        expect(sec.locator("th[aria-sort]")).to_have_count(1)
        expect(sec.locator("th[aria-sort='descending']")).to_contain_text("Fallecidos")
        with pg.expect_download() as dl:
            sec.locator("[data-tbl-dl]").click()
        out = tmp_path / "filtro.csv"
        dl.value.save_as(out)
        assert dl.value.suggested_filename.startswith("memoria-desastres_piura-piura-piura_agua_")
        expect(pg.locator("#hz-tbl-st")).to_contain_text("Listo")
        rows = list(csv.DictReader(io.StringIO(out.read_text(encoding="utf-8-sig"))))
        assert len(rows) == n and list(rows[0])[:3] == ["Date", "DangerType", "Ubicacion"]
        with zipfile.ZipFile(root / "assets" / "historico" / "eventos.zip") as z:
            ref = {r["Id"]: r for r in csv.DictReader(io.TextIOWrapper(z.open("eventos.csv"), encoding="utf-8-sig"))}
        for r in rows:
            o = ref[r["Id"]]
            assert o["Ubigeo"] == "200101" and o["DangerType"] in {"Inundacion fluvial", "Inundacion pluvial", "Inundacion", "Desborde de rio"}
            assert {k: v for k, v in r.items() if k not in ("HectareasCultivo", "KmVias", "PerdidasUSD")} == {k: o[k] for k in r if k not in ("HectareasCultivo", "KmVias", "PerdidasUSD")}
        # Sin filtros no se arma nada en el navegador: el botón es el del ZIP.
        pg.goto(f"{base}#/memoria?vista=resumen")
        expect(pg.locator("#hz-tbl [data-tbl-dl]")).to_have_count(0)
        expect(pg.locator("#hz-tbl a[href$='eventos.zip']")).to_contain_text("todo el catálogo")
        assert not errors, errors
    finally:
        ctx.close()


# --- Mi zona: riesgo esperado, elegir por pasos, ubicación y preguntas frecuentes ---

def _zona(page, base, area=""):
    go(page, base, f"zona?area={area}" if area else "zona")
    expect(page.locator("#zn-dep option")).not_to_have_count(0, timeout=20000)


def test_zona_shows_both_hazards_side_by_side_with_the_scenario_date_and_source(site, page):
    base, root = site
    S = json.loads((root / "assets/capas/escenario-distritos.json").read_text(encoding="utf-8"))
    levels = S["levels"]
    # Un distrito bajo en un peligro y muy alto en el otro: los dos a la vista, y el más alto nombrado.
    area = next(c for c, (mm, inu) in sorted(S["districts"].items()) if mm and inu and mm[0] == 3 and inu[0] == 0)
    mm, inu = S["districts"][area]
    _zona(page, base, area)
    card = page.locator("section[aria-labelledby='zn-rie']")
    expect(card.locator("#zn-rie")).to_contain_text(re.compile(r"Riesgo esperado por lluvias: \w+ .*\d{4}"))
    cards = card.locator(".zn-haz-c")
    expect(cards).to_have_count(2)
    for c in cards.all():
        expect(c).to_be_visible()  # nunca detrás de una pestaña
    expect(card.locator("[data-hazard='mm'] .lvl")).to_have_text(levels[mm[0]])
    expect(card.locator("[data-hazard='inu'] .lvl")).to_have_text(levels[inu[0]])
    expect(card.locator("#zn-rie-sum")).to_contain_text("Muy Alto")
    expect(card.locator("#zn-rie-sum")).to_contain_text("inundaciones")
    expect(card.locator("#zn-rie-sum")).to_contain_text("mire los dos")
    shown = int(re.sub(r"\D", "", card.locator("[data-hazard='inu'] dd").first.inner_text()) or 0)
    assert shown == inu[1], "las personas son las de la tabla del CENEPRED, sin cambios"
    src = card.locator("#zn-rie-src")
    expect(src).to_contain_text("elaborado en")
    expect(src.locator("a[href='https://sigrid.cenepred.gob.pe/sigridv3/escenarios']")).to_have_count(1)
    expect(card).to_contain_text("áreas de mayor susceptibilidad")
    expect(card.locator("a[href='https://www.gob.pe/indeci']")).to_have_count(1)
    # Un departamento: distritos por nivel, un peligro por columna, y la suma es la de la tabla.
    dep = area[:2]
    n = sum(1 for c in S["districts"] if c.startswith(dep))
    _zona(page, base, dep)
    rows = page.locator("table.zn-scen tbody tr")
    expect(rows).to_have_count(4)
    for col in (2, 3):
        total = sum(int(re.sub(r"\D", "", x) or 0) for x in page.locator(f"table.zn-scen tbody td:nth-child({col})").all_inner_texts())
        assert total == n
    expect(page.locator("#zn-rie-sum")).to_contain_text(f"de {n} distritos")
    assert not page.errors, page.errors


def test_zona_adds_the_block_detail_only_where_cenepred_evaluated_blocks(site, page):
    base, root = site
    K = json.loads((root / "assets/capas/manzanas-riesgo.json").read_text(encoding="utf-8"))
    area = K["blocks"][0][2]
    n = sum(1 for b in K["blocks"] if b[2] == area)
    _zona(page, base, area)
    card = page.locator("section[aria-labelledby='zn-rie']")
    expect(card.locator("#zn-mz")).to_be_visible()
    expect(card.locator("table.zn-blocks tbody tr")).to_have_count(4)
    shown = sum(int(re.sub(r"\D", "", t) or 0) for t in card.locator("table.zn-blocks tbody td:nth-child(2)").all_inner_texts())
    assert shown == n, "la tabla cuenta las manzanas del distrito en la capa"
    expect(card).to_contain_text("censo 2017")
    expect(card).to_contain_text("no está libre de riesgo")
    # Un distrito sin manzanas evaluadas tiene el escenario, sin el detalle por manzana.
    _zona(page, base, "150110")
    expect(page.locator(".zn-haz-c")).to_have_count(2)
    expect(page.locator("#zn-mz")).to_have_count(0)
    assert not page.errors, page.errors


def test_zona_says_so_when_the_scenario_cannot_be_loaded(site, page):
    base, _ = site
    page.route("**/data/escenario-distritos.json*", lambda r: r.fulfill(status=503, body="x"))
    page.route("**/assets/capas/escenario-distritos.json", lambda r: r.fulfill(status=503, body="x"))
    go(page, base, "zona?area=150110")
    expect(page.locator("#zn-rie-none")).to_contain_text("No se pudo cargar el escenario", timeout=20000)
    expect(page.locator("#zn-hoy")).to_be_visible()  # el resto de la página sigue
    expect(page.locator("a[href='https://www.gob.pe/indeci']").first).to_be_visible()


def test_zona_uses_the_scenario_of_the_daily_update_and_says_when_it_was_read(site, page):
    """Primero el escenario que publica la actualización diaria (data/), con su fecha de lectura y el siguiente ya
    publicado; el panel de vigencia de la página tiene su fila."""
    base, root = site
    S = json.loads((root / "assets/capas/escenario-distritos.json").read_text(encoding="utf-8"))
    daily = {**S, "scenario": {"id": "777", "from": "2027-02", "until": "2027-04", "prepared": "2027-01"},
             "retrievedAt": "2027-01-20T04:40:00+00:00", "channel": "direct", "carried": False,
             "archive": "archive/sources/cenepred-escenario/0123456789ab.zip",
             "listed": {"next": {"id": "778", "from": "2027-03", "until": "2027-05", "prepared": "2027-02"}}}
    # Del mismo publicationId que el resto: el sitio no muestra archivos de otra publicación.
    daily["publicationId"] = json.loads((root / "data/dashboard.json").read_text(encoding="utf-8"))["publicationId"]
    page.route("**/data/escenario-distritos.json*", lambda r: r.fulfill(status=200, content_type="application/json",
                                                                         body=json.dumps(daily)))
    go(page, base, "zona?area=150110")
    card = page.locator("section[aria-labelledby='zn-rie']")
    expect(card.locator("#zn-rie")).to_contain_text("febrero a abril de 2027", timeout=20000)
    src = card.locator("#zn-rie-src")
    expect(src).to_contain_text("elaborado en enero de 2027")
    expect(src).to_contain_text("consulta el SIGRID cada día")
    expect(src).to_contain_text("marzo a mayo de 2027")
    expect(src.locator("a[href$='/data/archive/sources/cenepred-escenario/0123456789ab.zip']")).to_have_count(1)
    panel = page.locator("details.fresh-panel")
    expect(panel).to_have_count(1)
    expect(panel.locator("tr[data-fresh='escenario']")).to_have_count(1)
    expect(panel.locator("tr[data-fresh='alerts']")).to_have_count(1)
    assert not page.errors, page.errors


def test_zona_falls_back_to_the_copy_bundled_with_the_site(site, page):
    base, _ = site
    page.route("**/data/escenario-distritos.json*", lambda r: r.fulfill(status=404, body="no"))
    go(page, base, "zona?area=150110")
    expect(page.locator(".zn-haz-c")).to_have_count(2, timeout=20000)
    expect(page.locator("#zn-rie-src")).to_contain_text("copia incluida en el sitio")


def test_zona_step_by_step_lists_follow_and_set_the_place(site, page):
    base, _ = site
    _zona(page, base)
    expect(page.locator("#zn-prov")).to_be_disabled()
    page.select_option("#zn-dep", "20")
    expect(page).to_have_url(re.compile(r"area=20$"))
    expect(page.locator("#zn-prov")).to_be_enabled(timeout=20000)
    expect(page.locator("#zn-dep")).to_have_value("20")
    page.select_option("#zn-prov", "2001")
    expect(page).to_have_url(re.compile(r"area=2001$"))
    expect(page.locator("#zn-dist")).to_be_enabled(timeout=20000)
    page.select_option("#zn-dist", "200101")
    expect(page).to_have_url(re.compile(r"area=200101$"))
    expect(page.locator("#zn-dist")).to_have_value("200101", timeout=20000)
    expect(page.locator("#zn-q")).to_have_value(re.compile(r"^Piura · "))
    # Volver un nivel: «Toda la provincia».
    page.select_option("#zn-dist", "")
    expect(page).to_have_url(re.compile(r"area=2001$"))
    # «Elija…» quita el lugar de la página y de la ruta, y el mismo departamento se puede volver a elegir.
    page.select_option("#zn-dep", "")
    expect(page).to_have_url(re.compile(r"#/zona$"))
    expect(page.locator("#zn-root")).to_be_empty(timeout=20000)
    expect(page.locator("#zn-prov")).to_be_disabled()
    expect(page.locator("#zn-q")).to_have_value("")
    page.select_option("#zn-dep", "20")
    expect(page).to_have_url(re.compile(r"area=20$"))
    expect(page.locator("#zn-prov")).to_be_enabled(timeout=20000)
    # Un enlace directo deja las tres listas en su lugar.
    _zona(page, base, "150110")
    expect(page.locator("#zn-dep")).to_have_value("15")
    expect(page.locator("#zn-prov")).to_have_value("1501")
    expect(page.locator("#zn-dist")).to_have_value("150110")
    assert not page.errors, page.errors


@pytest.mark.parametrize("case", ["piura", "fuera", "negado"])
def test_zona_use_my_location_offers_nearby_districts_without_sending_the_position(site, browser, case):
    base, _ = site
    geo = {"piura": {"latitude": -5.1945, "longitude": -80.6328}, "fuera": {"latitude": 40.4168, "longitude": -3.7038}}.get(case)
    ctx = browser.new_context(viewport={"width": 390, "height": 844}, locale="es-PE", geolocation=geo,
                              permissions=["geolocation"] if geo else [])
    pg = ctx.new_page()
    errors, sent = [], []
    pg.on("pageerror", lambda e: errors.append(str(e)))
    pg.on("request", lambda r: sent.append(r.url))
    try:
        _zona(pg, base)
        btn = pg.get_by_role("button", name="Usar mi ubicación")
        expect(btn).to_be_visible()
        before = len(sent)
        btn.click()
        if case == "piura":
            links = pg.locator("#zn-near a.btn")
            expect(links).to_have_count(3, timeout=20000)
            expect(links.first).to_contain_text("Piura")
            assert not [u for u in sent[before:] if "5.19" in u or "80.63" in u], "la posición no viaja en ningún pedido"
            assert all(u.startswith(base) for u in sent[before:]), sent[before:]
            links.first.click()
            expect(pg).to_have_url(re.compile(r"area=2001\d\d$"))
            expect(pg.locator("section[aria-labelledby='zn-rie']")).to_be_visible(timeout=20000)
        elif case == "fuera":
            expect(pg.locator("#zn-msg")).to_contain_text("no parece estar en el Perú", timeout=20000)
            expect(pg.locator("#zn-near a")).to_have_count(0)
        else:
            expect(pg.locator("#zn-msg")).to_contain_text(re.compile("permiso|no pudo|tardó"), timeout=25000)
            expect(btn).to_be_enabled()
        overflow = pg.evaluate("document.documentElement.scrollWidth - document.documentElement.clientWidth")
        assert overflow <= 1, f"desbordamiento horizontal de {overflow}px"
        assert not errors, errors
    finally:
        ctx.close()


@pytest.mark.parametrize("vp", list(VIEWPORTS))
def test_zona_fits_every_screen_and_answers_its_own_questions(site, browser, vp):
    base, _ = site
    w, h = VIEWPORTS[vp]
    ctx = browser.new_context(viewport={"width": w, "height": h}, locale="es-PE")
    pg = ctx.new_page()
    errors = []
    pg.on("pageerror", lambda e: errors.append(str(e)))
    try:
        for area in ("", "200101", "150110", "24"):
            _zona(pg, base, area)
            overflow = pg.evaluate("document.documentElement.scrollWidth - document.documentElement.clientWidth")
            assert overflow <= 1, f"desbordamiento horizontal de {overflow}px en zona?area={area} a {w}px"
        faq = pg.locator(".zn-faq details")
        assert faq.count() >= 6
        faq.first.locator("summary").click()
        expect(faq.first.locator("p")).to_contain_text("no emite alertas")
        assert not errors, errors
    finally:
        ctx.close()


# --- Boletín de eventos El Niño -----------------------------------------------------------------------------------
# El sitio de las pruebas sale de las fuentes capturadas, sin avisos vigentes: el boletín con contenido es el de la
# publicación real del 10 de noviembre de 2026 (tests/fixtures/boletin), con el corte movido a ahora para que no se
# vea viejo y con el publicationId del sitio para que no se tome por otra publicación.

BOL_FIX = Path(__file__).parent / "fixtures" / "boletin"


def _boletin_doc(root):
    from datetime import timezone

    from enso import boletin as B

    rd = lambda n: json.loads((BOL_FIX / n).read_text(encoding="utf-8"))  # noqa: E731
    off = rd("oficial-2026-11-10.json")
    doc = B.build(rd("feed-alertas-2026-11-10.json"), off["official"], rd("escenario-distritos-2026-11-10.json"),
                  datetime(2026, 11, 10, 15, 31, 50, tzinfo=timezone.utc), None, off["freshness"])
    doc["publicationId"] = json.loads((root / "data" / "dashboard.json").read_text(encoding="utf-8"))["publicationId"]
    now = datetime.now(timezone.utc)
    # Los cambios de nivel que siguen al corte se corren con él: si no, la página mostraría el último, ya sin avisos.
    for m in doc["moments"]:
        m["at"] = (datetime.fromisoformat(m["at"]) - datetime.fromisoformat(doc["cutoff"]) + now).isoformat()
    doc["cutoff"] = doc["generatedAt"] = now.isoformat()
    return doc


@pytest.fixture(scope="module")
def bol(site):
    return _boletin_doc(site[1])


def _bol_page(browser, site, doc, *, variant="mapa", wide=False, site_version=None, **ctx_kw):
    base, _ = site
    ctx = browser.new_context(**{"viewport": {"width": 1280, "height": 900}, "locale": "es-PE", **ctx_kw})
    if wide:  # las letras del runner de la corrida diaria (DejaVu Sans) son más anchas que las de aquí
        ctx.add_init_script(f"addEventListener('DOMContentLoaded', () => document.head.append(Object.assign("
                            f"document.createElement('style'), {{textContent: {json.dumps(WIDE_TEXT)}}})));")
    ctx.add_init_script("if (!localStorage.getItem('enso-vista-boletin')) localStorage.setItem('enso-vista-boletin', JSON.stringify({v: '%s', chosen: true, at: '2000-01-01'}));" % variant)
    pg = ctx.new_page()
    pg.errors = []
    pg.on("pageerror", lambda e: pg.errors.append(str(e)))
    pg.on("console", lambda m: pg.errors.append(m.text) if m.type == "error" else None)
    body = json.dumps(doc, ensure_ascii=False)
    pg.route("**/data/boletin.json*", lambda r: r.fulfill(status=200, content_type="application/json", body=body))
    go(pg, base, "boletin" + (f"?sitio={site_version}" if site_version else ""))
    expect(pg.locator("#bol-sheet")).to_be_visible(timeout=15000)
    return ctx, pg


def test_boletin_shows_the_published_counts_order_and_sources(site, browser, bol):
    ctx, pg = _bol_page(browser, site, bol)
    c = bol["counts"]
    for cls, k in (("r3", "rojo"), ("r2", "naranja"), ("ok", "verde")):
        expect(pg.locator(f".bol-count.bc-{cls} strong")).to_have_text(str(c[k]))
    expect(pg.locator("#bol-h")).to_contain_text(f"N° {bol['edition']}")
    rows = pg.locator(".bol-row")
    expect(rows).to_have_count(10)
    assert [r.get_attribute("data-dep") for r in rows.all()] == [s["code"] for s in bol["segments"][:10]]
    # La fuente de cada fila abre sus avisos con enlace a la institución.
    first = pg.locator(".bol-row").first.locator("details.bol-evs")
    if first.count():
        first.locator("summary").click()
        expect(first.locator("a[href^='http']").first).to_be_visible()
    # Probabilidades: solo si el ENFEN las publicó, y con la página del informe.
    if bol["enso"].get("probabilities"):
        expect(pg.locator(".bol-what")).to_contain_text("ENFEN")
    # Los 25 y de vuelta.
    pg.locator("#bol-all").click()
    expect(pg.locator(".bol-row")).to_have_count(25)
    pg.locator("#bol-all").click()
    expect(pg.locator(".bol-row")).to_have_count(10)
    assert not pg.errors, pg.errors
    ctx.close()


def test_the_bulletin_left_open_past_midnight_changes_by_itself(site, browser):
    """Los avisos reales del 24 de diciembre, con la pestaña abierta desde las 23:55: a las 00:00 Cajamarca pasa de rojo a
    naranja y quedan tres en rojo, sin recargar, en los contadores, el mapa, el departamento elegido y el texto para
    compartir. Con la imagen del corte no se comparte ese texto: su mapa todavía tiene cinco en rojo."""
    from datetime import timezone
    from urllib.parse import unquote

    from enso import boletin as B

    items = json.loads((Path(__file__).parent / "fixtures" / "alertas-mapa" / "avisos-rojos-2026-12-24.json").read_text(encoding="utf-8"))
    off = json.loads((BOL_FIX / "oficial-2026-11-10.json").read_text(encoding="utf-8"))
    esc = json.loads((BOL_FIX / "escenario-distritos-2026-11-10.json").read_text(encoding="utf-8"))
    doc = B.build({"groups": [{"id": "alertas", "items": items}]}, off["official"], esc,
                  datetime(2026, 12, 25, 3, 29, 16, tzinfo=timezone.utc), None, off["freshness"])
    doc["publicationId"] = json.loads((site[1] / "data" / "dashboard.json").read_text(encoding="utf-8"))["publicationId"]
    ctx = browser.new_context(viewport={"width": 1280, "height": 900}, locale="es-PE")
    ctx.add_init_script("localStorage.setItem('enso-vista-boletin', JSON.stringify({v: 'mapa', chosen: true, at: '2000-01-01'}));"
                        "navigator.canShare = () => true; navigator.share = (d) => { window.__shared = {files: (d.files || []).length, text: d.text}; return Promise.resolve(); };")
    body = json.dumps(doc, ensure_ascii=False)
    ctx.route("**/data/boletin.json*", lambda r: r.fulfill(status=200, content_type="application/json", body=body))
    ctx.route("**/data/boletin.png*", lambda r: r.fulfill(status=200, content_type="image/png", body=b"png"))
    pg = ctx.new_page()
    errors = _errors(pg)
    try:
        pg.clock.install(time="2026-12-25T04:55:00Z")
        go(pg, site[0], "boletin?dep=06")
        red, cajamarca = pg.locator(".bol-count.bc-r3 strong"), pg.locator(".bol-svg [data-dep='06']")
        shared = lambda: unquote(pg.locator("#bol-wa").get_attribute("href"))  # noqa: E731
        expect(red).to_have_text("5", timeout=15000)
        expect(cajamarca).to_have_attribute("aria-label", re.compile("^Cajamarca: Rojo"))
        expect(pg.locator("#bol-dep .bol-depcard")).to_contain_text("Rojo")
        assert "Departamentos: 5 en rojo" in shared() and pg.locator(".bol-moment").count() == 0
        pg.clock.fast_forward("00:06:00")
        expect(red).to_have_text("3")
        expect(cajamarca).to_have_attribute("aria-label", re.compile("^Cajamarca: Naranja"))
        expect(pg.locator("#bol-dep .bol-depcard")).to_contain_text("Naranja")
        expect(pg.locator(".bol-moment")).to_contain_text("vie 25 dic")
        assert "Niveles desde el vie 25 dic, 00:00" in shared() and "Departamentos: 3 en rojo" in shared()
        pg.locator("#bol-share").click()
        sent = pg.evaluate("window.__shared")
        assert sent["files"] == 0 and "3 en rojo" in sent["text"]
        # Con «en rojo» elegido, la tabla trae los tres de hoy y no los cinco del corte.
        red.click()
        expect(pg.locator(".bol-tbl-ctl")).to_contain_text("Quitar el filtro")
        assert not errors, errors
    finally:
        ctx.close()


def _with_correction(bol):
    """El boletín con la corrección de un aviso rojo, en los dos primeros departamentos que tienen avisos."""
    from enso import correcciones as C

    sent = "2026-12-24T21:14:00+00:00"
    place = {"decia": "rojo", "dice": "amarillo", "edicion": 86, "fecha": sent, "enviado": sent, "importante": True}
    row = {"id": "2026-12-25-aviso-x", "clave": "x", "aviso": "aviso de lluvias <b>fuertes</b>", "institucion": "SENAMHI", "motivo": "lectura", "parcial": True,
           "lugares": {s["code"]: place for s in [s for s in bol["segments"] if s["rank"] >= 0][:2]}, "hasta": sent,
           "enlace": "https://www.senamhi.gob.pe/?p=aviso-meteorologico", "revisado": "2026-12-25T03:00+00:00"}
    assert C.problems(row) == []
    doc = {**copy.deepcopy(bol), "corrections": []}
    return {**doc, **C.Fixes([row], bol["events"], bol["segments"], datetime(2026, 12, 25, 4, tzinfo=timezone.utc), doc).doc()}


@pytest.mark.parametrize("variant", ["mapa", "mosaico", "ficha"])
def test_boletin_shows_the_correction_of_an_alert_already_mailed(site, browser, bol, variant):
    """Quien vio el aviso equivocado en el sitio, o lo recibió por correo, lee la corrección en la pestaña. En papel, el título."""
    doc = {**_with_correction(bol), "changes": [{"rule": "aviso-nuevo", "tier": "inmediata", "deps": [], "text": f"Cambio {i}."} for i in range(5)]}
    mail = doc["corrections"][0]
    ctx, pg = _bol_page(browser, site, doc, variant=variant)
    box = pg.locator("#bol-sheet [role=note]", has_text=mail["subject"])
    expect(box).to_have_count(1)
    # Cada parte en su párrafo, con título, y lo que rige ahora antes que el error. Escapado: «<b>» se lee, no se interpreta.
    expect(box.locator("h3")).to_have_text(mail["subject"])
    assert box.locator("li").all_inner_texts() == [x["text"] for x in [*mail["inForce"], *mail["rows"]]] and len(mail["rows"]) == 2
    assert box.locator(".no-print p").all_inner_texts() == ["Avisos oficiales que rigen o se esperan ahí:", "Qué dijimos y qué decía el aviso:", *mail["paragraphs"], mail["linkText"]]
    expect(box.locator("a")).to_have_attribute("href", mail["url"])
    # «Y 2 más, en la pestaña Boletín del sitio» es para el papel, que muestra tres cambios: aquí están los cinco.
    assert pg.locator("#bol-sheet .print-only").count() == 2 and not any(p.is_visible() for p in pg.locator("#bol-sheet .print-only").all())
    pg.emulate_media(media="print")
    expect(box.locator("h3")).to_be_visible()
    expect(box.locator("li").first).to_be_hidden()
    expect(box.locator(".print-only")).to_be_visible()
    assert not pg.errors, pg.errors
    ctx.close()
    ctx, pg = _bol_page(browser, site, {**doc, "corrections": []}, variant=variant)
    expect(pg.locator("#bol-sheet")).not_to_contain_text("Corrección")
    ctx.close()


@pytest.mark.parametrize("variant", ["mapa", "mosaico"])
def test_boletin_map_selects_a_department_and_switches_form(site, browser, bol, variant):
    ctx, pg = _bol_page(browser, site, bol, variant=variant)
    sel = ".bol-svg [data-dep='20']" if variant == "mapa" else ".bol-tiles [data-dep='20']"
    expect(pg.locator(f"[data-variant='{variant}']")).to_have_attribute("aria-pressed", "true")
    pg.locator(sel).click()
    card = pg.locator("#bol-dep .bol-depcard")
    expect(card).to_contain_text("Piura")
    expect(pg.locator(".bol-row.on")).to_have_attribute("data-dep", "20") if pg.locator(".bol-row[data-dep='20']").count() else None
    card.locator("[data-close]").click()
    expect(pg.locator("#bol-dep .bol-depcard")).to_have_count(0)
    other = "mosaico" if variant == "mapa" else "mapa"
    pg.locator(f"[data-variant='{other}']").click()
    expect(pg.locator(f"[data-variant='{other}']")).to_have_attribute("aria-pressed", "true")
    expect(pg.locator(".bol-tiles" if other == "mosaico" else ".bol-svg")).to_be_visible()
    # Elegida a mano: se recuerda al volver.
    pg.reload()
    expect(pg.locator(f"[data-variant='{other}']")).to_have_attribute("aria-pressed", "true", timeout=15000)
    assert not pg.errors, pg.errors
    ctx.close()


def test_boletin_actions_share_copy_mail_and_print_one_page(site, browser, bol):
    ctx, pg = _bol_page(browser, site, bol, permissions=["clipboard-read", "clipboard-write"])
    href = pg.locator("#bol-wa").get_attribute("href")
    assert href.startswith("https://wa.me/?text=") and "Bolet" in __import__("urllib.parse").parse.unquote(href)
    assert pg.locator("#bol-mail").get_attribute("href") == "data/boletin-correo.html"
    for a in pg.locator(".bol-actions a[href$='.csv']").all():
        assert pg.request.get(site[0] + a.get_attribute("href")).ok
    pg.locator("#bol-copy").click()
    expect(pg.locator("#bol-st")).to_contain_text("copiado")
    assert pg.evaluate("navigator.clipboard.readText()") == bol["whatsapp"]
    pg.evaluate("window.print = () => { window.__printed = true; }")
    pg.locator("#bol-print").click()
    assert pg.evaluate("window.__printed") is True
    # La hoja impresa del top 10 entra en una A4.
    pdf = pg.pdf(format="A4", print_background=True)
    assert len(re.findall(rb"/Type\s*/Page[^s]", pdf)) == 1
    assert not pg.errors, pg.errors
    ctx.close()


@pytest.mark.parametrize("w", [320, 390])
@pytest.mark.parametrize("scheme", ["light", "dark"])
def test_boletin_fits_phones_in_both_themes(site, browser, bol, w, scheme):
    ctx, pg = _bol_page(browser, site, bol, viewport={"width": w, "height": 800}, color_scheme=scheme)
    pg.locator("#bol-all").click()
    expect(pg.locator(".bol-row")).to_have_count(25)
    over = pg.evaluate("document.documentElement.scrollWidth - document.documentElement.clientWidth")
    assert over <= 0, f"{over}px de scroll horizontal a {w}px"
    wide = pg.evaluate("""() => [...document.querySelectorAll('#bol-sheet *')].filter(e => e.getBoundingClientRect().right > innerWidth + 1).map(e => e.className || e.tagName).slice(0, 5)""")
    assert not wide, wide
    pg.locator(".bol-tiles [data-dep], .bol-svg [data-dep]").first.click()
    expect(pg.locator("#bol-dep .bol-depcard")).to_be_visible()
    assert not pg.errors, pg.errors
    ctx.close()


@pytest.mark.parametrize("site_version", ["A", "B"])
@pytest.mark.parametrize("variant", ["mapa", "mosaico", "ficha"])
def test_boletin_each_form_prints_on_one_a4_page(site, browser, bol, variant, site_version):
    # Con una corrección y más cambios de los que se imprimen, cada uno con la frase más larga que puede salir.
    long = ("Nuevo aviso rojo del SENAMHI, difundido por el INDECI: lluvias intensas y activación de quebradas en Cajamarca, La Libertad, Lambayeque y otros, "
            "hasta jue 24 dic, 23:59; en Huancavelica, Madre de Dios, San Martín y otros, desde vie 25 dic, 00:00; en Áncash, Lima, Ica y otros, desde sáb 26 "
            "dic, 00:00; y en otros 9 (suben a rojo: Cajamarca, Huancavelica, La Libertad, Lambayeque, Madre de Dios, San Martín y otros).")
    bol = {**_with_correction(bol), "changes": [{"rule": "aviso-nuevo", "tier": "inmediata", "deps": [], "text": long}] * 4}
    ctx, pg = _bol_page(browser, site, bol, variant=variant, wide=True, site_version=site_version)
    try:
        expect(pg.locator("html")).to_have_attribute("data-sitio", site_version)
        expect(pg.locator("#bol-sheet")).to_have_attribute("data-form", variant)
        if variant in ("mosaico", "ficha"):
            expect(pg.locator("#bol-sheet .bol-tile")).to_have_count(25)
        pdf = pg.pdf(format="A4", print_background=True)
        pages = len(re.findall(rb"/Type\s*/Page[^s]", pdf))
        if pages != 1:
            out = Path("test-results")
            out.mkdir(exist_ok=True)
            (out / f"boletin-{site_version}-{variant}.pdf").write_bytes(pdf)
        assert pages == 1, f"{site_version}/{variant}: {pages} hojas, se esperaba una"
        assert not pg.errors, pg.errors
    finally:
        ctx.close()


def test_the_printed_sheet_says_which_departments_did_not_fit(site, browser, bol):
    """Con 19 departamentos en rojo caben diez. La pantalla lo decía junto a un botón; en papel se ocultaba todo y la hoja
    se leía como si los rojos fueran diez."""
    red = [s["name"] for s in bol["segments"] if s["rank"] == 3]
    assert len(red) == 19
    ctx, pg = _bol_page(browser, site, bol)
    try:
        note = pg.locator("#bol-sheet .bol-tie")
        expect(note).to_contain_text("Hay 19 departamentos en rojo: aquí van 10")
        assert red[-1] not in note.inner_text()  # en pantalla está el botón
        pg.emulate_media(media="print")
        paper = note.inner_text()
        assert note.is_visible() and "Ver los" not in paper
        assert [n for n in red if n in paper] == red[10:]
    finally:
        ctx.close()


def test_the_printed_impact_sheet_says_when_a_period_has_no_alerts(site, browser, bol):
    """El plazo salía con su título y nada debajo: no se sabía si no hay avisos o si falló la impresión."""
    doc = json.loads(json.dumps(bol))
    doc["timeline"][-1]["deps"] = []
    ctx, pg = _bol_page(browser, site, doc, variant="ficha")
    try:
        pg.emulate_media(media="print")
        last = pg.locator(".fc-tl > li").last
        assert last.inner_text().split() == [*bol["timeline"][-1]["label"].split(), "ninguno"]
        assert len(re.findall(rb"/Type\s*/Page[^s]", pg.pdf(format="A4", print_background=True))) == 1
    finally:
        ctx.close()


def test_boletin_impact_sheet_reads_in_thirty_seconds(site, browser, bol):
    ctx, pg = _bol_page(browser, site, bol, variant="ficha")
    expect(pg.locator(".fc-ladder li")).to_have_count(3)
    expect(pg.locator(".fc-ladder [aria-current]")).to_have_count(1)
    expect(pg.locator("#fc-key-h")).to_have_text("El boletín en 30 segundos")
    if bol.get("summary"):
        expect(pg.locator(".fc-lead")).to_have_text(bol["summary"])
    expect(pg.locator(".fc-card")).to_have_count(10)
    # La tarjeta abre la ficha del departamento.
    pg.locator(".fc-card [data-pick='20']").click()
    expect(pg.locator("#bol-dep .bol-depcard")).to_contain_text("Piura")
    pg.keyboard.press("Escape")
    expect(pg.locator("#bol-dep .bol-depcard")).to_have_count(0)
    assert not pg.errors, pg.errors
    ctx.close()


def test_boletin_counters_filter_the_table_and_deep_links_open_a_department(site, browser, bol):
    ctx, pg = _bol_page(browser, site, bol)
    n = bol["counts"]["naranja"]
    btn = pg.locator(".bol-count.bc-r2")
    btn.click()
    expect(pg.locator(".bol-count.bc-r2")).to_have_attribute("aria-pressed", "true")
    expect(pg.locator(".bol-row")).to_have_count(min(n, 10) if n else 0)
    for r in pg.locator(".bol-row").all():
        assert r.locator(".lvl").first.inner_text().strip().lower().startswith("naranja")
    pg.locator(".bol-count.bc-r2").click()
    expect(pg.locator(".bol-row")).to_have_count(10)
    # Un enlace con ?dep= abre la ficha de ese departamento.
    pg.goto(f"{site[0]}#/boletin?dep=20")
    expect(pg.locator("#bol-dep .bol-depcard")).to_contain_text("Piura", timeout=15000)
    assert not pg.errors, pg.errors
    ctx.close()


@pytest.mark.parametrize("variant", ["mapa", "ficha"])
def test_boletin_a_warning_without_a_readable_place_is_said_where_there_would_be_nothing(site, browser, bol, variant):
    """El rojo que rige no trae un departamento. Ni la tabla, ni las tarjetas ni la ficha dicen que no hay avisos; y cada
    cambio enlaza lo que publicó la institución, salvo que la dirección no sea de la web."""
    from datetime import timezone

    from enso import boletin as B

    now = datetime.now(timezone.utc)
    row = {"id": "x", "source": "news-senamhi-avisos", "institution": "SENAMHI", "title": "Aviso meteorológico N° 542: precipitaciones en la sierra",
           "url": "https://www.senamhi.gob.pe/?p=aviso-542", "publishedAt": now.isoformat(), "kind": "pronostico", "hazards": ["lluvias"], "phase": "vigente",
           "severity": {"label": "Rojo", "rank": 3, "color": "rojo", "scale": "avisos", "basis": "tabla", "relevance": "alta"},
           "valid": {"from": (now - timedelta(hours=1)).isoformat(), "until": (now + timedelta(days=1)).isoformat()}, "geo": {"scope": "nacional", "places": []}}
    lost = B.build({"groups": [{"id": "alertas", "items": [row]}]}, {}, None, now)
    lost["publicationId"] = bol["publicationId"]
    lost["changes"] = [{"rule": "aviso-nuevo", "tier": "inmediata", "text": "Nuevo aviso rojo del SENAMHI.", "url": row["url"]},
                       {"rule": "aviso-nuevo", "tier": "inmediata", "text": "Otro aviso.", "url": "javascript:alert(1)"}]
    ctx, pg = _bol_page(browser, site, lost, variant=variant)
    sheet = pg.locator("#bol-sheet")
    assert lost["unplaced"] and pg.locator(".bol-row, .fc-card").count() == 0
    expect(sheet).to_contain_text(lost["unplaced"])
    links = pg.locator(".bol-changes li a")
    expect(links).to_have_count(2)
    assert links.nth(0).get_attribute("href") == row["url"]
    assert not (links.nth(1).get_attribute("href") or "").lower().startswith("javascript")
    pg.goto(f"{site[0]}#/boletin?dep=20")
    expect(pg.locator("#bol-dep .bol-depcard")).to_contain_text(lost["unplaced"], timeout=15000)
    for calm in ("Ningún departamento tiene avisos", "Ninguna institución tiene un aviso vigente", "Sin avisos relacionados"):
        expect(pg.locator("#main")).not_to_contain_text(calm)
    assert not pg.errors, pg.errors
    ctx.close()


def test_boletin_mosaic_moves_with_the_arrow_keys(site, browser, bol):
    ctx, pg = _bol_page(browser, site, bol, variant="mosaico")
    tiles = pg.locator(".bol-tiles [data-dep]")
    assert pg.locator(".bol-tiles [data-dep][tabindex='0']").count() == 1
    pg.locator(".bol-tiles [data-dep][tabindex='0']").focus()
    first = pg.evaluate("document.activeElement.dataset.dep")
    pg.keyboard.press("ArrowDown")
    second = pg.evaluate("document.activeElement.dataset.dep")
    assert second and second != first
    pg.keyboard.press("Enter")
    expect(pg.locator("#bol-dep .bol-depcard")).to_be_visible()
    assert tiles.count() >= 25
    assert not pg.errors, pg.errors
    ctx.close()


def test_boletin_subscription_form_waits_for_a_backend(site, browser, bol):
    ctx, pg = _bol_page(browser, site, bol)
    form = pg.locator("#bol-sub")
    expect(form).to_be_visible()
    expect(form.locator("input[name='email']")).to_be_disabled()
    expect(form).to_contain_text("canal Atom")
    assert pg.request.get(site[0] + "data/boletin.xml").status in (200, 404)
    assert not pg.errors, pg.errors
    ctx.close()


def _comes_true(pg, script: str, tries: int = 50) -> bool:
    """Mira hasta 5 s, desde Python: lo que se mueve (un desplazamiento suave) tarda, y el sitio prohíbe esperar con eval."""
    for _ in range(tries):
        if pg.evaluate(script):
            return True
        pg.wait_for_timeout(100)
    return False


@pytest.mark.parametrize("site_version,width", [("A", 1280), ("B", 1280), ("B", 320)])
def test_boletin_subscription_form_talks_to_the_api(site, browser, bol, site_version, width):
    base, _ = site
    ctx = browser.new_context(viewport={"width": width, "height": 900}, locale="es-PE")
    ctx.add_init_script("window.ENSO_BACKEND = true;")
    pg = ctx.new_page()
    pg.errors = []
    pg.on("pageerror", lambda e: pg.errors.append(str(e)))
    sent = []
    pg.route("**/data/boletin.json*", lambda r: r.fulfill(status=200, content_type="application/json", body=json.dumps(bol, ensure_ascii=False)))
    pg.route("**/api/ab/**", lambda r: r.fulfill(status=204, body=""))
    pg.route("**/api/uso/**", lambda r: r.fulfill(status=204, body=""))
    pg.route("**/api/boletin/estado", lambda r: r.fulfill(status=200, content_type="application/json", body='{"ok":true,"enabled":true}'))

    def sub(r):
        sent.append(json.loads(r.request.post_data))
        r.fulfill(status=202, content_type="application/json", body='{"ok":true}')

    pg.route("**/api/boletin/suscribir", sub)
    go(pg, base, f"boletin?sitio={site_version}")
    form = pg.locator("#bol-sub")
    expect(form.locator("input[name='email']")).to_be_enabled(timeout=15000)
    # En la versión B la sección está plegada: se abre al entrar en ella, como cuando se llena de arriba abajo.
    form.locator("input[name='email']").focus()
    # «Cómo se usan mis datos» lleva al texto. Era un enlace a «#bol-privacy», que el sitio leía como otra pestaña: abría
    # el Resumen y el texto no se podía leer desde el formulario.
    form.get_by_role("button", name="Cómo se usan mis datos").click()
    expect(pg.locator("#bol-privacy")).to_be_focused()
    expect(pg.locator("#bol-privacy")).to_be_in_viewport()
    # Tampoco queda debajo de la cabecera fija: se lee en el punto donde está el título.
    assert _comes_true(pg, """() => { const h = document.getElementById('bol-privacy'); const r = h.getBoundingClientRect();
      return document.elementFromPoint(r.left + 8, r.top + 4) === h; }""")
    expect(pg.locator(".bol-other")).to_contain_text("por un servidor de envíos (n8n, en Amazon Web Services) en Estados Unidos")
    # Sin aceptar, no sale nada; un correo mal escrito tampoco.
    form.locator("input[name='email']").fill("ana@example")
    form.locator("button[type='submit']").click()
    expect(pg.locator("#bol-sub-st")).to_contain_text("Revise el correo")
    form.locator("input[name='email']").fill("ana@example.pe")
    form.locator("button[type='submit']").click()
    expect(pg.locator("#bol-sub-st")).to_contain_text("aceptación")
    assert not sent
    form.locator("input[value='importantes']").check()
    form.locator("summary").click()
    form.locator("input[name='deps'][value='20']").check()
    form.locator("input[name='acepto']").check()
    pg.wait_for_timeout(1600)
    form.locator("button[type='submit']").click()
    expect(pg.locator("#bol-sub-st")).to_contain_text("ahí le llega un correo con el paso que sigue")
    assert sent[0]["email"] == "ana@example.pe" and sent[0]["frecuencia"] == "importantes" and sent[0]["deps"] == ["20"]
    assert sent[0]["acepto"] is True and sent[0]["sitio_web"] == "" and sent[0]["ms"] >= 1500
    assert not pg.errors, pg.errors
    ctx.close()


AVISO_AJENO = "<!doctype html><title>Aviso</title><p>Servicio no disponible</p>"  # lo que llega cuando contesta otro


def _bol_con_servicio(browser, bol, servicio=True):
    """El Boletín en un sitio con servicio de suscripción: cada prueba contesta sus pedidos."""
    ctx = browser.new_context(viewport={"width": 390, "height": 800}, locale="es-PE")
    ctx.add_init_script(f"window.ENSO_BACKEND = {str(servicio).lower()};")
    pg = ctx.new_page()
    pg.errors = []
    pg.on("pageerror", lambda e: pg.errors.append(str(e)))
    pg.route("**/data/boletin.json*", lambda r: r.fulfill(status=200, content_type="application/json", body=json.dumps(bol, ensure_ascii=False)))
    pg.route(re.compile(r".*/api/(ab|uso)/.*"), lambda r: r.fulfill(status=204, body=""))
    return ctx, pg


def _llena(pg):
    form = pg.locator("#bol-sub")
    form.locator("input[name='email']").fill("ana@example.pe")
    form.locator("input[value='importantes']").check()
    form.locator("summary").click()
    form.locator("input[name='deps'][value='20']").check()
    form.locator("input[name='acepto']").check()
    pg.wait_for_timeout(1600)  # un formulario llenado en menos de 1,5 s se toma por un programa
    return form, form.locator("button[type='submit']"), pg.locator("#bol-sub-st")


def test_boletin_keeps_the_form_open_and_filled_when_the_service_does_not_answer(site, browser, bol):
    """Un 503 de un instante apagaba el formulario toda la visita y decía «La suscripción funciona en el sitio publicado»."""
    ctx, pg = _bol_con_servicio(browser, bol)
    asked, sent = [], []
    pg.route("**/api/boletin/estado", lambda r: (asked.append(1), r.fulfill(status=503, content_type="text/html", body=AVISO_AJENO)))

    def sub(r):
        sent.append(json.loads(r.request.post_data))
        r.fulfill(**({"status": 502, "body": AVISO_AJENO} if len(sent) == 1 else {"status": 202, "body": '{"ok":true}'}))

    pg.route("**/api/boletin/suscribir", sub)
    try:
        go(pg, site[0], "boletin")
        note = pg.locator("#bol-sub-note")
        expect(note).to_contain_text("no contestó. Llene el formulario", timeout=15000)
        assert note.bounding_box()["y"] < pg.locator("#bol-sub input[name='email']").bounding_box()["y"], "se avisa antes de llenar"
        expect(pg.locator("#bol-sub")).not_to_contain_text("sitio publicado")
        form, send, said = _llena(pg)
        send.focus()
        pg.keyboard.press("Enter")
        expect(said).to_contain_text("El servicio de suscripción no contestó y no se sabe si el pedido se hizo")
        # El segundo intento manda lo mismo sin volver a escribir ni a buscar el botón, y nadie pregunta de más por su cuenta.
        pg.keyboard.press("Enter")
        expect(said).to_contain_text("Listo. Revise ana@example.pe")
        expect(note).to_have_text("")
        assert [(x["email"], x["frecuencia"], x["deps"], x["acepto"]) for x in sent] == [("ana@example.pe", "importantes", ["20"], True)] * 2
        assert len(asked) == 1
        assert not pg.errors, pg.errors
    finally:
        ctx.close()


@pytest.mark.parametrize("servicio,says,never", [
    (False, "La suscripción funciona en el sitio publicado", "apagada"),
    (True, "apagada por ahora", "sitio publicado"),
], ids=["sin-servicio", "apagada"])
def test_boletin_closes_the_form_only_with_its_true_cause(site, browser, bol, servicio, says, never):
    ctx, pg = _bol_con_servicio(browser, bol, servicio)
    pg.route("**/api/boletin/estado", lambda r: r.fulfill(status=200, body='{"ok":true,"enabled":false}'))
    try:
        go(pg, site[0], "boletin")
        form = pg.locator("#bol-sub")
        expect(form).to_contain_text(says, timeout=15000)
        expect(form).not_to_contain_text(never)
        expect(form).to_contain_text("canal Atom")
        expect(form.locator("input[name='email']")).to_be_disabled()
        expect(form.locator("button[type='submit']")).to_be_disabled()
        assert not pg.errors, pg.errors
    finally:
        ctx.close()


def test_boletin_that_closes_while_the_person_types_says_so_where_they_are(site, browser, bol):
    """«Apagada» llega tarde: el campo se cerraba sin decir nada a quien escribía, y la respuesta a un pedido en camino volvía
    a encender «Suscribirme» en un formulario cerrado."""
    ctx, pg = _bol_con_servicio(browser, bol)
    held, sent = [], []
    pg.route("**/api/boletin/estado", held.append)
    pg.route("**/api/boletin/suscribir", sent.append)
    try:
        go(pg, site[0], "boletin")
        expect(pg.locator("#bol-sheet")).to_be_visible(timeout=15000)
        form, send, said = _llena(pg)
        send.click()
        expect(said).to_have_text("Enviando…")
        form.locator("input[name='email']").focus()
        held.pop().fulfill(status=200, body='{"ok":true,"enabled":false}')
        note = pg.locator("#bol-sub-note")
        expect(note).to_contain_text("apagada por ahora")
        expect(note).to_have_attribute("role", "status")
        expect(note).to_be_focused()
        sent.pop().fulfill(status=503, body='{"ok":false,"error":"La suscripción por correo todavía no está habilitada."}')
        expect(said).to_contain_text("todavía no está habilitada")
        expect(send).to_be_disabled()
        assert not pg.errors, pg.errors
    finally:
        ctx.close()


@pytest.mark.parametrize("falla", ["corte", "colgado"])
def test_an_unsubscribe_link_works_without_the_boletin_data(site, browser, bol, falla):
    """Si no llegaba data/boletin.json, quien venía a darse de baja leía «El boletín no está en esta publicación» y no tenía el
    botón; si el archivo no terminaba de llegar, no veía nada."""
    ctx, pg = _bol_con_servicio(browser, bol)
    held, asked = [], []
    pg.route("**/data/boletin.json*", lambda r: r.abort() if falla == "corte" else held.append(r))
    pg.route("**/api/boletin/estado", lambda r: r.fulfill(status=200, body='{"ok":true,"enabled":true,"via":"resend"}'))
    pg.route("**/api/boletin/baja", lambda r: (asked.append(json.loads(r.request.post_data)), r.fulfill(status=200, body='{"ok":true}')))
    try:
        key = "a" * 32 + "B" * 43
        pg.goto(f"{site[0]}#/boletin?baja={key}")
        pg.locator("#bol-token-go").click(timeout=15000)
        expect(pg.locator("#bol-token-st")).to_contain_text("No recibirá más boletines")
        assert asked == [{"t": key}] and "baja=" not in pg.url
        if held:  # la hoja llega después y no borra lo que se dijo
            held.pop().fulfill(status=200, content_type="application/json", body=json.dumps(bol, ensure_ascii=False))
            expect(pg.locator("#bol-sheet")).to_be_visible(timeout=15000)
            expect(pg.locator("#bol-via")).to_contain_text("sale por Resend")
        expect(pg.locator("#bol-token-st")).to_contain_text("No recibirá más boletines")
        assert not pg.errors, pg.errors
    finally:
        ctx.close()


def test_boletin_shows_and_subscribes_while_the_service_status_hangs(site, browser, bol):
    """El Boletín entero esperaba la respuesta de «estado»: con el servicio colgado no se veían los avisos."""
    ctx, pg = _bol_con_servicio(browser, bol)
    held = []
    pg.route("**/api/boletin/estado", held.append)
    pg.route("**/api/boletin/suscribir", lambda r: r.fulfill(status=202, body='{"ok":true}'))
    try:
        go(pg, site[0], "boletin")
        expect(pg.locator("#bol-sheet")).to_be_visible(timeout=15000)
        expect(pg.locator("#bol-via")).to_contain_text("puede salir por Resend")  # no se sabe por dónde sale: se dice
        _, send, said = _llena(pg)
        send.click()
        expect(said).to_contain_text("Listo. Revise ana@example.pe")
        # La falla llega cuando la persona ya tiene su respuesta: no la tapa.
        held.pop().abort()
        pg.wait_for_timeout(300)
        expect(said).to_contain_text("Listo. Revise ana@example.pe")
        # Se pregunta otra vez al volver a entrar; la respuesta llega con la persona ya en otra pestaña.
        go(pg, site[0], "metodologia")
        with pg.expect_request("**/api/boletin/estado"):
            go(pg, site[0], "boletin")
        go(pg, site[0], "metodologia")
        held.pop().fulfill(status=200, body='{"ok":true,"enabled":true,"via":"webhook"}')
        pg.wait_for_timeout(300)
        go(pg, site[0], "boletin")
        expect(pg.locator("#bol-via")).to_have_text("")
        assert not held and not pg.errors, pg.errors
    finally:
        ctx.close()


def test_boletin_preferences_do_not_wait_forever_for_a_hung_service(site, browser, bol):
    """Con el servicio colgado, el panel quedaba mudo y con el botón apagado. A los 20 segundos lo dice y deja reintentar."""
    ctx, pg = _bol_con_servicio(browser, bol)
    ctx.add_init_script("{ const t = AbortSignal.timeout.bind(AbortSignal); AbortSignal.timeout = (ms) => t(ms / 20); }")  # 20 s en 1 s
    held = []
    pg.route("**/api/boletin/**", held.append)
    try:
        pg.goto(f"{site[0]}#/boletin?preferencias={'a' * 32 + 'B' * 43}")
        expect(pg.locator("#bol-token-st")).to_have_text("El servicio de suscripción no contestó. Inténtelo de nuevo en un momento.", timeout=15000)
        expect(pg.get_by_role("button", name="Reintentar")).to_be_enabled()
        assert len(held) == 2 and not pg.errors, (held, pg.errors)  # «estado» y las preferencias, una vez cada uno
        # Con teclado: el botón conserva el foco tras la falla, y al cargar sigue en la primera opción, no fuera del panel.
        retry, prefs = pg.locator("#bol-token-go"), lambda: [r for r in held if "preferencias" in r.request.url]
        retry.focus()
        pg.keyboard.press("Enter")
        expect(retry).to_be_disabled()
        prefs()[-1].abort()
        expect(pg.locator("#bol-token-st")).to_contain_text("No hay conexión")
        expect(retry).to_be_focused()
        pg.keyboard.press("Enter")
        expect(retry).to_be_disabled()
        prefs()[-1].fulfill(status=200, body='{"ok":true,"email":"ana@example.pe","since":"2026-12-01T00:00:00Z","frecuencia":"semanal","deps":["20"]}')
        expect(pg.locator("#bol-token-body input[value='semanal']")).to_be_focused()
        expect(pg.locator("#bol-token-body input[value='20']")).to_be_checked()
        expect(pg.locator("#bol-token-body input[name='deps']")).to_have_count(25)
    finally:
        ctx.close()


@pytest.mark.parametrize("kind,done", [("confirmar", "Suscripción confirmada"), ("baja", "No recibirá más boletines")])
def test_boletin_email_links_need_a_click(site, browser, bol, kind, done):
    base, _ = site
    ctx = browser.new_context(viewport={"width": 390, "height": 800}, locale="es-PE")
    pg = ctx.new_page()
    calls = []
    pg.route("**/data/boletin.json*", lambda r: r.fulfill(status=200, content_type="application/json", body=json.dumps(bol, ensure_ascii=False)))

    def api(r):
        calls.append((r.request.method, json.loads(r.request.post_data or "{}")))
        r.fulfill(status=200, content_type="application/json", body='{"ok":true}')

    pg.route(f"**/api/boletin/{kind}", api)
    tok = "a" * 32 + "B" * 43
    pg.goto(f"{base}#/boletin?{kind}={tok}")
    expect(pg.locator("#bol-token")).to_be_visible(timeout=15000)
    pg.wait_for_timeout(300)
    assert not calls, "abrir el enlace no debe confirmar ni dar de baja: lo abren los filtros de correo"
    pg.locator("#bol-token-go").focus()
    pg.keyboard.press("Enter")
    expect(pg.locator("#bol-token-st")).to_contain_text(done)
    expect(pg.locator("#bol-token-st")).to_be_focused()  # el botón ya no se usa: el foco no se pierde, va a lo que pasó
    assert calls == [("POST", {"t": tok})]
    ctx.close()


def test_boletin_preferences_say_when_a_change_is_not_saved(site, browser, bol):
    """«Preferencias guardadas.» seguía a la vista después de marcar otro departamento, que no se había mandado."""
    base, _ = site
    ctx = browser.new_context(viewport={"width": 390, "height": 800}, locale="es-PE")
    pg, sent = ctx.new_page(), []
    pg.route("**/data/boletin.json*", lambda r: r.fulfill(status=200, content_type="application/json", body=json.dumps(bol, ensure_ascii=False)))

    def api(r):
        if r.request.method == "GET":
            return r.fulfill(status=200, content_type="application/json", body=json.dumps(
                {"ok": True, "email": "a***@example.pe", "since": "2026-11-01", "frecuencia": "todo", "deps": []}))
        sent.append(json.loads(r.request.post_data))
        return r.fulfill(status=200, content_type="application/json", body='{"ok":true}')

    pg.route("**/api/boletin/preferencias*", api)
    try:
        pg.goto(f"{base}#/boletin?preferencias={'a' * 32 + 'B' * 43}")
        state, piura, lima = pg.locator("#bol-token-st"), pg.locator("#bol-token-body [value='20']"), pg.locator("#bol-token-body [value='15']")
        piura.check(timeout=15000)
        expect(state).to_have_text("Hay cambios sin guardar.")
        pg.locator("#bol-token-go").click()
        expect(state).to_have_text("Preferencias guardadas.")
        lima.check()
        expect(state).to_have_text("Hay cambios sin guardar.")
        lima.uncheck()
        expect(state).to_have_text("")
        assert [(x["frecuencia"], x["deps"]) for x in sent] == [("todo", ["20"])]
        # Lo que se marca mientras se guarda no se mandó, y «Preferencias guardadas.» diría que sí.
        lento = []
        pg.route("**/api/boletin/preferencias*", lento.append)
        lima.check()
        with pg.expect_request("**/api/boletin/preferencias*"):
            pg.locator("#bol-token-go").click()
        piura.uncheck()
        lento[0].fulfill(status=200, content_type="application/json", body='{"ok":true}')
        expect(state).to_have_text("Se guardó lo anterior. Hay cambios sin guardar.")
    finally:
        ctx.close()


def test_boletin_diagnostic_panel_shows_fingerprints_and_verdict(site, browser, bol):
    base, _ = site
    ctx = browser.new_context(viewport={"width": 390, "height": 800}, locale="es-PE")
    pg = ctx.new_page()
    pg.errors = []
    pg.on("pageerror", lambda e: pg.errors.append(str(e)))
    calls = []
    pg.route("**/data/boletin.json*", lambda r: r.fulfill(status=200, content_type="application/json", body=json.dumps(bol, ensure_ascii=False)))
    report = {
        "ok": True, "mailer": "webhook", "base": True,
        "secrets": {
            "BOLETIN_SECRET": {"set": True, "length": 48, "sha256_12": "aaaaaaaaaaaa", "issues": [], "min": 32},
            "BOLETIN_LIST_TOKEN": {"set": True, "length": 32, "sha256_12": "bbbbbbbbbbbb", "issues": [], "min": 24, "n8n_header_value_sha256_12": "cccccccccccc"},
            "BOLETIN_MAIL_WEBHOOK_SECRET": {"set": True, "length": 33, "sha256_12": "dddddddddddd", "issues": ["tiene espacios o saltos de línea al principio o al final"]},
            "RESEND_API_KEY": {"set": False},
        },
        "webhook": {"url": "https://n8n.example/webhook/enso-boletin-confirmar", "issues": [], "verdict": "n8n rechaza el secreto",
                    "sin_secreto": {"status": 401, "body": ""}, "secreto_falso": {"status": 403, "body": ""}, "con_secreto": {"status": 403, "body": ""}},
    }

    def api(r):
        calls.append(json.loads(r.request.post_data))
        r.fulfill(status=200, content_type="application/json", body=json.dumps(report, ensure_ascii=False))

    pg.route("**/api/boletin/diagnostico", api)
    pg.goto(f"{base}#/boletin?diagnostico")
    expect(pg.locator("#bol-diag")).to_be_visible(timeout=15000)
    pg.locator("#bol-diag-f input[name='clave']").fill("una-clave")
    pg.locator("#bol-diag-f button").click()
    out = pg.locator("#bol-diag-out")
    expect(out).to_contain_text("n8n rechaza el secreto")
    expect(out).to_contain_text("cccccccccccc")
    expect(out).to_contain_text("saltos de línea")
    assert calls == [{"clave": "una-clave"}]
    assert not pg.errors, pg.errors
    ctx.close()


def _bol_email(bol):
    from enso import boletin as B

    return B.email_html(bol, B.SITE)


@pytest.mark.parametrize("w", [320, 375, 414, 600, 1024])
@pytest.mark.parametrize("scheme", ["light", "dark"])
@pytest.mark.parametrize("styles", [True, False])
def test_boletin_email_fits_every_width_theme_and_client(browser, bol, w, scheme, styles):
    mail = _bol_email(bol)
    if not styles:  # algunos clientes (Gmail en apps de terceros, Outlook.com antiguo) quitan el <style>
        mail = re.sub(r"<style[^>]*>.*?</style>", "", mail, flags=re.S)
    ctx = browser.new_context(viewport={"width": w, "height": 900}, color_scheme=scheme)
    pg = ctx.new_page()
    pg.set_content(mail)
    over = pg.evaluate("document.documentElement.scrollWidth - document.documentElement.clientWidth")
    assert over <= 0, f"{over}px de scroll horizontal a {w}px ({scheme}, estilos={styles})"
    # Texto legible: nada visible por debajo de 11 px (las siglas del mosaico), y el contenido no pasa de 600 px.
    small = pg.evaluate("""() => [...document.querySelectorAll('body *')].filter(e => e.getClientRects().length && [...e.childNodes].some(n => n.nodeType === 3 && n.textContent.trim()) && parseFloat(getComputedStyle(e).fontSize) < 11).map(e => e.textContent.trim().slice(0, 30)).slice(0, 5)""")
    assert not small, small
    width = pg.evaluate("Math.max(...[...document.querySelectorAll('table.card, table.card *')].map(e => e.getBoundingClientRect().width), 0)")
    assert width <= 601
    ctx.close()


def test_boletin_says_so_when_the_file_is_missing(site, page):
    base, _ = site
    page.route("**/data/boletin.json*", lambda r: r.fulfill(status=404, body="no"))
    go(page, base, "boletin")
    expect(page.locator("#bol-root")).to_contain_text("El boletín no está en esta publicación")
    expect(page.locator("#bol-print")).to_be_hidden()


def test_boletin_warns_when_the_edition_is_old(site, browser, bol):
    old = dict(bol, cutoff="2026-01-01T00:00:00+00:00")
    ctx, pg = _bol_page(browser, site, old)
    expect(pg.locator("#bol-root .notice-warn")).to_contain_text("la actualización diaria no corrió")
    ctx.close()


# ---------------------------------------------------------------------------------------------------------------------
# Navegación con menos pasos (noviembre de 2026)
# ---------------------------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("route", ["asistente", "metodologia", "noticias", ""])
def test_the_current_tab_is_visible_in_the_phone_tab_row(site, browser, route):
    """En la versión A del teléfono la fila de 13 pestañas se desliza. Antes, en #/asistente la pestaña actual quedaba
    a 1 320 px de un teléfono de 390 px: nada decía dónde se estaba. Ahora la fila se mueve hasta ella, sin mover la
    página, y el borde con pestañas ocultas se desvanece (clase more-left / more-right)."""
    base, _ = site
    ctx = browser.new_context(viewport={"width": 390, "height": 844}, locale="es-PE")
    pg = ctx.new_page()
    try:
        go(pg, base, route)
        cur = pg.locator("#nav a[aria-current=page]")
        expect(cur).to_have_count(1)
        box, vw = cur.bounding_box(), 390
        assert box["x"] >= 0 and box["x"] + box["width"] <= vw, (route, box)
        assert pg.evaluate("scrollY") == 0  # la página no se movió
        # El borde desvanecido dice la verdad: hay pestañas ocultas de ese lado y solo de ese lado.
        st = pg.evaluate("""() => { const n = document.getElementById('nav');
            return { l: n.scrollLeft > 1, r: n.scrollLeft + n.clientWidth < n.scrollWidth - 1,
                     cl: n.classList.contains('more-left'), cr: n.classList.contains('more-right') }; }""")
        assert (st["cl"], st["cr"]) == (st["l"], st["r"]), st
        # Al deslizar la fila hasta el principio, el borde izquierdo deja de desvanecerse.
        pg.evaluate("document.getElementById('nav').scrollLeft = 0")
        expect(pg.locator("#nav")).not_to_have_class(re.compile(r"more-left"))
        expect(pg.locator("#nav")).to_have_class(re.compile(r"more-right"))
    finally:
        ctx.close()


def test_grouped_version_keeps_its_menus_unmasked_and_the_section_tab_visible(site, browser):
    """En la B la fila de secciones no se desliza (se parte en líneas y sus menús cuelgan de ella): nunca lleva la
    máscara, ni con un menú abierto. La barra de la sección sí se mueve hasta la pestaña actual."""
    base, _ = site
    ctx = browser.new_context(viewport={"width": 320, "height": 640}, locale="es-PE")
    pg = ctx.new_page()
    try:
        go(pg, base, "mapa?sitio=B")
        cur = pg.locator("#subnav a[aria-current=page]")
        expect(cur).to_have_text("Mapa")
        box = cur.bounding_box()
        assert box["x"] >= 0 and box["x"] + box["width"] <= 320, box
        pg.locator(".nav-gbtn", has_text="Lugares").click()
        pg.set_viewport_size({"width": 321, "height": 640})  # un «resize» con el menú abierto
        expect(pg.locator(".nav-menu:not([hidden])")).to_have_count(1)
        assert not pg.evaluate("document.getElementById('nav').classList.contains('more-right')")
        assert not pg.evaluate("document.getElementById('nav').classList.contains('more-left')")
    finally:
        ctx.close()


def _links_not_painted(pg, group):
    """Pestañas del menú abierto que no se ven en la pantalla. Para Playwright un menú que la máscara de su fila deja
    sin pintar está visible, y lo pulsa: aquí se oculta cada enlace y lo que se ve en su sitio tiene que cambiar."""
    out = []
    for a in pg.locator(f"#ng-{group} a").all():
        clip = a.bounding_box()
        shown = pg.screenshot(clip=clip)
        a.evaluate("e => { e.style.visibility = 'hidden'; }")
        if pg.screenshot(clip=clip) == shown:
            out.append(a.get_attribute("data-route") or "resumen")
        a.evaluate("e => { e.style.visibility = ''; }")
    return out


@pytest.mark.parametrize("width,height", [(390, 844), (1366, 900)])
@pytest.mark.parametrize("route,hint", [("", "more-right"), ("asistente", "more-left")])
def test_switching_from_a_to_b_opens_menus_that_can_be_seen(site, browser, route, hint, width, height):
    """24 dic 2026: al pasar de la A a la B con el selector, la fila (el mismo elemento) conservaba el desvanecido de la
    A, y los cuatro menús se abrían sin verse. test_uso.py ya hacía ese cambio y abría «El Niño», y pasó durante los 24
    días del error: solo los píxeles lo muestran."""
    base, _ = site
    ctx = browser.new_context(viewport={"width": width, "height": height}, locale="es-PE")
    pg = ctx.new_page()
    try:
        go(pg, base, route)
        # En el teléfono la A se desliza y hay un desvanecido que heredar; en la computadora va entera (con «Más»).
        expect(pg.locator("#nav")).to_have_class(re.compile(hint if width < 561 else "nav-whole"))
        pg.locator("#ver-btn").click()
        pg.locator("#ver-pop input[name=sitio][value=B]").check()
        expect(pg.locator("html")).to_have_attribute("data-sitio", "B")
        pg.keyboard.press("Escape")
        unseen = {}
        for group in ("inicio", "nino", "lugares", "datos"):
            pg.locator(f'#nav [data-group="{group}"] .nav-gbtn').click()
            expect(pg.locator(f"#ng-{group}")).to_be_visible()
            unseen[group] = _links_not_painted(pg, group)
        assert not any(unseen.values()), unseen
        # Y de vuelta en la A, la fila que se desliza lo vuelve a decir.
        pg.locator("#ver-btn").click()
        pg.locator("#ver-pop input[name=sitio][value=A]").check()
        expect(pg.locator("#nav")).to_have_class(re.compile(hint if width < 561 else "nav-whole"))
    finally:
        ctx.close()


def test_narrowing_the_window_with_a_menu_open_keeps_it_on_the_screen(site, playwright):
    """El menú se colocaba solo al abrirlo: al angostar la ventana, «Datos» quedaba hasta 104 px fuera, la fila «se
    desbordaba», recibía el desvanecido y el menú desaparecía. Con las barras de desplazamiento a la vista, como en un
    escritorio (Playwright las oculta): la barra también le quita ancho a la página."""
    base, _ = site
    exe = os.environ.get("PW_CHROMIUM")
    opts = {"executable_path": exe} if exe else {}
    b = playwright.chromium.launch(ignore_default_args=["--hide-scrollbars"], **opts)
    try:
        pg = b.new_page(viewport={"width": 570, "height": 800}, locale="es-PE")
        go(pg, base, "?sitio=B")
        assert pg.evaluate("innerWidth - document.documentElement.clientWidth") > 0  # la barra ocupa sitio
        # Abierto ya en la ventana angosta: cabe desde el principio.
        pg.locator('#nav [data-group="datos"] .nav-gbtn').click()
        box, visible = pg.locator("#ng-datos").bounding_box(), pg.evaluate("document.documentElement.clientWidth")
        assert box["x"] >= 0 and box["x"] + box["width"] <= visible, (visible, box)
        pg.keyboard.press("Escape")
        # Abierto en una ventana ancha, que después se angosta.
        pg.set_viewport_size({"width": 820, "height": 800})
        pg.locator('#nav [data-group="datos"] .nav-gbtn').click()
        for width in (600, 570):  # más de 560: en el teléfono el menú ocupa toda la fila
            pg.set_viewport_size({"width": width, "height": 800})
            pg.evaluate("() => new Promise((r) => requestAnimationFrame(() => requestAnimationFrame(r)))")
            box, visible = pg.locator("#ng-datos").bounding_box(), pg.evaluate("document.documentElement.clientWidth")
            assert box["x"] >= 0 and box["x"] + box["width"] <= visible, (width, visible, box)
            assert pg.evaluate("document.documentElement.scrollWidth") <= visible, width
            assert not _links_not_painted(pg, "datos"), width
    finally:
        b.close()


@pytest.mark.parametrize("group,last", [("nino", "historia"), ("lugares", "mapa")])
def test_every_tab_of_a_long_menu_is_reachable_on_a_phone_held_sideways(site, browser, group, last):
    """A 568×320 la cuarta pestaña de «El Niño» y de «Lugares» quedaba entera bajo la pantalla, y desplazar la página no
    la traía: el menú cuelga de la cabecera fija. Ahora el menú no pasa del borde y se desplaza por dentro."""
    base, _ = site
    ctx = browser.new_context(viewport={"width": 568, "height": 320}, is_mobile=True, has_touch=True, locale="es-PE")
    pg = ctx.new_page()
    try:
        go(pg, base, "?sitio=B")
        pg.locator(f'#nav [data-group="{group}"] .nav-gbtn').tap()
        box = pg.locator(f"#ng-{group}").bounding_box()
        assert box["y"] + box["height"] <= 320, box
        # Con el teclado, la pestaña que se trae a la vista muestra entero su marco de foco (3 px, separado 2).
        for key in ("ArrowDown", "ArrowDown", "ArrowDown", "ArrowUp", "ArrowUp"):
            pg.keyboard.press(key)
            a = pg.locator(f"#ng-{group} a:focus").bounding_box()
            assert a["y"] - 5 >= box["y"] and a["y"] + a["height"] + 5 <= box["y"] + box["height"], (key, a, box)
        pg.locator(f'#ng-{group} a[data-route="{last}"]').tap(timeout=4000)  # se desplaza hasta ella, como el dedo
        expect(pg.locator(f'#nav a[data-route="{last}"]')).to_have_attribute("aria-current", "page")
    finally:
        ctx.close()


def test_an_open_menu_still_fits_when_the_phone_header_comes_back(site, browser):
    """En un teléfono la cabecera fija deja su primera fila arriba al desplazar la página: un menú abierto a media
    página baja con ella al volver al principio, y su alto se vuelve a medir."""
    base, _ = site
    # Por debajo de 500 px de alto, en la B toda la cabecera sube con la página y no hay menú que abrir a media página.
    ctx = browser.new_context(viewport={"width": 390, "height": 520}, is_mobile=True, has_touch=True, locale="es-PE")
    pg = ctx.new_page()
    try:
        go(pg, base, "?sitio=B")
        # (Sin wait_for_function: la CSP del sitio no le deja evaluar texto.)
        header = "() => document.querySelector('.site-header').getBoundingClientRect().top"
        pg.evaluate("scrollTo(0, 900)")
        pg.wait_for_timeout(200)
        assert pg.evaluate(header) < -20
        pg.locator('#nav [data-group="nino"] .nav-gbtn').tap()
        before = pg.locator("#ng-nino").bounding_box()
        pg.evaluate("scrollTo(0, 0)")
        pg.wait_for_timeout(200)
        assert pg.evaluate(header) == 0
        after = pg.locator("#ng-nino").bounding_box()
        assert after["y"] > before["y"] + 20, (before, after)  # el menú bajó con la cabecera
        assert after["y"] + after["height"] <= 520, (before, after)
    finally:
        ctx.close()


@pytest.mark.parametrize("width,height", [(561, 800), (600, 800), (680, 800), (760, 800), (761, 800), (320, 256), (568, 320)])
def test_the_version_panel_shows_its_options_on_a_small_tablet(site, browser, width, height):
    """Colgado de su botón, el panel se salía por la izquierda entre 561 y 680 px: los botones de «Versión A» y
    «Versión B» quedaban fuera de la pantalla. En una pantalla baja se salía por abajo, y es fijo: desplazar la página no
    traía su última línea."""
    base, _ = site
    ctx = browser.new_context(viewport={"width": width, "height": height}, locale="es-PE")
    pg = ctx.new_page()
    try:
        go(pg, base)
        pg.locator("#ver-btn").click()
        box, btn = pg.locator("#ver-pop").bounding_box(), pg.locator("#ver-btn").bounding_box()
        assert box["x"] >= 0 and box["x"] + box["width"] <= width, box
        assert box["y"] + box["height"] <= height, box
        assert box["y"] >= btn["y"] + btn["height"], (box, btn)  # no tapa su propio botón, que aquí ocupa hasta 3 líneas
        pg.locator("#ver-pop input[name=sitio][value=B]").click(timeout=4000)
        expect(pg.locator("html")).to_have_attribute("data-sitio", "B")
    finally:
        ctx.close()


@pytest.mark.parametrize("width", [320, 390, 560])
def test_grouped_mobile_menu_does_not_cover_assistant(site, browser, width):
    base, _ = site
    ctx = browser.new_context(viewport={"width": width, "height": 844}, locale="es-PE",
                              is_mobile=True, has_touch=True)
    ctx.add_init_script(f"addEventListener('DOMContentLoaded', () => document.head.append(Object.assign("
                        f"document.createElement('style'), {{textContent: {json.dumps(WIDE_TEXT)}}})));")
    pg = ctx.new_page()
    try:
        for route in ("boletin", "zona"):
            for group in ("inicio", "nino", "lugares", "datos"):
                go(pg, base, f"{route}?sitio=B")
                expect(pg.locator("html")).to_have_attribute("data-sitio", "B")
                pg.locator(f'#nav [data-group="{group}"] .nav-gbtn').click()
                expect(pg.locator("#nav .nav-menu:not([hidden])")).to_have_count(1)
                # Clic real, sin force ni dispatch_event: comprueba hit-testing y el cambio de ruta.
                pg.locator('#nav a[data-route="asistente"]').click(timeout=4000)
                expect(pg.locator('#nav a[data-route="asistente"]')).to_have_attribute("aria-current", "page")
                expect(pg.locator("#nav .nav-menu:not([hidden])")).to_have_count(0)
    finally:
        ctx.close()


def test_home_answers_before_the_freshness_panel_on_a_phone(site, browser):
    """«¿Cómo está El Niño hoy?»: la respuesta (los estados del ENFEN y de NOAA, cada uno con su fecha) tiene que
    verse en la primera pantalla de un teléfono. Con el panel de vigencia antes, empezaba a 570 px de 664."""
    base, _ = site
    ctx = browser.new_context(viewport={"width": 390, "height": 664}, locale="es-PE")
    pg = ctx.new_page()
    try:
        go(pg, base)
        status = pg.locator('[data-tour-id="official-status"] > *').first.bounding_box()
        fresh = pg.locator('[data-tour-id="freshness"]').bounding_box()
        assert status["y"] < fresh["y"], (status, fresh)
        # El título de la primera tarjeta de estado (institución y estado) entra en la primera pantalla.
        assert status["y"] + 120 < 664, status
    finally:
        ctx.close()


def _alerts_and_last(root):
    feed = json.loads((root / "data" / "feed.json").read_text(encoding="utf-8"))
    alerts = next((g["items"] for g in feed["groups"] if g["id"] == "alertas"), [])
    dated = [datetime.fromisoformat(a["date"].replace("Z", "+00:00")) for a in alerts if a.get("date")]
    return alerts, (max(dated) if dated else None)


def test_a_warning_by_zones_touches_the_departments_of_its_maps():
    """El texto nombra Cusco y el mapa también pinta un distrito de Puno: Mi zona lo lista en Puno. Esta cuenta lo
    olvidaba y detuvo la publicación del 28 de diciembre de 2026."""
    now = datetime(2026, 12, 28, 12)
    alert = {"geo": {"places": [{"code": "08"}]}, "detail": {"zones": [{"levels": {"3": ["210101"]}}]}}
    assert [c for c in ("08", "21", "2101", "15") if regla.touches(alert, c, now)] == ["21", "2101"]
    river = {"geo": {"places": [{"code": "20"}]}, "detail": {"zones": ["Bajo Piura"]}}
    assert [c for c in ("20", "21") if regla.touches(river, c, now)] == ["20"]


def _zona_alert_count(pg):
    """Los avisos que Mi zona lista para el lugar: vigentes y próximos (8 por lista, más «Y N más en Noticias»)."""
    live = pg.locator("#zn-root h3:has-text('Vigentes ahora') + ul > li").count()
    soon = pg.locator("#zn-root h3:has-text('Próximos') + ul > li").count()
    more = sum(int(m) for t in pg.locator("#zn-root .link-list + p.small").all_inner_texts() for m in re.findall(r"Y (\d+) más", t))
    return live + soon + more


def _stored_place(pg):
    return pg.evaluate("[localStorage.getItem('enso-mi-zona'), localStorage.getItem('enso-mi-zona-nombre')]")


def test_resumen_says_the_alerts_of_the_last_place_and_agrees_with_mi_zona(site, browser):
    """Mi zona ya recuerda el último lugar abierto (solo en el navegador). El Resumen dice cuántos avisos oficiales lo
    tocan hoy y el nivel más alto: la misma cuenta que Mi zona, sin abrir otra pestaña ni elegir otra vez."""
    base, root = site
    alerts, last = _alerts_and_last(root)
    if not last:
        pytest.skip("la publicación no trae avisos con fecha")
    now = last + timedelta(minutes=90)
    code = regla.busiest_department(alerts, now)
    ctx = browser.new_context(viewport={"width": 390, "height": 844}, locale="es-PE")
    pg = ctx.new_page()
    errors = _collect_errors(pg)
    try:
        pg.clock.install(time=now)
        go(pg, base)
        # Sin lugar: una línea que lleva a Mi zona.
        expect(pg.locator(".mine-cta a[href='#/zona']")).to_have_count(1)
        expect(pg.locator(".mine-card")).to_have_count(0)
        _zona(pg, base, code)
        stored, name = _stored_place(pg)
        assert stored == code and name
        expected = _zona_alert_count(pg)
        go(pg, base)
        card = pg.locator(".mine-card")
        expect(card.locator("h2")).to_have_text(f"Su lugar: {name}")
        expect(card.locator("p").first).not_to_contain_text("Leyendo", timeout=15000)
        text = card.locator("p").first.inner_text()
        n = _card_count(text)
        assert n == expected, (text, expected)
        # Los mismos que se cuentan aparte, ni uno más. El reloj de la página avanza: un aviso puede terminar mientras se prueba.
        want = {regla.count(alerts, code, now + timedelta(minutes=m)) for m in (0, 10)}
        assert n in want, f"{name}: el sitio dice {n} avisos y la cuenta de la publicación (mi_zona_regla) da {sorted(want)}"
        card.locator("a", has_text="Ver Mi zona").click()
        expect(pg).to_have_url(re.compile(rf"#/zona\?area={code}$"))
        _forget(pg, base)
        assert not errors, errors
    finally:
        ctx.close()


def _collect_errors(pg):
    errors = []
    pg.on("pageerror", lambda e: errors.append(str(e)))
    pg.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
    return errors


def _card_count(text):
    return sum(int(x) for x in re.findall(r"(\d+) (?:avisos? oficiales? vigentes?|próximos?)", text))


def _forget(pg, base):
    """«Olvidarlo» en Mi zona olvida el código y el nombre: el Resumen vuelve a la línea que lleva a Mi zona."""
    pg.select_option("#zn-dep", "")
    pg.locator("#zn-forget").click()
    assert _stored_place(pg) == [None, None]
    go(pg, base)
    expect(pg.locator(".mine-cta")).to_have_count(1)
    expect(pg.locator(".mine-card")).to_have_count(0)


def test_resumen_place_card_says_so_when_there_is_no_alert_and_when_the_feed_fails(site, browser):
    """Cero avisos no es «sin peligro», y un feed que no se pudo leer no es «cero avisos»."""
    base, root = site
    ctx = browser.new_context(viewport={"width": 1280, "height": 900}, locale="es-PE")
    ctx.add_init_script("localStorage.setItem('enso-mi-zona', '150110'); localStorage.setItem('enso-mi-zona-nombre', 'Lurigancho, Lima, Lima')")
    feed = json.loads((root / "data" / "feed.json").read_text(encoding="utf-8"))
    alertas = next(g for g in feed["groups"] if g["id"] == "alertas")
    alertas["items"], alertas["sources"] = [], [{"id": "x", "name": "SENAMHI", "ok": True}]

    def tarjeta(pg):
        go(pg, base)
        line = pg.locator(".mine-card p").first
        expect(line).not_to_contain_text("Leyendo", timeout=15000)
        return line

    pg, pg0 = ctx.new_page(), ctx.new_page()
    try:
        # Lectura al día y sin avisos.
        pg0.clock.install(time=datetime.fromisoformat(feed["generatedAt"].replace("Z", "+00:00")) + timedelta(hours=1))
        pg0.route("**/data/feed.json*", lambda r: r.fulfill(status=200, content_type="application/json", body=json.dumps(feed)))
        line = tarjeta(pg0)
        expect(line).to_contain_text("Ninguna fuente oficial")
        expect(line).to_contain_text("no quiere decir que no haya peligro")
        # Todos los avisos de la publicación ya vencieron, y la lectura también: decir entonces que ninguna fuente tiene
        # avisos es falso.
        pg.clock.install(time=datetime(2100, 1, 1))
        line = tarjeta(pg)
        expect(line).to_contain_text("No sabemos si alguna fuente oficial tiene un aviso")
        expect(line).not_to_contain_text("Ninguna fuente oficial")
        # Una página nueva con el feed caído (en la primera, la lectura ya quedó en memoria).
        pg2 = ctx.new_page()
        pg2.route("**/data/feed.json*", lambda r: r.fulfill(status=500, body="no"))
        go(pg2, base)
        expect(pg2.locator(".mine-card p").first).to_contain_text("No se pudieron leer los avisos", timeout=15000)
    finally:
        ctx.close()


@pytest.mark.parametrize(("stored", "card"), [("<b>", False), ("no es un código", False), ("20", True)])
def test_resumen_place_card_ignores_a_stored_place_it_cannot_use(site, browser, stored, card):
    """Lo guardado sin forma de código no se usa (ni se pinta: podría ser HTML). Uno guardado antes de que se guardara
    el nombre se muestra sin nombre. Nunca rompe la página."""
    base, _ = site
    ctx = browser.new_context(viewport={"width": 1280, "height": 900}, locale="es-PE")
    ctx.add_init_script(f"localStorage.setItem('enso-mi-zona', {json.dumps(stored)})")
    pg = ctx.new_page()
    errors = []
    pg.on("pageerror", lambda e: errors.append(str(e)))
    try:
        go(pg, base)
        expect(pg.locator(".mine-card" if card else ".mine-cta")).to_have_count(1)
        if card:
            expect(pg.locator(".mine-card h2")).to_have_text("Su lugar")
        assert not pg.locator(".mine-card b, .mine-cta b").count()
        assert not errors, errors
    finally:
        ctx.close()


# Lo que se toca y no está dentro de un texto: botones, resúmenes plegables, listas, casillas con su etiqueta, campos.
_TARGETS_JS = """() => {
  const sel = 'main button, main summary, main select, main label:has(> input[type=checkbox]), main label:has(> input[type=radio]), main input[type=text], main input[type=search], main input[type=email]';
  return [...document.querySelectorAll(sel)].filter((e) => {
    if (!e.checkVisibility()) return false;
    if (e.closest('p, .visually-hidden, [aria-hidden=true]')) return false; // en línea, dentro de una frase (excepción de 2.5.8)
    const r = e.getBoundingClientRect();
    return r.width > 0 && (r.height < 24 || r.width < 24);
  }).map((e) => `${e.tagName}.${e.className} «${(e.textContent || e.name || '').trim().slice(0, 30)}» ${Math.round(e.getBoundingClientRect().width)}x${Math.round(e.getBoundingClientRect().height)}`);
}"""


@pytest.mark.parametrize("variant", ["mapa", "ficha"])
def test_boletin_touch_targets_are_at_least_24px_on_a_phone(site, browser, bol, variant):
    """WCAG 2.2, 2.5.8 (AA): lo que se toca mide al menos 24 × 24 px, salvo lo que va dentro de una frase. El barrido
    del sitio en vivo con un teléfono encontró los nombres de departamento de la tabla del boletín y el resumen de
    avisos de cada fila a 22 px de alto, y las casillas de departamentos de la suscripción a 13 px."""
    ctx, pg = _bol_page(browser, site, bol, variant=variant, viewport={"width": 390, "height": 844})
    try:
        pg.locator("#bol-all").click()
        for d in pg.locator("#bol-sheet details.bol-deps, details.bol-deps").all():
            d.evaluate("e => e.open = true")
        assert pg.locator(".bol-name").count() > 0
        small = pg.evaluate(_TARGETS_JS)
        assert not small, small
    finally:
        ctx.close()


@pytest.mark.parametrize("route", ["", "costero", "oceano", "memoria", "zona?area=20", "noticias", "datos", "metodologia", "asistente"])
def test_touch_targets_are_at_least_24px_on_a_phone(site, browser, route):
    base, _ = site
    ctx = browser.new_context(viewport={"width": 390, "height": 844}, locale="es-PE")
    pg = ctx.new_page()
    try:
        go(pg, base, route)
        pg.wait_for_timeout(500)
        small = pg.evaluate(_TARGETS_JS)
        assert not small, small
    finally:
        ctx.close()


def test_a_tab_focused_with_the_keyboard_is_never_under_the_faded_edge(site, browser):
    """El borde desvanecido de la fila de pestañas mide 40 px. Una pestaña a la que se llega con Tab queda fuera de él
    (WCAG 2.2, 2.4.11: el foco no queda tapado por lo que pone el autor)."""
    base, _ = site
    ctx = browser.new_context(viewport={"width": 390, "height": 844}, locale="es-PE")
    pg = ctx.new_page()
    try:
        go(pg, base)
        bad = pg.evaluate("""async () => {
            const nav = document.getElementById('nav'), out = [];
            for (const a of nav.querySelectorAll('a')) {
              a.focus();
              await new Promise((r) => requestAnimationFrame(() => requestAnimationFrame(r)));
              const n = nav.getBoundingClientRect(), b = a.getBoundingClientRect();
              const left = nav.classList.contains('more-left') && b.left < n.left + 40;
              const right = nav.classList.contains('more-right') && b.right > n.right - 40;
              if (left || right) out.push(`${a.textContent.trim()} ${Math.round(b.left)}-${Math.round(b.right)}`);
            }
            return out; }""")
        assert not bad, bad
    finally:
        ctx.close()


def test_tapping_a_tab_at_the_edge_of_the_phone_tab_row_opens_it(site, browser):
    """Un toque enfoca la pestaña: si eso moviera la fila (lo que se hace para el teclado), el dedo se levantaría sobre la
    pestaña de al lado y el toque no abriría ninguna. Se toca cada pestaña, desde el Resumen, con la fila en su lugar."""
    base, _ = site
    ctx = browser.new_context(viewport={"width": 390, "height": 844}, is_mobile=True, has_touch=True, locale="es-PE")
    pg = ctx.new_page()
    try:
        go(pg, base)
        rutas = pg.eval_on_selector_all("#nav a[data-route]", "as => as.map((a) => a.dataset.route)")
        sin_abrir = []
        for ruta in rutas[1:]:
            go(pg, base)
            pg.locator(f'#nav a[data-route="{ruta}"]').click()
            pg.wait_for_timeout(300)
            if not pg.url.split("#/")[-1].startswith(ruta):
                sin_abrir.append(f"{ruta} → {pg.url}")
        assert not sin_abrir, sin_abrir
    finally:
        ctx.close()


def test_boletin_more_menu_closes_on_a_tap_outside_and_on_escape(site, browser, bol):
    """«Más» se abre encima de lo que sigue (en un teléfono, el botón «Cómo se usa esta pestaña»). El barrido lo encontró
    abierto tapando ese botón: no se cerraba sino volviendo a tocar «Más». Se cierra al tocar fuera y con Escape, y
    Escape devuelve el foco a «Más»; un toque dentro (un enlace del menú) no lo cierra antes de tiempo."""
    ctx, pg = _bol_page(browser, site, bol, viewport={"width": 390, "height": 844})
    try:
        more = pg.locator("details.bol-more-act")
        more.locator("summary").click()
        expect(more).to_have_attribute("open", "")
        more.locator("div").dispatch_event("click")
        expect(more).to_have_attribute("open", "")
        pg.locator("main h1").first.click()
        expect(more).not_to_have_attribute("open", "")
        more.locator("summary").click()
        pg.keyboard.press("Escape")
        expect(more).not_to_have_attribute("open", "")
        assert pg.evaluate("document.activeElement.matches('.bol-more-act > summary')")
        # Abierto, no ensancha la página: colgado de su botón salía 9 px de la pantalla a 390.
        for w in (390, 320):
            pg.set_viewport_size({"width": w, "height": 844})
            more.locator("summary").click()
            assert pg.evaluate("document.documentElement.scrollWidth <= innerWidth"), f"a {w} px, «Más» sale de la pantalla"
            pg.keyboard.press("Escape")
    finally:
        ctx.close()


def test_metodologia_lists_every_source_with_search_and_tab_filter(site, page):
    """La lista completa de fuentes: todas las del catálogo publicado, el buscador (sin tildes ni mayúsculas), el filtro
    por pestaña y el enlace «Ver las fuentes del Boletín»."""
    base, root = site
    doc = json.loads((root / "data" / "catalogo-fuentes.json").read_text(encoding="utf-8"))
    go(page, base, "metodologia")
    rows = page.locator("#src-all tr[data-fuente]")
    expect(rows).to_have_count(len(doc["sources"]), timeout=10000)
    expect(page.locator("#src-n")).to_contain_text(f"{doc['total']} fuentes")
    alertas = page.locator(".src-g[data-group=alertas]")
    expect(alertas.locator("table")).to_be_hidden()
    alertas.locator("summary").click()
    expect(alertas.locator("tr[data-fuente=usgs-sismos]")).to_be_visible()
    page.fill("#src-q", "VOLCANOLOGICOS")
    expect(page.locator("#src-n")).to_contain_text("Ninguna fuente coincide")
    page.fill("#src-q", "vulcanologicos")  # el nombre lleva tilde
    expect(page.locator("tr[data-fuente=igp-cenvul-boletines]")).to_be_visible()
    expect(page.locator("tr[data-fuente=usgs-sismos]")).to_be_hidden()
    page.fill("#src-q", "")
    want = {s["id"] for s in doc["sources"] if "boletin" in s["views"]}
    page.evaluate("location.hash = '#/metodologia?fuentes=boletin'")
    expect(page.locator("#src-v")).to_have_value("boletin", timeout=10000)
    shown = page.locator("#src-all tr[data-fuente]:not([hidden])")
    expect(shown).to_have_count(len(want))
    assert {shown.nth(k).get_attribute("data-fuente") for k in range(len(want))} == want
    expect(page.locator("tr[data-fuente=senamhi-lluvias]")).to_be_visible()
    # El párrafo del Tablero abre la lista con sus fuentes, y dice que hay dos páginas que no piden cuenta.
    page.locator("a[href='#/metodologia?fuentes=tablero']").click()
    expect(page.locator("#src-v")).to_have_value("tablero", timeout=10000)
    expect(page.locator("tr[data-fuente=mtc-vias]")).to_be_visible()
    expect(page.locator("tr[data-fuente=senamhi-lluvias]")).to_be_hidden()
    assert page.locator("main a[href^='tablero/#/publico/']").count() == 2 * page.locator("#admin-link").count()
