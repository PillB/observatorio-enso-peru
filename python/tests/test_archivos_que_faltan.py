"""Un archivo que no llega, o un servidor que no contesta, se dice donde falta: nunca «no hay», ni otra vista en su lugar.

Los halló el barrido ``perder`` de ``tools/rondas`` el 25-12-2026: abría cada página con cada archivo cortado o abierto
para siempre. «Mi zona» decía que ninguna fuente oficial tenía un aviso cuando no los había podido leer; la memoria
abría el Resumen en vez de las cuencas sin decir nada; y un servidor que no contestaba dejaba el mapa cargando.
"""

import json
import re
import subprocess

import pytest

from test_browser import browser, expect, site  # noqa: F401 — fixtures
from test_geo_console import JS, _need_node


def test_como_se_bajan_los_archivos_con_node():
    r = subprocess.run([_need_node(), "--test", str(JS / "archivo.test.mjs")], capture_output=True, text=True, timeout=120)
    assert r.returncode == 0, r.stdout + r.stderr


@pytest.fixture
def pagina(browser):  # noqa: F811
    ctx = browser.new_context(viewport={"width": 1280, "height": 900}, locale="es-PE")
    ctx.add_init_script("for (const [k, v] of [['enso-vista-memoria', 'resumen'], ['enso-vista-noticias', 'resumen'], "
                        "['enso-vista-boletin', 'mapa'], ['enso-mapa-version', 'A']]) if (!localStorage.getItem(k)) "
                        "localStorage.setItem(k, JSON.stringify({v, chosen: true, at: '2000-01-01'}));")
    yield ctx.new_page()
    ctx.close()


def _corta(page, archivo: str):
    page.route(re.compile(re.escape(archivo)), lambda r: r.abort())


def _cuelga(page, archivo: str) -> list:
    """El servidor acepta la petición y no contesta; ``.pop().continue_()`` la suelta."""
    abiertas: list = []
    page.route(re.compile(re.escape(archivo)), abiertas.append)
    return abiertas


def _dice(page, texto: str):
    """La franja nombra lo que faltó, en palabras de una persona, y ofrece volver a pedirlo."""
    expect(page.locator(".notice:has(#data-retry)")).to_contain_text(texto, timeout=15000)


@pytest.mark.browser
def test_mi_zona_no_dice_que_no_hay_avisos_si_no_los_pudo_leer(site, pagina):  # noqa: F811
    base, _ = site
    _corta(pagina, "data/feed.json")
    pagina.goto(f"{base}#/zona?area=20")
    expect(pagina.locator("#zn-avisos-no")).to_contain_text("No se pudieron leer los avisos oficiales", timeout=15000)
    expect(pagina.locator("main")).not_to_contain_text("Ninguna fuente oficial tiene un aviso")
    _dice(pagina, "avisos oficiales")


@pytest.mark.browser
def test_mi_zona_muestra_la_historia_sin_esperar_a_los_avisos_y_los_pone_cuando_llegan(site, pagina):  # noqa: F811
    base, _ = site
    abiertas = _cuelga(pagina, "data/feed.json")
    pagina.goto(f"{base}#/zona?area=20")
    expect(pagina.locator("#zn-avisos-leyendo")).to_be_visible(timeout=12000)
    expect(pagina.locator("#zn-est")).to_be_visible()  # la historia ya está
    for r in abiertas:
        r.continue_()
    expect(pagina.locator("#zn-avisos-leyendo")).to_have_count(0, timeout=10000)
    expect(pagina.locator("#zn-avisos-no")).to_have_count(0)
    expect(pagina.locator("#zn-hoy")).to_be_visible()


@pytest.mark.browser
@pytest.mark.parametrize("vista,archivo", [("cuencas", "assets/historico/finos.json"), ("puntos", "assets/capas/rios-mapa.json")])
def test_la_memoria_no_cambia_de_vista_sin_decirlo(site, pagina, vista, archivo):  # noqa: F811
    """Lo dice el mapa en su lugar, y solo él: con otro aviso arriba no se sabría cuál «Reintentar» pulsar."""
    base, _ = site
    _corta(pagina, archivo)
    pagina.goto(f"{base}#/memoria?vista={vista}")
    aviso = pagina.locator(".notice:has(#reintentar)")
    expect(aviso).to_contain_text("No llegaron los datos de esta vista.", timeout=15000)
    expect(pagina.locator("#data-retry")).to_have_count(0)
    assert f"vista={vista}" in pagina.url
    pagina.unroute_all()
    aviso.locator("#reintentar").click()
    expect(aviso).to_have_count(0, timeout=20000)
    expect(pagina.locator(f"[data-vista='{vista}']").first).to_have_attribute("aria-pressed", "true")


@pytest.mark.browser
def test_las_noticias_salen_aunque_el_mapa_no_llegue(site, pagina):  # noqa: F811
    base, _ = site
    _corta(pagina, "assets/peru-map.json")
    pagina.goto(f"{base}#/noticias")
    expect(pagina.locator("#alert-map")).to_contain_text("No llegó el mapa de alertas", timeout=15000)
    assert pagina.locator(".feed-item").count() > 0
    _dice(pagina, "mapa del Perú")


@pytest.mark.browser
def test_las_noticias_no_esperan_a_un_mapa_que_no_contesta(site, pagina):  # noqa: F811
    base, _ = site
    _cuelga(pagina, "assets/peru-map.json")
    pagina.goto(f"{base}#/noticias")
    expect(pagina.locator(".feed-item").first).to_be_visible(timeout=12000)


@pytest.mark.browser
def test_el_boletin_no_espera_al_mapa_ni_a_la_suscripcion(site, pagina):  # noqa: F811
    base, _ = site
    abiertas = _cuelga(pagina, "assets/peru-map.json")
    pagina.goto(f"{base}#/boletin")
    expect(pagina.locator("#bol-main")).to_contain_text("El mapa del Perú está tardando", timeout=12000)
    for r in abiertas:
        r.continue_()
    expect(pagina.locator("#bol-main")).not_to_contain_text("está tardando", timeout=10000)
    expect(pagina.locator("#bol-main svg path").first).to_be_attached()


@pytest.mark.browser
def test_la_direccion_de_la_memoria_sin_filtros_lleva_su_vista(site, pagina):  # noqa: F811
    """Una dirección sin nada abre la vista de cada persona: compartida, mostraba otro mapa."""
    base, _ = site
    pagina.goto(f"{base}#/memoria?vista=cuencas")
    pagina.locator('[data-vista="resumen"]').first.click()
    expect(pagina).to_have_url(re.compile(r"#/memoria\?vista=resumen"), timeout=10000)


@pytest.mark.browser
def test_mi_zona_dice_que_fuente_no_respondio(site, pagina):  # noqa: F811
    """La portada ya lo decía; Mi zona afirmaba lo que leyó como si fuera todo."""
    base, root = site
    feed = json.loads((root / "data" / "feed.json").read_text(encoding="utf-8"))
    alertas = next(g for g in feed["groups"] if g["id"] == "alertas")
    alertas["items"] = []
    for s in alertas["sources"]:
        s["ok"] = s["id"] != "senamhi-lluvias"
    pagina.route("**/data/feed.json*", lambda r: r.fulfill(json=feed))
    pagina.goto(f"{base}#/zona?area=20")
    expect(pagina.locator("#zn-avisos-falta")).to_contain_text("Puede faltar alguno", timeout=15000)
    expect(pagina.locator("#zn-avisos-falta")).to_contain_text("fuentes de avisos no respondió")
