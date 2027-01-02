"""El mapa que se acerca: país, departamento, distrito y ciudad, en cada pantalla y en cada ventana del Tablero.

Las cuentas se prueban con ``node --test`` (tests/js/tablero-zoom.test.mjs). Aquí se aprieta todo lo que se puede apretar y se mira
qué ventana sale: una que se agregue mañana sin su mapa hace fallar esta prueba sin que nadie la anote en una lista.
"""

from __future__ import annotations

import gzip
import json
import re
from pathlib import Path

import pytest
from test_tablero_pantallas import abre, sitio  # noqa: F401
from test_tablero_periodo import dia_29  # noqa: F401
from test_tablero_personal import dia_con_modelos, dia_real  # noqa: F401

from tools import build_capitales_mapa, build_distritos_mapa

ASSETS = Path(__file__).resolve().parents[2] / "public" / "assets"
HOJA = "#pantallas .tb-hoja:not([hidden])"
VENTANA = "#detalle"
#: Las que no hablan de ningún lugar: explican una cuenta o listan de dónde salen los datos.
NO_SON_DE_UN_LUGAR = {"Fuentes del frente externo", "Qué significa la probabilidad", "Todas las medidas"}


# --- Los archivos ----------------------------------------------------------------------------------------------------------

def test_los_archivos_del_mapa_son_los_que_escriben_los_programas():
    assert json.loads((ASSETS / "capitales.json").read_text(encoding="utf-8")) == build_capitales_mapa.build()
    for depto, doc in build_distritos_mapa.build(cerca=True).items():
        assert json.loads((ASSETS / "distritos-cerca" / f"{depto}.json").read_text(encoding="utf-8")) == doc, depto


def test_la_capital_que_no_lleva_marca_cae_dentro_de_su_distrito():
    """Falla si se pierde la marca de «aproximado»: un punto fuera de su distrito se leería como exacto."""
    limites = json.loads(gzip.decompress(build_capitales_mapa.SRC.read_bytes()))
    fuera, marcados = [], 0
    for codigo, f in json.loads((ASSETS / "capitales.json").read_text(encoding="utf-8"))["districts"].items():
        if len(f) == 5:
            marcados += 1
        elif not any(build_capitales_mapa.dentro(f[2], f[3], build_capitales_mapa._ring(p[0], limites["scale"])) for p in limites["districts"][codigo]["polys"]):
            fuera.append(codigo)
    assert marcados and len(fuera) <= 3, fuera  # el redondeo a 0,01 (unos 30 m) puede sacar a una que está en el borde


# --- Los recorridos --------------------------------------------------------------------------------------------------------

def recorre(page, raiz: str) -> None:
    """Del país a la ciudad de Castilla tocando el mapa, y de vuelta con «Alejar»."""
    mapa = page.locator(f"{raiz} [data-zoom-mapa]:visible").first
    while mapa.locator("[data-zoom-ir='atras']").count():  # la ventana de un lugar abre ya en él
        mapa.locator("[data-zoom-ir='atras']").click()
    mapa.locator("path[data-depto='20']").first.dispatch_event("click")
    mapa.locator("path[data-distrito='200104']").dispatch_event("click")
    mapa.locator("svg[aria-label^='Mapa del distrito de Castilla']").wait_for()
    mapa.locator("[data-zoom-ir='200104+']").first.click()
    mapa.locator("svg[aria-label^='Mapa de la ciudad de Castilla']").wait_for()
    for quiere in ("svg[aria-label^='Mapa del distrito de Castilla']", "path[data-distrito='200104']", "path[data-depto='15']"):
        mapa.locator("[data-zoom-ir='atras']").click()
        mapa.locator(quiere).first.wait_for()


APRETABLES = """(raiz) => [...new Set([...document.querySelectorAll(raiz + ' button')].filter((b) => b.getClientRects().length && !b.closest('[data-zoom-mapa]'))
  .map((b) => Object.entries(b.dataset)[0]).filter((d) => d && !NO.includes(d[0])).map(([k, v]) => JSON.stringify([k, v])))].map((x) => JSON.parse(x))""".replace(
    "NO", "['pliega', 'plano', 'pantalla', 'cerrar', 'detiene', 'imprimir', 'sala', 'salir', 'pausa', 'zoomIr', 'explica', 'cuenta', 'desvios', 'cauces', 'iconos', 'corte']")
APRIETA = """([raiz, clave, valor]) => { const b = [...document.querySelectorAll(raiz + ' button')].find((x) => { const [k, v] = Object.entries(x.dataset)[0] || []; return k === clave && v === valor && x.getClientRects().length; });
  b?.click(); return Boolean(b); }"""
ABIERTA = "() => { const d = document.querySelector('#detalle'); return d.open ? d.querySelector('h2').textContent.trim() : ''; }"


#: El cierre vacía la ventana en un turno aparte: quien abre otra antes la ve vaciarse. Una persona no llega a hacerlo.
CIERRA = "() => new Promise((ok) => { const d = document.querySelector('#detalle'); d.addEventListener('close', () => setTimeout(ok), { once: true }); d.close(); })"
#: Lo que se apretó y no abre una ventana cambia el mapa: se deja como estaba, para hallar el botón siguiente.
REPONE = "() => { for (const q of ['[data-pais]', \"[data-capa='coinciden']\"]) document.querySelector(`#pantallas .tb-hoja:not([hidden]) ${q}`)?.click(); }"


def mira_ventanas(page, raiz: str, cada: int) -> tuple[list[str], list[str]]:
    """Aprieta cada botón de ``raiz``. Devuelve las ventanas que salieron y las que no traen mapa; recorre el de una de cada ``cada``."""
    salen, sin_mapa = [], []
    for clave, valor in page.evaluate(APRETABLES, raiz):
        page.evaluate(APRIETA, [raiz, clave, valor])
        titulo = page.evaluate(ABIERTA)
        if not titulo:
            page.evaluate(REPONE)
            continue
        if titulo not in salen and titulo not in NO_SON_DE_UN_LUGAR:
            salen.append(titulo)
            if not page.locator(f"{VENTANA} [data-zoom-mapa] svg").count():
                sin_mapa.append(titulo)
            elif len(salen) % cada == 0:
                recorre(page, VENTANA)
        page.evaluate(CIERRA)
    return salen, sin_mapa


@pytest.mark.browser
@pytest.mark.parametrize(("ruta", "raiz", "al_menos", "cada"), [
    ("", f"{HOJA} [data-seccion='afuera']", 18, 1), ("", f"{HOJA} [data-seccion='mapa']", 1, 1), ("", f"{HOJA} [data-seccion='adentro']", 5, 1),
    ("#/viene", HOJA, 5, 1), ("#/indicadores", HOJA, 60, 15)], ids=["frente-externo", "mapa", "frente-interno", "viene", "indicadores"])
def test_cada_ventana_trae_un_mapa_que_llega_hasta_la_ciudad(abre, dia_con_modelos, ruta, raiz, al_menos, cada):  # noqa: F811
    page, _ = abre(dia_con_modelos, ruta=ruta)
    salen, sin_mapa = mira_ventanas(page, raiz, cada)
    print(len(salen), salen)
    assert len(salen) >= al_menos, salen
    assert sin_mapa == []


@pytest.mark.browser
@pytest.mark.parametrize("ancho", [1366, 390])
def test_el_mapa_de_como_amanecio_llega_a_la_ciudad_y_vuelve(abre, dia_con_modelos, ancho):  # noqa: F811
    page, _ = abre(dia_con_modelos, ancho=ancho)
    mapa = page.locator(f"{HOJA} [data-seccion='mapa']")
    toca_en(page, mapa.locator("path[data-depto='20']").first)
    toca_en(page, mapa.locator("path[data-distrito='200104']"))
    mapa.locator("svg[aria-label^='Mapa del distrito de Castilla']").wait_for()
    mapa.locator("button[data-zoom-ir='200104+']").click()
    mapa.locator("svg[aria-label^='Mapa de la ciudad de Castilla'] .tb-sitio").first.wait_for()
    for quiere in ("svg[aria-label^='Mapa del distrito de Castilla']", "path[data-distrito='200104']"):
        mapa.locator("[data-zoom-ir='atras']").click()
        mapa.locator(quiere).wait_for()
    mapa.locator("[data-pais]").first.click()
    mapa.locator("path[data-depto='15']").first.wait_for()


def toca_en(page, forma) -> None:
    """Un toque de verdad dentro de la forma: en el primer punto suyo que no tapa otro trazo que también se toque."""
    forma.wait_for()
    forma.scroll_into_view_if_needed()
    x, y = forma.evaluate("""(f) => { const b = f.getBBox(), m = f.getScreenCTM();
      for (let i = 1; i < 20; i += 1) for (let j = 1; j < 20; j += 1) { const p = new DOMPoint(b.x + b.width * i / 20, b.y + b.height * j / 20);
        if (!f.isPointInFill(p)) continue; const q = p.matrixTransform(m); if (document.elementFromPoint(q.x, q.y) === f) return [q.x, q.y]; }
      throw new Error('todo lo tapa otra cosa'); }""")
    page.mouse.click(x, y)


@pytest.mark.browser
@pytest.mark.parametrize("pagina", ["agua", "vias", "combustible", "medicinas", "precios", "protestas", "alimentos", "combustibles", "camas"])
def test_el_mapa_de_cada_pagina_publica_llega_a_la_ciudad(abre, dia_con_modelos, pagina):  # noqa: F811
    page, _ = abre(dia_con_modelos)
    page.evaluate("(x) => { location.hash = `#/publico/${x}`; }", pagina)
    page.locator("#publica [data-zoom-mapa] path[data-depto='20']").first.wait_for()
    recorre(page, "#publica")
    mapa = page.locator("#publica [data-zoom-mapa]").first
    toca_en(page, mapa.locator("path[data-depto='20']").first)
    toca_en(page, mapa.locator("path[data-distrito='200104']"))  # falla si un punto que solo dice «Piura» tapa al distrito
    mapa.locator("svg[aria-label^='Mapa del distrito de Castilla']").wait_for()


def abre_ventana(page, selector: str) -> None:
    page.locator(f"{HOJA} {selector}").first.click()
    page.locator(f"{VENTANA} [data-zoom-mapa] svg").wait_for()


@pytest.mark.browser
def test_al_acercarse_la_lista_deja_solo_lo_de_ese_lugar_y_dice_cuantas(abre, dia_con_modelos):  # noqa: F811
    page, _ = abre(dia_con_modelos)
    abre_ventana(page, "[data-tema='servicios']")
    filas = page.locator(f"{VENTANA} [data-cae]")
    todas = filas.evaluate_all("x => x.map((f) => [f.dataset.cae, f.hidden])")
    assert len(todas) > 5 and not any(oculta for _, oculta in todas)
    page.locator(f"{VENTANA} [name='zoom-depto']").select_option("15")
    quedan = [cae for cae, oculta in filas.evaluate_all("x => x.map((f) => [f.dataset.cae, f.hidden])") if not oculta]
    assert quedan == [cae for cae, _ in todas if any(c.startswith("15") for c in cae.split())] and 0 < len(quedan) < len(todas)
    assert f"{len(quedan)} de {len(todas)} filas" in page.locator("[data-zoom-cuenta]").inner_text()
    page.locator(f"{VENTANA} [data-zoom-ir='atras']").click()
    assert not any(filas.evaluate_all("x => x.map((f) => f.hidden)"))


@pytest.mark.browser
def test_lo_que_solo_se_sabe_del_pais_lo_dice_y_no_pinta_ningun_departamento(abre, dia_con_modelos):  # noqa: F811
    page, _ = abre(dia_con_modelos)
    abre_ventana(page, "[data-dimension='enfen']")
    assert "no dice en qué departamento" in page.locator(f"{VENTANA} .tb-zoom-ficha").inner_text()
    assert page.locator(f"{VENTANA} path[data-depto]").count() >= 25
    clases = set(page.locator(f"{VENTANA} path[data-depto]").evaluate_all("x => x.map((p) => p.getAttribute('class'))"))
    assert len(clases) == 1 and not re.search(r"tb-m-[0-9]", clases.pop())


@pytest.mark.browser
@pytest.mark.parametrize(("ancho", "alto"), [(390, 844), (1366, 620), (1920, 1080)])
def test_la_ventana_con_mapa_cabe_y_sus_mandos_se_alcanzan(abre, dia_con_modelos, ancho, alto):  # noqa: F811
    page, _ = abre(dia_con_modelos, ancho=ancho, alto=alto)
    abre_ventana(page, "[data-tema='servicios']")
    page.locator(f"{VENTANA} [name='zoom-depto']").select_option("20")
    page.locator(f"{VENTANA} [name='zoom-distrito']:enabled").select_option("200104")
    page.locator(f"{VENTANA} svg[aria-label^='Mapa del distrito de Castilla']").wait_for()
    caja = page.locator(f"{VENTANA} .tb-mapa-caja").bounding_box()
    assert caja["height"] <= alto and caja["x"] >= 0 and caja["x"] + caja["width"] <= ancho
    assert page.evaluate("document.querySelector('#detalle').scrollWidth <= document.querySelector('#detalle').clientWidth")
    if ancho < 720:
        bajos = page.locator(f"{VENTANA} .tb-zoom-mandos :is(select, button)").evaluate_all("x => x.filter((b) => b.getBoundingClientRect().height < 44).length")
        assert bajos == 0
