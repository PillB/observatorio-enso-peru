"""Los hechos externos que anota el equipo, de la consola a las pantallas, en un navegador y contra la API real con una base vacía.

El sitio está en demostración, como en producción, y con ``TABLERO_HECHOS=real``. Lo oficial es el día guardado de ``dia_real``, corrido a la hora de
la prueba; lo anotado se inventa aquí.
"""

from __future__ import annotations

import json
import re
import subprocess
from datetime import datetime, timedelta, timezone

import pytest
from test_accesibilidad_axe import _axe_source, _violations
from test_geo_console import _need_node
from test_tablero_carga import ROOT, abre, api, base, cuentas, entra, servidor, sitio  # noqa: F401 - pytest los usa por su nombre
from test_tablero_integracion import TOKEN, _publica
from test_tablero_personal import dia_real  # noqa: F401 - pytest lo usa por su nombre

expect = pytest.importorskip("playwright.sync_api").expect
JS = ROOT / "python" / "tests" / "js"
CLAVE_HORA = re.compile(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ")


# Sin «nucleo»: es de pantallas. Lo que frena una publicación, quién lee y escribe, está en tablero_hechos.test.mjs (test_api_con_node).
def test_anotados_con_node():
    r = subprocess.run([_need_node(), "--test", str(JS / "tablero-anotados.test.mjs")], capture_output=True, text=True, timeout=120, check=False)
    assert r.returncode == 0, r.stdout[-6000:]
    assert re.search(r"# pass [1-9]", r.stdout) and re.search(r"# skipped 0", r.stdout)


@pytest.fixture(scope="module")
def de_hoy(dia_real) -> dict:  # noqa: F811
    """El día guardado, corrido para que el robot haya pasado hace diez minutos."""
    doc = dia_real["externo"]
    pasa = datetime.now(timezone.utc) - timedelta(minutes=10) - datetime.fromisoformat(doc["generadoEn"])
    return json.loads(CLAVE_HORA.sub(lambda m: (datetime.fromisoformat(m[0]) + pasa).strftime("%Y-%m-%dT%H:%M:%SZ"), json.dumps(doc)))


@pytest.fixture
def base_hechos(sitio, cuentas, monkeypatch):  # noqa: F811
    monkeypatch.setenv("TABLERO_HECHOS", "real")
    monkeypatch.setenv("TABLERO_INGESTA_TOKEN", TOKEN)
    with servidor(ROOT, sitio, cuentas) as url:
        yield url


@pytest.fixture
def pagina(browser, base_hechos):
    abiertos, errores = [], []

    def _pagina(usuario: str = "riesgo1", ancho: int = 1280, ruta: str = "/admin/tablero.html#registro_externo"):
        ctx = browser.new_context(viewport={"width": ancho, "height": 844}, locale="es-PE")
        abiertos.append(ctx)
        page = ctx.new_page()
        page.set_default_timeout(8000)
        page.on("pageerror", lambda e: errores.append(str(e)))
        page.goto(base_hechos.replace("/admin/tablero.html", ruta))
        if "admin" in ruta:
            entra(page, usuario)
            page.locator("[data-tipo='registro_externo']").click()
            page.get_by_role("button", name="Agregar un hecho").wait_for()
        return page

    yield _pagina
    for c in abiertos:
        c.close()
    assert errores == []


def _abre_nuevo(page) -> None:
    page.get_by_role("button", name="Agregar un hecho").click()
    page.locator("[data-campo='hecho']").wait_for()


def _llena(page, lugar: str, tema: str = "agua", que: str = "Sectores sin agua por rotura de una tubería") -> None:
    page.locator("[id='dimension']").select_option(tema)
    page.locator("[id='ambito.buscar']").fill(lugar)
    page.locator("[id='hecho']").fill(que)
    page.get_by_label("Medio de prensa").check()
    page.locator("[id='fuente']").fill("Radio de ejemplo")


def _corte(doc: dict) -> dict:
    """Un corte de agua del día guardado que está en un distrito: el oficial que la persona va a encontrar."""
    return next(i for i in doc["indicadores"] if i["id"].startswith("corte-imprevisto:") and i["ambito"]["nivel"] == "distrito")


def _nombre(page, codigo: str) -> str:
    return page.evaluate("""async (c) => { const g = await (await fetch('/data/geo/ubigeo.json')).json(); return [g.districts[c], g.provinces[c.slice(0, 4)], g.departments[c.slice(0, 2)]].join(', '); }""", codigo)


@pytest.mark.browser
def test_un_hecho_va_de_la_consola_al_detalle_del_tema_enlazado_a_lo_oficial(pagina, base_hechos, de_hoy):
    assert _publica(base_hechos.split("/admin")[0], "externo", de_hoy) == 201
    page, corte = pagina(), _corte(de_hoy)
    expect(page.locator("#t-demo")).to_contain_text("Aquí se escribe lo real")
    _abre_nuevo(page)
    clase = page.locator("[data-campo='fuenteClase']")
    assert clase.locator("input").evaluate_all("e => e.map((x) => x.value)") == ["institucion", "medio", "otra"], "lo que vio el equipo espera a los datos reales"
    expect(clase).to_contain_text("Lo que vio el equipo espera")
    _llena(page, _nombre(page, corte["ambito"]["codigo"]))
    assert page.locator("[id='ambito.codigo']").input_value() == corte["ambito"]["codigo"]
    page.locator("[id='detalle']").fill("Reparten agua en camiones.")
    page.locator("[id='danos']").check()
    page.locator("[id='danos.afectados']").fill("240")
    page.get_by_role("button", name="Guardar", exact=True).click()
    page.get_by_role("button", name=f"Es este: {corte['id']}").click()
    page.get_by_text("Guardado a las").wait_for()
    [r] = api(page, "registros?tipo=registro_externo")["data"]["registros"]
    assert (r["referencia"], r["danos"]["afectados"], r["danos"]["heridos"], r["confirmacion"]) == (corte["id"], 240, None, "por_confirmar")

    lee = pagina(ruta="/tablero/")
    lee.fill("#usuario", "jefa1")
    lee.fill("#clave", "clave-de-prueba-1")
    lee.press("#clave", "Enter")
    lee.locator("[data-pantalla='1'] .tb-temas").wait_for(timeout=15000)
    lee.click("[data-tema='servicios']")
    lee.click("#detalle [data-dimension='agua']")
    caja = lee.locator("#detalle .tb-anotados")
    expect(caja).to_contain_text("Anotado por el equipo (1)")
    for dice in ("No suma a las cifras oficiales", "Por confirmar", "Daños: 240 afectados.", "Reparten agua en camiones.", "Detalla un dato oficial"):
        expect(caja).to_contain_text(dice)
    assert "riesgo1" not in lee.content()


@pytest.mark.browser
def test_si_lo_oficial_no_responde_se_dice_y_el_hecho_se_guarda_igual(pagina):
    page = pagina()
    page.route("**/api/tablero/externo", lambda r: r.fulfill(status=503, body='{"error": "La base de datos no responde."}'))
    _abre_nuevo(page)
    _llena(page, "Piura, Piura, Piura")
    page.get_by_role("button", name="Guardar", exact=True).click()
    page.get_by_text("No se pudo comparar con lo oficial: La base de datos no responde.").wait_for()
    assert api(page, "registros?tipo=registro_externo")["data"]["registros"] == []
    page.get_by_role("button", name="Está bien: guardar así").click()
    page.get_by_text("Guardado a las").wait_for()


@pytest.mark.browser
def test_el_codigo_sigue_al_lugar_y_al_alcance(pagina):
    page = pagina()
    _abre_nuevo(page)
    codigo, nombre, nivel = (page.locator(f"[id='ambito.{x}']") for x in ("codigo", "nombre", "nivel"))
    page.locator("[id='ambito.buscar']").fill("Sullana, Sullana, Piura")
    assert (codigo.input_value(), nombre.input_value()) == ("200601", "Sullana (Piura)")
    codigo.fill("150101")
    codigo.press("Tab")
    assert nombre.input_value() == "Lima (Lima)", "con el código a mano, el nombre no puede quedar siendo el de otro lugar"
    nivel.select_option("nacional")
    assert (codigo.input_value(), nombre.input_value()) == ("PE", "Perú")
    assert page.locator("[id='ambito.buscar']").is_hidden()
    nivel.select_option("departamento")
    assert (codigo.input_value(), nombre.input_value()) == ("", "")
    page.locator("[id='ambito.buscar']").fill("Tumbes")
    assert codigo.input_value() == "24"


@pytest.mark.browser
def test_ningun_lugar_del_inei_comparte_su_etiqueta_con_otro(pagina):
    """El buscador elige por la etiqueta: con dos iguales, siempre ganaría la primera."""
    page = pagina()
    repetidas = page.evaluate("""async () => { const { lugaresDeNivel } = await import('/admin/tablero-piezas.js');
      return ['departamento', 'provincia', 'distrito'].map((n) => { const e = lugaresDeNivel(n).map((l) => l.etiqueta); return [e.length, e.length - new Set(e).size]; }); }""")
    assert [n > minimo and dos == 0 for (n, dos), minimo in zip(repetidas, (20, 150, 1500), strict=True)] == [True] * 3, repetidas


@pytest.mark.browser
@pytest.mark.parametrize("ancho", [390, 1280])
def test_el_formulario_es_accesible_y_no_se_corta(pagina, ancho):
    page = pagina(ancho=ancho)
    _abre_nuevo(page)
    page.locator("[id='danos']").check()
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    assert _violations(page, _axe_source()) == []


@pytest.mark.browser
def test_sin_la_decision_del_sitio_la_consola_sigue_pidiendo_datos_inventados(abre):  # noqa: F811
    page = abre("riesgo1")
    page.locator("[data-tipo='registro_externo']").click()
    page.get_by_role("button", name="Agregar un hecho").wait_for()
    expect(page.locator("#t-demo")).to_contain_text("Solo datos inventados")
