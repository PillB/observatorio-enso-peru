"""Las pantallas del tablero: la lógica (con ``node --test``) y lo que solo se ve en un navegador.

Los documentos son los ejemplos sintéticos del contrato, servidos por rutas de mentira; la API real se prueba en
``test_tablero_integracion.py``.
"""

from __future__ import annotations

import copy
import functools
import http.server
import importlib.util
import json
import os
import re
import subprocess
import sys
import threading
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest
from test_geo_console import _need_node
from tools import tablero_mapa_ejemplo

expect = pytest.importorskip("playwright.sync_api").expect

ROOT = Path(__file__).resolve().parents[2]
JS = Path(__file__).parent / "js"
CONTRATO = ROOT / "docs" / "tablero" / "contrato"
EJEMPLOS = {k: json.loads((CONTRATO / "ejemplos" / f"{k}.json").read_text(encoding="utf-8")) for k in ("externo", "interno", "prospectiva", "tormentas")}
AHORA = datetime(2027, 1, 4, 12, 10, tzinfo=timezone.utc)
CABECERAS = {"Date": "Mon, 04 Jan 2027 12:10:00 GMT", "ETag": '"a"'}


@pytest.mark.parametrize("archivo", ["tablero-contraste.test.mjs", "tablero-pantallas.test.mjs", "tablero-vivo.test.mjs", "tablero-cifras.test.mjs", "tablero-listas.test.mjs", "tablero-indicadores.test.mjs"])
def test_la_logica_con_node(archivo):
    r = subprocess.run([_need_node(), "--test", str(JS / archivo)], capture_output=True, text=True, timeout=120)
    assert r.returncode == 0, r.stdout[-6000:] + r.stderr[-2000:]
    assert "# fail 0" in r.stdout and "# skipped 0" in r.stdout


def test_el_contrato_detecta_sus_danos():
    r = subprocess.run([sys.executable, str(CONTRATO / "validar.py"), "--prueba"], capture_output=True, text=True, timeout=120)
    assert r.returncode == 0, r.stdout[-3000:] + r.stderr[-2000:]


# --- En el navegador ----------------------------------------------------------------------------------------------

class _Callado(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


@pytest.fixture(scope="module")
def sitio(request):
    carpeta = request.config.getoption("--site-dir") or str(ROOT / "public")
    s = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(_Callado, directory=str(Path(carpeta).resolve())))
    threading.Thread(target=s.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{s.server_port}"
    s.shutdown()


class Api:
    """La API de mentira: qué documentos da y con qué código. Cuenta lo que le piden."""

    def __init__(self, docs: dict, sesion: bool = True):
        self.docs, self.sesion, self.pedidos = docs, sesion, []
        self.ayer = None  # sin otro documento, ayer fue igual que hoy
        self.falla = None  # «red» corta la conexión; «cuelga» no contesta nunca; un número es el código de error

    def atiende(self, route):
        ruta = route.request.url.split("/api/tablero/")[1]
        self.pedidos.append(ruta)
        if self.falla == "red":
            route.abort("internetdisconnected")
        elif self.falla == "cuelga":
            return
        elif self.falla:
            route.fulfill(status=self.falla, headers=CABECERAS, body="<h1>Error interno</h1>")
        elif ruta == "tormentas":  # la única que se lee sin cuenta
            route.fulfill(status=200, headers=CABECERAS, json=self.docs.get("tormentas"))
        elif not self.sesion:
            route.fulfill(status=401, headers=CABECERAS, json={"error": "Inicie sesión."})
        elif ruta == "estado":
            route.fulfill(status=200, headers=CABECERAS, json=self.docs)
        elif ruta == "ayer":
            route.fulfill(status=200, headers=CABECERAS, json=self.ayer or self.docs["interno"])
        else:
            route.fulfill(status=200, headers=CABECERAS, json={"usuario": "jefatura", "veTablero": True, "expiresAt": "2027-01-04T23:00:00Z"})


def documentos_publicos(route):
    """Los que escriben los robots no están en el repositorio: se sirve el ejemplo de su contrato, con el corte de ayer."""
    doc = tablero_mapa_ejemplo.publico(ROOT, route.request.url)
    route.fulfill(json=doc) if doc else route.fallback()


@pytest.fixture
def abre(browser, sitio, request):
    """abre(docs, …) → (página, api). Falla si la página deja un error en la consola o pide algo a un tercero."""
    contextos, fallas = [], []

    def _abre(docs=None, ruta="", sesion=True, ancho=1366, alto=768, nav=None):
        ctx = (nav or browser).new_context(viewport={"width": ancho, "height": alto}, locale="es-PE")
        contextos.append(ctx)
        page, api = ctx.new_page(), Api(copy.deepcopy(EJEMPLOS) if docs is None else docs, sesion)
        page.on("pageerror", lambda e: fallas.append(str(e)))
        page.on("request", lambda r: None if r.url.startswith(sitio) else fallas.append(f"pide a un tercero: {r.url}"))
        page.clock.install(time=AHORA)
        page.route("**/api/tablero/**", api.atiende)
        page.route("**/tablero/*/*.json", documentos_publicos)
        page.route("**/data/feed.json", lambda r: r.fulfill(json=_avisos()))  # el del sitio construido cambia con cada captura
        page.goto(f"{sitio}/tablero/{ruta}")
        page.wait_for_selector(".tb-hoja:not([hidden]) > :not(.tb-papel)" if sesion else "#ingreso:visible")
        page.locator(".tb-avances", has_text="Cargando").wait_for(state="hidden")  # las líneas propias llegan después
        page.wait_for_load_state("networkidle")  # con el reloj falso, adelantar un minuto vence lo que todavía se está leyendo
        return page, api

    yield _abre
    for ctx in contextos:
        ctx.close()
    assert fallas == []


def _motor(playwright, cual: str):
    """Firefox o Safari (WebKit). Se omite solo donde no están; en la CI, la imagen de Playwright los trae y faltar es fallar."""
    try:
        return getattr(playwright, cual).launch()
    except Exception as e:  # noqa: BLE001 — Playwright da el mismo error para «no instalado» y «no arranca»
        (pytest.fail if os.environ.get("CI") else pytest.skip)(f"{cual} no arranca aquí: {str(e).splitlines()[0]}")


@pytest.fixture(scope="module")
def firefox(playwright):
    b = _motor(playwright, "firefox")
    yield b
    b.close()


@pytest.fixture(scope="module")
def webkit(playwright):
    b = _motor(playwright, "webkit")
    yield b
    b.close()


def _solo_demo(cual: str | None) -> dict:
    return {k: {**d, "demo": k == cual} for k, d in copy.deepcopy(EJEMPLOS).items()}


NOMBRE_DE = {"externo": "Afuera", "interno": "Adentro", "prospectiva": "Lluvia prevista"}


@pytest.mark.browser
@pytest.mark.parametrize("cual", [*NOMBRE_DE, None])
def test_la_cabecera_nombra_la_parte_que_es_de_ejemplo(abre, cual):
    page, _ = abre(_solo_demo(cual))
    assert page.locator(".tb-cab .tb-ejemplo").all_inner_texts() == ([f"{NOMBRE_DE[cual]}: datos de ejemplo"] if cual else [])


@pytest.mark.browser
def test_si_todo_es_de_ejemplo_se_dice_sin_nombrar_partes(abre):
    page, _ = abre()
    assert page.locator(".tb-cab .tb-ejemplo").all_inner_texts() == ["Datos de ejemplo"]
    page.evaluate("() => { location.hash = '#/viene'; }")
    assert "donde falta más capacidad" in page.locator("header:has(> #t-zonas) .tb-nota").inner_text()


ROTULO = "Adentro: datos de ejemplo"
PANELES = {  # con solo lo interno inventado, qué rótulo lleva cada panel que se ve
    "": {"t-afuera": [], "t-nocuadra": [ROTULO], "t-adentro": ["Datos de ejemplo"]},
    "#/viene": {"t-lluvia": [], "t-zonas": [ROTULO], "t-medidas": [ROTULO]},
    "#/detalle/lluvia": {"t-detalle": []},
    **{f"#/detalle/{x}": {"t-detalle": [ROTULO]} for x in ("continuidad", "infraestructura", "salud_personal", "equipo_seguridad", "entorno", "inspeccion", "peligros", "medida")},
}


@pytest.mark.browser
@pytest.mark.parametrize(("ancho", "alto", "sala"), [(1366, 768, False), (390, 844, False), (1920, 1080, True)])
def test_lo_interno_lleva_su_rotulo_en_cada_pantalla_y_lo_de_afuera_no(abre, sitio, ancho, alto, sala):
    page, _ = abre(_solo_demo("interno"), ancho=ancho, alto=alto)
    if sala:
        page.evaluate("() => { Element.prototype.requestFullscreen = () => Promise.reject(new Error('sin permiso')); }")
        page.get_by_role("button", name="Modo sala").click()
    for ruta, paneles in PANELES.items():
        page.evaluate("(h) => { location.hash = h; }", ruta or "#/")
        page.locator(f"#{next(iter(paneles))}").wait_for()
        for panel, dice in paneles.items():
            rotulos = page.locator(f":is(header:has(> #{panel}), .tb-plegada:has(#{panel})) .tb-ejemplo:visible")  # plegada, va al pie de la tira
            assert rotulos.all_inner_texts() == dice, (ruta, panel)
        assert page.locator(".tb-cab .tb-ejemplo:visible").all_inner_texts() == [ROTULO], ruta
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), ruta


@pytest.mark.browser
def test_la_ventana_de_detalle_y_el_papel_dicen_que_parte_es_de_ejemplo(abre):
    page, _ = abre(_solo_demo("interno"))
    for boton, dice in (('[data-dimension="lluvia"]', []), ('[data-bloque="continuidad"]', [ROTULO]), ("[data-vencidos]", ["Datos de ejemplo"]), ("[data-fuentes]", [])):
        page.locator(boton).first.click()
        assert page.locator("#detalle .tb-ejemplo").all_inner_texts() == dice, boton
        page.locator("#detalle [data-cerrar]").click()
    page.evaluate("() => { location.hash = '#/viene'; }")
    nota = page.locator("header:has(> #t-zonas) .tb-nota").inner_text()
    assert "Orden provisional" in nota and "capacidad" not in nota, "una capacidad inventada no ordena las zonas"
    page.locator("[data-zona]").first.click()
    assert page.locator("#detalle .tb-ejemplo").count() == 0, "la ventana de una zona solo muestra la lluvia prevista"
    page.locator("#detalle [data-cerrar]").click()
    page.emulate_media(media="print")
    assert "ADENTRO: DATOS DE EJEMPLO" in page.locator(".tb-papel").first.inner_text()


def _valores(nodo) -> set[str]:
    """Los textos propios de un documento, sin los códigos del contrato («equipo_seguridad») que el código sí nombra."""
    if isinstance(nodo, dict):
        return set().union(*(_valores(v) for v in nodo.values()), set())
    if isinstance(nodo, list):
        return set().union(*(_valores(v) for v in nodo), set())
    return {nodo} if isinstance(nodo, str) and not re.fullmatch(r"[a-z_]*|.{1,6}", nodo) else set()


@pytest.mark.browser
def test_sin_sesion_solo_el_ingreso_y_ningun_valor(abre, sitio):
    page, api = abre(sesion=False)
    page.clock.run_for(180_000)
    propios = _valores(EJEMPLOS["interno"]["registros"])
    assert len(propios) > 10
    servido = page.content() + "".join(p.read_text(encoding="utf-8") for p in (ROOT / "public/assets/js/tablero").glob("*.js"))
    assert [v for v in propios if v in servido] == []
    assert set(api.pedidos) == {"me"}
    assert page.locator("#pantallas").inner_html() == ""


@pytest.mark.browser
def test_al_vencer_la_sesion_el_detalle_abierto_se_cierra_y_se_vacia(abre):
    page, api = abre()
    page.click("[data-bloque='continuidad']")
    assert "Agencia de ejemplo 3" in page.locator("#detalle").inner_text()
    api.sesion = False
    page.clock.run_for(61_000)
    page.wait_for_selector(".tb-avisos p")
    assert page.locator("#detalle").inner_html() == ""
    assert "Agencia de ejemplo" not in page.content()
    assert "venció" in page.locator(".tb-avisos").inner_text()


def _version_dos(api):
    api.docs["externo"] = {"schema": "tablero-externo/2", "indicadores": "otra cosa"}


#: Falla provocada → qué dice la página y cuánto tarda en saberlo. Lo último válido sigue a la vista con su hora.
FALLAS = {
    "sin_red": (lambda api: setattr(api, "falla", "red"), "Sin conexión con el servidor. Lo que ve es de las 07:10.", 0),
    "error_500": (lambda api: setattr(api, "falla", 500), "El servidor respondió 500. Lo que ve es de las 07:10.", 0),
    "cuelga": (lambda api: setattr(api, "falla", "cuelga"), "El servidor no responde. Lo que ve es de las 07:10.", 20_000),
    "version_2": (_version_dos, "Llegó una versión nueva de los indicadores externos", 0),
}


@pytest.mark.browser
@pytest.mark.parametrize("ruta, hoja", [("", 1), ("#/viene", 2)])
@pytest.mark.parametrize("cual", FALLAS)
def test_una_falla_se_dice_y_conserva_lo_ultimo_valido(abre, cual, ruta, hoja):
    page, api = abre(ruta=ruta)
    lo_de_antes = page.locator(f".tb-hoja[data-pantalla='{hoja}']").inner_text()
    provoca, dice, tarda = FALLAS[cual]
    provoca(api)
    page.clock.run_for(61_000 + tarda)
    page.wait_for_selector(".tb-avisos p")
    assert dice in page.locator(".tb-avisos").inner_text()
    assert page.locator(f".tb-hoja[data-pantalla='{hoja}']").inner_text() == lo_de_antes
    api.falla, api.docs = None, copy.deepcopy(EJEMPLOS)
    page.clock.run_for(61_000 - tarda)  # justo después del minuto siguiente: más allá vencería el plazo antes que la red
    page.locator(".tb-avisos p").wait_for(state="detached")


@pytest.mark.browser
def test_si_falla_desde_el_principio_se_dice_y_se_recupera_sola(abre, sitio):
    page, api = abre()
    api.falla = 500
    page.goto(f"{sitio}/tablero/?otra")
    page.locator("#ingreso-error", has_text="no responde").wait_for()
    assert page.locator("#pantallas").is_hidden()
    api.falla = None
    page.clock.run_for(61_000)
    page.wait_for_selector(".tb-hoja:not([hidden]) > :not(.tb-papel)")
    assert page.locator("#ingreso").is_hidden()


def _atrasa(doc: dict, dias: int) -> dict:
    """El mismo documento, armado ``dias`` antes: se corren todas sus fechas."""
    def corre(m):
        d = datetime.fromisoformat(m.group(1)) - timedelta(days=dias)
        return d.strftime("%Y-%m-%d")
    return json.loads(re.sub(r"(20\d\d-\d\d-\d\d)", corre, json.dumps(doc)))


@pytest.mark.browser
def test_una_proyeccion_de_hace_dos_dias_se_dice_y_no_muestra_dias_pasados(abre):
    docs = copy.deepcopy(EJEMPLOS)
    docs["prospectiva"] = _atrasa(docs["prospectiva"], 2)
    page, _ = abre(docs, ruta="#/viene")
    assert "La proyección es de hace 2 días: los días que ya pasaron no se muestran." in page.locator(".tb-avisos").inner_text()
    # El ejemplo pronostica los días 1, 2, 5 y 10; dos días después quedan hoy, el 3 y la semana.
    celdas = page.locator(".tb-lluvia tbody tr").first.locator("td.tb-prob b").all_inner_texts()
    assert celdas == ["74 %", "30 %"]
    assert "hay una más nueva que no llegó" in page.locator("[data-pantalla='2'] .tb-pie").first.inner_text()


@pytest.mark.browser
def test_con_teclado_se_abre_el_detalle_se_lee_la_fuente_y_se_vuelve(abre):
    page, _ = abre()
    page.focus("[data-dimension='lluvia']")
    page.keyboard.press("Enter")
    assert page.evaluate("document.activeElement.id") == "detalle-titulo"
    enlace = page.locator("#detalle a").first
    assert enlace.get_attribute("href").startswith("https://")
    assert len(page.context.pages) == 1
    page.keyboard.press("Escape")
    assert page.evaluate("document.activeElement.dataset.dimension") == "lluvia"
    page.clock.run_for(61_000)  # la consulta de cada minuto redibuja y no pierde el sitio
    assert page.evaluate("document.activeElement.dataset.dimension") == "lluvia"


@pytest.mark.browser
def test_sin_dato_no_se_confunde_con_sin_peligro_ni_en_grises(abre):
    docs = copy.deepcopy(EJEMPLOS)
    for i in docs["externo"]["indicadores"]:
        if i["dimension"] == "rios":
            i["nivel"]["rango"] = 0
    page, _ = abre(docs)
    # El tablero reemplaza #pantallas al recibir las líneas propias. Leer los tres nodos en la misma
    # tarea JS evita medir el estilo de un elemento que se separó del DOM entre localizarlo y evaluarlo.
    vistos = page.evaluate("""() => Object.fromEntries(["rios", "quebradas", "salud"].map(d => {
        const e = document.querySelector(`[data-dimension="${d}"] .tb-chip`);
        if (!e || !e.isConnected) return [d, null];
        const c = getComputedStyle(e);
        return [d, [c.backgroundImage !== "none", c.borderTopStyle, e.textContent]];
    }))""")
    assert vistos == {"rios": [False, "solid", "Sin peligro"], "quebradas": [True, "dashed", "Sin dato"], "salud": [True, "dashed", "Atrasado"]}


@pytest.mark.browser
def test_cada_tema_tiene_su_subpestana_con_direccion_propia(abre):
    page, _ = abre(ruta="#/detalle/rios")
    panel = page.locator("[data-pantalla='3']")
    assert panel.locator("h2").inner_text() == "Ríos y embalses"
    assert panel.locator("[aria-current=page]").inner_text() == "Ríos y embalses"
    assert "Río de ejemplo" in panel.inner_text()
    titulos = {}
    for enlace in panel.locator(".tb-sub a").all_inner_texts():
        page.locator(".tb-sub a", has_text=re.compile(f"^{enlace}$")).click()
        expect(page.locator(".tb-sub [aria-current]").first).to_have_text(enlace)
        titulos[enlace] = page.locator("[data-pantalla='3'] h2").inner_text()
    assert len(titulos) == 18 and len(set(titulos.values())) == 18
    assert titulos["Agencias"] == "Agencias que atienden"


@pytest.mark.browser
def test_las_subpestanas_de_adentro_no_muestran_nada_sin_sesion(abre):
    page, api = abre(ruta="#/detalle/continuidad")
    assert "Agencia de ejemplo 3" in page.locator("[data-pantalla='3']").inner_text()
    api.sesion = False
    page.clock.run_for(61_000)
    page.wait_for_selector(".tb-avisos p")
    assert "Sin datos internos" in page.locator("[data-pantalla='3']").inner_text()
    assert "Agencia de ejemplo" not in page.content()


@pytest.mark.browser
@pytest.mark.parametrize("hoja, dice", [("continuidad", ["Cerrada por", "reabre el mié 6", "600", "Agencia de ejemplo 1"]), ("infraestructura", ["Moderado", "En curso"]), ("salud_personal", ["menos de 5", "180", "Vivienda afectada"]),
                                        ("equipo_seguridad", ["5 de 8", "alarmas"]), ("entorno", ["Vigilante", "inundación"]), ("inspeccion", ["Agencia de ejemplo 1", "10 ene"]),
                                        ("medida", ["Trasladar la atención", "Vencida"]), ("peligros", ["Orden provisional", "7. Aniegos"])])
def test_cada_subpestana_de_adentro_lista_sus_registros(abre, hoja, dice):
    docs = copy.deepcopy(EJEMPLOS)
    next(r for r in docs["interno"]["registros"] if r["tipo"] == "medida")["vence"] = "2027-01-03"
    page, _ = abre(docs, f"#/detalle/{hoja}")
    texto = page.locator("[data-pantalla='3'] table").first.locator("xpath=..").inner_text()
    assert [d for d in dice if d.lower() not in texto.lower()] == []
    assert "DEMO-0" not in texto.replace("de DEMO-02 a DEMO-01", ""), "un código donde va un nombre"


@pytest.mark.browser
def test_un_departamento_sin_aviso_sale_con_su_nombre_y_no_con_su_codigo(abre):
    docs = copy.deepcopy(EJEMPLOS)
    next(r for r in docs["interno"]["registros"] if r["tipo"] == "salud_personal").update(id="salud_personal:04", departamento="04")
    page, _ = abre(docs, "#/detalle/salud_personal")
    assert page.locator("[data-pantalla='3'] tbody th").all_inner_texts() == ["Arequipa"]


@pytest.mark.browser
def test_los_enlaces_para_mirar_van_aunque_no_haya_dato(abre):
    docs = copy.deepcopy(EJEMPLOS)
    docs["externo"]["indicadores"] = []
    page, _ = abre(docs, "#/detalle/impacto")
    assert page.locator(".tb-mirar a").first.get_attribute("href").startswith("https://www.gob.pe/indeci")


@pytest.mark.browser
def test_un_aviso_nacional_muestra_primero_lo_peor_y_guarda_el_resto(abre):
    docs = copy.deepcopy(EJEMPLOS)
    base = next(i for i in docs["externo"]["indicadores"] if i["id"] == "aviso-lluvia:20")
    amarillo = {**base["nivel"], "rango": 1}
    docs["externo"]["indicadores"] = [
        {**base, "id": f"aviso-lluvia:{k}", "nivel": amarillo, "ambito": {"nivel": "distrito", "codigo": str(k), "nombre": f"Distrito {k}"}} for k in range(200101, 200201)]
    docs["externo"]["indicadores"].append(base)
    page, _ = abre(docs, "#/detalle/lluvia")
    visibles = page.locator("[data-pantalla='3'] tbody tr:visible")
    assert visibles.count() == 40
    assert visibles.first.get_attribute("data-id") == "aviso-lluvia:20"
    page.click("[data-pantalla='3'] summary")
    assert visibles.count() == 101


# --- Todo en una vista ----------------------------------------------------------------------------------------------

DEPS = [("20", "Piura"), ("24", "Tumbes"), ("14", "Lambayeque"), ("13", "La Libertad"), ("06", "Cajamarca"), ("02", "Áncash"), ("22", "San Martín"),
        ("09", "Huancavelica")]


DIMENSIONES = ("lluvia", "rios", "quebradas", "transporte", "salud", "impacto", "social", "alimentos", "enfen")


def _en_cada_zona(x: dict, **cambios) -> list[dict]:
    return [{**copy.deepcopy(x), **cambios, "ambito": {"nivel": "departamento", "codigo": c, "nombre": n}} for c, n in DEPS]


def _lleno() -> dict:
    """Un mal día: rojo en ocho departamentos que ayer no tenían aviso, todas las dimensiones con dato, más zonas de las que
    caben, y seis medidas que vencieron sin que nadie las decidiera."""
    docs = copy.deepcopy(EJEMPLOS)
    rojo = next(i for i in docs["externo"]["indicadores"] if i["id"] == "aviso-lluvia:20")
    rojo["anterior"] = {"valor": 1, "datosHasta": "2027-01-03T12:00:00Z"}
    for dim in DIMENSIONES:
        docs["externo"]["indicadores"] += _en_cada_zona(rojo, id=f"x-{dim}:0", dimension=dim)
    for x in [x for x in docs["prospectiva"]["pronosticos"] if x["peligro"] == "lluvia"]:
        docs["prospectiva"]["pronosticos"] += _en_cada_zona(x)[1:]
    medida = next(r for r in docs["interno"]["registros"] if r["tipo"] == "medida")
    docs["interno"]["registros"] += [{**medida, "id": f"medida:m{k}", "titulo": f"{medida['titulo']} y avisar a los clientes ({k})", "estado": "propuesta", "vence": "2027-01-03",
                                      "plazo": "mediano", "area": "gestion_riesgo"} for k in range(6)]
    return docs


def _textos_reales() -> dict:
    """Los textos más largos del 28 de diciembre de 2026: la corrida atrasada, la semana con dos cifras, y por zona la ciudad con más lluvia,
    los deslizamientos en rojo, los centros de salud y las vías. Lambayeque y Piura, las de textos más largos, van primero."""
    docs = _lleno()
    pro = docs["prospectiva"]
    pro["corridas"][0].update(modelo="ECMWF, 51 pronósticos, celdas de 28 km", corrida="2027-01-03T00:00:00Z", estado="atrasado")
    ciudad = {"20": ("200401", "Chulucanas"), "14": ("140101", "Chiclayo")}
    lluvia = [x for x in pro["pronosticos"] if x["peligro"] == "lluvia"]
    for x in lluvia:
        codigo, nombre = ciudad.get(x["ambito"]["codigo"], (x["ambito"]["codigo"] + "0101", x["ambito"]["nombre"]))
        x["ambito"] = {"nivel": "distrito", "codigo": codigo, "nombre": nombre}
        x["probabilidades"][0]["p"] += 0.05 * (codigo[:2] in ciudad)
    lejos = [x for x in lluvia if x["tramo"] == "8-14"]
    for x in lejos:
        otro = {**copy.deepcopy(x), "id": f"{x['id']}:b", "dia": "2027-01-13"}
        otro["probabilidades"][0]["p"] = 0.55
        pro["pronosticos"].append(otro)
    rio = next(x for x in pro["pronosticos"] if x["peligro"] == "inundacion_fluvial")
    pro["pronosticos"] += _en_cada_zona({**rio, "id": "masa:0", "peligro": "movimiento_masa", "dia": "2027-01-05"})
    for que, cantidad, total in (("establecimientos_salud", 153, 709), ("km_vias", 501.2, 1783.4)):
        pro["expuestos"] += _en_cada_zona(pro["expuestos"][0], que=que, cantidad=cantidad, total=total)
    return docs


#: Lo que se sale: de la ventana, de su panel o de una caja que lo recorta.
DESBORDES = """() => {
  const malos = [], raiz = document.documentElement;
  if (raiz.scrollHeight > innerHeight || raiz.scrollWidth > innerWidth) malos.push(['ventana', raiz.scrollWidth, raiz.scrollHeight]);
  for (const panel of document.querySelectorAll('.tb-hoja:not([hidden]) .tb-panel, .tb-cab')) {
    const p = panel.getBoundingClientRect();
    for (const e of panel.querySelectorAll('*:not(.visually-hidden)')) {
      const r = e.getBoundingClientRect();
      if (r.width && (r.bottom > p.bottom + 1 || r.right > p.right + 1 || e.scrollWidth > e.clientWidth + 1 && e.clientWidth && getComputedStyle(e).display !== 'inline'))
        malos.push([panel.className, e.className || e.tagName, e.textContent.slice(0, 40)]);
    }
  }
  return malos.slice(0, 8);
}"""


@pytest.mark.browser
@pytest.mark.parametrize("letra", ["browser", "browser_letras_anchas", "firefox", "webkit"])
@pytest.mark.parametrize("ancho, alto", [(1366, 768), (1920, 1080)])
@pytest.mark.parametrize("ruta", ["", "#/viene"])
def test_un_mal_dia_cabe_en_una_vista_sin_texto_cortado(abre, request, letra, ancho, alto, ruta):
    page, _ = abre(_lleno(), ruta, ancho=ancho, alto=alto, nav=request.getfixturevalue(letra))
    assert page.evaluate(DESBORDES) == []


@pytest.mark.browser
def test_lo_que_viene_cabe_con_los_textos_mas_largos(abre):
    page, _ = abre(_textos_reales(), "#/viene")
    assert "km de vía" in page.locator(".tb-zonas").inner_text()
    assert page.evaluate(DESBORDES) == []


def _salud_larga() -> dict:
    """El mismo mal día con la frase más larga que puede dar la fila de Salud: setiembre, y el dengue sin cambio."""
    docs = _lleno()
    externo = docs["externo"]
    base = next(i for i in externo["indicadores"] if i["id"] == "aviso-lluvia:20")
    externo["indicadores"] = [i for i in externo["indicadores"] if i["dimension"] != "salud"]
    for id_, valor, nombre in (("dengue-se", 20849, "Casos de dengue de la SE 48, del 29/11 al 05/12"), ("dengue-cambio", 0, "Dengue"),
                               ("defunciones-cambio", -20, "Muertes por toda causa en setiembre frente a setiembre de 2025")):
        externo["indicadores"].append({**copy.deepcopy(base), "id": f"{id_}:PE", "dimension": "salud", "valor": valor, "nombre": nombre,
                                       "nivel": None, "anterior": None, "ambito": {"nivel": "nacional", "codigo": "PE", "nombre": "Perú"}})
    return docs


@pytest.mark.browser
@pytest.mark.parametrize("letra", ["browser", "browser_letras_anchas", "firefox", "webkit"])
@pytest.mark.parametrize("ancho, alto", [(1366, 768), (1920, 1080), (390, 844)])
def test_el_dengue_y_las_muertes_caben_juntos_en_la_fila_de_salud(abre, request, letra, ancho, alto):
    page, _ = abre(_salud_larga(), ancho=ancho, alto=alto, nav=request.getfixturevalue(letra))
    fila = page.locator("[data-dimension='salud'] .tb-linea").first
    assert fila.inner_text() == ("Dengue: 20.849 casos del 29 nov al 5 dic, igual que la anterior; muertes por toda causa en setiembre: 20 % menos "
                                 "que hace un año")
    if ancho > 390:
        assert page.evaluate(DESBORDES) == []
    assert page.evaluate("document.documentElement.scrollWidth") <= ancho


def _callan() -> dict:
    """El mismo mal día, pero el aviso de lluvia dejó de llegar y los reportes internos son de hace dos días."""
    docs = _lleno()
    for i in docs["externo"]["indicadores"]:
        if i["dimension"] == "lluvia":
            i["estado"] = "atrasado"
    for r in docs["interno"]["registros"]:
        if r["tipo"] in ("continuidad", "infraestructura", "salud_personal", "equipo_seguridad", "entorno"):
            r["corte"] = "2027-01-02T12:00:00Z"
    return docs


@pytest.mark.browser
@pytest.mark.parametrize("letra", ["browser", "browser_letras_anchas", "firefox", "webkit"])
@pytest.mark.parametrize("ancho, alto", [(1366, 768), (1920, 1080)])
def test_lo_que_deja_de_llegar_no_parece_mejora_y_cabe_en_una_vista(abre, request, letra, ancho, alto):
    page, _ = abre(_callan(), ancho=ancho, alto=alto, nav=request.getfixturevalue(letra))
    assert page.locator(".tb-cab h1").inner_text().startswith("Sin dato nuevo de lluvia: estaba en rojo en ")
    assert "Estaba en rojo en" in page.locator("[data-dimension='lluvia']").inner_text()
    assert page.locator(".tb-bloque-num b").all_inner_texts() == ["Sin dato"] * 5
    assert page.locator(".tb-bloques", has_text="ayer").count() == 0
    assert page.evaluate(DESBORDES) == []


@pytest.mark.browser
@pytest.mark.parametrize("motor", ["browser", "firefox", "webkit"])
@pytest.mark.parametrize("ruta", ["", "#/viene", "#/detalle/lluvia", "#/detalle/continuidad", "#/indicadores"])
def test_en_el_telefono_no_hay_desplazamiento_horizontal(abre, request, motor, ruta):
    page, _ = abre(_lleno(), ruta, ancho=390, alto=844, nav=request.getfixturevalue(motor))
    assert page.evaluate("document.documentElement.scrollWidth") <= 390


@pytest.mark.browser
@pytest.mark.parametrize("motor", ["firefox", "webkit"])
def test_en_firefox_y_safari_se_ingresa_se_recorre_y_se_sale(abre, request, motor):
    page, _ = abre(nav=request.getfixturevalue(motor))
    page.locator(".tb-fila").first.click()
    assert page.locator("#detalle").is_visible() and page.locator("#detalle").inner_text().strip()
    page.keyboard.press("Escape")
    page.get_by_role("link", name="Lo que viene").click()
    page.locator("[data-pantalla='2']:visible").wait_for()
    page.get_by_role("link", name="Detalle", exact=True).click()
    page.locator(".tb-sub a", has_text="Agencias").click()
    page.locator("h2", has_text="Agencias que atienden").wait_for()
    page.get_by_role("button", name="Salir").click()
    page.locator("#ingreso").wait_for()
    assert page.locator("#pantallas").inner_html() == ""


# --- Indicadores ------------------------------------------------------------------------------------------------------

def _avisos(*avisos) -> dict:
    """Lo que publica el sitio en ``data/feed.json``, con un aviso por (peligro, título, nivel)."""
    hora = lambda h: (AHORA + timedelta(hours=h)).isoformat()  # noqa: E731
    items = [{"id": f"a{k}", "title": titulo, "hazards": [peligro], "institution": "DHN", "kind": "en-curso", "date": hora(-1), "url": "https://www.dhn.mil.pe/",
              "severity": {"rank": rango, "label": "Rojo"}, "valid": {"from": hora(-1), "until": hora(9)}, "geo": {"places": [{"code": "20", "name": "Piura"}]}}
             for k, (peligro, titulo, rango) in enumerate(avisos)]
    return {"generatedAt": hora(-1), "groups": [{"id": "alertas", "items": items, "sources": [{"id": "dhn", "ok": True}]}]}


def _con_avisos(page, *avisos):
    page.route("**/data/feed.json", lambda r: r.fulfill(json=_avisos(*avisos)))
    page.reload()
    page.locator(".tb-franja", has_text="Aviso rojo").wait_for()


@pytest.mark.browser
def test_cada_indicador_abre_su_ventana_y_lleva_a_una_pagina_que_existe(abre):
    page, _ = abre(ruta="#/indicadores")
    _con_avisos(page, ("calor", "Aviso de calor", 3))
    filas = page.locator(".tb-p4 .tb-fila")
    assert filas.count() > 30
    for k in range(filas.count()):
        titulo = filas.nth(k).locator("strong").inner_text()
        filas.nth(k).click()
        assert page.locator("#detalle").is_visible(), titulo
        assert len(page.locator("#detalle .tb-dialogo-cuerpo").inner_text().strip()) > 10, titulo
        page.locator("#detalle [data-cerrar]").click()
    enlaces = set(page.locator(".tb-ir").evaluate_all("l => l.map((a) => a.getAttribute('href'))"))
    secciones = re.findall(r"^VIEWS\.(\w+) =", (ROOT / "public/assets/js/app.js").read_text(encoding="utf-8"), re.M)
    for e in enlaces:
        if e.startswith("../#/"):
            assert e.removeprefix("../#/") in secciones, e
        else:
            page.evaluate("h => { location.hash = h; }", e)
            page.locator("h1:visible").first.wait_for()
            assert page.locator("text=No existe la subpestaña").count() == 0, e


@pytest.mark.browser
@pytest.mark.parametrize("ruta", ["", "#/viene"])
def test_una_alerta_de_tsunami_se_ve_en_las_dos_pantallas_y_en_la_sala_sin_desbordar(abre, ruta):
    page, _ = abre(ruta=ruta)
    _con_avisos(page, ("sismo", "Alarma de tsunami para el litoral del Perú", 3), ("incendio", "Incendios forestales", 3))
    aviso = page.get_by_role("button", name="Tsunami y 1 más")
    assert page.evaluate("document.documentElement.scrollHeight") <= 768
    assert page.evaluate("new Set([...document.querySelectorAll('.tb-franja li')].map((e) => e.offsetTop)).size") == 1, "la franja pasó a dos renglones"
    aviso.click()
    assert "Alarma de tsunami" in page.locator("#detalle").inner_text()
    page.locator("#detalle [data-cerrar]").click()
    page.set_viewport_size({"width": 1920, "height": 1080})
    page.locator("[data-sala]").click()
    assert aviso.is_visible()
    assert page.evaluate("document.documentElement.scrollHeight") <= 1080


@pytest.mark.browser
@pytest.mark.parametrize("ruta", ["", "#/viene", "#/indicadores"])
def test_la_cabecera_cabe_en_un_renglon_con_letras_anchas(abre, browser_letras_anchas, ruta):
    """La CI y muchos Linux dibujan con una letra más ancha que la de este equipo: la franja pasaba a dos renglones."""
    page, _ = abre(ruta=ruta, nav=browser_letras_anchas)
    _con_avisos(page, ("sismo", "Alarma de tsunami para el litoral del Perú", 3), ("incendio", "Incendios forestales", 3))
    renglones = "s => new Set([...document.querySelectorAll(s)].map((e) => e.offsetTop)).size"
    assert [page.evaluate(renglones, s) for s in (".tb-franja li", ".tb-nav a", ".tb-botones button")] == [1, 1, 1]


@pytest.mark.browser
def test_si_no_se_leyeron_los_avisos_la_cabecera_lo_dice_y_las_pantallas_siguen(abre):
    page, _ = abre()
    page.route("**/data/feed.json", lambda r: r.fulfill(status=404, body=""))
    page.reload()
    expect(page.locator(".tb-franja")).to_contain_text("Avisos oficiales sin dato")
    page.locator("[data-oficiales]").click()
    assert "no sabe si hay alguno" in page.locator("#detalle").inner_text()
    assert page.locator(".tb-filas .tb-fila").count() == 10


@pytest.mark.browser
def test_desde_indicadores_se_imprime_solo_indicadores(abre):
    page, _ = abre(ruta="#/indicadores")
    page.emulate_media(media="print")
    assert page.locator(".tb-hoja:visible").evaluate_all("l => l.map((h) => h.dataset.pantalla)") == ["4"]


# --- En papel -------------------------------------------------------------------------------------------------------

def _hojas(page) -> int:
    page.clock.resume()  # con el reloj detenido, el navegador nunca termina de armar el PDF
    pdf = page.pdf(prefer_css_page_size=True, print_background=False)
    return len(re.findall(rb"/Type\s*/Page\b", pdf))


@pytest.mark.browser
@pytest.mark.parametrize("ruta", ["", "#/viene"])
def test_un_mal_dia_se_imprime_en_dos_hojas_con_su_fecha_y_sin_botones(abre, ruta):
    page, _ = abre(_lleno(), ruta)
    assert _hojas(page) == 2
    page.emulate_media(media="print")
    page.set_viewport_size({"width": 1069, "height": 740})  # A4 apaisada con 7 mm de margen
    papel = page.locator(".tb-papel:visible").all_inner_texts()
    assert [("Impreso el 4 ene de 2027 a las 07:10" in t, "DATOS DE EJEMPLO" in t) for t in papel] == [(True, True)] * 2
    assert page.locator("button[data-salir]:visible, nav:visible").count() == 0
    assert page.locator(".tb-r3:visible").count() > 5
    malos = page.evaluate("""() => [...document.querySelectorAll('.tb-hoja')].filter((h) => h.offsetHeight).flatMap((h) => {
      const fondo = h.getBoundingClientRect().bottom + 1, ancho = innerWidth + 1;
      return [...h.querySelectorAll('*')].filter((e) => { const r = e.getBoundingClientRect(); return r.width && (r.bottom > fondo || r.right > ancho); }).map((e) => e.className + ': ' + e.textContent.slice(0, 40));
    }).slice(0, 8)""")
    assert malos == []


@pytest.mark.browser
def test_desde_el_detalle_se_imprime_solo_el_detalle(abre):
    page, _ = abre(ruta="#/detalle/continuidad")
    page.emulate_media(media="print")
    assert page.locator(".tb-hoja:visible").evaluate_all("l => l.map((h) => h.dataset.pantalla)") == ["3"]


@pytest.mark.browser
def test_con_tema_oscuro_el_papel_sale_claro_y_la_pantalla_vuelve(abre):
    page, _ = abre()
    page.emulate_media(color_scheme="dark")
    tinta = "getComputedStyle(document.querySelector('.tb-fila strong')).color"
    oscuro = page.evaluate(tinta)
    page.evaluate("dispatchEvent(new Event('beforeprint'))")
    claro = page.evaluate(tinta)
    page.evaluate("dispatchEvent(new Event('afterprint'))")
    assert (sum(map(int, re.findall(r"\d+", claro)[:3])) < 200, page.evaluate(tinta)) == (True, oscuro)


# --- Accesibilidad --------------------------------------------------------------------------------------------------

AXE = """async (tags) => (await axe.run(document, {runOnly: {type: 'tag', values: tags}, rules: {'heading-order': {enabled: true}}})).violations
  .map((v) => `${v.id} (${v.impact}): ${v.nodes.slice(0, 3).map((n) => n.target.join(' ')).join(' | ')}`)"""


@pytest.mark.browser
@pytest.mark.parametrize("tema", ["light", "dark"])
@pytest.mark.parametrize("ancho, alto", [(1366, 768), (390, 844)])
def test_ninguna_pantalla_incumple_wcag_segun_axe(abre, tema, ancho, alto):
    axe = importlib.util.find_spec("axe_playwright_python")
    fuente = (Path(axe.origin).parent / "axe.min.js").read_text(encoding="utf-8")
    page, _ = abre(_lleno(), ancho=ancho, alto=alto)
    page.clock.resume()  # axe espera con temporizadores
    page.emulate_media(color_scheme=tema)
    page.evaluate(fuente)
    malas = {}
    for ruta in ["#/", "#/viene", "#/indicadores", *(f"#/detalle/{x}" for x in ("lluvia", "impacto", "continuidad", "salud_personal", "inspeccion", "peligros", "medida"))]:
        page.evaluate("r => { location.hash = r; }", ruta)
        page.locator(f".tb-nav a[aria-current=page][href='{'#/detalle' if 'detalle' in ruta else ruta}']").wait_for()
        malas[ruta] = page.evaluate(AXE, ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa"])
    page.evaluate("location.hash = '#/'")
    page.locator(".tb-fila").first.click()
    malas["ventana de detalle"] = page.evaluate(AXE, ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa"])
    assert {k: v for k, v in malas.items() if v} == {}
