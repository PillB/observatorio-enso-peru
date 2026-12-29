"""Mi zona y la tarjeta «Su lugar», como las usa un vecino con un teléfono y lluvia fuerte.

Cada prueba mira lo que se ve: dónde queda la respuesta en la pantalla, qué dice y cuándo llega. Las reglas de fondo
(si un aviso llega a un lugar, hasta cuándo, cómo se busca un nombre) están en js/aviso-lugar.test.mjs, js/lugares.test.mjs
y js/zona.test.mjs."""

import csv
import json
import re
import time
from datetime import datetime, timedelta

import pytest

from test_browser import browser, expect, go, site  # noqa: F401 — fixtures

pytestmark = pytest.mark.browser

TELEFONO, CHICO, COMPUTADORA = (390, 844), (320, 640), (1366, 768)
HISTORIA = re.compile(r"assets/historico/eventos\.json")
CATACAOS = {"latitude": -5.2667, "longitude": -80.6833}
LARGO = 300  # lo que un lector de pantalla puede anunciar tras un toque sin hacerse eterno


def _ahora(root) -> datetime:
    """Una hora después de la lectura: con el reloj de verdad, los avisos de la publicación pueden haber vencido."""
    feed = json.loads((root / "data" / "feed.json").read_text(encoding="utf-8"))
    return datetime.fromisoformat(feed["generatedAt"].replace("Z", "+00:00")) + timedelta(hours=1)


@pytest.fixture
def abre(site, browser):  # noqa: F811
    base, root = site
    abiertos = []

    def _abre(vp=TELEFONO, hora=None, guardado=None, geo=None):
        ctx = browser.new_context(viewport={"width": vp[0], "height": vp[1]}, locale="es-PE", geolocation=geo,
                                  permissions=["geolocation"] if geo else [], has_touch=vp[0] < 900)
        for k, v in {"enso-vista-memoria": '{"v": "resumen", "chosen": true, "at": "2000-01-01"}', **(guardado or {})}.items():
            ctx.add_init_script(f"localStorage.setItem({json.dumps(k)}, {json.dumps(v)})")
        p = ctx.new_page()
        p.errores = []
        p.on("pageerror", lambda e: p.errores.append(str(e)))
        p.clock.install(time=hora or _ahora(root))
        p.base = base
        abiertos.append(ctx)
        return p

    yield _abre
    for ctx in abiertos:
        ctx.close()


def _zona(p, area=""):
    p.goto(f"{p.base}#/zona{f'?area={area}' if area else ''}")
    expect(p.locator("#zn-list option")).not_to_have_count(0, timeout=20000)  # llegaron los nombres
    if area:
        expect(p.locator("#zn-hoy")).to_be_visible(timeout=20000)
        expect(p.locator("#zn-avisos-leyendo")).to_have_count(0, timeout=20000)


def _busca(p, texto, sel="#zn-q"):
    p.fill(sel, texto)
    p.press(sel, "Enter")


def _a_la_vista(p, sel) -> list:
    """Si el elemento está entero entre la cabecera fija y el borde de abajo. Devuelve [bien, arriba, abajo, alto]."""
    return p.locator(sel).first.evaluate(
        """el => { const r = el.getBoundingClientRect(), h = document.querySelector('.site-header').getBoundingClientRect().bottom;
        return [r.height > 0 && r.top >= h - 1 && r.bottom <= innerHeight + 1, Math.round(r.top), Math.round(r.bottom), innerHeight]; }""")


def _espera_a_la_vista(p, sel, que):
    fin = time.monotonic() + 8
    while not (visto := _a_la_vista(p, sel))[0]:
        assert time.monotonic() < fin, f"{que}: {sel} no está a la vista {visto}"
        p.wait_for_timeout(100)


# --- la respuesta se ve ---------------------------------------------------------------------------------------------

@pytest.mark.parametrize("vp", [TELEFONO, CHICO])
def test_tras_cada_control_la_respuesta_queda_a_la_vista(abre, vp):
    """Cada forma de elegir o preguntar, en un teléfono, con y sin un lugar abierto: lo que responde se ve sin bajar. Las
    opciones de «¿Cuál de estos?» salían en y = 975 de una pantalla de 844, y tras elegir la página no se movía."""
    p = abre(vp, geo=CATACAOS)
    for area in ("", "200104"):
        def otra(area=area):
            p.goto(f"{p.base}robots.txt")  # sale del sitio: lo que sigue es una visita nueva
            _zona(p, area)

        for texto, donde in (("castilla", "#zn-ops li:nth-child(2) a"), ("xyzxyz", "#zn-msg"), ("Castila", "#zn-ops a"), ("", "#zn-msg"),
                             ("catacaos", "#zn-lugar"), ("Chosica", "#zn-nota")):
            otra()
            _busca(p, texto)
            _espera_a_la_vista(p, donde, f"«{texto}» con {area or 'nada'} abierto")
        otra()
        p.click("#zn-geo")
        expect(p.locator("#zn-near a")).to_have_count(3, timeout=20000)
        _espera_a_la_vista(p, "#zn-near a", "la ubicación")
        # Con los límites de los distritos dice que se midió contra ellos, no contra el punto central.
        expect(p.locator("#zn-near")).to_contain_text("Cerca de un límite no se puede asegurar de qué lado está usted")
        expect(p.locator("#zn-near a").first).to_contain_text("su ubicación cae aquí")
        p.locator("#zn-near a").first.click()
        _espera_a_la_vista(p, "#zn-lugar", "un distrito cercano")
        otra()
        _busca(p, "castilla")
        p.locator("#zn-ops a").last.click()
        _espera_a_la_vista(p, "#zn-lugar", "una opción")
    p.goto(f"{p.base}robots.txt")
    _zona(p)
    p.click("#zn-last")
    _espera_a_la_vista(p, "#zn-lugar", "«Volver a»")
    assert not p.errores, p.errores


@pytest.mark.parametrize("vp", [TELEFONO, COMPUTADORA])
def test_con_la_letra_al_doble_la_respuesta_no_queda_bajo_la_cabecera(abre, vp):
    """La cabecera fija pasa de una o dos filas a tres (202 px en un teléfono): con un margen fijo, tapaba el nombre."""
    p = abre(vp)
    p.add_init_script("""new MutationObserver((_, o) => { document.documentElement.style.fontSize = '200%'; o.disconnect(); })
        .observe(document, { childList: true })""")  # desde el principio, como la deja quien la cambió en su navegador
    _zona(p)
    letra = p.locator("#zn-form").evaluate("e => parseFloat(getComputedStyle(e).fontSize)")
    assert letra == 32, f"la letra de la página no creció: {letra} px"
    _busca(p, "castilla")
    _espera_a_la_vista(p, "#zn-ops a", "la primera opción")
    p.locator("#zn-ops a").last.click()
    _espera_a_la_vista(p, "#zn-lugar", "el nombre")
    assert p.evaluate("document.documentElement.scrollWidth - innerWidth") <= 1


@pytest.mark.parametrize("vp", [TELEFONO, CHICO])
def test_al_elegir_un_lugar_lo_primero_que_se_ve_es_lo_de_hoy(abre, vp):
    """«Hoy» empezaba en y = 1 589, después de cuatro tarjetas de historia. Se mira la primera pantalla, no el orden del código."""
    p = abre(vp)
    _zona(p)
    _busca(p, "catacaos")
    _espera_a_la_vista(p, "#zn-lugar", "el nombre")
    _espera_a_la_vista(p, "#zn-hoy", "Hoy")
    expect(p.locator("#zn-lugar")).to_be_focused()
    orden = p.locator("#zn-hoy, #zn-rie, #zn-antes, #zn-est").evaluate_all("l => l.map(e => [e.id, e.getBoundingClientRect().top])")
    assert [i for i, _ in sorted(orden, key=lambda x: x[1])] == ["zn-hoy", "zn-rie", "zn-antes", "zn-est"]


# --- el nombre del lugar --------------------------------------------------------------------------------------------

def test_el_informe_siempre_lleva_el_nombre_de_su_lugar(abre):
    """Con Castilla abierta, buscar algo que no existe dejaba el informe de Castilla, sin su nombre, bajo el texto nuevo."""
    p = abre()
    _zona(p, "200104")

    def nombra(lugar):
        assert lugar in p.locator("#zn-lugar").inner_text() and lugar in p.locator("#zn-hoy").inner_text(), p.locator("#zn-root h2").all_inner_texts()

    nombra("Castilla")
    for texto in ("xyzxyz", "santa rosa", "Castila", ""):
        _busca(p, texto)
        expect(p.locator("#zn-msg")).to_contain_text("Abajo sigue lo de Castilla, Piura, Piura.")
        nombra("Castilla")
    _busca(p, "Chosica")
    expect(p.locator("#zn-lugar")).to_contain_text("Lurigancho")
    nombra("Lurigancho")
    expect(p.locator("#zn-nota")).to_have_text("«Chosica» está en el distrito de Lurigancho.")
    p.go_back()
    expect(p.locator("#zn-lugar")).to_contain_text("Castilla", timeout=20000)
    nombra("Castilla")


def test_volver_a_elegir_el_lugar_abierto_deja_la_pagina_en_orden(abre):
    """Tocar «Castilla · Piura, Piura» con Castilla abierta no hacía nada: el mensaje y «castilla» seguían ahí."""
    p = abre()
    _zona(p, "200104")
    _busca(p, "castilla")
    p.locator("#zn-ops a", has_text="Piura").click()
    expect(p.locator("#zn-ops a")).to_have_count(0)
    expect(p.locator("#zn-q")).to_have_value("Castilla · Piura, Piura")
    expect(p.locator("#zn-msg")).to_contain_text("Castilla, Piura, Piura · distrito.")
    expect(p.locator("#zn-msg")).not_to_contain_text("Cuál es")


def test_las_opciones_se_tocan_con_un_dedo(abre):
    p = abre()
    _zona(p, "200104")
    _busca(p, "la union")
    cajas = p.locator("#zn-ops a").evaluate_all("l => l.map(e => { const r = e.getBoundingClientRect(); return [r.top, r.bottom, r.height]; })")
    assert len(cajas) >= 4 and all(alto >= 44 for *_, alto in cajas), cajas
    assert all(b[0] >= a[1] for a, b in zip(cajas, cajas[1:])), "una opción por línea"


# --- lo que tarda o no llega ----------------------------------------------------------------------------------------

def _elige_lambayeque(p):
    """Con el teclado, como una persona: ``select_option`` avisa desde un guion, y la página no lo cuenta como un toque."""
    p.focus("#zn-dep")
    p.keyboard.type("Lambayeque")
    p.keyboard.press("Tab")
    assert p.input_value("#zn-dep") == "14"


@pytest.mark.parametrize("modo", ["corta", "cuelga"])
def test_los_avisos_y_las_listas_no_esperan_a_la_historia(abre, modo):
    """El catálogo pesa 6,9 MB. Si no llegaba, no había avisos ni departamentos que elegir, y nada lo decía."""
    p = abre()
    p.route(HISTORIA, lambda r: r.abort() if modo == "corta" else None)
    _zona(p, "200104")
    expect(p.locator("#zn-nivel")).to_be_visible()
    expect(p.locator("#zn-rie-src")).to_be_visible(timeout=20000)
    if modo == "corta":
        expect(p.locator("#zn-historia-no")).to_contain_text("No llegó la historia de desastres", timeout=20000)
        expect(p.locator("#data-retry")).to_be_visible()  # la página manda a tocar «Reintentar»: tiene que estar
        p.unroute(HISTORIA)
        p.click("#data-retry")
        expect(p.locator("#zn-historia-no")).to_have_count(0, timeout=20000)
    else:
        expect(p.locator("#zn-historia-leyendo")).to_be_visible()
    _elige_lambayeque(p)
    expect(p.locator("#zn-lugar")).to_contain_text("Lambayeque", timeout=20000)
    _busca(p, "piura")
    expect(p.locator("#zn-lugar")).to_contain_text("Piura")
    expect(p.locator("#zn-nivel")).to_be_visible()
    ocultos = p.locator("[hidden]").evaluate_all("l => l.filter(e => e.getClientRects().length).map(e => e.id || e.className)")
    assert not ocultos, f"con el atributo hidden y a la vista: {ocultos}"


def test_lo_que_se_elige_mientras_llegan_los_nombres_no_se_pierde(abre):
    """La lista espera un momento antes de abrir el lugar. Si en ese momento llegaban los nombres, volvía al lugar de antes y
    la elección se perdía sin decirlo."""
    p, espera = abre(), []
    p.route("**/assets/historico/resumen.json", espera.append)
    p.goto(f"{p.base}#/zona?area=200104")
    expect(p.locator("#zn-dep")).to_be_enabled(timeout=20000)
    p.evaluate("""() => { const d = document.querySelector('#zn-dep'); d.value = '14'; d.dispatchEvent(new Event('change', { bubbles: true })); }""")
    for r in espera:
        r.continue_()
    expect(p.locator("#zn-lugar")).to_contain_text("Lambayeque", timeout=20000)
    assert p.input_value("#zn-dep") == "14" and p.evaluate("location.hash") == "#/zona?area=14"


@pytest.mark.parametrize("cuando", ["antes de abrir el lugar", "con el lugar ya abierto"])
def test_lo_que_se_elige_tras_reintentar_no_vuelve_al_lugar_de_antes(abre, cuando):
    """«Reintentar» repone al final lo que había en los campos. Pisaba lo que la persona eligió mientras tanto. La lista espera
    400 ms antes de abrir el lugar, y en cada mitad se perdía algo distinto: la elección, o el nombre en el buscador."""
    p, espera = abre(), []
    p.add_init_script("document.addEventListener('view:ready', () => { const d = document.documentElement.dataset; d.listas = Number(d.listas || 0) + 1; })")
    p.route(HISTORIA, lambda r: r.abort())
    _zona(p, "200104")
    expect(p.locator("#data-retry")).to_be_visible(timeout=20000)
    p.locator("html[data-listas='1']").wait_for(timeout=20000)
    p.unroute(HISTORIA)
    p.route(HISTORIA, espera.append)
    p.click("#data-retry")
    _elige_lambayeque(p)
    if cuando == "con el lugar ya abierto":
        expect(p.locator("#zn-lugar")).to_contain_text("Lambayeque", timeout=20000)
    while not espera:
        p.wait_for_timeout(20)
    espera.pop().continue_()
    p.locator("html[data-listas='2']").wait_for(timeout=20000)
    p.wait_for_timeout(600)  # lo que se reponía abría el lugar de antes 400 ms después
    expect(p.locator("#zn-lugar")).to_contain_text("Lambayeque")
    assert p.input_value("#zn-dep") == "14" and "Lambayeque" in p.input_value("#zn-q")


@pytest.mark.parametrize("busca", ["piura", "chiclayo"])
def test_lo_que_se_busca_tras_reintentar_no_vuelve_al_lugar_de_antes(abre, busca):
    """El buscador abría el lugar nuevo, y al terminar de cargar volvían la provincia y el distrito de antes en las listas. Eso avisaba
    «change», y 400 ms después las listas reabrían lo suyo encima de lo que la persona buscó."""
    p, espera = abre(), []
    p.add_init_script("document.addEventListener('view:ready', () => { const d = document.documentElement.dataset; d.listas = Number(d.listas || 0) + 1; })")
    p.route(HISTORIA, lambda r: r.abort())
    _zona(p, "200104")
    expect(p.locator("#data-retry")).to_be_visible(timeout=20000)
    p.locator("html[data-listas='1']").wait_for(timeout=20000)
    p.unroute(HISTORIA)
    p.route(HISTORIA, espera.append)
    p.click("#data-retry")
    while not espera:
        p.wait_for_timeout(20)
    _busca(p, busca)
    expect(p.locator("#zn-lugar")).not_to_contain_text("Castilla", timeout=20000)
    elegido, direccion = p.inner_text("#zn-lugar"), p.evaluate("location.hash")
    for r in espera:
        r.continue_()
    p.locator("html[data-listas='2']").wait_for(timeout=20000)
    p.wait_for_timeout(600)
    assert [p.inner_text("#zn-lugar"), p.evaluate("location.hash")] == [elegido, direccion]


def test_sin_el_detalle_por_manzana_se_dice_y_se_puede_reintentar(abre):
    p = abre()
    manzanas = "**/assets/capas/manzanas-riesgo.json"
    p.route(manzanas, lambda r: r.abort())
    _zona(p, "200104")
    expect(p.locator("#zn-mz-none")).to_contain_text("No llegó el detalle por manzana", timeout=20000)
    p.unroute(manzanas)
    p.click("#data-retry")
    expect(p.locator("#zn-mz")).to_be_visible(timeout=20000)


def test_un_navegador_sin_ubicacion_no_ofrece_un_boton_que_no_hace_nada(abre):
    p = abre()
    p.add_init_script("Object.defineProperty(navigator, 'geolocation', { value: undefined })")
    _zona(p, "20")
    expect(p.locator("#zn-geo")).to_be_hidden()
    p.select_option("#zn-dep", "14")  # lo demás sigue igual
    expect(p.locator("#zn-lugar")).to_contain_text("Lambayeque", timeout=20000)


def test_mientras_se_busca_la_ubicacion_el_boton_espera_y_lo_dice(abre):
    """Sin esto, quien toca otra vez pide la ubicación dos veces y ve dos respuestas."""
    p = abre()
    p.add_init_script("""window.pedidas = 0;
      Object.defineProperty(navigator, 'geolocation', { value: { getCurrentPosition: (si, no) => { window.pedidas += 1; window.no = no; } } })""")
    _zona(p, "20")
    p.click("#zn-geo")
    expect(p.locator("#zn-geo")).to_be_disabled()
    expect(p.locator("#zn-msg")).to_contain_text("Buscando su ubicación")
    p.evaluate("no({ code: 1 })")
    expect(p.locator("#zn-geo")).to_be_enabled()
    expect(p.locator("#zn-msg")).not_to_contain_text("Buscando su ubicación")
    assert p.evaluate("pedidas") == 1


def test_un_enlace_con_un_codigo_que_no_existe_lo_dice(abre):
    p = abre()
    _zona(p, "")
    p.evaluate("location.hash = '#/zona?area=999999'")
    expect(p.locator("#zn-msg")).to_have_text("Ese código no existe en el catálogo.")


def test_el_csv_del_lugar_sale_una_vez_y_del_mas_reciente_al_mas_antiguo(abre):
    p = abre()
    _zona(p, "200104")
    expect(p.locator("#zn-csv")).to_be_enabled(timeout=20000)
    bajadas = []
    p.on("download", bajadas.append)
    p.locator("#zn-csv").evaluate("b => { b.click(); b.click(); }")  # dos toques seguidos
    expect(p.locator("#zn-csv")).to_be_enabled(timeout=20000)
    p.wait_for_timeout(500)
    assert len(bajadas) == 1 and bajadas[0].suggested_filename == "mi-zona-200104.csv"
    with open(bajadas[0].path(), encoding="utf-8-sig", newline="") as f:
        fechas = [r["Date"] for r in csv.DictReader(f)]
    assert len(fechas) > 5 and fechas == sorted(fechas, reverse=True), fechas[:6]


def test_el_buscador_de_la_memoria_ofrece_los_lugares(abre):
    p = abre()
    p.goto(f"{p.base}#/memoria?vista=resumen")
    p.locator("#hz-q").focus()
    expect(p.locator("#hz-places option")).not_to_have_count(0)
    assert p.locator("#hz-places option[value='Castilla · Piura, Piura']").count() == 1


def test_sin_la_lista_de_lugares_se_llega_a_los_avisos_por_departamento(abre):
    p = abre()
    p.route(re.compile(r"assets/historico/resumen\.json"), lambda r: r.abort())
    p.goto(f"{p.base}#/zona")
    p.wait_for_timeout(2500)
    _busca(p, "Catacaos")
    expect(p.locator("#zn-msg")).to_contain_text("elija su departamento", timeout=10000)
    p.select_option("#zn-dep", "20")
    expect(p.locator("#zn-lugar")).to_contain_text("Piura", timeout=10000)
    expect(p.locator("#zn-nivel")).to_be_visible(timeout=10000)
    p.evaluate("location.hash = '#/zona?area=150132'")  # un enlace guardado: los avisos salen igual, sin inventar el nombre
    expect(p.locator("#zn-hoy")).to_have_text(re.compile("^Hoy en este distrito"), timeout=15000)
    expect(p.locator("#zn-lugar")).to_contain_text("Un distrito de Lima")
    expect(p.locator("#zn-nivel")).to_be_visible(timeout=10000)
    _busca(p, "xyzxyz")
    expect(p.locator("#zn-msg")).to_contain_text("Abajo sigue lo de este distrito.")


def test_lo_escrito_antes_de_que_cargue_la_pagina_se_busca_al_llegar(abre):
    """El primer Enter se perdía y el segundo, con el mismo texto, no hacía nada."""
    p = abre()
    lista = []
    p.route(re.compile(r"assets/historico/resumen\.json"), lista.append)
    p.goto(f"{p.base}#/zona")
    _busca(p, "Catacaos")
    expect(p.locator("#zn-msg")).to_contain_text("Buscando «Catacaos»", timeout=10000)
    for _ in range(50):
        if lista:
            break
        p.wait_for_timeout(100)
    for r in lista:
        r.continue_()
    expect(p.locator("#zn-lugar")).to_contain_text("Catacaos", timeout=20000)
    for _ in range(2):  # Enter dos veces con lo mismo responde lo mismo
        _busca(p, "castilla")
        expect(p.locator("#zn-ops a")).to_have_count(2)
        p.press("#zn-q", "Enter")
        expect(p.locator("#zn-ops a")).to_have_count(2)


# --- las listas -----------------------------------------------------------------------------------------------------

def test_elegir_en_las_listas_no_mueve_la_lista_ni_quita_el_foco(abre):
    """La página volvía arriba con cada cambio. Se mide la lista en la pantalla: la línea de encima ocupa más renglones con un
    lugar que con otro, y también la empujaba."""
    p = abre(CHICO)
    _zona(p, "200104")
    for sel, valor in (("#zn-dep", "14"), ("#zn-prov", "1401"), ("#zn-dist", "140112")):
        p.locator(sel).scroll_into_view_if_needed()
        p.focus(sel)
        antes = _a_la_vista(p, sel)
        p.select_option(sel, valor)
        expect(p).to_have_url(re.compile(rf"area={valor}$"))
        expect(p.locator(sel)).to_be_focused()
        p.wait_for_timeout(300)
        ahora = _a_la_vista(p, sel)
        assert ahora[0] and abs(ahora[1] - antes[1]) <= 2, (sel, antes, ahora)
    expect(p.locator("#zn-lugar")).to_contain_text("Pimentel")


def test_con_el_teclado_se_llega_a_piura_y_no_a_pasco(abre):
    """Con la lista cerrada cada letra es un cambio: «pi» abría Pasco con la «p» y perdía la «i»."""
    p = abre(COMPUTADORA)
    _zona(p)
    p.focus("#zn-dep")
    antes = p.evaluate("history.length")
    p.keyboard.type("pi", delay=120)
    expect(p).to_have_url(re.compile(r"area=20$"), timeout=5000)
    assert p.evaluate("history.length") == antes + 1, "la «p» abrió Pasco, y Atrás volvería a él"
    expect(p.locator("#zn-dep")).to_be_focused()
    for _ in range(2):  # Piura, Puno, San Martín
        p.keyboard.press("ArrowDown")
    expect(p).to_have_url(re.compile(r"area=22$"), timeout=5000)
    p.keyboard.press("Tab")
    expect(p.locator("#zn-prov")).to_be_focused()


def test_un_toque_anuncia_una_frase_y_no_el_informe(abre):
    """El informe entero estaba en una región que se anuncia: 5 000 letras, dos veces, por cada lugar elegido."""
    p = abre(COMPUTADORA)
    _zona(p)
    p.evaluate("""() => { window.__dicho = []; new MutationObserver((ms) => { for (const m of ms) {
      const t = m.target.nodeType === 1 ? m.target : m.target.parentElement;
      const r = t?.closest('[aria-live]:not([aria-live=off]), [role=status], [role=alert]');
      if (r) for (const n of m.addedNodes) window.__dicho.push([r.id || r.className, n.textContent]);
    } }).observe(document.body, { subtree: true, childList: true, characterData: true }); }""")
    pasos = [lambda: p.select_option("#zn-dep", "20"), lambda: _busca(p, "catacaos"), lambda: _busca(p, "castilla"), lambda: _busca(p, "xyz")]
    for paso in pasos:
        p.evaluate("window.__dicho.length = 0")
        paso()
        p.wait_for_timeout(1500)
        dicho = p.evaluate("window.__dicho")
        assert dicho, "algo se anuncia"
        assert sum(len(t) for _, t in dicho) <= LARGO, dicho


# --- lo que dice cada aviso -----------------------------------------------------------------------------------------

def _dice_su_plazo(fila):
    """Un río dice en su nota que la fuente no pone fin; un satélite, hasta cuándo detectó el fuego."""
    linea = fila.locator(".zn-fin").inner_text()
    en_su_nota = linea.startswith("publicado ") and fila.locator(".zn-nota").count()
    return en_su_nota or re.search(r"hasta (hoy|mañana|el) |^detectado hasta |no dice hasta cuándo$", linea)


def test_cada_aviso_dice_hasta_cuando_y_la_pagina_que_pide_su_nivel(abre, site):  # noqa: F811
    """Con los avisos publicados, en los 25 departamentos: cada línea con su plazo, y con uno en rojo, qué hacer y a quién
    llamar."""
    _, root = site
    p = abre(COMPUTADORA)
    _zona(p, "20")
    vistos = rojos = 0
    for dep in sorted({c for c in (f"{i:02d}" for i in range(1, 26))}):
        p.evaluate(f"location.hash = '#/zona?area={dep}'")
        expect(p.locator("#zn-dep")).to_have_value(dep, timeout=15000)
        expect(p.locator("#zn-nivel")).to_be_visible(timeout=15000)
        for fila in p.locator("#zn-root .link-list > li:has(.zn-tit)").all():
            vistos += 1
            assert _dice_su_plazo(fila), (dep, fila.inner_text())
        if "Rojo" in p.locator("#zn-nivel").inner_text():
            rojos += 1
            expect(p.locator("#zn-pide")).to_contain_text("Qué pide el nivel rojo")
            expect(p.locator("#zn-pide a[href='tel:116']")).to_have_count(1)
    if not vistos:
        pytest.skip("la publicación no trae avisos vigentes")
    assert not p.errores, p.errores


def test_un_aviso_de_quebradas_no_da_su_nivel_a_un_distrito_que_no_nombra(abre, site):  # noqa: F811
    """Chiclayo salía con «Nivel 4» por un aviso de quebradas cuya lista de distritos no la trae."""
    _, root = site
    feed = json.loads((root / "data" / "feed.json").read_text(encoding="utf-8"))
    grupo = next(g for g in feed["groups"] if g["id"] == "alertas")
    hora = _ahora(root)
    dia = lambda h: (hora + timedelta(hours=h)).strftime("%Y-%m-%dT%H:%M:%SZ")  # noqa: E731
    grupo["items"] = [{"id": "q", "title": "SENAMHI · aviso de activación de quebradas por lluvias, nivel 4: 30 quebradas en 1 distritos de Lambayeque",
                       "institution": "SENAMHI", "url": "https://www.senamhi.gob.pe/", "date": dia(-2), "kind": "pronostico", "hazards": ["huaico"],
                       "severity": {"rank": 3, "label": "Nivel 4"}, "valid": {"from": dia(-2), "until": dia(20)},
                       "geo": {"places": [{"code": "14", "name": "Lambayeque"}]}, "detail": {"areas": [{"code": "140308", "name": "Olmos", "n": 30}]}}]
    p = abre(COMPUTADORA)
    p.route("**/data/feed.json*", lambda r: r.fulfill(status=200, content_type="application/json", body=json.dumps(feed)))
    _zona(p, "140101")
    expect(p.locator("#zn-root .link-list li .lvl")).to_have_count(0)
    expect(p.locator("#zn-otras")).to_contain_text(re.compile(r"En otras partes del departamento de Lambayeque hay un aviso más; el nivel más alto allí es Nivel 4 \(SENAMHI\)"))
    p.locator("#zn-otras a").click()
    expect(p.locator("#zn-nivel")).to_contain_text("1 aviso oficial vigente toca este lugar. Nivel más alto hoy: Nivel 4 (SENAMHI)")
    _busca(p, "olmos")
    expect(p.locator("#zn-lugar")).to_contain_text("Olmos")
    expect(p.locator("#zn-nivel")).to_contain_text("Nivel 4 (SENAMHI)")
    expect(p.locator("#zn-pide")).to_contain_text("aquí también dice «Nivel 4»")


# --- la hora --------------------------------------------------------------------------------------------------------

def test_con_una_lectura_vieja_la_portada_y_mi_zona_dicen_que_no_saben(abre, site):  # noqa: F811
    """A los tres días de la lectura la tarjeta de la portada decía «Ninguna fuente oficial tiene hoy un aviso»."""
    _, root = site
    p = abre(TELEFONO, hora=_ahora(root) + timedelta(days=45), guardado={"enso-mi-zona": "150110", "enso-mi-zona-nombre": "Comas, Lima, Lima"})
    go(p, p.base)
    linea = p.locator(".mine-card p").first
    expect(linea).to_contain_text("No sabemos si alguna fuente oficial tiene un aviso", timeout=15000)
    expect(linea).to_contain_text("Puede faltar alguno: la última lectura es del")
    _zona(p, "150110")
    expect(p.locator("#zn-nivel")).to_contain_text("No sabemos si alguna fuente oficial")
    expect(p.locator("#zn-avisos-falta")).to_contain_text("la última lectura es del")
    expect(p.locator("#zn-msg")).to_contain_text("No sabemos si hay avisos")
    expect(p.locator("main")).not_to_contain_text("Ninguna fuente oficial")


def test_pasada_la_medianoche_la_pagina_abierta_se_pone_al_dia(abre, site):  # noqa: F811
    _, root = site
    p = abre(TELEFONO)
    _zona(p, "20")
    p.locator("#zn-otras a, #zn-csv, #zn-root a").first.focus()
    p.clock.fast_forward(72 * 3_600_000)
    p.wait_for_timeout(500)
    expect(p.locator("#zn-avisos-falta")).to_contain_text("la última lectura es del", timeout=10000)
    expect(p.locator("#zn-lugar")).to_contain_text("Piura")
    assert not p.errores, p.errores


# --- la tabla de meses ----------------------------------------------------------------------------------------------

@pytest.mark.parametrize("vp", [CHICO, TELEFONO, (820, 1180), COMPUTADORA])
def test_los_doce_meses_y_los_huaicos_se_ven_sin_mover_la_tabla(abre, vp):
    """En Piura faltaban los 86 registros de huaicos, y en un teléfono la tabla se cortaba justo en «mar», sin seña."""
    p = abre(vp)
    _zona(p, "20")
    tabla = p.locator(".zn-season").first
    expect(tabla.locator("tbody th", has_text="Huayco o alud")).to_be_visible(timeout=20000)
    corta = tabla.evaluate("t => { const w = t.parentElement.getBoundingClientRect(); return [...t.querySelectorAll('tbody td')].filter((c) => { const r = c.getBoundingClientRect(); return !r.width || r.right > w.right + 1; }).length; }")
    assert corta == 0, f"{corta} meses fuera de la caja"
    expect(p.locator(".zn-otros summary")).to_contain_text(re.compile(r"Ver los otros \d+ peligros \([\d\s.,]+ registros\)"))


# --- la Memoria de desastres ----------------------------------------------------------------------------------------

@pytest.mark.parametrize("vp", [TELEFONO, COMPUTADORA])
def test_el_buscador_de_la_memoria_responde_a_lo_escrito_y_enter(abre, vp):
    """Solo servía el texto exacto de la lista: con «piura» y Enter no pasaba nada, y la página no decía nada."""
    p = abre(vp)
    go(p, p.base, "memoria?vista=resumen")
    expect(p.locator("#hz-q")).to_be_visible(timeout=20000)
    for texto, code in (("piura", "20"), ("catacaos", "200105"), ("Cañete", "1505"), ("Chosica", "150118")):
        _busca(p, texto, "#hz-q")
        expect(p).to_have_url(re.compile(rf"area={code}\b"))
        expect(p.locator("#hz-side")).to_be_focused()
        arriba = p.locator("#hz-side").evaluate("e => [e.getBoundingClientRect().top, innerHeight]")
        assert 0 <= arriba[0] < arriba[1] - 200, (texto, arriba)
    expect(p.locator("#hz-q-msg")).to_have_text("«Chosica» está en el distrito de Lurigancho.")
    for texto, dice, donde in (("xyzxyz", "No encontramos «xyzxyz»", "#hz-q-msg"), ("", "Escriba el nombre", "#hz-q-msg"),
                               ("castilla", "Hay 2 lugares con ese nombre", "#hz-q-ops li:nth-child(2) a")):
        _busca(p, texto, "#hz-q")
        expect(p.locator("#hz-q-msg")).to_contain_text(dice)
        _espera_a_la_vista(p, donde, f"«{texto}»")
    p.locator("#hz-q-ops a", has_text="Piura").click()
    expect(p).to_have_url(re.compile(r"area=200104\b"))
    assert not p.errores, p.errores
