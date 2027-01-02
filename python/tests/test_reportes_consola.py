"""Enviar un reporte desde el sitio y verlo en la consola (``/admin/reportes.html``), con las Functions reales y bases vacías.

De punta a punta, en un navegador y con cuentas distintas: lo que se espera sale de docs/qa-reportes.md. Las personas son inventadas.
"""
from __future__ import annotations

import json
import os
import socket
import subprocess
import time
from contextlib import contextmanager
from pathlib import Path

import pytest
from conftest import ROOT
from test_accesibilidad_axe import _axe_source, _violations
from test_browser import browser, expect  # noqa: F401
from test_geo_console import _free_port, _need_node
from test_reportar import LENTO, PNG, llena

from tools import geo_users

pytestmark = pytest.mark.browser
CLAVE = "clave-de-prueba-1"
CUENTAS = {"prueba1": ["probador"], "prueba2": ["probador"], "supervisa1": ["supervisor"], "salud1": ["personas"]}
MALO = "<img src=x onerror=alert(1)>"


@contextmanager
def servidor(request, **mas):
    d = request.config.getoption("--site-dir")
    if not d:
        pytest.skip("requiere --site-dir")
    puerto = _free_port()
    clave = geo_users.hash_password(CLAVE)
    env = dict(os.environ, TABLERO_USERS=json.dumps({u: {"hash": clave, "roles": r} for u, r in CUENTAS.items()}), QA_SECRETO="z" * 40,
               QA_AVISOS="uno@prueba.example", BOLETIN_MAIL_WEBHOOK="local", BOLETIN_MAIL_WEBHOOK_SECRET="x", SITE_URL=f"http://localhost:{puerto}/", **mas)
    proc = subprocess.Popen([_need_node(), str(ROOT / "tests/js/dev-server.mjs"), "--site", str(Path(d).resolve()), "--port", str(puerto)],
                            env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        for _ in range(100):
            try:
                socket.create_connection(("127.0.0.1", puerto), 0.2).close()
                break
            except OSError:
                time.sleep(0.1)
        yield f"http://localhost:{puerto}/"
    finally:
        proc.terminate()
        proc.wait(10)


@pytest.fixture
def base(request):
    with servidor(request, QA_PUBLICO="si") as url:
        yield url


@pytest.fixture
def persona(browser):  # noqa: F811
    """Cada persona es un navegador aparte. Al terminar, ninguna página puede haber tenido un error de JavaScript."""
    contextos, errores = [], []

    def _persona(base, usuario=None, tam=(1280, 800)):
        ctx = browser.new_context(viewport={"width": tam[0], "height": tam[1]}, locale="es-PE")
        contextos.append(ctx)
        ctx.add_init_script("window.ENSO_BACKEND = true; navigator.sendBeacon = () => true;"
                            "document.addEventListener('view:ready', () => { document.documentElement.dataset.lista = '1'; });")
        if usuario:
            r = ctx.request.post(f"{base}api/tablero/login", data={"username": usuario, "password": CLAVE}, headers={"Origin": base.rstrip("/")})
            assert r.ok, r.text()
        pg = ctx.new_page()
        pg.set_default_timeout(10000)
        pg.on("pageerror", lambda e: errores.append(str(e)))
        pg.pedidos = []
        pg.on("request", lambda r: pg.pedidos.append(r.url))
        return pg

    yield _persona
    for c in contextos:
        c.close()
    assert not errores, errores


def en_el_sitio(pg, base, busca="?pruebas=1"):
    pg.goto(f"{base}{busca}#/noticias?tab=peru")
    pg.wait_for_selector("#main h1", timeout=20000)


def abre_boton(pg):
    pg.locator("#rep-boton").click()
    expect(pg.get_by_role("button", name="Enviar el reporte")).to_be_visible()


def envia(pg, dice):
    pg.get_by_role("button", name="Enviar el reporte").click()
    expect(pg.locator("#rep-dice")).to_contain_text(dice)


def consola(pg, base):
    pg.goto(f"{base}admin/reportes.html")
    expect(pg.locator("#t-app")).to_be_visible()
    expect(pg.locator("#t-estado")).to_have_text("")


def abre_reporte(pg, titulo):
    pg.get_by_role("button", name=titulo).click()
    expect(pg.locator(".r-ficha h2")).to_have_text(titulo)


def al_pie(pg):
    pg.locator(".site-footer").scroll_into_view_if_needed()


def baja_al_pie(pg):
    """Baja cuando la vista terminó de cargar. Antes la página es corta: las noticias que llegan después la alargan, el pie
    sale de la pantalla y nadie vuelve a bajar. Pasó en el PR 529."""
    expect(pg.locator("html[data-lista]")).to_have_count(1, timeout=20000)
    al_pie(pg)


def test_si_las_noticias_llegan_tarde_el_enlace_sale_al_volver_al_pie(base, persona):
    """Quien baja antes de que lleguen las noticias ve alejarse el pie. El enlace no se pierde: sale al bajar otra vez."""
    v, tarde, llegan = persona(base), [], []
    v.route("**/feed.json*", lambda pedido: pedido.continue_() if llegan else tarde.append(pedido))
    en_el_sitio(v, base, busca="")
    expect(v.locator("#pub-info")).to_contain_text("Publicación")
    al_pie(v)
    expect(v.locator(".site-footer")).to_be_in_viewport()
    assert tarde and not v.locator("html[data-lista]").count(), "las noticias ya habían llegado: la prueba no mira nada"
    llegan.append(True)
    for pedido in tarde:
        pedido.continue_()
    expect(v.locator("html[data-lista]")).to_have_count(1, timeout=20000)
    expect(v.locator(".site-footer")).not_to_be_in_viewport()
    expect(v.locator("#rep-pie")).to_be_hidden()
    assert not [u for u in v.pedidos if "/api/qa/" in u]
    baja_al_pie(v)
    expect(v.get_by_role("button", name="Avísenos de un error en esta página")).to_be_visible()


def test_con_las_noticias_lentas_las_pruebas_esperan_antes_de_bajar(base, persona):
    v = persona(base)
    v.add_init_script("""(() => { const pide = window.fetch; window.fetch = async (u, o) => {
      if (String(u?.url || u).includes('/feed.json')) await new Promise((ok) => setTimeout(ok, 600));
      return pide(u, o); }; })();""")
    en_el_sitio(v, base, busca="")
    baja_al_pie(v)
    expect(v.get_by_role("button", name="Avísenos de un error en esta página")).to_be_visible()


def test_un_visitante_avisa_desde_el_pie_y_quien_supervisa_lo_lee_como_texto(base, persona):
    v = persona(base)
    en_el_sitio(v, base, busca="")
    assert v.locator("#rep-boton").count() == 0
    baja_al_pie(v)
    v.get_by_role("button", name="Avísenos de un error en esta página").click()
    expect(v.get_by_role("button", name="Enviar el reporte")).to_be_visible()
    # Del público, solo texto; y no hay botón de pruebas que quitar.
    assert v.locator("#rep-imagen").count() == 0
    assert v.locator("[data-haz=captura]").count() == 0
    expect(v.locator("[data-haz=apaga]")).to_be_hidden()
    expect(v.locator("#rep-privado")).to_contain_text("No escriba nombres")
    llena(v, MALO)
    v.locator("#rep-paso").fill(MALO)
    envia(v, "Gracias. Recibimos su reporte, número 1. Salió un correo")

    s = persona(base, "supervisa1")
    consola(s, base)
    expect(s.locator("#r-espera")).to_contain_text("espera 1 reporte")
    abre_reporte(s, MALO)
    expect(s.locator(".r-texto")).to_have_text(MALO)
    assert s.locator(".r-ficha img").count() == 0
    expect(s.locator(".r-ficha")).to_contain_text("Del público")
    expect(s.locator(".r-ficha")).to_contain_text("Noticias")


def test_lo_del_publico_no_lo_ve_quien_prueba_hasta_que_alguien_lo_acepta(base, persona):
    v = persona(base)
    en_el_sitio(v, base)
    abre_boton(v)
    llena(v, "Del público")
    envia(v, "Gracias")
    p, s = persona(base, "prueba1"), persona(base, "supervisa1")
    consola(p, base)
    expect(p.locator("#r-vista")).to_contain_text("Todavía no hay reportes")
    consola(s, base)
    abre_reporte(s, "Del público")
    s.get_by_role("button", name="Aceptar", exact=True).click()
    expect(s.locator("#t-estado")).to_have_text("Guardado.")
    consola(p, base)
    abre_reporte(p, "Del público")
    # Quien prueba lee; no clasifica ni descarga.
    assert p.locator(".r-ficha form").count() == 0
    expect(p.locator("#r-bajar")).to_be_hidden()


def test_quien_prueba_envia_con_su_captura_y_se_cierra_con_motivo(base, persona):
    p = persona(base, "prueba1")
    en_el_sitio(p, base)
    abre_boton(p)
    llena(p, "Con captura")
    p.locator("#rep-imagen").set_input_files({"name": "f.png", "mimeType": "image/png", "buffer": PNG})
    p.wait_for_selector(".rep-imgs img")
    envia(p, "Enviado. Es el reporte número 1.")
    expect(p.locator(".rep-lista summary")).to_contain_text("Enviado, N.º 1")
    assert p.locator("[data-envia]").count() == 0

    s = persona(base, "supervisa1")
    consola(s, base)
    abre_reporte(s, "Con captura")
    expect(s.locator(".r-caps img")).not_to_have_js_property("naturalWidth", 0)
    s.locator("summary", has_text="Cerrar").click()
    cierre = s.locator("details[open]")
    cierre.get_by_role("button", name="Cerrar").click()
    expect(s.locator(".r-ficha .gc-error")).not_to_have_text("")  # sin motivo no se cierra
    cierre.get_by_label("Motivo").select_option("no_se_hara")
    cierre.get_by_label("Por qué se cierra").fill("Es así en la fuente")
    cierre.get_by_role("button", name="Cerrar").click()
    expect(s.locator("#t-estado")).to_have_text("Guardado.")
    expect(s.locator(".r-hechos")).to_contain_text("Es así en la fuente")
    consola(p, base)
    abre_reporte(p, "Con captura")
    expect(p.locator(".r-ficha")).to_contain_text("Cerrado")


def test_si_el_envio_falla_no_se_pierde_y_reintentar_no_duplica(base, persona):
    p = persona(base, "prueba1")
    en_el_sitio(p, base)
    abre_boton(p)
    llena(p, "Con la red caída")

    def llega_y_no_contesta(route):  # el servidor lo guardó y la respuesta se perdió
        route.fetch()
        route.abort()

    p.route("**/api/qa/reportes", llega_y_no_contesta)
    envia(p, "Sin enviar: No hubo conexión")
    expect(p.locator(".rep-lista summary")).to_contain_text("Sin enviar")
    p.unroute("**/api/qa/reportes")
    p.reload()
    p.wait_for_selector("#rep-boton")
    abre_boton(p)
    p.locator("[data-parte=lista]").click()
    p.locator(".rep-lista summary").click()
    p.get_by_role("button", name="Enviar este reporte").click()
    expect(p.locator("#rep-dice")).to_contain_text("Enviado. Es el reporte número 1.")
    s = persona(base, "supervisa1")
    consola(s, base)
    expect(s.locator(".r-abre")).to_have_count(1)


def test_si_falla_la_imagen_se_dice_y_se_manda_solo_lo_que_falta(base, persona):
    p = persona(base, "prueba1")
    en_el_sitio(p, base)
    abre_boton(p)
    llena(p, "La imagen no llegó")
    p.locator("#rep-imagen").set_input_files({"name": "f.png", "mimeType": "image/png", "buffer": PNG})
    p.wait_for_selector(".rep-imgs img")
    p.route("**/imagenes/0", lambda r: r.abort())
    envia(p, "El texto llegó, con el número 1. Falta enviar una imagen")
    p.unroute("**/imagenes/0")
    p.pedidos.clear()
    p.locator(".rep-lista summary").click()
    p.get_by_role("button", name="Enviar lo que falta").click()
    expect(p.locator("#rep-dice")).to_contain_text("Enviado.")
    assert [u.split("/api/qa/")[1] for u in p.pedidos if "/api/qa/" in u] == ["reportes/1/imagenes/0"]


def test_si_la_sesion_vencio_no_sale_como_del_publico(base, persona):
    p = persona(base, "prueba1")
    en_el_sitio(p, base)
    abre_boton(p)
    llena(p, "Con la sesión vencida")
    p.context.clear_cookies()
    envia(p, "Sin enviar: Su sesión venció")
    s = persona(base, "supervisa1")
    consola(s, base)
    expect(s.locator("#r-vista")).to_contain_text("Todavía no hay reportes")


def test_sin_entrar_lo_dice_y_al_volver_de_entrar_se_puede_enviar_sin_recargar(request, persona):
    with servidor(request) as base:  # solo para quienes prueban: sin QA_PUBLICO
        p = persona(base)
        en_el_sitio(p, base)
        p.locator("#rep-boton").click()
        aviso = p.locator("#rep-entrar")
        expect(aviso).to_contain_text("entre con su cuenta")
        assert not _violations(p, _axe_source())
        llena(p, "Escrito antes de entrar")
        p.get_by_role("button", name="Guardar el reporte").click()
        expect(p.locator("#rep-dice")).to_contain_text("Guardado en este navegador")
        p.locator("[data-parte=escribe]").click()
        llena(p, "A medio escribir")
        with p.expect_popup() as otra:
            aviso.get_by_role("link").click()
        c = otra.value
        c.locator("#t-usuario").fill("prueba1")
        c.locator("#t-clave").fill(CLAVE)
        c.keyboard.press("Enter")
        expect(c.locator("#t-app")).to_be_visible()
        p.route("**/api/qa/estado", lambda r: r.abort(), times=1)
        p.evaluate("window.dispatchEvent(new Event('focus'))")  # al volver no hay conexión: no se sabe, y no se queda así
        expect(aviso).to_be_hidden()
        p.evaluate("window.dispatchEvent(new Event('focus'))")
        expect(p.get_by_role("button", name="Enviar el reporte")).to_be_visible()
        expect(aviso).to_be_hidden()
        assert p.locator("#rep-titulo").input_value() == "A medio escribir"
        p.locator("[data-parte=lista]").click()
        p.locator(".rep-lista summary").click()
        p.get_by_role("button", name="Enviar este reporte").click()
        expect(p.locator("#rep-dice")).to_contain_text("Es el reporte número 1")


def test_guardar_no_envia_aunque_el_servidor_conteste_mientras_se_guarda(base, persona):
    p = persona(base, "prueba1")
    en_el_sitio(p, base)
    espera = []
    p.route("**/api/qa/estado", lambda route: espera.append(route))  # todavía no se sabe si se puede enviar: el botón dice «Guardar»
    p.locator("#rep-boton").click()
    llena(p, "Solo para mí")
    p.evaluate(LENTO)
    p.get_by_role("button", name="Guardar el reporte").click()
    assert len(espera) == 1
    with p.expect_response("**/api/qa/estado"):
        espera[0].continue_()
    p.wait_for_timeout(200)
    p.evaluate("window.sigue = window.guardando === true")
    expect(p.locator("#rep-dice")).to_contain_text("Guardado en este navegador")
    assert not [u for u in p.pedidos if u.endswith("/api/qa/reportes")]
    p.locator(".rep-lista summary").click()
    p.get_by_role("button", name="Enviar este reporte").click()  # ahora sí lo pide
    expect(p.locator("#rep-dice")).to_contain_text("Enviado.")


LEE_LENTO = """() => {
  const lee = window.createImageBitmap;
  window.createImageBitmap = async (...x) => { await new Promise((r) => { window.suelta = r; }); if (window.rompe) throw new Error('no'); return lee(...x); };
}"""


def adjunta_y_envia_antes_de_que_cargue(p, base):
    en_el_sitio(p, base)
    abre_boton(p)
    llena(p, "Con imagen")
    p.evaluate(LEE_LENTO)
    p.locator("#rep-imagen").set_input_files({"name": "a.png", "mimeType": "image/png", "buffer": PNG})
    p.get_by_role("button", name="Enviar el reporte").click()
    p.wait_for_timeout(200)
    assert not [u for u in p.pedidos if u.endswith("/api/qa/reportes")]  # espera a la imagen


def test_la_imagen_que_aun_carga_va_en_su_reporte_y_no_en_el_siguiente(base, persona):
    p = persona(base, "prueba1")
    adjunta_y_envia_antes_de_que_cargue(p, base)
    p.evaluate("window.suelta()")
    expect(p.locator("#rep-dice")).to_contain_text("Enviado.")
    assert [u for u in p.pedidos if u.endswith("/imagenes/0")]
    p.locator(".rep-lista summary").click()
    expect(p.locator(".rep-lista img")).to_have_count(1)
    p.locator("[data-parte=escribe]").click()
    expect(p.locator("#rep-adj img")).to_have_count(0)


def test_si_la_imagen_no_se_puede_leer_no_sale_sin_ella(base, persona):
    p = persona(base, "prueba1")
    adjunta_y_envia_antes_de_que_cargue(p, base)
    p.evaluate("window.rompe = true; window.suelta()")
    expect(p.locator("#rep-imagen")).to_be_focused()
    assert p.locator("#rep-dice").inner_text() != ""
    assert p.locator("#rep-titulo").input_value() == "Con imagen"
    assert not [u for u in p.pedidos if u.endswith("/api/qa/reportes")]
    envia(p, "Enviado.")  # si lo pide otra vez, sale sin la imagen


def test_una_captura_que_se_borro_no_se_ofrece_otra_vez(base, persona):
    p = persona(base, "prueba1")
    en_el_sitio(p, base)
    abre_boton(p)
    llena(p, "Con imagen")
    p.locator("#rep-imagen").set_input_files({"name": "a.png", "mimeType": "image/png", "buffer": PNG})
    expect(p.locator("#rep-adj img")).to_have_count(1)
    p.route("**/imagenes/0", lambda r: r.fulfill(status=410, content_type="application/json", body='{"error":"se borró"}'))
    envia(p, "Una imagen no se recibió, porque ya se borró")
    p.locator(".rep-lista summary").click()
    assert p.get_by_role("button", name="Enviar lo que falta").count() == 0


def test_quien_leyo_sin_cuenta_no_envia_con_nombre_si_entro_en_otra_pestana(base, persona):
    p = persona(base)
    en_el_sitio(p, base, "")
    baja_al_pie(p)
    p.locator("#rep-pie button").click()
    expect(p.get_by_role("button", name="Enviar el reporte")).to_be_visible()
    llena(p, "Sin mi nombre")
    r = p.context.request.post(f"{base}api/tablero/login", data={"username": "prueba1", "password": CLAVE}, headers={"Origin": base.rstrip("/")})
    assert r.ok, r.text()
    envia(p, "No podemos responderle, porque no pedimos sus datos")
    s = persona(base, "supervisa1")
    consola(s, base)
    abre_reporte(s, "Sin mi nombre")
    assert "prueba1" not in s.locator("#r-vista").inner_text()


def test_lo_de_una_cuenta_no_aparece_en_la_siguiente(base, persona):
    p = persona(base, "prueba1")
    en_el_sitio(p, base)
    abre_boton(p)
    llena(p, "Con nota interna")
    envia(p, "número 1.")
    s = persona(base, "supervisa1")
    consola(s, base)
    s.locator("#r-q").fill("nota")
    s.keyboard.press("Enter")
    abre_reporte(s, "Con nota interna")
    s.get_by_label("Nota interna").fill("Dato reservado")
    tarde = []

    def espera(route):  # el servidor ya contestó, y la respuesta tarda en llegar
        tarde.append((route, route.fetch()))

    s.route("**/api/qa/reportes/1", espera)
    s.get_by_role("button", name="Guardar la nota").click()
    for _ in range(50):
        if tarde:
            break
        s.wait_for_timeout(100)
    assert "Dato reservado" in tarde[0][1].text()
    s.locator("#t-salir").click()
    expect(s.locator("#t-ingreso")).to_be_visible()
    assert s.locator("#r-vista").inner_text() == "" and s.locator("#r-q").input_value() == ""
    expect(s.locator("#t-motivo")).to_contain_text("Sesión cerrada")
    s.locator("#t-usuario").fill("prueba2")
    s.locator("#t-clave").fill(CLAVE)
    s.keyboard.press("Enter")
    expect(s.locator("#t-app")).to_be_visible()
    expect(s.locator("#t-estado")).to_have_text("")
    tarde[0][0].fulfill(response=tarde[0][1])
    s.wait_for_timeout(300)
    assert "Dato reservado" not in s.content()
    assert s.locator(".r-ficha").count() == 0


def test_el_publico_no_ve_el_enlace_si_no_se_recibe_ni_se_pregunta_antes_de_llegar_al_pie(request, persona):
    with servidor(request) as base:  # sin QA_PUBLICO
        v = persona(base)
        en_el_sitio(v, base, busca="")
        expect(v.locator("#pub-info")).to_contain_text("Publicación")
        v.wait_for_timeout(400)
        assert not [u for u in v.pedidos if "/api/qa/" in u or "reportar/" in u]
        with v.expect_response("**/api/qa/estado"):
            baja_al_pie(v)
        v.wait_for_timeout(200)
        expect(v.locator("#rep-pie")).to_be_hidden()
        assert not [u for u in v.pedidos if "ventana.js" in u]


def test_lo_guardado_con_la_version_anterior_sigue_ahi_y_se_puede_enviar(base, persona):
    p = persona(base, "prueba1")
    p.goto(f"{base}favicon.svg")
    p.goto(f"{base}admin/reportes.html")
    # La base del navegador como la dejó la etapa 2: versión 1, sin la tienda de envíos.
    p.evaluate("""() => new Promise((ok, mal) => {
      const r = indexedDB.open('enso-reportes', 1);
      r.onupgradeneeded = () => { r.result.createObjectStore('reportes', { keyPath: 'id' }); r.result.createObjectStore('borrador'); };
      r.onerror = () => mal(r.error);
      r.onsuccess = () => {
        const tx = r.result.transaction('reportes', 'readwrite');
        tx.objectStore('reportes').add({ id: '00000000-0000-4000-8000-000000000001', creado: '2026-12-30T04:00:00.000Z', categoria: 'texto', gravedad: 'detalle',
          titulo: 'De la etapa 2', paso: 'Falta una tilde', esperado: '', pasos: '', contexto: { vista: '' }, imagenes: [] });
        tx.oncomplete = () => { r.result.close(); ok(); };
      };
    })""")
    en_el_sitio(p, base)
    abre_boton(p)
    p.locator("[data-parte=lista]").click()
    p.locator(".rep-lista summary", has_text="De la etapa 2").click()
    p.get_by_role("button", name="Enviar este reporte").click()
    expect(p.locator("#rep-dice")).to_contain_text("Enviado. Es el reporte número 1.")


def test_dos_personas_a_la_vez_la_segunda_ve_lo_que_hizo_la_primera(base, persona):
    p = persona(base, "prueba1")
    en_el_sitio(p, base)
    abre_boton(p)
    llena(p, "Entre dos")
    envia(p, "Enviado")
    a, b = persona(base, "supervisa1"), persona(base, "supervisa1")
    for x in (a, b):
        consola(x, base)
        abre_reporte(x, "Entre dos")
    a.get_by_role("button", name="Aceptar", exact=True).click()
    expect(a.locator("#t-estado")).to_have_text("Guardado.")
    b.get_by_role("button", name="Aceptar", exact=True).click()
    expect(b.get_by_role("button", name="Poner en curso")).to_be_visible()
    expect(b.locator(".r-hechos li", has_text="Pasó a")).to_have_count(1)
    expect(b.locator("#t-estado")).not_to_have_text("Guardado.")


def test_anotar_buscar_descargar_y_borrar_lo_escrito(base, persona):
    p = persona(base, "prueba1")
    en_el_sitio(p, base)
    abre_boton(p)
    for i, t in enumerate(("=1+1", "Otro distinto")):
        if i:
            p.locator("[data-parte=escribe]").click()
        llena(p, t)
        envia(p, f"número {i + 1}.")
    s = persona(base, "supervisa1")
    consola(s, base)
    s.locator("#r-q").fill("distinto")
    s.keyboard.press("Enter")
    expect(s.locator(".r-abre")).to_have_count(1)
    s.locator("#r-q").fill("")
    s.keyboard.press("Enter")
    expect(s.locator(".r-abre")).to_have_count(2)
    with s.expect_download() as d:
        s.get_by_role("button", name="Descargar CSV").click()
    csv = Path(d.value.path()).read_text(encoding="utf-8")
    assert "Otro distinto" in csv
    assert not [c for c in csv.replace('"', ",").replace("\n", ",").split(",") if c.startswith("=")]  # una fórmula no llega viva a la hoja de cálculo
    abre_reporte(s, "=1+1")
    s.get_by_label("Nota interna").fill("Pedí más datos")
    s.get_by_role("button", name="Guardar la nota").click()
    expect(s.locator(".r-hechos")).to_contain_text("Pedí más datos")
    s.get_by_role("button", name="Borrar lo que escribió").click()
    expect(s.locator(".r-ficha")).to_contain_text("En la fuente es rojo")  # el primer toque solo avisa
    s.get_by_role("button", name="Toque otra vez").click()
    expect(s.locator("#t-estado")).to_have_text("Guardado.")
    expect(s.locator(".r-ficha")).not_to_contain_text("En la fuente es rojo")
    assert s.get_by_role("button", name="Borrar lo que escribió").count() == 0
    # La nota interna es de quien supervisa: quien reportó no la ve.
    consola(p, base)
    p.locator(".r-abre").last.click()
    p.wait_for_selector(".r-ficha")
    assert "Pedí más datos" not in p.locator("body").inner_text()


def acepta_y_pasa_a_probar(s, base, titulo):
    """Quien supervisa lo acepta y dice que el arreglo ya se ve, con la hora que propone la página."""
    consola(s, base)
    abre_reporte(s, titulo)
    s.get_by_role("button", name="Aceptar", exact=True).click()
    s.locator("summary", has_text="Pasar a").click()
    s.get_by_label("De qué es el arreglo").select_option("sitio")
    expect(s.locator("[name=hora]")).not_to_have_value("")
    s.get_by_role("button", name="Pasar a «Por probar»").click()
    expect(s.get_by_role("heading", name="Volver a probar")).to_be_visible()


def cierra_como_arreglado(s):
    s.locator("summary", has_text="Cerrar").click()
    s.get_by_label("Motivo").select_option("arreglado")
    s.locator("details[open]").get_by_role("button", name="Cerrar").click()


def test_de_reportar_a_cerrar_con_dos_cuentas(base, persona):
    p, s = persona(base, "prueba1"), persona(base, "supervisa1")
    en_el_sitio(p, base)
    abre_boton(p)
    llena(p, "De punta a punta")
    envia(p, "Enviado")
    acepta_y_pasa_a_probar(s, base, "De punta a punta")
    cierra_como_arreglado(s)
    expect(s.locator(".r-ficha .gc-error")).to_contain_text("nadie lo volvió a probar")

    consola(p, base)
    p.get_by_role("button", name="Me toca probar (1)").click()
    abre_reporte(p, "De punta a punta")
    p.get_by_label("Ya está arreglado").check()
    p.get_by_role("button", name="Guardar la prueba").click()
    expect(p.locator(".r-ficha .gc-error")).to_contain_text("Abra la pantalla con el botón")
    with p.context.expect_page() as otra:
        p.get_by_role("link", name="Abrir la pantalla del reporte").click()
    otra.value.wait_for_selector("#main h1", timeout=20000)
    assert "#/noticias?tab=peru" in otra.value.url
    expect(p.locator(".r-ficha [role=status]")).to_contain_text("Va a ver la publicación de")
    p.get_by_role("button", name="Guardar la prueba").click()
    expect(p.locator("#t-estado")).to_have_text("Guardado.")
    expect(p.locator(".r-hechos")).to_contain_text("Su prueba: Ya está arreglado.")
    expect(p.get_by_role("button", name="Me toca probar (0)")).to_be_visible()
    p.get_by_role("button", name="Volver a la lista").click()
    expect(p.locator("#r-vista")).to_contain_text("No hay nada que le toque probar")

    consola(s, base)
    abre_reporte(s, "De punta a punta")
    cierra_como_arreglado(s)
    expect(s.locator("#t-estado")).to_have_text("Guardado.")
    expect(s.locator(".r-ficha")).to_contain_text("Cerrado")


def test_la_pantalla_del_reporte_se_abre_en_su_lugar_si_lo_compartio(base, persona):
    p = persona(base)
    p.goto(f"{base}admin/reportes.html")
    casos = [("zona", {}, "200101"), ("memoria", {"nivel": "distrito"}, "200101"), ("noticias", {"tab": "peru"}, "20"), ("mapa", {}, "")]
    rutas = p.evaluate("async (l) => { const m = await import('./reportes-prueba.js'); return l.map(([vista, filtros, lugar]) => m.pantallaDe({ vista, filtros, lugar }).split('#')[1]); }", casos)
    assert rutas == ["/zona?area=200101", "/memoria?nivel=distrito&area=200101", "/noticias?tab=peru&dep=20", "/mapa"]
    p.goto(f"{base}#{rutas[0]}")
    expect(p.locator("#main")).to_contain_text("PIURA", ignore_case=True)
    assert p.url.endswith("#/zona?area=200101")


def test_probar_con_teclado_en_un_telefono_y_si_vio_algo_anterior_se_le_dice(base, persona):
    p, s = persona(base, "prueba1", tam=(320, 700)), persona(base, "supervisa1", tam=(320, 700))
    en_el_sitio(p, base)
    abre_boton(p)
    llena(p, "Visto antes")
    envia(p, "Enviado")
    acepta_y_pasa_a_probar(s, base, "Visto antes")
    consola(p, base)
    abre_reporte(p, "Visto antes")
    cabe = "document.documentElement.scrollWidth <= innerWidth"
    for x in (p, s):
        x.locator("details").evaluate_all("(l) => l.forEach((d) => { d.open = true; })")
        assert x.evaluate(cabe)
        assert not _violations(x, _axe_source())
    # El sitio que ve quien prueba todavía es una publicación anterior a la del arreglo.
    p.route("**/data/dashboard.json", lambda r: r.fulfill(json={"generatedAt": "2020-06-01T00:00:00+00:00"}))
    with p.context.expect_page():
        p.get_by_role("link", name="Abrir la pantalla del reporte").press("Enter")
    expect(p.locator(".r-ficha [role=status]")).to_contain_text("2020")
    p.get_by_label("Ya está arreglado").press("Space")
    p.get_by_role("button", name="Guardar la prueba").press("Enter")
    expect(p.locator("#t-estado")).to_contain_text("no cuenta para cerrar")
    expect(p.locator(".r-hechos")).to_contain_text("viendo algo anterior al arreglo")


def test_otra_cuenta_del_tablero_no_entra_y_se_le_dice(base, persona):
    x = persona(base, "salud1")
    x.goto(f"{base}admin/reportes.html")
    expect(x.locator("#t-estado")).to_contain_text("no incluye los reportes")
    expect(x.locator("#t-app")).to_be_hidden()


@pytest.mark.parametrize("ancho", [1280, 390, 320])
def test_la_consola_con_teclado_axe_y_sin_desborde(base, persona, ancho):
    p = persona(base, "prueba1")
    en_el_sitio(p, base)
    abre_boton(p)
    llena(p, "Una palabra " + "larguísima" * 9)
    assert not _violations(p, _axe_source())
    envia(p, "Enviado")
    s = persona(base, tam=(ancho, 800))
    s.goto(f"{base}admin/reportes.html")
    s.locator("#t-usuario").fill("supervisa1")
    s.locator("#t-clave").fill(CLAVE)
    s.keyboard.press("Enter")
    expect(s.locator("#r-titulo")).to_be_focused()
    cabe = "document.documentElement.scrollWidth <= innerWidth"
    assert s.evaluate(cabe)
    assert not _violations(s, _axe_source())
    s.locator(".r-abre").focus()
    s.keyboard.press("Enter")
    expect(s.locator(".r-ficha h2")).to_be_focused()
    s.locator(".r-ficha summary").evaluate_all("(l) => l.forEach((x) => { x.parentElement.open = true; })")
    assert s.evaluate(cabe)
    assert not _violations(s, _axe_source())
    s.get_by_role("button", name="Volver a la lista").focus()
    s.keyboard.press("Enter")
    expect(s.locator(".r-abre")).to_be_focused()
