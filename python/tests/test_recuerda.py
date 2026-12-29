"""Lo que el sitio dice que recuerda (28-12-2026): el lugar de «Mi zona» frente al de ejemplo del tutorial, el progreso del
tutorial con dos pestañas, y el tema, el tutorial y el lugar en un navegador que no deja guardar."""

from __future__ import annotations

import pytest

from tests.test_browser import browser, go, site  # noqa: F401  (fixtures compartidas)

pytestmark = pytest.mark.browser

expect = pytest.importorskip("playwright.sync_api").expect

SU_LUGAR = "localStorage.getItem('enso-mi-zona')"
NO_GUARDA = {
    "bloqueado": "Object.defineProperty(window, 'localStorage', { get() { throw new DOMException('no', 'SecurityError'); } });",
    "lleno": "Storage.prototype.setItem = () => { throw new DOMException('lleno', 'QuotaExceededError'); };",
}


@pytest.fixture
def ctx(browser):  # noqa: F811
    c = browser.new_context(viewport={"width": 1280, "height": 900}, locale="es-PE", reduced_motion="reduce")
    c.set_default_timeout(20000)
    yield c
    c.close()


def _menu(pg):
    pg.locator("#help-btn").click()
    return pg.locator("#tour-dialog")


def _paso(pg, texto):
    pop = pg.locator(".tour-pop")
    expect(pop.locator(".tour-count")).to_contain_text(texto, timeout=30000)
    expect(pop).to_have_attribute("data-state", "ready", timeout=30000)
    return pop


def _elige_paita(pg, base):
    go(pg, base, "zona")
    pg.locator("#zn-dep").select_option("20")
    pg.locator("#zn-prov").select_option("2005")
    expect(pg.locator("#zn-msg")).to_contain_text("Paita, Piura · provincia.")
    assert pg.evaluate(SU_LUGAR) == "2005"


def test_the_example_place_of_the_tour_never_replaces_the_persons_place(site, ctx):  # noqa: F811
    """Al cerrar el recorrido y volver con «Atrás» (o recargar) quedaba guardado Comas, el lugar de ejemplo."""
    base, _ = site
    pg = ctx.new_page()
    _elige_paita(pg, base)
    go(pg, base, "costero")
    _menu(pg).locator(".tour-menu [data-mode='zona']").click()
    _paso(pg, "paso 1 de 5")
    msg = pg.locator("#zn-msg")
    pg.keyboard.press("Escape")
    expect(pg.locator(".tour-pop")).to_have_count(0)
    go(pg, base, "costero")
    pg.go_back()
    expect(msg).to_contain_text("Comas, Lima, Lima")
    expect(pg.locator("#zn-hoy")).to_be_visible()
    assert pg.evaluate(SU_LUGAR) == "2005"
    pg.reload()
    expect(msg).to_contain_text("Comas, Lima, Lima · distrito. Es el ejemplo del tutorial: no se guarda como su lugar.")
    expect(pg.locator("#zn-hoy")).to_be_visible()
    assert pg.evaluate(SU_LUGAR) == "2005"
    go(pg, base)
    expect(pg.locator("#mine-h")).to_have_text("Su lugar: Paita, Piura")


def test_a_place_chosen_during_the_tour_is_kept_even_if_it_is_the_example(site, ctx):  # noqa: F811
    """Lo que se elegía con el recorrido abierto no se guardaba. Quien vive en el distrito de ejemplo también lo puede elegir."""
    base, _ = site
    pg = ctx.new_page()
    go(pg, base, "costero")
    _menu(pg).locator(".tour-menu [data-mode='zona']").click()
    _paso(pg, "paso 1 de 5")
    assert pg.evaluate(SU_LUGAR) is None
    msg = pg.locator("#zn-msg")
    pg.locator("#zn-dist").select_option("")
    expect(msg).to_contain_text("Lima, Lima · provincia.")
    assert pg.evaluate(SU_LUGAR) == "1501"
    pg.locator("#zn-dist").select_option("150110")
    expect(msg).to_contain_text("Comas, Lima, Lima · distrito.")
    expect(msg).not_to_contain_text("ejemplo")
    assert pg.evaluate(SU_LUGAR) == "150110"
    expect(pg.locator(".tour-pop")).to_have_count(1)  # el recorrido sigue abierto


def test_two_tabs_keep_each_others_finished_tours(site, ctx):  # noqa: F811
    """Cada pestaña guardaba su propia lista de recorridos completados encima de la otra."""
    base, _ = site
    a, b = ctx.new_page(), ctx.new_page()
    for pg in (a, b):
        go(pg, base, "costero")
    for pg, recorrido in ((a, "zona"), (b, "datos")):
        pg.bring_to_front()
        _menu(pg).locator(f".tour-menu [data-mode='{recorrido}']").click()
        while pg.locator(".tour-pop").count():
            pop = pg.locator(".tour-pop")
            expect(pop).to_have_attribute("data-state", "ready", timeout=30000)
            pop.locator("[data-act='next']:visible, [data-act='pill-next']:visible").first.click()
    for pg in (a, b):
        pg.bring_to_front()
        dlg = _menu(pg)
        expect(dlg.locator(".tour-menu li:has(.done) [data-mode]")).to_have_count(2)
        assert {x.get_attribute("data-mode") for x in dlg.locator(".tour-menu li:has(.done) [data-mode]").all()} == {"zona", "datos"}


@pytest.mark.parametrize("roto", NO_GUARDA.values(), ids=NO_GUARDA)
def test_nothing_is_promised_where_it_cannot_be_saved_and_the_theme_says_it_once(site, ctx, roto):  # noqa: F811
    base, _ = site
    ctx.add_init_script(roto)
    pg = ctx.new_page()
    errors = []
    pg.on("pageerror", lambda e: errors.append(str(e)))
    go(pg, base)
    expect(pg.locator(".mine-cta")).to_contain_text("Este navegador no deja guardarlo: tendrá que elegirlo en cada visita.")
    expect(_menu(pg)).to_contain_text("este navegador no deja guardar el progreso: vale hasta que cierre o recargue la página.")
    pg.keyboard.press("Escape")
    aviso = pg.get_by_role("status").filter(has_text="no deja guardar el tema")
    expect(aviso).to_have_count(0)
    pg.locator("#theme-btn").press("Enter")
    assert pg.evaluate("document.documentElement.dataset.theme") == "dark"
    expect(aviso).to_have_text("Este navegador no deja guardar el tema: vale hasta que cierre o recargue la página.")
    expect(aviso).to_be_in_viewport(ratio=1)
    boton, nota = pg.locator("#theme-btn").bounding_box(), aviso.bounding_box()
    assert nota["x"] <= boton["x"] and boton["x"] + boton["width"] <= nota["x"] + nota["width"], "la nota no está bajo su botón"
    assert 0 <= nota["y"] - (boton["y"] + boton["height"]) <= 24
    pg.keyboard.press("Tab")  # quien usa el teclado también la quita
    expect(aviso).to_have_count(0)
    pg.locator("#theme-btn").click()
    assert pg.evaluate("document.documentElement.dataset.theme") == "light"
    expect(aviso).to_have_count(0)
    pg.locator("#theme-btn").click()
    expect(aviso).to_have_count(0)
    assert not errors, errors


def test_where_it_can_be_saved_nothing_says_otherwise(site, ctx):  # noqa: F811
    base, _ = site
    pg = ctx.new_page()
    go(pg, base)
    pg.locator("#theme-btn").click()
    assert pg.evaluate("localStorage.getItem('enso-theme')") == "dark"
    expect(pg.get_by_text("no deja guardar")).to_have_count(0)  # antes de otro toque, que quitaría la nota
    expect(_menu(pg)).to_contain_text("el progreso se guarda en este navegador.")
    expect(pg.get_by_text("no deja guardar")).to_have_count(0)
