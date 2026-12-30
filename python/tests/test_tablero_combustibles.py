"""Los precios de combustible por provincia: de la rama data-combustibles al sitio, y su cuadro en el navegador."""
import copy
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest
import yaml

from test_accesibilidad_axe import _axe_source
from test_tablero_estilos import ESTILOS
from test_tablero_lectura import CONTRASTE
from test_tablero_pantallas import CABECERAS, abre, documentos_publicos, sitio  # noqa: F401

from tools import tablero_mapa_ejemplo

#: Lo que hace correr la página de lado o se sale del cuadro.
DE_LADO = """() => { const c = document.querySelector('.tb-precios').getBoundingClientRect();
  return [...(document.documentElement.scrollWidth > innerWidth ? ['la página'] : []), ...[...document.querySelectorAll('.tb-precios *')].filter((e) => e.checkVisibility() && getComputedStyle(e.closest('thead') || e).position !== 'absolute' && e.getBoundingClientRect().right > c.right + 1).map((e) => `se sale: ${e.className || e.tagName}`)]; }"""
ROOT = Path(__file__).resolve().parents[2]
DOC = json.loads((ROOT / "docs/tablero/contrato/ejemplos/combustibles-precios.json").read_text(encoding="utf-8"))
#: Un día después de la lectura de la muestra: es de verdad y no se le cambia la hora.
AHORA = "2026-12-30T15:10:00Z"
#: El ejemplo inventado, que trae emergencias del MINEM, con sus días corridos a los de la muestra.
EXTERNO = json.loads(json.dumps(tablero_mapa_ejemplo._externo()).replace("2027-01-04", "2026-12-30").replace("2027-01-0", "2026-12-2"))


def _git(donde, *args):
    subprocess.run(["git", "-c", "user.name=p", "-c", "user.email=p@example.org", *args], cwd=donde, check=True, capture_output=True)


@pytest.fixture
def publica(tmp_path):
    """Corre el paso de observatory.yml tal como está escrito, con la rama hecha de ``texto`` (None: no hay rama)."""
    if sys.platform != "linux":
        pytest.skip("el paso se ejecuta con bash, como en Actions")
    origen, repo = tmp_path / "origen", tmp_path / "repo"
    for ruta in ("scripts/ci/trae-rama.sh", "docs/tablero/contrato/validar.py", "docs/tablero/contrato/combustibles-precios.schema.json", "python/enso/data/ubigeo.json"):
        (origen / ruta).parent.mkdir(parents=True, exist_ok=True)
        (origen / ruta).write_bytes((ROOT / ruta).read_bytes())
    (origen / "scripts/ci/trae-rama.sh").chmod(0o755)
    _git(origen, "init", "-q", "-b", "main")
    _git(origen, "add", "-A")
    _git(origen, "commit", "-qm", "main")

    def corre(texto):
        if texto is not None:
            _git(origen, "checkout", "-q", "--orphan", "data-combustibles")
            (origen / "precios.json").write_text(texto, encoding="utf-8")
            _git(origen, "add", "-A")
            _git(origen, "commit", "-qm", "datos")
            _git(origen, "checkout", "-q", "main")
        _git(tmp_path, "clone", "-q", "--depth=1", "--branch=main", f"file://{origen}", str(repo))
        pasos = yaml.safe_load((ROOT / ".github/workflows/observatory.yml").read_text(encoding="utf-8"))["jobs"]["build"]["steps"]
        paso = next(p for p in pasos if p.get("name") == "Fetch the fuel prices")
        r = subprocess.run(["bash", "-e", "-c", paso["run"]], cwd=repo, capture_output=True, text=True, timeout=60,
                           env={**os.environ, "PATH": f"{Path(sys.executable).parent}:{os.environ['PATH']}", "RUNNER_TEMP": str(tmp_path), "TRAE_RAMA_PAUSA": "0"})
        assert r.returncode == 0, r.stderr
        llego = repo / "public/tablero/combustibles/precios.json"
        return (json.loads(llego.read_text(encoding="utf-8")) if llego.exists() else None), r.stdout

    return corre


def _con(cambia) -> str:
    doc = copy.deepcopy(DOC)
    cambia(doc)
    return json.dumps(doc)


def _un_grifo_con_precio(doc):
    next(p for p in doc["provincias"] if p["precios"].get("diesel") == [None, 1])["precios"]["diesel"] = [21.5, 1]


@pytest.mark.parametrize("texto, dice", [
    (_con(_un_grifo_con_precio), "::warning::"),
    (_con(lambda d: d["provincias"][3].update(direccion="Av. de ejemplo 123")), "::warning::"),
    (json.dumps(DOC)[:9000], "::warning::"),
    (None, "::notice::La rama data-combustibles no existe"),
], ids=["un grifo con precio", "campo de más", "cortado", "sin rama"])
def test_lo_que_no_cumple_su_contrato_no_se_publica_y_queda_dicho(publica, texto, dice):
    llego, dicho = publica(texto)
    assert llego is None and dice in dicho


def test_lo_que_cumple_llega_igual(publica):
    llego, dicho = publica(json.dumps(DOC))
    assert llego == DOC and "::" not in dicho


def _abre(browser, sitio, precios, **contexto):  # noqa: F811
    ctx = browser.new_context(**{"viewport": {"width": 1366, "height": 768}, "locale": "es-PE", **contexto})
    page = ctx.new_page()
    page.clock.install(time=AHORA)
    page.route("**/api/tablero/**", lambda r: r.fulfill(headers=CABECERAS, json=EXTERNO) if r.request.url.endswith("/publico") else r.fulfill(status=401, json={"error": "Inicie sesión."}))
    page.route("**/tablero/*/*.json", documentos_publicos)
    page.route("**/combustibles/precios.json", precios)
    page.goto(f"{sitio}/tablero/#/publico/combustible")
    page.locator(".tb-precios").wait_for()
    return ctx, page


def test_el_vigilante_de_cada_seis_horas_los_mira_aunque_lo_demas_falle():
    pasos = yaml.safe_load((ROOT / ".github/workflows/watchdog.yml").read_text(encoding="utf-8"))["jobs"]["check"]["steps"]
    p = next(p for p in pasos if "combustibles-vigila" in p.get("with", {}).get("script", ""))
    assert p["if"] == "always()" and p["env"]["SITE_URL"].startswith("${{ vars.SITE_URL || 'https://")
    assert "sitio: process.env.SITE_URL" in p["with"]["script"]


@pytest.mark.browser
def test_se_elige_con_el_teclado_y_el_foco_no_se_pierde(browser, sitio):  # noqa: F811
    ctx, page = _abre(browser, sitio, lambda r: r.fulfill(json=DOC))
    page.get_by_label("Departamento").focus()
    page.keyboard.type("Tumbes")
    page.locator(".tb-precios", has_text="de Tumbes").wait_for()
    assert page.evaluate("document.activeElement.dataset.precio") == "depto"
    assert page.get_by_label("Departamento").input_value() == "24"
    page.get_by_label("Combustible").select_option("glp")
    page.locator(".tb-precios", has_text="S/ 8,79").wait_for()  # mediana del país del GLP en la muestra
    assert page.get_by_label("Departamento").input_value() == "24", "cambiar de combustible no borra el departamento"
    ctx.close()


@pytest.mark.browser
def test_si_no_llega_el_archivo_las_emergencias_siguen_y_el_cuadro_dice_sin_dato(browser, sitio):  # noqa: F811
    ctx, page = _abre(browser, sitio, lambda r: r.fulfill(status=404, body=""))
    page.get_by_text("Sin dato de precios").wait_for()
    assert page.locator(".tb-lugares-t").count() >= 1 and page.locator(".tb-mirar").count() == 1
    ctx.close()


MODOS = [("actual", "light", {}), ("actual", "dark", {}), *((e, m, {}) for e in ESTILOS for m in ("light", "dark")),
         ("actual", "light", {"contraste": "mas"}), ("actual", "dark", {"contraste": "mas"}), ("actual", "light", {"tamano": 200}), ("actual", "light", {"espacio": "mas"})]


@pytest.mark.browser
@pytest.mark.parametrize("ancho, alto", [(390, 844), (1366, 768)])
def test_se_lee_en_todos_los_estilos_con_mas_contraste_y_con_letra_grande(browser, sitio, ancho, alto):  # noqa: F811
    """Con los tres plegados abiertos: 187 provincias. Falla con un color fijo en la hoja, con una palabra partida o con algo que se salga de lado."""
    ctx, page = _abre(browser, sitio, lambda r: r.fulfill(json=DOC), viewport={"width": ancho, "height": alto})
    faltas = {}
    for estilo, modo, lectura in MODOS:
        vista = {"v": 1, "orden": {}, "plegadas": [], "ocultos": {}, "estilo": estilo, "modo": modo, "lectura": lectura}
        page.evaluate("(v) => localStorage.setItem('enso-tablero-preferencias-v1', JSON.stringify(v))", vista)
        page.reload()
        page.locator(".tb-precios-t").first.wait_for()
        page.evaluate("async () => { document.querySelectorAll('.tb-precios details').forEach((d) => { d.open = true; }); await document.fonts.ready; }")
        page.evaluate(_axe_source())
        reglas = "'color-contrast-enhanced', 'color-contrast'" if lectura.get("contraste") else "'color-contrast'"
        faltas[f"{estilo} {modo} {lectura}"] = page.evaluate(DE_LADO) + page.evaluate(CONTRASTE.replace(".tb-main", ".tb-precios").replace("'color-contrast-enhanced', 'color-contrast'", reglas))
    assert page.locator(".tb-precios-t tbody tr").count() == 178  # 187 menos las 9 de un solo grifo
    assert faltas == dict.fromkeys(faltas, [])
    ctx.close()


@pytest.mark.browser
def test_axe_no_encuentra_faltas(browser, sitio):  # noqa: F811
    ctx, page = _abre(browser, sitio, lambda r: r.fulfill(json=DOC), viewport={"width": 390, "height": 844})
    page.locator(".tb-precios-t").first.wait_for()
    page.evaluate("() => document.querySelectorAll('.tb-precios details').forEach((d) => { d.open = true; })")
    page.evaluate(_axe_source())
    assert page.evaluate("async () => (await axe.run('.tb-precios')).violations.map((v) => `${v.id}: ${v.nodes[0].html.slice(0, 120)}`)") == []
    ctx.close()


@pytest.mark.browser
def test_con_cuenta_se_elige_dentro_de_la_ventana_y_la_ventana_no_salta(abre, browser):  # noqa: F811
    page, _ = abre({"externo": EXTERNO, "interno": None, "prospectiva": None}, ruta="#/detalle/combustible")
    page.locator(".tb-precios [data-precio=depto]").select_option("24")
    page.locator(".tb-precios", has_text="de Tumbes").wait_for()
    page.evaluate("location.hash = '#/indicadores'")
    page.locator("[data-dimension=combustible]").first.click()
    ventana = page.locator("dialog[open]")
    assert ventana.locator("[data-precio=depto]").input_value() == "24", "la elección vale en toda la página"
    ventana.locator("[data-precio=depto]").focus()
    antes = page.evaluate("() => document.querySelector('dialog[open] .tb-dialogo-cuerpo').scrollTop")
    ventana.locator("[data-precio=depto]").select_option("")
    ventana.get_by_text("Ver las otras 146 provincias").wait_for()
    assert page.evaluate("() => [document.activeElement.dataset.precio, document.querySelector('dialog[open] .tb-dialogo-cuerpo').scrollTop]") == ["depto", antes]
