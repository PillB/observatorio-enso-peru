"""La página «Tormentas» en el navegador: qué muestra, cuándo deja de mostrarlo y qué hace con los lugares de cada persona.

El documento es el ejemplo del contrato (un día inventado). Lo que la página debe decir de un punto se calcula aquí con el
lector de Python, que no comparte código con el de la página.
"""

from __future__ import annotations

import json
import re
import subprocess
from datetime import datetime, timedelta, timezone

import pytest
from test_geo_console import _need_node
from test_tablero_pantallas import (  # noqa: F401
    AHORA,
    DESBORDES,
    EJEMPLOS,
    JS,
    Api,
    _lleno,
    sitio,
)

pw = pytest.importorskip("playwright.sync_api")

DOC = EJEMPLOS["tormentas"]
PIURA = (-5.1945, -80.6328)


def test_la_logica_de_la_pagina_con_node():
    r = subprocess.run([_need_node(), "--test", "--test-reporter=tap", str(JS / "tormentas-pagina.test.mjs")], capture_output=True, text=True, timeout=120)
    assert r.returncode == 0 and "# fail 0" in r.stdout and "# skipped 0" in r.stdout, r.stdout[-4000:] + r.stderr[-1000:]


def en_malla(ventana: dict, lat: float, lon: float) -> int:
    """El valor de la celda que contiene el punto, leído del documento a mano: pares [valor, cuántas], de norte a sur."""
    import base64
    m = ventana["malla"]
    b = base64.b64decode(m["datos"])
    celdas = [v for v, n in zip(b[::2], b[1::2]) for _ in range(n)]
    return celdas[int((m["norte"] - lat) / m["paso"]) * m["columnas"] + int((lon - m["oeste"]) / m["paso"])]


@pytest.fixture
def abre(browser, sitio):  # noqa: F811
    """abre(doc) → (página, api). Falla si la página deja un error en la consola o pide algo a un tercero."""
    contextos, fallas = [], []

    def _abre(doc=DOC, ancho=1366, alto=768, radar=None, falla_en=None):
        ctx = browser.new_context(viewport={"width": ancho, "height": alto}, locale="es-PE")
        contextos.append(ctx)
        page, api = ctx.new_page(), Api({"tormentas": doc, "radar": radar}, sesion=False)
        api.falla_en = falla_en or {}
        page.pedidos = []
        page.on("pageerror", lambda e: fallas.append(str(e)))
        page.on("request", lambda r: page.pedidos.append((r.method, r.url, r.post_data)))
        page.clock.install(time=AHORA)
        api.en(page, documentos=False)
        page.goto(f"{sitio}/tablero/#/publico/tormentas")
        page.locator("[data-clase]").wait_for()
        return page, api

    yield _abre
    for ctx in contextos:
        ctx.close()
    assert fallas == []


def agrega(page, busca: str, dep: str = "20") -> str:
    """Busca un lugar en un departamento, guarda el primero y devuelve su nombre."""
    page.select_option("#to-lista-dep", dep)
    page.fill("#to-busca", busca)
    primero = page.locator("[data-agrega='0']")
    primero.wait_for()
    nombre = primero.inner_text()
    primero.click()
    return nombre


def espera_el_pedido_siguiente(page, api, tope: int = 15) -> int:
    """Avanza el reloj de minuto en minuto hasta que la página vuelve a pedir. Devuelve cuántos minutos pasaron. Más de golpe, el
    reloj de mentira también vencería el plazo de respuesta del pedido."""
    antes = api.pedidos.count("tormentas")  # el radar tiene su propio reloj
    for minutos in range(1, tope + 1):
        page.clock.run_for(60_000)
        page.wait_for_timeout(100)
        if api.pedidos.count("tormentas") > antes:
            return minutos
    raise AssertionError(f"en {tope} minutos no volvió a pedir")


@pytest.mark.browser
def test_abre_en_la_ventana_que_da_3_horas_y_sin_cuenta(abre):
    page, api = abre()
    marcada = page.locator(".to-pasos [aria-pressed='true']")
    desde = datetime.strptime(DOC["ventanas"][3]["desde"], "%Y-%m-%dT%H:%M:%SZ") - timedelta(hours=5)
    assert f"{desde:%H:%M} a" in marcada.inner_text() and "Empieza en 3 h" in marcada.inner_text()
    assert set(api.pedidos) == {"me", "tormentas", "radar"}
    assert "Datos de ejemplo" in page.locator(".to-estado").inner_text()
    assert "no un aviso oficial" in page.locator(".to-que").inner_text()


@pytest.mark.browser
def test_las_horas_van_en_orden_de_reloj_y_en_el_telefono_el_mapa_va_antes_que_los_lugares(abre):
    page, _ = abre(ancho=390, alto=844)
    assert [b.get_attribute("data-k") for b in page.locator(".to-pasos button").all()] == ["-1", "0", "1", "2", "3"]
    arriba = [page.locator(x).bounding_box()["y"] for x in (".to-titular", ".to-pasos", ".to-mapa svg", ".to-lugares", ".to-distritos", ".to-aciertos")]
    assert arriba == sorted(arriba)


@pytest.mark.browser
@pytest.mark.parametrize("ancho, alto", [(1366, 768), (390, 844)])
def test_nada_salta_cuando_llega_el_calculo(browser, sitio, ancho, alto):  # noqa: F811
    """El 29 de diciembre de 2026 la página publicada sumaba 0,87 en una computadora y 0,69 en un teléfono: el pie saltaba una pantalla
    entera al llenarse el mapa. Hasta 0,1 es «bueno» (https://web.dev/articles/cls)."""
    ctx = browser.new_context(viewport={"width": ancho, "height": alto}, locale="es-PE")
    page, api = ctx.new_page(), Api({"tormentas": DOC}, sesion=False)
    page.add_init_script("""window.saltos = 0; new PerformanceObserver((l) => l.getEntries().forEach((e) => { if (!e.hadRecentInput) window.saltos += e.value; }))
        .observe({ type: 'layout-shift', buffered: true });""")
    llega = []
    page.route("**/api/tablero/**", lambda r: llega.append(r) if r.request.url.endswith("/tormentas") else api.atiende(r))
    page.clock.set_fixed_time(AHORA)
    page.goto(f"{sitio}/tablero/#/publico/tormentas")
    page.locator(".to-aviso").first.wait_for(state="attached")
    page.wait_for_timeout(500)  # se dibuja el armazón, como con una conexión lenta
    assert len(llega) == 1 and page.locator("[data-clase]").count() == 0
    api.atiende(llega[0])
    page.locator(".to-mapa svg").wait_for()
    page.wait_for_timeout(500)
    saltos = page.evaluate("window.saltos")
    ctx.close()
    assert saltos <= 0.1, saltos


@pytest.mark.browser
def test_la_lista_va_del_distrito_mas_probable_al_menos_y_corta_en_15(abre):
    page, _ = abre()
    filas = page.locator(".to-distritos tbody tr")
    assert 0 < filas.count() <= 15
    esperadas = sorted((d["p"][3] for d in DOC["distritos"] if d["p"][3] >= 10), reverse=True)[:filas.count()]
    assert [int(t.rstrip(" %")) for t in page.locator(".to-distritos tbody td:last-child").all_inner_texts()] == esperadas


@pytest.mark.browser
@pytest.mark.parametrize("minutos, clase, con_mapa", [(45, "normal", True), (46, "demora", True), (89, "demora", True), (90, "vencido", False)])
def test_una_imagen_vieja_se_dice_y_a_los_90_minutos_se_retira_la_proyeccion(abre, minutos, clase, con_mapa):
    imagen = AHORA - timedelta(minutes=minutos)
    corre = imagen - datetime.strptime(DOC["imagen"]["hora"], "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
    page, _ = abre(_corrido(DOC, corre))
    assert page.locator("[data-clase]").get_attribute("data-clase") == clase
    assert page.locator(".to-mapa svg").count() == int(con_mapa)
    assert (page.locator(".to-distritos table").count(), page.locator(".to-titular p").count() > 0) == (int(con_mapa), con_mapa)


def _corrido(doc: dict, cuanto: timedelta) -> dict:
    """El mismo documento con todas sus horas movidas."""
    import re

    def mueve(m):
        return (datetime.strptime(m[0], "%Y-%m-%dT%H:%M:%SZ") + cuanto).strftime("%Y-%m-%dT%H:%M:%SZ")
    return json.loads(re.sub(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ", mueve, json.dumps(doc)))


@pytest.mark.browser
def test_sin_ningun_calculo_lo_dice(abre):
    page, _ = abre(None)
    assert page.locator("[data-clase]").get_attribute("data-clase") == "sin"
    assert page.locator(".to-mapa svg").count() == 0 and "Sin pronóstico por ahora" in page.locator(".to-estado").inner_text()


@pytest.mark.browser
def test_un_lugar_se_busca_se_guarda_y_dice_la_probabilidad_de_su_celda(abre):
    page, _ = abre()
    nombre = agrega(page, "hospital")
    guardado = json.loads(page.evaluate("Object.values(localStorage).find((x) => x.includes('lugares'))"))["lugares"][0]
    assert guardado["nombre"].startswith(nombre)
    p = [en_malla(v, guardado["lat"], guardado["lon"]) for v in DOC["ventanas"]]
    assert page.locator(".to-mios .to-horas b").all_inner_texts() == [f"{x} %" for x in p]
    en_riesgo = page.locator(".to-lista > p b").last.inner_text()
    assert en_riesgo == f"{int(max(p) >= 20)} de 1 con 20 % o más"  # abre con el umbral en 20 %
    page.reload()
    page.locator(".to-mios li", has_text=nombre).wait_for()


@pytest.mark.browser
def test_con_el_almacenamiento_prohibido_el_mapa_se_ve_igual(browser, sitio):  # noqa: F811
    """Con las cookies bloqueadas, Chrome lanza un error al solo nombrar localStorage."""
    ctx = browser.new_context(locale="es-PE")
    page, api, fallas = ctx.new_page(), Api({"tormentas": DOC}, sesion=False), []
    page.on("pageerror", lambda e: fallas.append(str(e)))
    page.add_init_script("Object.defineProperty(window, 'localStorage', { get() { throw new DOMException('no', 'SecurityError'); } })")
    page.clock.install(time=AHORA)
    page.route("**/api/tablero/**", api.atiende)
    page.goto(f"{sitio}/tablero/#/publico/tormentas")
    page.locator(".to-mapa svg").wait_for()
    _guarda_el_mas_probable(page)
    assert page.locator(".to-mios li").count() == 1 and "no deja guardar" in page.locator(".to-mensaje").inner_text()
    ctx.close()
    assert fallas == []


# El Tablero trae aparte el lector de avisos (traeLector en app.js), con una veintena de archivos del sitio, y en una máquina
# ocupada los últimos llegan después de dibujar la página. Pedirlo otra vez no repite la bajada: espera a la que está en curso.
ESPERA_AL_LECTOR = "() => import(new URL('../assets/js/tablero/avisos-oficiales.js', location.href)).then(() => null)"


@pytest.mark.browser
def test_los_lugares_no_salen_del_navegador(abre):
    """La lista es de quien la escribe: ningún pedido lleva el nombre, el punto ni lo que se buscó."""
    page, api = abre()
    page.evaluate(ESPERA_AL_LECTOR)
    antes = len(page.pedidos)
    nombre = agrega(page, "mercado")
    page.set_input_files("#to-csv", files=[{"name": "x.csv", "mimeType": "text/csv", "buffer": "nombre,latitud,longitud\nLocal inventado,-5.19,-80.63\n".encode()}])
    page.locator(".to-mios li", has_text="Local inventado").wait_for()
    espera_el_pedido_siguiente(page, api)
    nuevos = page.pedidos[antes:]
    assert {(m, u.split("/", 3)[3]) for m, u, _ in nuevos} == {("GET", "assets/tablero/lugares/20.json"), ("GET", "api/tablero/tormentas"), ("GET", "api/tablero/radar")}
    assert not [x for x in nuevos if x[2] or nombre in x[1] or "Local" in x[1]]


@pytest.mark.browser
def test_pide_cuando_toca_el_calculo_siguiente_y_enseguida_si_corrigen_la_hora_del_equipo(abre):
    """El cálculo es de las 12:06 y sale otro cada 14 minutos: a las 12:10 faltan 10, y hasta uno más para que no pidan todos juntos."""
    page, api = abre()
    assert espera_el_pedido_siguiente(page, api) in (10, 11)
    page.clock.set_system_time(AHORA - timedelta(hours=3))  # la hora estaba adelantada: esperar la diferencia serían 3 horas
    assert espera_el_pedido_siguiente(page, api) == 1


@pytest.mark.browser
def test_con_la_hora_del_equipo_atrasada_no_pide_cada_minuto(abre):
    """El cálculo parece del futuro, y lo que faltaría para el siguiente es más que cualquier espera."""
    page, api = abre(_corrido(DOC, timedelta(minutes=60)))
    assert "atrasada" in page.locator(".to-estado").inner_text()
    assert [espera_el_pedido_siguiente(page, api, 18) for _ in range(2)] == [17, 17]


@pytest.mark.browser
def test_la_actualizacion_no_borra_lo_que_se_escribe_y_una_falla_se_dice_sin_perder_lo_vigente(abre):
    page, api = abre()
    page.select_option("#to-lista-dep", "20")
    page.fill("#to-busca", "botica san")
    api.falla = 503
    espera_el_pedido_siguiente(page, api)
    page.locator(".to-estado", has_text="HTTP 503").wait_for()
    assert page.input_value("#to-busca") == "botica san" and page.locator(".to-mapa svg").count() == 1
    page.clock.run_for(75 * 60_000)  # la fuente no vuelve: lo que había vence solo
    page.locator(".to-mapa .tb-vacio").wait_for()
    assert page.locator(".to-mapa svg").count() == 0


@pytest.mark.browser
def test_un_pedido_que_no_contesta_no_deja_la_proyeccion_vieja_para_siempre(abre):
    """El servidor acepta y no responde nunca. La página se vence por su propio reloj, y sigue pidiendo."""
    page, _ = abre()
    # El plazo del navegador corre con la hora de verdad. Aquí tiene que correr con el reloj de mentira.
    page.evaluate("""() => { AbortSignal.timeout = (ms) => {
        const c = new AbortController();
        setTimeout(() => c.abort(new DOMException('', 'TimeoutError')), ms);
        return c.signal; }; }""")
    colgados = []
    page.route("**/api/tablero/tormentas", lambda ruta: colgados.append(ruta))  # ni respuesta ni error
    for _ in range(90):
        page.clock.run_for(60_000)
    page.locator(".to-mapa .tb-vacio").wait_for()
    assert page.locator("[data-clase]").get_attribute("data-clase") == "vencido"
    assert len(colgados) >= 2, "después del primer pedido colgado no volvió a pedir"
    page.unroute("**/api/tablero/tormentas")
    page.route("**/api/tablero/tormentas", lambda ruta: ruta.fulfill(json=_corrido(DOC, timedelta(minutes=95))))
    page.evaluate("AbortSignal.timeout = () => new AbortController().signal")  # la respuesta llega a la hora de verdad: el plazo de mentira la cortaba si tardaba más de 100 ms
    for _ in range(12):
        page.clock.run_for(60_000)
        page.wait_for_timeout(100)
    pw.expect(page.locator("[data-clase]")).to_have_attribute("data-clase", "normal")


@pytest.mark.browser
def test_el_nombre_a_medio_escribir_sigue_ahi_cuando_se_redibuja(abre):
    page, _ = abre()
    caja = page.locator(".to-svg").bounding_box()
    page.mouse.click(caja["x"] + caja["width"] / 2, caja["y"] + caja["height"] / 2)
    page.fill("#to-nombre", "Bodega de")
    page.evaluate("window.antes = document.querySelector('#to-nombre')")
    page.locator("[data-zoom='0.6']").click()
    page.focus("#to-umbral")
    page.select_option("#to-umbral", "50")  # cambia la leyenda, que está en la misma caja que el nombre
    assert page.evaluate("window.antes.isConnected") is False  # se dibujó otra vez
    assert page.input_value("#to-nombre") == "Bodega de"
    assert page.evaluate("document.activeElement.id") == "to-umbral"


@pytest.mark.browser
def test_borrar_todos_se_puede_deshacer(abre):
    page, _ = abre()
    page.fill("#to-c-nombre", "Local inventado")
    page.fill("#to-c-punto", "-5.19, -80.63")
    page.locator(".to-coordenadas button").click()
    page.locator(".to-mios li", has_text="Local inventado").wait_for()
    page.locator("[data-borra]").click()
    assert page.locator(".to-mios li").count() == 0
    assert "Local inventado" not in page.evaluate("JSON.stringify(localStorage)")
    page.locator("[data-deshaz]").click()
    assert page.locator(".to-mios li").count() == 1
    assert "Local inventado" in page.evaluate("JSON.stringify(localStorage)")


@pytest.mark.browser
def test_donde_no_hay_dato_se_dice_y_no_se_lee_como_cero_ni_como_255(abre):
    """Toda la malla sin dato: ni un porcentaje en la fila de un lugar."""
    page, _ = abre(_todo_ciego())
    page.fill("#to-c-nombre", "Local inventado")
    page.fill("#to-c-punto", "-5.19, -80.63")
    page.locator(".to-coordenadas button").click()
    fila = page.locator(".to-mios li").inner_text()
    assert "Falta dato del satélite" in fila
    assert re.findall(r"\d+ %", fila.replace("20 %", "")) == [] and "255" not in fila
    assert "0 de 1 con 20 % o más; de 1 no se sabe" in page.locator(".to-lista").inner_text()
    assert page.title().startswith("(1 sin dato) ")
    assert "1 de sus lugares sin dato: Local inventado" in page.locator("#anuncio").inner_text()


@pytest.mark.browser
def test_un_lugar_en_riesgo_que_deja_de_verse_no_parece_a_salvo(abre):
    """El cálculo siguiente no trae dato de ese punto: ni el título ni el lector de pantalla pueden callarlo."""
    import copy
    page, api = abre()
    _guarda_el_mas_probable(page)
    pw.expect(page).to_have_title(re.compile(r"^\(1 en riesgo\) "))
    ciego = copy.deepcopy(DOC)
    for v in ciego["ventanas"]:
        _sin_dato(v["malla"])
    api.docs["tormentas"] = _corrido(ciego, timedelta(minutes=10))
    espera_el_pedido_siguiente(page, api)
    pw.expect(page).to_have_title(re.compile(r"^\(1 sin dato\) "))
    assert "sin dato" in page.locator("#anuncio").inner_text()


@pytest.mark.browser
@pytest.mark.parametrize("parte", [".to-titular", ".to-distritos"])
def test_sin_ningun_dato_no_se_dice_que_ninguna_capital_llega(abre, parte):
    page, _ = abre(_todo_ciego())
    texto = page.locator(parte).inner_text()
    assert "no se sabe" in texto and " llega" not in texto
    assert "Sin dato" in page.locator(".to-leyenda").inner_text()


def _todo_ciego() -> dict:
    import copy
    doc = copy.deepcopy(DOC)
    for v in doc["ventanas"]:
        _sin_dato(v["malla"])
    for c in doc["capitales"].values():
        c["sinDato"] = {"1234": c["total"]}
    return {**doc, "distritos": []}


def _sin_dato(malla: dict) -> None:
    import base64
    n = malla["filas"] * malla["columnas"]
    malla["datos"] = base64.b64encode(bytes((255, 255)) * (n // 255) + bytes((255, n % 255))).decode()


def _guarda_el_mas_probable(page) -> None:
    """Guarda como lugar propio la capital de distrito más probable del ejemplo."""
    lat, lon = DOC["distritos"][0]["punto"]
    page.fill("#to-c-nombre", "Local inventado")
    page.fill("#to-c-punto", f"{lat}, {lon}")
    page.locator(".to-coordenadas button").click()
    page.locator(".to-mios li").wait_for()


@pytest.mark.browser
def test_un_departamento_que_no_se_vio_no_se_lee_como_uno_tranquilo(abre):
    import copy
    doc = copy.deepcopy(DOC)
    doc["distritos"] = [d for d in doc["distritos"] if d["ubigeo"][:2] not in ("23", "24")]
    doc["capitales"]["24"]["sinDato"], doc["capitales"]["23"]["sinDato"] = {"1234": doc["capitales"]["24"]["total"]}, {}
    page, _ = abre(doc)
    dice = {}
    for dep in ("24", "23"):
        page.select_option("#to-dep", dep)
        dice[dep] = page.locator(".to-distritos").inner_text()
    assert f"De ninguna de las {doc['capitales']['24']['total']} hay dato del satélite: no se sabe." in dice["24"] and "llega a 10 %" not in dice["24"]
    assert "Ninguna llega a 10 %" in dice["23"] and "falta dato" not in dice["23"]


def _sin_la_ultima_ventana():
    import copy
    doc = copy.deepcopy(DOC)
    _sin_dato(doc["ventanas"][3]["malla"])
    doc["distritos"] = [{**d, "p": [*d["p"][:3], None]} for d in doc["distritos"] if max(d["p"][:3]) >= 10]
    for c in doc["capitales"].values():
        c["sinDato"] = {"4": c["total"]}
    return doc


@pytest.mark.browser
def test_si_solo_falta_la_ultima_ventana_las_otras_se_leen(abre):
    page, _ = abre(_sin_la_ultima_ventana())
    lejos, pronto = page.locator(".to-titular p").all_inner_texts()
    assert "no se sabe" in lejos and "no se sabe" not in pronto and "falta dato" not in pronto
    assert "no se sabe" in page.locator(".to-distritos").inner_text()
    page.locator("[data-k='0']").click()
    texto = page.locator(".to-distritos").inner_text()
    assert "no se sabe" not in texto and "falta dato" not in texto and page.locator("#to-t-distritos tbody tr").count() > 0


@pytest.mark.browser
def test_un_lugar_fuera_del_calculo_no_se_cuenta_como_tranquilo(abre):
    page, _ = abre()
    page.fill("#to-c-nombre", "Guayaquil")
    page.fill("#to-c-punto", "-2.19, -79.89")
    page.locator(".to-coordenadas button").click()
    assert "0 de 1 con 20 % o más; 1 fuera del Perú, sin cálculo" in page.locator(".to-lista").inner_text()


@pytest.mark.browser
def test_sin_tormentas_y_con_un_hueco_no_dice_que_no_hay_ninguna(abre):
    import copy
    doc = {**copy.deepcopy(DOC), "tormentas": [], "tormentasVistas": 0}
    dicen = {}
    for hueco in (False, True):
        if hueco:
            _sin_dato(doc["lluvia"])
        page, _ = abre(doc)
        page.locator("[data-k='-1']").click()
        dicen[hueco] = page.locator(".to-pie").inner_text()
    assert "El satélite no ve ninguna tormenta." in dicen[False] and "no se sabe" not in dicen[False]
    assert "donde hay dato. Hay zonas sin dato." in dicen[True]


@pytest.mark.browser
def test_al_abrir_se_anuncia_que_la_imagen_es_vieja_y_tambien_el_lugar_en_riesgo(abre):
    page, _ = abre(_corrido(DOC, timedelta(minutes=-40)))
    _guarda_el_mas_probable(page)
    page.reload()
    page.locator(".to-mios li").wait_for()
    voz = page.locator("#anuncio").inner_text()
    assert voz.index("más vieja de lo normal") < voz.index("1 de sus lugares en riesgo: Local inventado")


@pytest.mark.browser
def test_lo_anunciado_sigue_ahi_cuando_la_sesion_contesta_despues(abre):
    """Quien no entró recibe la respuesta de la sesión cuando la página ya habló: el ingreso no puede borrar lo que dijo."""
    page, _ = abre(_corrido(DOC, timedelta(minutes=-40)))
    page.add_init_script("""const pide = window.fetch;
      const suelta = new Promise((listo) => { window.sueltaLaSesion = listo; });
      window.contesto = new Promise((listo) => {
        window.fetch = async (...a) => {
          if (!String(a[0].url || a[0]).includes('/api/tablero/me')) return pide(...a);
          await suelta;
          return pide(...a).finally(listo);
        };
      });""")
    page.reload()
    voz = page.locator("#anuncio")
    pw.expect(voz).to_contain_text("más vieja de lo normal")
    dicho = voz.inner_text()
    page.evaluate("() => { window.sueltaLaSesion(); return window.contesto.then(() => null); }")
    page.clock.run_for(1000)  # la página dibuja con la respuesta
    assert voz.inner_text() == dicho


@pytest.mark.browser
def test_lo_anunciado_sigue_ahi_cuando_lo_interno_llega_despues(abre):
    """Para quien sí entró, el Tablero retira los cambios que él mismo dijo cuando llega lo interno: lo que dijo esta página no es suyo."""
    page, api = abre(_corrido(DOC, timedelta(minutes=-40)))
    api.docs.update({k: EJEMPLOS[k] for k in ("externo", "interno", "prospectiva")})
    api.sesion, retenidos = True, []
    page.route("**/api/tablero/estado*", retenidos.append)
    page.reload()
    voz = page.locator("#anuncio")
    pw.expect(voz).to_contain_text("más vieja de lo normal")
    dicho = voz.inner_text()
    assert retenidos
    for pedido in retenidos:
        with page.expect_response(pedido.request.url):
            api.atiende(pedido)
    page.clock.run_for(1000)  # la página dibuja con la respuesta
    assert voz.inner_text() == dicho


@pytest.mark.browser
def test_al_irse_y_volver_el_titulo_de_la_pestania_no_se_ensucia(abre):
    page, _ = abre()
    limpio = page.title()
    _guarda_el_mas_probable(page)
    pw.expect(page).to_have_title(re.compile(r"^\(1 en riesgo\) "))
    page.evaluate("location.hash = '#/'")
    page.locator("[data-clase]").wait_for(state="detached")
    assert page.title() == limpio
    page.evaluate("location.hash = '#/publico/tormentas'")
    page.locator(".to-mios li").wait_for()
    assert page.title() == f"(1 en riesgo) {limpio}"


@pytest.mark.browser
def test_un_calculo_nuevo_no_cierra_lo_que_alguien_esta_leyendo(abre):
    import copy
    page, api = abre()
    page.locator("[data-k='-1']").click()
    page.locator("#to-texto-abre").press("Enter")
    otro = copy.deepcopy(DOC)
    otro["tormentas"][0]["maximoMmH"] += 1
    api.docs["tormentas"] = _corrido(otro, timedelta(minutes=10))
    antes = page.locator("#to-texto").inner_text()
    espera_el_pedido_siguiente(page, api)
    pw.expect(page.locator("#to-texto")).not_to_have_text(antes, use_inner_text=True)
    assert page.locator("#to-texto").get_attribute("open") is not None
    assert page.evaluate("document.activeElement.id") == "to-texto-abre"


@pytest.mark.browser
def test_si_el_navegador_no_deja_guardar_quitar_todavia_se_puede_deshacer(abre):
    page, _ = abre()
    _guarda_el_mas_probable(page)
    _agrega_punto(page, "Bodega dos")
    page.evaluate("() => { Storage.prototype.setItem = () => { throw new DOMException('lleno', 'QuotaExceededError'); }; }")
    page.locator("[data-quita]").last.click()
    assert "no deja guardar el cambio: lo que quitó volverá" in page.locator(".to-mensaje").inner_text()
    page.locator("[data-deshaz]").click()
    assert page.locator(".to-mios li").count() == 2
    page.locator("[data-quita]").last.click()
    page.locator("[data-quita]").click()  # el último: una lista vacía sí se puede dejar, borrando la clave
    assert "volverá" not in page.locator(".to-mensaje").inner_text()
    page.reload()
    page.locator("[data-clase]").wait_for()
    assert page.locator(".to-mios li").count() == 0


@pytest.mark.browser
def test_abrir_la_pagina_con_datos_vencidos_se_anuncia(abre):
    page, _ = abre(_corrido(DOC, timedelta(hours=-6)))
    assert "Sin datos desde" in page.locator("#anuncio").inner_text()


@pytest.mark.browser
def test_una_direccion_rara_abre_todo_el_peru(browser, sitio, abre):  # noqa: F811
    """«toString» existe en cualquier objeto de JavaScript: no por eso es un departamento."""
    page, _ = abre()
    page.goto(page.url.replace("#/publico/tormentas", "#/publico/tormentas/toString"))
    page.reload()
    page.locator("[data-clase]").wait_for()
    assert page.locator("#to-dep").input_value() == "" and "toString" not in page.locator(".to-distritos h2").inner_text()


@pytest.mark.browser
def test_un_csv_dice_que_filas_no_uso(abre):
    page, _ = abre()
    csv = "nombre;latitud;longitud\nUno;-5,19;-80,63\nSin punto;;\nEn Bogotá;4,71;-74,07\n;-5,2;-80,6\n"
    page.set_input_files("#to-csv", files=[{"name": "x.csv", "mimeType": "text/csv", "buffer": csv.encode()}])
    page.locator(".to-mensaje", has_text="Filas sin usar").wait_for()
    assert page.locator(".to-mios li").count() == 1
    assert page.locator(".to-mensaje").inner_text() == "Agregado a sus lugares. 3 filas sin usar (falta el nombre o el punto no cae en el Perú): 3, 4 y 5."


@pytest.mark.browser
def test_un_csv_que_no_cabe_dice_cuantos_no_se_vigilan_y_cuantas_filas_no_sirvieron(abre):
    """Una empresa sube sus 800 agencias y caben 500: el mensaje decía «Agregados 500 lugares» y nombraba 10 de las 50 filas malas."""
    page, _ = abre()
    csv = "nombre,latitud,longitud\n" + "".join(f"Agencia {i},-5.19,-80.63\n" for i in range(1, 801)) + "Sin punto,,\n" * 50
    page.set_input_files("#to-csv", files=[{"name": "x.csv", "mimeType": "text/csv", "buffer": csv.encode()}])
    pw.expect(page.locator(".to-mensaje")).to_have_text(
        "Entraron 500 de 800. Su lista llegó a 500 lugares, el máximo: 300 no se vigilan, desde «Agencia 501». "
        "50 filas sin usar (falta el nombre o el punto no cae en el Perú): 802, 803, 804, 805, 806, 807, 808, 809, 810, 811 y 40 más.")
    assert page.locator(".to-mios li").count() == 500


def _agrega_punto(page, nombre: str) -> None:
    page.fill("#to-c-nombre", nombre)
    page.fill("#to-c-punto", "-5.19, -80.63")
    page.locator(".to-coordenadas button").click()
    page.locator(".to-mios li", has_text=nombre).wait_for()


def _guardado(page) -> dict:
    return json.loads(page.evaluate("localStorage.getItem('tormentas-lugares/1')"))


@pytest.mark.browser
def test_el_departamento_elegido_queda_en_la_direccion(abre):
    """Al recargar o al enviar el enlace se ve el mismo mapa; al volver a todo el Perú, también."""
    page, _ = abre()
    for codigo, direccion in (("20", "#/publico/tormentas/20"), ("", "#/publico/tormentas")):
        page.select_option("#to-dep", codigo)
        assert page.evaluate("location.hash") == direccion
        page.reload()
        page.locator("[data-clase]").wait_for()
        assert page.locator("#to-dep").input_value() == codigo


@pytest.mark.browser
def test_borrar_los_lugares_no_borra_el_umbral_ni_los_minutos(abre):
    page, _ = abre()
    page.select_option("#to-umbral", "40")
    page.select_option("#to-minutos", "60")
    _agrega_punto(page, "Local inventado")
    page.locator("[data-borra]").click()
    page.reload()
    page.locator("[data-clase]").wait_for()
    assert page.locator(".to-mios li").count() == 0
    assert [page.locator(x).input_value() for x in ("#to-umbral", "#to-minutos")] == ["40", "60"]


@pytest.mark.browser
def test_dos_pestanias_abiertas_no_se_borran_los_lugares(abre):
    """Cada una guardaba la lista entera como la leyó al abrir: la última en guardar borraba lo que agregó la otra."""
    a, api = abre()
    b = a.context.new_page()
    b.clock.install(time=AHORA)
    b.route("**/api/tablero/**", api.atiende)
    b.goto(a.url)
    b.locator("[data-clase]").wait_for()
    _agrega_punto(a, "Bodega de la primera")
    b.locator(".to-mios li", has_text="Bodega de la primera").wait_for()
    b.select_option("#to-umbral", "40")
    pw.expect(a.locator("#to-umbral")).to_have_value("40")
    _agrega_punto(b, "Bodega de la segunda")
    pw.expect(a.locator(".to-mios li")).to_have_count(2)
    a.locator(".to-mios li", has_text="segunda").locator("[data-quita]").click()
    pw.expect(b.locator(".to-mios li")).to_have_count(1)
    a.locator("[data-deshaz]").click()
    pw.expect(b.locator(".to-mios li")).to_have_count(2)


@pytest.mark.browser
def test_un_cambio_que_no_se_llego_a_ver_no_se_pisa(abre):
    """El navegador no avisa a una pestaña dormida: el cambio se hace sobre lo guardado, no sobre lo que ella recuerda. Escribir desde
    la misma página tampoco avisa, y por eso sirve de ensayo."""
    page, _ = abre()
    _agrega_punto(page, "Bodega uno")
    page.evaluate("""() => { const k = 'tormentas-lugares/1', d = JSON.parse(localStorage.getItem(k));
      d.lugares.push({ nombre: 'Bodega ajena', lat: -5, lon: -80 }); d.minutos = 60; localStorage.setItem(k, JSON.stringify(d)); }""")
    _agrega_punto(page, "Bodega dos")
    assert [x["nombre"] for x in _guardado(page)["lugares"]] == ["Bodega uno", "Bodega ajena", "Bodega dos"]
    assert _guardado(page)["minutos"] == 60 and page.locator("#to-minutos").input_value() == "60"


@pytest.mark.browser
def test_lo_que_no_se_pudo_guardar_no_se_pierde_en_el_cambio_siguiente(abre):
    """Con el almacenamiento lleno, releer lo guardado traería la lista de antes."""
    page, _ = abre()
    _agrega_punto(page, "Bodega uno")
    page.evaluate("() => { Storage.prototype.setItem = () => { throw new DOMException('lleno', 'QuotaExceededError'); }; }")
    _agrega_punto(page, "Bodega dos")
    _agrega_punto(page, "Bodega tres")
    assert page.locator(".to-mios li").count() == 3
    assert "no deja guardar" in page.locator(".to-mensaje").inner_text()


@pytest.mark.browser
def test_lo_que_no_se_pudo_guardar_se_suma_a_lo_que_guarda_otra_pestania(abre):
    """Con algo sin guardar, la página dejaba de leer: un lugar que agregaba otra pestaña no se veía, y al volver a caber lo borraba."""
    page, _ = abre()
    _agrega_punto(page, "Bodega uno")
    page.evaluate("() => { window.pone = Storage.prototype.setItem; Storage.prototype.setItem = () => { throw new DOMException('lleno', 'QuotaExceededError'); }; }")
    _agrega_punto(page, "Bodega sin guardar")
    page.evaluate("""() => { const k = 'tormentas-lugares/1', d = JSON.parse(localStorage.getItem(k));
      d.lugares.push({ nombre: 'Bodega ajena', lat: -5, lon: -80 }); window.pone.call(localStorage, k, JSON.stringify(d));
      window.dispatchEvent(new StorageEvent('storage', { key: k })); }""")
    nombres = page.locator(".to-mios li > b")
    pw.expect(nombres).to_have_text(["Bodega uno", "Bodega ajena", "Bodega sin guardar"])
    page.evaluate("() => { Storage.prototype.setItem = window.pone; }")
    _agrega_punto(page, "Bodega dos")
    assert [x["nombre"] for x in _guardado(page)["lugares"]] == ["Bodega uno", "Bodega ajena", "Bodega sin guardar", "Bodega dos"]


@pytest.mark.browser
def test_borrar_todos_sin_espacio_borra_de_verdad_o_dice_que_no(abre):
    """Decía «Se borraron todos los lugares de este navegador» y al recargar estaban ahí: en un equipo compartido, eso es lo contrario."""
    page, _ = abre()
    _agrega_punto(page, "Bodega uno")
    page.evaluate("() => { Storage.prototype.setItem = () => { throw new DOMException('lleno', 'QuotaExceededError'); }; }")
    page.locator("[data-borra]").click()
    dicho = page.locator(".to-mensaje").inner_text()
    assert dicho.startswith("Se borraron todos los lugares de este navegador.") and "se perderán" not in dicho, dicho
    page.reload()
    page.locator("[data-clase]").wait_for()
    assert page.locator(".to-mios li").count() == 0

    _agrega_punto(page, "Bodega dos")
    page.evaluate("() => { Storage.prototype.setItem = Storage.prototype.removeItem = () => { throw new DOMException('no', 'SecurityError'); }; }")
    page.locator("[data-borra]").click()
    dicho = page.locator(".to-mensaje").inner_text()
    assert "no deja borrar lo guardado" in dicho and "Se borraron" not in dicho, dicho


@pytest.mark.browser
def test_pulsar_dos_veces_borrar_todos_no_los_trae_de_vuelta(abre):
    """El foco pasaba a «Deshacer», fuera de la vista: el segundo Enter, o dejarlo apretado, devolvía los lugares a un equipo compartido."""
    page, _ = abre()
    for n in ("uno", "dos"):
        _agrega_punto(page, f"Bodega {n}")
    page.locator("[data-borra]").focus()
    page.keyboard.press("Enter")
    page.keyboard.press("Enter")
    assert page.locator(".to-mios li").count() == 0 and _guardado(page)["lugares"] == []
    page.locator("[data-deshaz]").click()
    assert page.locator(".to-mios li").count() == 2


@pytest.mark.browser
def test_al_quitar_un_lugar_el_foco_sigue_en_la_lista_y_no_cae_en_el_umbral(abre):
    """El foco pasaba al desplegable del porcentaje: con las flechas para bajar por la página, quien usa teclado cambiaba el umbral
    de sus avisos sin verlo."""
    page, _ = abre()
    for n in ("uno", "dos", "tres"):
        _agrega_punto(page, f"Bodega {n}")
    antes = page.locator("#to-umbral").input_value()
    con_foco = "document.activeElement.closest('li')?.querySelector('b')?.textContent ?? document.activeElement.textContent"
    for quita, sigue in (("dos", "Bodega tres"), ("tres", "Bodega uno"), ("uno", "Deshacer")):
        boton = page.locator(".to-mios li", has_text=f"Bodega {quita}").locator("[data-quita]")
        boton.focus()
        page.keyboard.press("Enter")
        assert page.evaluate(con_foco) == sigue
        page.keyboard.press("ArrowDown")
    assert page.locator("#to-umbral").input_value() == antes == str(_guardado(page)["umbral"])


@pytest.mark.browser
def test_tocar_el_mapa_dice_la_probabilidad_de_ese_punto(abre):
    page, _ = abre()
    caja = page.locator(".to-svg").bounding_box()
    page.mouse.click(caja["x"] + caja["width"] / 2, caja["y"] + caja["height"] / 2)
    texto = page.locator(".to-punto").inner_text()
    lat, lon = (float(x) for x in texto.split("Punto elegido")[1].split(":")[0].split(","))
    import re
    assert [int(x) for x in re.findall(r"(\d+) %", texto)] == [en_malla(v, lat, lon) for v in DOC["ventanas"]]


@pytest.mark.browser
@pytest.mark.parametrize("ancho, alto", [(390, 844), (1366, 768)])
def test_con_teclado_se_cambia_de_hora_y_no_hay_desplazamiento_a_lo_ancho(abre, ancho, alto):
    page, _ = abre(ancho=ancho, alto=alto)
    page.locator("[data-k='-1']").focus()
    page.keyboard.press("Enter")
    assert page.evaluate("document.activeElement.dataset.k") == "-1"
    assert page.locator("[data-k='-1']").get_attribute("aria-pressed") == "true"
    assert page.evaluate("document.documentElement.scrollWidth") <= ancho


@pytest.mark.browser
@pytest.mark.parametrize("ancho, alto", [(1366, 768), (390, 844)])
def test_la_linea_sale_en_lo_que_viene_cabe_y_lleva_a_la_pagina(browser, sitio, ancho, alto):  # noqa: F811
    """Con la lista de verdad (``tarjetas.js``) y un mal día en todo lo demás, que es cuando menos sitio queda."""
    ctx = browser.new_context(viewport={"width": ancho, "height": alto}, locale="es-PE")
    page = ctx.new_page()
    page.clock.install(time=AHORA)
    page.route("**/api/tablero/**", Api({**_lleno(), "tormentas": {**DOC, "demo": False}}).atiende)
    page.goto(f"{sitio}/tablero/#/viene")
    linea = page.locator(".tb-avances > div", has_text="Próximas 6 horas")
    page.locator(".tb-avances", has_text="Lluvia fuerte").wait_for()
    assert "sedes" in linea.inner_text() and "20 %" in linea.inner_text()
    if ancho > 1000:
        assert page.evaluate(DESBORDES) == []
    assert page.evaluate("document.documentElement.scrollWidth") <= ancho
    linea.locator("a").click()
    page.locator("[data-clase]").wait_for()
    ctx.close()
