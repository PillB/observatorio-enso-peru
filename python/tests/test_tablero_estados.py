"""Estados errados del tablero (docs/maquinas-de-estado.md, E27 a E34 y E37): los que solo se ven con la página andando.

Cada prueba llega al estado como llegaría una persona y mira lo que se lee en la pantalla.
"""

from __future__ import annotations

import copy

import pytest
from test_tablero_pantallas import abre, sitio  # noqa: F401
from test_tablero_pedido import CLAVE, _entra, servidor  # noqa: F401
from test_tablero_personal import dia_real  # noqa: F401

expect = pytest.importorskip("playwright.sync_api").expect
pytestmark = pytest.mark.browser

#: Lo que dice el mapa de «Cómo amaneció»: el número que nombra, sus círculos y el botón apretado.
MAPA = """() => ({ clave: document.querySelector('[data-pantalla="1"] .tb-clave').textContent,
  circulos: document.querySelectorAll('[data-pantalla="1"] [data-aparte="mapa"] [data-lista]').length,
  apretado: [...document.querySelectorAll('.tb-temas [data-kpi][aria-pressed="true"]')].map((e) => e.dataset.kpi) })"""


@pytest.mark.parametrize("falla", ["red", "estado"])
def test_volver_a_intentar_se_dice_solo_mientras_sea_cierto(abre, falla):  # noqa: F811
    """E27. Con el servidor de vuelta y sin sesión, el ingreso seguía diciendo que no respondía y que insistía: ya no hacía ninguna de las dos."""
    page, api = abre(sesion=False)
    error = page.locator("#ingreso-error")
    api.sesion, api.falla, api.falla_en = (False, "red", {}) if falla == "red" else (True, None, {"estado": 500})
    page.reload()
    expect(error).to_contain_text("Se vuelve a intentar cada minuto")
    page.evaluate("location.hash = '#/viene'")
    expect(error).to_contain_text("Se vuelve a intentar cada minuto")
    api.sesion, api.falla, api.falla_en = False, None, {}
    page.clock.run_for(61_000)
    expect(error).to_be_empty()
    expect(page.locator("#ingreso")).to_be_visible()


def test_el_servidor_de_vuelta_no_borra_lo_que_respondio_a_quien_ingresa(abre):  # noqa: F811
    page, _ = abre(sesion=False)
    page.fill("#usuario", "jefatura")
    page.fill("#clave", "otra")
    page.click("#ingreso-form button")
    expect(page.locator("#ingreso-error")).to_have_text("Inicie sesión.")  # lo que contesta la API de mentira
    page.evaluate("location.hash = '#/viene'")
    page.wait_for_selector("#ingreso:visible")
    expect(page.locator("#ingreso-error")).to_have_text("Inicie sesión.")


def test_lo_que_se_ve_es_de_quien_dice_ser_y_salir_cierra_esa_sesion(browser, servidor):  # noqa: F811
    """E28. Ana mira el tablero y Beto entra en otra pestaña: la de Ana pasaba a mostrar lo de Beto sin saberlo, y su «Salir» decía «Sesión cerrada»
    con la de Beto abierta."""
    ctx = browser.new_context(locale="es-PE")
    try:
        ana = ctx.new_page()
        ana.clock.install()
        _entra(ana, servidor, "ana")
        ana.keyboard.press("Escape")
        beto = ctx.new_page()
        beto.goto(f"{servidor}/tablero/")
        beto.click("[data-salir]")
        expect(beto.locator("#ingreso-motivo")).to_contain_text("Sesión cerrada")
        beto.fill("#usuario", "beto")
        beto.fill("#clave", CLAVE)
        beto.click("#ingreso-form button")
        beto.locator("[data-datos]").wait_for()
        with ana.expect_response("**/api/tablero/me"):
            ana.clock.run_for(61_000)
        expect(ana.locator("[data-salir]:has-text('Salir')")).to_be_visible()
        ana.locator("[data-datos]").click()
        ana.locator("[data-pide]").wait_for()  # con la cuenta vieja: «En este navegador entró otra cuenta»
        ana.keyboard.press("Escape")
        ana.click("[data-salir]")
        expect(ana.locator("#ingreso-motivo")).to_contain_text("Sesión cerrada")
        assert ana.evaluate("fetch('/api/tablero/me').then((r) => r.status)") == 401, "«Sesión cerrada» tiene que ser cierto"
    finally:
        ctx.close()


def test_otra_persona_empieza_con_el_mapa_de_siempre(abre, dia_real):  # noqa: F811
    """E29. Quien entraba después de otra persona, sin recargar, encontraba el número y la capa que esta miraba."""
    page, api = abre(copy.deepcopy(dia_real))
    antes = page.evaluate(MAPA)
    page.locator('.tb-temas [data-kpi="dengue"]').click()
    assert page.evaluate(MAPA)["apretado"] == ["dengue"]

    def entra():
        page.click("[data-salir]")
        page.fill("#usuario", "alguien")
        page.fill("#clave", "clave-de-prueba-1")
        page.click("#ingreso-form button")
        page.locator(".tb-temas:visible").first.wait_for()

    entra()
    assert page.evaluate(MAPA)["apretado"] == ["dengue"], "la misma persona sigue donde estaba"
    de_siempre = api.con_cuenta
    api.con_cuenta = lambda ruta: {**de_siempre(ruta), "usuario": "otra"} if ruta in ("login", "me") else de_siempre(ruta)
    entra()
    assert page.evaluate(MAPA) == antes


def test_con_el_mapa_plegado_un_numero_abre_su_lista(abre):  # noqa: F811
    """E30. No pasaba nada: el número iba al mapa de «Lo que viene», que está escondido para el papel."""
    page, _ = abre()
    page.locator('[data-pliega="mapa"]').first.click()
    assert page.locator('[data-pantalla="1"] [data-aparte="mapa"]').count() == 0
    page.locator(".tb-temas [data-kpi]").first.click()
    expect(page.locator("#detalle")).to_be_visible()
    assert page.locator('.tb-temas [data-kpi][aria-pressed="true"]').count() == 0


def _pone(page, valor: str) -> None:
    """Elige el primer número de «Enfermedades», como en «Personalizar»."""
    page.locator("[data-personalizar='boton']").click()
    page.evaluate("for (const d of document.querySelectorAll('#personalizar details')) d.open = true")
    page.locator("#personalizar select[data-numero='enfermedades:0']").select_option(valor)
    page.keyboard.press("Escape")


@pytest.mark.parametrize("como", ["papel", "sala"])
def test_imprimir_o_pasar_por_la_sala_no_cambia_lo_que_se_mira(abre, dia_real, como):  # noqa: F811
    """E31. El papel y la sala llevan los números de siempre: el elegido no estaba ahí y se quitaba también del mapa de la persona."""
    page, _ = abre(copy.deepcopy(dia_real))
    _pone(page, "dengue-muertes")
    page.locator('.tb-temas [data-kpi="dengue-muertes"]').click()
    antes = page.evaluate(MAPA)
    assert antes["circulos"] > 0 and antes["apretado"] == ["dengue-muertes"]
    if como == "papel":
        page.evaluate("for (const x of ['beforeprint', 'afterprint']) window.dispatchEvent(new Event(x))")
    else:
        page.evaluate("document.documentElement.requestFullscreen = undefined")
        page.locator("[data-sala]").click()
        page.wait_for_selector("html.tb-sala")
        page.locator("[data-sala]").click()
        page.wait_for_selector("html:not(.tb-sala)")
    assert page.evaluate(MAPA) == antes


def test_al_abrir_personalizar_se_ve_el_diseno_que_esta_marcado(abre, dia_real):  # noqa: F811
    """E32. Al comparar diseños, la ventana marcaba el guardado con otro a la vista, y elegir uno no cambiaba nada."""
    page, _ = abre(copy.deepcopy(dia_real))
    page.locator("[data-personalizar='boton']").click()
    page.locator("[data-compara]").click()
    page.locator('[data-prueba="1"]').click()
    page.locator("[data-personalizar='boton']").click()
    marcado = page.locator("#personalizar input[data-diseno]:checked").get_attribute("data-diseno")
    raiz = page.locator('[data-pantalla="1"] .tb-p1')
    assert f"tb-d-{marcado}" in raiz.get_attribute("class").split()
    otro = page.locator("#personalizar input[data-diseno]:not(:checked)").first
    nuevo = otro.get_attribute("data-diseno")
    otro.check(force=True)
    assert f"tb-d-{nuevo}" in raiz.get_attribute("class").split(), "«Cada cambio se ve al momento»"


@pytest.mark.parametrize("ruta, dice", [
    ("#/no-existe", "se muestra «Cómo amaneció»"), ("#/viene/algo", "se muestra «Cómo amaneció»"), ("#/detalle/no_existe", "se muestra «Detalle»"),
    ("", None), ("#/viene", None), ("#/detalle", None), ("#/detalle/agua", None), ("#/indicadores", None),
])
def test_una_direccion_que_no_existe_se_dice(abre, ruta, dice):  # noqa: F811
    """E33. Un enlace mal copiado abría otra pantalla como si fuera la pedida."""
    page, _ = abre(ruta=ruta)
    avisos = page.locator(".tb-avisos")
    if dice:
        expect(avisos).to_contain_text(f"Esa dirección no existe en el tablero: {dice}")
    else:
        expect(avisos).not_to_contain_text("no existe")


def test_en_el_mapa_de_tormentas_cada_boton_hace_algo_o_se_ve_apagado(abre):  # noqa: F811
    """E34. Con todo el Perú a la vista, las cuatro flechas y «Alejar» se veían encendidas y no hacían nada."""
    page, _ = abre()
    page.evaluate("location.hash = '#/publico/tormentas'")
    botones = page.locator(".to-zoom button")
    expect(botones).to_have_count(6)
    vista = "document.querySelector('.to-mapa svg').getAttribute('viewBox')"
    apagados = "() => [...document.querySelectorAll('.to-zoom button[aria-disabled=\"true\"]')].map((b) => b.getAttribute('aria-label'))"
    assert page.evaluate(apagados) == ["Alejar", "Mover al oeste", "Mover al norte", "Mover al sur", "Mover al este"]
    page.get_by_label("Acercar", exact=True).click()
    assert page.evaluate(apagados) == []
    for _ in range(12):  # hasta los bordes, y de vuelta
        for b in botones.all():
            antes, apagado, nombre = page.evaluate(vista), b.get_attribute("aria-disabled") == "true", b.get_attribute("aria-label")
            if nombre in ("Acercar", "Mover al este", "Mover al sur"):
                b.evaluate("(x) => { x.focus(); x.click(); }")  # Playwright no toca un botón apagado; una persona sí
                assert (page.evaluate(vista) == antes) is apagado, nombre
                assert page.evaluate("document.activeElement.getAttribute('aria-label')") == nombre, "el foco no se pierde al redibujar"


#: Qué título se ve más cerca de arriba, y a qué altura: dos lecturas iguales son el mismo lugar aunque cambie el largo de la página.
ARRIBA = """() => [...document.querySelectorAll('#tablero :is(h2, h3, h4)')].filter((e) => e.getClientRects().length)
  .map((e) => [e.textContent.trim().slice(0, 60), Math.round(e.getBoundingClientRect().top)]).filter(([, y]) => y >= 0)[0]"""


def _en(abre, ruta: str):  # noqa: F811
    """En un teléfono, con esa página ya dibujada."""
    page, _ = abre(ancho=360, alto=740)
    if ruta != "#/":
        page.evaluate("(h) => { location.hash = h; }", ruta)
        page.locator("#publica .tb-publica :is(h2, h3)").first.wait_for()
    return page


def _baja(page, a: int) -> list:
    """Baja como una persona, con la rueda, y espera a que la página quede ahí."""
    page.mouse.move(150, 400)
    page.mouse.wheel(0, a)
    expect(page.locator("#tablero")).to_be_visible()
    for _ in range(50):
        if page.evaluate("scrollY") >= a - 2:
            break
        page.wait_for_timeout(50)
    assert page.evaluate("scrollY") > 200, "había a dónde bajar"
    page.wait_for_timeout(1500)  # lo que aún se acomode al terminar de cargar
    return page.evaluate(ARRIBA)


def _mismo_lugar(page, lugar: list) -> None:
    for _ in range(60):
        y = page.evaluate(ARRIBA)
        if y and y[0] == lugar[0] and abs(y[1] - lugar[1]) <= 3:
            break
        page.wait_for_timeout(50)
    page.wait_for_timeout(1500)  # y se queda: lo que llega después no lo mueve
    titulo, y = page.evaluate(ARRIBA)
    assert titulo == lugar[0] and abs(y - lugar[1]) <= 3, (titulo, y, lugar)


@pytest.mark.parametrize("ruta, otra", [("#/publico/alimentos", "#/publico/tormentas"), ("#/", "#/viene"), ("#/publico/camas", "#/")])
def test_atras_y_adelante_vuelven_a_donde_se_estaba(abre, ruta, otra):  # noqa: F811
    """E37. Con Atrás la página volvía siempre arriba: en un teléfono había que buscar otra vez el alimento que se miraba."""
    page = _en(abre, ruta)
    lugar = _baja(page, 900)
    page.evaluate("(h) => { const a = Object.assign(document.createElement('a'), { href: h }); document.body.append(a); a.click(); a.remove(); }", otra)
    page.wait_for_timeout(600)
    assert page.evaluate("scrollY") == 0, "un enlace nuevo empieza arriba"
    alla = _baja(page, 300)
    page.go_back()
    _mismo_lugar(page, lugar)
    page.go_forward()
    _mismo_lugar(page, alla)


def test_atras_vuelve_al_lugar_aunque_la_pagina_haya_cambiado_su_direccion(abre):  # noqa: F811
    """Elegir un departamento escribe en la dirección sin dar un paso: borraba la seña del lugar."""
    page = _en(abre, "#/publico/tormentas")
    page.select_option("#to-dep", "15")
    page.wait_for_url("**/#/publico/tormentas/15")
    lugar = _baja(page, 500)
    page.evaluate("location.hash = '#/viene'")
    page.wait_for_timeout(600)
    page.go_back()
    _mismo_lugar(page, lugar)


def test_al_recargar_se_queda_a_la_altura_que_tenia(abre):  # noqa: F811
    page = _en(abre, "#/publico/alimentos")
    _baja(page, 900)
    antes = page.evaluate("scrollY")
    page.reload()
    page.wait_for_selector(".ali-depto")
    page.wait_for_timeout(2500)
    assert abs(page.evaluate("scrollY") - antes) <= 3


def test_si_la_persona_mueve_la_pagina_al_volver_manda_ella(abre):  # noqa: F811
    page = _en(abre, "#/publico/alimentos")
    _baja(page, 900)
    page.evaluate("location.hash = '#/publico/tormentas'")
    page.wait_for_timeout(600)
    page.go_back()
    page.wait_for_selector(".ali-depto")
    page.mouse.wheel(0, 400)
    page.wait_for_timeout(2500)
    assert page.evaluate("scrollY") > 1200


def test_al_recargar_las_columnas_miden_lo_mismo(abre, dia_real):  # noqa: F811
    """Sostener el lugar guardaba también el alto de la página, y las columnas se estiraban más de un segundo."""
    page, _ = abre(dia_real, ancho=1100, alto=545)
    mide = "() => [...document.querySelectorAll('[data-pantalla=\"1\"] .tb-panel')].map((e) => Math.round(e.getBoundingClientRect().height))"
    antes = page.evaluate(mide)
    page.evaluate("document.querySelector('#tablero').style.paddingBottom = '300px'")  # la página que se deja era más alta
    page.reload()
    page.wait_for_selector("[data-pantalla='1'] .tb-tema")
    assert page.evaluate("document.querySelector('#tablero').style.minHeight") == ""
    page.wait_for_timeout(300)
    assert page.evaluate(mide) == antes
