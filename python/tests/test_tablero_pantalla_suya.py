"""Una pantalla aparte con sus secciones: se arrastra, se pliega, se ordena y se quita como «Cómo amaneció», y lo guardado es solo suyo.

La pantalla es de prueba: hoy ninguna subpestaña registrada declara secciones (docs/tablero/subpestanas.md).
"""
from __future__ import annotations

import json
import subprocess

import pytest
from test_geo_console import _need_node
from test_tablero_pantallas import AHORA, EJEMPLOS, JS, Api, documentos_publicos, sitio  # noqa: F401

CLAVE = "enso-tablero-preferencias-v1"
REGISTRO = """export const SUBPESTANAS = [
  { id: 'prueba', nombre: 'Prueba', carga: () => import('./publico/prueba.js'), pantalla: {
    secciones: [{ id: 'pr-temas', nombre: 'Temas', normal: 45, minimo: 30 }, { id: 'pr-mapa', nombre: 'Mapa', normal: 30, minimo: 25 }, { id: 'pr-orden', nombre: 'Departamentos', normal: 25, minimo: 15 }],
    listas: [{ id: 'temas', nombre: 'Los temas' }] } },
  { id: 'simple', nombre: 'Simple', carga: () => import('./publico/simple.js') }];"""
#: Con un punto de más o de menos: los rellenos de cada sección no se reparten.
NORMAL = pytest.approx({"pr-temas": 45, "pr-mapa": 30, "pr-orden": 25}, abs=1)
MODULO = """import { html } from '../../lib/dom.js';
const TEMAS = [{ id: 'vias', titulo: 'Vías', gravedad: 2 }, { id: 'precio', titulo: 'Precio', gravedad: 1 }, { id: 'clima', titulo: 'Clima', gravedad: 0 }, { id: 'gas', titulo: 'Gas', gravedad: null }];
export function montar(caja, { vista }) {
  let precio = 1, mas = [], sin = '', calla = false;
  vista.dibuja(caja, ({ visibles }) => {
    const { son, pie } = calla ? { son: [], pie: '' } : visibles('temas', [...TEMAS, ...mas].filter((t) => t.id !== sin).map((t) => (t.id === 'precio' ? { ...t, gravedad: precio } : t)));
    return {
      'pr-temas': { cuerpo: html`<ul class="tb-temas">${son.map((t) => html`<li class="tb-tema" data-prueba="${t.id}">${t.titulo}</li>`)}</ul>${pie}`, rango: 3, resumen: () => [['4', 'temas'], ['1', 'en rojo', true]] },
      'pr-mapa': { cuerpo: html`<div class="tb-mapa-y">mapa</div>`, resumen: () => [['24', 'departamentos']] },
      'pr-orden': { cuerpo: html`<div class="tb-bloques">orden</div>`, resumen: () => [['Loreto', 'el peor']] },
    };
  });
  globalThis.muchos = (n) => { mas = Array.from({ length: n }, (_, k) => ({ id: `t${k}`, titulo: `Tema ${k}`, gravedad: 0 })); vista.otraVez(); };
  globalThis.sinTema = (id) => { sin = id; vista.otraVez(); };
  globalThis.sinLista = (si) => { calla = si; vista.otraVez(); };
  globalThis.pon = (n) => { precio = n; vista.otraVez(); };
}"""


def test_lo_que_se_guarda_de_cada_pantalla_con_node():
    r = subprocess.run([_need_node(), "--test", str(JS / "tablero-pantallas-suyas.test.mjs")], capture_output=True, text=True, timeout=120, check=False)
    assert r.returncode == 0 and "# fail 0" in r.stdout and "# skipped 0" in r.stdout, r.stdout[-4000:] + r.stderr[-1000:]


@pytest.fixture
def abre(browser, sitio):  # noqa: F811
    """abre(ruta, …) → (página, fallas de la página)."""
    contextos = []

    def _abre(ruta="#/publico/prueba", sesion=False, ancho=1366, alto=768, guardado=None, lista="temas"):
        ctx = browser.new_context(viewport={"width": ancho, "height": alto}, locale="es-PE")
        contextos.append(ctx)
        page, fallas = ctx.new_page(), []
        page.on("pageerror", lambda e: fallas.append(str(e)))
        # ``../data/`` lo construye el robot y aquí no está: eso no es de esta pantalla.
        page.on("console", lambda m: fallas.append(m.text) if m.type == "error" and "/me" not in m.location["url"] and "/data/" not in m.text + m.location["url"] else None)
        page.clock.install(time=AHORA)
        if guardado:
            page.add_init_script(f"if (!sessionStorage.ya) {{ sessionStorage.ya = 1; localStorage.setItem('{CLAVE}', {json.dumps(json.dumps(guardado))}); }}")
        page.route("**/api/tablero/**", Api(EJEMPLOS, sesion).atiende)
        page.route("**/tablero/*/*.json", documentos_publicos)
        page.route("**/tablero/subpestanas.js", lambda r: r.fulfill(content_type="text/javascript", body=REGISTRO.replace("id: 'temas'", f"id: '{lista}'")))
        page.route("**/tablero/publico/prueba.js", lambda r: r.fulfill(content_type="text/javascript", body=MODULO.replace("visibles('temas'", f"visibles('{lista}'")))
        page.route("**/tablero/publico/simple.js", lambda r: r.fulfill(content_type="text/javascript", body="export const montar = (caja, x) => { caja.textContent = `sin vista: ${'vista' in x}`; };"))
        page.goto(f"{sitio}/tablero/{ruta}")
        return page, fallas

    yield _abre
    for ctx in contextos:
        ctx.close()


def _anchos(page) -> dict:
    """Partes de 100 de cada sección abierta, medidas en la página."""
    son = page.evaluate("() => [...document.querySelectorAll('#publica .tb-cols > .tb-panel:not(.tb-plegada)')].map((e) => [e.dataset.seccion, e.getBoundingClientRect().width])")
    todo = sum(n for _, n in son)
    return {i: round(n / todo * 100) for i, n in son}


def _guardado(page) -> dict:
    return json.loads(page.evaluate(f"localStorage.getItem('{CLAVE}')") or "{}")


def _arrastra(page, cual: str, dx: int):
    caja = page.locator(f'#publica [data-borde="{cual}"]').bounding_box()
    x, y = caja["x"] + caja["width"] / 2, caja["y"] + caja["height"] / 2
    page.mouse.move(x, y)
    page.mouse.down()
    page.mouse.move(x + dx, y, steps=6)
    page.mouse.up()


def _temas(page) -> list[str]:
    return page.locator("#publica [data-prueba]").all_inner_texts()


@pytest.mark.browser
def test_arrastrar_y_las_flechas_cambian_el_ancho_queda_al_recargar_y_no_toca_la_otra_pantalla(abre):
    page, fallas = abre()
    page.locator("#publica [data-borde]").first.wait_for()
    assert _anchos(page) == NORMAL
    _arrastra(page, "pr-temas:pr-mapa", -120)
    movido = _anchos(page)
    assert movido["pr-temas"] < 40 and movido["pr-orden"] == 25
    page.locator('#publica [data-borde="pr-mapa:pr-orden"]').press("ArrowRight")
    con_flecha = _anchos(page)
    assert con_flecha["pr-mapa"] == movido["pr-mapa"] + 2
    assert page.evaluate("document.activeElement.dataset.borde") == "pr-mapa:pr-orden", "el foco sigue en el borde"
    page.reload()
    page.locator("#publica [data-borde]").first.wait_for()
    assert _anchos(page) == con_flecha
    assert (_guardado(page)["anchos"], list(_guardado(page)["pantallas"])) == ({}, ["prueba"])
    assert fallas == []


@pytest.mark.browser
def test_ninguna_baja_de_su_minimo_y_con_doble_clic_vuelven_al_normal(abre):
    page, _ = abre()
    _arrastra(page, "pr-temas:pr-mapa", -900)
    assert _anchos(page)["pr-temas"] == 30, "no baja de su mínimo"
    page.locator('#publica [data-borde="pr-temas:pr-mapa"]').dblclick()
    assert _anchos(page) == NORMAL
    assert page.evaluate(f"localStorage.getItem('{CLAVE}')") is None


@pytest.mark.browser
def test_se_pliega_dice_lo_suyo_y_siempre_queda_una_abierta(abre):
    page, _ = abre()
    for cual in ("pr-temas", "pr-mapa"):
        page.click(f'#publica [data-pliega="{cual}"]')
        assert page.evaluate("document.activeElement.dataset.pliega") == cual
    assert page.locator("#publica .tb-plegada").count() == 2 and page.get_by_text("1 en rojo").locator("visible=true").count() == 1, "la tira angosta también lo dice, a la vista"
    assert page.locator('#publica [data-seccion="pr-temas"] .tb-luz-3 >> visible=true').count() == 1
    assert page.get_by_text("24 departamentos").locator("visible=true").count() == 1, "sin alerta, su primer dato"
    assert page.locator('#publica [data-seccion="pr-orden"] [data-pliega]').count() == 0, "la última no se pliega"
    assert page.locator("[data-vista-suya]").inner_text() == "Vista personal: 2 plegadas"
    page.click('#publica [data-pliega="pr-temas"]')
    assert page.locator("#publica .tb-plegada").count() == 1


@pytest.mark.browser
def test_la_ventana_ordena_y_quita_menos_lo_rojo_y_lo_que_no_tiene_dato(abre):
    page, fallas = abre()
    page.click("#publica [data-personalizar=boton]")
    assert page.locator("#personalizar h2").inner_text() == "Personalizar «Prueba»"
    page.click('[data-mueve="temas:clima:-1"]')
    assert _temas(page) == ["Vías", "Clima", "Precio", "Gas"]
    page.uncheck('[data-casilla="temas:clima"]')
    page.uncheck('[data-casilla="temas:vias"]')
    page.uncheck('[data-casilla="temas:gas"]')
    assert _temas(page) == ["Vías", "Precio", "Gas"], "lo rojo y lo que no tiene dato no se van"
    assert "Fuera de su vista: Clima" in page.locator("#publica .tb-otros").inner_text()
    assert fallas == []


def _lo_demas(page) -> tuple:
    """Lo guardado de «Cómo amaneció», el estilo y lo de las pantallas aparte."""
    g = _guardado(page)
    return g["plegadas"], g["estilo"], g["pantallas"]


@pytest.mark.browser
def test_la_ventana_deshace_y_vuelve_sin_tocar_lo_de_como_amanecio(abre):
    page, fallas = abre(guardado={"v": 1, "orden": {}, "plegadas": ["mapa"], "ocultos": {}, "estilo": "prensa"})
    page.click("#publica [data-personalizar=boton]")
    page.click('[data-mueve="temas:clima:-1"]')
    page.click('[data-mueve="secciones:pr-orden:-1"]')
    page.click('[data-ensancha="pr-temas:5"]')
    assert list(_anchos(page)) == ["pr-temas", "pr-orden", "pr-mapa"] and _anchos(page)["pr-temas"] == 50
    page.locator('[data-reparto="solo-pr-mapa"]').check()
    assert list(_anchos(page)) == ["pr-mapa"]
    page.click("[data-deshacer]")
    assert (_temas(page), list(_anchos(page))) == (["Vías", "Precio", "Clima", "Gas"], ["pr-temas", "pr-mapa", "pr-orden"])
    assert _lo_demas(page) == (["mapa"], "prensa", {})
    page.locator('[data-casilla="plegadas:pr-mapa"]').check()
    page.click("[data-siempre]")
    assert page.locator("#publica .tb-plegada").count() == 0
    assert _lo_demas(page) == (["mapa"], "actual", {}), "vuelve lo suyo y el aspecto, que es de todas"
    page.click("[data-listo]")
    assert page.evaluate("document.activeElement.closest('#publica') !== null && document.activeElement.dataset.personalizar === 'boton'")
    assert fallas == []


@pytest.mark.browser
def test_lo_quitado_vuelve_si_empeora_tambien_despues_de_haber_mejorado(abre):
    page, _ = abre()
    page.click("#publica [data-personalizar=boton]")
    page.uncheck('[data-casilla="temas:precio"]')
    page.click("[data-listo]")
    assert "Precio" not in _temas(page)
    page.evaluate("pon(0)")
    assert "Precio" not in _temas(page)
    page.evaluate("pon(1)")
    assert "Precio" in _temas(page), "se quitó en amarillo, bajó a verde y volvió a subir"
    page.evaluate("pon(0)")
    page.click("#publica [data-muestra=temas]")
    assert "Precio" in _temas(page) and page.locator("#publica .tb-otros").count() == 0


@pytest.mark.browser
def test_con_sesion_cada_pantalla_guarda_lo_suyo_y_al_ir_y_volver_no_se_mezclan(abre):
    page, fallas = abre("#/", sesion=True)
    page.locator("#pantallas [data-pliega=mapa]").click()
    page.evaluate("location.hash = '#/publico/prueba'")
    page.click('#publica [data-pliega="pr-orden"]')
    page.evaluate("location.hash = '#/publico/simple'")
    page.get_by_text("sin vista: false").wait_for()
    assert page.locator("#publica [data-personalizar]").count() == 0, "una que no declara secciones queda como estaba"
    page.evaluate("location.hash = '#/'")
    page.locator('#pantallas .tb-plegada[data-seccion="mapa"]').wait_for()
    page.click("#pantallas [data-personalizar=boton]")
    assert "Cómo amaneció" in page.locator("#personalizar h2").inner_text(), "la ventana vuelve a ser la de esa pantalla"
    page.click("[data-siempre]")
    assert _guardado(page)["plegadas"] == [] and _guardado(page)["pantallas"] == {"prueba": {"plegadas": ["pr-orden"]}}
    assert fallas == []


@pytest.mark.browser
def test_al_salir_y_volver_la_ventana_es_la_de_cada_una_y_un_toque_cuenta_una_vez(abre):
    """Si la pantalla que se dejó siguiera oyendo, un toque plegaría y abriría."""
    page, _ = abre(sesion=True)
    page.locator("#publica .tb-cols").wait_for()
    page.evaluate("location.hash = '#/'")
    page.click("#pantallas [data-personalizar=boton]")
    assert "Cómo amaneció" in page.locator("#personalizar h2").inner_text()
    page.click("[data-listo]")
    page.evaluate("location.hash = '#/publico/prueba'")
    page.click('#publica [data-pliega="pr-mapa"]')
    assert page.locator("#publica .tb-plegada").count() == 1


@pytest.mark.browser
def test_el_estilo_cambia_al_momento_aunque_no_haya_datos_de_las_pantallas_con_cuenta(abre):
    """Sin sesión no hay vista que dibujar, y era ese dibujo el que ponía el estilo."""
    page, _ = abre()
    page.click("#publica [data-personalizar=boton]")
    page.locator('[data-estilo="prensa"]').check()
    assert page.evaluate("document.documentElement.dataset.estilo") == "prensa"
    page.evaluate(f"localStorage.removeItem('{CLAVE}'); dispatchEvent(new StorageEvent('storage', {{ key: '{CLAVE}' }}))")
    assert page.evaluate("document.documentElement.dataset.estilo") != "prensa", "también si lo cambió otra pestaña"


@pytest.mark.browser
def test_una_lista_larga_se_corre_dentro_de_su_seccion_y_la_pagina_no_crece(abre):
    page, _ = abre()
    page.locator("#publica .tb-cols").wait_for()
    page.evaluate("muchos(60)")
    pagina, lista = page.evaluate("() => { const l = document.querySelector('#publica .tb-temas'); return [document.documentElement.scrollHeight - innerHeight, l.scrollHeight - l.clientHeight]; }")
    assert pagina <= 0 < lista


def _abre_ventana(page):
    page.click("#publica [data-personalizar=boton]")


@pytest.mark.browser
def test_lo_que_pasa_a_rojo_va_primero_en_un_orden_propio_tambien_si_su_fuente_calla(abre):
    page, _ = abre()
    _abre_ventana(page)
    page.click('[data-mueve="temas:gas:-1"]')
    page.click('[data-mueve="temas:gas:-1"]')
    assert _temas(page) == ["Vías", "Gas", "Precio", "Clima"]
    page.click('[data-mueve="temas:precio:1"]')
    page.evaluate("pon(2)")
    assert _temas(page) == ["Vías", "Precio", "Gas", "Clima"], "estaba último"
    page.evaluate("pon(null)")
    assert _temas(page) == ["Vías", "Precio", "Gas", "Clima"], "estuvo en rojo y dejó de informar"
    page.evaluate("pon(1)")
    assert _temas(page) == ["Vías", "Gas", "Clima", "Precio"]


@pytest.mark.browser
def test_mostrar_todo_de_esta_pantalla_no_toca_como_amanecio(abre):
    """El botón sale de la página al tocarlo, y así no se sabía que era de lo público."""
    page, fallas = abre(sesion=True, guardado={"v": 1, "orden": {}, "plegadas": [], "ocultos": {"bloques": {"fuerza-laboral": 0}}, "pantallas": {"prueba": {"ocultos": {"bloques": {"clima": 0}}}}}, lista="bloques")
    page.click("#publica [data-muestra=bloques]")
    assert "Clima" in _temas(page)
    assert _guardado(page)["ocultos"] == {"bloques": {"fuerza-laboral": 0}} and fallas == []


@pytest.mark.browser
def test_una_lista_de_mas_de_cien_se_ordena_y_queda_al_recargar(abre):
    page, _ = abre()
    page.locator("#publica .tb-cols").wait_for()
    page.evaluate("muchos(150)")
    _abre_ventana(page)
    page.click('[data-mueve="temas:clima:-1"]')
    page.reload()
    page.locator("#publica .tb-cols").wait_for()
    page.evaluate("muchos(150)")
    assert _temas(page)[:3] == ["Vías", "Clima", "Precio"]
    assert "No se pudo leer" not in page.locator("[data-vista-suya]").inner_text()


@pytest.mark.browser
def test_lo_que_al_recargar_no_se_leeria_no_se_guarda_y_se_dice(abre):
    page, _ = abre(guardado={"v": 1, "orden": {}, "plegadas": [], "ocultos": {}, "pantallas": {"prueba": {"plegadas": ["pr-mapa"]}}})
    page.locator("#publica .tb-cols").wait_for()
    page.evaluate("muchos(2100)")
    _abre_ventana(page)
    page.click('[data-mueve="temas:clima:-1"]')
    page.clock.run_for(1000)
    assert "No se cambió" in page.locator("#personalizar [role=status]").inner_text()
    assert _guardado(page)["pantallas"] == {"prueba": {"plegadas": ["pr-mapa"]}}


@pytest.mark.browser
def test_ensanchar_parte_de_los_anchos_que_dejo_la_otra_pestana(abre):
    page, _ = abre()
    _abre_ventana(page)
    otra = {"v": 1, "orden": {}, "plegadas": [], "ocultos": {}, "pantallas": {"prueba": {"anchos": {"pr-temas": 35, "pr-mapa": 25, "pr-orden": 40}}}}
    page.evaluate("([k, x]) => localStorage.setItem(k, JSON.stringify(x))", [CLAVE, otra])  # sin su aviso: todavía viene en camino
    page.click('[data-ensancha="pr-temas:5"]')
    assert _anchos(page) == pytest.approx({"pr-temas": 35, "pr-mapa": 25, "pr-orden": 40}, abs=1), "Mapa ya está en su mínimo y no cede"


@pytest.mark.browser
@pytest.mark.parametrize("como", ["raton", "flecha"])
def test_mover_un_borde_parte_de_los_anchos_que_dejo_la_otra_pestana(abre, como):
    """La otra dejó «Departamentos» en 40; aquí se corre 5 el borde entre los otros dos."""
    page, _ = abre()
    page.locator("#publica [data-borde]").first.wait_for()
    otra = {"v": 1, "orden": {}, "plegadas": [], "ocultos": {}, "pantallas": {"prueba": {"anchos": {"pr-temas": 30, "pr-mapa": 30, "pr-orden": 40}}}}
    page.evaluate("([k, x]) => localStorage.setItem(k, JSON.stringify(x))", [CLAVE, otra])
    if como == "raton":
        _arrastra(page, "pr-temas:pr-mapa", 60)
    else:
        page.locator('#publica [data-borde="pr-temas:pr-mapa"]').press("ArrowRight")
    queda = _anchos(page)
    assert queda["pr-orden"] == pytest.approx(40, abs=1) and 31 <= queda["pr-temas"] <= 35


@pytest.mark.browser
def test_la_ventana_abierta_deja_de_nombrar_una_lista_que_ya_no_esta(abre):
    page, fallas = abre()
    _abre_ventana(page)
    page.evaluate("sinLista(true)")
    assert page.locator('#personalizar [data-casilla^="temas:"]').count() == 0
    page.evaluate("sinLista(false)")
    page.uncheck('[data-casilla="temas:clima"]')
    assert "Clima" not in _temas(page) and fallas == []


@pytest.mark.browser
def test_deshacer_devuelve_un_tema_quitado_aunque_su_nivel_haya_bajado_con_la_ventana_abierta(abre):
    page, _ = abre()
    _abre_ventana(page)
    page.uncheck('[data-casilla="temas:precio"]')
    page.evaluate("pon(0)")
    assert "Precio" not in _temas(page)
    page.click("[data-deshacer]")
    assert "Precio" in _temas(page)


@pytest.mark.browser
def test_la_ventana_abierta_sigue_a_la_lista(abre):
    page, fallas = abre()
    _abre_ventana(page)
    page.evaluate("sinTema('precio')")
    assert page.locator('[data-casilla="temas:precio"]').count() == 0
    page.evaluate("sinTema('')")
    page.uncheck('[data-casilla="temas:precio"]')
    assert "Precio" not in _temas(page) and fallas == []


@pytest.mark.browser
def test_el_boton_no_cuenta_como_quitado_lo_que_se_sigue_viendo(abre):
    page, _ = abre()
    _abre_ventana(page)
    page.uncheck('[data-casilla="temas:vias"]')
    assert page.locator("[data-vista-suya]").inner_text() == ""
    page.uncheck('[data-casilla="temas:clima"]')
    assert page.locator("[data-vista-suya]").inner_text() == "Vista personal: 1 quitado"


@pytest.mark.browser
def test_plegar_con_enter_desde_el_borde_deja_el_foco_en_la_que_se_plego(abre):
    page, _ = abre()
    page.locator('#publica [data-borde="pr-temas:pr-mapa"]').press("Enter")
    assert page.evaluate("document.activeElement.dataset.pliega") == "pr-temas"


@pytest.mark.browser
def test_en_papel_sale_la_de_siempre_y_otra_pestana_se_entera(abre):
    page, _ = abre()
    page.click('#publica [data-pliega="pr-mapa"]')
    page.evaluate("dispatchEvent(new Event('beforeprint'))")
    assert page.locator("#publica .tb-plegada").count() == 0 and page.locator("#publica [data-pliega]").count() == 0
    page.evaluate("dispatchEvent(new Event('afterprint'))")
    assert page.locator("#publica .tb-plegada").count() == 1
    page.evaluate(f"localStorage.removeItem('{CLAVE}'); dispatchEvent(new StorageEvent('storage', {{ key: '{CLAVE}' }}))")
    assert page.locator("#publica .tb-plegada").count() == 0


@pytest.mark.browser
@pytest.mark.parametrize("ancho, alto", [(1920, 1080), (1366, 768), (390, 844)])
def test_no_se_corre_de_lado_y_en_un_telefono_va_una_debajo_de_otra(abre, ancho, alto):
    page, fallas = abre(ancho=ancho, alto=alto)
    page.locator('#publica [data-seccion="pr-orden"]').wait_for()
    assert page.evaluate("document.documentElement.scrollWidth - innerWidth") <= 0
    lados = page.evaluate("() => new Set([...document.querySelectorAll('#publica .tb-panel')].map((e) => Math.round(e.getBoundingClientRect().left))).size")
    bordes = page.locator("#publica [data-borde] >> visible=true").count()
    assert (lados, bordes) == ((1, 0) if ancho == 390 else (3, 2))
    assert fallas == []
