"""La señal de GLP vehicular en un navegador de verdad: junto al combustible en la página pública y en el Tablero con cuenta, con su «t»,
en teléfono y en computadora, en todos los estilos, apagada y sin dato."""
import copy
import json
import re
from datetime import datetime, timezone
from pathlib import Path

import pytest

import glp_muestra as m
from test_accesibilidad_axe import _axe_source
from test_tablero_estilos import ESTILOS
from test_tablero_lectura import CONTRASTE
from test_tablero_pantallas import CABECERAS, abre, documentos_publicos, sitio  # noqa: F401

from tools import tablero_mapa_ejemplo

pytestmark = pytest.mark.browser

DOC = json.loads((m.CONTRATO / "ejemplos" / "glp-senal.json").read_text(encoding="utf-8"))
#: El mismo, con la carretera como la dio el MTC el 31 de diciembre: así se mide en todos los estilos.
VIA = {"estado": "cerrada", "motivo": None, "reporte": {"dia": "2026-12-31", "turno": "dia"}, "desde": {"dia": "2026-12-25", "turno": "dia"}, "hasta": None,
       "tramos": ["Atico - Ocoña"], "km": [709, 782]}
CON_VIA = {**DOC, "via": VIA}
#: Dos días después de los datos, a las 10 de la mañana en Lima.
AHORA = "2026-12-31T15:00:00Z"
#: El ejemplo inventado, que trae emergencias del MINEM, con sus días corridos a los de la señal.
EXTERNO = json.loads(json.dumps(tablero_mapa_ejemplo._externo()).replace("2027-01-04", "2026-12-31").replace("2027-01-0", "2026-12-2"))
TAMANOS = {"telefono": {"width": 390, "height": 844}, "computadora": {"width": 1366, "height": 768}}
#: Lo que hace correr la página de lado o se sale del cuadro. Lo que solo oye un lector de pantalla no cuenta.
DE_LADO = """() => { const c = document.querySelector('.tb-glp').getBoundingClientRect();
  return [...(document.documentElement.scrollWidth > innerWidth ? ['la página'] : []), ...[...document.querySelectorAll('.tb-glp *')].filter((e) => e.checkVisibility() && !e.matches('.visually-hidden') && (e.getBoundingClientRect().right > c.right + 1 || e.getBoundingClientRect().left < c.left - 1)).map((e) => `se sale: ${e.className || e.tagName}`)]; }"""
CAPTURAS = Path(__file__).resolve().parents[1] / "test-results"


def _abre(browser, sitio, senal=None, ahora=AHORA, **contexto):  # noqa: F811
    """La página pública de combustible. ``senal``: qué responde el archivo; sin decirlo, el ejemplo del contrato con la carretera."""
    ctx = browser.new_context(**{"viewport": TAMANOS["computadora"], "locale": "es-PE", **contexto})
    page = ctx.new_page()
    page.clock.install(time=ahora)
    page.route("**/api/tablero/**", lambda r: r.fulfill(headers=CABECERAS, json=EXTERNO) if r.request.url.endswith("/publico") else r.fulfill(status=401, json={"error": "Inicie sesión."}))
    page.route("**/tablero/*/*.json", documentos_publicos)
    page.route("**/glp/senal.json", senal or (lambda r: r.fulfill(json=CON_VIA)))
    page.goto(f"{sitio}/tablero/#/publico/combustible")
    page.locator(".te-detalle").wait_for()
    return ctx, page


def _captura(page, nombre: str) -> None:
    CAPTURAS.mkdir(exist_ok=True)
    page.screenshot(path=str(CAPTURAS / f"glp-{nombre}.png"), full_page=True)


@pytest.mark.parametrize("tamano", TAMANOS)
def test_se_ve_junto_al_combustible_y_nada_corre_de_lado(browser, sitio, tamano):  # noqa: F811
    ctx, page = _abre(browser, sitio, viewport=TAMANOS[tamano])
    s = page.locator(".tb-glp")
    s.get_by_text("Posible desabastecimiento en Arequipa y Tacna").wait_for()
    assert re.search(r"15 de 49.*10 de 20.*no oficial.*no cuánto GLP queda.*Datos hasta el 29 dic 2026.*13 provincias revisadas", s.inner_text(), re.S)
    orden = page.evaluate("() => [...document.querySelectorAll('.te-detalle :is(.tb-lugares-t, .tb-glp, .tb-precios)')].map((e) => ['tb-lugares-t', 'tb-glp', 'tb-precios'].find((c) => e.classList.contains(c)))")
    assert orden == ["tb-lugares-t", "tb-glp", "tb-precios"], "después de las emergencias y antes de los precios"
    assert page.evaluate(DE_LADO) == []
    _captura(page, tamano)
    page.locator(".tb-glp details").evaluate_all("(l) => l.forEach((d) => { d.open = true; })")
    assert page.evaluate(DE_LADO) == []
    ctx.close()


@pytest.mark.parametrize("via, dice", [
    (VIA, "La Panamericana Sur figura cerrada en Atico - Ocoña, entre los km 709 y 782, desde el 25 dic 2026"),
    ({**VIA, "estado": "abierta", "desde": None, "tramos": [], "km": None}, "La Panamericana Sur no figura cerrada entre los km 440 y 980"),
    ({**VIA, "estado": "sin_datos", "motivo": "no_llego", "reporte": None, "desde": None, "tramos": [], "km": None}, "Carretera: s/d. No llegaron los reportes de vías del MTC"),
], ids=["cerrada", "abierta", "sin datos"])
@pytest.mark.parametrize("tamano", TAMANOS)
def test_la_carretera_va_debajo_de_los_grifos_y_no_les_cambia_nada(browser, sitio, tamano, via, dice):  # noqa: F811
    ctx, page = _abre(browser, sitio, lambda r: r.fulfill(json={**DOC, "via": via}), viewport=TAMANOS[tamano])
    s = page.locator(".tb-glp", has_text=dice)
    s.wait_for()
    texto = s.inner_text()
    assert texto.index("Posible desabastecimiento en Arequipa y Tacna") < texto.index("La carretera al sur") < texto.index(dice)
    assert page.evaluate(DE_LADO) == []
    _captura(page, f"{tamano}-carretera-{via['estado']}")
    ctx.close()


def test_la_t_es_un_superindice_del_nombre_y_no_toca_ninguna_cifra(browser, sitio):  # noqa: F811
    ctx, page = _abre(browser, sitio)
    t = page.locator(".tb-prueba")
    t.wait_for()
    assert t.count() == 1 and page.locator(".tb-glp h3").inner_text().split()[:3] == ["GLP", "vehicular", "t"]
    medidas = page.evaluate("""() => { const b = document.querySelector('.tb-prueba'), s = b.querySelector('[aria-hidden]'), n = b.parentElement.firstChild, r = document.createRange();
      r.selectNodeContents(n); const [t, w, c] = [s.getBoundingClientRect(), r.getBoundingClientRect(), b.getBoundingClientRect()];
      return { sube: (w.top + w.height / 2) - (t.top + t.height / 2), lejos: t.left - w.right, chica: parseFloat(getComputedStyle(s).fontSize) / parseFloat(getComputedStyle(b.parentElement).fontSize), ancho: c.width, alto: c.height }; }""")
    assert medidas["sube"] >= 2 and -1 <= medidas["lejos"] <= 12 and medidas["chica"] < .85, medidas
    assert medidas["ancho"] >= 24 and medidas["alto"] >= 24, medidas  # WCAG 2.5.8
    assert page.evaluate("document.querySelector('.tb-prueba').closest('p, li, td') === null")
    ctx.close()


def _explica(page):
    globo = page.locator("#explica")
    globo.wait_for()
    texto = globo.inner_text()
    assert "En prueba" in texto and "no oficial" in texto and "Solo GLP para vehículos" in texto and "el resto del país" in texto
    return globo


@pytest.mark.parametrize("como", ["puntero", "teclado", "dedo"])
def test_la_t_se_explica_con_puntero_teclado_y_dedo_y_se_cierra(browser, sitio, como):  # noqa: F811
    ctx, page = _abre(browser, sitio, **({"viewport": TAMANOS["telefono"], "has_touch": True, "is_mobile": True} if como == "dedo" else {}))
    t = page.get_by_role("button", name="en prueba: qué significa")
    t.wait_for()
    {"puntero": t.hover, "teclado": t.focus, "dedo": t.tap}[como]()
    globo = _explica(page)
    assert t.get_attribute("aria-describedby") == "explica"
    caja = globo.bounding_box()
    assert caja["x"] >= 0 and caja["x"] + caja["width"] <= page.viewport_size["width"]
    if como == "dedo":
        _captura(page, "telefono-explicada")
        page.locator(".te-dice").tap()
    else:
        page.keyboard.press("Escape")
    globo.wait_for(state="hidden")
    ctx.close()


def test_apagada_no_deja_rastro_y_el_combustible_sigue(browser, sitio):  # noqa: F811
    nada = {**DOC, "estado": "apagado", "provincias": [], "dias": [], "pais": None}
    llego = []
    ctx, page = _abre(browser, sitio, lambda r: (r.fulfill(json=nada), llego.append(1)))
    page.locator(".tb-glp").wait_for(state="detached")
    assert llego and page.locator(".tb-lugares-t").count() >= 1 and "GLP vehicular" not in page.locator("main").inner_text()
    ctx.close()


@pytest.mark.parametrize("senal, dice", [
    (lambda r: r.fulfill(status=404, body=""), "no llegó la última lectura"),
    (lambda r: r.fulfill(json={**DOC, "provincias": None}), "la última lectura no se entiende"),
    (lambda r: r.fulfill(json={**DOC, "datosHasta": "2026-12-26"}), "los últimos son del 26 dic 2026"),
], ids=["no llegó", "mal armado", "viejo"])
def test_sin_dato_lo_dice_y_el_combustible_sigue(browser, sitio, senal, dice):  # noqa: F811
    ctx, page = _abre(browser, sitio, senal)
    s = page.locator(".tb-glp", has_text=dice)
    s.wait_for()
    assert "Sin datos de GLP vehicular" in s.inner_text() and "Ninguna provincia" not in s.inner_text() and "Arequipa" not in s.inner_text()
    assert page.locator(".tb-lugares-t").count() >= 1
    ctx.close()


@pytest.mark.parametrize("tamano", TAMANOS)
def test_sin_senal_dice_que_se_comparo_y_no_que_hay_gas(browser, sitio, tamano):  # noqa: F811
    nada = {**DOC, "provincias": [{**p, "posible": False} for p in DOC["provincias"]], "dias": [{**d, "posibles": []} for d in DOC["dias"]]}
    ctx, page = _abre(browser, sitio, lambda r: r.fulfill(json=nada), viewport=TAMANOS[tamano])
    s = page.locator(".tb-glp", has_text="Ninguna provincia revisada se aparta del resto del país (28 dic y 29 dic)")
    s.wait_for()
    assert "ninguna provincia se apartó" in s.inner_text() and not re.search("señal en|normal|abastecid|Posible", s.inner_text())
    assert page.evaluate(DE_LADO) == []
    _captura(page, f"{tamano}-sin-senal")
    ctx.close()


@pytest.mark.parametrize("nivel, se_va", [(1, ["llegan uno o dos días tarde"]), (3, [])])
def test_con_poco_texto_sigue_diciendo_posible_no_oficial_que_cuenta_y_la_fecha(browser, sitio, nivel, se_va):  # noqa: F811
    ctx, page = _abre(browser, sitio)
    page.evaluate("(n) => localStorage.setItem('enso-tablero-preferencias-v1', JSON.stringify({ v: 1, texto: n }))", nivel)
    page.reload()
    s = page.locator(".tb-glp", has_text="Posible desabastecimiento en Arequipa y Tacna")
    s.wait_for()
    visible = s.inner_text()
    assert all(x in visible for x in ("no oficial", "no cuánto GLP queda", "Datos hasta el 29 dic 2026", "13 provincias revisadas")), visible
    assert ("llegan uno o dos días tarde" in visible) is not se_va
    ctx.close()


MODOS = [("actual", "light", {}), ("actual", "dark", {}), *((e, x, {}) for e in ESTILOS for x in ("light", "dark")),
         ("actual", "light", {"contraste": "mas"}), ("actual", "dark", {"contraste": "mas"}), ("actual", "light", {"tamano": 200}), ("actual", "light", {"espacio": "mas"})]


@pytest.mark.parametrize("tamano", TAMANOS)
def test_se_lee_en_todos_los_estilos_con_mas_contraste_y_con_letra_grande(browser, sitio, tamano):  # noqa: F811
    ctx, page = _abre(browser, sitio, viewport=TAMANOS[tamano])
    faltas = {}
    for estilo, modo, lectura in MODOS:
        vista = {"v": 1, "orden": {}, "plegadas": [], "ocultos": {}, "estilo": estilo, "modo": modo, "lectura": lectura}
        page.evaluate("(v) => localStorage.setItem('enso-tablero-preferencias-v1', JSON.stringify(v))", vista)
        page.reload()
        page.locator(".tb-glp ul").first.wait_for()
        page.evaluate("async () => { document.querySelectorAll('.tb-glp details').forEach((d) => { d.open = true; }); await document.fonts.ready; }")
        page.evaluate(_axe_source())
        reglas = "'color-contrast-enhanced', 'color-contrast'" if lectura.get("contraste") else "'color-contrast'"
        faltas[f"{estilo} {modo} {lectura}"] = page.evaluate(DE_LADO) + page.evaluate(CONTRASTE.replace(".tb-main", ".tb-glp").replace("'color-contrast-enhanced', 'color-contrast'", reglas))
    assert faltas == dict.fromkeys(faltas, [])
    ctx.close()


@pytest.mark.parametrize("tamano", TAMANOS)
def test_axe_no_encuentra_faltas_ni_con_la_explicacion_abierta(browser, sitio, tamano):  # noqa: F811
    ctx, page = _abre(browser, sitio, viewport=TAMANOS[tamano])
    page.locator(".tb-prueba").focus()
    _explica(page)
    page.locator(".tb-glp details").evaluate_all("(l) => l.forEach((d) => { d.open = true; })")
    page.evaluate(_axe_source())
    assert page.evaluate("async () => (await axe.run({ include: [['.tb-glp'], ['#explica']] })).violations.map((v) => `${v.id}: ${v.nodes[0].html.slice(0, 120)}`)") == []
    ctx.close()


@pytest.mark.parametrize("ancho, alto", [(390, 844), (1366, 768)])
def test_con_cuenta_sale_en_el_detalle_y_en_su_ventana_y_no_cambia_ningun_nivel(abre, monkeypatch, ancho, alto):  # noqa: F811
    monkeypatch.setitem(CABECERAS, "Date", "Thu, 31 Dec 2026 15:00:00 GMT")  # manda la hora del servidor: con la del 4 de enero, los datos ya no están vigentes
    docs = {"externo": EXTERNO, "interno": None, "prospectiva": None}
    page, _ = abre(copy.deepcopy(docs), ruta="#/detalle/combustible", ancho=ancho, alto=alto, ahora=datetime(2026, 12, 31, 15, tzinfo=timezone.utc))
    page.locator(".tb-glp", has_text="Posible desabastecimiento en Arequipa y Tacna").wait_for()
    assert page.evaluate(DE_LADO) == []
    page.evaluate("location.hash = '#/indicadores'")
    tarjeta = page.locator("[data-dimension=combustible]").first
    tarjeta.wait_for()
    assert page.locator(".tb-glp").count() == 0 and "GLP vehicular" not in page.locator(".tb-main").inner_text(), "la señal no sale fuera del detalle de combustible"
    tarjeta.click()
    ventana = page.locator("dialog[open]")
    ventana.locator(".tb-prueba").focus()
    assert "En prueba" in ventana.locator("#explica").inner_text(), "la explicación sale dentro de la ventana, no debajo"
    page.keyboard.press("Escape")
    ventana.locator("#explica").wait_for(state="hidden")
    assert ventana.count() == 1, "Escape cierra primero la explicación"
