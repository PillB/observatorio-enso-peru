"""Elegir el diseño y los números de cada tema, y armar uno propio con una fórmula: lo que solo se ve en un navegador.
Las cuentas se prueban en ``test_tablero_formulas.py`` y las reglas, en ``tablero-formulas.test.mjs``.
"""

from __future__ import annotations

import copy
import importlib.util
import json
import re
import subprocess
from pathlib import Path

import pytest
from test_geo_console import _need_node
from test_tablero_maqueta import con_marcas
from test_tablero_pantallas import (  # noqa: F401
    AXE,
    DESBORDES,
    _lleno,
    abre,
    sitio,
)
from test_tablero_personal import (  # noqa: F401
    WCAG,
    _abre_ventana,
    _guardada,
    _llega,
    _pon,
    _vista,
    dia_real,
)
from test_tablero_vivo import _en_sala

expect = pytest.importorskip("playwright.sync_api").expect

DISENOS = ["temas", "desglose", "certeza", "tira", "columnas", "matriz"]
CORTES = {"id": "f1", "formula": "contar", "medida": "agua-cortes", "donde": [], "op": "min", "limite": 1}
LLUVIA = {"id": "f2", "formula": "contar", "medida": "lluvia-provincias", "donde": ["20", "24"], "op": "min", "limite": 1}
PROPIOS = {"numeros": {"servicios": ["agua", "transporte", "f1"], "inundacion": ["rios", "f2"]}, "formulas": [CORTES, LLUVIA]}
#: Cada número a la vista: su tema, su id y lo que dice.
NUMEROS = """() => [...document.querySelectorAll('.tb-tema')].flatMap((t) => [...t.querySelectorAll('[data-kpi]')].map((e) =>
  [t.querySelector('[data-tema]').dataset.tema, e.dataset.kpi, e.querySelector('b').textContent, e.querySelector('.tb-que').textContent])).sort((a, b) => (a + '').localeCompare(b + ''))"""


def test_la_logica_con_node():
    archivo = Path(__file__).parent / "js" / "tablero-formulas.test.mjs"
    r = subprocess.run([_need_node(), "--test", str(archivo)], capture_output=True, text=True, timeout=120)
    assert r.returncode == 0, r.stdout[-6000:] + r.stderr[-2000:]
    assert "# fail 0" in r.stdout and "# skipped 0" in r.stdout


def _kpi(page, codigo: str):
    return page.locator(f".tb-num[data-kpi='{codigo}']")


@pytest.mark.browser
@pytest.mark.parametrize("ancho, alto", [(1366, 768), (390, 844)])
def test_se_arma_uno_con_una_formula_y_dice_de_donde_sale(abre, dia_real, ancho, alto):  # noqa: F811
    """El recorrido entero: armarlo, verlo en su tema, abrir su lista y encontrarlo al volver."""
    page, _ = abre(dia_real, ancho=ancho, alto=alto)
    cortes = {i["ambito"]["codigo"]: i["valor"] for i in dia_real["externo"]["indicadores"] if i["id"].startswith("agua-cortes:") and i["ambito"]["nivel"] == "departamento"}
    van = sum(v >= 2 for v in cortes.values())
    assert 0 < van < len(cortes), "si van todos o ninguno, contar mal no se notaría"
    ventana = _abre_ventana(page)
    ventana.locator("[data-arma='servicios']").click()
    ventana.locator("[data-campo='medida']").select_option("agua-cortes")
    ventana.locator("[data-campo='formula']").select_option("contar")
    ventana.locator("[data-campo='limite']").fill("2")
    expect(ventana.locator(".tb-resultado > b")).to_have_text(str(van))
    ventana.locator("[data-agrega]").click()
    ventana.get_by_role("button", name="Listo").click()
    page.reload()
    (formula,) = _guardada(page)["formulas"]
    mio = _kpi(page, formula["id"])
    expect(mio).to_contain_text("Fórmula propia")
    expect(mio.locator("b").first).to_have_text(str(van))
    assert mio.evaluate("(e) => e.closest('.tb-tema').querySelector('[data-tema]').dataset.tema") == "servicios"
    page.locator(f"[data-lista='{formula['id']}']").first.click()
    detalle = page.locator("#detalle")
    for dice in ("Fórmula", "2 o más cortes de agua", "Sunass", "No es un aviso oficial"):
        expect(detalle).to_contain_text(dice, ignore_case=True)
    assert detalle.locator(".tb-donde tbody tr").count() == van, "la lista trae los mismos lugares que cuenta el número"


@pytest.mark.browser
def test_al_tocar_uno_propio_el_mapa_lo_muestra_y_al_quitarlo_no_quedan_sus_pines(abre, dia_real):  # noqa: F811
    page, _ = abre(dia_real)
    _pon(page, _vista(**PROPIOS))
    _kpi(page, "f1").click()
    expect(_kpi(page, "f1")).to_have_attribute("aria-pressed", "true")
    expect(page.locator(".tb-mapa-caja .tb-pines g").first).to_be_attached()
    ventana = _abre_ventana(page)
    ventana.locator("[data-borra='f1']").click()
    expect(page.locator(".tb-mapa-caja .tb-pines g")).to_have_count(0)


@pytest.mark.browser
def test_si_la_fuente_calla_uno_propio_dice_que_no_hay_dato_y_no_repite_el_de_antes(abre, dia_real):  # noqa: F811
    page, api = abre(dia_real)
    _pon(page, _vista(**PROPIOS))
    expect(_kpi(page, "f1").locator("b").first).not_to_have_text("s/d")
    api.docs["externo"]["indicadores"] = [i for i in api.docs["externo"]["indicadores"] if not i["id"].startswith("agua-cortes")]
    _llega(page, api)
    expect(_kpi(page, "f1").locator("b").first).to_have_text("s/d")
    expect(_kpi(page, "f1")).to_contain_text("Fórmula propia")


@pytest.mark.browser
def test_comparar_no_guarda_nada_hasta_quedarse_con_uno(abre):  # noqa: F811
    page, _ = abre(periodo=None)
    _abre_ventana(page).locator("[data-compara]").click()
    barra = page.get_by_role("group", name="Comparar diseños")
    expect(barra).to_contain_text("Diseño 1 de 6")
    expect(page.locator("[data-prueba='1']")).to_be_focused()
    page.keyboard.press("Enter")
    expect(page.locator("[data-pantalla='1'] .tb-p1")).to_have_class("tb-p1 tb-d-desglose tb-cabe tb-con-desglose")
    expect(page.locator("[data-prueba='1']")).to_be_focused()
    assert _guardada(page) is None
    page.get_by_role("button", name="Volver al mío").click()
    expect(page.locator("[data-pantalla='1'] .tb-p1")).to_have_class("tb-p1 tb-d-temas")
    _abre_ventana(page).locator("[data-compara]").click()
    page.get_by_role("button", name="Diseño anterior").click()
    page.get_by_role("button", name="Quedarme con este").click()
    expect(barra).to_have_count(0)
    page.reload()
    expect(page.locator("[data-pantalla='1'] .tb-p1")).to_have_class("tb-p1 tb-d-matriz tb-cabe")
    expect(page.locator(".tb-personal")).to_contain_text("diseño «Tabla por departamento»")


# Hasta dónde puede bajar ``e``: el borde de su sección o, dentro de una caja que se corre y cabe en ella, el final de lo que esa caja recorre.
BAJA_HASTA = """(e, p) => {
  let c = e.parentElement;
  while (c && !c.matches('.tb-panel') && !/auto|scroll/.test(getComputedStyle(c).overflowY)) c = c.parentElement;
  if (!c || c.matches('.tb-panel')) return p.bottom;
  const k = c.getBoundingClientRect();
  return k.bottom > p.bottom + 1 ? p.bottom : k.top - c.scrollTop + c.scrollHeight;
}"""


def _sobresale(page, ancho: int) -> list:
    """Lo que no cabe en su sección o en el ancho, o no se alcanza corriendo su caja (T591). La página puede ser más alta que la ventana, y la tabla se corre dentro de su cuadro."""
    mide = DESBORDES
    for antes, ahora in (("'*:not(.visually-hidden)'", "'*:not(.visually-hidden, .tb-mapa-t, .tb-mapa-t *)'"), ("r.bottom > p.bottom + 1", f"r.bottom > ({BAJA_HASTA})(e, p) + 1")):
        assert antes in mide
        mide = mide.replace(antes, ahora)
    return [x for x in page.evaluate(mide) if x[0] != "ventana" or x[1] > ancho]


def _distintos_de(uno: str, todos: dict) -> dict:
    return {d: x for d, x in todos.items() if x != todos[uno]}


@pytest.mark.browser
@pytest.mark.parametrize("letra", ["browser", "browser_letras_anchas"])
@pytest.mark.parametrize("ancho, alto", [(1366, 768), (1920, 1080), (390, 844)])
def test_todos_los_disenos_dicen_lo_mismo_y_nada_se_sale_de_su_seccion(abre, request, dia_real, letra, ancho, alto):  # noqa: F811
    """Un diseño cambia dónde va cada cosa, no qué se dice: los mismos números, los mismos niveles y ningún texto cortado o encima."""
    page, _ = abre(dia_real, ancho=ancho, alto=alto, nav=request.getfixturevalue(letra))
    dicen, malos = {}, {}
    for diseno in DISENOS:
        _pon(page, _vista(diseno=diseno, **PROPIOS))
        dicen[diseno] = page.evaluate(NUMEROS), page.locator(".tb-tema-cab .tb-chip").all_inner_texts()
        malos[diseno] = _sobresale(page, ancho)
    assert ["servicios", "f1"] in [x[:2] for x in dicen["temas"][0]]
    assert _distintos_de("temas", dicen) == {}
    assert malos == dict.fromkeys(DISENOS, [])


def _con_dengue_en_alza(docs: dict) -> dict:
    """El día guardado con la historia del dengue y del año pasado de las camas: con ella hay rojo, ámbar y verde a la vez."""
    docs = copy.deepcopy(docs)
    series = json.loads((Path(__file__).parent / "fixtures/tablero/series-semanales.json").read_text(encoding="utf-8"))["dengue-se"]
    camas = {"desde": "2026-12-01", "dias": 1, "valores": [4200] * 28, "incompletos": 0, "haceUnAno": [4300] * 28}
    for i in docs["externo"]["indicadores"]:
        familia, codigo = i["id"].rsplit(":", 1)
        i |= {"serie": series[codigo]} if familia == "dengue-se" and codigo in series else {"serie": camas} if i["id"] == "camas-disponibles:PE" else {}
    return docs


@pytest.mark.browser
@pytest.mark.parametrize("tema", ["light", "dark"])
@pytest.mark.parametrize("ancho, alto", [(1366, 768), (390, 844)])
def test_el_semaforo_dice_su_color_con_palabras_de_quien_es_y_por_que(abre, dia_real, tema, ancho, alto):  # noqa: F811
    """Los cortes son los publicados. Si el equipo los cambia, esta prueba sigue: compara la pantalla con lo que dice la ventana."""
    page, _ = abre(_con_dengue_en_alza(dia_real), ancho=ancho, alto=alto)
    page.emulate_media(color_scheme=tema)
    con_marcas(page)
    bandera = _kpi(page, "dengue").locator(".tb-sem")
    color = bandera.locator(".visually-hidden").text_content().split(",")[0]  # a la vista, solo su color y su forma
    assert color in ("Rojo", "Ámbar", "Verde")
    assert bandera.evaluate("(e) => [...e.childNodes].map((n) => n.nodeType === 3 ? n.textContent.trim() : '').join('')") == "", "sin palabras a la vista"
    cifra, luz = _kpi(page, "dengue").locator("b").first.bounding_box(), bandera.locator("svg").bounding_box()
    assert luz["x"] + luz["width"] <= cifra["x"] and cifra["y"] <= luz["y"] + luz["height"] / 2 <= cifra["y"] + cifra["height"], "va a la izquierda de su cifra"
    assert page.locator(".tb-sem").count() >= 2
    page.clock.resume()
    page.evaluate((Path(importlib.util.find_spec("axe_playwright_python").origin).parent / "axe.min.js").read_text(encoding="utf-8"))
    assert page.evaluate(AXE, WCAG) == []
    page.locator("[data-lista='dengue']").first.click()
    detalle = page.locator("#detalle")
    for dice in (f"{color} en el país", "semanas completas", "no un aviso oficial"):
        expect(detalle).to_contain_text(dice)


@pytest.mark.browser
@pytest.mark.parametrize("ancho, alto", [(1280, 720), (1366, 768), (1920, 1080), (390, 844)])
def test_un_tema_en_ambar_con_un_dato_sin_llegar_dice_que_podria_ser_mas_alto(abre, dia_real, ancho, alto):  # noqa: F811
    """Tiene que verse en la tarjeta, y no puede empujar nada fuera de la pantalla."""
    docs = _con_dengue_en_alza(dia_real)
    medicinas = next(i for i in docs["externo"]["indicadores"] if i["id"] == "medicinas:PE")
    docs["externo"]["indicadores"].append(medicinas | {"id": "camas-disponibles:PE", "valor": 6000, "denominador": 50000, "unidad": "camas"})  # 88 % ocupadas
    page, _ = abre(docs, ancho=ancho, alto=alto)
    tema = page.locator(".tb-tema", has=page.locator("[data-tema='sanitario']"))
    expect(tema.locator(".tb-parcial")).to_have_text("falta otro dato")
    assert _sobresale(page, ancho) == []
    assert ancho < 640 or page.evaluate("document.documentElement.scrollHeight - innerHeight") <= 0
    tema.locator(".tb-tono").click()
    expect(page.locator("#explica")).to_contain_text("el color podría ser más alto")


@pytest.mark.browser
@pytest.mark.parametrize("ancho, alto", [(1366, 768), (1280, 720), (1920, 1080)])
def test_con_el_semaforo_la_pantalla_y_la_sala_siguen_cabiendo(abre, dia_real, ancho, alto):  # noqa: F811
    page, _ = abre(_con_dengue_en_alza(dia_real), ancho=ancho, alto=alto)
    alto_de = "() => document.documentElement.scrollHeight - innerHeight"
    assert page.locator(".tb-sem").count() >= 2 and page.evaluate(alto_de) <= 0 and _sobresale(page, ancho) == []
    _en_sala(page)
    assert page.locator(".tb-sem").count() >= 2 and page.evaluate(alto_de) <= 0


@pytest.mark.browser
@pytest.mark.parametrize("letra", ["browser", "browser_letras_anchas"])
def test_en_la_sala_las_muertes_de_cada_enfermedad_van_en_un_renglon(abre, dia_real, request, letra):  # noqa: F811
    """Partidas, «3218» y «muertes» se leen de lejos como dos datos, y con cuatro cifras apenas caben."""
    docs = _con_dengue_en_alza(dia_real)
    for i in docs["externo"]["indicadores"]:
        if i["id"] in ("dengue-muertes:PE", "leptospirosis-muertes:PE", "diarreas-muertes:PE"):
            i["valor"] = 3218
    page, _ = abre(docs, ancho=1920, alto=1080, nav=request.getfixturevalue(letra))
    _en_sala(page)
    alto = "(l) => l.filter((e) => e.offsetHeight).map((e) => e.getBoundingClientRect().height / parseFloat(getComputedStyle(e).fontSize))"
    renglones = page.locator(".tb-kpi-b .tb-muertes").evaluate_all(alto)
    assert len(renglones) >= 2 and max(renglones) < 1.6, renglones


@pytest.mark.browser
def test_la_sala_y_el_papel_no_siguen_ni_el_diseno_ni_los_numeros_propios(abre):  # noqa: F811
    page, _ = abre()
    de_siempre = page.evaluate(NUMEROS)
    _pon(page, _vista(diseno="matriz", **PROPIOS))
    assert page.evaluate(NUMEROS) != de_siempre
    page.evaluate("() => { window.print = () => window.dispatchEvent(new Event('beforeprint')); }")
    page.get_by_role("button", name="Imprimir").click()
    expect(page.locator("[data-pantalla='1'] .tb-p1")).to_have_class("tb-p1 tb-d-temas")
    assert page.evaluate(NUMEROS) == de_siempre
    page.evaluate("() => window.dispatchEvent(new Event('afterprint'))")
    expect(page.locator("[data-pantalla='1'] .tb-p1")).to_have_class("tb-p1 tb-d-matriz tb-cabe tb-con-propios tb-con-suyos")
    _en_sala(page)
    expect(page.locator(".tb-mia")).to_have_count(0)


@pytest.mark.browser
def test_lo_que_se_borra_en_una_pestana_se_va_de_la_otra(abre):  # noqa: F811
    page, api = abre()
    _pon(page, _vista(**PROPIOS))
    otra = page.context.new_page()
    otra.clock.install(time=page.evaluate("Date.now()"))
    otra.route("**/api/tablero/**", api.atiende)
    otra.goto(page.url)
    expect(_kpi(otra, "f1")).to_have_count(1)
    _abre_ventana(page).locator("[data-borra='f1']").click()
    expect(_kpi(otra, "f1")).to_have_count(0)
    expect(_kpi(otra, "f2")).to_have_count(1)


@pytest.mark.browser
@pytest.mark.parametrize("tema", ["light", "dark"])
@pytest.mark.parametrize("ancho, alto", [(390, 844), (1366, 768)])
def test_los_disenos_y_el_armador_cumplen_wcag_segun_axe(abre, tema, ancho, alto):  # noqa: F811
    page, _ = abre(_lleno(), ancho=ancho, alto=alto)
    axe, malas = (Path(importlib.util.find_spec("axe_playwright_python").origin).parent / "axe.min.js").read_text(encoding="utf-8"), {}
    page.clock.resume()  # axe espera con temporizadores
    page.emulate_media(color_scheme=tema)
    for diseno in DISENOS:
        _pon(page, _vista(diseno=diseno, **PROPIOS))
        page.evaluate(axe)
        malas[diseno] = page.evaluate(AXE, WCAG)
    ventana = _abre_ventana(page)
    ventana.locator("[data-arma='sanitario']").click()
    malas["armador"] = page.evaluate(AXE, WCAG)
    ventana.locator("[data-compara]").click()
    malas["comparar"] = page.evaluate(AXE, WCAG)
    assert {d: x for d, x in malas.items() if x} == {}


@pytest.mark.browser
def test_cambiar_un_numero_no_borra_otro_si_la_lista_cambio_en_otra_pestana(abre):  # noqa: F811
    """Se escribe lo que dejó la otra pestaña sin su aviso, que puede venir en camino: aquí todavía se ve la lista de antes."""
    page, _ = abre()
    _pon(page, _vista(numeros={"servicios": ["agua", "transporte", "agua-imprevistos"]}))
    _abre_ventana(page)
    page.evaluate("""() => { const k = Object.keys(localStorage).find((x) => (localStorage.getItem(x) || '').includes('"numeros"'));
      const v = JSON.parse(localStorage.getItem(k)); v.numeros.servicios = ['transporte', 'agua-imprevistos']; localStorage.setItem(k, JSON.stringify(v)); }""")
    page.locator("[data-numero='servicios:1']").select_option("combustible")
    assert _guardada(page)["numeros"]["servicios"] == ["combustible", "agua-imprevistos"]


def _de_enfermedades(page) -> list[str]:
    """Los números que se leen en la tarjeta, en su orden."""
    return page.locator(".tb-tema:has([data-tema='enfermedades']) [data-kpi]").evaluate_all("(l) => l.map((e) => e.dataset.kpi)")


@pytest.mark.browser
@pytest.mark.parametrize("ancho, alto", [(1366, 768), (320, 640)])
def test_con_quitar_enfermedades_queda_con_dos_claves(abre, dia_real, ancho, alto):  # noqa: F811
    """El pedido del 31 de diciembre: se podía cambiar un número y no se hallaba cómo quitarlo. Con el teclado, sin perder el lugar."""
    page, _ = abre(dia_real, ancho=ancho, alto=alto)
    van = _de_enfermedades(page)
    assert len(van) == 4
    ventana = _abre_ventana(page)
    botones = ventana.locator("[data-saca^='enfermedades:']")
    expect(botones).to_have_count(4)
    for quedan in (3, 2):
        botones.nth(1).focus()
        page.keyboard.press("Enter")
        expect(botones).to_have_count(quedan)
        expect(botones.nth(1)).to_be_focused()
    page.clock.run_for(600)
    expect(ventana.get_by_role("status")).to_have_text("Enfermedades: se quitó. Quedan 2 números.")
    caja, lista = botones.first.bounding_box(), ventana.locator("[data-numero='enfermedades:0']").bounding_box()
    assert caja["x"] >= lista["x"] + lista["width"] and caja["x"] + caja["width"] <= ancho and lista["width"] >= 120, "ni encimado, ni cortado, ni sin sitio para leer"
    ventana.get_by_role("button", name="Listo").click()
    assert _de_enfermedades(page) == [van[0], van[3]]
    page.reload()
    page.wait_for_selector("[data-kpi]")
    assert _de_enfermedades(page) == [van[0], van[3]], "sigue así al volver"
    page.locator("[data-tema='enfermedades']").first.click()
    expect(page.locator("#detalle")).to_contain_text("leptospirosis")


@pytest.mark.browser
def test_el_ultimo_numero_no_se_quita_y_dice_por_que_y_deshacer_los_devuelve(abre, dia_real):  # noqa: F811
    page, _ = abre(dia_real)
    van, ventana = _de_enfermedades(page), _abre_ventana(page)
    botones = ventana.locator("[data-saca^='enfermedades:']")
    for _i in range(3):
        botones.last.click()
    expect(botones).to_have_count(1)
    expect(botones).to_have_attribute("aria-disabled", "true")
    botones.click(force=True)  # aria-disabled no impide tocarlo: tiene que explicarse
    page.clock.run_for(600)
    expect(ventana.get_by_role("status")).to_have_text("Enfermedades: no se quitó. Siempre queda al menos un número.")
    assert _de_enfermedades(page) == van[:1]
    ventana.get_by_role("button", name="Deshacer estos cambios").click()
    assert _de_enfermedades(page) == van and _guardada(page)["numeros"] == {}


@pytest.mark.browser
def test_quitar_uno_que_otra_pestana_ya_quito_no_se_lleva_a_su_vecino(abre):  # noqa: F811
    page, _ = abre()
    _pon(page, _vista(numeros={"servicios": ["agua", "transporte", "agua-imprevistos"]}))
    ventana = _abre_ventana(page)
    page.evaluate("""() => { const k = Object.keys(localStorage).find((x) => (localStorage.getItem(x) || '').includes('"numeros"'));
      const v = JSON.parse(localStorage.getItem(k)); v.numeros.servicios = ['transporte', 'agua-imprevistos']; localStorage.setItem(k, JSON.stringify(v)); }""")
    ventana.locator("[data-saca='servicios:agua']").click()
    page.clock.run_for(600)
    assert _guardada(page)["numeros"]["servicios"] == ["transporte", "agua-imprevistos"]
    expect(ventana.get_by_role("status")).to_contain_text("ya no estaba: lo cambió otra pestaña")


@pytest.mark.browser
@pytest.mark.parametrize("ancho, alto", [(683, 384), (320, 640), (844, 390)])
def test_el_calculo_de_un_tema_se_lee_entero_en_una_ventana_baja(abre, dia_real, ancho, alto):  # noqa: F811
    """683 × 384 es una portátil al 200 %. Lo último que dice es qué falta: cortado, un color parcial parece completo."""
    page, _ = abre(_con_dengue_en_alza(dia_real), ancho=ancho, alto=alto)
    page.locator("[data-explica='tema:servicios']").click()
    globo = page.locator("#explica")
    expect(globo).to_be_visible()
    caja = globo.bounding_box()
    assert caja["y"] >= 0 and caja["y"] + caja["height"] <= alto and globo.evaluate("(e) => e.scrollHeight > e.clientHeight"), "cabe y se corre por dentro"
    page.mouse.move(caja["x"] + 20, caja["y"] + 40)
    page.mouse.wheel(0, 5000)
    ultima = globo.locator("dd").last
    expect(ultima).to_be_in_viewport()
    expect(globo).to_be_visible()


@pytest.mark.browser
@pytest.mark.parametrize("tema", ["light", "dark"])
def test_el_boton_del_armador_sin_datos_se_lee_y_dice_que_falta(abre, dia_real, tema):  # noqa: F811
    page, _ = abre(dia_real)
    page.emulate_media(color_scheme=tema)
    ventana = _abre_ventana(page)
    ventana.locator("[data-arma='servicios']").click()
    ventana.locator("[data-campo='formula']").select_option("contar")
    ventana.locator("[data-campo='limite']").fill("")
    boton = ventana.locator("[data-agrega='servicios']")
    expect(boton).to_have_attribute("aria-disabled", "true")
    boton.press("Enter")
    expect(page.locator("#personalizar [role=status], [role=status]").filter(has_text="No se agregó. Escriba el valor.")).to_have_count(1)
    contraste = boton.evaluate("""(e) => { const c = document.createElement('canvas').getContext('2d', { willReadFrequently: true }), f = (x) => { x /= 255; return x <= 0.04045 ? x / 12.92 : ((x + 0.055) / 1.055) ** 2.4; };
      const lum = (color) => { c.fillStyle = color; c.fillRect(0, 0, 1, 1); const [r, g, b] = c.getImageData(0, 0, 1, 1).data; return 0.2126 * f(r) + 0.7152 * f(g) + 0.0722 * f(b); };
      let de = e; while (de && ['rgba(0, 0, 0, 0)', 'transparent'].includes(getComputedStyle(de).backgroundColor)) de = de.parentElement;
      const [a, b] = [lum(getComputedStyle(e).color), lum(getComputedStyle(de || document.body).backgroundColor)].sort((x, y) => y - x); return (a + 0.05) / (b + 0.05); }""")
    assert contraste >= 4.5


@pytest.mark.browser
@pytest.mark.parametrize("diseno", ["tira", "matriz"])
def test_con_los_temas_arriba_la_cifra_no_pisa_su_texto(abre, dia_real, diseno):  # noqa: F811
    page, _ = abre(dia_real)
    _pon(page, _vista(diseno=diseno))
    pisan = page.evaluate("""() => [...document.querySelectorAll('.tb-kpi:not(.tb-kpi-r) .tb-num')].filter((n) => n.offsetHeight).flatMap((n) => { const b = n.querySelector(':scope > b').getBoundingClientRect(), s = n.querySelector(':scope > span:last-child').getBoundingClientRect();
      return Math.abs(b.left - s.left) > 1.5 || s.top < b.bottom - parseFloat(getComputedStyle(n.querySelector(':scope > b')).paddingBottom) + 1 ? [[n.innerText.slice(0, 40), b.left, s.left, b.bottom, s.top]] : []; })""")
    assert page.locator(".tb-kpi").count() >= 5 and pisan == [], str(pisan)


def test_tendencias_con_node():
    archivo = Path(__file__).parent / "js" / "tablero-tendencia-indicador.test.mjs"
    r = subprocess.run([_need_node(), "--test", str(archivo)], capture_output=True, text=True, timeout=120)
    assert r.returncode == 0, r.stdout[-6000:] + r.stderr[-2000:]


@pytest.mark.browser
@pytest.mark.parametrize("ancho, alto", [(1366, 768), (390, 844)])
def test_personalizar_no_pierde_flecha_y_pronostico_en_uci(abre, monkeypatch, ancho, alto):
    import gzip
    from datetime import datetime, timezone
    from test_tablero_pantallas import asentada, CABECERAS

    # La aplicación usa el reloj del servidor de la API, no solo el del navegador.
    monkeypatch.setitem(CABECERAS, "Date", "Tue, 29 Dec 2026 18:20:00 GMT")
    p = Path(__file__).parent / "fixtures/tablero/periodo/externo-20261229.json.gz"
    docs = {**_lleno(), "externo": json.loads(gzip.decompress(p.read_bytes()))}
    page, _ = abre(docs, ahora=datetime(2026, 12, 29, 18, 20, tzinfo=timezone.utc), ancho=ancho, alto=alto)
    ventana = _abre_ventana(page)
    ventana.locator("[data-numero='sanitario:0']").select_option("camas-uci-ocupacion")
    # La vista se actualiza detrás de la ventana; no se inserta un resultado falso.
    bloque = page.locator("[data-pantalla='1'] .tb-kpi:has([data-kpi='camas-uci-ocupacion'])")
    expect(bloque.locator(".tb-giro-cifra")).to_contain_text(re.compile(r"puntos \(vs mismo día, semana anterior"))
    expect(bloque.locator(".tb-pronostico-num")).to_contain_text("Próx. sem. ≈")
    expect(bloque.locator(".tb-pronostico-num")).to_have_attribute("title", re.compile("el método que menos se equivocó"))
    ventana.get_by_role("button", name="Listo").click()
    expect(bloque.locator(".tb-pronostico-num")).to_be_visible()
    page.reload()
    asentada(page)  # con la CI cargada, volver a leer todo pasó de los 5 s que espera ``expect``
    expect(bloque.locator(".tb-giro-cifra")).to_contain_text(re.compile(r"puntos \(vs mismo día, semana anterior"))
    expect(bloque.locator(".tb-pronostico-num")).to_contain_text("Próx. sem. ≈")
    bloque.locator(".tb-i").click()
    detalle = page.locator("#detalle .tb-pronostico-detalle")
    expect(detalle).to_contain_text("el método que menos se equivocó")
    expect(detalle).to_contain_text("Próx. sem. ≈")
    page.keyboard.press("Escape")
    ventana = _abre_ventana(page)
    ventana.locator("[data-numero='sanitario:0']").select_option("camas-dengue-uci")
    ventana.get_by_role("button", name="Listo").click()
    sin = page.locator("[data-pantalla='1'] .tb-kpi:has([data-kpi='camas-dengue-uci']) .tb-pronostico-num")
    expect(sin).to_have_text("Pronóstico: aún faltan datos")
    expect(sin).to_be_visible()
