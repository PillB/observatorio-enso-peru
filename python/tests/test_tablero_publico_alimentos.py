"""«Alimentos y combustibles» en el navegador: su lugar en el menú, qué pasa al tocar y si se lee en cada estilo.

Los cálculos van en ``js/tablero-alimentos.test.mjs``. El reloj de estas pruebas está en el 4 de enero de 2027: con él, las vías
de la foto del 30 de diciembre ya vencieron, que es el caso que más importa no pintar como de hoy.
"""

from __future__ import annotations

import json
import re
import subprocess
from datetime import datetime, timezone

import pytest
from test_geo_console import _need_node
from test_tablero_estilos import ESTILOS, MODOS
from test_tablero_pantallas import JS, ROOT, expect, sitio  # noqa: F401
from test_tablero_publico import CAJA, abre  # noqa: F401

from tools import tablero_legible as legible

DOC = json.loads((ROOT / "public/assets/tablero/alimentos/panorama.json").read_text(encoding="utf-8"))
EL_30 = datetime(2026, 12, 30, 15, tzinfo=timezone.utc)
RUTA = "#/publico/alimentos"
MENU = ["Cómo amaneció", "Alimentos", "Lo que viene", "Datos públicos"]


def test_los_calculos_con_node():
    r = subprocess.run([_need_node(), "--test", str(JS / "tablero-alimentos.test.mjs")], capture_output=True, text=True, timeout=120)
    assert r.returncode == 0 and "# fail 0" in r.stdout and "# skipped 0" in r.stdout, r.stdout[-6000:] + r.stderr[-1000:]


def test_la_foto_no_lleva_lo_que_no_es_publico():
    """Nada de personas, establecimientos ni medicinas; y cada enlace es de un sitio que se nombra aquí."""
    texto = json.dumps(DOC, ensure_ascii=False)
    assert not re.search(r"\bRUC\b|raz[oó]n social|@|digemid|\b(?:10|20)\d{9}\b", texto, re.IGNORECASE)
    assert set(re.findall(r"https?://([^/\"]+)", texto)) == {"www.gob.pe", "idesep.senamhi.gob.pe", "andina.pe", "canaln.pe", "gestion.pe"}


#: Leído del libro del MTC del 30 de diciembre, mañana: lo que ahí dice «tránsito interrumpido» entre las capitales de las dos provincias.
CIERRES_DEL_MTC = {
    ("PE-1N", "Talara", "Contralmirante Villar"): "VIALES-007168", ("PE-1NI", "Chiclayo", "Santa Cruz"): "VIALES-007152",
    ("PE-1SD", "Ilo", "Jorge Basadre"): "VIALES-007158", ("PE-12A", "Marañón", "Tocache"): "VIALES-007017",
    ("PE-5NA", "Oxapampa", "Puerto Inca"): "VIALES-007171 y 007172",
}


def test_solo_figura_cerrada_la_entrada_que_el_mtc_da_por_interrumpida():
    """La Panamericana entre Nazca y Caravelí salió cerrada por una nota de prensa del 27, con el MTC citado como fuente: el del 30 la da por restringida."""
    cerradas = [(e["ruta"], *sorted(e["tramo"])) for d in DOC["departamentos"] for e in d["acceso"]["entradas"] if e["estado"] == "cerrada"]
    assert sorted(cerradas) == sorted((r, *sorted(t)) for r, *t in CIERRES_DEL_MTC for _ in range(2)), "cada una, desde sus dos lados"


@pytest.fixture
def pagina(abre):  # noqa: F811
    def _pagina(resto="", ahora=None, estilo=None, **opciones):
        page, api, fallas = abre(f"{RUTA}{resto}", ids=None, **opciones)
        if estilo:
            page.evaluate("(v) => localStorage.setItem('enso-tablero-preferencias-v1', JSON.stringify(v))", {"v": 1, "orden": {}, "plegadas": [], "ocultos": {}, "periodo": "hoy", **estilo})
        if ahora or estilo:
            page.clock.set_fixed_time(ahora or EL_30)
            page.reload()
        page.locator(f"{CAJA} [data-seccion=ali-mapa] path[data-depto]").first.wait_for()
        assert [f for f in fallas if "/data/" not in f and "Failed to load resource" not in f] == [], "los del sitio construido no están en una copia limpia"
        return page
    return _pagina


def menu(page) -> list[str]:
    return page.locator(".tb-cab:visible nav a").all_inner_texts()


@pytest.mark.browser
def test_sale_entre_las_dos_pantallas_y_se_va_y_se_vuelve_por_el_mismo_menu(pagina):
    page = pagina(sesion=True)
    page.locator(".tb-cab:visible nav a", has_text="Detalle").wait_for()  # la sesión llega después y completa el menú
    completo = [*MENU[:3], "Detalle", "Indicadores", MENU[3]]
    assert menu(page) == completo
    page.locator(".tb-cab:visible nav a", has_text="Lo que viene").click()
    page.locator(".tb-cab:visible nav a[aria-current=page]", has_text="Lo que viene").wait_for()
    assert menu(page) == completo
    page.locator(".tb-cab:visible nav a", has_text="Alimentos").click()
    expect(page.locator(".tb-cab:visible nav a[aria-current=page]")).to_have_text("Alimentos")


@pytest.mark.browser
def test_sin_cuenta_se_ofrecen_las_dos_vecinas(pagina):
    assert menu(pagina()) == MENU


@pytest.mark.browser
def test_un_tema_cambia_el_mapa_un_departamento_su_detalle_y_la_direccion_guarda_los_dos(pagina):
    page = pagina(ahora=EL_30)
    expect(page.locator(".ali-depto h2")).to_have_text("Tumbes")
    page.locator("[data-seccion=ali-temas] [data-tema=cultivos]").click()
    expect(page.locator("[data-seccion=ali-mapa] .ali-capa")).to_have_text("Riesgo de cultivos por clima")
    assert page.evaluate("document.activeElement.dataset.tema") == "cultivos", "el foco sigue en lo que se tocó"
    page.locator("[data-seccion=ali-orden] [data-ver='16']").click()
    expect(page.locator(".ali-depto h2")).to_have_text("Loreto")
    assert page.evaluate("location.hash") == f"{RUTA}/16/cultivos"
    page.reload()
    expect(page.locator(".ali-depto h2")).to_have_text("Loreto")
    expect(page.locator("[data-seccion=ali-mapa] .ali-capa")).to_have_text("Riesgo de cultivos por clima")
    page.locator("[data-seccion=ali-mapa] path[data-depto='20']").click()
    expect(page.locator(".ali-depto h2")).to_have_text("Piura")
    expect(page.locator(".ali-ficha", has_text="Vías de acceso")).to_contain_text("1 de 6 entradas cerradas")


@pytest.mark.browser
def test_el_dia_que_vencen_las_vias_se_dice_y_tumbes_sigue_primero(pagina):
    page = pagina()  # 4 de enero
    expect(page.locator(".ali-frase")).to_contain_text("al 30 dic y sin confirmar desde entonces: Tumbes")
    expect(page.locator("[data-seccion=ali-temas] .tb-tema", has_text="Vías de acceso")).to_contain_text("Atrasado")
    expect(page.locator("[data-seccion=ali-orden] tbody tr").first).to_contain_text("Tumbes")
    expect(page.locator("[data-seccion=ali-orden] thead")).to_contain_text("al 30 dic")


@pytest.mark.browser
def test_con_la_pestana_abierta_pasa_a_atrasado_sin_recargar(pagina):
    page = pagina(ahora=EL_30)
    expect(page.locator(".ali-frase")).to_contain_text("Según nuestro cálculo: Tumbes tiene muy alta probabilidad de aislamiento")
    page.clock.set_fixed_time(datetime(2027, 1, 3, 15, tzinfo=timezone.utc))
    page.evaluate("document.dispatchEvent(new Event('visibilitychange'))")
    expect(page.locator(".ali-frase")).to_contain_text("sin confirmar desde entonces")


@pytest.mark.browser
@pytest.mark.parametrize(("ancho", "alto"), [(1366, 768), (1920, 1080), (820, 1180), (390, 844)])
def test_lo_de_arriba_entra_en_la_pantalla_y_nada_se_sale(pagina, ancho, alto):
    page = pagina(ahora=EL_30, ancho=ancho, alto=alto)
    assert page.evaluate("document.documentElement.scrollWidth") <= ancho
    if ancho >= 1100:
        abajo = page.evaluate("Math.max(...[...document.querySelectorAll('.ali-arriba [data-seccion]')].map((x) => x.getBoundingClientRect().bottom))")
        assert abajo <= alto, "las tres secciones se ven sin desplazarse"


@pytest.mark.browser
@pytest.mark.parametrize("modo", MODOS)
@pytest.mark.parametrize("estilo", [None, *ESTILOS])
def test_se_lee_en_cada_estilo(pagina, estilo, modo):
    for resto in ("", "/20/cultivos"):
        page = pagina(resto, estilo={"estilo": estilo, "modo": modo}, alto=1500)  # la lista entera a la vista: lo que un cuadro recorta no se puede medir
        page.evaluate("async () => { await document.fonts.ready; }")
        page.locator(".ali-metodo summary").click()
        assert page.evaluate("[document.documentElement.dataset.estilo ?? null, document.documentElement.dataset.theme]") == [estilo, modo]
        assert len(legible.mide(page, "body")) >= 3 and legible.no_se_leen(page, "body") == []


@pytest.mark.browser
@pytest.mark.parametrize("resto", ["/constructor", "/99/nada", "/toString/cultivos"])
def test_una_direccion_mal_escrita_no_rompe_la_pagina(pagina, resto):
    expect(pagina(resto, ahora=EL_30).locator(".ali-depto h2")).to_have_text("Tumbes")


@pytest.mark.browser
def test_si_el_mapa_llega_con_otra_forma_se_dice_y_la_lista_sigue(abre):  # noqa: F811
    page, _, _ = abre("#/publico/dengue", ids=None)
    page.route("**/assets/peru-map.json*", lambda r: r.fulfill(json={}))
    page.goto(page.url.split("#")[0] + RUTA)
    page.reload()
    expect(page.locator("[data-seccion=ali-mapa]")).to_contain_text("No llegó el mapa (llegó con otra forma). La lista está completa.")
    assert page.locator("[data-seccion=ali-orden] tbody tr").count() == 25


@pytest.mark.browser
def test_si_falta_un_departamento_la_pagina_lo_dice_y_no_muestra_una_lista_incompleta(abre):  # noqa: F811
    page, _, _ = abre("#/publico/dengue", ids=None)
    sin_tumbes = {**DOC, "departamentos": [d for d in DOC["departamentos"] if d["codigo"] != "24"]}
    page.route("**/alimentos/panorama.json*", lambda r: r.fulfill(json=sin_tumbes))
    page.goto(page.url.split("#")[0] + RUTA)
    page.reload()
    expect(page.locator("#publica")).to_contain_text("no trae Tumbes")
    assert page.locator("[data-seccion=ali-orden]").count() == 0


@pytest.mark.browser
def test_en_un_telefono_angosto_y_con_la_letra_al_doble_nada_se_sale(pagina):
    page = pagina(ahora=EL_30, ancho=320, alto=640)
    assert page.evaluate("document.documentElement.scrollWidth") <= 320
    page = pagina(ahora=EL_30, ancho=1366, alto=768)
    page.evaluate("document.documentElement.style.fontSize = '200%'")
    assert page.evaluate("document.documentElement.scrollWidth") <= 1366


@pytest.mark.browser
def test_en_papel_sale_la_lista_entera_y_como_se_calcula(pagina):
    page = pagina(ahora=EL_30)
    page.emulate_media(media="print")
    page.evaluate("window.dispatchEvent(new Event('beforeprint'))")
    assert page.locator(".ali-corre").evaluate("(x) => x.scrollHeight <= x.clientHeight + 1")
    assert page.locator(".ali-metodo dl").is_visible()


@pytest.mark.browser
def test_personalizar_pliega_quita_y_se_guarda_solo_para_esta_pantalla(pagina):
    page = pagina(ahora=EL_30)
    page.locator("[data-pliega=ali-orden]").click()
    expect(page.locator("[data-seccion=ali-orden].tb-plegada")).to_contain_text("Tumbes")
    page.locator(".tb-cab:visible [data-personalizar=boton]").click()
    page.locator("[data-casilla='temas:cultivos']").uncheck()
    page.locator("[data-listo]").click()
    expect(page.locator("[data-seccion=ali-temas]")).to_contain_text("Fuera de su vista: Riesgo de cultivos por clima")
    page.reload()
    page.locator("[data-seccion=ali-orden].tb-plegada").wait_for()
    assert page.locator("[data-seccion=ali-temas] .tb-tema").count() == 4
    guardado = json.loads(page.evaluate("localStorage.getItem('enso-tablero-preferencias-v1')"))
    assert list(guardado["pantallas"]) == ["alimentos"] and guardado["plegadas"] == []


@pytest.mark.browser
def test_las_vias_en_rojo_se_ven_aunque_las_quiten(pagina):
    page = pagina(ahora=EL_30)
    page.locator(".tb-cab:visible [data-personalizar=boton]").click()
    page.locator("[data-casilla='temas:acceso']").uncheck()
    page.locator("[data-listo]").click()
    expect(page.locator("[data-seccion=ali-temas] .tb-tema", has_text="Vías de acceso")).to_be_visible()
