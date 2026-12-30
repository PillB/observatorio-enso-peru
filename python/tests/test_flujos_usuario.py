"""Recorridos de uso de principio a fin (docs/maquinas-de-estado.md, «Simulación de uso»): la primera visita, la
vuelta al día siguiente, a la semana y al mes, la pestaña que queda abierta de un día para otro y la suscripción por
correo desde el formulario hasta la baja. Después de cada paso se recorren las pestañas y se comprueba que todas dicen
lo mismo: la misma publicación, el mismo estado oficial, el mismo ICEN y la misma antigüedad.

Cada prueba reproduce un estado errado que se encontró al simular (E20–E23) y falla con el código de antes:

- E20: con la publicación de hace 8 días, la franja decía «8 días sin actualizarse» y el panel de vigencia «Al día».
- E21: una pestaña abierta de un día para otro no se enteraba de la publicación nueva ni de su antigüedad.
- E22: Mi zona mostraba el ICEN como «4,5 °C (2026-09)» y Resumen como «+4,50 °C», setiembre 2026.
- E23: tras confirmar o darse de baja, la clave del correo quedaba en la dirección: al recargar volvía a pedir
  «Falta un paso: confirme…», y quien copiaba el enlace de la barra copiaba la baja de esa persona.
- E25: Memoria, al llegar su catálogo con la persona ya en otra pestaña, volvía a escribir «#/memoria» en la barra.
"""

from __future__ import annotations

import json
import os
import re
import socket
import subprocess
import time
from datetime import datetime, timedelta
from pathlib import Path

import pytest

from tests.test_browser import PIN_VIEWS, browser, site  # noqa: F401  (fixtures compartidas)

pytestmark = pytest.mark.browser

pw = pytest.importorskip("playwright.sync_api")
expect = pw.expect

JS = Path(__file__).parent / "js"
# Todas las pestañas de la barra, y Mi zona con un lugar (Piura).
TABS = ["", "boletin", "costero", "pacifico", "oceano", "mapa", "historia", "memoria", "zona?area=20", "noticias",
        "datos", "metodologia", "asistente"]
# Sin analítica: las pruebas no suman visitas a nada.
NO_TRACK = "try { localStorage.setItem('enso-medicion-no', '1'); } catch (e) {}"


def _ctx(browser, **kw):
    ctx = browser.new_context(viewport={"width": 1280, "height": 900}, locale="es-PE", reduced_motion="reduce", **kw)
    ctx.add_init_script(PIN_VIEWS + NO_TRACK)
    return ctx


def _page(ctx):
    pg = ctx.new_page()
    pg.errors = []
    pg.on("pageerror", lambda e: pg.errors.append(str(e)))
    pg.on("console", lambda m: pg.errors.append(m.text) if m.type == "error" and "Failed to load resource" not in m.text else None)
    return pg


def _open(pg, base, route):
    pg.goto(f"{base}#/{route}")
    expect(pg.locator("main h1")).to_have_count(1, timeout=20000)
    expect(pg.locator("main #bol-root .skeleton, main .zn-body .skeleton")).to_have_count(0, timeout=20000)


def _dash(root: Path) -> dict:
    return json.loads((root / "data" / "dashboard.json").read_text(encoding="utf-8"))


def _icen(dash: dict) -> str:
    """El ICEN oficial como lo escribe el sitio (lib/format.js fmtValue): signo, dos decimales, coma, «°C»."""
    v = dash["series"]["icen"]["latest"]["value"]
    s = "+" if v > 0 else "−" if v < 0 else ""
    return f"{s}{abs(v):.2f}".replace(".", ",") + " °C"


def test_every_tab_agrees_on_the_publication_and_the_official_state(site, browser):
    """Primera visita: cada pestaña dice la misma publicación al pie; el estado del ENFEN es el mismo en Resumen,
    El Niño Costero y Boletín, y el ICEN oficial el mismo en Resumen, El Niño Costero y Mi zona (E22)."""
    base, root = site
    dash = _dash(root)
    status = dash["official"]["enfen"]["status"]
    icen = _icen(dash)
    ctx = _ctx(browser)
    try:
        pg = _page(ctx)
        seen = {}
        for tab in TABS:
            _open(pg, base, tab)
            seen[tab] = pg.locator("#pub-info").inner_text()
            # El valor grande de una tarjeta separa la unidad con un espacio fino (U+202F); el texto corrido, con uno normal.
            text = re.sub(r"[\u00a0\u202f]", " ", pg.locator("main").inner_text())
            if tab in ("", "costero", "boletin"):
                assert status in text, f"#/{tab} no dice «{status}»"
            if tab in ("", "costero"):
                assert icen in text, f"#/{tab} no muestra el ICEN {icen}"
            if tab.startswith("zona"):
                expect(pg.locator("main")).to_contain_text(f"Último ICEN publicado: {icen}", timeout=20000)
        assert len(set(seen.values())) == 1, seen
        assert dash["publicationId"] in next(iter(seen.values()))
        assert not pg.errors, pg.errors
    finally:
        ctx.close()


def _visit_at(browser, base, when: datetime, state=None):
    ctx = _ctx(browser, storage_state=state) if state else _ctx(browser)
    pg = _page(ctx)
    pg.clock.install(time=when)
    return ctx, pg


def test_leaving_memoria_before_its_catalog_arrives_keeps_the_new_tab(site, browser):
    """E25: Memoria de desastres, al llegar su catálogo, escribía su estado en la dirección aunque la persona ya se
    hubiera ido a otra pestaña: la barra volvía a «#/memoria» con Mi zona en pantalla, y recargar o copiar el enlace
    llevaba a Memoria. En CI, con el catálogo lento, Mi zona llegó a quedarse con el texto de Memoria."""
    base, _ = site
    ctx = _ctx(browser)
    try:
        pg = _page(ctx)
        held = []  # el catálogo se retiene hasta que la persona ya esté en Mi zona
        pg.route(re.compile(r".*/eventos\.json.*"), lambda r: held.append(r))
        pg.goto(f"{base}#/memoria")
        expect(pg.locator("#hz-root")).to_have_count(1)
        pg.wait_for_timeout(300)
        assert held, "Memoria no pidió su catálogo"
        pg.goto(f"{base}#/zona?area=20")
        expect(pg.locator("main h1")).to_contain_text("en mi lugar")
        # Mi zona comparte el catálogo con Memoria: al soltarlo, las dos terminan de montarse, Memoria ya sin pantalla.
        for r in held:
            r.continue_()
        pg.unroute(re.compile(r".*/eventos\.json.*"))
        expect(pg.locator("main")).to_contain_text("Último ICEN publicado", timeout=20000)
        pg.wait_for_timeout(3000)  # más que lo que tarda el reparto A/B que Memoria espera (1,2 s)
        assert pg.evaluate("location.hash") == "#/zona?area=20"
        pg.reload()
        expect(pg.locator("main")).to_contain_text("Último ICEN publicado", timeout=20000)
        expect(pg.locator("#hz-root")).to_have_count(0)
        assert not pg.errors, pg.errors
    finally:
        ctx.close()


# Retiene los «hashchange» de window mientras ``__holdHash`` sea verdadero y los entrega con ``__releaseHash()``: así
# una prueba puede abrir a voluntad el hueco entre el cambio de dirección y la reacción del enrutador. (Un oyente en
# captura sobre window no sirve: en Chromium corre después de los oyentes normales de window.)
HOLD_HASHCHANGE = """(() => {
  const add = window.addEventListener.bind(window);
  const queue = [];
  const wrapped = [];
  window.__holdHash = false;
  window.__releaseHash = () => { window.__holdHash = false; for (const e of queue.splice(0)) for (const f of wrapped) f(e); };
  window.addEventListener = function (type, fn, opts) {
    if (type !== 'hashchange') return add(type, fn, opts);
    const f = (e) => (typeof fn === 'function' ? fn.call(window, e) : fn.handleEvent(e));
    wrapped.push(f);
    return add(type, (e) => { if (window.__holdHash) { if (!queue.includes(e)) queue.push(e); } else f(e); }, opts);
  };
})();"""


def test_a_view_finishing_late_never_rewrites_another_tabs_address(site, browser):
    """E26: entre el cambio de dirección y el «hashchange» que pinta la pestaña nueva, Memoria terminaba de montarse
    (su vista seguía en el DOM, así que la guarda de E25, ``root.isConnected``, no la paraba) y escribía
    «#/memoria?…» con ``replaceState`` sobre «#/zona?area=20». El ``hashchange`` llegaba después, leía la dirección
    ya reescrita y volvía a pintar Memoria: Mi zona no aparecía nunca. Así fallaron las corridas de publicación del
    11 y del 14 de diciembre de 2026 (48696001895 y 49196205041) y el sitio se quedó en la publicación anterior.

    La carrera se vuelve determinista reteniendo el ``hashchange`` hasta que Memoria terminó de dibujarse."""
    base, _ = site
    ctx = _ctx(browser)
    ctx.add_init_script(HOLD_HASHCHANGE)
    try:
        pg = _page(ctx)
        held = []
        pg.route(re.compile(r".*/eventos\.json.*"), lambda r: held.append(r))
        pg.goto(f"{base}#/memoria")
        expect(pg.locator("#hz-root .skeleton")).to_have_count(1)
        pg.wait_for_timeout(300)
        assert held, "Memoria no pidió su catálogo"
        pg.evaluate("window.__holdHash = true; location.hash = '#/zona?area=20'")
        # El catálogo llega entero; después Memoria espera el reparto A/B de la vista (hasta 1,2 s) y se dibuja. Con el
        # código de antes, ahí reescribía la dirección; con el de ahora, ve que la dirección ya no es suya y no monta.
        # (Sin wait_for_function: la CSP del sitio no permite evaluar texto.)
        with pg.expect_response(re.compile(r".*/eventos\.json.*")) as resp:
            for r in held:
                r.continue_()
        resp.value.finished()
        pg.unroute(re.compile(r".*/eventos\.json.*"))
        pg.wait_for_timeout(3000)
        assert pg.evaluate("location.hash") == "#/zona?area=20", "Memoria reescribió la dirección de otra pestaña"
        # Tampoco se montó con los filtros de Mi zona («?area=20» leído como un lugar de la memoria).
        expect(pg.locator("#hz-root")).to_contain_text("Cargando el catálogo")
        pg.evaluate("window.__releaseHash()")
        expect(pg.locator("main h1")).to_contain_text("en mi lugar", timeout=20000)
        expect(pg.locator("main")).to_contain_text("Último ICEN publicado", timeout=20000)
        expect(pg.locator("#hz-root")).to_have_count(0)
        assert not pg.errors, pg.errors
    finally:
        ctx.close()


def test_going_back_while_memoria_loads_returns_to_the_previous_tab(site, browser):
    """E26 con el botón Atrás: El Niño Costero → Memoria → Atrás mientras llega el catálogo. ``history.back()`` también
    cambia la dirección antes del ``hashchange`` (el evento se encola como tarea, HTML «update document for history
    step application»): Memoria no puede reescribirla en ese hueco. (Desde Mi zona no serviría: Mi zona ya cargó el
    catálogo que comparte con Memoria, y Memoria se monta sin esperar.)"""
    base, _ = site
    ctx = _ctx(browser)
    ctx.add_init_script(HOLD_HASHCHANGE)
    try:
        pg = _page(ctx)
        _open(pg, base, "costero")
        title = pg.locator("main h1").inner_text()
        held = []
        pg.route(re.compile(r".*/eventos\.json.*"), lambda r: held.append(r))
        pg.evaluate("location.hash = '#/memoria'")
        expect(pg.locator("#hz-root .skeleton")).to_have_count(1)
        pg.wait_for_timeout(300)
        assert held, "Memoria no pidió su catálogo"
        pg.evaluate("window.__holdHash = true; history.back()")
        pg.wait_for_timeout(300)
        assert pg.evaluate("location.hash") == "#/costero", "Atrás no volvió a El Niño Costero"
        with pg.expect_response(re.compile(r".*/eventos\.json.*")) as resp:
            for r in held:
                r.continue_()
        resp.value.finished()
        pg.unroute(re.compile(r".*/eventos\.json.*"))
        pg.wait_for_timeout(3000)
        assert pg.evaluate("location.hash") == "#/costero", "Memoria reescribió la dirección al volver atrás"
        pg.evaluate("window.__releaseHash()")
        expect(pg.locator("main h1")).to_have_text(title, timeout=20000)
        expect(pg.locator("#hz-root")).to_have_count(0)
        assert not pg.errors, pg.errors
    finally:
        ctx.close()


def test_a_new_memoria_link_wins_over_the_memoria_that_was_loading(site, browser):
    """E26 dentro de la misma pestaña: Memoria leyó su estado («#/memoria») y espera el reparto A/B (con servidor,
    hasta 1,2 s); en ese hueco la persona sigue un enlace a otra Memoria (el tutorial va a «#/memoria?vista=resumen»,
    el mapa de alertas a «#/memoria?nivel=distrito&area=…»). Mirar solo la pestaña no basta: las dos son «memoria», y
    la vieja escribía su estado sobre el enlace nuevo. La vista escribe solo si la dirección sigue siendo la que vio."""
    base, _ = site
    ctx = _ctx(browser)
    ctx.add_init_script("globalThis.ENSO_BACKEND = true;")
    ctx.add_init_script(HOLD_HASHCHANGE)
    try:
        pg = _page(ctx)
        ab = []
        pg.route(re.compile(r".*/api/ab/defaults.*"), lambda r: ab.append(r))
        pg.route(re.compile(r".*/api/(?!ab/defaults).*"), lambda r: r.fulfill(status=404, body=""))
        with pg.expect_response(re.compile(r".*/eventos\.json.*")) as resp:
            pg.goto(f"{base}#/memoria")
        resp.value.finished()
        pg.wait_for_timeout(500)
        assert ab, "Memoria no esperó el reparto A/B: la prueba no abre el hueco"
        pg.evaluate("window.__holdHash = true; location.hash = '#/memoria?nivel=distrito&area=200104'")
        for r in ab:
            r.fulfill(status=404, body="")
        pg.wait_for_timeout(1500)
        assert pg.evaluate("location.hash") == "#/memoria?nivel=distrito&area=200104", "la Memoria vieja pisó el enlace nuevo"
        pg.evaluate("window.__releaseHash()")
        expect(pg.locator("#hz-root")).to_contain_text("Castilla", timeout=20000)
        assert "area=200104" in pg.evaluate("location.hash")
        assert not pg.errors, pg.errors
    finally:
        ctx.close()


def test_confirming_and_leaving_the_bulletin_before_the_server_answers_keeps_the_new_tab(site, browser):
    """E26 en el Boletín: «Confirmar» en el enlace del correo espera al servidor; quien pasa a Mi zona mientras tanto
    volvía a tener «#/boletin» en la barra cuando llegaba la respuesta (``dropToken``): al recargar o compartir el
    enlace, el Boletín. La respuesta llega con la persona ya en otra pestaña y no toca su dirección."""
    base, _ = site
    ctx = _ctx(browser)
    ctx.add_init_script("globalThis.ENSO_BACKEND = true;")
    try:
        pg = _page(ctx)
        held = []
        pg.route(re.compile(r".*/api/boletin/confirmar.*"), lambda r: held.append(r))
        pg.route(re.compile(r".*/api/(?!boletin/confirmar).*"), lambda r: r.fulfill(status=404, body=""))
        _open(pg, base, "boletin?confirmar=" + "a" * 32)
        pg.locator("#bol-token-go").click()
        pg.wait_for_timeout(300)
        assert held, "el Boletín no llamó al servidor para confirmar"
        _open(pg, base, "zona?area=20")
        for r in held:
            r.fulfill(status=200, content_type="application/json", body='{"ok": true}')
        pg.wait_for_timeout(1000)
        assert pg.evaluate("location.hash") == "#/zona?area=20", "la respuesta del Boletín reescribió la dirección"
        expect(pg.locator("main")).to_contain_text("Último ICEN publicado", timeout=20000)
        assert not pg.errors, pg.errors
    finally:
        ctx.close()


@pytest.mark.parametrize("hours,old", [(1, False), (30, False), (8 * 24, True), (31 * 24, True)], ids=["mismo-dia", "dia-siguiente", "semana", "mes"])
def test_a_returning_visitor_sees_the_same_age_on_every_tab(site, browser, hours, old):
    """Vuelve al día siguiente, a la semana o al mes y el sitio sigue con la misma publicación (la actualización no
    corrió). La franja de arriba, el panel de vigencia y el Boletín tienen que decir lo mismo: o todo está al día, o
    todo dice que la publicación es vieja (E20). Las elecciones de la primera visita (tema, versión) se conservan."""
    base, root = site
    gen = datetime.fromisoformat(_dash(root)["generatedAt"])
    # Primera visita: elige el tema oscuro y la versión B del sitio.
    ctx, pg = _visit_at(browser, base, gen + timedelta(minutes=30))
    try:
        _open(pg, base, "")
        pg.locator("#theme-btn").click()
        pg.locator("#ver-btn").click()
        pg.get_by_role("radio", name=re.compile("Versión B")).check()
        expect(pg.locator("html")).to_have_attribute("data-sitio", "B")
        state = ctx.storage_state()
    finally:
        ctx.close()
    ctx, pg = _visit_at(browser, base, gen + timedelta(hours=hours), state)
    try:
        for tab in ("", "costero", "boletin", "noticias"):
            _open(pg, base, tab)
            expect(pg.locator("html")).to_have_attribute("data-theme", "dark")
            expect(pg.locator("html")).to_have_attribute("data-sitio", "B")
            banner = pg.locator("#banner .notice-warn", has_text="sin actualizarse")
            expect(banner).to_have_count(1 if old else 0)
            if tab in ("", "costero"):
                panel = pg.locator(".fresh-panel")
                expect(panel).to_have_count(1)
                if old:
                    expect(panel).to_have_attribute("data-as-of", "publicacion")
                    expect(panel.locator("summary").first).not_to_contain_text("Al día")
                else:
                    expect(panel).to_have_attribute("data-as-of", "actual")
            if tab == "boletin":
                expect(pg.locator("#bol-main .notice-warn", has_text="la actualización diaria no corrió")).to_have_count(1 if old else 0)
        if old:
            # «8 días», no «8 horas» ni «1 días».
            days = hours // 24
            expect(pg.locator("#banner")).to_contain_text(f"{days} días sin actualizarse")
        assert not pg.errors, pg.errors
    finally:
        ctx.close()


def test_a_tab_left_open_notices_a_new_publication(site, browser):
    """La pantalla del equipo de turno queda abierta toda la noche. Al publicarse otra actualización, la página lo
    dice con un botón (antes seguía con la vieja para siempre) y la antigüedad se recalcula sin recargar (E21)."""
    base, root = site
    dash = _dash(root)
    gen = datetime.fromisoformat(dash["generatedAt"])
    ctx, pg = _visit_at(browser, base, gen + timedelta(hours=30))
    try:
        _open(pg, base, "costero")
        # Nada en vuelo antes de adelantar el reloj: el plazo de cada descarga (20 s, lib/archivo.js) corre con ese
        # reloj, y una descarga lenta se daba por fallada («No llegó una parte de los datos»).
        pg.wait_for_load_state("networkidle")
        expect(pg.locator("#banner .notice")).to_have_count(0)
        # Pasan 8 horas sin publicación nueva: la franja ya dice la antigüedad, sin recargar.
        pg.clock.run_for(8 * 3600 * 1000)
        expect(pg.locator("#banner")).to_contain_text("38 horas sin actualizarse", timeout=10000)
        # Sale otra publicación.
        newer = dict(dash, publicationId="20991231T0000Z-nueva", generatedAt=(gen + timedelta(hours=38)).isoformat())
        pg.route(re.compile(r".*/data/dashboard\.json.*"), lambda r: r.fulfill(json=newer))
        pg.clock.run_for(16 * 60 * 1000)
        notice = pg.locator("#banner .notice-info", has_text="Hay una actualización más reciente")
        expect(notice).to_have_count(1, timeout=10000)
        expect(pg.locator("#banner .notice-warn")).to_have_count(0)  # la vieja ya no es «la publicación»
        pg.unroute(re.compile(r".*/data/dashboard\.json.*"))
        with pg.expect_navigation():
            notice.get_by_role("button", name="Ver los datos nuevos").click()
        expect(pg.locator("main h1")).to_have_count(1, timeout=20000)
        assert not pg.errors, pg.errors
    finally:
        ctx.close()


def test_the_daily_visitor_returns_to_their_place_in_one_click(site, browser):
    """Uso diario: quien mira su lugar cada día lo elegía de nuevo cada vez (departamento, provincia, distrito: tres
    listas). Ahora, al volver a Mi zona, su último lugar está a un clic, sin abrirse solo (E24). El lugar de ejemplo
    del tutorial no reemplaza al suyo, y «Olvidarlo» lo borra."""
    base, _ = site
    ctx = _ctx(browser)
    try:
        pg = _page(ctx)
        _open(pg, base, "zona")
        pg.locator("#zn-dep").select_option("20")
        expect(pg.locator("#zn-msg")).to_contain_text("Piura · departamento", timeout=20000)
        state = ctx.storage_state()
    finally:
        ctx.close()
    ctx = _ctx(browser, storage_state=state)
    try:
        pg = _page(ctx)
        _open(pg, base, "zona")
        last = pg.locator("#zn-last")
        expect(last).to_have_text("Volver a Piura", timeout=20000)
        assert "area=" not in pg.url  # no se abre solo
        last.click()
        expect(pg.locator("#zn-msg")).to_contain_text("Piura · departamento", timeout=20000)
        # El lugar de ejemplo del tutorial (el recorrido de verdad, en test_recuerda.py) no cambia el lugar guardado.
        pg.evaluate("location.hash = '#/zona?area=150110&ejemplo=1'")
        expect(pg.locator("#zn-msg")).to_contain_text("distrito", timeout=20000)
        assert pg.evaluate("localStorage.getItem('enso-mi-zona')") == "20"
        pg.evaluate("location.hash = '#/zona'")
        pg.locator("#zn-forget").click()
        expect(pg.locator("#zn-last")).to_have_count(0)
        assert pg.evaluate("localStorage.getItem('enso-mi-zona')") is None
        assert not pg.errors, pg.errors
    finally:
        ctx.close()


# --- Suscripción por correo, con las Functions reales (python/tests/js/dev-server.mjs) ---------------------------

def _free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


@pytest.fixture
def backend(request):
    """Uno por prueba: el servicio acepta cinco suscripciones al día por conexión, y aquí todas salen de la misma."""
    d = request.config.getoption("--site-dir")
    if not d:
        pytest.skip("requiere --site-dir")
    node = os.environ.get("NODE") or "node"
    port = _free_port()
    env = dict(os.environ, BOLETIN_SECRET="s" * 40, BOLETIN_LIST_TOKEN="l" * 30, BOLETIN_MAIL_WEBHOOK="local",
               BOLETIN_MAIL_WEBHOOK_SECRET="x", SITE_URL=f"http://localhost:{port}/")
    proc = subprocess.Popen([node, str(JS / "dev-server.mjs"), "--site", str(Path(d).resolve()), "--port", str(port)],
                            env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    for _ in range(100):
        try:
            socket.create_connection(("127.0.0.1", port), 0.2).close()
            break
        except OSError:
            time.sleep(0.1)
    yield f"http://localhost:{port}/"
    proc.terminate()
    proc.wait(10)


def _mails(pg, base, email):
    return [m for m in pg.request.get(f"{base}__correos").json() if m["to"] == email]


def _listed(pg, base):
    """La lista que lee n8n: a quién se le manda el boletín."""
    subs = pg.request.get(f"{base}api/boletin/lista", headers={"Authorization": "Bearer " + "l" * 30}).json()["subs"]
    return {s["email"]: s for s in subs}


def _subscribed(pg, base, email):
    """Suscribe y confirma por la API, como lo hacen el formulario y el correo; devuelve sus enlaces."""
    origin = {"Origin": base.rstrip("/")}
    said = pg.request.post(f"{base}api/boletin/suscribir", headers=origin, data={"email": email, "acepto": True, "ms": 4000})
    assert said.status == 202, said.text()
    key = re.search(r"confirmar=([A-Za-z0-9_-]+)", _mails(pg, base, email)[-1]["html"]).group(1)
    assert pg.request.post(f"{base}api/boletin/confirmar", headers=origin, data={"t": key}).ok
    return _listed(pg, base)[email]


def test_erasing_from_preferences_erases_and_an_old_link_says_it_did_not(backend, browser):
    """«Borrar mis datos y darme de baja» borra de verdad, también con dos toques seguidos, y el enlace de una suscripción
    anterior dice que ya no tiene nada que borrar. Lo que dice la página se compara con la lista que lee n8n."""
    base = backend
    ctx = _ctx(browser, base_url=base)
    ctx.add_init_script("globalThis.ENSO_BACKEND = true;")
    try:
        pg = _page(ctx)
        old = _subscribed(pg, base, "eva@example.pe")
        asked = []
        pg.on("request", lambda r: asked.append(r.url) if r.url.endswith("/api/boletin/baja") else None)
        pg.goto(old["preferencias"])
        pg.locator("#bol-token-del").evaluate("b => { b.focus(); b.click(); b.click(); }")
        expect(pg.locator("#bol-token-st")).to_contain_text("se borró su correo")
        expect(pg.locator("#bol-token-st")).to_be_focused()
        assert len(asked) == 1, asked
        assert "preferencias=" not in pg.url, pg.url
        assert "eva@example.pe" not in _listed(pg, base)
        _subscribed(pg, base, "eva@example.pe")
        pg.goto("about:blank")
        pg.goto(old["baja"])
        pg.locator("#bol-token-go").click()
        expect(pg.locator("#bol-token-st")).to_contain_text("ya no tiene una suscripción que borrar")
        expect(pg.locator("#bol-token-st")).not_to_contain_text("No recibirá más")
        assert "eva@example.pe" in _listed(pg, base)
    finally:
        ctx.close()


def _take(pg, held):
    """El pedido retenido, cuando llega: el botón se apaga antes de que el pedido salga."""
    for _ in range(50):
        if held:
            return held.pop()
        pg.wait_for_timeout(100)
    raise AssertionError("el pedido no salió en 5 s")


def test_saving_and_erasing_wait_for_each_other_and_a_failure_is_not_a_done(backend, browser):
    """Mientras se guarda no se puede borrar, y al revés. Si el pedido de borrar falla, o responde algo que no es la API,
    la página no dice que se borró y deja intentar otra vez."""
    ctx = _ctx(browser, base_url=backend)
    ctx.add_init_script("globalThis.ENSO_BACKEND = true;")
    try:
        pg = _page(ctx)
        mine = _subscribed(pg, backend, "iris@example.pe")
        pg.goto(mine["preferencias"])
        save, erase, said = pg.locator("#bol-token-go"), pg.locator("#bol-token-del"), pg.locator("#bol-token-st")
        expect(save).to_be_enabled()
        held = []
        pg.route("**/api/boletin/preferencias", held.append)
        save.click()
        expect(erase).to_be_disabled()
        _take(pg, held).continue_()
        expect(said).to_contain_text("Preferencias guardadas")
        expect(erase).to_be_enabled()
        pg.route("**/api/boletin/baja", held.append)
        for answer, tells in (({"status": 500, "body": '{"ok":false,"error":"Error del servidor."}'}, "Error del servidor."),
                              ({"status": 200, "body": "<p>Aviso de otro programa</p>"}, "no se sabe si el pedido se hizo"), *CAIDAS):
            erase.click()
            expect(save).to_be_disabled()
            expect(erase).to_be_disabled()
            _take(pg, held).fulfill(**answer)
            expect(said).to_contain_text(tells)
            expect(said).not_to_contain_text("se borró")
            expect(erase).to_be_enabled()
            expect(save).to_be_enabled()
        assert "iris@example.pe" in _listed(pg, backend)
    finally:
        ctx.close()


# Lo que llega cuando el servicio no contesta o está apagado (sus palabras de verdad, functions/_lib/boletin-subs.js):
# qué se contesta y qué tiene que leer la persona.
CAIDAS = [({"status": 502, "body": "<p>Bad gateway</p>"}, "no contestó"),
          ({"status": 404, "body": "<p>Página no encontrada</p>"}, "no hay servicio de suscripción en esta dirección"),
          ({"status": 405, "body": "<p>Método no permitido</p>"}, "no hay servicio de suscripción en esta dirección"),
          ({"status": 503, "body": '{"ok":false,"error":"La suscripción por correo todavía no está habilitada."}'}, "no funciona en este momento")]


def test_preferences_that_did_not_load_are_asked_again_and_the_person_can_leave(backend, browser):
    """Un corte al abrir «Cambiar preferencias» decía «No se encontró la suscripción» y dejaba el botón apagado: quien iba a
    darse de baja creía que ya no estaba en la lista. Solo el servicio puede decir que no hay suscripción."""
    ctx = _ctx(browser, base_url=backend)
    ctx.add_init_script("globalThis.ENSO_BACKEND = true;")
    try:
        pg = _page(ctx)
        mine = _subscribed(pg, backend, "olga@example.pe")
        go, said, held = pg.locator("#bol-token-go"), pg.locator("#bol-token-st"), []
        pg.route("**/api/boletin/preferencias?*", held.append)
        pg.goto(mine["preferencias"])
        for answer, tells in CAIDAS:
            _take(pg, held).fulfill(**answer)
            expect(said).to_contain_text(tells)
            expect(said).not_to_contain_text("No se encontró")
            expect(go).to_have_text("Reintentar")
            pg.wait_for_timeout(300)
            assert not held, "la página volvió a preguntar sola"
            go.click()
        _take(pg, held).continue_()
        expect(go).to_have_text("Guardar")
        expect(said).to_have_text("")
        pg.locator("#bol-token-del").click()
        expect(said).to_contain_text("se borró su correo")
        assert "olga@example.pe" not in _listed(pg, backend)
        # Ahora sí lo dice el servicio, y no hay nada que reintentar: quien pulsó «Reintentar» con el teclado queda en el mensaje.
        pg.goto(mine["preferencias"])
        _take(pg, held).fulfill(**CAIDAS[0][0])
        expect(go).to_have_text("Reintentar")
        go.focus()
        pg.keyboard.press("Enter")
        _take(pg, held).continue_()
        expect(said).to_contain_text("No se encontró una suscripción activa")
        expect(go).to_be_disabled()
        expect(said).to_be_focused()
        assert not pg.errors, pg.errors
    finally:
        ctx.close()


def test_a_confirm_link_never_says_done_when_the_service_fails(backend, browser):
    """«Confirmar» con el servicio caído no dice que quedó confirmada, y el mismo enlace sirve después."""
    ctx = _ctx(browser, base_url=backend)
    ctx.add_init_script("globalThis.ENSO_BACKEND = true;")
    try:
        pg, mail = _page(ctx), "ines@example.pe"
        said = pg.request.post(f"{backend}api/boletin/suscribir", headers={"Origin": backend.rstrip("/")}, data={"email": mail, "acepto": True, "ms": 4000})
        assert said.status == 202, said.text()
        go, told, held = pg.locator("#bol-token-go"), pg.locator("#bol-token-st"), []
        pg.route("**/api/boletin/confirmar", held.append)
        pg.goto(re.search(r"https?://[^\"'<> ]*confirmar=[A-Za-z0-9_-]+", _mails(pg, backend, mail)[-1]["html"]).group(0))
        for answer, tells in CAIDAS:
            go.click()
            _take(pg, held).fulfill(**answer)
            expect(told).to_contain_text(tells)
            expect(told).not_to_contain_text(re.compile("confirmada|habilitada"))
            expect(go).to_be_enabled()
        assert mail not in _listed(pg, backend)
        go.click()
        _take(pg, held).continue_()
        expect(told).to_contain_text("Suscripción confirmada")
        assert mail in _listed(pg, backend)
    finally:
        ctx.close()


def test_an_unsubscribe_link_never_says_done_or_impossible_when_the_service_fails(backend, browser):
    """Con el servicio caído o apagado, «Darme de baja» no dice que se hizo ni que no se puede: el enlace sigue sirviendo."""
    ctx = _ctx(browser, base_url=backend)
    ctx.add_init_script("globalThis.ENSO_BACKEND = true;")
    try:
        pg = _page(ctx)
        mine = _subscribed(pg, backend, "raul@example.pe")
        go, said, held = pg.locator("#bol-token-go"), pg.locator("#bol-token-st"), []
        pg.route("**/api/boletin/baja", held.append)
        pg.goto(mine["baja"])
        for answer, tells in CAIDAS:
            go.click()
            _take(pg, held).fulfill(**answer)
            expect(said).to_contain_text(tells)
            expect(said).not_to_contain_text(re.compile("se borró|habilitada|ya no tiene"))
            expect(go).to_be_enabled()
            assert "baja=" in pg.url
        assert "raul@example.pe" in _listed(pg, backend)
        go.click()
        _take(pg, held).continue_()
        expect(said).to_contain_text("se borró su correo")
        assert "raul@example.pe" not in _listed(pg, backend)
    finally:
        ctx.close()


def test_subscribe_confirm_change_to_weekly_and_leave(backend, browser):
    """De la primera visita al Boletín hasta la baja: formulario → correo → «Confirmar» → preferencias (semanal) → baja.
    Tras confirmar y tras la baja, la clave sale de la dirección y al recargar no vuelve a pedir nada (E23)."""
    base = backend
    ctx = _ctx(browser, base_url=base)
    ctx.add_init_script("globalThis.ENSO_BACKEND = true;")
    try:
        pg = _page(ctx)
        _open(pg, base, "boletin")
        form = pg.locator("#bol-sub")
        form.get_by_label(re.compile("correo", re.I)).first.fill("ana@example.pe")
        form.locator("input[name='frecuencia'][value='todo']").check()
        form.locator("input[name='acepto']").check()
        pg.wait_for_timeout(1600)  # el formulario llenado en menos de 1,5 s se toma por un programa
        form.locator("button[type='submit']").click()
        expect(pg.locator("#bol-sub-st")).to_contain_text("Revise ana@example.pe")
        mails = _mails(pg, base, "ana@example.pe")
        assert len(mails) == 1
        link = re.search(r'href="([^"]*#/boletin\?confirmar=[^"]+)"', mails[0]["html"]).group(1)
        pg.goto(link.replace("&amp;", "&"))
        pg.locator("#bol-token-go").click()
        expect(pg.locator("#bol-token-st")).to_contain_text("Suscripción confirmada")
        assert "confirmar=" not in pg.url, pg.url
        pg.reload()
        expect(pg.locator("main h1")).to_have_count(1, timeout=20000)
        expect(pg.locator("#bol-token")).to_have_count(0)
        # Preferencias desde el pie de un boletín (la lista que lee n8n trae el enlace): pasa a «semanal».
        sub = _listed(pg, base)["ana@example.pe"]
        pg.goto(sub["preferencias"])
        weekly = pg.locator("#bol-token-body input[name='frecuencia'][value='semanal']")
        weekly.check()
        pg.locator("#bol-token-go").click()
        expect(pg.locator("#bol-token-st")).to_contain_text("Preferencias guardadas")
        pg.reload()
        expect(pg.locator("#bol-token-body input[name='frecuencia'][value='semanal']")).to_be_checked(timeout=20000)
        # Y la baja.
        pg.goto(sub["baja"])
        pg.locator("#bol-token-go").click()
        expect(pg.locator("#bol-token-st")).to_contain_text("se borró su correo")
        assert "baja=" not in pg.url, pg.url
        assert "ana@example.pe" not in _listed(pg, base)
        assert not [e for e in pg.errors if "api/ab" not in e and "api/uso" not in e], pg.errors
    finally:
        ctx.close()
