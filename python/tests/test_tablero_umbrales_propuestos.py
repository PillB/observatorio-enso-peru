"""Los umbrales propuestos, en pantalla: la flecha con su color y la ventana de cada número en el Tablero, y las casillas con la sugerencia en gris en la página de los
expertos. Las cuentas están en ``tests/js/tablero-umbrales-propuestos.test.mjs``; aquí, lo que se ve y se toca."""

from __future__ import annotations

import gzip
import json
import re
import subprocess
from pathlib import Path

import pytest
from test_tablero_pantallas import abre, sitio  # noqa: F401
from test_tablero_periodo import _con_historia
from test_tablero_personal import dia_con_modelos, dia_real  # noqa: F401

pytestmark = pytest.mark.browser
expect = pytest.importorskip("playwright.sync_api").expect

PON = Path(__file__).resolve().parents[2] / "docs/tablero/umbrales/pon-umbrales.mjs"
MUESTRA = Path(__file__).parent / "fixtures/tablero/umbrales/pagina.html.gz"
COLOR = "(e) => getComputedStyle(e).color"
CORTES = "umbrales-semaforo-1"


def test_la_flecha_que_empeora_poco_va_gris_y_su_ventana_dice_los_cortes_sin_el_sustento(abre, dia_real):  # noqa: F811
    page, _ = abre(_con_historia(dia_real), periodo=None)
    semana = page.locator("[data-pantalla='1'] [data-kpi='dengue'] .tb-dos-f", has_text="1 semana")
    expect(semana.locator("i")).to_have_class(re.compile(r"tb-giro-gris"))  # 18 000 contra 17 000 es +6 %, y en una semana el medio empieza en 15 %
    expect(semana).to_have_attribute("title", re.compile("cambio bajo .medio desde 15 %, alto desde 30 %"))
    colores = page.evaluate("""() => ['verde', 'gris', 'ambar', 'roja'].map((g) => { const e = document.createElement('span'); e.className = `tb-giro tb-giro-${g}`; document.querySelector('.tb-main').append(e); const c = getComputedStyle(e).color; e.remove(); return c; })""")
    assert len(set(colores)) == 4
    page.locator("[data-lista='dengue']").first.click()
    ventana = page.locator("#detalle .tb-umbrales")
    expect(ventana).to_contain_text("Qué es bajo, medio y alto")
    expect(ventana).to_contain_text("150 o más")
    expect(ventana).to_contain_text("no un aviso oficial")
    expect(ventana).not_to_contain_text(re.compile("aprueba|propuest|19 de cada 20", re.I))  # va en docs/tablero/umbrales/sustento.md


@pytest.mark.parametrize("ancho", [390, 1280])
def test_la_ventana_con_umbrales_no_se_sale_de_lado(abre, dia_real, ancho):  # noqa: F811
    page, _ = abre(_con_historia(dia_real), periodo=None, ancho=ancho, alto=640)
    page.locator("[data-lista='agua']").first.click()
    expect(page.locator("#detalle .tb-umbrales .tb-plazos")).not_to_be_empty()
    assert page.evaluate("() => { const d = document.querySelector('#detalle'); return d.scrollWidth - d.clientWidth; }") <= 0


@pytest.fixture(scope="module")
def pagina(tmp_path_factory) -> Path:
    """La página de los expertos con el bloque puesto, como se publica."""
    carpeta = tmp_path_factory.mktemp("expertos")
    (carpeta / "sin.html").write_bytes(gzip.decompress(MUESTRA.read_bytes()))
    subprocess.run(["node", str(PON), str(carpeta / "sin.html"), str(carpeta / "con.html")], check=True, timeout=30)
    return carpeta / "con.html"


@pytest.fixture()
def expertos(browser, pagina):
    contexto = browser.new_context(viewport={"width": 1366, "height": 640})
    page = contexto.new_page()
    page.route(re.compile("^https?://"), lambda r: r.abort())
    errores: list[str] = []
    page.on("pageerror", lambda e: errores.append(str(e)))

    def ve(ficha: str, ancho: int = 1366):
        page.set_viewport_size({"width": ancho, "height": 640})
        page.goto(f"{pagina.as_uri()}#ficha-{ficha}", wait_until="domcontentloaded")
        page.locator("#umbrales").wait_for()
        return page

    yield ve
    assert errores == []
    contexto.close()


def _casilla(page, cual: str):
    return page.locator(f"[data-um='{cual}']")


def test_la_sugerencia_va_en_gris_y_se_escribe_encima_sin_tocar_los_cortes_guardados(expertos):
    page = expertos("dengue-se")
    guardado = {"borr": {}, "guard": {"dengue-se": {"medida": "dengue-se", "rojo": [[{"mira": "tasa", "desde": 99}]], "ambar": [], "mejora": [], "minimo": 7, "estado": "decidido", "de": "Prueba", "porque": "x", "accion": "", "guardado": "2026-12-30T00:00:00Z"}}, "base": {}}
    page.evaluate("([k, v]) => localStorage.setItem(k, JSON.stringify(v))", [CORTES, guardado])
    page.reload(wait_until="domcontentloaded")
    medio = _casilla(page, "nivel,0")
    expect(medio).to_have_attribute("placeholder", "50")
    expect(medio).to_have_value("")
    medio.fill("60")
    expect(page.locator("#umdice")).to_contain_text("Guardado en este navegador")
    page.reload(wait_until="domcontentloaded")
    expect(_casilla(page, "nivel,0")).to_have_value("60")
    expect(_casilla(page, "nivel,1")).to_have_value("")  # lo que no se escribió sigue siendo la sugerencia
    assert page.evaluate("(k) => JSON.parse(localStorage.getItem(k)).guard['dengue-se'].rojo", CORTES) == [[{"mira": "tasa", "desde": 99}]]
    page.get_by_role("button", name="Borrar lo escrito").click()
    expect(_casilla(page, "nivel,0")).to_have_value("")


def test_un_alto_menor_que_el_medio_se_avisa_y_aceptar_llena_todas_las_casillas(expertos):
    page = expertos("uci-disponibles")  # aquí lo malo es que baje: −10 y −20
    _casilla(page, "nivel,1").fill("-5")
    expect(page.locator("#umdice")).to_contain_text("tiene que ser menor que el medio")
    _casilla(page, "nivel,1").fill("")
    page.get_by_role("button", name="Aceptar las sugerencias").click()
    assert page.locator("[data-um]").evaluate_all("(l) => l.map((e) => e.valueAsNumber)") == [-10, -20, 7, 20, 5, 10, 5, 10, 15, 25]


def test_lo_escrito_viaja_al_exportar_y_vuelve_al_importar_en_otro_navegador(expertos):
    page = expertos("icen")
    _casilla(page, "mes,1").fill("0.8")
    page.locator("#pasar").click()
    paquete = page.locator("#todo").input_value()
    assert [n["medida"] for n in json.loads(paquete)["niveles"]] == ["icen"]
    page.evaluate("() => localStorage.clear()")
    page.reload(wait_until="domcontentloaded")
    expect(_casilla(page, "mes,1")).to_have_value("")
    page.locator("#pasar").click()
    page.evaluate("(t) => { document.querySelector('#todo').value = t; }", paquete)  # son 200 KB: tecleados tardarían
    page.locator("#cargar").click()
    expect(page.locator("#dlgr")).to_contain_text("1 con umbrales de nivel o de cambio")
    expect(_casilla(page, "mes,1")).to_have_value("0.8")


def test_cada_ficha_trae_sus_casillas_y_su_pie_y_ninguna_se_sale_en_un_telefono(expertos):
    page = expertos("dengue-se", 390)
    malas = page.evaluate("""async () => {
      const mal = [];
      for (const { id } of window.DATOS.kpis) {
        location.hash = `ficha-${id}`; await new Promise((listo) => { setTimeout(listo, 15); });
        const pies = [...document.querySelectorAll('.umpie p')].map((p) => p.textContent.length), casillas = [...document.querySelectorAll('[data-um]')];
        if (pies.length !== 2 || Math.min(...pies) < 60 || casillas.length < 2 || casillas.some((c) => !c.placeholder)) mal.push(id);
        if (document.documentElement.scrollWidth > innerWidth) mal.push(`${id}: se sale`);
      }
      return mal;
    }""")
    assert malas == []


def test_la_llamada_al_pie_lleva_al_sustento(expertos):
    page = expertos("dengue-se")
    page.locator("[data-pie='nivel']").click()
    expect(page.locator("#pie-nivel")).to_be_focused()
    expect(page.locator("#pie-nivel")).to_be_in_viewport()


def test_dos_pestanas_abiertas_no_se_borran_lo_escrito(expertos, pagina):
    """Sin la base, cada una guardaba lo que leyó al abrirse, y la segunda borraba lo de la primera."""
    una = expertos("dengue-se")
    otra = una.context.new_page()
    otra.route(re.compile("^https?://"), lambda r: r.abort())
    otra.goto(f"{pagina.as_uri()}#ficha-diarreas-se", wait_until="domcontentloaded")
    otra.locator("#umbrales").wait_for()
    _casilla(una, "nivel,0").fill("60")
    _casilla(otra, "nivel,0").fill("7")
    otra.evaluate("() => { location.hash = 'ficha-dengue-se'; }")
    expect(_casilla(otra, "nivel,0")).to_have_value("60")
    _casilla(otra, "nivel,1").fill("90")
    una.reload(wait_until="domcontentloaded")
    guardado = una.evaluate("() => JSON.parse(localStorage.getItem('umbrales-nivel-1'))")
    assert {k: v["nivel"] for k, v in guardado.items()} == {"dengue-se": [60, 90], "diarreas-se": [7, None]}
