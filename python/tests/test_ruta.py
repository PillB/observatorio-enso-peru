"""Moverse por el sitio: Atrás, los enlaces a una parte de la página, «Saltar al contenido», una dirección que no existe y
otra versión del sitio. Casi todos los saltos que encontró la vuelta del 25 de diciembre de 2026 venían de lo mismo: la
página volvía a su principio, o al Resumen, cada vez que cambiaba la dirección.

Cada prueba mide lo que ve la persona: a qué altura queda un título que ella ya tenía delante, y dónde queda el foco."""

import re

import pytest

from test_browser import browser, expect, go, site  # noqa: F401 — fixtures
from test_mi_zona import CHICO, COMPUTADORA, TELEFONO, abre  # noqa: F401 — fixtures

pytestmark = pytest.mark.browser

#: El título que la persona tiene más cerca del borde de la cabecera, y a qué altura.
DELANTE = """() => { const b = document.querySelector('.site-header').getBoundingClientRect().bottom;
  const t = [...document.querySelectorAll('#main h2, #main h3')].filter((e) => e.getClientRects().length)
    .map((e) => ({ texto: e.textContent.trim().slice(0, 60), alto: Math.round(e.getBoundingClientRect().top) }))
    .filter((e) => e.alto >= b); return [t[0].texto, t[0].alto]; }"""


def _abre(p, ruta):
    p.goto(f"{p.base}{ruta}")
    expect(p.locator("#main h1")).to_be_visible(timeout=20000)
    p.wait_for_load_state("networkidle")


def _baja(p, sel):
    """Baja con la rueda, como una persona, hasta que ``sel`` queda a media pantalla."""
    y = p.locator(sel).first.evaluate("e => e.getBoundingClientRect().top - innerHeight / 2")
    p.mouse.move(100, 300)
    p.mouse.wheel(0, y)
    p.wait_for_timeout(400)


def _sigue_delante(p, antes):
    """El título que tenía delante vuelve a estar a la misma altura, y se queda ahí."""
    texto, alto = antes
    titulo = p.locator("#main h2, #main h3").filter(has_text=re.compile("^\\s*" + re.escape(texto))).first
    for _ in range(40):
        p.wait_for_timeout(100)
        if titulo.count() and abs(titulo.evaluate("e => e.getBoundingClientRect().top") - alto) <= 12:
            break
    p.wait_for_timeout(1500)
    queda = titulo.evaluate("e => e.getBoundingClientRect().top")
    assert abs(queda - alto) <= 12, (texto, alto, queda)


@pytest.mark.parametrize("vp", [TELEFONO, COMPUTADORA])
@pytest.mark.parametrize("ruta, parte", [("#/", "#main h2 >> nth=3"), ("#/historia", "#main h2 >> nth=2"), ("#/noticias?version=A&vista=resumen", "#main h2 >> nth=2")])
def test_atras_devuelve_al_lugar_donde_estaba(abre, vp, ruta, parte):  # noqa: F811
    p = abre(vp)
    _abre(p, ruta)
    _baja(p, parte)
    antes = p.evaluate(DELANTE)
    assert p.evaluate("scrollY") > 300
    p.evaluate("location.hash = '#/metodologia'")
    expect(p.locator("#main h1")).to_contain_text("metodología")
    assert p.evaluate("scrollY") == 0
    p.go_back()
    _sigue_delante(p, antes)
    assert p.errores == []


@pytest.mark.parametrize("ruta", ["#/zona?area=200104", "#/boletin", "#/metodologia"])
def test_saltar_al_contenido_no_cambia_de_pestana(abre, ruta):  # noqa: F811
    p = abre(COMPUTADORA)
    _abre(p, ruta)
    url, h1 = p.url, p.locator("#main h1").inner_text()
    p.keyboard.press("Tab")
    expect(p.locator(".skip-link")).to_be_focused()
    p.keyboard.press("Enter")
    expect(p.locator("#main")).to_be_focused()
    p.wait_for_timeout(500)
    assert p.url == url and p.locator("#main h1").inner_text() == h1


def test_un_enlace_a_una_parte_la_muestra_y_atras_vuelve(abre):  # noqa: F811
    """«#bol-privacy» no es una pestaña: abría el Resumen y, al volver, el formulario estaba vacío."""
    p = abre(TELEFONO)
    p.add_init_script("window.ENSO_BACKEND = true;")
    p.route("**/api/boletin/estado", lambda r: r.fulfill(status=200, content_type="application/json", body='{"ok":true,"enabled":true}'))
    _abre(p, "#/boletin")
    p.fill("#bol-sub input[type=email]", "vecina@ejemplo.pe")
    p.locator("#bol-sub input[type=email]").evaluate("e => e.insertAdjacentHTML('afterend', '<a id=\"ir\" href=\"#bol-privacy\">Sus datos</a>')")
    p.locator("#ir").scroll_into_view_if_needed()
    antes, url = p.locator("#ir").bounding_box()["y"], p.url
    p.click("#ir")
    expect(p.locator("#bol-privacy")).to_be_focused()
    r = p.locator("#bol-privacy").bounding_box()
    assert p.locator(".site-header").evaluate("e => e.getBoundingClientRect().bottom") <= r["y"] < 400
    assert p.url == url
    p.go_back()
    p.wait_for_timeout(1500)
    assert p.url == url and abs(p.locator("#ir").bounding_box()["y"] - antes) <= 12
    assert p.locator("#bol-sub input[type=email]").input_value() == "vecina@ejemplo.pe"


def test_una_parte_abierta_en_otra_ventana_abre_su_pestana(abre):  # noqa: F811
    p = abre(COMPUTADORA)
    p.goto(f"{p.base}#bol-privacy")
    expect(p.locator("#bol-privacy")).to_be_focused(timeout=20000)
    expect(p.locator("#nav a[aria-current=page]")).to_contain_text("Boletín")
    assert p.url.endswith("#/boletin")


def test_una_pagina_que_no_existe_lo_dice(abre):  # noqa: F811
    p = abre(TELEFONO)
    _abre(p, "#/avisos-de-hoy")
    expect(p.locator("#banner")).to_contain_text("no tiene la página")
    assert "avisos-de-hoy" not in p.locator("#banner").inner_text()
    p.evaluate("location.hash = '#/datos'")
    expect(p.locator("#banner")).not_to_contain_text("no tiene la página")
    p.evaluate("location.hash = '#/<img src=x onerror=window.mal=1>'")
    expect(p.locator("#banner")).to_contain_text("no tiene la página")
    assert p.evaluate("window.mal") is None and p.locator("#banner img").count() == 0


def test_elegir_en_las_listas_no_sube_la_pagina_y_atras_vuelve(abre):  # noqa: F811
    """En un teléfono chico, cada lista que se elegía devolvía la página a su principio."""
    p = abre(CHICO)
    _abre(p, "#/zona?area=200104")
    expect(p.locator("#zn-hoy")).to_be_visible(timeout=20000)
    p.locator("#zn-dep").scroll_into_view_if_needed()
    p.wait_for_timeout(300)
    for sel, valor, sigue in [("#zn-dep", "14", "#zn-prov"), ("#zn-prov", "1401", "#zn-dist"), ("#zn-dist", "140112", None)]:
        p.locator(sel).focus()
        antes = p.locator(sel).bounding_box()["y"]
        p.select_option(sel, valor)
        p.wait_for_timeout(1500)
        assert f"area={valor}" in p.url
        assert abs(p.locator(sel).bounding_box()["y"] - antes) <= 12, sel
        assert p.evaluate("document.activeElement.id") == sel[1:]
        if sigue:
            expect(p.locator(sigue)).to_be_enabled()
    p.go_back()
    expect(p.locator("#zn-prov")).to_have_value("1401")
    assert "area=1401" in p.url and "140112" not in p.url


def test_cambiar_de_version_conserva_el_lugar_y_lo_escrito(abre):  # noqa: F811
    p = abre(COMPUTADORA)
    _abre(p, "?sitio=A#/asistente")
    p.fill("#qa-in", "¿Qué es El Niño?")
    p.press("#qa-in", "Enter")
    expect(p.locator("#qa-log .qa-a")).to_be_visible(timeout=20000)
    respuestas = p.locator("#qa-log").inner_text()
    p.fill("#qa-in", "¿Y en Piura")
    p.click("#ver-btn")
    p.check("input[name=sitio][value=B]")
    expect(p.locator("html")).to_have_attribute("data-sitio", "B")
    p.wait_for_timeout(1500)
    assert p.locator("#qa-log").inner_text() == respuestas and p.locator("#qa-in").input_value() == "¿Y en Piura"


def test_el_boton_del_tema_dice_lo_que_hay(abre):  # noqa: F811
    p = abre(COMPUTADORA)
    _abre(p, "#/")
    b = p.get_by_role("button", name="Tema oscuro", exact=True)
    expect(b).to_have_attribute("aria-pressed", "false")
    b.click()
    expect(p.locator("html")).to_have_attribute("data-theme", "dark")
    expect(p.get_by_role("button", name="Tema oscuro", exact=True)).to_have_attribute("aria-pressed", "true")


@pytest.mark.parametrize("version", ["A", "B"])
@pytest.mark.parametrize("vp", [(640, 400), (844, 390), (640, 360)])
def test_en_una_pantalla_baja_la_cabecera_deja_leer(abre, vp, version):  # noqa: F811
    """Un teléfono echado, o la página al 200 %: la cabecera fija ocupaba hasta el 46 % de la pantalla."""
    p = abre(vp)
    _abre(p, f"?sitio={version}#/boletin")
    p.mouse.move(100, 300)
    p.mouse.wheel(0, 900)
    p.wait_for_timeout(500)
    queda = p.locator(".site-header").evaluate("e => Math.max(0, e.getBoundingClientRect().bottom)")
    assert queda <= vp[1] * 0.16, queda


@pytest.mark.parametrize("ancho", [700, 1366, 1920])
def test_todas_las_pestanas_se_alcanzan_en_una_computadora(abre, ancho):  # noqa: F811
    p = abre((ancho, 768))
    _abre(p, "?sitio=A#/")
    fuera = p.evaluate("""() => [...document.querySelectorAll('#nav > a')].filter((a) => { const r = a.getBoundingClientRect();
      return r.right > innerWidth || r.left < 0; }).map((a) => a.textContent)""")
    assert fuera == []
    if p.locator("#nav > a[data-route=asistente]").count() == 0:
        p.locator("#nav .nav-more > button").click()
    p.locator("#nav a[data-route=asistente]").click()
    expect(p.locator("#main h1")).to_have_text("Pregunte sobre los datos")


@pytest.mark.parametrize("vp, version", [((640, 400), "B"), (COMPUTADORA, "A"), (CHICO, "B")])
def test_lo_que_tiene_el_foco_no_queda_bajo_la_cabecera(abre, vp, version):  # noqa: F811
    p = abre(vp)
    _abre(p, f"?sitio={version}#/metodologia")
    p.locator("footer a").last.focus()
    tapados = []
    for _ in range(45):
        p.keyboard.press("Shift+Tab")
        x = p.evaluate("""() => { const e = document.activeElement, h = document.querySelector('.site-header');
          if (h.contains(e) || e === document.body) return null; const r = e.getBoundingClientRect();
          return r.bottom <= h.getBoundingClientRect().bottom ? e.textContent.trim().slice(0, 50) || e.id : null; }""")
        if x:
            tapados.append(x)
    assert tapados == []


@pytest.mark.parametrize("ruta", ["#/", "#/boletin", "#/memoria", "#/noticias?version=A", "#/zona?area=200104"])
def test_la_letra_grande_agranda_todo_el_texto_sin_salirse(abre, ruta):  # noqa: F811
    """Con el texto del navegador al doble, los títulos crecían y las explicaciones no, y el Resumen se corría a un lado."""
    p = abre(TELEFONO)
    _abre(p, ruta)
    chicos = p.evaluate("""() => { const mide = (e) => parseFloat(getComputedStyle(e).fontSize);
      const l = [...document.querySelectorAll('#main p')].filter((e) => e.getClientRects().length).map((e) => [e, mide(e)]);
      document.documentElement.style.fontSize = '200%';
      return l.filter(([e, antes]) => mide(e) < antes * 1.8).map(([e]) => e.textContent.trim().slice(0, 60)); }""")
    assert chicos == []
    p.wait_for_timeout(500)
    assert p.evaluate("document.documentElement.scrollWidth") <= 390


def _color(p, sel) -> str:
    return p.locator(sel).first.evaluate("e => { const c = getComputedStyle(e); return c.backgroundColor + ' ' + c.color; }")


def test_con_un_tema_de_contraste_se_ve_lo_que_dice_el_color(site, browser):  # noqa: F811
    """Windows quita los fondos: los niveles del mosaico, las leyendas, la pestaña abierta y el botón pulsado eran iguales."""
    base, _ = site
    ctx = browser.new_context(viewport={"width": 1280, "height": 900}, locale="es-PE", forced_colors="active")
    ctx.add_init_script("""localStorage.setItem('enso-vista-boletin', '{"v": "ficha", "chosen": true, "at": "2000-01-01"}')""")
    p = ctx.new_page()
    p.goto(f"{base}?sitio=A#/noticias?version=A&vista=resumen")
    expect(p.locator(".amap-legend .sw, .amap-views button").first).to_be_visible(timeout=20000)
    niveles = [_color(p, f".sw-r{n}") for n in (1, 2, 3)]
    assert len(set(niveles)) == 3, niveles
    assert _color(p, ".amap-views [data-vista=resumen]") != _color(p, ".amap-views [data-vista=cuencas]")
    linea = "e => getComputedStyle(e).borderBottomColor + getComputedStyle(e).backgroundColor"
    assert p.locator("#nav a[aria-current=page]").evaluate(linea) != p.locator("#nav a[data-route=boletin]").evaluate(linea)
    p.goto(f"{base}#/boletin")
    expect(p.locator(".bol-tile").first).to_be_visible(timeout=20000)
    colores = p.evaluate("""() => ['d-r3', 'd-r2', 'd-r1', 'd-ok'].map((n) => { const t = document.querySelector('.bol-tile').cloneNode(true);
      t.className = `bol-tile ${n}`; document.querySelector('.bol-tiles').append(t); return getComputedStyle(t).backgroundColor; })""")
    assert len(set(colores)) == 4, colores
    assert _color(p, ".fc-ladder li.on") != _color(p, ".fc-ladder li:not(.on)")
    ctx.close()


@pytest.mark.parametrize("ruta, dice", [("#/zona", "Comas"), ("#/zona?area=200104", "Castilla")])
def test_el_recorrido_de_mi_zona_empieza_en_mi_zona(abre, ruta, dice):  # noqa: F811
    """Con el botón de la propia pestaña y sin un lugar elegido, desde el segundo paso no señalaba nada y decía que la sección
    no está en esta publicación. Con un lugar abierto se recorre ese."""
    p = abre(COMPUTADORA)
    _abre(p, ruta)
    p.get_by_role("button", name="Cómo se usa esta pestaña").click()
    for _ in range(4):
        expect(p.locator(".tour-pop")).to_have_attribute("data-state", "ready", timeout=30000)
        p.locator(".tour-pop [data-act=next]").click()
        expect(p.locator(".tour-pop")).to_have_attribute("data-state", "ready", timeout=30000)
        assert "no está disponible" not in p.locator(".tour-pop").inner_text()
        expect(p.locator(".tour-ring")).to_be_visible()
    expect(p.locator("#zn-lugar")).to_contain_text(dice)


@pytest.mark.parametrize("vp", [TELEFONO, (844, 390), COMPUTADORA])
@pytest.mark.parametrize("version", ["A", "B"])
def test_quien_llega_de_un_correo_ve_el_titulo_y_el_formulario(abre, vp, version):  # noqa: F811
    p = abre(vp)
    _abre(p, f"?sitio={version}#/boletin?suscribir")
    p.wait_for_timeout(1500)
    visto = """(s) => { const e = document.querySelector(s), r = e.getBoundingClientRect(), x = document.elementFromPoint(r.left + 6, r.top + Math.min(6, r.height / 2));
      return Boolean(x) && (e === x || e.contains(x) || x.contains(e)) && !x.closest('.site-header'); }"""
    assert p.evaluate(visto, "#bol-sub-h")
    expect(p.locator("#bol-sub button[type=submit]")).to_be_visible()
    assert p.locator("#bol-rules-h").evaluate("e => !e.closest('.folded')")


#: Las cajas con su propio desplazamiento a las que el teclado no llega: ni entran en el orden de tabulación ni tienen
#: dentro nada que entre. Chromium las enfoca solo; otros navegadores no.
CAJAS = """() => [...document.querySelectorAll('#main *')].filter((e) => {
  const c = getComputedStyle(e), alto = e.scrollHeight > e.clientHeight + 1, ancho = e.scrollWidth > e.clientWidth + 1;
  const mueve = (o, m) => m && (o === 'auto' || o === 'scroll');
  return e.getClientRects().length && (mueve(c.overflowY, alto) || mueve(c.overflowX, ancho))
    && !e.hasAttribute('tabindex') && !e.querySelector('a[href], button, input, select, summary, [tabindex="0"]');
}).map((e) => e.className || e.localName)"""


@pytest.mark.parametrize("ruta", ["#/noticias?version=A&vista=resumen&dep=20", "#/zona?area=20", "#/memoria?area=20", "#/historia", "#/boletin"])
def test_lo_que_se_desplaza_se_alcanza_con_el_teclado_y_tiene_su_nombre(abre, ruta):  # noqa: F811
    p = abre(TELEFONO)
    _abre(p, ruta)
    p.evaluate("document.querySelectorAll('#main details').forEach((d) => { d.open = true; })")
    p.wait_for_timeout(600)
    assert p.evaluate(CAJAS) == []
    nombres = p.locator("#main [role='region'][aria-label]").evaluate_all("l => l.filter((e) => e.getClientRects().length).map((e) => e.getAttribute('aria-label'))")
    assert not [x for x in nombres if x.startswith("Tabla (")], nombres
    assert len(nombres) == len(set(nombres)), nombres


def test_el_panel_de_versiones_no_lee_nombres_de_codigo(abre):  # noqa: F811
    p = abre()
    _abre(p, "#/noticias")
    p.locator("#ver-btn").click()
    grupos = p.locator("[role='radiogroup']").evaluate_all("l => l.map((e) => e.getAttribute('aria-label'))")
    assert len(grupos) >= 2 and not [g for g in grupos if not g or not g[0].isupper()], grupos


def test_tocar_en_el_menu_la_pestana_en_que_se_esta_lleva_a_su_principio(site, browser):  # noqa: F811
    """No hacía nada: el menú cambiaba la dirección por la misma y nadie se enteraba."""
    base, _ = site
    ctx = browser.new_context(viewport={"width": 1280, "height": 800}, locale="es-PE")
    p = ctx.new_page()
    try:
        p.goto(f"{base}?sitio=A#/historia")
        expect(p.locator("#ev-table")).to_be_visible(timeout=20000)
        expect(p.locator("main .skeleton")).to_have_count(0, timeout=15000)
        p.mouse.wheel(0, 900)
        p.wait_for_timeout(400)
        assert p.evaluate("scrollY") > 300
        pasos = p.evaluate("history.length")
        p.locator('#nav a[data-route="historia"]').click()
        p.wait_for_timeout(400)
        assert p.evaluate("scrollY") == 0
        assert p.evaluate("history.length") == pasos
    finally:
        ctx.close()


def _va_y_vuelve(p):
    p.evaluate("location.hash = '#/metodologia'")
    expect(p.locator("#main h1")).to_contain_text("metodología")
    p.go_back()
    expect(p.locator("#main h1")).not_to_contain_text("metodología")
    p.wait_for_load_state("networkidle")
    p.wait_for_timeout(600)


@pytest.mark.parametrize("vp", [TELEFONO, COMPUTADORA])
def test_atras_repone_lo_escrito_y_el_foco_sin_abrir_el_teclado_del_telefono(abre, vp):  # noqa: F811
    p = abre(vp)
    _abre(p, "#/asistente")
    pregunta = p.locator("#main form input[type=text], #main form input:not([type]), #main form textarea").first
    pregunta.fill("lluvias en mi calle")
    pregunta.focus()
    _va_y_vuelve(p)
    expect(pregunta).to_have_value("lluvias en mi calle")
    # Con el dedo no se vuelve a enfocar una casilla de texto: abriría el teclado.
    if vp == TELEFONO:
        expect(pregunta).not_to_be_focused()
    else:
        expect(pregunta).to_be_focused()
    assert p.errores == []


def test_atras_repone_el_filtro_pulsado_y_lo_abierto(abre):  # noqa: F811
    p = abre(COMPUTADORA)
    _abre(p, "#/historia")
    p.get_by_role("button", name="El Niño", exact=True).click()
    calidas = p.locator("#ev-table tbody tr[data-phase=cool]").first
    expect(calidas).to_be_hidden()
    p.locator("#main details").first.evaluate("e => { e.open = true; }")
    _va_y_vuelve(p)
    expect(p.locator("#ev-table")).to_be_visible()
    expect(calidas).to_be_hidden()
    expect(p.get_by_role("button", name="El Niño", exact=True)).to_have_attribute("aria-pressed", "true")
    assert p.locator("#main details").first.evaluate("e => e.open")
    assert p.errores == []


def test_en_la_version_b_el_teclado_abre_la_seccion_plegada_y_su_boton_no(abre):  # noqa: F811
    p = abre(COMPUTADORA)
    _abre(p, "?sitio=B#/memoria")
    sec = p.locator("#main section.folded").filter(has=p.locator("a[href], button:not(.fold-btn), input, select, summary")).first
    expect(sec).to_be_visible()
    sec.evaluate("s => { s.dataset.prueba = '1'; }")
    sec = p.locator("#main section[data-prueba]")
    sec.locator(":scope > .fold-btn").focus()
    expect(sec).to_have_class(re.compile("folded"))
    sec.locator("a[href], button:not(.fold-btn), input, select, summary").first.evaluate("e => e.focus()")
    expect(sec).not_to_have_class(re.compile("folded"))


# Una vista de prueba, sin ids donde importa, que se toma, se vuelve a dibujar y se repone.
IDA_Y_VUELTA = """async () => {
  const L = await import('/assets/js/lib/lugar.js');
  const main = document.querySelector('#main');
  const html = `<div><h2>Uno</h2></div><div><p>a</p><p>b</p></div>
    <div><details><summary>Primero</summary><p>x</p></details><details><summary>Segundo</summary><p>y</p></details></div>
    <div><button type="button" aria-pressed="false">Uno</button><button type="button" aria-pressed="false">Dos</button></div>
    <select><option value="a">a</option><option value="b" selected>b</option><option value="c">c</option></select>
    <form><input type="text"><select><option value="x">x</option><option value="y">y</option></select><button type="submit">ir</button></form>`;
  const pinta = () => {
    main.innerHTML = html;
    for (const b of main.querySelectorAll('[aria-pressed]')) b.addEventListener('click', () => b.setAttribute('aria-pressed', String(b.getAttribute('aria-pressed') !== 'true')));
  };
  const $$ = (s) => [...main.querySelectorAll(s)];
  const estado = () => ({ abiertos: $$('details').map((d) => d.open), pulsados: $$('[aria-pressed]').map((b) => b.getAttribute('aria-pressed')),
    listas: $$('select').map((s) => s.value), texto: main.querySelector('input').value, foco: document.activeElement?.textContent });
  pinta();
  $$('details')[1].open = true;
  $$('[aria-pressed]')[1].click();
  $$('select')[0].value = 'c'; $$('select')[1].value = 'y'; main.querySelector('input').value = 'escrito';
  $$('[aria-pressed]')[1].focus();
  const lugar = L.tomaLugar(main);
  const antes = estado();
  pinta();
  L.repone(lugar, main);
  const misma = estado();
  // Otra dirección: lo que sale de ella manda, y solo vuelve lo escrito en el formulario.
  pinta();
  L.repone(lugar, main, { misma: false });
  return { antes, misma, otra: estado() };
}"""


def test_lo_que_se_toma_de_una_vista_vuelve_a_su_sitio_aunque_no_tenga_id(abre):  # noqa: F811
    p = abre(COMPUTADORA)
    _abre(p, "#/metodologia")
    r = p.evaluate(IDA_Y_VUELTA)
    assert r["antes"] == {"abiertos": [False, True], "pulsados": ["false", "true"], "listas": ["c", "y"], "texto": "escrito", "foco": "Dos"}
    assert r["misma"] == r["antes"]
    assert r["otra"]["pulsados"] == ["false", "false"]
    assert r["otra"]["listas"] == ["b", "y"] and r["otra"]["texto"] == "escrito"


def test_ir_de_b_a_a_y_volver_no_esconde_avisos(abre):  # noqa: F811
    """Pasar a la A borraba la marca de las listas que se cortan solas, y al volver a la B se escondían sus avisos."""
    p = abre(COMPUTADORA)
    _abre(p, "?sitio=A#/noticias?ver=mapa")
    propias = p.locator("#main ul.feed[data-clip='1'] > li:visible")
    expect(propias.first).to_be_visible()
    antes = propias.count()
    for version in ("B", "A", "B"):
        p.locator("#ver-btn").click()
        p.locator(f"#ver-pop input[name=sitio][value={version}]").check()
        p.keyboard.press("Escape")
        p.wait_for_timeout(500)
        assert propias.count() == antes, version
        assert p.locator("#main ul.feed[data-clip='1'].clipped").count() == 0


def test_una_direccion_inventada_no_escribe_su_texto_en_el_aviso(abre):  # noqa: F811
    p = abre(COMPUTADORA)
    _abre(p, "#/ALERTA%20ROJA%20DE%20TSUNAMI")
    expect(p.locator("#banner")).to_contain_text("no tiene la página")
    assert "TSUNAMI" not in p.locator("#banner").inner_text()


def test_una_parte_escrita_en_la_barra_deja_la_direccion_de_la_pestana(abre):  # noqa: F811
    p = abre(COMPUTADORA)
    _abre(p, "#/boletin")
    p.evaluate("location.hash = '#bol-sub'")
    p.wait_for_timeout(600)
    assert p.url.endswith("#/boletin")
    expect(p.locator("#main h1")).to_contain_text("Boletín")


def test_volver_no_repone_la_aceptacion_ni_una_respuesta_a_medias_ni_guarda_el_titulo(abre):  # noqa: F811
    p = abre(COMPUTADORA)
    _abre(p, "#/boletin")
    casilla = p.locator("#main input[name=acepto]")
    casilla.evaluate("e => { e.checked = true; }")
    _va_y_vuelve(p)
    expect(casilla).not_to_be_checked()
    _abre(p, "#/asistente")
    p.locator("#qa-log").evaluate("e => { e.innerHTML = '<div class=\\'qa-turn\\'><p class=\\'qa-wait\\'>Buscando</p></div><div class=\\'qa-turn\\' data-pendiente=\\'1\\'><div class=\\'qa-a\\'>A medias</div></div>'; }")
    _va_y_vuelve(p)
    expect(p.locator("#qa-log .qa-turn")).to_have_count(0)
    p.reload()
    expect(p.locator("#main h1")).to_be_visible()
    guardado = p.evaluate("sessionStorage.getItem('enso-lugares')")
    assert guardado and "texto" not in guardado


def test_con_la_letra_agrandada_despues_de_abrir_el_menu_no_se_sale(abre):  # noqa: F811
    p = abre((1920, 900))
    _abre(p, "?sitio=A#/metodologia")
    p.evaluate("document.documentElement.style.fontSize = '200%'")
    p.wait_for_timeout(600)
    assert p.evaluate("() => { const n = document.querySelector('#nav'); return n.scrollWidth - n.clientWidth; }") <= 1
    expect(p.locator("#nav .nav-more > button")).to_be_visible()


#: Una vista de mentira, sintética, para mover los tiempos a mano: el alto sostenido y lo que se repone al terminar.
VISTA = """async () => { window.lugar = await import('/assets/js/lib/lugar.js');
  const raiz = window.raiz = document.querySelector('#main');
  raiz.innerHTML = `<form><input id="t-texto" value=""><button type="submit">Enviar</button></form>
    <select id="t-lista"><option value="a" selected>a</option><option value="b">b</option></select>
    <button type="button" id="t-uno" aria-pressed="false">Uno</button><button type="button" id="t-dos" aria-pressed="true">Dos</button>
    <details id="t-caja"><summary>Caja</summary>dentro</details>`;
  for (const b of raiz.querySelectorAll('button[aria-pressed]')) b.addEventListener('click', () => {
    raiz.querySelectorAll('button[aria-pressed]').forEach((o) => o.setAttribute('aria-pressed', String(o === b))); }); }"""


def test_el_reloj_de_una_vista_anterior_no_suelta_la_de_ahora(abre):  # noqa: F811
    p = abre(COMPUTADORA)
    _abre(p, "#/zona")
    p.evaluate(VISTA)
    p.evaluate("() => { lugar.sostiene(raiz, { y: 0, alto: 900 }).termina({}); }")
    p.wait_for_timeout(700)
    p.evaluate("() => { lugar.sostiene(raiz, { y: 0, alto: 1500 }); }")
    p.wait_for_timeout(900)  # aquí venció el reloj de 1,2 s de la primera
    assert p.evaluate("raiz.style.minHeight") == "1500px"
    assert p.evaluate("lugar.sostenido()")


@pytest.mark.parametrize("toca", [True, False])
def test_lo_que_la_persona_cambia_mientras_carga_no_lo_pisa_lo_guardado(abre, toca):  # noqa: F811
    p = abre(COMPUTADORA)
    _abre(p, "#/zona")
    p.evaluate(VISTA)
    p.evaluate("""() => { raiz.querySelector('#t-texto').value = 'viejo'; raiz.querySelector('#t-lista').value = 'b';
      raiz.querySelector('#t-caja').open = true; const l = lugar.tomaLugar(raiz);
      raiz.querySelector('#t-texto').value = ''; raiz.querySelector('#t-lista').value = 'a'; raiz.querySelector('#t-caja').open = false;
      raiz.querySelector('#t-dos').click(); l.pulsados = [{ camino: '#t-uno', etiqueta: 'button', texto: 'Uno' }];
      window.h = lugar.sostiene(raiz, l); }""")
    if toca:
        p.locator("#t-texto").fill("nuevo")
        p.locator("#t-lista").press("ArrowDown")  # con el teclado: select_option no cuenta como un toque de la persona
        p.locator("#t-lista").press("ArrowUp")
        p.locator("#t-caja summary").click()
        p.locator("#t-caja summary").click()
        p.locator("#t-dos").click()
        p.locator("#t-texto").blur()
    p.evaluate("() => h.termina({})")
    visto = p.evaluate("""() => [raiz.querySelector('#t-texto').value, raiz.querySelector('#t-lista').value,
      raiz.querySelector('#t-caja').open, raiz.querySelector('#t-dos').getAttribute('aria-pressed')]""")
    assert visto == (["nuevo", "a", False, "true"] if toca else ["viejo", "b", True, "false"])


def test_lo_que_se_toca_despues_de_soltar_la_pagina_tampoco_se_pisa(abre):  # noqa: F811
    """Un enlace dentro de la página suelta el desplazamiento antes de que la vista termine de cargar."""
    p = abre(COMPUTADORA)
    _abre(p, "#/zona")
    p.evaluate(VISTA)
    p.evaluate("""() => { raiz.querySelector('#t-texto').value = 'viejo'; const l = lugar.tomaLugar(raiz);
      raiz.querySelector('#t-texto').value = ''; window.h = lugar.sostiene(raiz, l); lugar.sueltaTodo(); }""")
    p.locator("#t-texto").fill("nuevo")
    p.locator("#t-texto").blur()
    p.evaluate("() => h.termina({})")
    assert p.locator("#t-texto").input_value() == "nuevo"


def test_una_seccion_que_la_persona_plego_y_una_opcion_que_cambio_se_quedan_asi(abre):  # noqa: F811
    p = abre(COMPUTADORA)
    _abre(p, "#/zona")
    p.evaluate(VISTA)
    p.evaluate("""() => { raiz.insertAdjacentHTML('beforeend', `<label><input type="radio" name="g" id="t-r1">1</label>
        <label><input type="radio" name="g" id="t-r2">2</label><section id="t-sec" class="foldable">
        <button type="button" class="fold-btn">Plegar</button></section>`);
      document.addEventListener('fold:reveal', (e) => e.detail.classList.remove('folded'));
      raiz.querySelector('#t-r1').checked = true; const l = lugar.tomaLugar(raiz);
      raiz.querySelector('#t-r1').checked = false; raiz.querySelector('#t-sec').classList.add('folded');
      window.h = lugar.sostiene(raiz, l); }""")
    p.locator("#t-r2").check()
    p.locator("#t-sec .fold-btn").press("Enter")
    p.evaluate("() => h.termina({})")
    assert p.evaluate("() => [raiz.querySelector('#t-r2').checked, raiz.querySelector('#t-sec').classList.contains('folded')]") == [True, True]


#: Las señales de los oyentes de toques que ``lib/lugar.js`` pone en el contenido.
OYENTES = """window.oyentes = []; const poner = EventTarget.prototype.addEventListener;
  EventTarget.prototype.addEventListener = function (t, f, o) {
    if (this.id === 'main' && t === 'change' && o?.capture && o.signal) window.oyentes.push(o.signal);
    return poner.call(this, t, f, o); };"""


def _hasta(p, condicion):
    """Mira hasta que se cumpla. ``wait_for_function`` usa eval, que la política del sitio prohíbe."""
    for _ in range(100):
        if p.evaluate(condicion):
            return
        p.wait_for_timeout(100)
    raise AssertionError(f"no se cumplió en 10 s: {condicion}")


def test_una_vista_que_se_deja_antes_de_cargar_no_se_queda_escuchando(abre):  # noqa: F811
    p = abre(COMPUTADORA)
    p.add_init_script(OYENTES)
    _abre(p, "#/metodologia")
    p.wait_for_load_state("networkidle")
    esperando = []
    p.route("**/sources.json*", lambda r: esperando.append(r))
    p.reload()  # al recargar se sostiene la altura mientras la vista pide sus datos
    _hasta(p, "() => window.oyentes.length > 0")
    p.evaluate("location.hash = '#/memoria'")
    expect(p.locator("#nav a[aria-current=page][data-route=memoria]")).to_have_count(1)
    assert esperando, "la vista no llegó a esperar sus datos"
    p.unroute("**/sources.json*")  # suelta lo que estaba retenido
    _hasta(p, "() => window.oyentes.every((s) => s.aborted)")
