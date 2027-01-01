"""Los mandos de «Alimentos» en el navegador: periodo, indicadores, fórmulas, columnas, medida y globos. Cada uno se toca y se mira qué cambió.

Las cuentas van en ``js/tablero-alimentos-periodos.test.mjs``; lo que comparte con las otras pantallas aparte, en ``test_tablero_pantalla_suya.py``."""

from __future__ import annotations

import importlib.util
import json
import re
import subprocess
from pathlib import Path

import pytest
from test_geo_console import _need_node
from test_tablero_estilos import MODOS
from test_tablero_pantallas import AXE, JS, ROOT, expect, sitio  # noqa: F401
from test_tablero_personal import WCAG
from test_tablero_publico import CAJA, abre  # noqa: F401
from test_tablero_publico_alimentos import EL_30, LISTA, MAPA, TARJETAS, pagina  # noqa: F401

PER = json.loads((ROOT / "public/assets/tablero/alimentos/periodos.json").read_text(encoding="utf-8"))
GEN = json.loads((ROOT / "public/assets/tablero/alimentos/generales.json").read_text(encoding="utf-8"))
NOMBRES = {"temporada": "Desde el 1 nov", "mes": "Último mes", "semana": "Última semana", "hoy": "Hoy"}
FRANJA, TAMANOS = ".ali-generales .ali-numeros", [(1920, 1080), (1366, 768), (1366, 600), (820, 1180), (390, 844)]


def test_los_calculos_con_node():
    r = subprocess.run([_need_node(), "--test", str(JS / "tablero-alimentos-periodos.test.mjs")], capture_output=True, text=True, timeout=120)
    assert r.returncode == 0 and "# fail 0" in r.stdout and "# skipped 0" in r.stdout, r.stdout[-6000:] + r.stderr[-1000:]


def periodo(page, id_: str):
    page.locator(f"button[data-periodo={id_}]:visible").click()
    expect(page.locator(f"button[data-periodo={id_}]:visible")).to_have_attribute("aria-pressed", "true")


def suya(page) -> dict:
    return (json.loads(page.evaluate("localStorage.getItem('enso-tablero-preferencias-v1')") or "{}").get("pantallas") or {}).get("alimentos", {})


def ventana(page):
    page.locator(".tb-cab:visible [data-personalizar=boton]").click()
    page.locator("dialog[open] h2").wait_for()


def cabe(page, ancho: int):
    assert page.evaluate("document.documentElement.scrollWidth") <= ancho
    assert not re.search(r"undefined|NaN|\[object", page.locator(CAJA).inner_text())


def cifra(v: float, dec: int = 0) -> str:
    signo = "+" if round(v, dec) > 0 else "−" if round(v, dec) < 0 else ""
    return f"{signo}{abs(round(v, dec)):.{dec}f}".replace(".", ",")


def papa(page) -> str:
    return page.locator(f"{LISTA} tbody tr", has=page.locator("th button", has_text=re.compile("^Papa$"))).locator("td").nth(1).inner_text()


@pytest.mark.browser
@pytest.mark.parametrize(("ancho", "alto"), TAMANOS)
def test_cada_periodo_cambia_toda_la_pagina(pagina, ancho, alto):  # noqa: F811
    page = pagina("/15", ahora=EL_30, ancho=ancho, alto=alto)  # Lima, que reporta en los tres; Junín, el más caro, dio su último precio el 24
    fallas: list[str] = []
    page.on("pageerror", lambda e: fallas.append(str(e)))
    expect(page.locator("button[data-periodo]:visible")).to_have_text(list(NOMBRES.values()))
    expect(page.locator("button[data-periodo=mes]:visible")).to_have_attribute("aria-pressed", "true")
    vistas = set()
    for id_ in ("temporada", "semana", "hoy"):
        periodo(page, id_)
        assert cifra(PER["periodos"][id_]["alimentos"]["Papa"]["cambio"], 0 if id_ == "temporada" else 1) in papa(page), id_
        expect(page.locator(".ali-titulo")).to_contain_text(NOMBRES[id_])
        vistas.add(tuple(page.locator(x).inner_text() for x in (TARJETAS, MAPA, LISTA, FRANJA, ".ali-depto")))
        cabe(page, ancho)
    assert [len(set(parte)) for parte in zip(*vistas)] == [3] * 5, "alguna parte se quedó en otro periodo"
    assert fallas == []


@pytest.mark.browser
def test_el_periodo_queda_al_recargar_y_volver_al_mes_no_deja_nada_guardado(pagina):  # noqa: F811
    page = pagina(ahora=EL_30)
    periodo(page, "hoy")
    page.reload()
    page.locator(f"{MAPA} path[data-depto]").first.wait_for()
    expect(page.locator("button[data-periodo=hoy]:visible")).to_have_attribute("aria-pressed", "true")
    assert suya(page) == {"periodo": "hoy"}
    periodo(page, "mes")
    assert suya(page) == {} and "+31" in papa(page)


@pytest.mark.browser
def test_el_periodo_de_esta_pagina_no_cambia_el_de_como_amanecio(pagina):  # noqa: F811
    page = pagina(ahora=EL_30, sesion=True)
    periodo(page, "semana")
    page.locator(".tb-cab:visible nav a", has_text="Cómo amaneció").click()
    expect(page.locator("button[data-periodo=semana]:visible")).to_have_attribute("aria-pressed", "false")


@pytest.mark.browser
def test_con_el_teclado_el_periodo_no_pierde_el_foco(pagina):  # noqa: F811
    page = pagina(ahora=EL_30)
    page.locator("button[data-periodo=semana]:visible").focus()
    page.keyboard.press("Enter")
    expect(page.locator("button[data-periodo=semana]:visible")).to_be_focused()
    page.keyboard.press("Tab")
    page.keyboard.press("Space")
    expect(page.locator("button[data-periodo=hoy]:visible")).to_have_attribute("aria-pressed", "true")


@pytest.mark.browser
def test_la_medida_del_mapa_cambia_a_un_ano_y_a_soles_y_va_en_la_direccion(pagina):  # noqa: F811
    page = pagina(ahora=EL_30)
    medida = page.locator(f"{MAPA} select[name=medida]")
    for valor, dice, id_ in (("anual", "Papa: precio al consumidor frente a hace un año", "papa-anual"), ("soles", "Papa: cuánto cuesta en cada departamento", "papa-soles"), ("cambio", "Papa: precio al consumidor, por departamento", "papa")):
        medida.select_option(valor)
        expect(page.locator(f"{MAPA} .ali-capa")).to_have_text(dice)
        assert page.evaluate("location.hash").endswith(f"/{id_}") and page.evaluate("document.activeElement.name") == "medida"
    page.locator(f"{MAPA} select[name=vista]").select_option("arroz-en-riesgo")
    expect(page.locator(f"{MAPA} .ali-capa")).to_have_text("Arroz: qué parte del cultivo corre riesgo por el clima")
    assert medida.count() == 0, "la cosecha en riesgo tiene una sola medida"
    page.reload()
    expect(page.locator(f"{MAPA} .ali-capa")).to_have_text("Arroz: qué parte del cultivo corre riesgo por el clima")


@pytest.mark.browser
@pytest.mark.parametrize(("ancho", "alto"), [(1366, 768), (390, 844)])
def test_se_elige_se_agrega_y_se_quita_un_indicador_en_cada_seccion(pagina, ancho, alto):  # noqa: F811
    page = pagina(ahora=EL_30, ancho=ancho, alto=alto)
    page.locator("[data-personalizar=indicadores]").click()
    page.locator("[data-numero='generales:0']").select_option("g-riesgo-quinua")
    expect(page.locator(FRANJA)).to_contain_text("del cultivo de quinua")
    page.locator("[data-numero='generales:6']").select_option("g-canasta")
    page.locator("[data-numero='criticas:0']").select_option("n-ingreso")
    expect(page.locator(f"{TARJETAS} .ali-numeros li")).to_have_count(1)
    page.locator("[data-numero='columnas:0']").select_option("toneladas")
    page.locator("[data-listo]").click()
    expect(page.locator(f"{FRANJA} li")).to_have_count(7)
    expect(page.locator(f"{LISTA} thead th").nth(1)).to_contain_text("Toneladas")
    expect(page.locator(".tb-cab:visible .tb-personal")).to_contain_text("indicadores propios")
    page.reload()
    expect(page.locator(f"{FRANJA} li").first).to_contain_text("95,3")
    cabe(page, ancho)
    ventana(page)
    page.locator("[data-siempre]").click()
    expect(page.locator(f"{FRANJA} li")).to_have_count(6)
    expect(page.locator(f"{TARJETAS} .ali-numeros")).to_have_count(0)
    assert suya(page) == {}


@pytest.mark.browser
def test_se_arma_una_formula_sigue_el_periodo_y_se_borra(pagina):  # noqa: F811
    page = pagina(ahora=EL_30)
    ventana(page)
    page.locator("[data-arma=generales]").click()
    expect(page.locator("[data-campo=dato]")).to_be_focused()
    page.locator("[data-campo=alimento]").select_option("papa")
    page.locator("[data-campo=cuenta]").select_option("maximo")
    resultado = page.locator("dialog .tb-resultado")
    expect(resultado).to_contain_text("Cambio de precio en el mes de papa, el más alto, y cuál es")
    en_mes = resultado.locator("b").first.inner_text()
    page.locator("[data-agrega=generales]").click()
    page.locator("[data-listo]").click()
    tarjeta = page.locator(f"{FRANJA} li").last
    expect(tarjeta).to_contain_text(en_mes)
    periodo(page, "semana")
    expect(tarjeta).to_contain_text("en la semana de papa")
    alto = max(x["Papa"][1] for x in PER["periodos"]["semana"]["departamentos"].values() if "Papa" in x)
    expect(tarjeta).to_contain_text(cifra(alto, 1).removesuffix(",0"))
    ventana(page)
    page.locator("[data-borra]").click()
    page.locator("[data-listo]").click()
    expect(page.locator(f"{FRANJA} li")).to_have_count(6)
    assert suya(page) == {"periodo": "semana"}


@pytest.mark.browser
def test_la_condicion_y_el_lugar_de_una_formula_y_lo_que_falta(pagina):  # noqa: F811
    page = pagina(ahora=EL_30)
    ventana(page)
    page.locator("[data-arma=criticas]").click()
    resultado = page.locator("dialog .tb-resultado b").first
    expect(resultado).to_have_text(str(sum((x["mes"] or 0) >= 10 for x in json.loads((ROOT / "public/assets/tablero/alimentos/precios.json").read_text(encoding="utf-8"))["alimentos"])))
    page.locator("[data-campo=limite]").fill("200")
    expect(resultado).to_have_text("0")
    page.locator("[data-campo=limite]").fill("")
    expect(page.locator("dialog .tb-armador")).to_contain_text("Escriba el valor.")
    page.locator("[data-agrega=criticas]").click(force=True)  # apagado con aria-disabled: guarda el foco y no hace nada
    assert "formulas" not in suya(page)
    page.locator("[data-campo=limite]").fill("5")
    page.locator("dialog .tb-donde summary").click()
    page.locator("[data-donde='06']").check()
    expect(page.locator("dialog .tb-donde summary")).to_have_text("Dónde: 1 departamento")
    expect(page.locator("dialog .tb-resultado")).to_contain_text("en Cajamarca")
    page.locator("[data-agrega=criticas]").click()
    page.locator("[data-listo]").click()
    expect(page.locator(f"{TARJETAS} .ali-numeros li")).to_contain_text("en Cajamarca")


@pytest.mark.browser
def test_la_canasta_propia_se_arma_con_sus_kilos(pagina):  # noqa: F811
    page = pagina(ahora=EL_30)
    ventana(page)
    page.locator("[data-arma=generales]").click()
    page.locator("[data-campo=dato]").select_option("canasta")
    antes = page.locator("dialog .tb-resultado b").first.inner_text()
    page.locator("[data-campo='kilos:papa']").fill("12")
    expect(page.locator("dialog .tb-resultado b").first).not_to_have_text(antes)
    page.locator("[data-campo='lleva:zapallo']").check()
    expect(page.locator("dialog .tb-resultado")).to_contain_text("1 kg de zapallo")
    page.locator("[data-agrega=generales]").click()
    page.locator("[data-listo]").click()
    expect(page.locator(f"{FRANJA} li").last).to_contain_text("Mi canasta, en soles")
    [f] = suya(page)["formulas"]
    assert dict(zip(f["alimentos"], f["kilos"]))["papa"] == 12


@pytest.mark.browser
def test_otra_forma_de_contar_el_mes_cambia_las_cifras_y_se_dice_arriba(pagina):  # noqa: F811
    page = pagina(ahora=EL_30)
    ventana(page)
    page.locator("[data-metodo=comparacion]").select_option("semanas4")
    page.locator("[data-listo]").click()
    assert cifra(PER["periodos"]["semanas4"]["alimentos"]["Papa"]["cambio"]) in papa(page)
    expect(page.locator(".tb-cab:visible .tb-personal")).to_contain_text("otra forma de comparar")
    ventana(page)
    expect(page.locator("[data-deshacer]")).to_have_attribute("aria-disabled", "true")
    page.locator("[data-metodo=comparacion]").select_option("calendario")
    page.locator("[data-deshacer]").click()
    page.locator("[data-listo]").click()
    assert cifra(PER["periodos"]["semanas4"]["alimentos"]["Papa"]["cambio"]) in papa(page), "deshacer vuelve a lo que había al abrir la ventana"


@pytest.mark.browser
def test_cada_cifra_se_explica_al_pasar_el_puntero(pagina):  # noqa: F811
    page = pagina(ahora=EL_30)
    globo = page.locator("#explica")
    marcas = page.locator(f"{CAJA} [data-explica]:visible")
    assert marcas.count() > 40
    vistos = set()
    for i in range(marcas.count()):
        m = marcas.nth(i)
        clave = m.get_attribute("data-explica")
        if clave in vistos:
            continue
        vistos.add(clave)
        page.mouse.move(2, 2)
        m.scroll_into_view_if_needed()
        m.hover(force=True, position={"x": 3, "y": 3})
        expect(globo, clave).to_be_visible()
        caja = globo.bounding_box()
        assert caja["x"] >= 0 and caja["y"] >= 0 and caja["x"] + caja["width"] <= 1366 and caja["y"] + caja["height"] <= 768.5, clave
        page.keyboard.press("Escape")
        expect(globo).to_be_hidden()
    assert {x.split(":")[1].split("-")[0] for x in vistos} >= {"num", "precio", "lima", "camino", "conjunto"}


@pytest.mark.browser
def test_sin_los_archivos_nuevos_se_ve_el_ultimo_mes_y_se_dice(abre):  # noqa: F811
    page, _, _ = abre("#/publico/dengue", ids=None)
    page.route(re.compile(r"/alimentos/(periodos|generales)\.json"), lambda r: r.fulfill(status=404, body=""))
    page.goto(page.url.split("#")[0] + "#/publico/alimentos")
    page.locator(f"{MAPA} path[data-depto]").first.wait_for()
    assert "+31" in papa(page)
    expect(page.locator(".ali-generales")).to_contain_text("No llegaron los datos generales")
    expect(page.locator(f"{FRANJA} li")).to_have_count(3)
    periodo(page, "semana")
    expect(page.locator(".ali-titulo")).to_contain_text("No llegaron los precios de otros periodos")
    assert "+31" in papa(page)


@pytest.mark.browser
def test_un_dato_general_vencido_dice_atrasado(pagina):  # noqa: F811
    page = pagina(ahora=EL_30)
    assert page.locator(f"{FRANJA} .tb-atrasado").count() == 0
    page.clock.set_fixed_time(EL_30.replace(year=2027, month=6))
    page.reload()
    page.locator(f"{FRANJA} li").first.wait_for()
    assert page.locator(f"{FRANJA} .tb-atrasado").count() == 3


@pytest.mark.browser
def test_en_papel_sale_el_periodo_que_se_mira_sin_lo_personal(pagina):  # noqa: F811
    page = pagina(ahora=EL_30)
    periodo(page, "semana")
    ventana(page)
    page.locator("[data-numero='criticas:0']").select_option("n-ingreso")
    page.locator("[data-listo]").click()
    page.evaluate("dispatchEvent(new Event('beforeprint'))")
    page.emulate_media(media="print")
    expect(page.locator(f"{TARJETAS} .ali-numeros")).to_have_count(0)
    expect(page.locator(".ali-titulo")).to_contain_text("Última semana")
    assert page.locator("[data-periodos]").is_hidden()


@pytest.mark.browser
def test_la_pagina_es_solo_de_alimentos(pagina):  # noqa: F811
    """Precios de otra cosa, no. El combustible sale solo como lo que pasa en el lugar: en los íconos del mapa y en la lista del departamento."""
    page = pagina(ahora=EL_30)
    page.locator(".ali-leyenda").wait_for()
    page.evaluate("document.querySelectorAll('.ali-leyenda, .ali-leyenda + .tb-falta, .ali-que-mas').forEach((e) => e.remove())")
    texto = page.locator(CAJA).inner_text()
    ventana(page)
    texto += page.locator("dialog[open]").inner_text() + " ".join(x["que"] for x in GEN["indicadores"])
    assert not re.search(r"combustible|gasolina|\bGLP\b|di[eé]sel|medicina", texto, re.IGNORECASE)


@pytest.mark.browser
@pytest.mark.parametrize(("ancho", "alto"), [(1366, 768), (390, 844)])
@pytest.mark.parametrize("modo", MODOS)
def test_la_pagina_y_su_ventana_cumplen_wcag_segun_axe(pagina, ancho, alto, modo):  # noqa: F811
    page = pagina(ahora=EL_30, ancho=ancho, alto=alto, estilo={"modo": modo})
    page.clock.resume()  # axe espera con temporizadores
    page.evaluate((Path(importlib.util.find_spec("axe_playwright_python").origin).parent / "axe.min.js").read_text(encoding="utf-8"))
    malas = {"página": page.evaluate(AXE, WCAG)}
    page.locator("[data-personalizar=indicadores]").click()
    page.locator("[data-arma=generales]").click()
    page.locator("[data-campo=dato]").select_option("canasta")
    malas["ventana"] = page.evaluate(AXE, WCAG)
    assert malas == {"página": [], "ventana": []}


@pytest.mark.browser
@pytest.mark.parametrize("ancho", [1366, 390])
def test_imprimir_abre_la_impresion_y_no_mueve_la_vista(pagina, ancho):  # noqa: F811
    page = pagina(ahora=EL_30, ancho=ancho, alto=800)
    page.evaluate("window.veces = 0; window.print = () => { window.veces += 1; }")
    antes = page.locator(TARJETAS).all_inner_texts()
    page.get_by_role("button", name="Imprimir", exact=True).click()
    assert page.evaluate("window.veces") == 1
    assert page.locator(TARJETAS).all_inner_texts() == antes and len(antes) > 0
