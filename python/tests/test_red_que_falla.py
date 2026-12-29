"""Una red que se corta un segundo no deja el sitio muerto ni hace pasar una falla por falta de datos.

Los halló el recorrido automático (``tools/rondas``) el 25-12-2026: si ``dashboard.json`` no llegaba la primera vez, las
pestañas cambiaban la dirección y no la página; si faltaba otro archivo, varias vistas no decían nada o decían «Sin datos
observados para este periodo». Los del final los halló la revisión de ese arreglo.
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


def test_mientras_reintenta_lo_dice(site, pagina):  # noqa: F811
    base, _ = site
    pedidos: list = []

    def primera_no_y_la_segunda_queda_abierta(r):
        pedidos.append(1)
        if len(pedidos) == 1:
            r.abort()

    pagina.route("**/data/dashboard.json*", primera_no_y_la_segunda_queda_abierta)
    pagina.goto(f"{base}#/", wait_until="commit")
    pagina.locator("#boot-retry").click()
    expect(pagina.locator("#boot-note")).to_have_text("Intentando de nuevo…")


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


FRANJA = "#banner .notice-warn:has(#data-retry)"


def test_un_corte_de_un_segundo_se_resuelve_solo(site, pagina):  # noqa: F811
    """Solo falla la primera petición: se pide otra vez y el gráfico sale completo, sin franja."""
    base, _ = site
    pedidos = _falla(pagina, "data/weekly.json", 1)
    go(pagina, base, "oceano")
    assert len(pedidos) == 2, pedidos
    expect(pagina.locator(FRANJA)).to_have_count(0)
    assert pagina.evaluate("import('./assets/js/app.js').then((m) => m.S.files['weekly.json'].publicationId === m.S.pub)")


def test_la_franja_queda_aunque_otra_lectura_llegue_y_se_va_al_cambiar_de_pestana(site, pagina):  # noqa: F811
    """El gráfico que se quedó sin el archivo no se dibuja solo: la franja no puede irse porque otra lectura sí llegó."""
    base, _ = site
    _falla(pagina, "data/weekly.json", 2)
    go(pagina, base, "oceano")
    expect(pagina.locator(FRANJA)).to_have_count(1)
    pagina.evaluate("import('./assets/js/app.js').then((m) => m.load('weekly.json'))")
    expect(pagina.locator(FRANJA)).to_have_count(1)
    go(pagina, base, "metodologia")
    expect(pagina.locator(FRANJA)).to_have_count(0)


def test_salir_antes_de_que_falle_no_lleva_la_franja_a_la_otra_pestana(site, pagina):  # noqa: F811
    """Los gráficos de Océano piden el archivo uno tras otro: al salir, los que faltan ya no lo piden."""
    base, _ = site
    abiertas: list = []
    salio = {"si": False}

    def maneja(r):
        if salio["si"]:
            r.abort()
        else:
            abiertas.append(r)

    pagina.route(re.compile(r"data/weekly\.json"), maneja)
    pagina.goto(f"{base}#/oceano", wait_until="commit")
    expect(pagina).to_have_title(re.compile("Océano"), timeout=15000)
    for _i in range(100):
        if abiertas:
            break
        pagina.wait_for_timeout(50)
    pagina.evaluate("location.hash = '#/metodologia'")
    expect(pagina).to_have_title(re.compile("Metodología"), timeout=15000)
    salio["si"] = True
    for r in abiertas:
        r.abort()
    pagina.wait_for_timeout(2500)
    expect(pagina.locator(FRANJA)).to_have_count(0)


@pytest.mark.parametrize("ruta, titulo, primero, segundos", [
    ("metodologia", "Metodología", "data/sources.json", "data/(run-report|catalogo-fuentes).json"),
    ("zona", "Mi zona", "assets/historico/resumen.json", "data/(feed|escenario-distritos).json"),
    ("zona?area=20", "Mi zona", "data/feed.json", "assets/historico/eventos.json"),  # la historia se pide después de lo de hoy
])
def test_lo_que_una_vista_pide_despues_de_irse_no_le_falta_a_la_otra(site, pagina, ruta, titulo, primero, segundos):  # noqa: F811
    """La vista espera un archivo y luego pide otro. Si la persona se va en el medio y el segundo falla, a la pestaña
    nueva, que no lo usa, no le falta nada (lo halló la revisión automática del PR 264)."""
    base, _ = site
    espera: list = []
    pagina.route(re.compile(re.escape(primero)), lambda r: espera.append(r))
    pagina.route(re.compile(segundos.replace(".", r"\.")), lambda r: r.abort())
    pagina.goto(f"{base}#/{ruta}", wait_until="commit")
    expect(pagina).to_have_title(re.compile(titulo), timeout=15000)
    for _i in range(100):
        if espera:
            break
        pagina.wait_for_timeout(50)
    assert espera, f"{ruta} no pidió {primero}"
    pagina.evaluate("location.hash = '#/costero'")
    expect(pagina).to_have_title(re.compile("Costero"), timeout=15000)
    for r in espera:
        r.continue_()
    pagina.wait_for_timeout(2500)
    expect(pagina.locator(FRANJA)).to_have_count(0)


def test_una_publicacion_vacia_no_se_pide_sin_parar(site, pagina):  # noqa: F811
    base, _ = site
    pedidos: list = []
    pagina.route("**/data/dashboard.json*", lambda r: (pedidos.append(1), r.fulfill(status=200, content_type="application/json", body="null")))
    pagina.goto(f"{base}#/")
    pagina.locator("#boot-retry").wait_for()
    pagina.wait_for_timeout(1500)
    assert len(pedidos) == 1, f"{len(pedidos)} peticiones"


def test_un_servidor_que_no_contesta_no_deja_la_pagina_cargando(site, pagina):  # noqa: F811
    base, _ = site
    pagina.clock.install()
    pagina.route("**/data/dashboard.json*", lambda r: None)  # la petición queda abierta
    pagina.goto(f"{base}#/", wait_until="commit")
    pagina.locator("#nav a").first.wait_for()
    pagina.clock.run_for(19000)
    assert not pagina.locator("#boot-retry").count()
    pagina.clock.run_for(2000)
    pagina.locator("#boot-retry").wait_for(timeout=5000)


def test_sin_fallas_la_franja_no_aparece(site, pagina):  # noqa: F811
    base, _ = site
    for r in ("noticias", "oceano", "boletin"):
        go(pagina, base, r)
        expect(pagina.locator("#data-retry")).to_have_count(0)
