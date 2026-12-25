"""Las líneas propias de «Lo que viene» (``tarjetas.js``): que quepan, que se digan bien al fallar y que no pidan nada sin sesión."""

from __future__ import annotations

import subprocess

import pytest
from test_geo_console import _need_node
from test_tablero_pantallas import (  # noqa: F401
    AHORA,
    DESBORDES,
    JS,
    Api,
    _lleno,
    sitio,
)
from test_tablero_publico import _axe

#: 95 letras, lo más largo que admite la guía, con una etiqueta que no debe interpretarse.
TEXTO = "Más casos en 12 distritos, entre ellos Castilla y Piura; puede empezar en <b>5</b>. ${s.length} sedes ahí"
MODULO = "export const tarjeta = (d, s) => d ? { texto: `" + TEXTO + "`, hay: true, enlace: '#/publico/dengue' } : { texto: 'Sin dato: no llegó la proyección', hay: false };"
LISTA = ",".join(f"{{ id: '{i}', titulo: 'Dengue, próx. 4 semanas', documento: '{i}/resumen.json', minutos: 60, carga: () => import('./publico/{i}.js') }}"
                 for i in ("uno", "dos"))


def test_las_reglas_con_node():
    r = subprocess.run([_need_node(), "--test", str(JS / "tablero-avances.test.mjs")], capture_output=True, text=True, timeout=120, check=False)
    assert r.returncode == 0 and "# fail 0" in r.stdout and "# skipped 0" in r.stdout, r.stdout[-4000:] + r.stderr[-1000:]


@pytest.fixture
def abre(sitio):  # noqa: F811
    """abre(navegador, …) → (página, documentos pedidos), con dos tarjetas de prueba. El documento «dos» puede faltar."""
    contextos = []

    def _abre(nav, ancho=1366, alto=768, sesion=True, falta=False):
        from playwright.sync_api import expect

        ctx = nav.new_context(viewport={"width": ancho, "height": alto}, locale="es-PE")
        contextos.append(ctx)
        page, pedidos = ctx.new_page(), []

        def documento(route):
            pedidos.append(route.request.url.split("/tablero/")[1])
            route.fulfill(status=404, body="") if falta and "/dos/" in route.request.url else route.fulfill(json={})

        page.clock.install(time=AHORA)
        page.route("**/api/tablero/**", Api(_lleno(), sesion).atiende)
        page.route("**/js/tablero/tarjetas.js", lambda r: r.fulfill(content_type="text/javascript", body=f"export const TARJETAS = [{LISTA}];"))
        page.route("**/js/tablero/publico/*.js", lambda r: r.fulfill(content_type="text/javascript", body=MODULO))
        page.route("**/tablero/*/resumen.json", documento)
        page.goto(f"{sitio}/tablero/#/viene")
        page.locator(".tb-avances dd" if sesion else "#ingreso:visible").first.wait_for()
        if sesion:
            # Con un selector: `wait_for_function` reintenta con eval, y la política de la página lo prohíbe. Solo fallaba
            # cuando la tarjeta tardaba, y el 25-12-2026 dejó sin publicar un arreglo de «Mi zona».
            expect(page.locator(".tb-avances dd", has_text="Cargando")).to_have_count(0, timeout=30_000)
        return page, pedidos

    yield _abre
    for ctx in contextos:
        ctx.close()


@pytest.mark.browser
@pytest.mark.parametrize("letra", ["browser", "browser_letras_anchas"])
@pytest.mark.parametrize("ancho, alto", [(1366, 768), (1920, 1080)])
def test_un_mal_dia_con_dos_lineas_propias_cabe_en_una_vista(abre, request, letra, ancho, alto):
    page, _ = abre(request.getfixturevalue(letra), ancho, alto)
    assert page.locator(".tb-avances dd").count() == 2
    assert page.evaluate(DESBORDES) == []


@pytest.mark.browser
def test_en_el_telefono_no_ensanchan_y_se_leen_con_lector_de_pantalla(abre, browser):
    page, _ = abre(browser, 390, 844)
    assert page.evaluate("document.documentElement.scrollWidth") <= 390
    page.clock.resume()
    page.evaluate(_axe())
    malos = page.evaluate("axe.run('.tb-avances').then((r) => r.violations.map((v) => v.id))")
    assert malos == []


@pytest.mark.browser
def test_si_falta_un_documento_lo_dice_y_la_otra_linea_sigue(abre, browser):
    page, _ = abre(browser, falta=True)
    bien, falta = page.locator(".tb-avances dd").all_inner_texts()
    assert "puede empezar en <b>5</b>. 3 sedes ahí" in bien and falta == "Sin dato: no llegó la proyección"


@pytest.mark.browser
def test_sin_sesion_no_se_pide_ningun_documento(abre, browser):
    assert abre(browser, sesion=False)[1] == []
