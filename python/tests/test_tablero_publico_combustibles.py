"""«Combustibles» en el navegador: su lugar en el menú, qué cambia al tocar y si se lee en cada estilo.

Los cálculos van en ``js/tablero-combustibles-visor.test.mjs``. La foto es del 30 de diciembre de 2026: cada prueba pone su fecha.
"""

from __future__ import annotations

import json
import re
import subprocess
from datetime import datetime, timezone

import pytest
from test_geo_console import _need_node
from test_tablero_estilos import ESTILOS, MODOS
from test_tablero_pantallas import JS, ROOT, expect, sitio  # noqa: F401
from test_tablero_publico import CAJA, abre  # noqa: F401

from tools import tablero_legible as legible

DOC = json.loads((ROOT / "public/assets/tablero/combustibles/visor.json").read_text(encoding="utf-8"))
EL_31 = datetime(2026, 12, 31, 15, tzinfo=timezone.utc)
RUTA = "#/publico/combustibles"
ALZAS, MAPA, LINEA = (f"[data-seccion=com-{x}]" for x in ("alzas", "mapa", "evolucion"))


def test_los_calculos_con_node():
    r = subprocess.run([_need_node(), "--test", str(JS / "tablero-combustibles-visor.test.mjs")], capture_output=True, text=True, timeout=120, check=False)
    assert r.returncode == 0 and "# fail 0" in r.stdout and "# skipped 0" in r.stdout, r.stdout[-6000:] + r.stderr[-1000:]


def test_la_foto_no_deja_ver_el_precio_de_un_establecimiento():
    """Ni RUC, ni nombres, ni un lugar con menos de cinco; y cada enlace es de un sitio que se nombra aquí."""
    texto = json.dumps(DOC, ensure_ascii=False)
    assert not re.search(r"\bRUC\b|raz[oó]n social|@|\b(?:10|20)\d{9}\b", texto, re.IGNORECASE)
    assert set(re.findall(r"https?://([^/\"]+)", texto)) == {"www.osinergmin.gob.pe", "www.gob.pe", "www.petroperu.com.pe", "estadisticas.bcrp.gob.pe"}
    assert min(n for foto in DOC["fotos"].values() for x in foto.values() for _, n in x.values()) >= 5


@pytest.fixture
def pagina(abre):  # noqa: F811
    def _pagina(resto="", ahora=EL_31, estilo=None, **opciones):
        page, _, fallas = abre(f"{RUTA}{resto}", ids=None, **opciones)
        if estilo:
            page.evaluate("(v) => localStorage.setItem('enso-tablero-preferencias-v1', JSON.stringify(v))", {"v": 1, "orden": {}, "plegadas": [], "ocultos": {}, "periodo": "hoy", **estilo})
        page.clock.set_fixed_time(ahora)
        page.reload()
        page.locator(f"{CAJA} {MAPA} path[data-depto]").first.wait_for()
        page.locator(f"{CAJA} .com-depto .tb-mapa-svg, {CAJA} .com-depto p").first.wait_for()
        assert [f for f in fallas if "/data/" not in f and "Failed to load resource" not in f] == []
        return page
    return _pagina


@pytest.mark.browser
def test_va_al_costado_de_alimentos_y_se_llega_por_el_menu(pagina):
    page = pagina()
    menu = page.locator(".tb-cab:visible nav a")
    assert menu.all_inner_texts() == ["Cómo amaneció", "Alimentos", "Visores", "Combustibles", "Camas", "Lo que viene", "Datos públicos"]
    menu.filter(has_text="Alimentos").click()
    expect(page.locator(".tb-cab:visible nav a[aria-current=page]")).to_have_text("Alimentos")
    page.locator(".tb-cab:visible nav a", has_text="Combustibles").click()
    expect(page.locator(".tb-cab:visible h1")).to_have_text("Combustibles")


@pytest.mark.browser
def test_tocar_una_tarjeta_cambia_el_mapa_la_linea_y_el_departamento(pagina):
    page = pagina()
    page.locator(f"{ALZAS} li", has_text="Gasolina regular").locator("button", has_text="Tumbes").click()
    expect(page.locator(f"{MAPA} .com-que")).to_contain_text("Gasolina regular. Cambio en %, del 23 dic al 30 dic")
    expect(page.locator(f"{MAPA} path.tb-lider")).to_have_attribute("data-depto", "24")
    expect(page.locator(f"{LINEA} .com-claves")).to_contain_text("Tumbes")
    expect(page.locator(".com-depto select[name=depto]")).to_have_value("24")
    assert page.evaluate("location.hash") == f"{RUTA}/24/regular"
    page.locator(f"{MAPA} select[name=medida]").select_option("precio")
    expect(page.locator(f"{MAPA} .com-que")).to_contain_text("Soles por galón, al 30 dic")
    assert page.evaluate("document.activeElement.name") == "medida"
    page.locator(f"{MAPA} path[data-depto='04']").click()
    expect(page.locator(f"{LINEA} .com-claves")).to_contain_text("Arequipa")
    page.reload()
    expect(page.locator(f"{MAPA} .com-que")).to_contain_text("Gasolina regular. Soles por galón")


@pytest.mark.browser
def test_los_titulos_no_cambian_al_elegir_y_el_periodo_cambia_todo(pagina):
    page = pagina("/04/glp")
    titulos = page.locator(f"{CAJA} :is(h2, h3):visible").filter(has_not=page.locator("button[data-producto]"))
    antes = titulos.all_inner_texts()
    page.locator(".tb-cab:visible button", has_text="Último mes").click()
    expect(page.locator(f"{ALZAS} li").first).to_contain_text("+17,8")
    expect(page.locator(".com-frase")).to_contain_text("en cuatro semanas, del 2 dic al 30 dic")
    expect(page.locator(".com-depto")).to_contain_text("del 2 dic al 30 dic")
    page.locator(f"{MAPA} select[name=producto]").select_option("diesel")
    page.locator(f"{LINEA} select[name=depto]").select_option("20")
    page.locator(f"{LINEA} select[name=tramo]").select_option("anio")
    assert titulos.all_inner_texts() == antes


@pytest.mark.browser
def test_la_linea_se_lee_con_el_teclado_y_con_el_puntero(pagina):
    page = pagina("/04/glp")
    figura = page.locator(f"{LINEA} .com-linea")
    expect(figura.locator("figcaption")).to_have_text("30 dic 2026: Arequipa S/\u00a010,59; Perú S/\u00a08,79")
    figura.locator("input").focus()
    for _ in range(7):
        page.keyboard.press("ArrowLeft")
    expect(figura.locator("figcaption")).to_contain_text("23 dic 2026: Arequipa S/\u00a09,19")
    caja = figura.locator("svg").bounding_box()
    page.mouse.move(caja["x"] + 45, caja["y"] + 60)
    expect(figura.locator("figcaption")).to_contain_text("1 dic 2026")


@pytest.mark.browser
def test_cada_tabla_larga_se_filtra_sola(pagina):
    page = pagina()
    tabla = page.locator("section[aria-labelledby=com-h-cambios]")
    tabla.locator("select").first.select_option("gnv")
    expect(tabla.locator("tbody tr")).to_have_count(4)
    tabla.locator("select").nth(1).select_option("15")
    expect(tabla.locator("tbody tr")).to_have_count(1)
    assert page.locator("section[aria-labelledby=com-h-planta] tbody tr").count() == len(DOC["planta"]["filas"])


@pytest.mark.browser
@pytest.mark.parametrize(("ancho", "alto"), [(1366, 768), (390, 844)])
def test_cada_tarjeta_abre_su_nota_dentro_de_la_ventana(pagina, ancho, alto):
    page = pagina(ancho=ancho, alto=alto)
    botones, globo = page.locator(f"{ALZAS} .tb-i"), page.locator("#explica")
    assert botones.count() == 6
    for i in range(6):
        botones.nth(i).click()
        expect(globo.locator("> b")).to_contain_text("del 23 dic al 30 dic")
        caja = globo.bounding_box()
        assert caja["x"] >= 0 and caja["y"] >= 0 and caja["x"] + caja["width"] <= ancho and caja["y"] + caja["height"] <= alto
        page.keyboard.press("Escape")


@pytest.mark.browser
def test_con_la_pestana_abierta_pasa_a_atrasado_sin_recargar(pagina):
    page = pagina()
    expect(page.locator(".com-frase")).not_to_contain_text("Atrasado")
    page.clock.set_fixed_time(datetime(2027, 1, 3, 15, tzinfo=timezone.utc))
    page.evaluate("document.dispatchEvent(new Event('visibilitychange'))")
    expect(page.locator(".com-frase")).to_contain_text("Atrasado")


@pytest.mark.browser
@pytest.mark.parametrize(("ancho", "alto"), [(1366, 768), (1920, 1080), (820, 1180), (390, 844), (320, 640)])
def test_lo_de_arriba_entra_en_la_pantalla_y_nada_se_sale(pagina, ancho, alto):
    page = pagina(ancho=ancho, alto=alto)
    assert page.evaluate("document.documentElement.scrollWidth") <= ancho
    if ancho >= 1100:
        assert page.evaluate("Math.max(...[...document.querySelectorAll('.com-arriba [data-seccion]')].map((x) => x.getBoundingClientRect().bottom))") <= alto
        assert page.locator(".tb-cab:visible nav a").evaluate_all("(l) => new Set(l.map((x) => Math.round(x.getBoundingClientRect().top))).size") == 1, "el menú cabe en una línea"


@pytest.mark.browser
def test_con_la_letra_al_doble_nada_se_sale(pagina):
    page = pagina()
    page.evaluate("document.documentElement.style.fontSize = '200%'")
    assert page.evaluate("document.documentElement.scrollWidth") <= 1366
    expect(page.locator(f"{MAPA} select").first).to_be_visible()


@pytest.mark.browser
@pytest.mark.parametrize("modo", MODOS)
@pytest.mark.parametrize("estilo", [None, *ESTILOS])
def test_se_lee_en_cada_estilo(pagina, estilo, modo):
    for resto in ("", "/04/glp/precio"):
        page = pagina(resto, estilo={"estilo": estilo, "modo": modo}, alto=1500)
        page.evaluate("async () => { await document.fonts.ready; }")
        page.locator(".com-metodo summary").click()
        assert len(legible.mide(page, "body")) >= 3 and legible.no_se_leen(page, "body") == []


@pytest.mark.browser
@pytest.mark.parametrize(("ancho", "alto"), [(1366, 768), (390, 844)])
def test_cada_combustible_periodo_y_departamento_se_dibuja(pagina, ancho, alto):
    page = pagina(ancho=ancho, alto=alto)
    fallas = []
    page.on("pageerror", lambda e: fallas.append(str(e)))

    def sano(que):
        assert not re.search(r"undefined|NaN|\[object|Infinity", page.locator(CAJA).inner_text()), que
    for p in ("Desde el 1 nov", "Último mes", "Última semana", "Hoy"):
        page.locator(".tb-cab:visible button", has_text=p).click()
        for q in page.locator(f"{MAPA} select[name=producto] option").evaluate_all("(l) => l.map((o) => o.value)"):
            page.locator(f"{MAPA} select[name=producto]").select_option(q)
            sano((p, q))
    for c in page.locator(f"{LINEA} select[name=depto] option").evaluate_all("(l) => l.map((o) => o.value)"):
        page.locator(f"{LINEA} select[name=depto]").select_option(c)
        sano(c)
    assert fallas == [] and page.evaluate("document.documentElement.scrollWidth") <= ancho


@pytest.mark.browser
def test_si_no_llega_el_mapa_se_dice_y_las_tablas_siguen(abre):  # noqa: F811
    page, _, _ = abre("#/publico/dengue", ids=None)
    page.route("**/assets/peru-map.json*", lambda r: r.fulfill(json={}))
    page.route("**/assets/distritos/*.json*", lambda r: r.fulfill(status=404, body=""))
    page.goto(page.url.split("#")[0] + RUTA)
    page.reload()
    expect(page.locator(MAPA)).to_contain_text("No llegó el mapa (llegó con otra forma). Las tablas están completas.")
    expect(page.locator(".com-depto")).to_contain_text("No llegó el mapa de sus provincias. La tabla está completa.")
    assert page.locator(".com-cuadros tbody tr").count() > 100


@pytest.mark.browser
def test_un_documento_que_no_cuadra_se_dice_y_no_se_dibuja(abre):  # noqa: F811
    page, _, _ = abre("#/publico/dengue", ids=None)
    otro = json.loads(json.dumps(DOC))
    otro["fotos"]["2026-12-30"]["0401"]["glp"] = [9.9, 1]
    page.route("**/combustibles/visor.json*", lambda r: r.fulfill(json=otro))
    page.goto(page.url.split("#")[0] + RUTA)
    page.reload()
    expect(page.locator("#publica")).to_contain_text("publica «0401» con 1 establecimientos")
    assert page.locator(MAPA).count() == 0


@pytest.mark.browser
def test_personalizar_pliega_quita_y_se_guarda_solo_para_esta_pantalla(pagina):
    page = pagina()
    page.locator("[data-pliega=com-evolucion]").click()
    expect(page.locator(f"{LINEA}.tb-plegada")).to_contain_text("GLP vehicular en Arequipa")
    page.locator(".tb-cab:visible [data-personalizar=boton]").click()
    page.locator("[data-casilla='tipos:gnv']").uncheck()
    page.locator("[data-listo]").click()
    expect(page.locator(ALZAS)).to_contain_text("Fuera de su vista: Gas natural (GNV)")
    assert list(json.loads(page.evaluate("localStorage.getItem('enso-tablero-preferencias-v1')"))["pantallas"]) == ["combustibles"]


@pytest.mark.browser
def test_en_papel_sale_la_tabla_entera_y_como_se_calcula(pagina):
    page = pagina()
    page.emulate_media(media="print")
    page.evaluate("window.dispatchEvent(new Event('beforeprint'))")
    assert page.locator(".com-cuadros .com-corre").evaluate_all("(l) => l.length === 5 && l.every((x) => x.scrollHeight <= x.clientHeight + 1)")
    assert page.locator(".com-metodo dl").is_visible()
