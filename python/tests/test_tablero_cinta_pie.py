"""La cinta de avisos en rojo va al pie y se puede ocultar; oculta, la cabecera sigue diciendo cuántos temas hay en rojo.

Ocultar un rojo sin decirlo es la falla grave: quien quitó la cinta creería que no hay nada. En la sala nadie la eligió, y se ve siempre."""

from __future__ import annotations

import pytest
from playwright.sync_api import expect
from test_tablero_pantallas import NOMBRE, abre, sitio  # noqa: F401
from test_tablero_personal import _guardada, _pon, _vista, dia_real  # noqa: F401
from test_tablero_vivo import _en_sala

from tools import tablero_legible as legible

pytestmark = pytest.mark.browser
OCULTA = ".tb-franja [data-muestracinta]"


@pytest.mark.parametrize("ancho, alto, tamano", [(1366, 768, 1.1), (390, 844, 1)])
def test_la_cinta_va_al_pie_se_ve_sin_bajar_y_no_tapa_lo_ultimo(abre, dia_real, ancho, alto, tamano):  # noqa: F811
    page, _ = abre(dia_real, ancho=ancho, alto=alto)
    caja, letra = page.locator("#cinta").bounding_box(), page.locator("#cinta").evaluate("(e) => parseFloat(getComputedStyle(e.querySelector('li')).fontSize) / parseFloat(getComputedStyle(document.documentElement).fontSize)")
    assert abs(caja["y"] + caja["height"] - alto) <= 8, caja  # el margen de la página
    assert letra == pytest.approx(tamano, abs=0.01)
    page.evaluate("() => window.scrollTo(0, document.documentElement.scrollHeight)")
    abajo = page.evaluate("() => Math.max(...[...document.querySelectorAll('#pantallas .tb-hoja:not([hidden]) *')].filter((e) => e.checkVisibility() && !e.closest('.visually-hidden')).map((e) => e.getBoundingClientRect().bottom))")
    assert abajo <= page.locator("#cinta").bounding_box()["y"] + 1, "lo último de la página queda encima de la cinta, no detrás"


def test_oculta_dice_cuantos_rojos_hay_y_un_toque_la_devuelve(abre, dia_real):  # noqa: F811
    page, _ = abre(dia_real)
    expect(page.locator(".tb-cab h1")).to_have_text(NOMBRE)
    expect(page.locator(OCULTA)).to_have_count(0)
    temas = page.evaluate("() => new Set([...document.querySelectorAll('#cinta [data-alerta]')].map((e) => e.dataset.alerta)).size")
    page.locator("[data-personalizar]").click()
    page.locator("[data-vecinta]").uncheck()
    page.keyboard.press("Escape")
    expect(page.locator("#cinta")).to_be_hidden()
    assert _guardada(page)["cinta"] is False
    expect(page.locator(".tb-personal")).to_contain_text("sin la cinta de avisos")
    dicho = page.locator(OCULTA).inner_text()
    assert temas > 0 and dicho.split(":")[0].split()[0] == str(temas), (dicho, temas)
    page.reload()
    page.locator(OCULTA).click()
    expect(page.locator("#cinta")).to_be_visible()
    expect(page.locator(OCULTA)).to_have_count(0)
    assert page.evaluate("() => document.activeElement.closest('#cinta') !== null"), "quien usa el teclado sigue donde tocó"


def test_en_la_sala_se_ve_aunque_este_oculta(abre, dia_real):  # noqa: F811
    page, _ = abre(dia_real)
    _pon(page, _vista(cinta=False))
    expect(page.locator("#cinta")).to_be_hidden()
    _en_sala(page)
    expect(page.locator("#cinta")).to_be_visible()
    expect(page.locator(OCULTA)).to_have_count(0)


def test_una_vista_guardada_antes_de_que_existiera_la_opcion_la_muestra(abre, dia_real):  # noqa: F811
    page, _ = abre(dia_real)
    _pon(page, {k: v for k, v in _vista().items() if k != "cinta"})
    expect(page.locator("#cinta")).to_be_visible()


@pytest.mark.parametrize(("ancho", "alto"), [(1366, 768), (1920, 1080)])
def test_en_la_sala_no_tapa_los_botones_ni_el_menu(abre, dia_real, ancho, alto):  # noqa: F811
    page, _ = abre(dia_real, ancho=ancho, alto=alto)
    _en_sala(page)
    page.mouse.move(300, 300)
    page.locator("[data-pausa]").wait_for()
    expect(page.locator("#cinta")).to_be_visible()
    tapados = page.evaluate("""() => [...document.querySelectorAll('.tb-botones button, .tb-nav a')].filter((e) => e.checkVisibility()).filter((e) => {
        const r = e.getBoundingClientRect(), t = [r.top + 2, r.bottom - 2].map((y) => document.elementFromPoint(r.left + r.width / 2, y));
        return t.some((x) => !e.contains(x)); }).map((e) => e.innerText)""")
    assert tapados == []


def test_en_un_telefono_lo_que_se_enfoca_con_el_teclado_no_queda_debajo(abre, dia_real):  # noqa: F811
    """WCAG 2.4.11. Se recorre la página con el tabulador, como quien no usa el dedo."""
    page, _ = abre(dia_real, ancho=390, alto=844)
    tapados, vistos = [], 0
    for _ in range(70):
        page.keyboard.press("Tab")
        debajo = page.evaluate("""() => { const e = document.activeElement; if (e === document.body || e.closest('#cinta')) return null;
            const r = e.getBoundingClientRect(), c = document.querySelector('#cinta').getBoundingClientRect();
            return r.bottom > c.top + 1 && r.top < c.bottom ? [e.outerHTML.slice(0, 90), Math.round(r.bottom - c.top)] : false; }""")
        vistos += debajo is not None
        tapados += [debajo] if debajo else []
    assert vistos > 40 and tapados == []


def test_medir_si_se_lee_detiene_la_cinta_y_la_deja_corriendo(abre, dia_real):  # noqa: F811
    """La caja y la foto se toman en dos pasos: si la cinta corre entre uno y otro, la medida es de otro texto y sale distinta cada vez."""
    page, _ = abre(dia_real)
    corren = "() => document.getAnimations().filter((a) => a.playState === 'running').length"
    assert page.evaluate(corren) > 0
    lugar, vistos, foto = "() => document.querySelector('.tb-cinta-tren').getBoundingClientRect().x", [], page.screenshot
    page.screenshot = lambda **k: (vistos.append((page.evaluate(corren), page.evaluate(lugar))), page.wait_for_timeout(200), vistos.append((0, page.evaluate(lugar))), foto(**k))[-1]
    legible.mide(page, solo=".tb-cinta")
    assert vistos[0] == vistos[1]
    assert page.evaluate(corren) > 0
