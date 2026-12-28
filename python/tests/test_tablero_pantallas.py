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
from email.utils import format_datetime
from pathlib import Path

import pytest
from enso.tablero import externo
from enso.tablero.ext_base import Contexto, desde_iso, pedir_de
from test_geo_console import _need_node
from tools import tablero_mapa_ejemplo

expect = pytest.importorskip("playwright.sync_api").expect

ROOT = Path(__file__).resolve().parents[2]
JS = Path(__file__).parent / "js"
CONTRATO = ROOT / "docs" / "tablero" / "contrato"
EJEMPLOS = {k: json.loads((CONTRATO / "ejemplos" / f"{k}.json").read_text(encoding="utf-8")) for k in ("externo", "interno", "prospectiva", "tormentas")}
AHORA = datetime(2027, 1, 4, 12, 10, tzinfo=timezone.utc)
CABECERAS = {"Date": "Mon, 04 Jan 2027 12:10:00 GMT", "ETag": '"a"'}


@pytest.mark.parametrize("archivo", ["tablero-contraste.test.mjs", "tablero-pantallas.test.mjs", "tablero-reciente.test.mjs"])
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
        elif ruta == "tormentas":  # la única que se lee sin cuenta
            route.fulfill(status=200, headers=CABECERAS, json=self.docs.get("tormentas"))
        elif not self.sesion:
            route.fulfill(status=401, headers=CABECERAS, json={"error": "Inicie sesión."})
        elif ruta == "estado":
            route.fulfill(status=200, headers=CABECERAS, json=self.docs)
        elif ruta == "ayer":
            route.fulfill(status=200, headers=CABECERAS, json=self.ayer or self.docs["interno"])
        else:
            route.fulfill(status=200, headers=CABECERAS, json={"veTablero": True, "expiresAt": "2027-01-04T23:00:00Z"})


def documentos_publicos(route):
    """Los que escriben los robots no están en el repositorio: se sirve el ejemplo de su contrato, con el corte de ayer."""
    doc = tablero_mapa_ejemplo.publico(ROOT, route.request.url)
    route.fulfill(json=doc) if doc else route.fallback()


@pytest.fixture
def abre(browser, sitio, request):
    """abre(docs, …) → (página, api). Falla si la página deja un error en la consola o pide algo a un tercero."""
    contextos, fallas = [], []

    def _abre(docs=None, ruta="", sesion=True, ancho=1366, alto=768, nav=None, ahora=AHORA):
        ctx = (nav or browser).new_context(viewport={"width": ancho, "height": alto}, locale="es-PE")
        contextos.append(ctx)
        page, api = ctx.new_page(), Api(copy.deepcopy(EJEMPLOS) if docs is None else docs, sesion)
        page.on("pageerror", lambda e: fallas.append(str(e)))
        page.on("request", lambda r: None if r.url.startswith(sitio) else fallas.append(f"pide a un tercero: {r.url}"))
        page.clock.install(time=ahora)
        page.route("**/api/tablero/**", api.atiende)
        page.route("**/tablero/*/*.json", documentos_publicos)
        page.goto(f"{sitio}/tablero/{ruta}")
        page.wait_for_selector(".tb-hoja:not([hidden]) > :not(.tb-papel)" if sesion else "#ingreso:visible")
        page.locator(".tb-avances", has_text="Cargando").wait_for(state="hidden")  # las líneas propias llegan después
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
    assert len(titulos) == 20 and len(set(titulos.values())) == 20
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
    """Un mal día: rojo en ocho departamentos, todas las dimensiones con dato y más zonas de las que caben."""
    docs = copy.deepcopy(EJEMPLOS)
    rojo = next(i for i in docs["externo"]["indicadores"] if i["id"] == "aviso-lluvia:20")
    for dim in DIMENSIONES:
        docs["externo"]["indicadores"] += _en_cada_zona(rojo, id=f"x-{dim}:0", dimension=dim)
    docs["externo"]["indicadores"] += _hechos_y_antecedentes(rojo)
    for x in [x for x in docs["prospectiva"]["pronosticos"] if x["peligro"] == "lluvia"]:
        docs["prospectiva"]["pronosticos"] += _en_cada_zona(x)[1:]
    medida = next(r for r in docs["interno"]["registros"] if r["tipo"] == "medida")
    docs["interno"]["registros"] += [{**medida, "id": f"medida:m{k}", "titulo": f"{medida['titulo']} y avisar a los clientes ({k})"} for k in range(6)]
    lenta = {**docs["externo"]["fuentes"][0], "id": "lenta", "clase": "reporte", "maxAtrasoHoras": 9600}
    docs["externo"]["fuentes"].append(lenta)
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
    assert page.locator(".tb-fila").count() == 9
    assert page.evaluate(DESBORDES) == []


@pytest.mark.browser
def test_las_filas_que_no_caben_siguen_a_la_vista_con_su_nivel(abre):
    """Los doce temas están una vez cada uno: en crisis, en riesgo o en la línea de abajo, que también abre su detalle."""
    page, _ = abre(_lleno())
    afuera = page.locator("[aria-labelledby=t-afuera]")
    temas = afuera.locator("[data-dimension]").evaluate_all("l => l.map(e => e.dataset.dimension)")
    assert sorted(temas) == sorted({*DIMENSIONES, "combustible", "medicinas"}) and afuera.locator(".tb-fila").count() == 9
    assert all(afuera.locator(".tb-cortas .tb-chip").all_inner_texts()) and afuera.locator(".tb-cortas li").count() == 3
    assert afuera.locator("[data-grupo-afuera=crisis] [data-dimension=combustible]").count() == 1
    afuera.locator(".tb-corta").first.click()
    assert page.locator("#detalle").is_visible()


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
def test_con_movimiento_reducido_la_cinta_no_corre(abre, browser):
    page, _ = abre(_lleno())
    page.emulate_media(reduced_motion="reduce")
    page.reload()
    page.wait_for_selector(".tb-cinta-via")
    assert page.locator("[data-detiene]").count() == 0 and page.locator(".tb-cinta ul").count() == 1


@pytest.mark.browser
def test_sin_sesion_la_cinta_no_se_ve_ni_queda_en_la_pagina(abre):
    page, _ = abre(sesion=False)
    assert page.locator("#cinta").is_hidden() and page.inner_html("#cinta") == ""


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
    # El redibujado puede sustituir el nodo entre el handle y la medida. Leer el DOM en un solo turno.
    expect(panel).to_be_visible()
    ancho_antes = page.evaluate("document.querySelector('[aria-labelledby=t-afuera]').getBoundingClientRect().width")
    assert ancho_antes > 0
    boton.focus()
    page.keyboard.press("Enter")
    expect(page.get_by_role("button", name="Desplegar No cuadra")).to_have_attribute("aria-expanded", "false")
    expect(page.locator("#tb-contraste")).to_be_hidden()
    expect(page.locator(".tb-contraste-resumen")).to_be_visible()
    # Casos del ejemplo enumerados independientemente en tablero-contraste.test.mjs: 1 contradice, 2 faltan, 3 cuadran.
    assert page.locator(".tb-contraste-resumen dd").all_inner_texts() == ["1", "2", "3"]
    expect(page.get_by_role("button", name="Desplegar No cuadra")).to_be_focused()
    if ancho >= 1100:
        ancho_despues = page.evaluate("document.querySelector('[aria-labelledby=t-afuera]').getBoundingClientRect().width")
        assert ancho_despues > ancho_antes + 100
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


@pytest.mark.browser
def test_grupo_oculto_no_parece_vacio_y_no_ocupa_espacio_en_pantalla(abre):
    # Sintético: solo un aviso amarillo vigente. El resto de fuentes no tiene registro.
    docs = copy.deepcopy(EJEMPLOS)
    aviso = docs["externo"]["indicadores"][0]
    aviso["nivel"].update(rango=1, texto="Nivel 2 (amarillo)", original="Nivel 2")
    docs["externo"]["indicadores"] = [aviso]
    docs["interno"]["registros"] = [r for r in docs["interno"]["registros"] if r["tipo"] != "registro_externo"]
    page, api = abre(docs)
    grupo = page.locator('[data-grupo-afuera="riesgo"]')
    nota = page.locator('[data-resumen-grupo="riesgo"]')
    expect(grupo.locator("[data-dimension=lluvia]")).to_be_visible()
    page.get_by_role("button", name="Personalizar temas").click()
    page.get_by_role("checkbox", name="Lluvia", exact=True).uncheck()
    page.get_by_role("button", name="Aplicar temas").click()
    expect(nota).to_have_text("1 tema oculto por preferencia")
    expect(page.get_by_role("button", name="Personalizar temas")).to_be_focused()
    expect(page.get_by_role("button", name="Personalizar temas")).to_have_accessible_description(re.compile(r"1 de 12 temas oculto"))
    expect(grupo).to_be_hidden()
    assert grupo.evaluate("el => el.getBoundingClientRect().height") == 0
    page.emulate_media(media="print")
    expect(nota).to_be_hidden()
    expect(grupo.locator("[data-dimension=lluvia]")).to_be_visible()
    page.emulate_media(media="screen")
    # Una lectura más grave invalida el resumen de ocultación, incluso con la preferencia guardada.
    api.docs["externo"]["indicadores"][0]["nivel"].update(rango=3, texto="Nivel 4 (rojo)", original="Nivel 4")
    page.clock.run_for(61_000)
    expect(grupo.locator("[data-dimension=lluvia] .tb-r3")).to_be_visible()
    expect(nota).to_have_count(0)
