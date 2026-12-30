"""La página que quedó abierta de un día para otro, en un navegador. Las reglas, en ``js/tablero-sin-dato.test.mjs``."""

from __future__ import annotations

import copy

import pytest
from test_tablero_pantallas import abre, sitio  # noqa: F401
from test_tablero_personal import dia_real  # noqa: F401

expect = pytest.importorskip("playwright.sync_api").expect
pytestmark = pytest.mark.browser


def test_una_pagina_abierta_desde_ayer_vuelve_sola_y_mientras_tanto_dice_que_decia(abre, dia_real):  # noqa: F811
    """La captura del 30 de diciembre: cinco «s/d» con el tablero funcionando, porque la página ya no preguntaba nada."""
    page, api = abre(copy.deepcopy(dia_real))
    page.evaluate("window.deAyer = true")
    lluvia = page.locator(".tb-kpi[data-explica^='lluvia']")
    decia = lluvia.locator("b").inner_text()
    api.sesion = False
    page.clock.run_for(61_000)
    page.clock.fast_forward("24:00:00")
    expect(lluvia.locator("b")).to_have_text("s/d")
    expect(lluvia).to_contain_text(f"decía {decia}; no llegó otro")
    assert page.locator(".tb-avisos p").count() == 1 and "Presione «Ingresar»" in page.locator(".tb-avisos").inner_text()
    assert page.evaluate("document.documentElement.scrollWidth - innerWidth") <= 0
    pedidos = api.pedidos.count("estado")
    api.sesion = True  # alguien ingresó en otra pestaña
    with page.expect_navigation():
        page.clock.run_for(5 * 60_000)
    expect(lluvia.locator("b")).to_have_text(decia)
    assert page.evaluate("window.deAyer") is None, "se cargó de nuevo: trae el programa de hoy"
    page.clock.run_for(61_000)
    assert api.pedidos.count("estado") > pedidos and page.locator(".tb-avisos p").count() == 0


def test_ingresar_desde_la_pagina_de_ayer_carga_la_de_hoy(abre):  # noqa: F811
    page, api = abre()
    page.evaluate("window.deAyer = true")
    api.sesion = False
    page.clock.run_for(61_000)
    page.clock.fast_forward("24:00:00")
    page.click("[data-salir]:has-text('Ingresar')")
    page.fill("#usuario", "jefatura")
    page.fill("#clave", "clave-de-prueba-1")
    api.sesion = True
    with page.expect_navigation():
        page.click("#ingreso-form button")
    page.locator("[data-pantalla='1'] .tb-temas:visible").first.wait_for()
    assert page.evaluate("window.deAyer") is None and page.locator(".tb-avisos p").count() == 0


def test_quien_sale_a_proposito_no_vuelve_a_entrar_solo(abre):  # noqa: F811
    page, api = abre()
    page.click("[data-salir]")
    page.locator("#ingreso").wait_for()
    api.sesion = True  # la sesión de otra pestaña
    antes = api.pedidos.count("me")
    page.clock.run_for(16 * 60_000)
    assert api.pedidos.count("me") == antes and page.locator("#ingreso").is_visible()
