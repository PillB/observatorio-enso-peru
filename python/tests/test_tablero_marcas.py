"""Las marcas de color (cuadrado, rombo, barra y círculo) no se ven al abrir y se prenden en «Personalizar». Sin ellas nada de lo que decían se pierde:
va en palabras, sale al pasar por el número y está en su «i»."""

from __future__ import annotations

import re

import pytest
from test_tablero_indicadores import _pon, _vista
from test_tablero_maqueta import ENCIMADOS, _con_rojos_adentro, _con_semanas, _se_salen, con_marcas
from test_tablero_pantallas import abre, sitio  # noqa: F401
from test_tablero_personal import dia_con_modelos, dia_real  # noqa: F401
from test_tablero_vivo import _en_sala

pytestmark = pytest.mark.browser
expect = pytest.importorskip("playwright.sync_api").expect

MARCAS = ".tb-hoja:not([hidden]) :is(.tb-tema .tb-luz svg, .tb-sem-clave):visible"
TAMANOS = [(1366, 768), (1366, 600), (1920, 1080), (390, 844)]


@pytest.mark.parametrize("letra", ["browser", "browser_letras_anchas"])
@pytest.mark.parametrize("ancho, alto", TAMANOS)
def test_al_abrir_no_hay_marcas_y_nada_se_encima_ni_se_sale(abre, request, dia_con_modelos, letra, ancho, alto):  # noqa: F811
    page, _ = abre(_con_semanas(_con_rojos_adentro(dia_con_modelos)), ancho=ancho, alto=alto, nav=request.getfixturevalue(letra))
    assert page.locator(MARCAS).count() == 0
    assert page.locator(".tb-tema .tb-luz").count() > 5, "hay color que callar: si no, no prueba nada"
    assert page.evaluate(ENCIMADOS) == [] and _se_salen(page, ancho, False) == []
    assert ancho < 640 or page.evaluate("document.documentElement.scrollHeight - innerHeight") <= 0


def _vacios(l: list[str]) -> list[str]:
    return [x for x in l if not x]


def test_lo_que_decia_la_marca_va_en_palabras_y_no_se_repite_con_ella(abre, dia_con_modelos):  # noqa: F811
    page, _ = abre(_con_rojos_adentro(dia_con_modelos))
    _pon(page, _vista(numeros={"sanitario": ["camas-ocupacion"]}))  # en verde en el país, con dos departamentos en rojo
    assert "En rojo:" not in page.locator(".tb-temas").first.inner_text(), "ese renglón salió de la tarjeta el 30 de diciembre de 2026"
    page.locator("[data-tema='sanitario']").first.click()
    deptos = page.locator("dialog[open] .tb-sem-dep")
    expect(deptos.first).to_be_visible()
    assert deptos.evaluate_all("(l) => l.every((e) => e.querySelector('.tb-luz')?.getClientRects().length && /En rojo:/.test(e.textContent))"), "en la ventana la marca siempre se ve, y dice su color"
    page.keyboard.press("Escape")
    botones = page.locator(".tb-tema .tb-tono")
    solas = botones.evaluate_all("(l) => l.map((b) => [...b.children].filter((e) => !e.matches('.visually-hidden, .tb-luz') && e.getClientRects().length).map((e) => e.textContent).join(''))")
    assert solas and _vacios(solas) == [], "un botón sin marca ni palabra sería un hueco que se puede tocar"
    con_marcas(page)
    assert page.locator(MARCAS).count() > 5
    assert page.locator(".tb-dice:visible").count() == 0


@pytest.mark.parametrize("ruta", ["", "#/viene"])
def test_se_prenden_en_personalizar_quedan_al_volver_y_se_apagan(abre, dia_con_modelos, ruta):  # noqa: F811
    page, _ = abre(dia_con_modelos, ruta=ruta)
    assert page.locator(MARCAS).count() == 0
    con_marcas(page)
    assert page.locator(MARCAS).count() > 0
    expect(page.locator(".tb-personal")).to_contain_text("marcas de color")
    page.reload()
    page.locator(".tb-hoja:not([hidden]) .tb-tema").first.wait_for()
    assert page.locator(MARCAS).count() > 0
    page.locator("[data-personalizar='boton']").click()
    page.locator("[data-siempre]").click()
    page.locator("[data-listo]").click()
    assert page.locator(MARCAS).count() == 0


@pytest.mark.parametrize("letra", ["browser", "browser_letras_anchas"])
def test_la_sala_sigue_esa_eleccion_porque_ahi_nadie_puede_tocar_un_numero(abre, request, dia_con_modelos, letra):  # noqa: F811
    page, _ = abre(_con_rojos_adentro(dia_con_modelos), ancho=1920, alto=1080, nav=request.getfixturevalue(letra))
    _en_sala(page)
    assert page.locator(MARCAS).count() == 0
    assert page.evaluate("document.documentElement.scrollHeight - innerHeight") <= 0, "sin las marcas, entra entera con cualquier letra"
    assert "En rojo:" not in page.locator(".tb-temas").first.inner_text()
    page.locator("[data-sala]").click()
    con_marcas(page)
    _en_sala(page)
    assert page.locator(MARCAS).count() > 0
    assert page.evaluate("document.documentElement.scrollHeight - innerHeight") <= 1, "con las marcas entra también; el redondeo deja un píxel"


def test_en_papel_y_con_los_colores_del_sistema_las_marcas_se_quedan(abre, dia_con_modelos):  # noqa: F811
    page, _ = abre(dia_con_modelos)
    for medio in ({"media": "print"}, {"media": "screen", "forced_colors": "active"}):
        page.emulate_media(**medio)
        assert page.locator(MARCAS).count() > 5, medio
        assert page.locator(".tb-dice:visible").count() == 0, medio


def test_el_color_de_un_numero_sale_al_pasar_y_con_el_teclado_y_tocar_su_borde_lleva_al_mapa(abre, dia_con_modelos):  # noqa: F811
    page, _ = abre(_con_rojos_adentro(dia_con_modelos))
    globo = page.locator("#explica")
    con_color = page.locator(".tb-kpi:has(.tb-sem) .tb-num, .tb-en-linea button:has(.tb-sem)")
    assert con_color.count() >= 3
    for boton in con_color.all():
        color = boton.locator(".tb-sem .visually-hidden").first.text_content().split(",")[0]
        page.mouse.move(2, 2)
        expect(globo).to_be_hidden()
        boton.hover()
        for dice in (color, "Corte", "no un aviso oficial"):
            expect(globo).to_contain_text(dice)
    page.mouse.move(2, 2)
    expect(globo).to_be_hidden()
    boton = page.locator(".tb-num:has(.tb-sem)").first
    boton.evaluate("(b) => { const t = [...document.querySelectorAll('button, a[href], [tabindex=\"0\"]')].filter((e) => e.offsetParent); t[t.indexOf(b) - 1].focus(); }")
    page.keyboard.press("Tab")
    expect(globo).to_contain_text("Corte")
    page.keyboard.press("Escape")
    caja = boton.bounding_box()
    page.mouse.click(caja["x"] + 3, caja["y"] + 10)
    assert page.locator(".tb-num[data-kpi][aria-pressed='true']").count() == 1, "donde estaba la marca, el toque es del número"


def test_abrir_la_lista_de_un_renglon_no_deja_su_explicacion_encima(abre, dia_con_modelos):  # noqa: F811
    page, _ = abre(dia_con_modelos)
    page.locator(".tb-en-linea button[data-explica]").first.click()
    expect(page.locator("#detalle")).to_be_visible()
    expect(page.locator("#explica")).to_be_hidden()
