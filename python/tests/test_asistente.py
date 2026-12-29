"""El Asistente en el navegador: después de cada pregunta la caja y el principio de la respuesta están a la vista, los
teléfonos de emergencia se leen enteros, y un archivo lento o que no llega se dice.

El 25-12-2026, en un teléfono, la caja quedaba 751 px por encima de lo que se ve después de tres preguntas: para
preguntar otra vez había que subir toda la conversación. Las reglas (qué se responde a cada frase) se prueban aparte, con
node: js/asistente-frases.test.mjs.
"""

from __future__ import annotations

import re

import pytest

from test_browser import browser, expect, site  # noqa: F401 — fixtures

pytestmark = pytest.mark.browser

PANTALLAS = {"320": (320, 568), "390": (390, 844), "820": (820, 1180), "1366": (1366, 768)}
# Lo que ve la persona: la caja (entera, sin nada encima), el principio de la respuesta y el ancho de la página.
MEDIDAS = """() => {
  const r = (s) => document.querySelector(s)?.getBoundingClientRect();
  const caja = r('#qa-in'), boton = r('#qa-form button'), turno = r('.qa-turn'), form = r('#qa-form');
  const encima = (b, s) => Boolean(document.elementFromPoint(b.left + b.width / 2, b.top + b.height / 2)?.closest(s));
  return {alto: innerHeight, cab: r('.site-header').bottom, caja: [caja.top, caja.bottom], boton: [boton.top, boton.bottom], form: form.bottom,
          tocables: encima(caja, '#qa-in') && encima(boton, '#qa-form button'), turno: turno && turno.top,
          sobra: document.documentElement.scrollWidth - document.documentElement.clientWidth,
          numeros: [...document.querySelectorAll('.qa a[href^="tel:"]')].filter((a) => a.getClientRects().length).map((a) => [a.textContent, a.offsetHeight / parseFloat(getComputedStyle(a).lineHeight), a.offsetHeight])};
}"""


@pytest.fixture
def abre(site, browser):  # noqa: F811
    """abre(ancho, version, letra) → la página del Asistente lista; los errores de la consola se miran al cerrar."""
    abiertas = []

    def _abre(pantalla="390", version="A", letra="", antes=None):
        w, h = PANTALLAS[pantalla]
        ctx = browser.new_context(viewport={"width": w, "height": h}, locale="es-PE", has_touch=w < 1000, is_mobile=w < 1000)
        if letra:
            ctx.add_init_script("addEventListener('DOMContentLoaded', () => { document.documentElement.style.fontSize = '%s'; });" % letra)
        pg = ctx.new_page()
        pg.errores = []
        pg.on("pageerror", lambda e: pg.errores.append(str(e)))
        abiertas.append((ctx, pg))
        if antes:
            antes(pg)
        pg.goto(f"{site[0]}?sitio={version}#/asistente")
        expect(pg.locator("#qa-in")).to_be_visible(timeout=15000)
        return pg
    yield _abre
    for ctx, pg in abiertas:
        assert pg.errores == []
        ctx.close()


def _pregunta(pg, q: str, espera: int = 15000):
    """Escribe y envía; vuelve cuando la respuesta a esa pregunta ya se ve."""
    pg.locator("#qa-in").fill(q)
    pg.keyboard.press("Enter")
    expect(pg.locator(".qa-turn").first.locator(".qa-q")).to_have_text(q)
    expect(pg.locator(".qa-turn").first.locator(".qa-a")).to_be_visible(timeout=espera)


def _a_la_vista(pg, accion: str):
    m = pg.evaluate(MEDIDAS)
    assert m["tocables"], f"{accion}: algo tapa la caja: {m}"
    assert m["caja"][0] >= 0 and m["caja"][1] <= m["alto"] and m["boton"][1] <= m["alto"], f"{accion}: la caja quedó fuera de la vista: {m}"
    # El principio de la respuesta, debajo de la caja y con al menos un quinto de la pantalla para leer.
    assert m["form"] - 1 <= m["turno"] <= m["alto"] * 0.8, f"{accion}: la respuesta no empieza a la vista: {m}"
    assert m["sobra"] <= 1, f"{accion}: la página se sale {m['sobra']} px"
    _numeros_enteros(m["numeros"], accion)


def _numeros_enteros(numeros, accion):
    assert numeros, f"{accion}: no hay ningún teléfono"
    for n, renglones, alto in numeros:
        assert renglones < 1.9, f"{accion}: el {n} se partió en {renglones:.0f} renglones"
        assert alto >= 32, f"{accion}: el {n} mide {alto} px de alto: cuesta tocarlo con prisa"


@pytest.mark.parametrize("version", ["A", "B"])
@pytest.mark.parametrize("pantalla", list(PANTALLAS))
def test_despues_de_cada_pregunta_la_caja_y_la_respuesta_estan_a_la_vista(abre, pantalla, version):
    """Todas las maneras de preguntar que ofrece la página (cada ejemplo, Entrar y el botón), una detrás de otra."""
    pg = abre(pantalla, version)
    ejemplos = pg.locator("[data-q]")
    n = ejemplos.count()
    assert n >= 5
    for i in range(n):
        q = ejemplos.nth(i).inner_text()
        ejemplos.nth(i).click()
        expect(pg.locator(".qa-turn").first.locator(".qa-q")).to_have_text(q)
        expect(pg.locator(".qa-turn").first.locator(".qa-a")).to_be_visible(timeout=15000)
        _a_la_vista(pg, f"ejemplo «{q}»")
    _pregunta(pg, "me quiero morir")
    _a_la_vista(pg, "Entrar")
    pg.locator("#qa-in").fill("se inunda mi casa")
    pg.locator("#qa-form button").click()
    expect(pg.locator(".qa-turn").first.locator(".qa-q")).to_have_text("se inunda mi casa")
    _a_la_vista(pg, "botón Preguntar")
    assert pg.locator(".qa-turn").count() == n + 2
    # Al bajar a leer la conversación, la caja sigue ahí: preguntar otra vez no pide volver arriba.
    pg.mouse.move(150, 400)
    pg.mouse.wheel(0, 900)
    pg.wait_for_timeout(200)
    m = pg.evaluate(MEDIDAS)
    assert m["tocables"] and m["caja"][0] >= 0 and m["caja"][1] <= m["alto"], f"al bajar: {m}"
    # Justo debajo de la cabecera: con un hueco, el texto de la conversación pasaba entre las dos.
    assert m["caja"][0] - m["cab"] <= 24, f"hay un hueco entre la cabecera y la caja: {m}"


def test_en_peligro_los_telefonos_salen_sin_red_y_en_la_primera_pantalla(abre):
    """Lo primero que ve quien está en peligro son los números, aunque ningún archivo haya llegado."""
    pg = abre("320", "B", antes=lambda p: p.route(re.compile(r"feed\.json|resumen\.json"), lambda r: None))
    pg.context.set_offline(True)
    for q, nums in {"se esta inundando mi casa ayuda": ["115", "116"], "me quiero morir": ["113"]}.items():
        _pregunta(pg, q, espera=2500)  # no espera los 6 segundos que se da a los avisos
        for n in nums:
            expect(pg.locator(f'.qa-turn >> nth=0 >> a[href="tel:{n}"]').first).to_be_in_viewport(ratio=1)


@pytest.mark.parametrize("pantalla", ["320", "390"])
def test_con_la_letra_al_doble_se_puede_preguntar_y_leer(abre, pantalla):
    pg = abre(pantalla, "B", letra="200%")
    _pregunta(pg, "me quiero morir")
    m = pg.evaluate(MEDIDAS)
    assert m["sobra"] <= 1, m
    _numeros_enteros(m["numeros"], "letra al doble")
    expect(pg.locator(".qa-turn").first.locator(".qa-a strong").first).to_be_in_viewport()
    # La caja, si no cabe pegada, está a un gesto: arriba de la respuesta.
    pg.locator("#qa-in").scroll_into_view_if_needed()
    expect(pg.locator("#qa-in")).to_be_in_viewport(ratio=1)


def test_dos_toques_son_una_pregunta_y_repetirla_la_responde_de_nuevo(abre):
    pg = abre("390")
    pg.locator("[data-q]").first.dblclick()
    expect(pg.locator(".qa-a").first).to_be_visible(timeout=15000)
    assert pg.locator(".qa-turn").count() == 1
    _pregunta(pg, "icen")
    _pregunta(pg, "icen")
    assert pg.locator(".qa-turn").count() == 2


def test_solo_con_el_teclado_se_pregunta_varias_veces_seguidas(abre):
    """En una computadora el cursor se queda en la caja: se escribe la siguiente pregunta sin tocar nada más."""
    pg = abre("1366")
    pg.locator("#qa-in").focus()
    for q in ["icen", "piura", "que es el roni"]:
        pg.keyboard.type(q)
        pg.keyboard.press("Enter")
        expect(pg.locator(".qa-turn").first.locator(".qa-a")).to_be_visible(timeout=15000)
        expect(pg.locator("#qa-in")).to_be_focused()
        _a_la_vista(pg, f"teclado «{q}»")


def test_con_mayusculas_y_tab_ningun_enlace_queda_debajo_de_la_caja(abre):
    """Al volver atrás con el teclado, el navegador deja el enlace donde está si cree que ya se ve, aunque la caja lo tape."""
    pg = abre("1366")
    for q in ["se inunda mi casa", "piura", "que departamentos estan en rojo"]:
        _pregunta(pg, q)
    n = pg.locator(".qa-turn a").count()
    assert n > 10
    for i in range(1, n):
        # El enlace anterior queda justo detrás de la caja, y el foco, en el siguiente.
        pg.evaluate("""(i) => { const a = document.querySelectorAll('.qa-turn a'), f = document.querySelector('#qa-form');
          a[i].focus({preventScroll: true});
          scrollBy({top: a[i - 1].getBoundingClientRect().top - f.getBoundingClientRect().top - 12, behavior: 'instant'}); }""", i)
        pg.keyboard.press("Shift+Tab")
        m = pg.evaluate("""() => { const a = document.activeElement, f = document.querySelector('#qa-form').getBoundingClientRect(), r = a.getBoundingClientRect();
          return {que: a.textContent, dentro: Boolean(a.closest('.qa-turn')), bien: r.top >= f.bottom - 1 && r.bottom <= innerHeight}; }""")
        assert m["dentro"] and m["bien"], f"el enlace {i - 1} («{m['que']}») quedó debajo de la caja"


def test_si_los_avisos_no_llegan_lo_dice_y_con_la_siguiente_pregunta_los_vuelve_a_pedir(abre):
    corte = re.compile(r"data/feed\.json")
    pg = abre("390", antes=lambda p: p.route(corte, lambda r: r.abort()))
    _pregunta(pg, "va a llover en piura")
    r = pg.locator(".qa-a").first
    expect(r).to_contain_text("no se pudieron leer")
    expect(r.locator('a[href="tel:115"]')).to_be_visible()
    expect(r).not_to_contain_text("Ninguna fuente oficial")
    pg.unroute(corte)
    _pregunta(pg, "va a llover en sullana")
    expect(pg.locator(".qa-a").first).not_to_contain_text("no se pudieron leer", timeout=15000)
    expect(pg.locator(".qa-a").first).to_contain_text("Sullana")


def test_con_la_red_lenta_responde_que_no_sabe_y_se_corrige_sola_cuando_llegan(abre):
    pendientes = []
    pg = abre("390", antes=lambda p: p.route(re.compile(r"data/feed\.json"), pendientes.append))
    pg.locator("#qa-in").fill("va a llover en piura")
    pg.keyboard.press("Enter")
    expect(pg.locator(".qa-wait")).to_be_visible()
    expect(pg.locator(".qa-a")).to_contain_text("no se pudieron leer", timeout=12000)
    for r in pendientes:
        r.continue_()
    expect(pg.locator(".qa-a")).not_to_contain_text("no se pudieron leer", timeout=10000)
    expect(pg.locator(".qa-a")).to_contain_text("Piura (departamento)")
    assert pg.locator(".qa-turn").count() == 1
