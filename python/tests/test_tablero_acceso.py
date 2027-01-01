"""Cada cuenta ve solo sus pantallas, y sin lo interno si no lo incluye: en un navegador, con la API de mentira.

Que el servidor no envíe lo demás se prueba en ``js/tablero_cuentas.test.mjs``. Aquí los documentos llegan como él los envía.
"""

from __future__ import annotations

import copy
import json
import re
import subprocess
from pathlib import Path

import pytest
from test_accesibilidad_axe import _axe_source, _violations
from test_geo_console import _need_node
from test_tablero_pantallas import EJEMPLOS, abre, sitio  # noqa: F401  (fixtures)

expect = pytest.importorskip("playwright.sync_api").expect
JS = Path(__file__).parent / "js"
NOMBRE = {"amanecio": "Cómo amaneció", "viene": "Lo que viene", "detalle": "Detalle", "indicadores": "Indicadores"}
RUTA = {"amanecio": "#/", "viene": "#/viene", "detalle": "#/detalle", "indicadores": "#/indicadores"}
TODAS = list(NOMBRE)
DE_VIENE = {"continuidad", "infraestructura", "medida"}


def test_la_logica_con_node():
    r = subprocess.run([_need_node(), "--test", str(JS / "tablero-acceso.test.mjs")], capture_output=True, text=True, timeout=120)
    assert r.returncode == 0, r.stdout[-6000:] + r.stderr[-2000:]
    assert "# fail 0" in r.stdout and "# skipped 0" in r.stdout


def documentos(pantallas: list[str], interno: bool) -> dict:
    docs = copy.deepcopy(EJEMPLOS)
    if not interno:
        docs["interno"] = None
    elif pantallas == ["viene"]:
        for campo in ("registros", "faltantes"):
            docs["interno"][campo] = [r for r in docs["interno"][campo] if r["tipo"] in DE_VIENE]
    if "viene" not in pantallas:
        docs["prospectiva"] = None
    return {**docs, "acceso": {"pantallas": pantallas, "interno": interno}}


def menu_de(pantallas: list[str]) -> list[str]:
    """Las pantallas de la cuenta, con lo público en su lugar: «Alimentos», «Visores», «Combustibles» y «Camas» a la izquierda de «Lo que viene»."""
    propias, lugar = [NOMBRE[p] for p in pantallas], int("amanecio" in pantallas)
    return [*propias[:lugar], "Alimentos", "Visores", "Combustibles", "Camas", *propias[lugar:], "Datos públicos"]


def pestanas(page) -> list[str]:
    return page.locator(".tb-cab nav a").all_inner_texts()


def visto(page) -> str:
    return page.locator("body").inner_text()


CASOS = [([p], i) for p in TODAS for i in (False, True)] + [(["amanecio", "detalle"], False), (["viene", "indicadores"], True), (TODAS, False), (TODAS, True)]
DE_ADENTRO = ("Ingrese para verlos", "Sin datos internos", "Frente interno")


def a_donde_no_llega(page, pantallas: list[str]) -> list[str]:
    """Los enlaces de la página que van a una pantalla que la cuenta no incluye."""
    ajenas = [RUTA[p] for p in TODAS if p not in pantallas]
    enlaces = page.locator("a[href^='#/']").evaluate_all("l => l.map((a) => a.getAttribute('href'))")
    return [e for e in enlaces if e in ajenas or any(len(a) > 2 and e.startswith(f"{a}/") for a in ajenas)]


def revisa_pantalla(page, pantallas: list[str], interno: bool, p: str, ancho: int) -> None:
    page.evaluate("(h) => { location.hash = h; }", RUTA[p])
    page.locator(".tb-cab nav a[aria-current=page]", has_text=NOMBRE[p]).wait_for()
    assert a_donde_no_llega(page, pantallas) == []
    assert page.evaluate("document.documentElement.scrollWidth") <= ancho
    texto = visto(page)
    assert "Su cuenta no incluye «" not in texto
    assert interno or not [x for x in DE_ADENTRO if x in texto], texto


@pytest.mark.browser
@pytest.mark.parametrize("ancho, alto", [(390, 844), (1366, 768)])
@pytest.mark.parametrize("pantallas, interno", CASOS)
def test_solo_sus_pestanas_y_ninguna_puerta_que_no_abre(abre, pantallas, interno, ancho, alto):  # noqa: F811
    page, api = abre(documentos(pantallas, interno), ancho=ancho, alto=alto)
    assert pestanas(page) == menu_de(pantallas)
    for p in pantallas:
        revisa_pantalla(page, pantallas, interno, p, ancho)
    assert interno or "ayer" not in api.pedidos, "no pide lo interno de ayer"


@pytest.mark.browser
def test_una_direccion_guardada_que_ya_no_le_toca_dice_por_que_se_ve_otra(abre):  # noqa: F811
    page, _ = abre(documentos(["viene"], False), ruta="#/detalle/agua")
    expect(page.locator("[role=status]", has_text="Su cuenta no incluye «Detalle»: se muestra «Lo que viene».")).to_be_visible()
    assert page.locator(".tb-cab nav a[aria-current=page]").inner_text() == "Lo que viene"


@pytest.mark.browser
def test_sin_lo_interno_lo_de_afuera_toma_todo_el_ancho(abre):  # noqa: F811
    page, _ = abre(documentos(TODAS, False))
    con, _ = abre(documentos(TODAS, True))
    mide = "() => ['t-afuera', 't-mapa'].map((id) => document.getElementById(id).closest('section').getBoundingClientRect()).reduce((s, r) => s + r.width, 0)"
    assert page.locator("#t-adentro").count() == 0
    assert page.evaluate(mide) > con.evaluate(mide) * 1.2


GUARDADAS = {
    "solo-frente-interno": {"plegadas": ["afuera", "mapa"]},
    "interno-plegado": {"plegadas": ["adentro"]},
    "interno-primero-y-ancho": {"orden": {"amanecio": ["adentro", "afuera", "mapa"]}, "anchos": {"adentro": 60, "afuera": 20, "mapa": 20}},
}


@pytest.mark.browser
@pytest.mark.parametrize("cual", GUARDADAS)
def test_el_permiso_manda_sobre_la_vista_guardada_y_no_la_borra(abre, cual):  # noqa: F811
    """Otra persona dejó su vista en este navegador. Quien no tiene lo interno no lo ve ni en «Personalizar», y a la otra le queda igual."""
    page, _ = abre(documentos(TODAS, False))
    clave = "enso-tablero-preferencias-v1"
    vista = {"v": 1, "orden": {}, "plegadas": [], "ocultos": {}, "periodo": "hoy", **GUARDADAS[cual]}
    page.evaluate("([k, v]) => localStorage.setItem(k, v)", [clave, json.dumps(vista)])
    page.reload()
    page.locator(".tb-hoja:not([hidden]) #t-afuera").wait_for()
    assert "Frente interno" not in visto(page)
    assert page.locator(".tb-hoja:not([hidden]) .tb-panel").first.is_visible()
    page.get_by_role("button", name="Personalizar").click()
    ventana = page.locator("dialog[open]")
    ventana.wait_for()
    assert "nterno" not in ventana.inner_text(), ventana.inner_text()
    page.get_by_role("button", name="Listo").click()
    queda = json.loads(page.evaluate("(k) => localStorage.getItem(k)", clave))
    assert sorted(queda["plegadas"]) == sorted(vista["plegadas"])


@pytest.mark.browser
def test_impreso_sale_solo_lo_suyo(abre):  # noqa: F811
    page, _ = abre(documentos(["amanecio"], False))
    page.emulate_media(media="print")
    texto = visto(page)
    assert "Cómo amaneció" in texto and "Lo que viene" not in texto and "Frente interno" not in texto


@pytest.mark.browser
def test_al_quitarle_lo_interno_desaparece_en_la_consulta_siguiente(abre):  # noqa: F811
    page, api = abre(documentos(TODAS, True))
    page.locator("#t-adentro").wait_for()
    api.docs = documentos(["amanecio"], False)
    page.clock.run_for(61_000)
    page.locator("#t-adentro").wait_for(state="detached")
    assert pestanas(page) == menu_de(["amanecio"])


@pytest.mark.browser
@pytest.mark.parametrize("pantallas, interno, abierta", [(TODAS, False, False), (["viene"], True, False), (TODAS, True, True)])
def test_la_ventana_abierta_con_datos_internos_se_cierra_si_se_le_quitan(abre, pantallas, interno, abierta):  # noqa: F811
    page, api = abre(documentos(TODAS, True))
    page.get_by_role("button", name=re.compile("Agencias que atienden")).first.click()
    ventana = page.locator("#detalle[open]")
    ventana.wait_for()
    api.docs = documentos(pantallas, interno)
    with page.expect_response("**/api/tablero/estado"):
        page.clock.run_for(61_000)
    expect(page.locator(".tb-cab nav a:not([href^='#/publico'])")).to_have_count(len(pantallas))  # ya se dibujó con lo nuevo
    expect(ventana).to_have_count(int(abierta))
    assert abierta or page.locator("#detalle").inner_text() == ""


@pytest.mark.browser
def test_elegir_una_vista_lista_no_abre_lo_que_otra_cuenta_dejo_plegado(abre):  # noqa: F811
    page, _ = abre(documentos(TODAS, False))
    clave = "enso-tablero-preferencias-v1"
    page.evaluate("([k, v]) => localStorage.setItem(k, v)", [clave, json.dumps({"v": 1, "orden": {}, "plegadas": ["adentro"], "ocultos": {}, "periodo": "hoy"})])
    page.reload()
    page.locator(".tb-hoja:not([hidden]) #t-afuera").wait_for()
    page.get_by_role("button", name="Personalizar").click()
    page.locator("[data-reparto=mapa]").check()
    page.get_by_role("button", name="Listo").click()
    assert sorted(json.loads(page.evaluate("(k) => localStorage.getItem(k)", clave))["plegadas"]) == ["adentro", "afuera"]


@pytest.mark.browser
@pytest.mark.parametrize("ancho", [390, 1366])
@pytest.mark.parametrize("pantallas, interno", [(["amanecio"], False), (["viene"], True), (["detalle"], False), (["indicadores"], False)])
def test_sin_fallas_de_accesibilidad(abre, pantallas, interno, ancho):  # noqa: F811
    # La página entera a la vista: la cinta va pegada al pie, y lo que tapa al abrir se alcanza al deslizar. Que no tape lo enfocado, en test_tablero_cinta_pie.py.
    page, _ = abre(documentos(pantallas, interno), ancho=ancho, alto=3000 if ancho < 480 else 768)
    assert _violations(page, _axe_source()) == []
