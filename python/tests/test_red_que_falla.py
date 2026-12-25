"""Una red que se corta un segundo no deja el sitio muerto ni hace pasar una falla por falta de datos.

Los tres casos los halló el recorrido automático (``tools/rondas``) el 25-12-2026: si ``dashboard.json`` no llegaba la
primera vez, las pestañas cambiaban la dirección y no la página; si faltaba otro archivo, varias vistas no decían nada o
decían «Sin datos observados para este periodo».
"""

import re

import pytest

from test_browser import browser, expect, go, site  # noqa: F401 — fixtures

pytestmark = pytest.mark.browser


@pytest.fixture
def pagina(browser):  # noqa: F811
    ctx = browser.new_context(viewport={"width": 1280, "height": 900}, locale="es-PE")
    yield ctx.new_page()
    ctx.close()


def _falla(page, archivo: str, veces: int) -> list:
    """Corta las primeras ``veces`` peticiones de un archivo; las demás llegan. Devuelve la lista de peticiones."""
    pedidos: list = []

    def corta(r):
        pedidos.append(r.request.url)
        (r.abort if len(pedidos) <= veces else r.continue_)()

    page.route(re.compile(re.escape(archivo)), corta)
    return pedidos


def test_el_boton_revive_el_sitio_en_la_pestana_pedida(site, pagina):  # noqa: F811
    base, _ = site
    pedidos = _falla(pagina, "data/dashboard.json", 1)
    pagina.goto(f"{base}#/historia")
    boton = pagina.locator("#boot-retry")
    boton.wait_for()
    expect(pagina.locator('#nav a[aria-current="page"]')).to_have_attribute("data-route", "historia")
    boton.click()
    expect(pagina).to_have_title(re.compile("Historia"), timeout=15000)
    assert len(pedidos) == 2


def test_tocar_otra_pestana_tambien_reintenta_y_abre_esa(site, pagina):  # noqa: F811
    base, _ = site
    _falla(pagina, "data/dashboard.json", 1)
    pagina.goto(f"{base}#/")
    pagina.locator("#boot-retry").wait_for()
    pagina.evaluate("location.hash = '#/datos'")
    expect(pagina).to_have_title(re.compile("Datos"), timeout=15000)


def test_reintenta_sola_y_dice_cuando_fue_el_ultimo_intento(site, pagina):  # noqa: F811
    base, _ = site
    pagina.clock.install()
    _falla(pagina, "data/dashboard.json", 2)
    pagina.goto(f"{base}#/")
    pagina.locator("#boot-retry").wait_for()
    pagina.clock.run_for(5000)
    expect(pagina.locator("#boot-note")).to_contain_text("Todavía no responde")
    pagina.clock.run_for(10000)
    expect(pagina.locator(".hero")).to_have_count(1, timeout=15000)


@pytest.mark.parametrize("ruta,archivo,nombre", [("noticias", "news/clusters.json", "noticias de los medios"), ("oceano", "data/weekly.json", "temperaturas semanales del mar")])
def test_un_archivo_que_no_llega_se_dice_y_se_reintenta(site, pagina, ruta, archivo, nombre):  # noqa: F811
    base, _ = site
    # weekly.json lo piden varios gráficos a la vez: se cortan todos los de la primera pasada.
    pedidos: list = []
    corta = {"si": True}

    def maneja(r):
        pedidos.append(1)
        (r.abort if corta["si"] else r.continue_)()

    pagina.route(re.compile(re.escape(archivo)), maneja)
    go(pagina, base, ruta)
    franja = pagina.locator("#banner .notice-warn", has_text="No llegó una parte de los datos")
    expect(franja).to_contain_text(nombre)
    expect(franja).to_contain_text("no porque no haya datos")
    corta["si"] = False
    pagina.locator("#data-retry").click()
    expect(franja).to_have_count(0)
    assert len(pedidos) >= 2


def test_sin_fallas_la_franja_no_aparece(site, pagina):  # noqa: F811
    base, _ = site
    for r in ("noticias", "oceano", "boletin"):
        go(pagina, base, r)
        expect(pagina.locator("#data-retry")).to_have_count(0)
