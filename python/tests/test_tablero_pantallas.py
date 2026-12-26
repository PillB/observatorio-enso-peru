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

expect = pytest.importorskip("playwright.sync_api").expect

ROOT = Path(__file__).resolve().parents[2]
JS = Path(__file__).parent / "js"
CONTRATO = ROOT / "docs" / "tablero" / "contrato"
EJEMPLOS = {k: json.loads((CONTRATO / "ejemplos" / f"{k}.json").read_text(encoding="utf-8")) for k in ("externo", "interno", "prospectiva")}
AHORA = datetime(2027, 1, 4, 12, 10, tzinfo=timezone.utc)
CABECERAS = {"Date": "Mon, 04 Jan 2027 12:10:00 GMT", "ETag": '"a"'}


@pytest.mark.parametrize("archivo", ["tablero-contraste.test.mjs", "tablero-pantallas.test.mjs"])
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
        self.falla = None  # «red» corta la conexión; un número es el código de error

    def atiende(self, route):
        ruta = route.request.url.split("/api/tablero/")[1]
        self.pedidos.append(ruta)
        if self.falla == "red":
            route.abort("internetdisconnected")
        elif self.falla:
            route.fulfill(status=self.falla, headers=CABECERAS, body="<h1>Error interno</h1>")
        elif not self.sesion:
            route.fulfill(status=401, headers=CABECERAS, json={"error": "Inicie sesión."})
        elif ruta == "estado":
            route.fulfill(status=200, headers=CABECERAS, json=self.docs)
        elif ruta == "ayer":
            route.fulfill(status=200, headers=CABECERAS, json=self.ayer or self.docs["interno"])
        else:
            route.fulfill(status=200, headers=CABECERAS, json={"veTablero": True, "expiresAt": "2027-01-04T23:00:00Z"})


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
        page.goto(f"{sitio}/tablero/{ruta}")
        page.wait_for_selector(".tb-hoja:not([hidden]) > :not(.tb-papel)" if sesion else "#ingreso:visible")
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


@pytest.mark.browser
@pytest.mark.parametrize("cual", ["externo", "interno", "prospectiva", None])
def test_dice_datos_de_ejemplo_si_lo_es_cualquiera_de_los_tres(abre, cual):
    page, _ = abre(_solo_demo(cual))
    assert page.locator(".tb-cab .tb-ejemplo").count() == (1 if cual else 0)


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
    assert "DEMO-03" in page.locator("#detalle").inner_text()
    api.sesion = False
    page.clock.run_for(61_000)
    page.wait_for_selector(".tb-avisos p")
    assert page.locator("#detalle").inner_html() == ""
    assert "DEMO-" not in page.content()
    assert "venció" in page.locator(".tb-avisos").inner_text()


def _version_dos(api):
    api.docs["externo"] = {"schema": "tablero-externo/2", "indicadores": "otra cosa"}


#: Falla provocada → qué dice la página. Lo último válido sigue a la vista con su hora.
FALLAS = {
    "sin_red": (lambda api: setattr(api, "falla", "red"), "Sin conexión con el servidor. Lo que ve es de las 07:10."),
    "error_500": (lambda api: setattr(api, "falla", 500), "El servidor respondió 500. Lo que ve es de las 07:10."),
    "version_2": (_version_dos, "Llegó una versión nueva de los indicadores externos"),
}


@pytest.mark.browser
@pytest.mark.parametrize("ruta, hoja", [("", 1), ("#/viene", 2)])
@pytest.mark.parametrize("cual", FALLAS)
def test_una_falla_se_dice_y_conserva_lo_ultimo_valido(abre, cual, ruta, hoja):
    page, api = abre(ruta=ruta)
    lo_de_antes = page.locator(f".tb-hoja[data-pantalla='{hoja}']").inner_text()
    provoca, dice = FALLAS[cual]
    provoca(api)
    page.clock.run_for(61_000)
    page.wait_for_selector(".tb-avisos p")
    assert dice in page.locator(".tb-avisos").inner_text()
    assert page.locator(f".tb-hoja[data-pantalla='{hoja}']").inner_text() == lo_de_antes
    api.falla, api.docs = None, copy.deepcopy(EJEMPLOS)
    page.clock.run_for(61_000)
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
    estilo = "e => { const c = getComputedStyle(e); return [c.backgroundImage !== 'none', c.borderTopStyle, e.textContent]; }"
    vistos = {d: page.locator(f"[data-dimension='{d}'] .tb-chip").evaluate(estilo) for d in ("rios", "quebradas", "salud")}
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
    assert "DEMO-03" in page.locator("[data-pantalla='3']").inner_text()
    api.sesion = False
    page.clock.run_for(61_000)
    page.wait_for_selector(".tb-avisos p")
    assert "Sin datos internos" in page.locator("[data-pantalla='3']").inner_text()
    assert "DEMO-" not in page.content()


@pytest.mark.browser
@pytest.mark.parametrize("hoja, dice", [("continuidad", ["Cerrada por", "600", "DEMO-01"]), ("infraestructura", ["Moderado", "En curso"]), ("salud_personal", ["menos de 5", "180", "Vivienda afectada"]),
                                        ("equipo_seguridad", ["5 de 8", "alarmas"]), ("entorno", ["Vigilante", "inundación"]), ("inspeccion", ["Agencia de ejemplo 1", "10 ene"]),
                                        ("medida", ["Trasladar la atención", "Vencida"]), ("peligros", ["Orden provisional", "7. Aniegos"])])
def test_cada_subpestana_de_adentro_lista_sus_registros(abre, hoja, dice):
    docs = copy.deepcopy(EJEMPLOS)
    next(r for r in docs["interno"]["registros"] if r["tipo"] == "medida")["vence"] = "2027-01-03"
    page, _ = abre(docs, f"#/detalle/{hoja}")
    texto = page.locator("[data-pantalla='3'] table").first.locator("xpath=..").inner_text()
    assert [d for d in dice if d.lower() not in texto.lower()] == []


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
    """Un mal día: rojo en ocho departamentos, todas las dimensiones con dato y más zonas de las que caben."""
    docs = copy.deepcopy(EJEMPLOS)
    rojo = next(i for i in docs["externo"]["indicadores"] if i["id"] == "aviso-lluvia:20")
    for dim in DIMENSIONES:
        docs["externo"]["indicadores"] += _en_cada_zona(rojo, id=f"x-{dim}:0", dimension=dim)
    for x in [x for x in docs["prospectiva"]["pronosticos"] if x["peligro"] == "lluvia"]:
        docs["prospectiva"]["pronosticos"] += _en_cada_zona(x)[1:]
    medida = next(r for r in docs["interno"]["registros"] if r["tipo"] == "medida")
    docs["interno"]["registros"] += [{**medida, "id": f"medida:m{k}", "titulo": f"{medida['titulo']} y avisar a los clientes ({k})"} for k in range(6)]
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
@pytest.mark.parametrize("motor", ["browser", "firefox", "webkit"])
@pytest.mark.parametrize("ruta", ["", "#/viene", "#/detalle/lluvia", "#/detalle/continuidad"])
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
    for ruta in ["#/", "#/viene", *(f"#/detalle/{x}" for x in ("lluvia", "impacto", "continuidad", "salud_personal", "inspeccion", "peligros", "medida"))]:
        page.evaluate("r => { location.hash = r; }", ruta)
        page.locator(f".tb-nav a[aria-current=page][href='{'#/detalle' if 'detalle' in ruta else ruta}']").wait_for()
        malas[ruta] = page.evaluate(AXE, ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa"])
    page.evaluate("location.hash = '#/'")
    page.locator(".tb-fila").first.click()
    malas["ventana de detalle"] = page.evaluate(AXE, ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa"])
    assert {k: v for k, v in malas.items() if v} == {}


# --- Preferencias de presentación (documentos sintéticos del contrato) ------------------------

@pytest.mark.browser
@pytest.mark.parametrize("ancho,alto", [(1366, 768), (1920, 1080), (320, 740)])
def test_plegar_no_cuadra_recupera_espacio_y_no_pierde_evidencia(abre, ancho, alto):
    page, _ = abre(ancho=ancho, alto=alto)
    panel = page.locator("[aria-labelledby=t-afuera]")
    boton = page.get_by_role("button", name="Plegar No cuadra", exact=True)
    evidencia = page.locator("#tb-contraste").inner_text()
    ancho_antes = panel.bounding_box()["width"]
    boton.focus()
    page.keyboard.press("Enter")
    expect(page.get_by_role("button", name="Desplegar No cuadra")).to_have_attribute("aria-expanded", "false")
    expect(page.locator("#tb-contraste")).to_be_hidden()
    expect(page.locator(".tb-contraste-resumen")).to_be_visible()
    # Casos del ejemplo enumerados independientemente en tablero-contraste.test.mjs: 1 contradice, 2 faltan, 3 cuadran.
    assert page.locator(".tb-contraste-resumen dd").all_inner_texts() == ["1", "2", "3"]
    expect(page.get_by_role("button", name="Desplegar No cuadra")).to_be_focused()
    if ancho >= 1100:
        assert panel.bounding_box()["width"] > ancho_antes + 100
    assert page.evaluate("document.documentElement.scrollWidth") <= ancho
    page.reload()
    expect(page.get_by_role("button", name="Desplegar No cuadra")).to_be_visible()
    page.get_by_role("button", name="Desplegar No cuadra").click()
    expect(page.locator("#tb-contraste")).to_be_visible()
    assert page.locator("#tb-contraste").inner_text() == evidencia


@pytest.mark.browser
def test_temas_son_preferencias_no_filtro_de_alertas_ni_de_impresion(abre):
    page, _ = abre()
    titular_antes = page.locator(".tb-cab h1").inner_text()
    total = page.locator("[data-dimension]").count()
    page.get_by_role("button", name="Personalizar temas").click()
    page.get_by_role("checkbox", name="Lluvia", exact=True).uncheck()
    page.get_by_role("checkbox", name="Alimentos", exact=True).uncheck()
    page.get_by_role("button", name="Aplicar temas").click()
    expect(page.locator("[data-dimension=lluvia]")).to_be_visible()
    expect(page.locator("[data-dimension=alimentos]")).to_be_hidden()
    expect(page.locator(".tb-cab h1")).to_have_text(titular_antes)
    expect(page.locator(".tb-temas-resumen")).to_contain_text(f"1 de {total} temas oculto")
    page.clock.run_for(61_000)
    expect(page.locator("[data-dimension=alimentos]")).to_be_hidden()
    page.reload()
    expect(page.locator("[data-dimension=alimentos]")).to_be_hidden()
    page.get_by_role("button", name="Plegar No cuadra").click()
    page.emulate_media(media="print")
    expect(page.locator("[data-dimension=alimentos]")).to_be_visible()
    expect(page.locator("#tb-contraste")).to_be_visible()
    page.emulate_media(media="screen")
    page.get_by_role("button", name="Personalizar temas").click()
    page.get_by_role("button", name="Restablecer temas").click()
    expect(page.locator("[data-dimension=alimentos]")).to_be_visible()


@pytest.mark.browser
def test_un_tema_oculto_reaparece_si_llega_una_alerta_al_actualizar(abre):
    page, api = abre()
    page.get_by_role("button", name="Personalizar temas").click()
    page.get_by_role("checkbox", name="Alimentos", exact=True).uncheck()
    page.get_by_role("checkbox", name="Lluvia", exact=True).uncheck()
    page.get_by_role("button", name="Aplicar temas").click()
    expect(page.locator("[data-dimension=alimentos]")).to_be_hidden()
    # Sintético: misma forma del aviso oficial de lluvia, ahora en otra dimensión.
    alerta = copy.deepcopy(api.docs["externo"]["indicadores"][0])
    alerta.update(id="alerta-futura:PE", dimension="alimentos")
    api.docs["externo"]["indicadores"].append(alerta)
    page.clock.run_for(61_000)
    expect(page.locator("[data-dimension=alimentos] .tb-r3")).to_be_visible()
    # Otra deriva: el documento sigue siendo /1, pero omite ambas dimensiones. No equivale a una mejora.
    validos = copy.deepcopy(api.docs["externo"])
    api.docs["externo"]["indicadores"] = [
        i for i in validos["indicadores"] if i["dimension"] not in {"lluvia", "alimentos"}
    ]
    page.clock.run_for(61_000)
    expect(page.locator("[data-dimension=alimentos] .tb-sin_dato")).to_be_visible()
    expect(page.locator("[data-dimension=lluvia] .tb-sin_dato")).to_be_visible()
    api.docs["externo"] = validos
    page.clock.run_for(61_000)
    expect(page.locator("[data-dimension=alimentos] .tb-r3")).to_be_visible()
    _version_dos(api)
    page.clock.run_for(61_000)
    expect(page.locator(".tb-avisos")).to_contain_text("versión nueva")
    expect(page.locator("[data-dimension=alimentos] .tb-r3")).to_be_visible()


@pytest.mark.browser
def test_preferencia_incompatible_restaura_vista_y_avisa(abre):
    page, _ = abre()
    page.evaluate("""() => localStorage.setItem('enso-tablero-preferencias-v1',
        JSON.stringify({v: 2, plegado: true, ocultos: ['alimentos']}))""")
    page.reload()
    expect(page.locator(".tb-avisos")).to_contain_text("No se pudieron leer las preferencias")
    expect(page.locator("[data-dimension=alimentos]")).to_be_visible()
    expect(page.get_by_role("button", name="Plegar No cuadra")).to_be_visible()


@pytest.mark.browser
@pytest.mark.parametrize("tema", ["light", "dark"])
def test_preferencias_plegadas_y_dialogo_sin_infracciones_axe(abre, tema):
    page, _ = abre(ancho=390, alto=844)
    page.clock.resume()
    page.emulate_media(color_scheme=tema)
    fuente = Path(importlib.util.find_spec("axe_playwright_python").origin).parent / "axe.min.js"
    page.evaluate(fuente.read_text(encoding="utf-8"))
    page.get_by_role("button", name="Plegar No cuadra").press("Space")
    expect(page.get_by_role("button", name="Desplegar No cuadra")).to_be_focused()
    tags = ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa"]
    assert page.evaluate(AXE, tags) == []
    page.get_by_role("button", name="Personalizar temas").click()
    assert page.evaluate(AXE, tags) == []
    page.keyboard.press("Escape")
    expect(page.get_by_role("button", name="Personalizar temas")).to_be_focused()


@pytest.mark.browser
@pytest.mark.parametrize("cerrar", ["Escape", "Cerrar"])
def test_el_dialogo_restaura_el_foco_despues_del_redibujado(abre, cerrar):
    page, _ = abre()
    boton = page.get_by_role("button", name="Personalizar temas")
    boton.evaluate("el => el.setAttribute('data-antes', 'si')")
    boton.click()
    page.clock.run_for(61_000)
    expect(page.locator("[data-antes]")).to_have_count(0)
    if cerrar == "Escape":
        page.keyboard.press("Escape")
    else:
        page.get_by_role("button", name="Cerrar", exact=True).click()
    expect(page.get_by_role("button", name="Personalizar temas")).to_be_focused(timeout=2000)
