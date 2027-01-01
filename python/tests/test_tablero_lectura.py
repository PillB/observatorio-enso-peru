"""«Lectura», en «Personalizar»: tamaño, contraste, letra, espacio y movimiento. Las cuentas están en ``tablero-lectura.test.mjs``; aquí, que se
vea bien: nada cortado, ninguna palabra partida, el contraste medido por axe y que ni el papel ni el Modo sala se rompan."""

from __future__ import annotations

import json
import os
import subprocess
from pathlib import Path

import pytest
from conftest import _carpeta_dejavu
from test_accesibilidad_axe import _axe_source
from test_geo_console import _need_node
from test_tablero_estilos import _con
from test_tablero_indicadores import DISENOS
from test_tablero_pantallas import abre, sitio  # noqa: F401
from test_tablero_personal import _abre_ventana, _guardada, _pon, dia_real  # noqa: F401
from test_tablero_vivo import _en_sala

expect = pytest.importorskip("playwright.sync_api").expect
TODO = {"tamano": 200, "contraste": "mas", "letra": "legible", "espacio": "mas", "quieto": True}
ESTILOS = ["informe", "prensa", "control", "senal", "fichas"]
PANTALLAS = ["", "#/viene", "#/detalle", "#/indicadores"]
RAIZ = "() => parseFloat(getComputedStyle(document.documentElement).fontSize)"
#: Los atributos que «Lectura» deja en la página.
PUESTO = "() => ({ ...document.documentElement.dataset })"
#: Lo que se corta sin poder correrse, lo que se sale de su sección, las palabras partidas en dos renglones y si la página se corre de lado.
FALTAS = """() => {
  const se = (e) => e.checkVisibility() && !e.closest('svg, .visually-hidden, .tb-cinta-via, .tb-detalle, .tb-mapa-t, .tb-sub');
  const nombre = (e) => e.className || e.tagName, van = [], raiz = document.querySelector('dialog[open]') || document.querySelector('.tb-main');
  for (const e of raiz.querySelectorAll('*')) {
    if (!se(e) || e.clientWidth < 2 || e.matches('select')) continue; // un «select» cerrado corta su texto en todo navegador; abierto se lee entero
    const c = getComputedStyle(e);
    for (const [eje, sobra] of [['overflowX', e.scrollWidth - e.clientWidth], ['overflowY', e.scrollHeight - e.clientHeight]]) if (/hidden|clip/.test(c[eje]) && sobra > 2) van.push(`cortado: ${nombre(e)}`);
    const p = e.closest('.tb-panel');
    if (p && e.getBoundingClientRect().right > p.getBoundingClientRect().right + 1) van.push(`se sale: ${nombre(e)}`);
  }
  const textos = document.createTreeWalker(raiz, NodeFilter.SHOW_TEXT);
  while (textos.nextNode()) {
    const n = textos.currentNode;
    if (!se(n.parentElement)) continue;
    for (const m of n.data.matchAll(/[\\p{L}\\d]+/gu)) {
      const r = document.createRange(); r.setStart(n, m.index); r.setEnd(n, m.index + m[0].length);
      if (new Set([...r.getClientRects()].map((x) => Math.round(x.top))).size > 1) van.push(`partida: ${m[0]}`);
    }
  }
  if (document.documentElement.scrollWidth > innerWidth) van.push(`de lado: ${document.documentElement.scrollWidth - innerWidth} px`);
  if (raiz.open && raiz.scrollWidth > raiz.clientWidth) van.push(`de lado: la ventana, ${raiz.scrollWidth - raiz.clientWidth} px`);
  return [...new Set(van)];
}"""

CONTRASTE = "async () => (await axe.run('.tb-main', { runOnly: ['color-contrast-enhanced', 'color-contrast'] })).violations.flatMap((v) => v.nodes.map((n) => `${n.any[0].data.contrastRatio} ${n.any[0].data.fgColor} ${n.any[0].data.bgColor} ${n.html.slice(0, 90)}`))"


def _lee(page, **lectura):
    """Deja guardada una vista con esas opciones y recarga, como quien vuelve al día siguiente."""
    _pon(page, {"v": 1, "orden": {}, "plegadas": [], "ocultos": {}, "periodo": "hoy", "lectura": lectura})


def test_la_logica_con_node():
    r = subprocess.run([_need_node(), "--test", str(Path(__file__).parent / "js/tablero-lectura.test.mjs")], capture_output=True, text=True, timeout=120)
    assert r.returncode == 0, r.stdout[-6000:] + r.stderr[-2000:]
    assert "# fail 0" in r.stdout and "# skipped 0" in r.stdout


def test_la_letra_va_con_su_licencia_y_sale_de_este_sitio():
    letras = Path(__file__).resolve().parents[2] / "public/assets/fuentes/lectura"
    assert "SIL OPEN FONT LICENSE Version 1.1" in (letras / "atkinson-hyperlegible-next-OFL.txt").read_text(encoding="utf-8")
    assert (letras / "atkinson-hyperlegible-next.woff2").read_bytes()[:4] == b"wOF2"


@pytest.mark.browser
@pytest.mark.parametrize("ruta", PANTALLAS)
@pytest.mark.parametrize("ancho, alto", [(1366, 768), (1920, 1080), (390, 844)])
def test_agrandada_no_se_corta_ni_se_parte_ninguna_palabra(abre, dia_real, ruta, ancho, alto):  # noqa: F811
    page, _ = abre(dia_real, ruta, ancho=ancho, alto=alto)
    faltas, base = {}, page.evaluate(RAIZ)
    assert page.evaluate(FALTAS) == [], "sin elegir nada"
    for lectura in ({"tamano": 90}, {"tamano": 115}, {"tamano": 130}, {"tamano": 150}, {"tamano": 200}, {"espacio": "mas"}, {"letra": "legible"}):
        _lee(page, **lectura)
        faltas[json.dumps(lectura)] = page.evaluate(FALTAS)
        if lectura.get("tamano", 0) > 100:
            assert page.evaluate(RAIZ) >= base * lectura["tamano"] / 100 - 0.1, lectura
    assert faltas == dict.fromkeys(faltas, [])


@pytest.mark.browser
@pytest.mark.parametrize("letra", ["browser", "browser_letras_anchas"])
@pytest.mark.parametrize("diseno", [d for d in DISENOS if d != "temas"])
def test_los_otros_disenos_tambien_se_agrandan(abre, request, dia_real, diseno, letra):  # noqa: F811
    page, _ = abre(dia_real, ancho=1920, alto=1080, nav=request.getfixturevalue(letra))
    faltas = {}
    for lectura in ({"tamano": 130}, {"tamano": 200}, {"espacio": "mas"}):
        _pon(page, {"v": 1, "orden": {}, "plegadas": [], "ocultos": {}, "periodo": "hoy", "diseno": diseno, "lectura": lectura})
        faltas[json.dumps(lectura)] = page.evaluate(FALTAS)
    assert faltas == dict.fromkeys(faltas, [])


@pytest.mark.browser
@pytest.mark.parametrize("tema", ["light", "dark"])
@pytest.mark.parametrize("ruta", PANTALLAS)
def test_con_mas_contraste_todo_texto_llega_a_7_a_1(abre, dia_real, tema, ruta):  # noqa: F811
    """axe mide lo que se ve, con su regla AAA (WCAG 1.4.6). Sin la opción, esa regla encuentra faltas: si no, esta prueba no diría nada."""
    page, _ = abre(dia_real, ruta)
    page.emulate_media(color_scheme=tema)
    page.evaluate(_axe_source())
    assert page.evaluate(CONTRASTE), "sin elegir nada tenía que faltar"
    _lee(page, contraste="mas")
    page.evaluate(_axe_source())
    assert page.evaluate(CONTRASTE) == []
    if ruta == "":
        _abre_ventana(page)
        assert page.evaluate(CONTRASTE.replace(".tb-main", "#personalizar")) == []


@pytest.mark.browser
@pytest.mark.parametrize("modo", ["light", "dark"])
@pytest.mark.parametrize("estilo", ESTILOS)
def test_cada_estilo_acepta_cada_opcion(abre, dia_real, estilo, modo):  # noqa: F811
    """El estilo manda en los colores, las letras y las formas; «Lectura» le gana donde los dos hablan de lo mismo."""
    page, _ = abre(dia_real, ancho=1920, alto=1080)
    faltas = {}
    for lectura in ({"tamano": 130}, {"tamano": 200}, {"espacio": "mas"}, {"letra": "legible", "contraste": "mas"}):
        _con(page, estilo, modo, lectura=lectura)
        faltas[json.dumps(lectura)] = page.evaluate(FALTAS)
        if "espacio" in lectura:
            faltas["junta"] = page.evaluate("() => [...document.querySelectorAll('.tb-main :is(h1, h2, h3, b, p, span)')].filter((e) => e.checkVisibility() && parseFloat(getComputedStyle(e).letterSpacing) < parseFloat(getComputedStyle(e).fontSize) * 0.119).map((e) => e.className || e.tagName)")
    faltas["otra letra"] = page.evaluate("() => [...new Set([...document.querySelectorAll('.tb-main *:not(svg, svg *, .tb-i, .tb-giro)')].filter((e) => e.checkVisibility()).map((e) => getComputedStyle(e).fontFamily).filter((f) => !f.includes('Atkinson')))]")
    page.evaluate(_axe_source())
    faltas["contraste"] = page.evaluate(CONTRASTE)
    assert faltas == dict.fromkeys(faltas, [])


@pytest.mark.browser
@pytest.mark.parametrize("ancho, alto", [(1366, 768), (390, 844)])
def test_en_la_ventana_se_agranda_con_el_teclado_se_deshace_y_queda_al_volver_a_la_original(abre, dia_real, ancho, alto):  # noqa: F811
    page, _ = abre(dia_real, ancho=ancho, alto=alto)
    antes = page.evaluate(RAIZ)
    ventana = _abre_ventana(page)
    mas = ventana.get_by_role("button", name="Letra más grande")
    mas.focus()
    for _ in range(5):
        page.keyboard.press("Enter")
        expect(mas).to_be_focused()
        expect(mas).to_be_in_viewport()
    expect(mas).to_have_attribute("aria-disabled", "true")
    expect(ventana).to_contain_text("Tamaño de la letra: 200 %")
    expect(ventana.get_by_role("status")).to_have_text("Letra al 200 %.")
    assert page.evaluate(RAIZ) >= antes * 2 - 0.1
    assert page.evaluate(FALTAS) == []
    ventana.get_by_label("Letra que distingue mejor").check()
    ventana.get_by_label("Más espacio").check()
    assert _guardada(page)["lectura"] == {"tamano": 200, "letra": "legible", "espacio": "mas"}
    assert page.evaluate("async () => { await document.fonts.ready; return document.fonts.check(\"16px 'Atkinson Hyperlegible Next'\"); }")
    ventana.get_by_label("Mostrar una marca de color").check()
    ventana.get_by_role("button", name="Volver a la vista original").click()
    assert _guardada(page)["lectura"]["tamano"] == 200 and not _guardada(page)["marcas"]
    ventana.get_by_role("button", name="Deshacer estos cambios").click()
    assert page.evaluate(RAIZ) == pytest.approx(antes, abs=0.1)
    assert page.evaluate("Object.keys(document.documentElement.dataset)") == []


@pytest.mark.browser
def test_sin_movimiento_detiene_la_cinta_al_momento_y_lo_del_equipo_vale_sin_elegir_nada(abre, dia_real):  # noqa: F811
    page, _ = abre(dia_real)
    corren = "() => document.getAnimations().filter((a) => a.playState === 'running').length"
    assert page.evaluate(corren) == 1
    ventana = _abre_ventana(page)
    ventana.get_by_label("Sin movimiento").check()
    assert page.evaluate(corren) == 0
    expect(page.locator(".tb-cinta-via")).to_have_attribute("tabindex", "0")  # quieta, se corre a mano
    ventana.get_by_label("Sin movimiento").uncheck()
    assert page.evaluate(corren) == 1
    page.emulate_media(reduced_motion="reduce", contrast="more")
    expect(page.locator("html[data-quieto='si'][data-contraste='mas']")).to_have_count(1)
    assert page.evaluate(corren) == 0
    expect(ventana.get_by_label("Sin movimiento")).to_be_checked()
    expect(ventana.get_by_label("Sin movimiento")).to_be_disabled()  # manda el equipo
    ventana.get_by_label("Más contraste").uncheck()
    expect(page.locator("html[data-contraste]")).to_have_count(0)
    assert _guardada(page)["lectura"] == {"contraste": "no"}


@pytest.mark.browser
def test_el_modo_sala_y_el_papel_no_cambian_de_medidas(abre, dia_real):  # noqa: F811
    """Los dos tienen su propia letra: con la de una persona, la pantalla de la sala no entraba."""
    MEDIDAS = "() => [getComputedStyle(document.documentElement).fontSize, document.documentElement.scrollHeight, [...document.querySelectorAll('.tb-panel')].map((e) => Math.round(e.getBoundingClientRect().width))]"
    dice = {}
    for lectura in ({}, TODO):
        page, _ = abre(dia_real, ancho=1920, alto=1080)
        _lee(page, **lectura)
        page.emulate_media(media="print")
        page.evaluate("dispatchEvent(new Event('beforeprint'))")
        papel = page.evaluate(MEDIDAS)
        page.evaluate("dispatchEvent(new Event('afterprint'))")
        page.emulate_media(media="screen")
        assert page.evaluate(PUESTO) == ({} if not lectura else {"tamano": "200", "contraste": "mas", "letra": "legible", "espacio": "mas", "quieto": "si", "amplia": "si"})
        _en_sala(page)
        assert page.evaluate(PUESTO) == ({} if not lectura else {"contraste": "mas", "quieto": "si"})  # en la sala valen esos dos
        dice[len(lectura)] = papel, page.evaluate(MEDIDAS)
    assert dice[0] == dice[len(TODO)]


@pytest.mark.browser
def test_vale_en_el_ingreso_y_un_guardado_roto_no_impide_entrar(abre, dia_real):  # noqa: F811
    page, _ = abre(dia_real, sesion=False)
    antes = page.evaluate(RAIZ)
    for lectura, veces in (({"tamano": 150, "contraste": "mas"}, 1.5), ({"tamano": "enorme", "letra": 7}, 1)):
        page.evaluate("(l) => localStorage.setItem('enso-tablero-preferencias-v1', JSON.stringify({ v: 1, orden: {}, plegadas: [], ocultos: {}, lectura: l }))", lectura)
        page.reload()
        expect(page.locator("#ingreso")).to_be_visible()
        assert page.evaluate(RAIZ) >= antes * veces - 0.1
        assert page.evaluate(FALTAS) == []


#: Las páginas sin cuenta y lo que muestra cada una cuando terminó de llegar.
PUBLICAS = {"agua": ".te-detalle", "vias": ".te-detalle", "combustible": ".te-detalle", "medicinas": ".te-detalle", "precios": ".te-detalle", "protestas": ".te-detalle",
            "dengue": ".den-lista", "tormentas": "[data-clase]"}


def _publica(page, cual: str) -> None:
    page.evaluate("(c) => { location.hash = `#/publico/${c}`; }", cual)
    page.locator(f"#publica {PUBLICAS[cual]}").first.wait_for()
    page.wait_for_load_state("networkidle")


@pytest.mark.browser
@pytest.mark.parametrize("cual", PUBLICAS)
def test_las_paginas_publicas_tambien_se_agrandan_en_un_telefono(abre, dia_real, cual):  # noqa: F811
    """Al doble, «Agua» medía 51 613 px de alto, con una letra por renglón: la prueba de las pantallas con cuenta no la miraba."""
    page, _ = abre(dia_real, ancho=390, alto=844)
    faltas = {}
    for lectura in ({}, {"tamano": 150}, {"tamano": 200}, {"espacio": "mas"}):
        page.evaluate("location.hash = ''")
        _lee(page, **lectura)
        _publica(page, cual)
        faltas[json.dumps(lectura)] = page.evaluate(FALTAS)
    assert faltas == dict.fromkeys(faltas, [])


@pytest.fixture
def con_barras(playwright, browser_letras_anchas, tmp_path):
    """Chromium con sus barras de desplazamiento, que ocupan ancho en una computadora (las pruebas las esconden), y con la letra ancha."""
    exe, letras = os.environ.get("PW_CHROMIUM"), tmp_path / "fonts.conf"
    letras.write_text(f'<?xml version="1.0"?>\n<fontconfig><include ignore_missing="yes">/etc/fonts/conf.d</include><dir>{_carpeta_dejavu()}</dir><cachedir>{tmp_path}</cachedir></fontconfig>\n', encoding="utf-8")
    b = playwright.chromium.launch(ignore_default_args=["--hide-scrollbars"], env={**os.environ, "FONTCONFIG_FILE": str(letras)}, **({"executable_path": exe} if exe else {}))
    yield b
    b.close()


@pytest.mark.browser
def test_con_la_letra_ancha_y_el_periodo_en_la_cabecera_no_se_corta_ninguna_pestana(abre, dia_real, browser_letras_anchas):  # noqa: F811
    for ancho, alto in ((1300, 768), (1366, 768), (1440, 900), (1920, 1080)):
        page, _ = abre(dia_real, "#/indicadores", ancho=ancho, alto=alto, nav=browser_letras_anchas)
        assert page.evaluate(FALTAS) == [], ancho


@pytest.mark.browser
@pytest.mark.parametrize("nav", ["browser", "browser_letras_anchas", "con_barras"])
def test_el_detalle_agrandado_no_parte_una_cifra_ni_esconde_el_boton_de_cerrar(abre, request, dia_real, nav):  # noqa: F811
    page, _ = abre(dia_real, ancho=390, alto=844, nav=request.getfixturevalue(nav))
    faltas = {}
    for lectura in ({}, {"tamano": 200}, {"espacio": "mas"}):
        _lee(page, **lectura)
        temas = page.locator("[data-seccion='afuera'] .tb-tema-cab [data-tema]")
        assert temas.count() == 5
        for boton in temas.all():
            boton.click()
            expect(page.locator("#detalle").get_by_role("button", name="Cerrar")).to_be_in_viewport(ratio=1)
            faltas[f"{lectura} {boton.inner_text()}"] = page.evaluate(FALTAS)
            page.locator("#detalle").get_by_role("button", name="Cerrar").click()
    assert faltas == dict.fromkeys(faltas, [])


@pytest.mark.browser
def test_al_salir_de_la_sala_vuelve_la_letra_elegida_en_el_ingreso_y_en_una_pagina_publica(abre, dia_real):  # noqa: F811
    page, api = abre(dia_real, ancho=1920, alto=1080)
    _lee(page, tamano=150)
    grande = page.evaluate(RAIZ)
    _en_sala(page)
    assert page.evaluate(RAIZ) < grande
    _publica(page, "agua")
    assert page.evaluate(RAIZ) == grande  # la sala espera detrás: aquí lee una persona
    page.evaluate("location.hash = ''")
    expect(page.locator("html.tb-sala")).to_have_count(1)
    assert "tamano" not in page.evaluate(PUESTO)
    api.sesion = False
    page.locator("[data-salir]").click()
    expect(page.locator("#ingreso")).to_be_visible()
    assert page.evaluate(RAIZ) == grande


@pytest.mark.browser
def test_sin_ingresar_el_papel_sale_igual_y_llega_lo_que_se_elige_en_otra_pestana(abre, dia_real):  # noqa: F811
    page, _ = abre(dia_real, sesion=False)
    antes = page.evaluate(RAIZ)
    otra = page.context.new_page()
    otra.goto(page.url.split("/tablero/")[0] + "/tablero/tablero.css")
    otra.evaluate("(l) => localStorage.setItem('enso-tablero-preferencias-v1', JSON.stringify({ v: 1, orden: {}, plegadas: [], ocultos: {}, lectura: l }))", {"tamano": 200, "contraste": "mas"})
    expect(page.locator("html[data-tamano='200'][data-contraste='mas']")).to_have_count(1)
    assert page.evaluate(RAIZ) >= antes * 2 - 0.1
    _publica(page, "dengue")
    reglas = "() => [...document.styleSheets].flatMap((h) => [...h.cssRules]).filter((r) => r.media).map((r) => r.media.mediaText)"
    en_pantalla = page.evaluate(reglas)
    page.evaluate("dispatchEvent(new Event('beforeprint'))")
    assert not {"tamano", "amplia"} & set(page.evaluate(PUESTO))
    en_papel = page.evaluate(reglas)
    page.evaluate("dispatchEvent(new Event('afterprint'))")
    assert page.evaluate(PUESTO)["tamano"] == "200" and page.evaluate(reglas) == en_pantalla
    assert "(max-width: 1099px)" in en_papel and "(max-width: 1099px)" not in en_pantalla


@pytest.mark.browser
def test_agrandar_y_despues_maximizar_la_ventana_deja_al_dia_lo_que_dice(abre, dia_real):  # noqa: F811
    page, _ = abre(dia_real, ancho=1366, alto=768)
    ventana = _abre_ventana(page)
    expect(ventana.get_by_text("De izquierda a derecha").first).to_be_visible()
    for _ in range(3):
        ventana.get_by_role("button", name="Letra más grande").click()
    expect(ventana.get_by_text("De arriba abajo").first).to_be_visible()
    page.set_viewport_size({"width": 1920, "height": 1080})
    expect(ventana.get_by_text("De izquierda a derecha").first).to_be_visible()


#: Lo que cae sobre cada «i»: en su centro y hacia sus cuatro bordes tiene que responder ella, y la flecha no puede ir encima de ningún texto.
TAPADAS = """() => {
  const van = [], raiz = document.querySelector('dialog[open]') || document.querySelector('.tb-main'), cruza = (a, b) => Math.min(a.right, b.right) - Math.max(a.left, b.left) > 1 && Math.min(a.bottom, b.bottom) - Math.max(a.top, b.top) > 1;
  for (const i of raiz.querySelectorAll('.tb-kpi > .tb-i')) {
    if (!i.checkVisibility()) continue;
    i.scrollIntoView({ block: 'center' });
    const c = i.getBoundingClientRect(), nombre = i.dataset.lista;
    for (const [dx, dy] of [[0, 0], [0, -0.45], [0, 0.45], [-0.45, 0], [0.45, 0]]) {
      const hay = document.elementFromPoint(c.left + c.width * (0.5 + dx), c.top + c.height * (0.5 + dy));
      if (hay !== i) van.push(`${nombre}: la tapa ${hay?.className}`);
    }
    const flecha = i.parentElement.querySelector(':scope > .tb-giro, .tb-dos');
    if (!flecha) continue;
    const textos = document.createTreeWalker(raiz, NodeFilter.SHOW_TEXT);
    while (textos.nextNode()) {
      const n = textos.currentNode;
      if (flecha.contains(n) || !n.data.trim() || !n.parentElement.checkVisibility() || n.parentElement.closest('.visually-hidden')) continue;
      const r = document.createRange(); r.selectNodeContents(n);
      if ([...r.getClientRects()].some((x) => cruza(x, flecha.getBoundingClientRect()))) van.push(`${nombre}: la flecha pisa «${n.data.trim().slice(0, 20)}»`);
    }
  }
  return [...new Set(van)];
}"""


@pytest.mark.browser
@pytest.mark.parametrize("ancho, alto", [(1366, 768), (1920, 1080), (390, 844)])
def test_agrandada_la_flecha_no_tapa_la_i(abre, dia_real, ancho, alto):  # noqa: F811
    page, _ = abre(dia_real, ancho=ancho, alto=alto, periodo="temporada")
    assert page.locator(".tb-kpi:has(> .tb-giro, .tb-dos) > .tb-i:visible").count() >= 2
    faltas = {}
    for tamano in (90, 100, 115, 130, 150, 200):
        _pon(page, {"v": 1, "orden": {}, "plegadas": [], "ocultos": {}, "periodo": "temporada", "lectura": {"tamano": tamano}})
        faltas[tamano] = page.evaluate(TAPADAS)
        page.locator("[data-seccion='afuera'] .tb-tema-cab [data-tema]").first.click()
        # La ventana se abre debajo del puntero y puede salir la explicación de un número: es del puntero, y no de la flecha. Se cierra un momento después de apartarlo.
        page.mouse.move(0, 0)
        expect(page.locator(".tb-explica")).to_be_hidden()
        faltas[f"{tamano}, en la ventana"] = page.evaluate(TAPADAS)
        page.keyboard.press("Escape")
    assert faltas == dict.fromkeys(faltas, [])
