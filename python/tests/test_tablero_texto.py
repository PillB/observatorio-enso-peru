"""«Cuánto texto» y cuántos números lleva cada tema: lo que solo se ve en un navegador. Qué dice cada nivel se prueba en ``tablero-texto.test.mjs``.

El 31 de diciembre de 2026 se midieron y capturaron una vez los cuatro niveles con de uno a seis números, los seis diseños, los cuatro periodos, dos días y
seis pantallas. Aquí queda un recorrido corto de eso (docs/rondas/2026-12-31-quitar-numeros-de-un-tema.md).
"""
import itertools
import re

import pytest
from test_tablero_combinaciones import _PON, DISENOS, EL_29, ESTILOS, PERIODOS, _fallas
from test_tablero_pantallas import CABECERAS, abre, sitio  # noqa: F401 — fixtures
from test_tablero_periodo import _con_altos, dia_29  # noqa: F401 — fixture
from test_tablero_personal import _abre_ventana, _guardada, _vista, dia_real  # noqa: F401 — fixtures

pytestmark = pytest.mark.browser
expect = pytest.importorskip("playwright.sync_api").expect

LARGO = "() => document.querySelector('.tb-hoja:not([hidden]) .tb-temas').innerText.length"
#: Un texto de un número que se corta, que se sale de su tema, o que la flecha pisa.
CORTADOS = """() => { const mal = [], ve = (s) => [...document.querySelectorAll(`.tb-hoja:not([hidden]) ${s}`)].filter((e) => e.checkVisibility());
  for (const k of ve('.tb-kpi')) {
    const t = k.closest('.tb-tema').getBoundingClientRect(), r = k.getBoundingClientRect(), dice = k.querySelector('.tb-que').textContent, g = k.querySelector('.tb-giro')?.getBoundingClientRect(), n = k.querySelector('.tb-nota-n');
    if (r.right > t.right + 1 || r.left < t.left - 1 || r.bottom > t.bottom + 1) mal.push(`fuera de su tema: ${dice}`);
    if (g && n) { const x = document.createRange(); x.selectNodeContents(n); for (const c of x.getClientRects()) if (c.right > g.left + 1 && c.left < g.right - 1 && Math.min(c.bottom, g.bottom) - Math.max(c.top, g.top) > 2) mal.push(`la flecha pisa el detalle: ${dice}`); }
  }
  for (const n of ve('.tb-nota-n')) if (n.scrollWidth > n.clientWidth + 1) mal.push(`cortado: ${n.textContent.slice(0, 40)}`);
  return mal; }"""
CUANTOS = """() => Object.fromEntries([...document.querySelectorAll('.tb-hoja:not([hidden]) .tb-tema')].map((t) => [t.querySelector('[data-tema]').dataset.tema, t.querySelectorAll('[data-kpi], .tb-en-linea [data-lista]').length]))"""
OPCIONES = """() => Object.fromEntries([...document.querySelectorAll('#personalizar [data-numero$=":0"]')].map((s) => [s.dataset.numero.split(':')[0], [...s.options].map((o) => o.value).filter(Boolean)]))"""


def _ofrece(page) -> dict:
    """Lo que se puede poner en el primer lugar de cada tema: con los de siempre a la vista, los otros tres faltan."""
    ventana = _abre_ventana(page)
    son = page.evaluate(OPCIONES)
    ventana.get_by_role("button", name="Listo").click()
    return son


@pytest.mark.parametrize("ancho, alto", [(1366, 768), (390, 844), (320, 640)])
def test_el_control_cambia_las_tarjetas_al_momento_y_deshacer_lo_devuelve(abre, dia_29, ancho, alto):  # noqa: F811
    page, _ = abre(dia_29, ancho=ancho, alto=alto, ahora=EL_29)
    siempre = page.evaluate(LARGO)
    ventana = _abre_ventana(page)
    control = ventana.get_by_role("slider", name="Cuánto texto")
    expect(control).to_have_value("3")
    caja = control.bounding_box()
    assert caja["width"] >= 200 and caja["x"] + caja["width"] <= ancho and (ancho > 640 or caja["height"] >= 44)
    largos = {3: siempre}
    control.focus()
    for tecla, nivel, nombre in [("ArrowRight", 4, "Con detalle"), ("Home", 1, "Esencial"), ("ArrowRight", 2, "Breve")]:
        page.keyboard.press(tecla)
        expect(control).to_have_value(str(nivel))
        assert nombre in control.get_attribute("aria-valuetext") and _guardada(page)["texto"] == nivel
        largos[nivel] = page.evaluate(LARGO)
        expect(control).to_be_focused()
    assert largos[1] < largos[2] < largos[3] < largos[4], largos
    page.clock.run_for(600)
    expect(ventana.get_by_role("status")).to_have_text("Texto: breve.")
    ventana.get_by_role("button", name="Deshacer estos cambios").click()
    expect(control).to_have_value("3")  # el control vuelve con la vista, y no se queda donde lo dejó la mano
    assert page.evaluate(LARGO) == siempre


def test_el_nivel_elegido_sigue_al_volver_y_la_cabecera_lo_dice(abre, dia_29):  # noqa: F811
    page, _ = abre(dia_29, ahora=EL_29)
    siempre, ventana = page.evaluate(LARGO), _abre_ventana(page)
    control = ventana.get_by_role("slider", name="Cuánto texto")
    control.fill("1")
    poco = page.evaluate(LARGO)
    assert poco < siempre
    ventana.get_by_role("button", name="Listo").click()
    page.reload()
    page.wait_for_selector("[data-kpi]")
    assert page.evaluate(LARGO) == poco, "sigue así al volver"
    expect(page.locator(".tb-personal")).to_contain_text("texto «Esencial»")
    _abre_ventana(page).get_by_role("button", name="Volver a la vista original").click()
    expect(control).to_have_value("3")
    assert page.evaluate(LARGO) == siempre


def test_se_agrega_hasta_seis_y_se_baja_hasta_uno(abre, dia_real):  # noqa: F811
    page, _ = abre(dia_real)
    ventana, antes = _abre_ventana(page), page.evaluate(CUANTOS)["enfermedades"]
    listas, quita = ventana.locator("[data-numero^='enfermedades:']"), ventana.locator("[data-saca^='enfermedades:']")
    for van in range(antes, 6):
        vacia = listas.last
        assert vacia.locator("option").first.inner_text() == "Agregar un número…"
        vacia.select_option(index=1)
        expect(quita).to_have_count(van + 1)
    expect(listas).to_have_count(6)
    assert page.evaluate(CUANTOS)["enfermedades"] == 6
    for quedan in range(5, 0, -1):
        quita.last.click()
        expect(quita).to_have_count(quedan)
    assert page.evaluate(CUANTOS)["enfermedades"] == 1


@pytest.mark.parametrize("ancho, alto", [(1100, 768), (1366, 768), (1366, 625), (1440, 900), (1920, 1080), (390, 844), (320, 640)])
@pytest.mark.parametrize("texto", [1, 2, 4])
def test_cada_nivel_con_pocos_y_muchos_numeros_entra_y_no_pisa_nada(abre, dia_29, ancho, alto, texto):  # noqa: F811
    """Con «Números arriba» y «Tabla por departamento», el detalle hacía crecer la página hasta 517 px; ahora sus temas se corren por dentro."""
    page, _ = abre(dia_29, ancho=ancho, alto=alto, ahora=EL_29)
    son, mal = _ofrece(page), {}
    for i, (diseno, n) in enumerate(itertools.product(DISENOS, [1, 2, 6])):
        p = _vista(diseno=diseno, estilo=ESTILOS[(i + i // 6) % 6], modo="dark" if i % 2 else "light", periodo=PERIODOS[(i + i // 4) % 4], texto=texto, numeros={t: ids[:n] for t, ids in son.items()})
        f = _fallas(page, p, ancho) + page.evaluate(CORTADOS)
        if set(page.evaluate(CUANTOS).values()) != {n}:
            f.append(f"se ven {page.evaluate(CUANTOS)}")
        if f:
            mal[diseno, n, p["estilo"], p["periodo"]] = f
    assert mal == {}


@pytest.mark.parametrize("alto", [625, 768])
@pytest.mark.parametrize("texto", [1, 2])
def test_con_poco_texto_lo_que_falta_se_ve_tambien_en_una_pantalla_baja(abre, dia_29, alto, texto):  # noqa: F811
    """En una pantalla baja lo aparte se esconde y queda en la «i» (``tb-aparte``): con poco texto sobra sitio, y es lo que cambia la cifra."""
    page, _ = abre(dia_29, ancho=1366, alto=alto, ahora=EL_29)
    for periodo in ("temporada", "hoy"):
        page.evaluate(_PON, _vista(texto=texto, periodo=periodo, numeros={"servicios": ["agua"], "sanitario": ["camas"], "inundacion": ["rios"]}))
        for numero, dice in {"agua": "sin dato de Piura", "camas": "sin UCI libre: 4 dep.", "rios": "1 dejó de medir estando así"}.items():
            expect(page.locator(f"[data-kpi='{numero}']")).to_contain_text(dice, use_inner_text=True, ignore_case=True)


@pytest.mark.parametrize("alto", [625, 768])
@pytest.mark.parametrize("texto", [1, 2, 3, 4])
def test_quitar_un_numero_en_rojo_no_lo_calla_en_una_portatil(abre, dia_29, alto, texto):  # noqa: F811
    """Con un solo número de siempre y un periodo, el renglón «En rojo» se escondía en una pantalla baja: la ventana promete que se nombra igual."""
    page, _ = abre(dia_29, ancho=1366, alto=alto, ahora=EL_29)
    page.evaluate(_PON, _vista(texto=texto, periodo="semana", numeros={"sanitario": ["camas"], "enfermedades": ["dengue"]}))
    pie = page.locator(".tb-tema", has=page.locator("[data-tema='sanitario']")).locator(".tb-de-cerca")
    expect(pie).to_be_visible()
    expect(pie).to_contain_text("UCI ocupada, 5 dep.")


def test_ni_la_sala_ni_el_papel_siguen_el_texto_elegido(abre, dia_29):  # noqa: F811
    page, _ = abre(dia_29, ancho=1920, alto=1080, ahora=EL_29)
    page.click("[data-sala]")
    sala = page.evaluate(LARGO)
    page.evaluate(_PON, _vista(texto=1, periodo="hoy"))
    assert page.evaluate(LARGO) == sala and page.locator(".tb-hoja:not([hidden]) .tb-texto-1").count() == 0


@pytest.mark.parametrize("ancho, alto", [(1100, 768), (1200, 768), (1440, 900)])
def test_con_los_temas_arriba_la_pagina_entra_tambien_con_una_letra_ancha(abre, dia_29, browser_letras_anchas, ancho, alto):  # noqa: F811
    """Con DejaVu Sans, la letra del Ubuntu de GitHub, los títulos son más altos: a 1100 × 768 la página se pasaba 20 px y con la letra de aquí no se veía (#591)."""
    page, _ = abre(dia_29, ancho=ancho, alto=alto, ahora=EL_29, nav=browser_letras_anchas)
    son, mal = _ofrece(page), {}
    for diseno, estilo in itertools.product(["tira", "matriz"], ["actual", "control", "prensa"]):
        p = _vista(diseno=diseno, estilo=estilo, texto=1, periodo="mes", modo="light", numeros=son)
        if f := _fallas(page, p, ancho):
            mal[diseno, estilo] = f
    assert mal == {}


@pytest.mark.parametrize("ancho, alto", [(1366, 768), (390, 844)])
@pytest.mark.parametrize("texto", [1, 2, 3, 4])
def test_la_flecha_el_pronostico_y_su_aviso_salen_en_los_cuatro_niveles(abre, dia_29, monkeypatch, ancho, alto, texto):  # noqa: F811
    """Con menos texto se va lo que explica; lo que dice hacia dónde va, qué se espera y que aún no se puede pronosticar, no."""
    monkeypatch.setitem(CABECERAS, "Date", "Tue, 29 Dec 2026 18:20:00 GMT")  # la hora con que se pronostica es la del servidor
    page, _ = abre(dia_29, ancho=ancho, alto=alto, ahora=EL_29)
    for diseno in ("temas", "tira"):
        page.evaluate(_PON, _vista(diseno=diseno, texto=texto, periodo="temporada", numeros={"sanitario": ["camas-uci-ocupacion", "camas-dengue-uci"], "servicios": ["agua"]}))
        con, sin = (page.locator(f"[data-pantalla='1'] .tb-kpi:has([data-kpi='{k}'])") for k in ("camas-uci-ocupacion", "camas-dengue-uci"))
        expect(con.locator(".tb-giro")).to_be_visible()
        expect(con).to_contain_text("vs mismo día, semana anterior", use_inner_text=True)
        expect(con.locator(".tb-pronostico-num")).to_contain_text("Próx. sem. ≈", use_inner_text=True)
        expect(sin.locator(".tb-pronostico-num")).to_have_text("Pronóstico: aún faltan datos", use_inner_text=True)
        expect(page.locator("[data-pantalla='1'] .tb-kpi:has([data-kpi='agua']) .tb-pronostico-num")).to_have_text(re.compile(r"^Próx\. sem\. ≈ [\d,.]+ \([\d,.]+–[\d,.]+\) en curso$"), use_inner_text=True)
        assert page.evaluate(CORTADOS) == [], diseno


@pytest.mark.parametrize("texto", [1, 2])
def test_con_poco_texto_los_rios_del_periodo_siguen_diciendo_cuantos_llegaron_a_rojo(abre, dia_29, texto):  # noqa: F811
    """«25 estaciones de río» no dice cuántas estuvieron en rojo, ni que se anotan desde el 18: las dos cambian qué significa el 25."""
    page, _ = abre(_con_altos(dia_29), ancho=1366, alto=768, ahora=EL_29)
    page.evaluate(_PON, _vista(texto=texto, periodo="temporada", numeros={"inundacion": ["rios"], "huaicos": ["quebradas"]}))
    for numero, dice in {"rios": "12 llegaron a rojo y 13, a naranja; desde 18 dic", "quebradas": "12 rojo, 785 naranja; desde 18 dic"}.items():
        expect(page.locator(f"[data-pantalla='1'] .tb-kpi:has([data-kpi='{numero}'])")).to_contain_text(dice, use_inner_text=True)
