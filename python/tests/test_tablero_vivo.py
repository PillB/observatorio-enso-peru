"""Las pantallas mientras pasa el tiempo: un servidor que se cuelga, una sesión que termina, una salida que no se confirma y
el redibujo de cada minuto. La lógica se prueba con ``tablero-vivo.test.mjs``; aquí, lo que solo se ve en un navegador.
"""

from __future__ import annotations

import copy
import re
from datetime import timedelta

import pytest
from test_tablero_pantallas import (  # noqa: F401
    AHORA,
    DESBORDES,
    EJEMPLOS,
    _lleno,
    _textos_reales,
    abre,
    sitio,
)

expect = pytest.importorskip("playwright.sync_api").expect
pytestmark = pytest.mark.browser

MARCA = "localStorage.getItem('salida-pendiente-tablero')"
A_LA_VISTA = "e => { const r = e.getBoundingClientRect(); return r.top >= 0 && r.bottom <= innerHeight && r.left >= 0 && r.right <= innerWidth; }"


# --- Un servidor que se cuelga ----------------------------------------------------------------------------------------

def test_sin_respuesta_sale_el_ingreso_y_despues_el_error(abre, sitio):  # noqa: F811
    page, api = abre()
    api.falla = "cuelga"
    page.goto(f"{sitio}/tablero/?otra")
    page.clock.run_for(2_100)
    expect(page.locator("#ingreso")).to_be_visible()
    expect(page.locator("#ingreso-motivo")).to_contain_text("tarda en responder")
    page.clock.run_for(20_000)
    expect(page.locator("#ingreso-error")).to_contain_text("no responde")
    api.falla = None
    page.clock.run_for(61_000)
    page.locator("[data-pantalla='1']:visible").wait_for()


def test_ingresar_avisa_que_esta_en_eso_y_no_se_manda_tres_veces(abre):  # noqa: F811
    page, api = abre(sesion=False)
    api.falla = "cuelga"
    page.fill("#usuario", "jefatura")
    page.fill("#clave", "clave-de-prueba-1")
    boton = page.locator("#ingreso-form button")
    boton.click()
    expect(boton).to_have_text("Ingresando…")
    expect(boton).to_be_disabled()
    page.press("#clave", "Enter")
    page.press("#clave", "Enter")
    assert api.pedidos.count("login") == 1
    page.clock.run_for(20_000)
    expect(page.locator("#ingreso-error")).to_have_text("El servidor no responde. Vuelva a intentar en un minuto.")
    expect(boton).to_be_enabled()
    expect(boton).to_have_text("Ingresar")


def test_las_estaciones_colgadas_no_frenan_el_primer_dibujo(abre, sitio):  # noqa: F811
    page, _ = abre()
    page.route("**/estaciones.json", lambda route: None)
    page.goto(f"{sitio}/tablero/?otra")
    page.locator("[data-pantalla='1'] .tb-temas:visible").first.wait_for()


# --- La edad de lo que se ve --------------------------------------------------------------------------------------------

def _su_hora(page, tema) -> str:
    """La hora de la lluvia se lee al abrir su tema, y no en la tarjeta."""
    tema.locator("[data-tema]").click()
    dice = page.locator("#detalle [data-kpi='lluvia'] .tb-hora").inner_text()
    page.keyboard.press("Escape")
    expect(page.locator("#detalle")).to_be_hidden()
    return dice


def test_sin_sesion_ni_datos_nuevos_lo_de_ayer_no_pasa_por_lo_de_hoy(abre):  # noqa: F811
    docs = copy.deepcopy(EJEMPLOS)
    for f in docs["externo"]["fuentes"]:
        f["maxAtrasoHoras"] = 3
    page, api = abre(docs)
    tema = page.locator(".tb-tema", has=page.locator("[data-tema='inundacion']"))
    chip, lluvia = tema.locator(".tb-tema-cab button[data-explica]"), tema.locator(".tb-kpi[data-explica^='lluvia']")
    expect(chip).to_contain_text("Rojo")
    assert lluvia.locator("b").inner_text() == "2" and _su_hora(page, tema) == "07:00"
    api.sesion = False
    page.clock.run_for(61_000)
    expect(page.locator(".tb-avisos")).to_contain_text("venció")
    page.clock.fast_forward("18:02:00")  # el servidor de mentira da siempre la misma hora: el equipo queda un minuto adelantado
    expect(chip).to_contain_text("Atrasado")
    expect(tema.locator(".tb-r3, .tb-r2")).to_have_count(0)  # tampoco queda el naranja de ayer en lo que se agrega debajo
    expect(lluvia.locator("b")).to_have_text("s/d")
    expect(lluvia).to_contain_text("Decía 2; no llegó otro")
    assert _su_hora(page, tema) == "ayer 07:00"
    expect(page.locator(".tb-avisos")).to_contain_text("No llega nada nuevo desde hace 18 h")
    expect(page.locator(".tb-franja")).to_contain_text("ayer 07:00")


def test_el_papel_lleva_la_hora_en_que_se_imprime(abre):  # noqa: F811
    page, _ = abre()
    page.clock.set_system_time(AHORA + timedelta(hours=20))  # sin que corra ningún turno: solo imprimir puede ponerla al día
    page.evaluate("dispatchEvent(new Event('beforeprint'))")
    papel = page.locator("[data-pantalla='1'] .tb-papel").text_content()
    assert "Impreso el 5 ene de 2027 a las 03:10" in papel
    assert "ayer 07:00" in page.locator(".tb-franja").inner_text()


# --- Salir --------------------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("falla, tarda", [(503, 0), ("red", 0), ("cuelga", 20_000)])
def test_si_el_servidor_no_cierra_la_sesion_recargar_no_la_devuelve(abre, sitio, falla, tarda):  # noqa: F811
    page, api = abre()
    api.falla = falla
    page.get_by_role("button", name="Salir").click()
    expect(page.locator("#ingreso")).to_be_visible()
    assert page.locator("#pantallas").inner_html() == ""  # lo interno se oculta antes de que el servidor conteste
    page.clock.run_for(tarda)
    expect(page.locator("#ingreso-motivo")).to_contain_text("No se pudo cerrar la sesión en el servidor")
    assert page.evaluate(MARCA) == "1"
    api.pedidos.clear()
    page.goto(f"{sitio}/tablero/?otra")
    page.clock.run_for(tarda)
    expect(page.locator("#ingreso-motivo")).to_contain_text("No se pudo cerrar la sesión en el servidor")
    assert api.pedidos == ["logout"], "no se pregunta por la sesión antes de cerrarla"
    api.falla = None
    page.clock.run_for(61_000 - tarda)  # en un televisor nadie aprieta nada
    expect(page.locator("#ingreso-motivo")).to_contain_text("Sesión cerrada. ")  # el aviso de pendiente también nombra «Sesión cerrada»
    assert page.evaluate(MARCA) is None
    assert page.locator("#pantallas").is_hidden()


def test_ingresar_con_una_salida_pendiente_la_reemplaza(abre):  # noqa: F811
    page, api = abre()
    api.falla = 503
    page.get_by_role("button", name="Salir").click()
    expect(page.locator("#ingreso-motivo")).to_contain_text("No se pudo cerrar")
    api.falla = None
    page.fill("#usuario", "jefatura")
    page.fill("#clave", "clave-de-prueba-1")
    page.press("#clave", "Enter")
    page.locator("[data-pantalla='1']:visible").wait_for()
    assert page.evaluate(MARCA) is None
    cierres = api.pedidos.count("logout")
    page.clock.run_for(61_000)
    assert api.pedidos.count("logout") == cierres


def test_quien_solo_carga_recibe_un_enlace_a_la_consola(abre, sitio):  # noqa: F811
    page, _ = abre(sesion=False)
    page.route("**/api/tablero/login", lambda r: r.fulfill(json={"usuario": "canales1", "veTablero": False}))
    page.fill("#usuario", "canales1")
    page.fill("#clave", "clave-de-prueba-1")
    page.press("#clave", "Enter")
    enlace = page.locator("#ingreso-error a")
    expect(enlace).to_be_visible()
    assert enlace.evaluate("a => a.href") == f"{sitio}/admin/tablero.html"


# --- El teléfono --------------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("ancho", [390, 320])
def test_en_el_telefono_cada_casilla_de_lluvia_dice_su_dia(abre, ancho):  # noqa: F811
    page, _ = abre(_lleno(), "#/viene", ancho=ancho, alto=844)
    dias = ["hoy", "mar 5", "mié 6", "jue 7", "vie 8", "sáb 9", "dom 10", "lun 11"]
    assert page.evaluate("document.documentElement.scrollWidth") <= ancho
    page.locator("[data-tabla]").click()
    fila = page.locator("#detalle .tb-lluvia tbody tr").first
    assert fila.locator(".tb-dia:visible").all_inner_texts() == dias
    assert fila.locator(".tb-prob").evaluate_all("l => l.filter((e) => e.scrollWidth > e.clientWidth).length") == 0
    assert page.evaluate("document.documentElement.scrollWidth") <= ancho


def test_en_el_escritorio_el_dia_va_solo_en_la_cabecera(abre):  # noqa: F811
    page, _ = abre(_lleno(), "#/viene")
    page.locator("[data-tabla]").click()
    assert page.locator(".tb-dia:visible").count() == 0
    assert "mar 5" in page.locator(".tb-lluvia thead").inner_text()


@pytest.mark.parametrize("ancho, alto", [(390, 844), (320, 640)])
def test_en_el_telefono_elegir_un_tema_deja_su_titulo_a_la_vista(abre, ancho, alto):  # noqa: F811
    page, _ = abre(_lleno(), "#/detalle", ancho=ancho, alto=alto)
    assert page.locator("#t-detalle").evaluate(A_LA_VISTA), "al abrir el detalle"
    for tema, titulo in (("rios", "Ríos y embalses"), ("medida", "Medidas de corto, mediano y largo plazo"), ("inspeccion", "Inspecciones y pendientes")):
        page.evaluate("t => document.querySelector(`.tb-sub a[href='#/detalle/${t}']`).click()", tema)
        expect(page.locator("#t-detalle")).to_have_text(titulo)
        assert page.locator("#t-detalle").evaluate(A_LA_VISTA), tema
        assert page.locator(".tb-sub [aria-current]").evaluate(A_LA_VISTA), f"{tema}: su botón"
    assert page.evaluate("document.documentElement.scrollWidth") <= ancho


# --- Redibujar cada minuto -----------------------------------------------------------------------------------------------

def _con_distritos() -> dict:
    docs = copy.deepcopy(EJEMPLOS)
    base = next(i for i in docs["externo"]["indicadores"] if i["id"] == "aviso-lluvia:20")
    docs["externo"]["indicadores"] += [
        {**base, "id": f"aviso-lluvia:{k}", "ambito": {"nivel": "distrito", "codigo": str(k), "nombre": f"Distrito {k}"}} for k in range(200101, 200201)]
    return docs


def test_el_minuto_no_cierra_lo_abierto_ni_mueve_la_pagina(abre):  # noqa: F811
    page, api = abre(_con_distritos(), "#/detalle/lluvia", ancho=320, alto=640)
    page.locator("summary").click()
    page.evaluate("scrollTo(0, 1500); getSelection().selectAllChildren(document.querySelector('.tb-resto tbody th'))")
    visto = "[document.querySelector('.tb-resto').open, scrollY, String(getSelection()), document.activeElement.tagName]"
    antes = page.evaluate(visto)
    assert antes[0] is True and antes[1] == 1500 and antes[2].startswith("Distrito") and antes[3] == "SUMMARY"
    api.docs["externo"]["corte"] = "2027-01-04T12:05:00Z"  # algo cambia: la franja de arriba
    page.clock.run_for(61_000)
    expect(page.locator(".tb-franja")).to_contain_text("07:05")
    assert page.evaluate(visto) == antes


def test_el_minuto_no_devuelve_al_comienzo_una_tabla_que_se_corrio_a_un_lado(abre):  # noqa: F811
    """En el teléfono los lugares van en fichas y ya no se corren; las tablas de «Frente interno», todavía sí."""
    page, api = abre(_con_distritos(), "#/detalle/continuidad", ancho=320, alto=640)
    corrida = "document.querySelector('.tb-detalle').scrollLeft"
    page.evaluate(f"{corrida} = 60")
    assert page.evaluate(corrida) == 60
    api.docs["externo"]["corte"] = "2027-01-04T12:05:00Z"
    page.clock.run_for(61_000)
    expect(page.locator(".tb-franja")).to_contain_text("07:05")
    assert page.evaluate(corrida) == 60


def test_elegir_un_tema_con_teclado_no_pierde_el_foco(abre):  # noqa: F811
    page, _ = abre(ruta="#/detalle/lluvia")
    page.focus(".tb-sub a[href='#/detalle/rios']")
    page.keyboard.press("Enter")
    expect(page.locator("#t-detalle")).to_have_text("Ríos y embalses")
    assert page.evaluate("document.activeElement.getAttribute('href')") == "#/detalle/rios"
    page.keyboard.press("Tab")
    assert page.evaluate("document.activeElement.getAttribute('href')") == "#/detalle/quebradas"


# --- Las listas detrás de un número ---------------------------------------------------------------------------------------

def test_los_numeros_de_la_franja_abren_cuales_son_y_salen_en_el_papel(abre):  # noqa: F811
    page, _ = abre()
    page.get_by_role("button", name="3 de 5").click()
    ventana = page.locator("#detalle")
    assert ventana.locator("tbody th").first.inner_text().startswith("CDC Perú")
    assert "21 días" in ventana.locator("tbody tr").first.inner_text() and "Salud" in ventana.locator("tbody tr").first.inner_text()
    assert ventana.locator("tbody tr").count() == 5
    assert ventana.locator(".tb-dialogo-cab .tb-ejemplo").inner_text() == "Datos de ejemplo"
    page.keyboard.press("Escape")
    page.click("[data-vencidos]")
    assert "Agencia de ejemplo 3" in ventana.inner_text() and "12 h" in ventana.inner_text()
    page.keyboard.press("Escape")
    page.emulate_media(media="print")
    for papel in page.locator(".tb-papel:visible").all_inner_texts():
        assert "Corte externo 07:00 · Fuentes al día 3 de 5 · Datos internos vencidos 1" in papel


def test_por_verificar_abre_todas_las_que_cuenta(abre):  # noqa: F811
    docs = _lleno()
    sede = next(r for r in docs["interno"]["registros"] if r["id"] == "sede:DEMO-03")
    docs["interno"]["registros"] += [{**sede, "id": f"sede:DEMO-{k}", "sede": f"DEMO-{k}", "nombre": f"Agencia de ejemplo {k}", "ubigeo": f"{k}0101"} for k in range(10, 16)]
    page, _ = abre(docs)
    boton = page.locator("[data-todas]")
    total = int(boton.inner_text().split()[-1])
    boton.click()
    assert page.locator("#detalle .tb-tarjeta").count() == total > 6
    assert page.locator("#detalle .tb-tarjeta h3").first.inner_text().startswith("No cuadra"), "primero lo que se contradice, después lo que falta"


def test_lo_que_hay_que_hacer_no_parece_un_enlace(abre):  # noqa: F811
    page, _ = abre()
    page.click("[data-todas]")
    color = "e => getComputedStyle(e).color"
    assert page.locator("#detalle .tb-accion").first.evaluate(color) == page.locator("#detalle .tb-tarjeta h3").first.evaluate(color)


# --- Modo sala ------------------------------------------------------------------------------------------------------------

#: Todo texto a la vista con una letra de menos de 24 px.
CHICAS = """() => {
  const malas = [], w = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
  for (let n = w.nextNode(); n; n = w.nextNode()) {
    const e = n.parentElement, r = e.getBoundingClientRect();
    if (!n.nodeValue.trim() || !r.width || !r.height || e.closest('.visually-hidden, noscript')) continue;
    if (parseFloat(getComputedStyle(e).fontSize) < 24) malas.push([e.className || e.tagName, getComputedStyle(e).fontSize, n.nodeValue.trim().slice(0, 30)]);
  }
  return malas.slice(0, 8);
}"""


def _en_sala(page) -> None:
    page.evaluate("() => { Element.prototype.requestFullscreen = () => Promise.reject(new Error('sin permiso')); }")  # el tamaño lo pone la prueba
    page.get_by_role("button", name="Modo sala").click()
    expect(page.get_by_role("button", name="Salir de sala")).to_be_visible()


@pytest.mark.parametrize("letra", ["browser", "browser_letras_anchas"])
@pytest.mark.parametrize("ruta", ["", "#/viene"])
def test_en_la_sala_todo_se_lee_de_lejos_y_entra(abre, request, letra, ruta):  # noqa: F811
    page, _ = abre(_lleno(), ruta, ancho=1920, alto=1080, nav=request.getfixturevalue(letra))
    _en_sala(page)
    assert page.evaluate(CHICAS) == []
    page.evaluate("document.querySelectorAll('.tb-nav, .tb-botones').forEach((e) => { e.hidden = true; })")  # flotan sobre la pantalla
    if ruta:
        con_dato = page.locator("[data-seccion='previstos'] .tb-kpi:has(.tb-num:not(.tb-num-sd))")
        assert con_dato.count() > 0 and all(re.search(r"Proy\. (ECMWF|SENAMHI|propia)", t) for t in con_dato.all_inner_texts())  # quién lo proyecta y para cuándo
        expect(page.get_by_text("% de probabilidad de más de 20 mm en un día")).to_be_visible()  # si no, «62» en el mapa no dice de qué es
    else:
        assert page.locator("[data-seccion='afuera'] .tb-tema:has([data-tema='sanitario']) .tb-kpi:visible").count() == 3  # el país, donde hay más y las medicinas: de lejos también se lee si alcanza la atención
        assert page.locator(".tb-bloque .tb-vencido:visible").count() == page.locator(".tb-bloque .tb-vencido").count() > 0
    assert page.evaluate(DESBORDES) == []


@pytest.mark.parametrize("letra", ["browser", "browser_letras_anchas"])
@pytest.mark.parametrize(("ancho", "alto"), [(1366, 768), (1920, 1080), (3840, 2160)])
def test_lo_que_viene_entra_en_la_sala_con_los_textos_mas_largos(abre, request, letra, ancho, alto):  # noqa: F811
    page, _ = abre(_textos_reales(), "#/viene", ancho=ancho, alto=alto, nav=request.getfixturevalue(letra))
    _en_sala(page)
    page.evaluate("document.querySelectorAll('.tb-nav, .tb-botones').forEach((e) => { e.hidden = true; })")
    assert "km de vía" in page.locator("[data-seccion='previstos']").inner_text() and "deslizamientos en naranja o rojo" in page.locator("[data-seccion='previstos']").inner_text()
    assert page.evaluate(DESBORDES) == []


def test_la_sala_recordada_no_saca_a_nadie_de_lo_publico(abre, sitio):  # noqa: F811
    page, _ = abre(sesion=False)
    page.evaluate("localStorage.setItem('tablero-sala', '1')")
    page.goto(f"{sitio}/tablero/?otra#/publico/tormentas")
    page.locator("#publica h1, #publica h2").first.wait_for()
    page.clock.run_for(65_000)
    assert page.url.endswith("#/publico/tormentas")
    assert page.evaluate("document.documentElement.className") == ""


def test_en_la_sala_los_controles_aparecen_al_mover_el_mouse(abre):  # noqa: F811
    page, _ = abre(_lleno(), ancho=1920, alto=1080)
    _en_sala(page)
    temas = page.locator("[data-seccion='afuera'] .tb-tema").all_inner_texts()
    assert len(temas) == 5
    botones = page.locator(".tb-botones")
    page.clock.run_for(5_000)
    expect(botones).to_have_css("opacity", "0")
    page.mouse.move(300, 300)
    page.mouse.move(320, 300)
    expect(botones).to_have_css("opacity", "1")
    page.evaluate("dispatchEvent(new Event('beforeprint'))")
    assert page.locator("[data-seccion='afuera'] .tb-tema").count() == 5, "la hoja impresa lleva los cinco temas"
    page.evaluate("dispatchEvent(new Event('afterprint'))")
    assert page.locator("[data-seccion='afuera'] .tb-tema").all_inner_texts() == temas
    page.reload()
    page.locator("[data-seccion='afuera'] .tb-tema").first.wait_for()
    expect(page.locator("html")).to_have_class(re.compile("tb-sala"))  # tras un corte de luz el televisor sigue en la sala
    page.get_by_role("button", name="Pausar").click()
    expect(page.locator(".tb-avisos")).to_contain_text("En pausa desde las 07:10")
    page.get_by_role("button", name="Salir de sala").click()
    expect(page.get_by_role("button", name="Modo sala")).to_be_visible()
    expect(page.locator("html")).not_to_have_class(re.compile("tb-sala"))
