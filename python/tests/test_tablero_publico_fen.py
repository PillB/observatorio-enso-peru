"""La subpestaña pública «Foto del 24 de diciembre»: muestra los datos de ``data/tablero`` y no inventa los que faltan.

Lo que se le pide a cualquier subpestaña (política de seguridad, teléfono, accesibilidad) está en ``test_tablero_publico``.
"""
from __future__ import annotations

import csv
import json
import re
import subprocess
from itertools import product

import pytest
from test_geo_console import _need_node
from test_tablero_pantallas import DESBORDES, JS, sitio  # noqa: F401
from test_tablero_publico import AXE, _axe, abre, revisa  # noqa: F401
from tools import tablero_fen as T

MODULO = T.PUBLICO.parents[1] / "js" / "tablero" / "publico" / "fen.js"


def test_las_funciones_de_la_subpestana_con_node():
    r = subprocess.run([_need_node(), "--test", str(JS / "tablero-publico-fen.test.mjs")], capture_output=True, text=True, timeout=120)
    assert r.returncode == 0 and "# fail 0" in r.stdout, r.stdout[-3000:] + r.stderr[-1000:]


def test_cada_dimension_esta_en_un_solo_tema():
    dims = re.findall(r"'([a-z]+)'", " ".join(re.findall(r"dims: \[(.*?)\]", MODULO.read_text(encoding="utf-8"))))
    assert sorted(dims) == sorted(d["id"] for d in json.loads(T.OUT.read_text(encoding="utf-8"))["dimensiones"])


CABE = DESBORDES.replace(".tb-hoja:not([hidden]) .tb-panel, .tb-cab", ".fen-panel, .fen-v-mapa, .fen-v-no, .tb-cab").replace(
    "'*:not(.visually-hidden)'", "'*:not(.visually-hidden, .fen-v-como div, .fen-v-como div *, svg *)'")


@pytest.mark.browser
@pytest.mark.parametrize("letra", ["browser", "browser_letras_anchas"])
@pytest.mark.parametrize(("ancho", "alto"), [(1366, 768), (1920, 1080)])
def test_la_vista_unica_entra_completa_sin_desplazarse(request, sitio, letra, ancho, alto):  # noqa: F811
    """Con cada mapa, con el país o un departamento, y con todo atrasado, que es cuando cada fila ocupa más."""
    assert CABE.count("fen-") == 5  # la medida apunta a esta vista: con un selector vacío pasaría siempre
    ctx = request.getfixturevalue(letra).new_context(viewport={"width": ancho, "height": alto}, locale="es-PE")
    try:
        page, malos = ctx.new_page(), {}
        for dia in ("2026-12-24T18:00:00-05:00", "2027-06-30T12:00:00-05:00"):
            page.clock.set_fixed_time(dia)
            page.goto(f"{sitio}/tablero/#/publico/fen")
            page.reload()
            page.locator("#fen-v-dibujo path").first.wait_for()
            assert page.locator(".fen-panel:visible").count() == 10
            capas = page.locator("#fen-v-capa option").evaluate_all("os => os.map((o) => o.value)")
            assert len(capas) == 32  # 31 indicadores y el conteo de alertas
            for dep, capa in product(("", "20", "16"), capas):
                page.locator("#fen-v-dep").select_option(dep)
                page.locator("#fen-v-capa").select_option(capa)
                malos[dia[:10], dep, capa] = page.evaluate(CABE)
        assert {k: m for k, m in malos.items() if m} == {}
    finally:
        ctx.close()


@pytest.mark.browser
def test_una_fila_pinta_el_mapa_y_un_departamento_cambia_todas_las_filas(abre):  # noqa: F811
    from playwright.sync_api import expect

    page, _, fallas = abre("#/publico/fen", ids=None)
    cifra = lambda ident: page.locator(f'[data-ind="{ident}"] b')  # noqa: E731
    expect(cifra("agua-cortes")).to_have_text("15")
    expect(page.locator('.fen-panel[data-dim="agua"] .fen-peor')).to_have_text("más en Lima: 10; sin dato en Arequipa y Piura")
    expect(cifra("damnificados")).to_have_text("sin dato")
    page.locator('[data-capa="vias-interrumpidas"]').press("Enter")
    expect(page.locator('[data-capa="vias-interrumpidas"]')).to_be_focused()  # el teclado sigue donde estaba
    expect(page.locator("#fen-v-dibujo circle")).to_have_count(len({f["ubigeo"] for f in T.tabla("vias") if f["estado"] == "Interrumpido"}))
    page.locator('#fen-v-dibujo path[data-dep="14"]').click()  # Lambayeque
    expect(page.locator("#fen-v-de")).to_have_text("Lambayeque")
    expect(page.locator("#fen-v-dep")).to_have_value("14")
    # Defensoría no trae a Lambayeque: sin dato. MIDAGRI: 4323 ha menos. Poechos queda en Piura. El gasto de una familia es nacional.
    for ident, texto in (("conflictos", "sin dato"), ("siembras-normal", "-4323"), ("embalse-poechos", "otro lugar"), ("gasto-familia", "solo país"),
                         ("vias-interrumpidas", "2"), ("dengue-nacional", "30.125")):
        expect(cifra(ident)).to_have_text(texto)
    page.locator('.fen-panel[data-dim="agua"] h3 a').click()
    expect(page.locator('[data-ind="agua-cortes"] .metric-value')).to_have_text("15")
    page.go_back()
    expect(page.locator("#fen-v-de")).to_have_text("Lambayeque")  # se vuelve al mismo sitio
    expect(page.locator('[data-capa="vias-interrumpidas"]')).to_have_attribute("aria-pressed", "true")
    page.locator("#fen-v-dep").select_option("")
    expect(cifra("siembras-normal")).to_have_text("-59.755")
    assert not fallas, fallas


@pytest.mark.browser
def test_la_vista_dice_lo_que_no_cuadra_y_cuanto_esta_al_dia(abre):  # noqa: F811
    from playwright.sync_api import expect

    page, _, _ = abre("#/publico/fen", ids=None)
    page.clock.set_fixed_time("2026-12-24T18:00:00-05:00")
    page.reload()
    expect(page.locator(".fen-v-no li")).to_have_count(5)
    expect(page.locator(".tb-publica .notice")).to_contain_text("foto del 24 de diciembre de 2026")
    expect(page.locator(".fen-v-cab p")).to_contain_text("34 de 38 cifras al día")
    expect(page.locator('[data-ind="conflictos"] .fen-viejo')).to_have_text("54 d, atrasado")


@pytest.mark.browser
def test_la_vista_cumple_wcag_en_una_pantalla_ancha(abre):  # noqa: F811
    """La vara de las subpestañas mira el teléfono; aquí las filas son más bajas y hay que poder tocarlas (24 px)."""
    page, _, _ = abre("#/publico/fen", ids=None)
    page.locator("#fen-v-dibujo path").first.wait_for()
    page.clock.resume()
    page.evaluate(_axe())
    assert page.evaluate(AXE, ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa"]) == []


@pytest.mark.browser
def test_en_el_telefono_tocar_una_fila_lleva_al_mapa(abre):  # noqa: F811
    from playwright.sync_api import expect

    page, _, _ = abre("#/publico/fen", ids=None, ancho=390, alto=844)
    page.locator('[data-capa="lluvias-emergencia"]').click()
    expect(page.locator("#fen-v-dibujo svg")).to_be_in_viewport(ratio=0.9)


@pytest.mark.browser
def test_fuentes_lista_cada_indicador_con_su_enlace_y_cada_fuente_con_su_proxima_fecha(abre):  # noqa: F811
    from playwright.sync_api import expect

    page, _, _ = abre("#/publico/fen/fuentes", ids=None)
    ids = [i["id"] for d in json.loads(T.OUT.read_text(encoding="utf-8"))["dimensiones"] for i in d["indicadores"]]
    page.locator(".fen-res [data-ind]").first.wait_for()
    assert page.locator(".fen-res [data-ind]").evaluate_all("l => l.map((f) => f.dataset.ind)") == ids
    expect(page.locator("#fen-n")).to_contain_text("52 filas")
    page.locator("#fen-q").fill("CHIRPS")
    expect(page.locator("#fen-n")).to_have_text("Página 1 de 1, 1 fila")
    expect(page.locator("#fen-filas")).to_contain_text("2026-12-27")


@pytest.mark.browser
def test_un_tema_muestra_sus_cifras_y_su_mapa(abre):  # noqa: F811
    from playwright.sync_api import expect

    page, _, fallas = abre("#/publico/fen", ids=None)
    page.locator(".fen-nav").get_by_role("link", name="Agua").click()
    expect(page.locator('[data-ind="agua-cortes"] .metric-value')).to_have_text("15")
    # Piura tiene cortes que el registro no muestra: «sin dato», con su motivo, nunca 0.
    expect(page.locator("#fen-mapa tr", has_text="Piura")).to_contain_text("sin dato")
    expect(page.locator("#fen-mapa")).to_contain_text("hay un corte reportado que el registro no muestra abierto")
    page.locator("#fen-ind").select_option("agua-cortes-reportados")
    expect(page.locator("#fen-mapa tr", has_text="Piura").locator("td")).to_have_text("3")
    assert not fallas, fallas


@pytest.mark.browser
def test_las_tablas_se_buscan_y_se_pasan_de_pagina(abre):  # noqa: F811
    from playwright.sync_api import expect

    page, _, _ = abre("#/publico/fen/agua", ids=None)
    with (T.BASE / "tablas" / "cortes_sunass.csv").open(encoding="utf-8", newline="") as f:
        filas = list(csv.DictReader(f))
    piura = [f for f in filas if "piura" in " ".join(f.values()).lower()]
    expect(page.locator("#fen-n")).to_have_text("Página 1 de 73, 1084 filas")  # 1084 / 15 = 72,3
    page.locator("#fen-sig").click()
    expect(page.locator("#fen-filas tbody tr").first).to_contain_text(filas[15]["codigo"])
    page.locator("#fen-q").fill("PIÚRA")  # desde la página 2: la búsqueda vuelve a la primera
    expect(page.locator("#fen-n")).to_contain_text("Página 1 de ")
    expect(page.locator("#fen-n")).to_contain_text(f"{len(piura)} filas")
    page.locator("#fen-q").fill("no existe")
    expect(page.locator("#fen-n")).to_have_text("Ninguna fila coincide con la búsqueda.")


@pytest.mark.browser
def test_una_tabla_que_no_carga_no_muestra_filas_de_la_anterior(abre):  # noqa: F811
    from playwright.sync_api import expect

    page, _, fallas = abre("#/publico/fen/agua", ids=None)
    page.route("**/situacion_agua.csv", lambda r: r.fulfill(status=500, body="roto"))
    expect(page.locator("#fen-n")).to_contain_text("1084 filas")
    page.locator("#fen-tabla").select_option("situacion_agua")
    expect(page.locator("#fen-filas")).to_contain_text("No se pudo cargar esta tabla")
    page.locator("#fen-q").fill("piura")
    expect(page.locator("#fen-filas tr")).to_have_count(0)
    expect(page.locator("#fen-n")).to_have_text("")
    expect(page.locator("#fen-sig")).to_be_disabled()
    assert [f for f in fallas if "status of 500" not in f and "situacion_agua.csv" not in f] == []


@pytest.mark.browser
def test_una_tabla_que_llega_tarde_no_reemplaza_a_la_elegida_despues(abre):  # noqa: F811
    from playwright.sync_api import expect

    lentas = []
    page, _, _ = abre("#/publico/fen/agua", ids=None)
    page.route("**/situacion_agua.csv", lentas.append)
    expect(page.locator("#fen-n")).to_contain_text("1084 filas")
    page.locator("#fen-tabla").select_option("situacion_agua")
    expect(page.locator("#fen-filas")).to_have_text("Cargando la tabla…")
    page.locator("#fen-tabla").select_option("deficit_hidrico_distritos")
    expect(page.locator("#fen-n")).to_contain_text("904 filas")
    with page.expect_response("**/situacion_agua.csv"):
        lentas[0].continue_()
    page.wait_for_timeout(300)
    expect(page.locator("#fen-n")).to_contain_text("904 filas")


@pytest.mark.browser
def test_los_cortes_y_los_rios_dejan_de_ser_vigentes_al_dia_siguiente(abre):  # noqa: F811
    from playwright.sync_api import expect

    page, _, _ = abre("#/publico/fen/fuentes", ids=None)
    for dia, texto in (("2026-12-24T23:00:00-05:00", "Vigente"), ("2026-12-25T00:01:00-05:00", "Atrasado: dato de hace 1 día")):
        page.clock.set_fixed_time(dia)
        page.reload()
        for ident in ("agua-cortes", "rios-umbral"):
            expect(page.locator(f'[data-ind="{ident}"] .chip')).to_have_text(texto)


@pytest.mark.browser
def test_el_mapa_se_colorea_con_la_politica_de_seguridad_de_la_pagina(abre):  # noqa: F811
    """Con un color que la política bloquea, todo el país sale negro: se lee como el nivel más alto en todas partes."""
    from playwright.sync_api import expect

    page, _, fallas = abre("#/publico/fen/salud", ids=None)
    page.locator("#fen-ind").select_option("dengue-departamento")
    expect(page.locator("#fen-mapa path")).to_have_count(25)
    pintado = _pintado(page)
    assert not [d for d, (relleno, _) in pintado.items() if relleno == "rgb(0, 0, 0)"]
    assert len({opacidad for _, opacidad in pintado.values()}) > 5
    assert "fen-rayas" in pintado["Tacna"][0]  # de 1 a 4 casos: suprimido, no cero
    assert (pintado["Moquegua"][1], pintado["La Libertad"][1]) == (0, 1)  # informa 0, y el que más casos tiene
    assert not fallas, fallas


def _pintado(page) -> dict[str, list]:
    """{departamento: [relleno, opacidad]} como los pintó el navegador."""
    return page.locator("#fen-mapa path").evaluate_all("""ps => Object.fromEntries(ps.map((p) => {
      const s = getComputedStyle(p);
      return [p.querySelector('title').textContent.split(':')[0], [s.fill, Number(s.fillOpacity)]];
    }))""")


@pytest.mark.browser
def test_solo_el_tema_abierto_sale_marcado(abre):  # noqa: F811
    from playwright.sync_api import expect

    page, _, _ = abre("#/publico/fen/vias", ids=None)
    expect(page.locator(".fen-nav a[aria-current]")).to_have_text(["Vías"])


@pytest.mark.browser
@pytest.mark.parametrize("tema", ["prioridad", "agua", "lluvias", "vias", "salud", "social", "alimentos", "fuentes"])
def test_cada_tema_cumple_la_vara_de_las_subpestanas(abre, tema):  # noqa: F811
    assert revisa(abre, f"fen/{tema}", ids=None) == []


@pytest.mark.browser
@pytest.mark.parametrize(("tema", "indicador", "tabla", "excluido"), [
    # Tacna tiene 6 vías restringidas y un corte programado: figura en las dos fuentes, pero no en esos conteos.
    ("vias", "vias-interrumpidas", "vias", "los de tránsito restringido no entran"),
    ("agua", "agua-cortes", "cortes_sunass", "los que aún no empezaban y los terminados no entran"),
])
def test_un_departamento_en_gris_no_se_da_por_ausente_de_la_fuente(abre, tema, indicador, tabla, excluido):  # noqa: F811
    from playwright.sync_api import expect

    assert [f for f in T.tabla(tabla) if f["ubigeo"][:2] == "23"]
    page, _, _ = abre(f"#/publico/fen/{tema}", ids=None)
    page.locator("#fen-ind").select_option(indicador)
    expect(page.locator("#fen-mapa path title", has_text="Tacna")).to_have_text("Tacna: sin registros que entren en este conteo")
    expect(page.locator("#fen-mapa p")).to_contain_text(excluido)
    expect(page.locator("#fen-mapa")).not_to_contain_text("no figura")


@pytest.mark.browser
def test_una_celda_con_dos_fuentes_da_dos_enlaces(abre):  # noqa: F811
    from playwright.sync_api import expect

    page, _, _ = abre("#/publico/fen/alimentos", ids=None)
    page.locator("#fen-tabla").select_option("ipc_ciudades")
    page.locator("#fen-q").fill("Huaraz")
    enlaces = page.locator("#fen-filas tbody a")
    expect(enlaces).to_have_text(["enlace 1", "enlace 2"])
    assert not [u for u in enlaces.evaluate_all("as => as.map((a) => a.href)") if "|" in u or "%7C" in u or "%20" in u]


@pytest.mark.browser
def test_alimentos_dice_para_que_decision_sirve_y_compara_alimento_por_alimento(abre):  # noqa: F811
    from playwright.sync_api import expect

    page, _, _ = abre("#/publico/fen", ids=None)
    page.locator('[data-ind="arroz-expuesto"] button').click()
    expect(page.locator("#fen-v-decide")).to_contain_text("si asegurar arroz")
    page.locator('[data-ind="alimentos-12m"] button').click()  # lleva al mapa la inflación, con la decisión de su fila
    expect(page.locator("#fen-v-decide")).to_contain_text("los apoyos atados")
    expect(page.locator("#fen-v-decide")).not_to_contain_text("descarta")  # la inflación no lo lleva
    page.locator('[data-ind="arroz-expuesto"] button').click()
    expect(page.locator("#fen-v-decide a").first).to_have_attribute("href", re.compile("alerta-n-05.pdf$"))
    page.locator('[data-ind="conflictos"] button').click()
    expect(page.locator("#fen-v-decide")).to_be_empty()
    page.locator('.fen-nav a[href$="/alimentos"]').click()
    filas = page.locator("section[aria-labelledby=fen-ali-h] tbody tr")
    expect(filas).to_have_count(12)
    assert [t.split("\t")[0].strip() for t in filas.all_inner_texts()[:4]] == ["Mango", "Limón", "Arroz", "Papa"]
    expect(filas.nth(2)).to_contain_text("15,1 % en departamentos con nivel muy alto")
    expect(filas.nth(2)).to_contain_text("sin dato")  # el precio del arroz de hace un año
    expect(filas.filter(has_text="Cebolla")).to_contain_text("sin nivel en la alerta; la alerta pide vigilar")
    expect(page.locator("section[aria-labelledby=fen-ali-h] > p").first).to_contain_text("El MIDAGRI descarta escasez")
    expect(page.locator('.card[data-ind="papa-prevista"]')).to_contain_text("1,3 % menos papa en todo 2027")
    expect(page.locator(".fen-decide")).to_have_count(11)


@pytest.mark.browser
def test_la_vista_abre_por_los_departamentos_con_mas_alertas_y_dice_cuales(abre):  # noqa: F811
    from playwright.sync_api import expect

    page, _, fallas = abre("#/publico/fen", ids=None)
    expect(page.locator(".fen-prio button")).to_have_text(["Piura 13", "Puno 10", "Lima 9"])
    expect(page.locator("#fen-v-lista li").first).to_have_text("Piura13")
    expect(page.locator("#fen-v-lista li").nth(5)).to_have_text("Tumbes7")  # 3 alertas de producción; Pasco, con 7 en total, tiene 1
    page.locator('.fen-prio [data-prio="21"]').press("Enter")
    expect(page.locator('.fen-prio [data-prio="21"]')).to_be_focused()
    expect(page.locator("#fen-v-de")).to_have_text("Puno")
    expect(page.locator("#fen-v-decide")).to_contain_text("Puno, 10 de 15: huaicos, sequía, embalse bajo")
    page.locator(".fen-prio a").click()
    filas = page.locator("section[aria-labelledby=fen-pri-h] tbody tr")
    expect(filas).to_have_count(25)
    expect(page.locator("section[aria-labelledby=fen-pri-h]")).to_contain_text("no prueba que no pase")
    expect(filas.last).to_contain_text("Callao")
    expect(filas.last).to_contain_text("río sobre su umbral")  # lo que no se sabe se dice
    page.locator(".fen-reglas a").first.click()
    expect(page.locator('[data-ind="lluvia-riesgo"]')).to_be_visible()
    assert not fallas, fallas
