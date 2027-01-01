"""Los efectos de «Personalizar»: apagados no cambian nada; prendidos marcan lo que cambió, sin repetirse, sin fingir y sin moverse si no se quiere.
Qué cuenta como un cambio se prueba con ``tablero-efectos.test.mjs``; aquí, lo que solo se ve en un navegador.
"""

from __future__ import annotations

import copy
import importlib.util
import subprocess
from pathlib import Path

import pytest
from test_geo_console import _need_node
from test_tablero_pantallas import AXE, CABECERAS, DESBORDES, EJEMPLOS, abre, sitio  # noqa: F401
from test_tablero_personal import WCAG, _abre_ventana, _guardada, _llega, _pon, _vista, dia_real  # noqa: F401
from test_tablero_vivo import _en_sala

expect = pytest.importorskip("playwright.sync_api").expect

TODOS = ["brillo", "mapa", "rojo", "novedades", "pulso", "fuerte"]
#: Todo lo que alguien pide mover, con lo que dura en total. Se anota desde antes de que la página cargue.
ANOTA = """() => { window.movidos = []; const de = Element.prototype.animate;
  Element.prototype.animate = function (cuadros, como) { window.movidos.push({ clase: this.getAttribute('class'), dice: this.textContent.slice(0, 80), dura: como.duration * (como.iterations || 1), veces: (como.iterations || 1) * 1000 / (como.duration * (como.iterations || 1)) }); return de.call(this, cuadros, como); }; }"""
MARCAS = "() => document.querySelectorAll('.tb-ef, .tb-ondas, .tb-novedades').length"


def test_la_logica_con_node():
    archivo = Path(__file__).parent / "js" / "tablero-efectos.test.mjs"
    r = subprocess.run([_need_node(), "--test", str(archivo)], capture_output=True, text=True, timeout=120)
    assert r.returncode == 0, r.stdout[-6000:] + r.stderr[-2000:]
    assert "# fail 0" in r.stdout and "# skipped 0" in r.stdout


def _lluvia(docs: dict, rango: int, solo: str = "") -> dict:
    """El nivel de los avisos de lluvia. Con ``solo``, el de ese departamento."""
    for i in docs["externo"]["indicadores"]:
        if i["dimension"] == "lluvia" and i["nivel"] and i["ambito"]["codigo"].startswith(solo):
            i["nivel"]["rango"], i["valor"] = rango, rango + 1
    return docs


def _calma() -> dict:
    """El ejemplo del contrato con todo aviso en amarillo: nada en rojo todavía."""
    docs = _lluvia(copy.deepcopy(EJEMPLOS), 1)
    for i in docs["externo"]["indicadores"]:
        if i["nivel"] and (i["nivel"]["rango"] or 0) > 1:
            i["nivel"]["rango"] = 1
    return docs


def _con(abre, efectos, **como):  # noqa: F811
    page, api = abre(_calma(), **como)
    page.add_init_script(f"({ANOTA})()")
    _pon(page, _vista(efectos=efectos))
    return page, api


def _sube(page, api, minuto=11, rango=3, solo=""):
    _lluvia(api.docs, rango, solo)
    _llega(page, api, minuto)


def _movidos(page, clase=""):
    """Sin la cinta de rojos, que ya estaba y tiene su propio «Detener»."""
    return [x for x in page.evaluate("window.movidos") if clase in (x["clase"] or "") and x["clase"] != "tb-cinta-tren"]


@pytest.fixture
def corre_la_hora(monkeypatch):
    """La API de mentira contesta siempre la misma hora, y el Tablero le cree a ella: sin esto, los quince minutos no pasan nunca."""
    monkeypatch.delitem(CABECERAS, "Date")


@pytest.mark.browser
def test_de_siempre_nada_se_marca_ni_se_mueve_aunque_llegue_un_rojo(abre):  # noqa: F811
    page, api = _con(abre, [])
    expect(page.locator("#cinta")).not_to_contain_text("Lluvia")
    _sube(page, api)
    expect(page.locator("#cinta")).to_contain_text("Lluvia")
    assert page.evaluate(MARCAS) == 0 and _movidos(page) == []
    assert page.locator("#anuncio").inner_text() == ""
    expect(page.locator(".tb-abajo")).to_contain_text("Lo próximo")


@pytest.mark.browser
def test_un_rojo_nuevo_queda_marcado_hasta_visto_y_no_vuelve_a_latir(abre, corre_la_hora):  # noqa: F811
    page, api = _con(abre, ["rojo"])
    assert page.evaluate(MARCAS) == 0, "al abrir no hay con qué comparar"
    _sube(page, api)
    rojo, barra = page.locator(".tb-ef-rojo"), page.locator(".tb-novedades")
    expect(rojo).to_have_count(1)
    expect(barra).to_contain_text("Rojo nuevo 1 de 1. Lluvia")
    expect(page.locator("#anuncio")).to_contain_text("a rojo")
    assert len(_movidos(page)) == 1
    for minuto in (12, 13):
        _llega(page, api, minuto)
    page.clock.run_for(16 * 60_000)  # más que los 15 minutos de un cambio cualquiera
    expect(rojo).to_have_count(1)
    assert len(_movidos(page)) == 1, "el Tablero se redibuja cada minuto, y el latido no vuelve a empezar"
    page.click("[data-visto]")
    expect(rojo).to_have_count(0)
    expect(page.locator(".tb-abajo")).to_contain_text("Lo próximo")
    assert page.evaluate("document.activeElement.className") == "tb-banda", "quien usa el teclado no pierde su lugar"


@pytest.mark.browser
def test_un_rojo_que_baja_deja_de_estar_marcado_solo(abre):  # noqa: F811
    page, api = _con(abre, ["rojo"])
    _sube(page, api)
    expect(page.locator(".tb-ef-rojo")).to_have_count(1)
    _sube(page, api, 12, rango=1)
    expect(page.locator(".tb-ef-rojo")).to_have_count(0)
    expect(page.locator(".tb-novedades")).to_have_count(0)


@pytest.mark.browser
def test_el_brillo_dura_poco_y_su_borde_quince_minutos(abre, corre_la_hora):  # noqa: F811
    page, api = _con(abre, ["brillo"])
    _sube(page, api, rango=2)
    borde = page.locator(".tb-ef-cambio", has_text="aviso de lluvia")
    expect(borde).to_have_count(1)
    brillos = "movidos.filter((x) => x.dice.includes('aviso de lluvia')).length"
    assert page.evaluate(brillos) == 1
    page.clock.run_for(14 * 60_000)
    expect(borde).to_have_count(1)
    page.clock.run_for(2 * 60_000)
    expect(borde).to_have_count(0)
    assert page.evaluate(brillos) == 1


@pytest.mark.browser
def test_en_el_mapa_se_marca_solo_el_departamento_que_cambio_y_cambiar_de_capa_no_es_una_novedad(abre):  # noqa: F811
    page, api = _con(abre, ["mapa"])
    ondas = page.locator(".tb-onda")
    page.locator('[data-seccion="mapa"] button', has_text="Lo más grave").click()
    page.locator('[data-seccion="mapa"] button', has_text="Dónde coinciden").first.click()
    expect(ondas).to_have_count(0)
    _sube(page, api, solo="20")
    expect(ondas).to_have_count(1)
    assert ondas.get_attribute("d") == page.locator('path[data-depto="20"]').first.get_attribute("d")
    assert len(_movidos(page, "tb-onda")) == 1
    assert page.evaluate("(e) => getComputedStyle(e).stroke", ondas.element_handle()) == "rgb(14, 116, 144)", "el borde del mapa le ganaba y salía blanco"
    assert page.evaluate("[...document.querySelector('.tb-ondas').parentElement.children].findLastIndex((e) => e.matches('.tb-ondas')) < [...document.querySelector('.tb-ondas').parentElement.children].findIndex((e) => e.matches('text'))"), "la cifra va encima"
    _llega(page, api, 12)
    expect(ondas).to_have_count(1)
    assert len(_movidos(page, "tb-onda")) == 1
    page.locator('[data-seccion="mapa"] button', has_text="Lo más grave").click()
    expect(ondas).to_have_count(0)


@pytest.mark.browser
def test_cambiar_de_periodo_no_es_una_novedad(abre):  # noqa: F811
    page, _ = _con(abre, ["brillo", "mapa", "rojo", "novedades"])
    antes = page.evaluate("document.querySelectorAll('.tb-ef-cambio, .tb-ef-rojo, .tb-ondas').length")
    for nombre in ("Último mes", "Desde el 1 nov", "Hoy"):
        page.get_by_role("button", name=nombre, exact=True).click()
        assert page.evaluate("document.querySelectorAll('.tb-ef-cambio, .tb-ef-rojo, .tb-ondas').length") == antes == 0
    assert _movidos(page) == []


@pytest.mark.browser
def test_la_linea_late_una_vez_por_lectura_y_no_si_falla(abre):  # noqa: F811
    page, api = _con(abre, ["pulso"])
    assert _movidos(page) == []
    _llega(page, api, 11)
    assert len(_movidos(page, "tb-latido")) == 1
    page.route("**/api/tablero/**", lambda r: r.abort())
    page.clock.run_for(61_000)
    assert len(_movidos(page, "tb-latido")) == 1


@pytest.mark.browser
@pytest.mark.parametrize("como", ["el equipo", "«Lectura»"])
def test_sin_movimiento_nada_se_mueve_y_se_dice_igual(abre, como):  # noqa: F811
    page, api = _con(abre, TODOS)
    if como == "el equipo":
        page.emulate_media(reduced_motion="reduce")
    else:
        page.click("[data-personalizar='boton']")
        page.get_by_label("Sin movimiento").check()
        page.click("[data-listo]")
    _sube(page, api)
    expect(page.locator(".tb-ef-rojo")).to_have_count(1)
    expect(page.locator(".tb-novedades")).to_contain_text("Rojo nuevo")
    expect(page.locator(".tb-onda").first).to_be_attached()
    page.click("[data-personalizar='boton']")
    expect(page.locator(".tb-efectos .tb-aviso")).to_contain_text("menos movimiento")
    page.click("[data-ejemplo]")
    expect(page.locator(".tb-ef-muestra")).to_have_class("tb-ef-muestra tb-ef-rojo tb-ef-fuerte")
    assert _movidos(page) == []


@pytest.mark.browser
def test_nada_se_mueve_mas_de_cinco_segundos_ni_mas_de_una_vez_por_segundo(abre):  # noqa: F811
    """WCAG 2.2.2 pide un botón para lo que se mueve más de cinco segundos, y 2.3.1 no pasar de tres destellos por segundo."""
    page, api = _con(abre, TODOS)
    _sube(page, api)
    son = _movidos(page)
    assert {c for x in son for c in ("tb-onda", "tb-latido", "tb-kpi") if c in x["clase"]} == {"tb-onda", "tb-latido", "tb-kpi"}
    assert [x for x in son if x["dura"] > 5000 or x["veces"] > 1] == []


@pytest.mark.browser
@pytest.mark.parametrize("ancho, alto", [(1366, 768), (1920, 1080), (390, 844)])
@pytest.mark.parametrize("tema", ["light", "dark"])
def test_con_todo_prendido_la_pantalla_no_crece_y_sigue_siendo_accesible(abre, ancho, alto, tema):  # noqa: F811
    page, api = _con(abre, TODOS, ancho=ancho, alto=alto)
    page.emulate_media(color_scheme=tema)
    alto_antes = page.evaluate("document.querySelector('.tb-hoja:not([hidden])').scrollHeight")
    _sube(page, api)
    expect(page.locator(".tb-novedades")).to_be_visible()
    if ancho > 1000:
        assert page.evaluate(DESBORDES) == []
        assert page.evaluate("document.querySelector('.tb-hoja:not([hidden])').scrollHeight") <= alto_antes
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    page.wait_for_timeout(100)
    page.evaluate("document.getAnimations().forEach((a) => a.cancel())")
    page.clock.resume()  # axe espera con temporizadores
    page.evaluate((Path(importlib.util.find_spec("axe_playwright_python").origin).parent / "axe.min.js").read_text(encoding="utf-8"))
    assert page.evaluate(AXE, WCAG) == []


#: Contraste de la marca con el fondo de su tarjeta, como lo pinta el navegador.
CONTRASTE = """() => { const luz = (c) => { const [r, g, b] = c.match(/[\\d.]+/g).map((x) => x / 255).map((x) => (x <= 0.04045 ? x / 12.92 : ((x + 0.055) / 1.055) ** 2.4)); return 0.2126 * r + 0.7152 * g + 0.0722 * b; };
  const marca = getComputedStyle(document.querySelector('.tb-ef-rojo')).outlineColor, fondo = getComputedStyle(document.querySelector('[data-seccion=afuera]')).backgroundColor;
  const [a, b] = [luz(marca), luz(fondo)].sort((x, y) => y - x); return (a + 0.05) / (b + 0.05); }"""


@pytest.mark.browser
@pytest.mark.parametrize("modo", ["light", "dark"])
def test_con_cada_estilo_la_marca_se_distingue_y_la_barra_entra(abre, modo):  # noqa: F811
    """WCAG 1.4.11 pide 3 a 1 para lo que no es texto."""
    page, api = _con(abre, TODOS)
    _sube(page, api)
    ventana = _abre_ventana(page)
    ventana.locator(f"input[data-modo='{modo}']").check()
    estilos = ventana.locator("input[data-estilo]")
    assert estilos.count() == 6
    for k in range(6):
        estilos.nth(k).check()
        assert page.evaluate(CONTRASTE) >= 3, (k, modo)
        assert page.evaluate(DESBORDES) == [], (k, modo)


@pytest.mark.browser
def test_en_la_sala_la_barra_no_lleva_botones_y_en_papel_no_sale_nada(abre):  # noqa: F811
    page, api = _con(abre, TODOS, ancho=1920, alto=1080)
    _en_sala(page)
    _sube(page, api)
    barra = page.locator(".tb-novedades")
    expect(barra).to_contain_text("Rojo nuevo. Lluvia")
    assert barra.locator("button").count() == 0
    page.evaluate("document.querySelectorAll('.tb-nav, .tb-botones').forEach((e) => { e.hidden = true; })")  # flotan sobre la pantalla
    assert page.evaluate(DESBORDES) == []
    page.emulate_media(media="print")
    page.evaluate("dispatchEvent(new Event('beforeprint'))")
    expect(barra).to_have_count(0)
    assert page.evaluate("[...document.querySelectorAll('.tb-ef')].filter((e) => getComputedStyle(e).outlineStyle !== 'none').length") == 0
    expect(page.locator(".tb-ondas:visible")).to_have_count(0)


@pytest.mark.browser
def test_al_vencer_la_sesion_no_queda_nada_de_adentro_en_la_barra_ni_en_la_voz(abre):  # noqa: F811
    """Lo de afuera es público y sigue; lo de «Frente interno» no puede quedarse en una novedad que nadie cerró."""
    page, api = _con(abre, TODOS)
    casos = next(r for r in api.docs["interno"]["registros"] if r["tipo"] == "salud_personal")
    casos["enfermos"] += 3
    _llega(page, api, 11)
    expect(page.locator(".tb-novedades")).to_contain_text("Salud del personal")
    expect(page.locator("#anuncio")).to_contain_text("Salud del personal")
    api.sesion = False
    page.clock.run_for(61_000)
    expect(page.locator("[data-seccion='adentro']")).to_contain_text("Sin datos internos")
    expect(page.locator("#anuncio")).to_have_text("")
    expect(page.locator(".tb-novedades")).to_have_count(0)  # el color de «Servicios» también salía de lo interno: que se vaya no es una novedad


@pytest.mark.browser
def test_el_repaso_pasa_de_una_en_una_y_lleva_a_su_detalle(abre, dia_real):  # noqa: F811
    page, api = abre(copy.deepcopy(dia_real), ancho=390, alto=844)
    _pon(page, _vista(efectos=["novedades"]))
    next(i for i in api.docs["externo"]["indicadores"] if i["id"] == "agua-cortes:PE")["valor"] = 31
    _llega(page, api, 11)
    barra = page.locator(".tb-novedades")
    primero = barra.locator("[role=status]").inner_text()
    assert "Cortes de agua: 31, antes decía 23" in primero
    page.evaluate("scrollTo(0, document.body.scrollHeight)")
    barra.get_by_role("button", name="Novedad siguiente").click()
    assert barra.locator("[role=status]").inner_text() != primero
    assert page.evaluate("document.activeElement.dataset.novedad") == "1", "el foco se queda en la flecha"
    r = page.evaluate("(({ top, bottom }) => ({ top, bottom }))(document.querySelector('.tb-ef-puesta').getBoundingClientRect())")
    assert r["top"] >= 0 and r["bottom"] <= 844
    barra.get_by_role("button", name="Novedad anterior").click()
    barra.get_by_role("button", name="Ver", exact=False).first.click()
    expect(page.locator("#detalle")).to_be_visible()


@pytest.mark.browser
def test_la_novedad_siguiente_corre_la_lista_que_se_corre_por_dentro(abre, dia_real):  # noqa: F811
    """En una vista propia la página no se mueve: la novedad quedaba dentro de la ventana, pero tapada en su lista."""
    page, api = abre(copy.deepcopy(dia_real), ancho=1366, alto=768)
    _pon(page, _vista(efectos=["novedades"], anchos={"afuera": 34, "mapa": 46, "adentro": 20}))
    next(i for i in api.docs["externo"]["indicadores"] if i["id"] == "agua-cortes:PE")["valor"] = 31
    _llega(page, api, 11)
    escondida = """() => { const e = document.querySelector('.tb-ef-puesta'), l = e?.closest('.tb-temas, .tb-bloques'); if (!l) return 0;
      const a = e.getBoundingClientRect(), b = l.getBoundingClientRect(); return Math.max(b.top - a.top, a.bottom - b.bottom); }"""
    lista, corrio = page.locator("[data-seccion='afuera'] .tb-temas"), False
    for _ in range(int(page.locator(".tb-novedades [role=status]").inner_text().split(" de ")[1].split(".")[0])):
        page.locator(".tb-novedades").get_by_role("button", name="Novedad siguiente").click()
        assert page.evaluate(escondida) <= 1
        corrio = corrio or lista.evaluate("(e) => e.scrollTop") > 0
    assert corrio, "si todas estaban a la vista, no se probó nada"


@pytest.mark.browser
def test_en_personalizar_vienen_apagados_se_prueban_ahi_y_volver_a_la_original_los_apaga(abre):  # noqa: F811
    page, _ = abre(_calma())
    ventana = _abre_ventana(page)
    casillas = ventana.locator("[data-efecto]")
    assert casillas.evaluate_all("(l) => l.map((e) => [e.dataset.efecto, e.checked])") == [[x, False] for x in TODOS]
    casillas.first.check()
    expect(ventana.locator(".tb-ef-muestra")).to_have_class("tb-ef-muestra tb-ef-cambio")
    assert page.locator("#pantallas .tb-ef-cambio").count() == 0, "en la pantalla no se finge un cambio"
    assert _guardada(page)["efectos"] == ["brillo"]
    ventana.get_by_role("button", name="Volver a la vista original").click()
    assert _guardada(page)["efectos"] == []
    assert ventana.locator("[data-efecto]:checked").count() == 0
