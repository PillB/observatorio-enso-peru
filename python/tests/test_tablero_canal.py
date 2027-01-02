"""La segunda capa cifrada, en un navegador de verdad: se graba todo lo que pasa por la red, como un proxy de empresa que abre HTTPS, y se busca en lo grabado.

Las cifras, los comentarios y la llave son inventados. El protocolo se prueba en ``js/tablero_canal.test.mjs``.
"""

from __future__ import annotations

import base64
import re

import pytest
from test_tablero_carga import CLAVE, abre, base, cuentas, entra, expect, sitio  # noqa: F401 — son fixtures
from test_tablero_directos import _escribe, _guarda, _tablero, con_llave  # noqa: F401 — son fixtures

pytestmark = pytest.mark.browser
SECRETOS = ("987654", "Comentario reservado", "Locales cerrados", CLAVE)
OLVIDA = "() => new Promise((r) => { const p = indexedDB.deleteDatabase('tablero-canal'); p.onsuccess = p.onerror = p.onblocked = () => r(); })"
SIN_IDB = "Object.defineProperty(window, 'indexedDB', { get() { throw new DOMException('bloqueado', 'SecurityError'); } });"


def _visible(crudo: bytes) -> str:
    """Lo que se lee a simple vista, y lo que sale al deshacer el base64 que traiga."""
    dentro = [base64.b64decode(b + b"=" * (-len(b) % 4)) for b in re.findall(rb"[A-Za-z0-9+/]{24,}", crudo) if len(b) % 4 != 1]
    return b"\n".join([crudo, *dentro]).decode("utf-8", "replace")


def _graba(page) -> list[bytes]:
    """Todo lo que va y vuelve del Tablero en este navegador, cabeceras incluidas."""
    lleva: list[bytes] = []

    def pasa(route):
        q = route.request
        r = route.fetch()
        lleva.extend([q.url.encode(), repr(q.all_headers()).encode(), q.post_data_buffer or b"", repr(r.headers).encode(), r.body()])
        route.fulfill(response=r)
    page.context.route("**/api/tablero/**", pasa)
    return lleva


def _lo_visto(page, red: list[bytes]) -> str:
    """Deja de grabar y espera lo que está en camino: si no, un pedido a medias falla al cerrar el navegador, ya en la prueba siguiente."""
    page.context.unroute_all(behavior="wait")
    return _visible(b"\n".join(red))


def _un_dia(page) -> str:
    """Ingresa en la consola, guarda, baja el CSV, mira el tablero en otra pestaña, sale y vuelve a ingresar en él. Da lo que vio la red."""
    page.get_by_role("button", name="Salir").click()
    page.locator("input[type=password]").wait_for()
    red = _graba(page)
    entra(page, "admin1")
    _escribe(page, "Infraestructura", "Locales cerrados", "987654", comentario="Comentario reservado")
    _guarda(page, "Guardado. Locales cerrados: 987")
    fila = page.locator("[data-id='indicador:locales-cerrados']")
    fila.get_by_role("button", name="Valores").click()
    expect(page.locator("#t-dialogo tbody tr")).to_have_count(1)
    return _lo_visto(page, red)


def test_la_red_no_ve_ni_cifras_ni_contrasenas(con_llave, abre):  # noqa: F811
    visto = _un_dia(abre("admin1"))
    assert "/api/tablero/canal" in visto and "/api/tablero/registros" in visto
    assert [s for s in SECRETOS if s in visto] == []


def test_sin_la_llave_del_sitio_la_misma_grabacion_si_las_ve(abre):  # noqa: F811
    """El contraste: si esta deja de encontrarlas, la de arriba ya no prueba nada."""
    visto = _un_dia(abre("admin1"))
    assert [s for s in SECRETOS if s not in visto] == []


def test_el_tablero_ingresa_y_lee_sin_que_la_red_lo_vea(con_llave, abre):  # noqa: F811
    admin = abre("admin1")
    _escribe(admin, "Infraestructura", "Locales cerrados", "987654", comentario="Comentario reservado")
    _guarda(admin, "Guardado.")
    t = _tablero(abre("jefa1"))
    t.locator("[data-salir]").click()
    red = _graba(t)
    t.fill("#usuario", "jefa1")
    t.fill("#clave", CLAVE)
    t.click("#ingreso-form button")
    expect(t.locator("[data-bloque=infraestructura]")).to_contain_text("Comentario reservado")
    visto = _lo_visto(t, red)
    assert "/api/tablero/estado" in visto
    assert [s for s in SECRETOS if s in visto] == []


def test_la_llave_guardada_sirve_y_no_se_puede_leer(con_llave, abre):  # noqa: F811
    page = abre("admin1")
    page.get_by_text("Cifrado: todo cifrado").click()
    expect(page.locator("#ti-viaje")).to_contain_text("van con un cifrado propio")
    dice = page.evaluate("""() => new Promise((listo) => { const p = indexedDB.open('tablero-canal', 1);
      p.onsuccess = () => { const g = p.result.transaction('canal').objectStore('canal').get('actual');
        g.onsuccess = () => crypto.subtle.exportKey('raw', g.result.clave).then(() => 'se leyó', (x) => x.name).then((x) => { p.result.close(); listo(x); }); }; })""")
    assert dice == "InvalidAccessError"
    assert "boleto" not in page.evaluate("JSON.stringify([{...localStorage}, {...sessionStorage}])")


@pytest.mark.parametrize("donde", ["tablero", "consola"])
def test_una_sesion_de_antes_pide_ingresar_una_vez_y_sigue(con_llave, abre, donde):  # noqa: F811
    """Quien ya estaba adentro al publicarse el canal, o borró los datos del sitio: una sola vez, con el motivo a la vista."""
    page = abre("jefa1" if donde == "tablero" else "admin1")
    page = _tablero(page) if donde == "tablero" else page
    page.evaluate(OLVIDA)
    pedidos: list[str] = []
    page.on("request", lambda r: pedidos.append(r.url.split("?")[0].split("/api/tablero/")[-1]) if "/api/tablero/" in r.url else None)
    page.reload()
    page.locator("input[type=password]:visible").wait_for()
    expect(page.locator("#ingreso-motivo, #t-motivo").filter(has_text="Vuelva a entrar: las cifras").first).to_be_visible()
    page.wait_for_timeout(1500)
    assert len(pedidos) < 8, pedidos  # no gira pidiendo lo mismo
    if donde == "tablero":
        page.fill("#usuario", "jefa1")
        page.fill("#clave", CLAVE)
        page.click("#ingreso-form button")
        page.locator("[data-salir]:visible").wait_for()
        page.reload()
        page.locator("[data-salir]:visible").wait_for()
    else:
        entra(page, "admin1")
        page.reload()
        expect(page.locator("#t-vista h1")).to_have_text("Indicadores del frente interno")


def test_si_el_navegador_no_deja_guardar_se_trabaja_igual_hasta_recargar(con_llave, browser, base):  # noqa: F811
    ctx = browser.new_context(locale="es-PE")
    try:
        ctx.add_init_script(SIN_IDB)
        page = ctx.new_page()
        page.set_default_timeout(8000)
        page.goto(base)
        entra(page, "admin1")
        _escribe(page, "Infraestructura", "Locales cerrados", "21")
        _guarda(page, "Guardado.")
        page.reload()
        page.locator("input[type=password]:visible").wait_for()
        entra(page, "admin1")
        expect(page.locator("[data-id='indicador:locales-cerrados']")).to_contain_text("21")
    finally:
        ctx.close()
