"""«Pedir datos» (docs/tablero/pedir-datos.md): las reglas y el reloj con ``node --test``; aquí, además, el botón en el navegador.

La última prueba une todo: la página, la API y el reloj de Cloudflare de verdad, con un GitHub de mentira.
"""

from __future__ import annotations

import copy
import json
import os
import subprocess
import urllib.request

import pytest
from test_accesibilidad_axe import _axe_source, _violations
from test_geo_console import _need_node
from test_tablero_en_vivo_29dic import _callado
from test_tablero_integracion import CLAVE, JS, ROOT, _espera, _puerto_libre
from test_tablero_maqueta import ENCIMADOS, _se_salen
from test_tablero_pantallas import CABECERAS, EJEMPLOS, abre, sitio  # noqa: F401
from test_tablero_personal import dia_con_modelos, dia_real  # noqa: F401

from tools import geo_users

expect = pytest.importorskip("playwright.sync_api").expect
LISTA = {"estado": "lista", "hacia": None, "desde": None, "datosDe": EJEMPLOS["externo"]["generadoEn"]}
PEDIDA = {**LISTA, "estado": "pedida", "hacia": "2027-01-04T12:15:00Z"}


@pytest.mark.parametrize("archivo", ["tablero_actualizacion.test.mjs", "tablero-pedido.test.mjs", "tablero-respaldo.test.mjs"])
def test_la_logica_con_node(archivo):
    r = subprocess.run([_need_node(), "--test", "--test-reporter=tap", str(JS / archivo)], capture_output=True, text=True, timeout=120)
    assert r.returncode == 0, r.stdout[-6000:] + r.stderr[-2000:]
    assert "# fail 0" in r.stdout and "# skipped 0" in r.stdout


def _con_permiso(docs: dict | None = None) -> dict:
    docs = copy.deepcopy(EJEMPLOS if docs is None else docs)
    acceso = docs.get("acceso") or {"pantallas": ["amanecio", "viene", "detalle", "indicadores"], "interno": True}
    return {**docs, "acceso": {**acceso, "pideDatos": True}}


def _responde(page, ver: dict, pedir: dict | None = None) -> list[dict]:
    """La API de «Pedir datos». Devuelve los POST que llegaron."""
    posts = []

    def atiende(route):
        es_post = route.request.method == "POST"
        if es_post:
            posts.append(route.request.headers)
        route.fulfill(status=200, headers=CABECERAS, json=pedir if es_post else ver)

    page.route("**/api/tablero/actualizacion", atiende)
    return posts


@pytest.mark.browser
def test_sin_el_permiso_no_hay_boton(abre):  # noqa: F811
    page, _ = abre()
    assert page.locator("[data-datos]").count() == 0


@pytest.mark.browser
def test_pedir_avisa_hasta_que_llegan_los_datos(abre):  # noqa: F811
    docs = _con_permiso()
    page, api = abre(docs)
    posts = _responde(page, LISTA, PEDIDA)
    page.locator("[data-datos]").click()
    caja = page.locator("[data-pedido-caja]")
    expect(caja).to_contain_text("una vez cada 12 horas")
    assert posts == [], "abrir la ventana no gasta el turno"
    caja.locator("[data-pide]").dblclick()
    expect(caja).to_contain_text("hacia las 07:15")
    assert len(posts) == 1 and posts[0]["x-tablero-usuario"] == "jefatura"
    assert page.evaluate("document.activeElement.matches('[data-pedido-caja]')"), "el foco no se pierde al irse el botón"
    page.keyboard.press("Escape")
    expect(page.locator(".tb-avisos")).to_contain_text("Actualización en camino. Los datos nuevos deberían llegar hacia las 07:15")
    api.docs["externo"]["generadoEn"] = "2027-01-04T12:10:30Z"
    page.clock.run_for(61_000)
    expect(page.locator(".tb-avisos")).to_contain_text("Llegó la lectura de las 07:10, con 3 de 5 fuentes al día")


@pytest.mark.browser
def test_quien_pierde_por_un_instante_se_entera_si_el_otro_pedido_fallo(abre):  # noqa: F811
    page, _ = abre(_con_permiso())
    ver = dict(LISTA)
    posts = _responde(page, ver, {**LISTA, "estado": "en-curso"})
    page.locator("[data-datos]").click()
    caja = page.locator("[data-pedido-caja]")
    caja.locator("[data-pide]").click()
    expect(caja).to_contain_text("Comprobando si salió")
    ver.update(estado="espera", motivo="fallo", desde="2027-01-04T12:13:00Z")
    page.clock.run_for(3_500)
    expect(caja).to_contain_text("no salió. Se puede volver a pedir desde las 07:13")
    assert len(posts) == 1, "mirar otra vez no es pedir otra vez"


@pytest.mark.browser
@pytest.mark.parametrize("respuesta, dice", [
    ({"estado": "en-curso", "hacia": "2027-01-04T12:13:00Z"}, "Ya hay una actualización en curso"),
    ({"estado": "programada", "hacia": "2027-01-04T12:20:00Z"}, "está en cola"),
    ({"estado": "espera", "motivo": "persona", "desde": "2027-01-04T20:00:00Z", "hacia": None}, "desde las 15:00"),
])
def test_cuando_no_toca_se_dice_por_que_y_no_hay_boton_que_apretar(abre, respuesta, dice):  # noqa: F811
    page, _ = abre(_con_permiso())
    posts = _responde(page, {**LISTA, **respuesta})
    page.locator("[data-datos]").click()
    expect(page.locator("[data-pedido-caja]")).to_contain_text(dice)
    assert page.locator("[data-pide]").count() == 0 and posts == []


@pytest.mark.browser
@pytest.mark.parametrize("tema", ["light", "dark"])
def test_la_ventana_no_tiene_fallas_de_accesibilidad(abre, tema):  # noqa: F811
    page, _ = abre(_con_permiso(), ancho=390, alto=844)
    page.emulate_media(color_scheme=tema)
    _responde(page, LISTA)
    page.locator("[data-datos]").click()
    page.locator("[data-pide]").wait_for()
    page.clock.resume()
    assert _violations(page, _axe_source()) == []
    assert page.evaluate("document.documentElement.scrollWidth") <= 390


@pytest.mark.browser
@pytest.mark.parametrize("letra", ["browser", "browser_letras_anchas"])
def test_con_todas_las_pestanas_y_botones_el_menu_no_se_corta(abre, request, dia_con_modelos, letra):  # noqa: F811
    """Con todas las pestañas y los cinco botones, de 1440 px en adelante «Datos públicos» quedaba cortado por el borde del menú."""
    page, _ = abre(_con_permiso(_callado(dia_con_modelos)), ancho=1440, alto=900, nav=request.getfixturevalue(letra))
    for ancho in (1280, 1300, 1366, 1440, 1536, 1600, 1920):
        page.set_viewport_size({"width": ancho, "height": 900})
        assert page.locator(".tb-nav").evaluate("(e) => [e.children.length, e.scrollWidth - e.clientWidth]") == [8, 0], ancho


@pytest.mark.browser
@pytest.mark.parametrize("letra", ["browser", "browser_letras_anchas"])
@pytest.mark.parametrize("ruta", ["", "#/viene"])
@pytest.mark.parametrize("ancho, alto", [(1366, 768), (1366, 625), (1280, 768), (1440, 900)])
def test_con_el_boton_la_pantalla_entra_en_el_peor_dia(abre, request, dia_con_modelos, letra, ruta, ancho, alto):  # noqa: F811
    page, _ = abre(_con_permiso(_callado(dia_con_modelos)), ruta, ancho=ancho, alto=alto, nav=request.getfixturevalue(letra))
    assert page.locator("[data-datos]").is_visible()
    assert page.evaluate("document.documentElement.scrollHeight - innerHeight") <= 0
    assert _se_salen(page, ancho, False) == [] and page.evaluate(ENCIMADOS) == []


@pytest.fixture
def servidor():
    clave = geo_users.hash_password(CLAVE)
    cuentas = {u: {"hash": clave, "roles": ["lectura", "pedir_datos"]} for u in ("ana", "beto")}
    puerto = _puerto_libre()
    env = {**os.environ, "TABLERO_USERS": json.dumps(cuentas), "TABLERO_INGESTA_TOKEN": "x" * 40, "TABLERO_RELOJ": "local"}
    proc = subprocess.Popen([_need_node(), str(JS / "dev-server.mjs"), "--site", str(ROOT / "public"), "--port", str(puerto)], env=env, stdout=subprocess.DEVNULL, stderr=subprocess.STDOUT)
    try:
        _espera(puerto)
        yield f"http://localhost:{puerto}"
    finally:
        proc.terminate()
        proc.wait(10)


def _entra(page, base: str, usuario: str) -> None:
    page.goto(f"{base}/tablero/")
    page.fill("#usuario", usuario)
    page.fill("#clave", CLAVE)
    page.click("#ingreso-form button")
    page.locator("[data-datos]").click()


@pytest.mark.browser
def test_de_punta_a_punta_dos_personas_y_una_sola_corrida(browser, servidor):
    """Página, API y reloj de verdad: la primera pide y la segunda lee que ya va, sin gastar su turno."""
    paginas = [browser.new_context(locale="es-PE").new_page() for _ in range(2)]
    try:
        _entra(paginas[0], servidor, "ana")
        _entra(paginas[1], servidor, "beto")
        for p in paginas:
            p.locator("[data-pide]").wait_for()  # las dos ventanas dicen que se puede
        for p in paginas:
            p.locator("[data-pide]").click()
        expect(paginas[0].locator("[data-pedido-caja]")).to_contain_text("Pedido hecho")
        expect(paginas[1].locator("[data-pedido-caja]")).to_contain_text("Ya hay una actualización en curso")
        expect(paginas[1].locator("[data-pedido-caja]")).to_contain_text("sigue disponible")
        with urllib.request.urlopen(f"{servidor}/__pedidos") as r:
            assert json.loads(r.read()) == ["https://api.github.com/repos/PillB/observatorio-enso-peru/actions/workflows/tablero.yml/dispatches"]
    finally:
        for p in paginas:
            p.context.close()
