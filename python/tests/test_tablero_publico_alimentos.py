"""«Alimentos y cosechas» en el navegador: su lugar en el menú, qué pasa al tocar y si se lee en cada estilo.

Los cálculos van en ``js/tablero-alimentos.test.mjs``. El reloj de estas pruebas está en el 4 de enero de 2027; donde importa la
fecha de la foto, cada prueba pone la suya.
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
from test_tablero_personal import dia_real  # noqa: F401
from test_tablero_publico import CAJA, abre  # noqa: F401
from test_tablero_vias_panel import EXTERNO, sin_reporte_nuevo

from tools import tablero_legible as legible

DOC = json.loads((ROOT / "public/assets/tablero/alimentos/precios.json").read_text(encoding="utf-8"))
EL_30 = datetime(2026, 12, 30, 15, tzinfo=timezone.utc)
RUTA = "#/publico/alimentos"
MENU = ["Cómo amaneció", "Alimentos", "Visores", "Combustibles", "Camas", "Lo que viene", "Datos públicos"]


@pytest.mark.parametrize("archivo", ["tablero-alimentos.test.mjs", "tablero-alimentos-senales.test.mjs", "tablero-alimentos-tarjeta.test.mjs"])
def test_los_calculos_con_node(archivo):
    r = subprocess.run([_need_node(), "--test", str(JS / archivo)], capture_output=True, text=True, timeout=120)
    assert r.returncode == 0 and "# fail 0" in r.stdout and "# skipped 0" in r.stdout, r.stdout[-6000:] + r.stderr[-1000:]


def test_la_foto_no_lleva_lo_que_no_es_publico():
    """Nada de personas, establecimientos ni medicinas; y cada enlace es de un sitio que se nombra aquí."""
    texto = json.dumps(DOC, ensure_ascii=False)
    assert not re.search(r"\bRUC\b|raz[oó]n social|@|digemid|\b(?:10|20)\d{9}\b", texto, re.IGNORECASE)
    assert set(re.findall(r"https?://([^/\"]+)", texto)) == {"app.powerbi.com", "proyectos.inei.gob.pe"}


@pytest.fixture
def pagina(abre):  # noqa: F811
    def _pagina(resto="", ahora=None, estilo=None, **opciones):
        page, api, fallas = abre(f"{RUTA}{resto}", ids=None, **opciones)
        if estilo:
            page.evaluate("(v) => localStorage.setItem('enso-tablero-preferencias-v1', JSON.stringify(v))", {"v": 1, "orden": {}, "plegadas": [], "ocultos": {}, "periodo": "hoy", **estilo})
        if ahora or estilo:
            page.clock.set_fixed_time(ahora or EL_30)
            page.reload()
        page.locator(f"{CAJA} [data-seccion=ali-mapa] path[data-depto]").first.wait_for()
        assert [f for f in fallas if "/data/" not in f and "Failed to load resource" not in f] == [], "los del sitio construido no están en una copia limpia"
        return page
    return _pagina


def menu(page) -> list[str]:
    return page.locator(".tb-cab:visible nav a").all_inner_texts()


@pytest.mark.browser
def test_sale_entre_las_dos_pantallas_y_se_va_y_se_vuelve_por_el_mismo_menu(pagina):
    page = pagina(sesion=True)
    page.locator(".tb-cab:visible nav a", has_text="Detalle").wait_for()  # la sesión llega después y completa el menú
    completo = [*MENU[:6], "Detalle", "Indicadores", MENU[6]]
    assert menu(page) == completo
    page.locator(".tb-cab:visible nav a", has_text="Lo que viene").click()
    page.locator(".tb-cab:visible nav a[aria-current=page]", has_text="Lo que viene").wait_for()
    assert menu(page) == completo
    page.locator(".tb-cab:visible nav a", has_text="Alimentos").click()
    expect(page.locator(".tb-cab:visible nav a[aria-current=page]")).to_have_text("Alimentos")


@pytest.mark.browser
def test_sin_cuenta_se_ofrecen_las_dos_vecinas(pagina):
    assert menu(pagina()) == MENU


MAPA, TARJETAS, LISTA = (f"[data-seccion=ali-{x}]" for x in ("mapa", "criticas", "alimentos"))


@pytest.mark.browser
def test_tocar_el_departamento_de_una_tarjeta_compara_ese_alimento_en_el_mapa(pagina):
    page = pagina("/costo", ahora=EL_30)
    expect(page.locator(f"{MAPA} .ali-capa")).to_have_text("Costo mensual de alimentos básicos por persona, por departamento")
    page.locator(f"{TARJETAS} li", has_text="Papa en Jaén").locator("button", has_text="Cajamarca").click()
    expect(page.locator(f"{MAPA} .ali-capa")).to_have_text("Papa: precio al consumidor, por departamento")
    expect(page.locator(f"{MAPA} path.tb-lider")).to_have_attribute("data-depto", "06")
    expect(page.locator(".ali-depto h2")).to_have_text("Cajamarca")
    assert page.evaluate("location.hash") == f"{RUTA}/06/papa"
    page.reload()
    expect(page.locator(f"{MAPA} .ali-capa")).to_have_text("Papa: precio al consumidor, por departamento")
    page.locator(f"{MAPA} path[data-depto='20']").click()
    expect(page.locator(".ali-depto h2")).to_have_text("Piura")
    page.locator(f"{MAPA} button", has_text="Costo general").click()
    expect(page.locator(f"{MAPA} .ali-capa")).to_have_text("Costo mensual de alimentos básicos por persona, por departamento")


@pytest.mark.browser
def test_el_departamento_critico_en_conjunto_abre_su_mapa_y_el_selector_guarda_el_foco(pagina):
    page = pagina(ahora=EL_30)
    page.locator(f"{TARJETAS} li").first.locator("button", has_text="Junín").click()
    expect(page.locator(f"{MAPA} .ali-capa")).to_have_text("Costo mensual de alimentos básicos por persona, por departamento")
    expect(page.locator(f"{MAPA} path[data-depto='20'] title")).to_contain_text("crítico; S/\u00a0138 en diciembre, S/\u00a019 más que en noviembre")
    page.locator(f"{MAPA} select[name=vista]").select_option("arroz-a-lima")
    expect(page.locator(f"{MAPA} .ali-capa")).to_have_text("Arroz que cada departamento envía a Lima")
    assert page.evaluate("document.activeElement.name") == "vista"


@pytest.mark.browser
def test_abre_en_el_alimento_que_mas_subio_y_tocar_otro_trae_su_ficha(pagina):
    page = pagina(ahora=EL_30)
    expect(page.locator(f"{MAPA} .ali-capa")).to_have_text("Papa: precio al consumidor, por departamento")
    page.locator(f"{LISTA} select[name=orden]").select_option("lima")
    assert page.evaluate("document.activeElement.name") == "orden"
    expect(page.locator(f"{LISTA} tbody tr").first).to_contain_text("Arroz")
    page.locator(f"{LISTA} tbody button", has_text="Cebolla").click()
    expect(page.locator(f"{MAPA} .ali-capa")).to_have_text("Cebolla: precio al consumidor, por departamento")
    expect(page.locator(".ali-alimento h2")).to_have_text("Cebolla")
    page.locator("select[name=alimento]").select_option("Pescado bonito")  # sin mapa: solo hay precio en Lima y Callao
    expect(page.locator(".ali-alimento h2")).to_have_text("Pescado bonito")
    expect(page.locator(f"{MAPA} .ali-capa")).to_have_text("Cebolla: precio al consumidor, por departamento")


@pytest.mark.browser
@pytest.mark.parametrize(("ancho", "alto"), [(1366, 768), (1366, 600), (390, 844)])
def test_cada_tarjeta_abre_su_nota_dentro_de_la_ventana_y_escape_la_cierra(pagina, ancho, alto):
    page = pagina(ahora=EL_30, ancho=ancho, alto=alto)
    botones, globo = page.locator(f"{TARJETAS} .tb-i"), page.locator("#explica")
    assert botones.count() == page.locator(f"{TARJETAS} li.ali-critica").count() == 6
    for i, titulo in enumerate(["Costo mensual de alimentos básicos por persona, Junín", "Alimento básico en riesgo: papa", "Papa en Jaén", "Tomate en Piura", "Pollo en Lambayeque", "Arroz: ingreso a Lima"]):
        botones.nth(i).click()
        expect(globo.locator("> b")).to_have_text(titulo)
        caja = globo.bounding_box()
        assert caja["x"] >= 0 and caja["y"] >= 0 and caja["x"] + caja["width"] <= ancho and caja["y"] + caja["height"] <= alto
        page.keyboard.press("Escape")
        expect(globo).to_be_hidden()


@pytest.mark.browser
def test_con_la_pestana_abierta_pasa_a_atrasado_sin_recargar(pagina):
    page = pagina(ahora=EL_30)
    expect(page.locator(".tb-cab:visible h1")).to_have_text("Alimentos: reporte al 30 dic 2026")
    expect(page.locator(".ali-frase")).not_to_contain_text("sin actualizar")
    page.clock.set_fixed_time(datetime(2027, 1, 11, 15, tzinfo=timezone.utc))
    page.evaluate("document.dispatchEvent(new Event('visibilitychange'))")
    expect(page.locator(".ali-frase")).to_contain_text("Precios al 30 dic, sin actualizar desde entonces.")
    expect(page.locator(TARJETAS)).to_contain_text("Atrasado")


@pytest.mark.browser
@pytest.mark.parametrize(("ancho", "alto"), [(1366, 768), (1920, 1080), (820, 1180), (390, 844)])
def test_lo_de_arriba_entra_en_la_pantalla_y_nada_se_sale(pagina, ancho, alto):
    page = pagina(ahora=EL_30, ancho=ancho, alto=alto)
    assert page.evaluate("document.documentElement.scrollWidth") <= ancho
    if ancho >= 1100:
        abajo = page.evaluate("Math.max(...[...document.querySelectorAll('.ali-arriba [data-seccion]')].map((x) => x.getBoundingClientRect().bottom))")
        assert abajo <= alto, "las tres secciones se ven sin desplazarse"


@pytest.mark.browser
@pytest.mark.parametrize("modo", MODOS)
@pytest.mark.parametrize("estilo", [None, *ESTILOS])
def test_se_lee_en_cada_estilo(pagina, estilo, modo):
    for resto in ("", "/20/costo", "/06/papa"):
        page = pagina(resto, estilo={"estilo": estilo, "modo": modo}, alto=1500)  # la lista entera a la vista: lo que un cuadro recorta no se puede medir
        page.evaluate("async () => { await document.fonts.ready; }")
        page.locator(".ali-metodo summary").click()
        assert page.evaluate("[document.documentElement.dataset.estilo ?? null, document.documentElement.dataset.theme]") == [estilo, modo]
        assert len(legible.mide(page, "body")) >= 3 and legible.no_se_leen(page, "body") == []


@pytest.mark.browser
@pytest.mark.parametrize("resto", ["/constructor", "/99/nada", "/toString/yuyo"])
def test_una_direccion_mal_escrita_no_rompe_la_pagina(pagina, resto):
    expect(pagina(resto, ahora=EL_30).locator(".ali-depto h2")).to_have_text("Junín")


@pytest.mark.browser
def test_si_el_mapa_llega_con_otra_forma_se_dice_y_la_lista_sigue(abre):  # noqa: F811
    page, _, _ = abre("#/publico/dengue", ids=None)
    page.route("**/assets/peru-map.json*", lambda r: r.fulfill(json={}))
    page.goto(page.url.split("#")[0] + RUTA)
    page.reload()
    expect(page.locator("[data-seccion=ali-mapa]")).to_contain_text("No llegó el mapa (llegó con otra forma). Las tablas están completas.")
    assert page.locator("[data-seccion=ali-alimentos] tbody tr").count() == len(DOC["alimentos"])


@pytest.mark.browser
def test_si_falta_un_departamento_la_pagina_lo_dice_y_no_muestra_una_lista_incompleta(abre):  # noqa: F811
    page, _, _ = abre("#/publico/dengue", ids=None)
    sin_tumbes = {**DOC, "departamentos": [d for d in DOC["departamentos"] if d["codigo"] != "24"]}
    page.route("**/alimentos/precios.json*", lambda r: r.fulfill(json=sin_tumbes))
    page.goto(page.url.split("#")[0] + RUTA)
    page.reload()
    expect(page.locator("#publica")).to_contain_text("no trae Tumbes")
    assert page.locator("[data-seccion=ali-alimentos]").count() == 0


def _comprueba_ancho(page, ancho):
    resultado = page.evaluate("""(ancho) => ({
        ancho: document.documentElement.scrollWidth,
        fuera: [...document.querySelectorAll('body *')].map(el => {
            const r = el.getBoundingClientRect();
            return {etiqueta: el.tagName, clase: el.getAttribute('class'), derecha: Math.round(r.right), ancho: Math.round(r.width)};
        }).filter(r => r.derecha > ancho && r.ancho > 0).slice(0, 30)
    })""", ancho)
    assert resultado["ancho"] <= ancho, resultado


@pytest.mark.browser
def test_en_un_telefono_angosto_y_con_la_letra_al_doble_nada_se_sale(pagina):
    page = pagina(ahora=EL_30, ancho=320, alto=640)
    _comprueba_ancho(page, 320)
    page = pagina(ahora=EL_30, ancho=1366, alto=768)
    page.evaluate("document.documentElement.style.fontSize = '200%'")
    _comprueba_ancho(page, 1366)
    expect(page.locator(".tb-cab:visible [data-personalizar=boton]")).to_be_visible()
    expect(page.locator(".ali-elige select").first).to_be_visible()


@pytest.mark.browser
def test_en_papel_sale_la_lista_entera_y_como_se_calcula(pagina):
    page = pagina(ahora=EL_30)
    page.emulate_media(media="print")
    page.evaluate("window.dispatchEvent(new Event('beforeprint'))")
    assert page.locator(".ali-corre").evaluate_all("(l) => l.length === 2 && l.every((x) => x.scrollHeight <= x.clientHeight + 1)")
    assert page.locator(".ali-metodo dl").is_visible()


@pytest.mark.browser
def test_personalizar_pliega_quita_y_se_guarda_solo_para_esta_pantalla(pagina):
    page = pagina(ahora=EL_30)
    page.locator("[data-pliega=ali-alimentos]").click()
    expect(page.locator(f"{LISTA}.tb-plegada")).to_contain_text("Papa")
    page.locator(".tb-cab:visible [data-personalizar=boton]").click()
    page.locator("[data-casilla='criticas:lima']").uncheck()
    page.locator("[data-listo]").click()
    expect(page.locator(TARJETAS)).to_contain_text("Fuera de su vista: Lo que más deja de llegar a Lima")
    page.reload()
    page.locator(f"{LISTA}.tb-plegada").wait_for()
    assert page.locator(f"{TARJETAS} li.ali-critica").count() == len(DOC["criticas"]) + 1  # las de costo y básico en riesgo, menos la que se quitó
    guardado = json.loads(page.evaluate("localStorage.getItem('enso-tablero-preferencias-v1')"))
    assert list(guardado["pantallas"]) == ["alimentos"] and guardado["plegadas"] == []


FALTAN = "Sin dato: Amazonas, Áncash, Cusco, Puno, San Martín y Tumbes."


@pytest.mark.browser
@pytest.mark.parametrize(("ancho", "alto"), [(1366, 768), (1366, 600), (390, 844)])
def test_los_departamentos_sin_dato_se_leen_al_abrir_sin_desplazarse(pagina, ancho, alto):
    page = pagina(ahora=EL_30, ancho=ancho, alto=alto)
    frase = page.locator(".ali-titulo")
    expect(frase).to_contain_text(FALTAN)
    expect(frase).to_contain_text("Precios al 30 dic.")
    caja = frase.bounding_box()
    assert caja["y"] >= 0 and caja["y"] + caja["height"] <= alto


@pytest.mark.browser
def test_la_tarjeta_de_los_criticos_no_se_puede_quitar_y_dice_por_que(pagina):
    page = pagina(ahora=EL_30)
    page.locator(".tb-cab:visible [data-personalizar=boton]").click()
    page.locator("[data-casilla='criticas:conjunto']").uncheck()
    expect(page.locator("dialog[open]")).to_contain_text("se ve igual: hay departamentos en nivel crítico")
    page.locator("[data-listo]").click()
    expect(page.locator(f"{TARJETAS} li").first).to_contain_text("8 departamentos en nivel crítico")


@pytest.mark.browser
@pytest.mark.parametrize(("ancho", "alto"), [(1366, 768), (390, 844)])
def test_cada_boton_y_cada_vista_hace_lo_que_dice(pagina, ancho, alto):
    """Todos los botones de comparar, todas las vistas del selector y todos los departamentos: ninguno falla ni se sale de la pantalla."""
    page = pagina(ahora=EL_30, ancho=ancho, alto=alto)
    fallas = []
    page.on("pageerror", lambda e: fallas.append(str(e)))
    vista, depto, alimento = (page.locator(f"select[name={x}]") for x in ("vista", "depto", "alimento"))
    botones = page.locator(f"{TARJETAS} button[data-vista], {LISTA} button[data-vista]")
    for i in range(botones.count()):
        boton = botones.nth(i)
        pide, lugar, dice = boton.get_attribute("data-vista"), boton.get_attribute("data-de"), boton.inner_text()
        boton.click()
        expect(vista).to_have_value(pide)
        if lugar:
            expect(page.locator(".ali-depto h2")).to_have_text(dice)
    for v in vista.locator("option").evaluate_all("l => l.map((o) => o.value)"):
        vista.select_option(v)
        expect(page.locator(f"{MAPA} path[data-depto]")).to_have_count(25)
    for n in alimento.locator("option").all_inner_texts():
        alimento.select_option(label=n)
        expect(page.locator(".ali-alimento h2")).to_have_text(n)
    for d in depto.locator("option").all_inner_texts():
        depto.select_option(label=d)
        expect(page.locator(".ali-depto h2")).to_have_text(d)
        assert not re.search(r"undefined|NaN|\[object", page.locator(CAJA).inner_text()), d
    assert fallas == [] and page.evaluate("document.documentElement.scrollWidth") <= ancho


@pytest.mark.browser
def test_un_archivo_que_ya_no_cuadra_se_dice_y_no_se_dibuja(abre):  # noqa: F811
    page, _, _ = abre("#/publico/dengue", ids=None)
    otro = json.loads(json.dumps(DOC))
    next(x for x in next(d for d in otro["departamentos"] if d["codigo"] == "20")["alimentos"] if x["n"] == "Papa")["n"] = "Papa blanca"
    page.route("**/alimentos/precios.json*", lambda r: r.fulfill(json=otro))
    page.goto(page.url.split("#")[0] + RUTA)
    page.reload()
    expect(page.locator("#publica")).to_contain_text("en Piura falta el precio o el cambio del mes de Papa")
    assert page.locator("[data-seccion=ali-alimentos]").count() == 0


@pytest.mark.browser
def test_los_iconos_se_quitan_y_vuelven_y_lo_que_no_se_leyo_se_dice(pagina, dia_real):  # noqa: F811
    page = pagina()
    page.route("**/api/tablero/publico", lambda r: r.fulfill(json=dia_real["externo"]))
    page.reload()
    page.locator(f"{CAJA} [data-vista=costo]").first.click()
    iconos, casilla = page.locator(f"{CAJA} [data-seccion=ali-mapa] .tb-senal-via"), page.locator(f"{CAJA} [name=senales]")
    expect(page.locator(f"{CAJA} .ali-leyenda")).to_contain_text("Vía nacional cerrada")
    puestos = iconos.count()
    assert puestos > 0
    assert page.evaluate("Math.max(...[...document.querySelectorAll('.ali-arriba [data-seccion]')].map((x) => x.getBoundingClientRect().bottom)) <= document.querySelector('.ali-generales').getBoundingClientRect().top"), "con los íconos, el mapa no tapa lo de abajo"
    casilla.uncheck()
    expect(iconos).to_have_count(0)
    expect(casilla).to_be_focused()
    casilla.check()
    expect(iconos).to_have_count(puestos)
    page.locator(f"{CAJA} [name=depto]").select_option("04")
    expect(page.locator(f"{CAJA} .ali-que-mas h3")).to_have_text("Qué más pasa en Arequipa")
    page.route("**/api/tablero/publico", lambda r: r.fulfill(status=500, body=""))
    page.route("**/data/feed.json", lambda r: r.fulfill(status=500, body=""))
    page.reload()
    expect(page.locator(f"{CAJA} [data-seccion=ali-mapa] .tb-falta")).to_have_text("Sin dato ahora: vía cerrada, emergencia de combustible, huaico o río en rojo.")
    assert page.locator(f"{CAJA} .ali-que-mas li").all_inner_texts()[0].endswith("s/d MTC")


@pytest.mark.browser
@pytest.mark.parametrize(("ancho", "alto"), [(1366, 768), (390, 844)])
def test_sin_reporte_nuevo_del_mtc_se_ven_las_vias_cerradas_con_su_fecha_y_su_motivo(pagina, ancho, alto):
    """El 1 de enero de 2027 el MTC no publicó y el mapa decía «Sin dato ahora: vía cerrada» con 22 cierres en el documento."""
    page = pagina(ahora=datetime(2027, 1, 1, 2, tzinfo=timezone.utc), ancho=ancho, alto=alto)
    page.route("**/api/tablero/publico", lambda r: r.fulfill(json=sin_reporte_nuevo(EXTERNO, "2027-01-01T01:55:00Z")))
    page.reload()
    marcas = page.locator(f"{MAPA} .tb-cierres-m polygon")
    marcas.first.wait_for()
    expect(page.locator(f"{MAPA} .ali-leyenda")).to_contain_text("reporte del 29 dic")
    assert "vía cerrada" not in " ".join(page.locator(f"{MAPA} .tb-falta").all_inner_texts())
    page.locator(f"{MAPA} .tb-cierres-m polygon[data-depto='04']").first.click()
    expect(page.locator(".ali-depto h2")).to_have_text("Arequipa")
    ficha = page.locator(".ali-que-mas")
    expect(ficha.locator(".ali-cierres").first).to_contain_text("Panamericana Sur, km")
    expect(ficha).to_contain_text("Por dónde ir:")
    assert ficha.locator("a", has_text="SUTRAN").get_attribute("href") == "https://alertasviales.sutran.gob.pe/"
    page.locator(f"{CAJA} [name=depto]").select_option("18")
    expect(ficha).to_contain_text("Entre Lima y Moquegua: Panamericana Sur cerrada en")
    assert page.evaluate("document.documentElement.scrollWidth") <= ancho
