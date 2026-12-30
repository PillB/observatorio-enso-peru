"""«Reportar un problema» (public/assets/js/reportar/, docs/qa-reportes.md): el modo de pruebas en un navegador de verdad.

Etapa 2: nada se envía. Se prueba que quien visita el sitio no baja nada de esto, que recargar no pierde lo escrito, qué dice el
archivo exportado, y el recorrido con teclado, en teléfono, con letra grande y con alto contraste.
"""
from __future__ import annotations

import json
import subprocess
from contextlib import contextmanager

import pytest
from conftest import ROOT
from test_accesibilidad_axe import _assert_axe, _axe_source, _violations
from test_browser import browser, engine, expect, site  # noqa: F401
from test_geo_console import _need_node

NOTICIAS = "#/noticias?tab=peru&dep=20&q=secreto"


@contextmanager
def visita(browser, base, ruta="", busca="?pruebas=1", tam=(1366, 768), mira=None, **kw):  # noqa: F811
    """Una visita. Al salir, la consola no puede tener errores: la política del sitio también se queja ahí."""
    ctx = browser.new_context(viewport={"width": tam[0], "height": tam[1]}, locale="es-PE", accept_downloads=True, **kw)
    pg = ctx.new_page()
    errores, pedidos = [], []
    pg.on("pageerror", lambda e: errores.append(str(e)))
    pg.on("console", lambda m: errores.append(m.text) if m.type == "error" else None)
    pg.on("request", lambda r: pedidos.append((r.method, r.url)))
    pg.pedidos = pedidos
    try:
        if mira:
            mira(pg)
        pg.goto(f"{base}{busca}{ruta}")
        pg.wait_for_selector("#main h1", timeout=20000)
        yield pg
        assert not errores, errores
    finally:
        ctx.close()


def abre(pg):
    pg.locator("#rep-boton").click()
    pg.wait_for_selector("#rep-dialogo[open]")


def llena(pg, titulo="El aviso dice naranja"):
    pg.locator("#rep-titulo").fill(titulo)
    pg.locator("#rep-paso").fill("En la fuente es rojo")
    pg.locator("#rep-categoria").select_option("dato")
    pg.locator("#rep-gravedad").select_option("dano")


def guarda(pg):
    pg.get_by_role("button", name="Guardar el reporte").click()
    pg.wait_for_selector(".rep-lista > li")


def exporta(pg):
    with pg.expect_download() as d:
        pg.locator("[data-haz=exporta]").click()
    with open(d.value.path(), encoding="utf-8") as f:
        crudo = f.read()
    return crudo, json.loads(crudo)


def test_las_reglas_con_node():
    r = subprocess.run([_need_node(), "--test", str(ROOT / "tests/js/reportar.test.mjs")], capture_output=True, text=True, timeout=60)
    assert r.returncode == 0, r.stdout + r.stderr


@pytest.mark.browser
def test_una_visita_normal_no_baja_nada_de_esto(site, browser):  # noqa: F811
    with visita(browser, site[0], busca="") as pg:
        expect(pg.locator("#pub-info")).to_contain_text("Publicación")
        pg.wait_for_timeout(500)
        assert pg.locator("#rep-boton").count() == 0
        assert not [u for _, u in pg.pedidos if "reportar" in u]


@pytest.mark.browser
def test_el_boton_se_recuerda_y_se_quita_y_la_ventana_se_baja_al_abrirla(site, browser):  # noqa: F811
    with visita(browser, site[0]) as pg:
        pg.wait_for_selector("#rep-boton")
        assert not [u for _, u in pg.pedidos if "ventana.js" in u]
        pg.goto(site[0])
        pg.wait_for_selector("#rep-boton")
        abre(pg)
        pg.get_by_role("button", name="Quitar el botón de este navegador").click()
        assert pg.locator("#rep-boton").count() == 0
        pg.reload()
        pg.wait_for_selector("#main h1")
        pg.wait_for_timeout(500)
        assert pg.locator("#rep-boton").count() == 0


@pytest.mark.browser
def test_quitar_el_boton_vale_aunque_la_direccion_lo_encendiera(site, browser):  # noqa: F811
    with visita(browser, site[0], NOTICIAS, busca="?sitio=A&pruebas=1") as pg:
        abre(pg)
        pg.get_by_role("button", name="Quitar el botón de este navegador").click()
        assert "pruebas" not in pg.url and f"/?sitio=A{NOTICIAS}" in pg.url
        pg.reload()
        pg.wait_for_selector("#main h1")
        pg.wait_for_timeout(500)
        assert pg.locator("#rep-boton").count() == 0


# El navegador tarda en guardar: la escritura que agrega el reporte espera a que la prueba la suelte.
LENTO = """() => {
  const add = IDBObjectStore.prototype.add;
  IDBObjectStore.prototype.add = function (r) {
    const t = this;
    const gira = () => { if (window.sigue) add.call(t, r); else t.count().onsuccess = gira; };
    window.guardando = true;
    gira();
  };
}"""


@pytest.mark.browser
def test_lo_que_se_escribe_mientras_guarda_no_vuelve_como_borrador(site, browser):  # noqa: F811
    with visita(browser, site[0]) as pg:
        abre(pg)
        llena(pg)
        pg.evaluate(LENTO)
        titulo = pg.locator("#rep-titulo")
        pg.get_by_role("button", name="Guardar el reporte").click()
        titulo.focus()
        pg.keyboard.type(" y algo más")
        pg.evaluate("window.sigue = window.guardando === true")
        pg.wait_for_selector(".rep-lista > li")
        pg.wait_for_timeout(200)
        pg.reload()
        abre(pg)
        assert pg.locator("#rep-titulo").input_value() == ""
        assert pg.locator("[data-parte=lista]").inner_text() == "Mis reportes (1)"


@pytest.mark.browser
def test_recargar_no_pierde_lo_escrito_ni_la_pantalla_de_ese_momento(site, browser):  # noqa: F811
    with visita(browser, site[0], NOTICIAS) as pg:
        abre(pg)
        llena(pg)
        pg.wait_for_timeout(200)
        pg.goto(f"{site[0]}#/costero")
        pg.reload()
        abre(pg)
        assert pg.locator("#rep-titulo").input_value() == "El aviso dice naranja"
        assert pg.locator("#rep-gravedad").input_value() == "dano"
        assert "Noticias" in pg.locator("#rep-ctx").inner_text()
        assert "Se recuperó" in pg.locator("#rep-dice").inner_text()


@pytest.mark.browser
def test_el_archivo_lleva_lo_mostrado_y_nada_mas(site, browser):  # noqa: F811
    with visita(browser, site[0], NOTICIAS) as pg:
        abre(pg)
        llena(pg)
        pg.locator("[data-con=ventana]").uncheck()
        guarda(pg)
        crudo, doc = exporta(pg)
        c = doc["reportes"][0]["contexto"]
        assert (c["vista"], c["filtros"], c["lugar"]) == ("noticias", {"tab": "peru", "vista": "resumen"}, "")  # la vista la escribe la página
        assert c["ventana"] == {"ancho": 0, "alto": 0}
        assert c["publicada"] == json.loads((site[1] / "data/dashboard.json").read_text(encoding="utf-8"))["generatedAt"]
        assert "secreto" not in crudo and "Mozilla" not in crudo
        assert not [x for x in pg.pedidos if x[0] != "GET"], "algo se envió"


# Cada dato del contexto y el rótulo con el que se muestra. Uno nuevo sin rótulo hace fallar la prueba.
ROTULOS = {"vista": "Pestaña", "filtros": "Filtros", "lugar": "Lugar elegido", "sitio": "Versión del sitio", "publicada": "Datos publicados",
           "codigo": "Versión del código", "equipo": "Navegador", "ventana": "Tamaño de la ventana", "elemento": "Elemento señalado"}


@pytest.mark.browser
def test_todo_lo_que_se_guarda_se_muestra(site, browser):  # noqa: F811
    with visita(browser, site[0], NOTICIAS) as pg:
        abre(pg)
        llena(pg)
        pg.locator("[data-lugar]").check()
        pg.locator("[data-haz=senala]").click()
        pg.locator("#theme-btn").click()
        pg.wait_for_selector("#rep-adj code")
        visto = pg.locator("#rep-form").inner_text()
        guarda(pg)
        c = exporta(pg)[1]["reportes"][0]["contexto"]
        assert set(c) == set(ROTULOS) and all(c.values()), c
        assert [r for r in ROTULOS.values() if r not in visto] == []
        for clave in ("sitio", "codigo", "equipo", "lugar", "elemento"):
            assert c[clave] in visto, clave


@pytest.mark.browser
def test_un_doble_clic_guarda_un_solo_reporte(site, browser):  # noqa: F811
    with visita(browser, site[0]) as pg:
        abre(pg)
        llena(pg)
        pg.get_by_role("button", name="Guardar el reporte").dblclick()
        pg.wait_for_selector(".rep-lista > li")
        pg.wait_for_timeout(300)
        pg.reload()
        abre(pg)
        assert pg.locator("[data-parte=lista]").inner_text() == "Mis reportes (1)"


@pytest.mark.browser
def test_el_borrador_recupera_tambien_su_imagen(site, browser):  # noqa: F811
    with visita(browser, site[0]) as pg:
        abre(pg)
        pg.locator("#rep-imagen").set_input_files({"name": "f.png", "mimeType": "image/png", "buffer": PNG})
        pg.wait_for_selector(".rep-imgs img")
        llena(pg)
        pg.wait_for_timeout(200)
        pg.reload()
        abre(pg)
        assert pg.locator(".rep-imgs img").count() == 1
        assert pg.locator("#rep-titulo").input_value() == "El aviso dice naranja"


@pytest.mark.browser
def test_el_lugar_entra_solo_si_se_marca(site, browser):  # noqa: F811
    with visita(browser, site[0], NOTICIAS) as pg:
        for titulo in ("Sin lugar", "Con lugar"):
            abre(pg)
            llena(pg, titulo)
            pg.locator("[data-lugar]").set_checked(titulo == "Con lugar")
            guarda(pg)
            pg.locator("[data-haz=cierra]").click()
        abre(pg)
        pg.locator("[data-parte=lista]").click()
        assert {r["titulo"]: r["contexto"]["lugar"] for r in exporta(pg)[1]["reportes"]} == {"Sin lugar": "", "Con lugar": "20"}


@pytest.mark.browser
def test_en_los_tres_motores_se_guarda_con_imagen_y_sobrevive_a_recargar(site, engine):  # noqa: F811
    with visita(engine[1], site[0]) as pg:
        abre(pg)
        llena(pg)
        pg.locator("[data-haz=senala]").click()
        pg.locator("#theme-btn").click()
        pg.wait_for_selector("#rep-adj code")
        pg.locator("#rep-imagen").set_input_files({"name": "f.png", "mimeType": "image/png", "buffer": PNG})
        pg.wait_for_selector(".rep-imgs img")
        guarda(pg)
        pg.reload()
        abre(pg)
        pg.locator("[data-parte=lista]").click()
        r = exporta(pg)[1]["reportes"][0]
        assert (r["contexto"]["elemento"], len(r["imagenes"])) == ("#theme-btn", 1)


@pytest.mark.browser
def test_importar_en_otro_navegador_no_ejecuta_ni_pisa(site, browser, tmp_path):  # noqa: F811
    with visita(browser, site[0]) as pg:
        abre(pg)
        llena(pg, "<img src=x onerror=window.mal=1>")
        guarda(pg)
        _, doc = exporta(pg)
    distinto = {**doc["reportes"][0], "titulo": "Otro con el mismo número"}
    archivo = tmp_path / "r.json"
    archivo.write_text(json.dumps({**doc, "reportes": [*doc["reportes"], distinto, {"id": "malo"}]}), encoding="utf-8")
    with visita(browser, site[0]) as pg:
        abre(pg)
        pg.locator("[data-parte=lista]").click()
        pg.locator("#rep-importa").set_input_files(str(archivo))
        pg.wait_for_selector("text=Se agregaron 2. Ya estaban: 0. No se pudieron leer: 1.")
        pg.locator("#rep-importa").set_input_files(str(archivo))
        pg.wait_for_selector("text=Se agregaron 0. Ya estaban: 2. No se pudieron leer: 1.")
        assert sorted(pg.locator(".rep-lista summary strong").all_inner_texts()) == ["<img src=x onerror=window.mal=1>", "Otro con el mismo número"]
        assert pg.evaluate("window.mal") is None
        pg.reload()
        abre(pg)
        assert pg.locator("[data-parte=lista]").inner_text() == "Mis reportes (2)"


# 1x1 píxel, PNG: el formato que no se guarda; tiene que salir JPEG.
PNG = bytes.fromhex("89504e470d0a1a0a0000000d49484452000000010000000108060000001f15c4890000000d49444154789c6360606060000000050001a5f645400000000049454e44ae426082")


@pytest.mark.browser
def test_una_imagen_se_redibuja_y_lo_que_no_es_imagen_se_rechaza(site, browser):  # noqa: F811
    with visita(browser, site[0]) as pg:
        abre(pg)
        llena(pg)
        pg.locator("#rep-imagen").set_input_files({"name": "foto.png", "mimeType": "image/png", "buffer": b"<script>alert(1)</script>"})
        pg.wait_for_selector("text=no es una imagen que se pueda abrir")
        pg.locator("#rep-imagen").set_input_files({"name": "foto.png", "mimeType": "image/png", "buffer": PNG})
        pg.wait_for_selector(".rep-imgs img")
        assert pg.locator(".rep-imgs img").evaluate("async (i) => { await i.decode(); return i.naturalWidth; }") == 1
        assert pg.locator("#rep-titulo").input_value() == "El aviso dice naranja"
        guarda(pg)
        assert exporta(pg)[1]["reportes"][0]["imagenes"][0].startswith("data:image/jpeg;base64,/9j/")


@pytest.mark.browser
def test_una_captura_no_sale_con_la_ventana_encima_y_cancelar_no_pierde_nada(site, browser):  # noqa: F811
    """Sin pantalla que compartir, se pone en su lugar un lienzo: se comprueba lo nuestro, no el cuadro del navegador."""
    falso = """navigator.mediaDevices.getDisplayMedia = async () => {
      window.abierta = Boolean(document.querySelector('dialog[open]'));
      if (window.cancela) throw new DOMException('no', 'NotAllowedError');
      const c = document.createElement('canvas'); c.width = 3000; c.height = 1500;
      const g = c.getContext('2d'); setInterval(() => { g.fillStyle = '#c00'; g.fillRect(0, 0, 3000, 1500); }, 50);
      window.flujo = c.captureStream(20); return window.flujo; };"""
    with visita(browser, site[0], mira=lambda p: p.add_init_script(falso)) as pg:
        abre(pg)
        llena(pg)
        pg.evaluate("window.cancela = true")
        pg.locator("[data-haz=captura]").click()
        pg.wait_for_selector("text=No se capturó nada.")
        pg.evaluate("window.cancela = false")
        pg.locator("[data-haz=captura]").click()
        pg.wait_for_selector(".rep-imgs img")
        assert pg.evaluate("window.abierta") is False
        assert pg.evaluate("window.flujo.getTracks().every((t) => t.readyState === 'ended')")
        assert pg.locator(".rep-imgs img").evaluate("async (i) => { await i.decode(); return [i.naturalWidth, i.naturalHeight]; }") == [1600, 800]
        assert pg.locator("#rep-paso").input_value() == "En la fuente es rojo"


@pytest.mark.browser
def test_senalar_con_el_puntero_no_toca_la_pagina(site, browser):  # noqa: F811
    with visita(browser, site[0]) as pg:
        abre(pg)
        llena(pg)
        pg.locator("[data-haz=senala]").click()
        pg.wait_for_selector(".rep-barra")
        tema = pg.evaluate("document.documentElement.dataset.theme || ''")
        pg.locator("#theme-btn").click()
        pg.wait_for_selector("#rep-dialogo[open]")
        assert "#theme-btn" in pg.locator("#rep-adj code").inner_text()
        assert pg.evaluate("document.documentElement.dataset.theme || ''") == tema
        assert pg.locator(".rep-barra, .rep-marco").count() == 0
        assert pg.locator("#rep-titulo").input_value() == "El aviso dice naranja"


@pytest.mark.browser
def test_todo_el_recorrido_con_teclado(site, browser):  # noqa: F811
    with visita(browser, site[0]) as pg:
        pg.wait_for_selector("#rep-boton")
        pg.keyboard.press("Control+Alt+q")
        pg.wait_for_selector("#rep-dialogo[open]")
        pg.locator("#rep-titulo").focus()
        pg.keyboard.type("Con teclado")
        pg.keyboard.press("Tab")
        pg.keyboard.type("Pasó algo")
        pg.keyboard.press("Tab")
        pg.keyboard.type("Mapa")
        pg.keyboard.press("Enter")  # sin gravedad: no guarda, y lleva a lo que falta
        pg.get_by_role("button", name="Guardar el reporte").press("Enter")
        assert pg.evaluate("document.activeElement.id") == "rep-gravedad"
        assert pg.locator("#rep-gravedad-falta").inner_text() == "Elija qué tan grave es."
        pg.keyboard.type("Detalle")
        pg.locator("[data-haz=senala]").press("Enter")
        pg.wait_for_selector(".rep-barra")
        for _ in range(3):
            pg.keyboard.press("Tab")
        assert pg.locator(".rep-cual").inner_text()
        pg.keyboard.press("Escape")
        pg.wait_for_selector("#rep-dialogo[open]")
        assert pg.evaluate("document.activeElement.dataset.haz") == "senala"
        assert pg.locator("#rep-adj code").count() == 0
        pg.keyboard.press("Enter")
        pg.wait_for_selector(".rep-barra")
        pg.keyboard.press("Tab")
        pg.keyboard.press("Enter")
        pg.wait_for_selector("#rep-adj code")
        pg.get_by_role("button", name="Guardar el reporte").press("Enter")
        pg.wait_for_selector(".rep-lista > li")
        assert pg.evaluate("document.activeElement.id") == "rep-dice"
        pg.keyboard.press("Escape")
        pg.wait_for_selector("#rep-dialogo", state="detached")
        assert pg.evaluate("document.activeElement.id") == "rep-boton"


@pytest.mark.browser
def test_si_el_navegador_no_guarda_lo_avisa_antes_y_deja_exportar(site, browser):  # noqa: F811
    with visita(browser, site[0], mira=lambda p: p.add_init_script("IDBFactory.prototype.open = () => { throw new DOMException('no', 'SecurityError'); };")) as pg:
        abre(pg)
        assert pg.locator("#rep-sin-guardar").is_visible()
        llena(pg)
        pg.locator("[data-haz=cierra]").click()
        abre(pg)
        assert pg.locator("#rep-titulo").input_value() == "El aviso dice naranja"
        guarda(pg)
        assert exporta(pg)[1]["reportes"][0]["titulo"] == "El aviso dice naranja"


@pytest.mark.browser
def test_si_no_se_pudo_guardar_lo_escrito_sigue(site, browser):  # noqa: F811
    falla = "const a = IDBObjectStore.prototype.add; IDBObjectStore.prototype.add = function (...x) { if (window.lleno) throw new DOMException('lleno', 'QuotaExceededError'); return a.apply(this, x); };"
    with visita(browser, site[0], mira=lambda p: p.add_init_script(falla)) as pg:
        abre(pg)
        llena(pg)
        pg.evaluate("window.lleno = true")
        pg.get_by_role("button", name="Guardar el reporte").click()
        pg.wait_for_selector("text=No se pudo guardar en este navegador.")
        assert pg.locator("#rep-titulo").input_value() == "El aviso dice naranja"
        # Pasó a «Mis reportes» antes de que fallara: vuelve a lo escrito y lo dice.
        pg.evaluate("document.querySelector('#rep-dice').textContent = ''; document.querySelector('#rep-form [type=submit]').click(); document.querySelector('[data-parte=lista]').click()")
        pg.wait_for_selector("text=No se pudo guardar en este navegador.")
        assert pg.locator("#rep-titulo").input_value() == "El aviso dice naranja"
        pg.evaluate("window.lleno = false")
        guarda(pg)


CASOS = {"computadora": ((1366, 768), {}, ""), "telefono": ((390, 844), {"has_touch": True, "is_mobile": True}, ""),
         "telefono-chico-letra-grande": ((320, 640), {"has_touch": True, "is_mobile": True}, "html { font-size: 200% !important; }"),
         "oscuro": ((390, 844), {"color_scheme": "dark"}, ""), "alto-contraste": ((1366, 768), {"forced_colors": "active"}, "")}


@pytest.mark.browser
@pytest.mark.parametrize("caso", CASOS)
def test_se_ve_entera_y_cumple_wcag(site, browser, caso):  # noqa: F811
    tam, kw, css = CASOS[caso]
    with visita(browser, site[0], tam=tam, **kw) as pg:
        if css:
            pg.evaluate("(css) => { const s = document.createElement('style'); s.textContent = css; document.head.append(s); }", css)
        abre(pg)
        llena(pg, "Un título bastante largo que tiene que partirse en varios renglones")
        axe = _axe_source()
        for parte in ("escribe", "lista"):
            if parte == "lista":
                pg.locator("#rep-imagen").set_input_files({"name": "f.png", "mimeType": "image/png", "buffer": PNG})
                pg.wait_for_selector(".rep-imgs img")
                guarda(pg)
                pg.locator(".rep-lista summary").click()
            sobra = pg.evaluate("(() => { const d = document.querySelector('#rep-dialogo'); return [d.scrollWidth - d.clientWidth, "
                                "[...d.querySelectorAll('button, input, select, textarea, p, code')].filter((e) => e.getBoundingClientRect().right > d.getBoundingClientRect().right + 1).map((e) => e.outerHTML.slice(0, 80))]; })()")
            assert sobra == [0, []], f"{caso}/{parte}: {sobra}"
            _assert_axe(pg, f"reportar-{caso}-{parte}", _violations(pg, axe))


@pytest.mark.browser
@pytest.mark.parametrize("busca, cuenta", [("", True), ("?pruebas=1", False)])
def test_en_modo_de_pruebas_la_visita_no_se_cuenta(site, browser, busca, cuenta):  # noqa: F811
    with visita(browser, site[0], busca=busca, mira=lambda p: p.add_init_script("window.ENSO_BACKEND = true; navigator.sendBeacon = () => true;")) as pg:
        assert pg.evaluate("import('/assets/js/ab.js').then((m) => m.canSend())") is cuenta
