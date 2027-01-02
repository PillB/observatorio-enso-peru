"""Las pantallas del tablero: la lógica (con ``node --test``) y lo que solo se ve en un navegador.

Los documentos son los ejemplos sintéticos del contrato, servidos por rutas de mentira; la API real se prueba en
``test_tablero_integracion.py``.
"""

from __future__ import annotations

import copy
import importlib.util
import json
import os
import re
import subprocess
import sys
import time
from datetime import datetime, timedelta, timezone
from email.utils import format_datetime
from pathlib import Path

import pytest
import sitio_local
from playwright.sync_api import TimeoutError as PlaywrightTimeout
from enso.tablero import externo
from enso.tablero.ext_base import LIMA, Contexto, desde_iso, pedir_de
from test_geo_console import _need_node
from tools import tablero_mapa_ejemplo

expect = pytest.importorskip("playwright.sync_api").expect

ROOT = Path(__file__).resolve().parents[2]
JS = Path(__file__).parent / "js"
CONTRATO = ROOT / "docs" / "tablero" / "contrato"
EJEMPLOS = {k: json.loads((CONTRATO / "ejemplos" / f"{k}.json").read_text(encoding="utf-8")) for k in ("externo", "interno", "prospectiva", "tormentas")}
AHORA = datetime(2027, 1, 4, 12, 10, tzinfo=timezone.utc)
CABECERAS = {"Date": "Mon, 04 Jan 2027 12:10:00 GMT", "ETag": '"a"'}


@pytest.mark.parametrize("archivo", ["tablero-contraste.test.mjs", "tablero-pantallas.test.mjs", "tablero-reciente.test.mjs", "tablero-entrada.test.mjs", "tablero-temas.test.mjs", "tablero-cinco-temas.test.mjs", "tablero-vivo.test.mjs", "tablero-cifras.test.mjs", "tablero-listas.test.mjs", "tablero-indicadores.test.mjs",
                                     "tablero-cortes.test.mjs", "tablero-vias.test.mjs", "tablero-no-se-pierde.test.mjs", "tablero-fuentes-raras.test.mjs", "tablero-texto.test.mjs"])
def test_la_logica_con_node(archivo):
    r = subprocess.run([_need_node(), "--test", str(JS / archivo)], capture_output=True, text=True, timeout=120)
    assert r.returncode == 0, r.stdout[-6000:] + r.stderr[-2000:]
    assert "# fail 0" in r.stdout and "# skipped 0" in r.stdout


def test_el_contrato_detecta_sus_danos():
    r = subprocess.run([sys.executable, str(CONTRATO / "validar.py"), "--prueba"], capture_output=True, text=True, timeout=120)
    assert r.returncode == 0, r.stdout[-3000:] + r.stderr[-2000:]


# --- En el navegador ----------------------------------------------------------------------------------------------

@pytest.fixture(scope="module")
def sitio(request):
    with sitio_local.sirve(request.config.getoption("--site-dir") or ROOT / "public") as url:
        yield url


API = "**/api/tablero/**"


#: La página se llama siempre igual, pase lo que pase.
NOMBRE = "Tablero estratégico El Niño"


class Api:
    """La API de mentira: qué documentos da y con qué código. Cuenta lo que le piden."""

    def __init__(self, docs: dict, sesion: bool = True):
        self.docs, self.sesion, self.pedidos = docs, sesion, []
        self.ayer = None  # sin otro documento, ayer fue igual que hoy
        self._pagina, self._falla = None, None
        self.falla_en: dict[str, int] = {}  # una sola ruta que falla, con su código

    @property
    def falla(self):
        """«red» corta la conexión; «cuelga» no contesta nunca; un número es el código de error."""
        return self._falla

    @falla.setter
    def falla(self, cual):
        """Cortar y colgar son de Playwright: su ruta se pone solo mientras hace falta (``sitio_local.py``)."""
        if self._pagina:
            antes, ahora = (x in ("red", "cuelga") for x in (self._falla, cual))
            if ahora and not antes:
                self._pagina.route(API, self.atiende)
            elif antes and not ahora:
                self._pagina.unroute(API, self.atiende)
        self._falla = cual

    def en(self, page, documentos: bool = True) -> None:
        """Contesta desde el servidor de las pruebas a lo que pida el contexto de ``page``. Sin ``documentos``, solo la API."""
        self._pagina = page
        sitio_local.responde(page.context, self._contesta if documentos else self._solo_api)

    def _solo_api(self, route) -> None:
        if "/api/tablero/" in route.request.url:
            self.atiende(route)

    def _contesta(self, route) -> None:
        camino = route.request.url.split("?")[0]
        if "/api/tablero/" in camino:
            self.atiende(route)
        elif camino.endswith("/data/feed.json"):
            route.fulfill(json=_avisos())  # el del sitio construido cambia con cada captura
        elif re.search(r"/tablero/[^/]+/[^/]+\.json$", camino):
            documentos_publicos(route)

    def atiende(self, route):
        ruta = route.request.url.split("/api/tablero/")[1]
        self.pedidos.append(ruta)
        if self.falla == "red":
            route.abort("internetdisconnected")
        elif self.falla == "cuelga":
            return
        elif self.falla or ruta in self.falla_en:
            route.fulfill(status=self.falla or self.falla_en[ruta], headers=CABECERAS, body="<h1>Error interno</h1>")
        elif ruta in ("tormentas", "radar"):  # las que se leen sin cuenta
            route.fulfill(status=200, headers=CABECERAS, body=json.dumps(self.docs.get(ruta)))
        elif ruta == "publico":
            route.fulfill(status=200, headers=CABECERAS, json=self.docs.get("externo"))
        elif ruta == "canal":  # el servidor sin llave de cifrado: se ingresa como siempre
            route.fulfill(status=200, headers=CABECERAS, json={"canal": None})
        elif not self.sesion:
            route.fulfill(status=401, headers=CABECERAS, json={"error": "Inicie sesión."})
        else:
            route.fulfill(status=200, headers=CABECERAS, json=self.con_cuenta(ruta))

    def con_cuenta(self, ruta: str) -> dict:
        if ruta == "estado":
            return self.docs
        if ruta == "ayer":
            return self.ayer or self.docs["interno"]
        return {"usuario": "jefatura", "veTablero": True, "expiresAt": "2027-01-04T23:00:00Z"}


def documentos_publicos(route):
    """Los que escriben los robots no están en el repositorio: se sirve el ejemplo de su contrato, con el corte de ayer."""
    doc = tablero_mapa_ejemplo.publico(ROOT, route.request.url)
    carpeta, nombre = route.request.url.split("?")[0].split("/")[-2:]
    if carpeta == "estaciones":  # sin ejemplo inventado: el recorte de los de verdad, que se compara con su esquema
        doc = json.loads((ROOT / "python/tests/fixtures/estaciones" / f"sitio-{nombre}").read_text(encoding="utf-8"))
    route.fulfill(json=doc) if doc else route.fallback()


def _mira(periodo: str) -> str:
    """Quien entra por primera vez ve «Desde el 1 nov». Estas pruebas cuidan lo que ya se veía, que ahora es «Hoy»; las de cada periodo están en
    ``test_tablero_periodo.py``."""
    guarda = json.dumps({"v": 1, "orden": {}, "plegadas": [], "ocultos": {}, "periodo": periodo})
    return f"""if (!sessionStorage.getItem('prueba-periodo')) {{ sessionStorage.setItem('prueba-periodo', '1');
        localStorage.getItem('enso-tablero-preferencias-v1') || localStorage.setItem('enso-tablero-preferencias-v1', JSON.stringify({guarda})); }}"""


#: Una vuelta por la cola de la página: vuelve cuando terminó lo que estaba haciendo.
VUELTA = "() => new Promise((r) => { const c = new MessageChannel(); c.port1.onmessage = () => r(); c.port2.postMessage(0); })"


def asentada(page) -> None:
    """Espera a que la página termine de leer: con el reloj falso, adelantar un minuto vence lo que todavía se está leyendo.

    ``networkidle`` lo sabe después de medio segundo sin pedidos, y se espera en cada carga.
    En Chromium se mira lo mismo sin esa pausa: nada por leer en tres vueltas seguidas de su cola. Los otros motores siguen como estaban."""
    if page.context.browser.browser_type.name != "chromium":
        try:
            page.wait_for_load_state("networkidle")
        except PlaywrightTimeout:  # Firefox pierde a veces el aviso; lo que importa es que no quede nada por leer
            assert not page.pendientes, f"la página no terminó de leer: {sorted(r.url for r in page.pendientes)}"
        return
    hasta, quietas = time.monotonic() + 30, 0
    while quietas < 3:
        page.evaluate(VUELTA)
        quietas = 0 if page.pendientes else quietas + 1
        assert time.monotonic() < hasta, f"la página no terminó de leer: {sorted(r.url for r in page.pendientes)}"


@pytest.fixture
def abre(browser, sitio, request):
    """abre(docs, …) → (página, api). Falla si la página deja un error en la consola o pide algo a un tercero."""
    contextos, fallas = [], []

    def _abre(docs=None, ruta="", sesion=True, ancho=1366, alto=768, nav=None, ahora=AHORA, periodo="hoy"):
        ctx = (nav or browser).new_context(viewport={"width": ancho, "height": alto}, locale="es-PE")
        if periodo:  # sin él, nadie eligió nada: abre como la primera vez
            ctx.add_init_script(_mira(periodo))
        contextos.append(ctx)
        page, api = ctx.new_page(), Api(copy.deepcopy(EJEMPLOS) if docs is None else docs, sesion)
        page.on("pageerror", lambda e: fallas.append(str(e)))
        page.on("request", lambda r: None if r.url.startswith(sitio) else fallas.append(f"pide a un tercero: {r.url}"))
        page.pendientes = set()
        page.on("request", page.pendientes.add)
        for fin in ("requestfinished", "requestfailed"):
            page.on(fin, page.pendientes.discard)
        # De un error la página no lee el cuerpo, y sin leerlo Chromium no lo da por terminado: con que haya contestado, basta.
        page.on("response", lambda r: page.pendientes.discard(r.request) if r.status >= 400 else None)
        page.clock.install(time=ahora)
        api.en(page)
        page.goto(f"{sitio}/tablero/{ruta}")
        page.wait_for_selector(".tb-hoja:not([hidden]) > :not(.tb-papel)" if sesion else "#ingreso:visible")
        page.locator(".tb-avances", has_text="Cargando").wait_for(state="hidden")  # las líneas propias llegan después
        asentada(page)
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


NOMBRE_DE = {"externo": "Frente externo", "interno": "Frente interno", "prospectiva": "Lluvia prevista"}


@pytest.mark.browser
@pytest.mark.parametrize("cual", [*NOMBRE_DE, None])
def test_la_cabecera_nombra_la_parte_que_es_de_ejemplo(abre, cual):
    page, _ = abre(_solo_demo(cual))
    assert page.locator(".tb-cab .tb-ejemplo").all_inner_texts() == ([f"{NOMBRE_DE[cual]}: datos de ejemplo"] if cual else [])


def _con_hechos_graves() -> dict:
    """90 fallecidos por huaicos y tres cierres en la Panamericana Sur, con lo interno y la proyección de ejemplo."""
    docs = {k: {**d, "demo": k != "externo"} for k, d in copy.deepcopy(EJEMPLOS).items()}
    externo = docs["externo"]["indicadores"]
    base = {**next(i for i in externo if i["id"] == "aviso-lluvia:20"), "nivel": None, "estado": "vigente", "datosHasta": "2027-01-03T23:21:00Z"}
    pais, arequipa = {"nivel": "pais", "codigo": "PE", "nombre": "Perú"}, {"nivel": "departamento", "codigo": "04", "nombre": "Arequipa"}
    externo.append({**base, "id": "fallecidos-huaicos:PE", "familia": "fallecidos-huaicos", "dimension": "quebradas", "ambito": pais, "valor": 90, "unidad": "fallecidos", "nombre": "Fallecidos por huaicos"})
    externo.append({**base, "id": "vias:04", "familia": "vias", "dimension": "transporte", "ambito": arequipa, "valor": 3, "unidad": "tramos", "nombre": "Tramos cerrados"})
    externo += [{**base, "id": f"tramo:{k}", "familia": "tramo", "dimension": "transporte", "valor": None, "unidad": "estado", "ambito": {"nivel": "distrito", "codigo": "040307", "nombre": "Ocoña (Arequipa)"},
                 "nombre": f"Panamericana Sur, km {k}+000, cerrada por derrumbe. Tramo: A - B"} for k in (1, 5, 9)]
    return docs


@pytest.mark.browser
@pytest.mark.parametrize("letra", ["browser", "browser_letras_anchas"])
@pytest.mark.parametrize("ancho, alto", [(1366, 768), (1920, 1080)])
def test_el_nombre_y_la_etiqueta_mas_larga_van_en_un_renglon_y_lo_grave_en_la_cinta(abre, request, letra, ancho, alto):
    """La noticia del día como título parecía una clasificación. El nombre no cambia; la noticia sigue, con quien informa, en la cinta."""
    page, _ = abre(_con_hechos_graves(), ancho=ancho, alto=alto, nav=request.getfixturevalue(letra))
    assert page.locator(".tb-cab h1").inner_text() == NOMBRE
    assert page.locator(".tb-cab .tb-ejemplo").inner_text() == "Frente interno y Lluvia prevista: datos de ejemplo"
    cinta = page.locator("#cinta").inner_text()
    assert "Al menos 90 fallecidos por huaicos" in cinta and "Panamericana Sur cerrada en 3 lugares de Arequipa" in cinta and "COEN" in cinta and "MTC" in cinta
    altos = page.locator(".tb-cab h1, .tb-cab .tb-ejemplo").evaluate_all("l => l.map((e) => e.offsetHeight / parseFloat(getComputedStyle(e).lineHeight))")
    assert max(altos) < 2, altos  # la etiqueta tiene su relleno: dos renglones pasarían de 2
    assert page.evaluate("document.documentElement.scrollHeight") <= alto and page.evaluate("document.documentElement.scrollWidth") <= ancho


@pytest.mark.browser
def test_si_todo_es_de_ejemplo_se_dice_sin_nombrar_partes(abre):
    page, _ = abre()
    assert page.locator(".tb-cab .tb-ejemplo").all_inner_texts() == ["Datos de ejemplo"]
    page.evaluate("() => { location.hash = '#/viene'; }")
    page.locator("#t-medidas").wait_for()
    assert page.locator(".tb-cab .tb-ejemplo").all_inner_texts() == ["Datos de ejemplo"]


ROTULO = "Frente interno: datos de ejemplo"
PANELES = {  # con solo lo interno inventado, qué rótulo lleva cada panel que se ve
    "": {"t-afuera": [], "t-mapa": [], "t-adentro": ["Datos de ejemplo"]},
    "#/viene": {"t-previstos": [], "t-mapa-viene": [], "t-medidas": [ROTULO]},
    **{f"#/detalle/{x}": {"t-detalle": []} for x in ("lluvia", "agua", "transporte", "combustible", "medicinas")},
    **{f"#/detalle/{x}": {"t-detalle": [ROTULO]} for x in ("continuidad", "infraestructura", "salud_personal", "equipo_seguridad", "entorno", "inspeccion", "peligros", "medida")},
}


@pytest.mark.browser
@pytest.mark.parametrize("letra", ["browser", "browser_letras_anchas"])
@pytest.mark.parametrize(("ancho", "alto", "sala"), [(1366, 768, False), (390, 844, False), (1920, 1080, True)])
def test_lo_interno_lleva_su_rotulo_en_cada_pantalla_y_lo_de_afuera_no(abre, sitio, request, letra, ancho, alto, sala):
    page, _ = abre(_solo_demo("interno"), ancho=ancho, alto=alto, nav=request.getfixturevalue(letra))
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
    for boton, dice in (('[data-tema="inundacion"]', []), ('[data-bloque="continuidad"]', [ROTULO]), ("[data-vencidos]", ["Datos de ejemplo"]), ("[data-fuentes]", [])):
        page.locator(boton).first.click()
        assert page.locator("#detalle .tb-ejemplo").all_inner_texts() == dice, boton
        page.locator("#detalle [data-cerrar]").click()
    page.evaluate("() => { location.hash = '#/viene'; }")
    page.locator("[data-zonas]").click()
    assert page.locator("#detalle .tb-ejemplo").all_inner_texts() == [ROTULO], "la tabla de zonas lleva la capacidad inventada"
    page.locator("#detalle [data-cerrar]").click()
    page.locator("[data-tabla]").click()
    page.locator("#detalle [data-zona]").first.click()
    assert page.locator("#detalle .tb-ejemplo").count() == 0, "la ventana de una zona solo muestra la lluvia prevista"
    page.locator("#detalle [data-cerrar]").click()
    page.emulate_media(media="print")
    assert "FRENTE INTERNO: DATOS DE EJEMPLO" in page.locator(".tb-papel").first.inner_text()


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


def _version_nueva(api):
    api.docs["externo"] = {"schema": "tablero-externo/3", "indicadores": "otra cosa"}


#: Falla provocada → qué dice la página y cuánto tarda en saberlo. Lo último válido sigue a la vista con su hora.
FALLAS = {
    "sin_red": (lambda api: setattr(api, "falla", "red"), "Sin conexión con el servidor. Lo que ve es de las 07:10.", 0),
    "error_500": (lambda api: setattr(api, "falla", 500), "El servidor respondió 500. Lo que ve es de las 07:10.", 0),
    "cuelga": (lambda api: setattr(api, "falla", "cuelga"), "El servidor no responde. Lo que ve es de las 07:10.", 20_000),
    "version_nueva": (_version_nueva, "Llegó una versión nueva de los indicadores externos", 0),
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
    assert "modelo atrasado" in page.locator("[data-pantalla='2'] .tb-mapa-pie").inner_text() or "modelo del" in page.locator("[data-pantalla='2'] .tb-mapa-pie").inner_text()
    page.locator("[data-tabla]").click()
    celdas = page.locator(".tb-lluvia tbody tr").first.locator("td.tb-prob b").all_inner_texts()
    assert celdas == ["74 %", "30 %"]


@pytest.mark.browser
def test_con_teclado_se_abre_el_detalle_se_lee_la_fuente_y_se_vuelve(abre):
    page, _ = abre()
    page.focus("[data-tema='inundacion']")
    page.keyboard.press("Enter")
    assert page.evaluate("document.activeElement.id") == "detalle-titulo"
    page.locator("#detalle [data-dimension='lluvia']").press("Enter")  # del tema a su fila, y de la fila a sus lugares
    assert page.evaluate("document.activeElement.id") == "detalle-titulo"
    enlace = page.locator("#detalle a").first
    assert enlace.get_attribute("href").startswith("https://")
    assert len(page.context.pages) == 1
    page.keyboard.press("Escape")
    assert page.evaluate("document.activeElement.dataset.tema") == "inundacion"
    page.clock.run_for(61_000)  # la consulta de cada minuto redibuja y no pierde el sitio
    assert page.evaluate("document.activeElement.dataset.tema") == "inundacion"


def _lluvia_en_calma(docs: dict) -> list[dict]:
    """El aviso de los departamentos que el día de ejemplo no trae: sin los 25 no se puede afirmar que no hay ninguno."""
    una = next(i for i in docs["externo"]["indicadores"] if i["id"].startswith("aviso-lluvia:") and i["ambito"]["nivel"] == "departamento")
    hay = {i["id"] for i in docs["externo"]["indicadores"]}
    todos = (f"{k:02d}" for k in range(1, 26))
    return [{**una, "id": f"aviso-lluvia:{k}", "ambito": {**una["ambito"], "codigo": k, "nombre": f"Departamento {k}"}} for k in todos if f"aviso-lluvia:{k}" not in hay]


@pytest.mark.browser
def test_sin_dato_no_se_confunde_con_sin_peligro_ni_en_grises(abre):
    docs = copy.deepcopy(EJEMPLOS)
    for i in docs["externo"]["indicadores"]:
        if i["dimension"] in ("lluvia", "rios") and i["nivel"]:
            i["nivel"]["rango"] = 0
    rio = next(i for i in docs["externo"]["indicadores"] if i["dimension"] == "rios" and i["nivel"])
    docs["externo"]["indicadores"].append(rio | {"id": "rio-estacion:ejemplo"})  # sin estaciones su número diría «s/d», y el tema, «Incompleto»
    pais = {"nivel": "pais", "codigo": "PE", "nombre": "Perú"}
    umbral = rio | {"id": "rio-umbral:PE", "ambito": pais, "nivel": None, "valor": 0, "denominador": 126}  # tiene corte: si no llega, tampoco se sabe
    chira = umbral | {"id": "caudal-maximo:PECHP-SULLANA", "ambito": {"nivel": "estacion", "codigo": "PECHP-SULLANA", "nombre": "Río Chira, Sullana (Piura)"}, "denominador": None, "unidad": "m3/s", "valor": 900}
    docs["externo"]["indicadores"] += [umbral, chira]  # el Chira también tiene corte
    docs["externo"]["indicadores"] += _lluvia_en_calma(docs)
    page, _ = abre(docs)
    # El tablero reemplaza #pantallas al recibir las líneas propias. Leer los tres nodos en la misma
    # tarea JS evita medir el estilo de un elemento que se separó del DOM entre localizarlo y evaluarlo.
    vistos = page.evaluate("""() => Object.fromEntries(["inundacion", "huaicos", "sanitario"].map(d => {
        const e = document.querySelector(`.tb-tema:has([data-tema="${d}"]) .tb-tema-cab button[data-explica]`);
        if (!e || !e.isConnected) return [d, null];
        const forma = e.querySelector(".tb-luz path");
        return [d, [!!forma, (e.querySelector(".tb-luz .visually-hidden") ?? e).textContent.split(":")[0]]];
    }))""")
    assert vistos == {"inundacion": [True, "Verde"], "huaicos": [False, "Sin dato"], "sanitario": [False, "Sin dato"]}, "con nivel, una forma; sin dato, la palabra"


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
    assert len(titulos) == 24 and len(set(titulos.values())) == 24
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
                                        ("medida", ["Trasladar la atención", "Vencida"]), ("peligros", ["no una lista oficial", "7. Aniegos"])])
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


def _cortes() -> dict:
    """Tres cortes con su ficha y uno sin ella, sobre el documento de ejemplo."""
    docs = copy.deepcopy(EJEMPLOS)
    otros = [i for i in docs["externo"]["indicadores"] if i["dimension"] != "agua"]
    base = {**otros[0], "dimension": "agua", "nivel": None, "denominador": None, "anterior": None, "enlace": None, "motivo": None, "estado": "vigente", "unidad": "conexiones"}
    dia = f"{AHORA.astimezone(LIMA):%d/%m}"
    texto = f"Tipo: imprevista. Servicio: agua potable. Motivo: rotura de tubería de agua potable. SEDAPAL, Comas. Reposición prevista: {dia} 23:55. Dirección: AV. DE EJEMPLO 123"
    rojo = {"rango": None, "texto": "15,9 horas seguidas", "escala": "equipo", "original": "rojo"}
    lugares = [("150103", "Ate (Lima)", 31823), ("150114", "La Molina (Lima)", 3865), ("240103", "La Cruz (Tumbes)", 4515)]
    cortes = [{**base, "id": f"corte-imprevisto:{c}", "nombre": texto, "valor": v, "nivel": rojo, "ambito": {"nivel": "distrito", "codigo": c, "nombre": n}} for c, n, v in lugares]
    sin = {**cortes[0], "id": "corte-imprevisto:9", "valor": None, "nivel": None, "ambito": {"nivel": "departamento", "codigo": "08", "nombre": "Cusco"}}
    cuenta = {**base, "id": "agua-cortes:PE", "nombre": "Cortes de agua en curso", "unidad": "cortes", "valor": 4, "ambito": {"nivel": "nacional", "codigo": "PE", "nombre": "Perú"}}
    docs["externo"]["indicadores"] = [*otros, *cortes, sin, cuenta]
    return docs


#: Texto que se sale de la caja del detalle o que otra caja recorta.
CORTADO = """() => { const caja = document.querySelector('.tb-agua').getBoundingClientRect();
  return [...document.querySelectorAll('.tb-agua *:not(.visually-hidden):not(svg *)')].filter((e) => e.getBoundingClientRect().right > caja.right + 1).map((e) => e.className || e.tagName).slice(0, 5); }"""


@pytest.mark.browser
@pytest.mark.parametrize("ancho, alto", [(1366, 768), (390, 844)])
def test_el_detalle_de_agua_tiene_resumen_y_mapa(abre, ancho, alto):
    page, _ = abre(_cortes(), "#/detalle/agua", ancho=ancho, alto=alto)
    assert page.locator(".tb-zona h3").all_inner_texts()[0].startswith("Lima Metropolitana")
    assert page.evaluate(CORTADO) == []
    page.click("[data-agua=mapa]")
    page.wait_for_selector(".tb-recuadro")
    assert page.locator(".tb-recuadro path.tb-z3").count() == 2 and page.locator(".tb-pais path.tb-z3").count() == 3
    assert page.locator(".tb-horario tbody tr").count() == 4
    assert page.evaluate("document.activeElement.dataset.agua") == "mapa"
    assert page.evaluate(CORTADO) == [] and page.evaluate("document.documentElement.scrollWidth <= innerWidth")


def _cerro_azul() -> dict:
    """Los dos registros de Cerro Azul de diciembre de 2026, corridos a la hora de esta prueba: van 701 horas y faltan 148."""
    docs, inicio, medio, fin = _cortes(), *(AHORA + timedelta(hours=h) for h in (-701, -360, 148))
    largo = next(i for i in docs["externo"]["indicadores"] if i["id"] == "corte-imprevisto:150103")
    dia = lambda t: f"{t.astimezone(LIMA):%d/%m %H:%M}"  # noqa: E731
    largo |= {"nombre": largo["nombre"].replace(f"{AHORA.astimezone(LIMA):%d/%m} 23:55", dia(fin)), "datosHasta": f"{medio.astimezone(timezone.utc):%Y-%m-%dT%H:%M:%SZ}",
              "ambito": {"nivel": "distrito", "codigo": "150504", "nombre": "Cerro Azul (Cañete, Lima)"}, "nivel": {**largo["nivel"], "texto": f"849 horas seguidas, del {dia(inicio)} al {dia(fin)} en 2 registros"}}
    return docs


def _cabe(page) -> bool:
    return page.evaluate(CORTADO) == [] and page.evaluate("document.documentElement.scrollWidth <= innerWidth")


@pytest.mark.browser
@pytest.mark.parametrize("ancho, alto", [(1366, 768), (390, 844)])
def test_el_corte_mas_largo_se_explica_entero_en_la_portatil_y_en_el_telefono(abre, ancho, alto):
    page, _ = abre(_cerro_azul(), "#/detalle/agua", ancho=ancho, alto=alto)
    dato = page.locator(".tb-dato", has_text="el más largo")
    dice = " ".join(dato.inner_text().split())
    assert dice.startswith("35 días en Cerro Azul, del ") and dice.endswith("van 29 días y faltan 6 días, según lo anunciado; junta 2 registros seguidos de la misma zona")
    assert dato.evaluate("(e) => e.scrollWidth <= e.clientWidth && e.scrollHeight <= e.clientHeight + 1"), "se lee entero"
    assert _cabe(page)
    page.click("[data-agua=mapa]")
    assert "en 2 registros seguidos de la misma zona" in page.locator("[data-id='corte-imprevisto:150103']").inner_text()
    assert _cabe(page)


def _vias() -> dict:
    """Dos cierres vecinos en Arequipa, uno en Puno y dos restringidas, con el reporte de ayer."""
    docs = copy.deepcopy(EJEMPLOS)
    otros = [i for i in docs["externo"]["indicadores"] if i["dimension"] != "transporte"]
    base = {**otros[0], "dimension": "transporte", "nivel": None, "denominador": None, "anterior": None, "enlace": None, "valor": None, "estado": "atrasado",
            "motivo": "El último reporte es el del 26/12", "unidad": "tramo"}
    hechos = [("tramo:1", "040206", "Ocoña (Arequipa)", "Panamericana Sur, km 780+050 a 780+100, cerrada por erosión de plataforma. Tramo: Atico - Ocoña"),
              ("tramo:2", "040303", "Atico (Arequipa)", "Panamericana Sur, km 722+800 a 735+000, cerrada por derrumbe. Tramo: Atico - Ocoña"),
              ("tramo:3", "210307", "Ollachea (Puno)", "Corredor Vial Interoceánico Sur, km 251+520 a 253+700, cerrada por huaico. Ruta alterna: Puerto Maldonado - Puente Inambari - Urcos - Juliaca"),
              ("via-limitada:4", "150728", "San Mateo (Lima)", "Carretera Central, km 95+800 a 99+000, paso restringido por huaico; un solo carril"),
              ("via-demora:5", "230101", "Tacna (Tacna)", "PE-38, km 1+200 a 1+400, paso restringido por vandalismo / daño por negligencia a terceros")]
    total = {**base, "id": "vias:PE", "nombre": "Vías nacionales interrumpidas", "unidad": "tramos afectados", "valor": 3, "denominador": 9,
             "ambito": {"nivel": "nacional", "codigo": "PE", "nombre": "Perú"}}
    docs["externo"]["indicadores"] = [*otros, total, *({**base, "id": i, "nombre": n, "ambito": {"nivel": "distrito", "codigo": c, "nombre": d}} for i, c, d, n in hechos)]
    return docs


#: Nombres del mapa que tapan el punto rojo de otro distrito.
TAPADOS = """() => { const caja = (e) => e.getBoundingClientRect(), textos = [...document.querySelectorAll('.tb-vias svg text')].map(caja);
  return [...document.querySelectorAll('.tb-vias circle.tb-z3')].map(caja).filter((c) => { const x = c.left + c.width / 2, y = c.top + c.height / 2;
    return textos.some((t) => x > t.left && x < t.right && y > t.top && y < t.bottom); }).length; }"""


@pytest.mark.browser
@pytest.mark.parametrize("ancho, alto", [(1366, 768), (390, 844)])
def test_el_detalle_de_vias_tiene_resumen_por_ruta_y_mapa(abre, ancho, alto):
    page, _ = abre(_vias(), "#/detalle/transporte", ancho=ancho, alto=alto)
    assert page.locator(".tb-zona h3").first.inner_text().startswith("Panamericana Sur") and page.evaluate(CORTADO) == []
    page.click("[data-transporte=mapa]")
    page.wait_for_selector(".tb-vias .tb-pais")
    cuantos = {x: page.locator(x).count() for x in (".tb-vias circle.tb-z3", ".tb-con-cierre", ".tb-vias-tabla tbody tr")}
    assert list(cuantos.values()) == [3, 2, 5] and page.evaluate(TAPADOS) == 0
    assert page.evaluate("document.activeElement.dataset.transporte") == "mapa"
    assert page.evaluate(CORTADO) == [] and page.evaluate("document.documentElement.scrollWidth <= innerWidth")


@pytest.mark.browser
def test_en_la_ventana_de_agua_tambien_se_cambia_de_pestana(abre):
    page, _ = abre(_cortes())
    page.click("[data-tema=servicios]")
    page.click("#detalle [data-dimension=agua]")
    page.click("dialog [data-agua=mapa]")
    page.wait_for_selector("dialog .tb-recuadro")
    assert page.evaluate(CORTADO) == []
    page.click("dialog [data-agua=resumen]")
    assert page.locator("dialog .tb-zona").count() == 3 and page.locator("dialog .tb-recuadro").count() == 0


# --- Todo en una vista ----------------------------------------------------------------------------------------------

DEPS = [("20", "Piura"), ("24", "Tumbes"), ("14", "Lambayeque"), ("13", "La Libertad"), ("06", "Cajamarca"), ("02", "Áncash"), ("22", "San Martín"),
        ("09", "Huancavelica")]


DIMENSIONES = ("lluvia", "rios", "quebradas", "agua", "transporte", "salud", "impacto", "social", "alimentos", "enfen")


def _en_cada_zona(x: dict, **cambios) -> list[dict]:
    return [{**copy.deepcopy(x), **cambios, "ambito": {"nivel": "departamento", "codigo": c, "nombre": n}} for c, n in DEPS]


def _hechos_y_antecedentes(plantilla: dict) -> list[dict]:
    """Cinco cortes imprevistos con su resumen, una protesta y tres antecedentes de octubre: llenan la cinta y los agravantes."""
    pais = {"nivel": "nacional", "codigo": "PE", "nombre": "Perú"}
    base = {**plantilla, "nivel": None, "valor": None, "denominador": None, "anterior": None, "enlace": None}
    corte = "Tipo: imprevista. Servicio: agua potable. Motivo: rotura de línea de impulsión. SEDAPAL, Comas. Reposición prevista: 05/01 18:00"
    hechos = [{**base, "id": f"corte-imprevisto:{k}", "dimension": "agua", "nombre": corte} for k in range(5)]
    gas = [{**base, "id": f"emergencia-suministro:1-{c}", "dimension": "transporte", "nombre": "Suministro de gas natural en emergencia, 040-2026-MINEM-VMH",
            "ambito": {"nivel": "departamento", "codigo": c, "nombre": n}} for c, n in DEPS[:4]]
    faltan = [{**x, "id": f"medicina-falta:{k}", "dimension": "salud", "nombre": "Hospital de ejemplo: falta de vacunas"} for k, x in enumerate(gas)]
    conteos = [{**base, "id": f"{f}:PE", "dimension": d, "ambito": pais, "valor": 4} for f, d in (("combustible", "transporte"), ("medicinas", "salud"))]
    cuenta = {**base, "id": "agua-imprevistos:PE", "dimension": "agua", "ambito": pais, "valor": 5, "denominador": 5, "unidad": "cortes en curso"}
    viejos = [{**base, "id": f"viejo-{d}:PE", "dimension": d, "ambito": pais, "nombre": "Muertes por diarrea de 2026, hasta la SE 48, con las que se investigan",
               "valor": 1435435, "unidad": "episodios", "datosHasta": "2026-11-01T04:59:59Z", "fuente": "lenta"} for d in ("salud", "social", "alimentos")]
    return [*hechos, cuenta, *gas, *faltan, *conteos, *viejos]


def _lleno() -> dict:
    """Un mal día: rojo en ocho departamentos que ayer no tenían aviso, todas las dimensiones con dato, más zonas de las que
    caben, y seis medidas que vencieron sin que nadie las decidiera."""
    docs = copy.deepcopy(EJEMPLOS)
    rojo = next(i for i in docs["externo"]["indicadores"] if i["id"] == "aviso-lluvia:20")
    rojo["anterior"] = {"valor": 1, "datosHasta": "2027-01-03T12:00:00Z"}
    for dim in DIMENSIONES:
        docs["externo"]["indicadores"] += _en_cada_zona(rojo, id=f"x-{dim}:0", dimension=dim)
    docs["externo"]["indicadores"] += _hechos_y_antecedentes(rojo)
    docs["externo"]["indicadores"].append({**rojo, "id": "luz-cortes:PE", "dimension": "transporte", "nombre": "Cortes de luz que empezaron en las últimas 24 horas", "unidad": "cortes",
                                           "ambito": {"nivel": "nacional", "codigo": "PE", "nombre": "Perú"}, "valor": 13, "nivel": None, "anterior": None})
    for x in [x for x in docs["prospectiva"]["pronosticos"] if x["peligro"] == "lluvia"]:
        docs["prospectiva"]["pronosticos"] += _en_cada_zona(x)[1:]
    medida = next(r for r in docs["interno"]["registros"] if r["tipo"] == "medida")
    docs["interno"]["registros"] += [{**medida, "id": f"medida:m{k}", "titulo": f"{medida['titulo']} y avisar a los clientes ({k})", "estado": "propuesta", "vence": "2027-01-03",
                                      "plazo": "mediano", "area": "gestion_riesgo"} for k in range(6)]
    lenta = {**docs["externo"]["fuentes"][0], "id": "lenta", "clase": "reporte", "maxAtrasoHoras": 9600}
    docs["externo"]["fuentes"].append(lenta)
    return docs


def _con_luz_y_rojos(*rojos: str) -> dict:
    """Los cortes de luz con su renglón y, además de Agua, los temas de ``rojos`` en rojo sin un número que los explique: el 29 de diciembre de 2026
    coincidieron la luz y la emergencia de Energía, y la pantalla pedía bajar."""
    docs = _lleno()
    ids = {"energia": "emergencia-suministro", "alimentos": "x-alimentos", "social": "x-social"}
    fuera = {"x-transporte", "x-agua", *ids.values()} - {ids[r] for r in rojos}
    externo = docs["externo"]["indicadores"] = [i for i in docs["externo"]["indicadores"] if i["id"].partition(":")[0] not in fuera]
    base = {**next(i for i in externo if i["id"] == "luz-cortes:PE")}
    externo += [{**base, "id": f"{familia}:PE", "dimension": dimension, "valor": valor, "denominador": total, "unidad": unidad, "nombre": nombre} for familia, dimension, valor, total, unidad, nombre in (
        ("vias", "transporte", 15, 139, "tramos", "Vías nacionales interrumpidas"), ("luz-abiertos", "transporte", 2, None, "cortes", "Cortes de luz imprevistos aún sin retorno"),
        ("fallecidos-huaicos", "quebradas", 64, None, "fallecidos", "Fallecidos por huaicos"), ("fallecidos-lluvias", "lluvia", 3, None, "fallecidos", "Fallecidos por lluvias"))]
    return docs


@pytest.mark.browser
@pytest.mark.parametrize("ancho, alto", [(1366, 768), (1920, 1080)])
@pytest.mark.parametrize("rojos", [("energia",), ("energia", "alimentos"), ("energia", "alimentos", "social")])
@pytest.mark.parametrize("letra", ["browser", "browser_letras_anchas"])
def test_la_luz_y_los_rojos_que_ningun_numero_explica_caben_a_la_vez(abre, request, letra, rojos, ancho, alto):
    page, _ = abre(_con_luz_y_rojos(*rojos), ancho=ancho, alto=alto, nav=request.getfixturevalue(letra))
    tarjeta = page.locator(".tb-tema", has=page.locator("[data-tema=servicios]"))
    assert tarjeta.locator(".tb-kpi [data-kpi=luz]").is_visible() and tarjeta.locator(".tb-tema-mas:not(.tb-en-linea) > span").count() == len({*rojos} - {"alimentos"}) + 1, "los alimentos tienen su ventana"
    assert page.evaluate("document.documentElement.scrollHeight") <= alto and page.evaluate("document.documentElement.scrollWidth") <= ancho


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
  // La zona del dedo es más grande que el botón y no se ve: cuenta para la ventana, y no como un texto que se sale.
  const sinDedo = new CSSStyleSheet(); sinDedo.replaceSync(':is(.tb-i, .tb-tono)::after { content: none !important; }'); document.adoptedStyleSheets.push(sinDedo);
  for (const panel of document.querySelectorAll('.tb-hoja:not([hidden]) .tb-panel, .tb-cab')) {
    const p = panel.getBoundingClientRect();
    for (const e of panel.querySelectorAll('*:not(.visually-hidden)')) {
      const r = e.getBoundingClientRect(), corre = e.parentElement.closest('.tb-corre') || e.closest('.tb-desvios'); // la lista que se corre y el mapa tapan lo que les sobra
      if (r.width && (!corre && (r.bottom > p.bottom + 1 || r.right > p.right + 1) || !(e instanceof SVGGraphicsElement) && e.scrollWidth > e.clientWidth + 1 && e.clientWidth && getComputedStyle(e).display !== 'inline'))
        malos.push([panel.className, e.className || e.tagName, e.textContent.slice(0, 40)]);
    }
  }
  document.adoptedStyleSheets.pop();
  return malos.slice(0, 8);
}"""


@pytest.mark.browser
@pytest.mark.parametrize("letra", ["browser", "browser_letras_anchas", "firefox", "webkit"])
@pytest.mark.parametrize("ancho, alto", [(1366, 768), (1920, 1080)])
@pytest.mark.parametrize("ruta", ["", "#/viene"])
def test_un_mal_dia_cabe_en_una_vista_sin_texto_cortado(abre, request, letra, ancho, alto, ruta):
    page, _ = abre(_lleno(), ruta, ancho=ancho, alto=alto, nav=request.getfixturevalue(letra))
    assert page.evaluate(DESBORDES) == []
    assert ruta == "" or page.locator(".tb-agrava + dl > div").count() == 3


def _dia_real() -> tuple[dict, datetime]:
    """El documento del 24 de diciembre de 2026, con los textos largos de verdad: los inventados son más cortos."""
    corte = desde_iso("2026-12-24T15:00:00Z")
    ruta = Path(__file__).parent / "fixtures/tablero/externo"
    estado = json.loads((ruta / "estado-inicial.json").read_text(encoding="utf-8"))
    doc, _ = externo.documento(Contexto(corte, pedir_de(ruta), estado), corte)
    return {"externo": doc, "interno": None, "prospectiva": None}, corte


@pytest.mark.browser
@pytest.mark.parametrize("letra", ["browser", "browser_letras_anchas", "firefox", "webkit"])
@pytest.mark.parametrize("ancho, alto", [(1366, 768), (1920, 1080)])
def test_un_dia_real_cabe_en_una_vista_sin_texto_cortado(abre, request, monkeypatch, letra, ancho, alto):
    docs, corte = _dia_real()
    monkeypatch.setitem(CABECERAS, "Date", format_datetime(corte, usegmt=True))
    page, _ = abre(docs, ancho=ancho, alto=alto, nav=request.getfixturevalue(letra), ahora=corte)
    assert page.locator("[data-seccion='afuera'] .tb-tema").count() == 5
    assert page.evaluate(DESBORDES) == []


@pytest.mark.browser
def test_cada_fila_esta_en_un_solo_tema_y_un_rojo_nunca_queda_solo_en_el_detalle(abre):
    """Las quince filas están una vez cada una: en el detalle de su tema o, si no es de ninguno de los cinco, al pie. Y la tarjeta nombra
    la fila que la pone en rojo, aunque ninguno de sus dos números la cuente o ese número hoy falte. Solo los alimentos no se nombran:
    no dan color a la tarjeta y tienen su propia ventana."""
    page, _ = abre(_lleno())
    vistas, sin_nombrar = page.locator("[data-seccion=afuera] [data-dimension]").evaluate_all("l => l.map(e => e.dataset.dimension)"), []
    for tema in page.locator("[data-tema]").evaluate_all("l => l.map(e => e.dataset.tema)"):
        tarjeta = page.locator(".tb-tema", has=page.locator(f"[data-tema={tema}]")).inner_text()
        page.locator(f"[data-tema={tema}]").click()
        for fila in page.locator("#detalle [data-dimension]").all():
            vistas.append(fila.get_attribute("data-dimension"))
            titulo = fila.locator("strong").inner_text()
            if fila.locator(".tb-r3").count() and titulo not in tarjeta and not (titulo == "Lluvia" and "aviso de lluvia" in tarjeta):
                sin_nombrar.append(titulo)
        page.locator("#detalle [data-cerrar]").click()
    assert sorted(vistas) == sorted({*DIMENSIONES, "combustible", "luz", "lagunas", "medicinas", "enfermedades"})
    assert sin_nombrar == ["Alimentos"]


@pytest.mark.browser
def test_la_cinta_corre_se_detiene_y_abre_el_detalle(abre):
    page, _ = abre(_lleno())
    en_x = "() => document.querySelector('.tb-cinta-tren').getBoundingClientRect().x"
    marcha = "() => document.querySelector('.tb-cinta-tren').getAnimations()[0].playState"
    antes = page.evaluate(en_x)
    for _ in range(50):  # hasta cinco segundos: una máquina lenta tarda en dar el primer paso
        if page.evaluate(en_x) < antes - 5:
            break
        page.wait_for_timeout(100)
    assert page.evaluate(en_x) < antes - 5
    page.click("[data-detiene]")
    assert page.evaluate(marcha) == "paused" and page.get_attribute("[data-detiene]", "aria-pressed") == "true"
    page.clock.run_for(61_000)  # se vuelve a consultar y a dibujar: la cinta sigue detenida
    assert page.evaluate(marcha) == "paused"
    page.locator("[data-alerta=agua]").first.focus()
    page.keyboard.press("Enter")
    expect(page.locator("#detalle-titulo")).to_have_text("Agua")
    expect(page.locator("#detalle tbody tr").first).to_contain_text("Tipo: imprevista. Servicio: agua potable")


@pytest.mark.browser
def test_con_la_cinta_avanzada_la_alerta_enfocada_queda_a_la_vista(abre):
    """Las primeras ya salieron por la izquierda y las últimas no han entrado: con el teclado, todas se ven enteras."""
    page, _ = abre(_lleno())
    page.evaluate("""() => { const a = document.querySelector('.tb-cinta-tren').getAnimations()[0]; a.currentTime = a.effect.getTiming().duration * 0.6; }""")
    botones = page.locator(".tb-cinta ul").first.locator("button")
    ve = """() => { const via = document.querySelector('.tb-cinta-via'), v = via.getBoundingClientRect(), e = document.activeElement.getBoundingClientRect();
      return [e.left >= v.left - 1, e.right <= v.right + 1 || Math.abs(e.left - v.left) <= 1, via.scrollLeft]; }"""
    botones.first.focus()
    assert page.evaluate(ve) == [True, True, 0]
    for _ in range(botones.count() - 1):
        page.keyboard.press("Tab")
        page.wait_for_timeout(30)
        assert page.evaluate(ve) == [True, True, 0]
    expect(botones.last).to_be_focused()
    page.evaluate("document.activeElement.blur()")
    assert page.evaluate("document.querySelector('.tb-cinta-via').scrollLeft") == 0


def _con_lluvia_callada() -> dict:
    """Un mal día en el que el aviso rojo de lluvia dejó de llegar: la cinta sigue llena de los otros temas."""
    docs = _lleno()
    for i in docs["externo"]["indicadores"]:
        if i["dimension"] == "lluvia":
            i.update(estado="atrasado", motivo="SENAMHI: no respondió")
    return docs


@pytest.mark.browser
@pytest.mark.parametrize("ancho, alto", [(1366, 768), (390, 844)])
def test_la_cinta_con_rojos_dice_que_puede_faltar_otro(abre, ancho, alto):
    page, _ = abre(_con_lluvia_callada(), ancho=ancho, alto=alto)
    assert page.locator(".tb-cinta ul").first.locator("button").count() > 1
    expect(page.locator(".tb-cinta-falta")).to_contain_text("Puede faltar algún rojo: ")
    assert page.evaluate("document.documentElement.scrollWidth") <= ancho
    assert ancho < 1000 or page.evaluate(DESBORDES) == []


@pytest.mark.browser
def test_la_marcha_llega_al_final_de_la_lista_con_la_letra_mas_grande(abre):
    """Cambiar la letra con la cinta en marcha no la redibuja: tiene que recorrer el ancho nuevo de la lista."""
    page, _ = abre(_lleno())
    resto = """() => { const tren = document.querySelector('.tb-cinta-tren'), a = tren.getAnimations()[0];
      document.querySelector('.tb-cinta').style.fontSize = '2rem'; a.pause(); a.currentTime = a.effect.getTiming().duration - 1;
      return Math.abs(tren.lastElementChild.getBoundingClientRect().x - document.querySelector('.tb-cinta-via').getBoundingClientRect().x); }"""
    assert page.evaluate(resto) < 5


@pytest.mark.browser
def test_con_movimiento_reducido_la_cinta_no_corre(abre, browser):
    page, _ = abre(_lleno())
    page.emulate_media(reduced_motion="reduce")
    page.reload()
    page.wait_for_selector(".tb-cinta-via")
    assert page.locator("[data-detiene]").count() == 0 and page.locator(".tb-cinta ul").count() == 1


@pytest.mark.browser
@pytest.mark.parametrize("foco", ["[data-alerta=agua]", "[data-detiene]"])
def test_reducir_movimiento_con_la_pagina_abierta_detiene_la_cinta_y_conserva_el_foco(abre, foco):
    page, _ = abre(_lleno())
    page.locator(foco).first.focus()
    corriendo = page.locator(".tb-cinta-tren ul").first.inner_text()
    dice = page.evaluate("document.activeElement.textContent")
    page.emulate_media(reduced_motion="reduce")
    expect(page.locator("[data-detiene]")).to_have_count(0)
    assert page.evaluate("document.querySelector('.tb-cinta-tren').getAnimations().length") == 0
    assert page.locator(".tb-cinta ul").count() == 1 and page.locator(".tb-cinta ul").inner_text() == corriendo
    assert page.evaluate("document.activeElement.textContent") == dice or foco == "[data-detiene]" and page.evaluate("document.activeElement.className") == "tb-cinta-via"
    page.locator("[data-alerta]").last.focus()  # con teclado, la última se desplaza hasta verse
    assert page.evaluate("() => { const v = document.querySelector('.tb-cinta-via').getBoundingClientRect(), e = document.activeElement.getBoundingClientRect(); return e.left < v.right && e.right > v.left; }")
    page.emulate_media(reduced_motion="no-preference")
    expect(page.locator("[data-detiene]")).to_have_count(1)
    assert page.evaluate("document.querySelector('.tb-cinta-tren').getAnimations()[0].playState") == "paused"  # la alerta sigue enfocada


def _solo_un_rojo() -> dict:
    """Los ejemplos con una sola alerta en la cinta."""
    docs = copy.deepcopy(EJEMPLOS)
    for i in docs["externo"]["indicadores"]:
        if i["id"].partition(":")[0] in {"vias", "tramo", "emergencia-suministro"}:
            i["valor"] = i["valor"] and 0
    return docs


@pytest.mark.browser
def test_con_una_sola_alerta_el_foco_de_detener_pasa_a_la_lista(abre):
    page, _ = abre(_solo_un_rojo())
    assert page.locator(".tb-cinta ul").first.locator("button").count() == 1
    page.locator("[data-detiene]").focus()
    page.emulate_media(reduced_motion="reduce")
    expect(page.locator(".tb-cinta-via")).to_be_focused()


@pytest.mark.browser
def test_si_la_lista_cambia_de_orden_el_foco_sigue_en_la_misma_alerta(abre):
    page, api = abre(_lleno())
    enfocada = page.locator(".tb-cinta ul").first.locator("[data-alerta=rios]")
    enfocada.focus()
    dice = enfocada.inner_text()
    antes = page.locator("[data-alerta]").first.inner_text()
    api.docs["externo"]["indicadores"] = [i for i in api.docs["externo"]["indicadores"] if i["dimension"] != "lluvia"]
    page.clock.run_for(61_000)
    expect(page.locator("[data-alerta]").first).not_to_have_text(antes)
    assert page.evaluate("document.activeElement.innerText") == dice
    assert page.evaluate("document.querySelector('.tb-cinta-tren').getAnimations()[0].playState") == "paused"
    api.docs["externo"]["indicadores"] = [i for i in api.docs["externo"]["indicadores"] if i["dimension"] != "rios"]
    page.clock.run_for(61_000)
    expect(page.locator("[data-detiene]")).to_be_focused()  # su alerta ya no está


@pytest.mark.browser
def test_el_foco_no_pasa_a_otro_corte_cuando_el_enfocado_termina(abre):
    docs = _lleno()
    cortes = [i for i in docs["externo"]["indicadores"] if i["id"].startswith("corte-imprevisto:")][:3]
    for n, corte in enumerate(cortes):
        corte["nombre"] = f"Tipo: imprevista. Corte número {n}"
    page, api = abre(docs)
    page.locator(".tb-cinta ul").first.locator("button", has_text="Corte número 1").focus()
    api.docs["externo"]["indicadores"] = [i for i in api.docs["externo"]["indicadores"] if i["id"] != cortes[1]["id"]]
    page.clock.run_for(61_000)
    expect(page.locator(".tb-cinta ul").first.locator("button", has_text="Corte número 1")).to_have_count(0)
    assert page.locator(".tb-cinta ul").first.locator("button", has_text="Corte número").count() == 2
    expect(page.locator("[data-detiene]")).to_be_focused()


@pytest.mark.browser
def test_el_foco_sigue_en_la_unica_alerta_de_su_tema_aunque_cambie_su_texto(abre):
    page, api = abre(_lleno())
    enfocada = page.locator(".tb-cinta ul").first.locator("[data-alerta=rios]")
    enfocada.focus()
    dice = enfocada.inner_text()
    api.docs["externo"]["indicadores"] = [i for i in api.docs["externo"]["indicadores"] if i["dimension"] != "rios" or i["ambito"]["nombre"] != "Piura"]
    page.clock.run_for(61_000)
    expect(enfocada).not_to_have_text(dice)
    expect(enfocada).to_be_focused()


@pytest.mark.browser
def test_al_cambiar_el_dia_la_cinta_vuelve_a_escribir_las_horas(abre, monkeypatch):
    """Con las mismas alertas, la hora de un hecho del 4 de enero se escribe con su fecha el día 3 y sin ella el día 4."""
    monkeypatch.setitem(CABECERAS, "Date", "Mon, 04 Jan 2027 04:58:30 GMT")
    page, _ = abre(_lleno())
    hora = page.locator(".tb-cinta ul").first.locator("[data-alerta=rios] time")
    expect(hora).to_have_text("4 ene")
    monkeypatch.setitem(CABECERAS, "Date", "Mon, 04 Jan 2027 05:01:00 GMT")
    page.clock.run_for(61_000)
    expect(hora).to_have_text("07:00")


@pytest.mark.browser
def test_sin_los_indicadores_de_afuera_la_cinta_no_dice_que_no_hay_rojos(abre):
    page, _ = abre({**copy.deepcopy(EJEMPLOS), "externo": None})
    expect(page.locator("#cinta")).to_contain_text("Sin dato de avisos ni eventos")


@pytest.mark.browser
def test_la_pantalla_principal_distingue_un_rojo_del_tablero_de_uno_oficial(abre, monkeypatch):
    """El 24 de diciembre: lluvia trae el nivel del SENAMHI; agua y transporte los pinta el tablero."""
    docs, corte = _dia_real()
    monkeypatch.setitem(CABECERAS, "Date", format_datetime(corte, usegmt=True))
    page, _ = abre(docs, ahora=corte)
    dice = {}
    for tema, fila in (("inundacion", "lluvia"), ("servicios", "agua"), ("servicios", "transporte")):
        assert (page.locator(f"[data-seccion=afuera] [data-explica='tema:{tema}'] .tb-luz-equipo").count() == 1) == (tema == "servicios")
        page.click(f"[data-tema={tema}]")
        dice[fila] = page.locator(f"#detalle [data-dimension={fila}]").inner_text()
        page.locator("#detalle [data-cerrar]").click()
    assert {tema: "criterio del tablero" in texto for tema, texto in dice.items()} == {"lluvia": False, "agua": True, "transporte": True}
    assert "00:00" not in dice["transporte"], "el MTC informa el día del hecho, no su hora"


@pytest.mark.browser
def test_cada_alerta_de_la_cinta_dice_su_origen(abre):
    page, _ = abre(_lleno())
    textos = page.locator(".tb-cinta ul").first.locator("button").all_inner_texts()
    assert textos and all(any(o in t for o in ("Oficial", "Modelo", "Registro manual", "Criterio operativo del tablero")) for t in textos)


@pytest.mark.browser
def test_sin_sesion_la_cinta_no_se_ve_ni_queda_en_la_pagina(abre):
    page, _ = abre(sesion=False)
    assert page.locator("#cinta").is_hidden() and page.inner_html("#cinta") == ""


@pytest.mark.browser
@pytest.mark.parametrize("letra", ["browser", "browser_letras_anchas"])
def test_lo_que_viene_cabe_con_los_textos_mas_largos(abre, request, letra):
    """Con la letra propia de cada máquina entraba aquí y no en CI: la prueba lleva las dos."""
    page, _ = abre(_textos_reales(), "#/viene", nav=request.getfixturevalue(letra))
    assert "Km de vía" in page.locator("[data-seccion='previstos']").inner_text()
    assert page.evaluate(DESBORDES) == []


def _con_lluvia_corregida() -> dict:
    docs = _textos_reales()
    for q in (q for x in docs["prospectiva"]["pronosticos"] for q in x["probabilidades"] if q["evento"] == "lluvia24h>20mm"):
        q.update(p=round(min(q["p"], 0.49), 2), pModelo=q["p"])
    return docs


@pytest.mark.browser
@pytest.mark.parametrize("letra", ["browser", "browser_letras_anchas"])
@pytest.mark.parametrize("ancho, alto", [(1366, 768), (1920, 1080)])
def test_lo_que_viene_cabe_con_la_lluvia_corregida(abre, request, letra, ancho, alto):
    """Corregida, el número cambia de nombre («con 40 % o más de lluvia fuerte») y es más largo."""
    page, _ = abre(_con_lluvia_corregida(), "#/viene", ancho=ancho, alto=alto, nav=request.getfixturevalue(letra))
    assert re.search(r"Ciudad(es)? con 40.% o más de lluvia fuerte", page.locator("[data-seccion='previstos']").inner_text())
    assert page.evaluate(DESBORDES) == []


def _salud_larga() -> dict:
    """El mismo mal día con la frase más larga que puede dar la fila de Salud: setiembre, y el dengue sin cambio."""
    docs = _lleno()
    externo = docs["externo"]
    base = next(i for i in externo["indicadores"] if i["id"] == "aviso-lluvia:20")
    externo["indicadores"] = [i for i in externo["indicadores"] if i["dimension"] not in ("salud", "alimentos")]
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
    assert page.evaluate(DESBORDES if ancho > 390 else "[]") == []
    page.click("[data-tema='enfermedades']")
    fila = page.locator("#detalle [data-dimension='salud'] .tb-linea").first
    assert fila.inner_text() == ("Dengue: 20.849 casos del 29 nov al 5 dic, igual que la anterior; muertes por toda causa en setiembre: 20 % menos "
                                 "que hace un año")
    assert page.evaluate("document.documentElement.scrollWidth") <= ancho
    assert page.locator("#detalle .tb-dialogo-cuerpo").evaluate("e => e.scrollWidth <= e.clientWidth")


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
    assert page.locator(".tb-cab h1").inner_text() == NOMBRE
    assert "No llegó un dato más nuevo" in page.locator(".tb-tema", has=page.locator("[data-tema='inundacion']")).inner_text()
    assert page.locator(".tb-bloque-num b").all_inner_texts() == ["Sin dato"] * 5
    assert page.locator(".tb-bloques", has_text="ayer").count() == 0
    assert page.evaluate(DESBORDES) == []
    page.click("[data-tema='inundacion']")
    assert "Estaba en rojo en" in page.locator("#detalle [data-dimension='lluvia']").inner_text()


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
    page.locator("[data-tema]").first.click()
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


def _radar_de_hace(minutos: int) -> dict:
    """El ejemplo del contrato con todas sus horas corridas: la imagen de Piura tiene esos minutos a la hora del servidor de mentira."""
    texto = (CONTRATO / "ejemplos/radar.json").read_text(encoding="utf-8")
    corre = AHORA - timedelta(minutes=minutos) - datetime.fromisoformat(json.loads(texto)["radares"][0]["imagen"])
    return {**json.loads(re.sub(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ", lambda m: f"{datetime.fromisoformat(m[0]) + corre:%Y-%m-%dT%H:%M:%SZ}", texto)), "demo": False}


@pytest.mark.browser
@pytest.mark.parametrize("ancho, alto", [(1366, 768), (390, 844)])
def test_el_radar_de_piura_y_lima_sale_primero_en_indicadores_y_abre_su_ventana(abre, ancho, alto):
    radar = _radar_de_hace(12)
    page, _ = abre(ruta="#/indicadores", ancho=ancho, alto=alto)
    ciudades = page.locator(".tb-clase-ciudad")
    expect(ciudades.locator("strong")).to_have_text(["Satélite, próximas horas"] * 2)
    page.route("**/api/tablero/radar", lambda r: r.fulfill(json=radar))
    page.reload()
    expect(ciudades.locator("strong")).to_have_text(["Radar, próximas 2 horas", "Satélite, próximas horas"] * 2)
    assert page.evaluate("document.documentElement.scrollWidth") <= ancho
    ciudades.locator(".tb-fila", has_text="Radar").last.click()
    expect(page.locator("#detalle")).to_contain_text("ve tormentas, no garúa")
    page.locator("#detalle [data-cerrar]").click()
    page.route("**/api/tablero/radar", lambda r: r.fulfill(status=503, body=""))
    page.reload()
    expect(ciudades.locator(".tb-fila", has_text="No se pudo leer el pronóstico de radar")).to_have_count(2)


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
    assert "No se pudieron leer los avisos oficiales" in page.locator("#detalle").inner_text()
    assert page.locator("[aria-labelledby=t-afuera] [data-tema]").count() == 5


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
    assert page.locator(".tb-r3:visible, .tb-luz-3 svg:visible").count() > 5  # el rojo también se imprime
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
    tinta = "getComputedStyle(document.querySelector('.tb-tema h3')).color"
    oscuro = page.evaluate(tinta)
    page.evaluate("dispatchEvent(new Event('beforeprint'))")
    claro = page.evaluate(tinta)
    page.evaluate("dispatchEvent(new Event('afterprint'))")
    assert (sum(map(int, re.findall(r"\d+", claro)[:3])) < 200, page.evaluate(tinta)) == (True, oscuro)


# --- Accesibilidad --------------------------------------------------------------------------------------------------

#: La cinta va pegada al pie: lo que tapa se alcanza al deslizar, y axe lo mide sin deslizar. Se suelta mientras mide, y ella también se revisa.
#: Que no tape lo que se enfoca lo cuida ``test_tablero_cinta_pie.py`` con el tabulador.
AXE = """async (tags) => { const cinta = document.querySelector('#cinta'); cinta?.style.setProperty('position', 'static');
    const malas = (await axe.run(document, {runOnly: {type: 'tag', values: tags}, rules: {'heading-order': {enabled: true}}})).violations
  .map((v) => `${v.id} (${v.impact}): ${v.nodes.slice(0, 3).map((n) => n.target.join(' ')).join(' | ')}`);
    cinta?.style.removeProperty('position');
    return malas; }"""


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
    page.locator("[data-tema]").first.click()
    malas["ventana de detalle"] = page.evaluate(AXE, ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa"])
    assert {k: v for k, v in malas.items() if v} == {}


@pytest.mark.browser
def test_en_indicadores_desempeno_va_pegado_a_alertas(abre):
    """«Riesgos» es más larga que «Alertas»: sin su propia columna, dejaba un hueco del alto de la diferencia."""
    page, _ = abre(ruta="#/indicadores")
    borde = lambda clase, lado: page.locator(f".tb-clase-{clase}").evaluate(f"(e) => e.getBoundingClientRect().{lado}")  # noqa: E731
    assert 0 < borde("desempeno", "top") - borde("alerta", "bottom") < 20
    assert 0 < borde("metrica", "top") - max(borde("riesgo", "bottom"), borde("desempeno", "bottom")) < 20
