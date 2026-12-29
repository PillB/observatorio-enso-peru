"""La sección «Radar» de la página de tormentas, en el navegador. El documento es el ejemplo del contrato: tormentas inventadas."""

from __future__ import annotations

import copy
import json
import re
import subprocess
from datetime import timedelta

import pytest
from test_geo_console import _need_node
from test_tablero_pantallas import EJEMPLOS, JS, sitio  # noqa: F401
from test_tablero_publico import AXE, _axe
from test_tormentas_pagina import AHORA, DOC, _corrido, abre, espera_el_pedido_siguiente  # noqa: F401

pw = pytest.importorskip("playwright.sync_api")

EJEMPLO = json.loads((JS.parents[2] / "docs" / "tablero" / "contrato" / "ejemplos" / "radar.json").read_text(encoding="utf-8"))
#: El ejemplo es del 28 de diciembre a las 15:00 de Lima; las pruebas de la página, del 4 de enero a las 7:10. La imagen de Piura queda a las 7:00.
A_HOY = timedelta(days=6, hours=16)
RADAR = _corrido(EJEMPLO, A_HOY)


@pytest.fixture
def con_radar(abre):  # noqa: F811
    """con_radar(doc) → (página, api), con el documento de radar que se pida."""
    def _con(doc=RADAR, **k):
        page, api = abre(copy.deepcopy(DOC), radar=doc, **k)
        page.locator("[data-radar=PIU] .ra-estado").wait_for()
        return page, api
    return _con


def minutos(page, cuantos: int) -> None:
    """De a uno: más de golpe, el reloj de mentira también vencería el plazo de respuesta de cada pedido."""
    for _ in range(cuantos):
        page.clock.run_for(60_000)
        page.wait_for_timeout(60)


def ciudad(page, clave: str) -> str:
    return page.locator(f"[data-radar={clave}]").inner_text()


def test_lo_que_dice_el_radar_con_node():
    r = subprocess.run([_need_node(), "--test", "--test-reporter=tap", str(JS / "tormentas-radar.test.mjs")], capture_output=True, text=True, timeout=120)
    assert r.returncode == 0 and "# fail 0" in r.stdout and "# skipped 0" in r.stdout, r.stdout[-4000:] + r.stderr[-1000:]


@pytest.mark.browser
@pytest.mark.parametrize("ancho, alto", [(1366, 768), (390, 844)])
def test_piura_y_lima_salen_arriba_con_su_hora_y_caben(con_radar, ancho, alto):
    page, _ = con_radar(ancho=ancho, alto=alto)
    pw.expect(page.locator("[data-radar=PIU] .ra-titular")).to_contain_text("lluvia fuerte entre las 07:30 y las 08:10, hasta 21 mm/h", ignore_case=True)
    pw.expect(page.locator("[data-radar=LIM] .ra-titular")).to_contain_text("podría llegar lluvia fuerte entre las 07:35 y las 08:40, eco fuerte; a más de una hora de la imagen es poco seguro", ignore_case=True)
    assert "de las 07:00, hace 10 minutos" in ciudad(page, "PIU") and "de las 06:48, hace 22 minutos" in ciudad(page, "LIM")
    assert "mm" not in ciudad(page, "LIM") and "eco" not in ciudad(page, "PIU")
    assert "Todavía no está medido" in ciudad(page, "PIU") and "Servicio Nacional de Meteorología" in page.locator(".ra-credito").inner_text()
    y = [page.locator(x).first.bounding_box()["y"] for x in ("[data-radar=PIU] .ra-svg", ".to-titular")]
    assert y == sorted(y), "el radar va antes que el satélite"
    assert page.evaluate("document.documentElement.scrollWidth") <= ancho


@pytest.mark.browser
def test_al_pasar_el_tiempo_sin_imagenes_nuevas_se_retira_y_no_dice_que_este_seco(con_radar):
    page, api = con_radar()
    page.locator("[data-radar=PIU] .ra-svg").wait_for()
    api.docs["radar"] = RADAR  # el mismo, siempre: la Mac se apagó
    page.clock.fast_forward("40:00")
    pw.expect(page.locator("[data-radar=PIU] .ra-estado")).to_contain_text("atrasada")
    assert page.locator("[data-radar=PIU] .ra-svg").count() == 1
    page.clock.fast_forward("01:30:00")
    pw.expect(page.locator("[data-radar=PIU] .ra-estado")).to_contain_text("Sin radar desde las 07:00")
    assert page.locator("[data-radar] .ra-svg").count() == 0
    assert "No quiere decir que no llueva" in ciudad(page, "PIU") and "no ve lluvia" not in ciudad(page, "PIU")


@pytest.mark.browser
def test_sin_documento_o_sin_un_radar_lo_dice_y_el_satelite_sigue(con_radar):
    page, _ = con_radar(None)
    assert "Todavía no hay predicción con radar" in ciudad(page, "PIU") and "Todavía no hay predicción con radar" in ciudad(page, "LIM")
    assert page.locator(".to-mapa svg").count() == 1
    solo = {**RADAR, "radares": RADAR["radares"][:1]}
    page, _ = con_radar(solo)
    page.locator("[data-radar=PIU] .ra-svg").wait_for()
    assert "no tiene imágenes recientes" in ciudad(page, "LIM") and page.locator("[data-radar=LIM] .ra-svg").count() == 0
    page, _ = con_radar({**RADAR, "radares": [], "ultimas": {"LIM": RADAR["ultimas"]["LIM"]}, "sinComprobar": ["LIM"]})
    assert "no tiene imágenes recientes" in ciudad(page, "PIU") and "Todavía no damos predicción con este radar" in ciudad(page, "LIM")
    assert page.locator("[data-radar] .ra-svg").count() == 0 and page.locator(".to-mapa svg").count() == 1


#: Lo que sale hoy: de Lima, solo la hora de su última imagen.
SIN_LIMA = {**RADAR, "radares": RADAR["radares"][:1], "sinComprobar": ["LIM"]}


@pytest.mark.browser
@pytest.mark.parametrize("ancho", [1366, 390])
def test_mientras_al_radar_de_lima_no_se_le_pueda_creer_su_seccion_lo_dice_y_da_el_satelite(abre, ancho):  # noqa: F811
    page, _ = abre({**copy.deepcopy(DOC), "demo": False}, radar=SIN_LIMA, ancho=ancho)
    lima = page.locator("[data-radar=LIM]")
    pw.expect(lima.locator(".ra-estado")).to_have_text("Todavía no damos predicción con este radar: marca lluvia donde el satélite no ve ninguna.")
    pw.expect(lima.locator(".ra-titular")).to_contain_text(re.compile(r"Lima, por satélite: \d+ % de probabilidad de lluvia fuerte a menos de 10 km"))
    pw.expect(lima.get_by_role("link", name="el pronóstico del SENAMHI")).to_have_attribute("href", re.compile("muy-corto-plazo/radar$"))
    assert lima.locator(".ra-svg, .ra-pasos").count() == 0 and page.locator("[data-radar=PIU] .ra-svg").count() == 1
    assert page.evaluate("document.documentElement.scrollWidth") <= ancho
    page.evaluate(_axe())
    assert page.evaluate(AXE, ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa"]) == []


@pytest.mark.browser
def test_si_el_satelite_tampoco_contesta_la_seccion_de_lima_no_dice_que_este_seco(abre):  # noqa: F811
    page, _ = abre(copy.deepcopy(DOC), radar=SIN_LIMA, falla_en={"tormentas": 503})
    lima = page.locator("[data-radar=LIM] .ra-titular")
    pw.expect(lima).to_contain_text("por satélite: no se pudo leer el pronóstico, no quiere decir que no llueva.")


@pytest.mark.browser
def test_mientras_carga_el_satelite_la_seccion_de_lima_no_dice_que_nadie_envio_un_pronostico(abre):  # noqa: F811
    doc = {**copy.deepcopy(DOC), "demo": False}
    page, _ = abre(doc, radar=SIN_LIMA)
    retenidos = []
    page.route("**/api/tablero/tormentas", retenidos.append)
    page.reload()
    lima = page.locator("[data-radar=LIM] .ra-titular")
    pw.expect(lima).to_have_text("Lima, por satélite: se está cargando el pronóstico.")
    retenidos[0].fulfill(body="null", content_type="application/json")
    pw.expect(lima).to_contain_text("el programa que los calcula no ha enviado ninguno")


@pytest.mark.browser
@pytest.mark.parametrize("rompe", [lambda d: d["radares"][0].pop("ciudad"), lambda d: d["radares"][1]["pasos"][3].update(datos="AAAA"), lambda d: d.update(radares=None)], ids=["sin ciudad", "malla corta", "sin radares"])
def test_un_documento_que_no_se_puede_dibujar_no_pisa_al_bueno_ni_para_la_pagina(con_radar, rompe):
    """Que el dato nuevo venga mal no puede dejar la hora nueva encima del pronóstico viejo, ni callar al satélite."""
    page, api = con_radar()
    page.locator("[data-radar=PIU] .ra-svg").wait_for()
    malo = copy.deepcopy(_corrido(RADAR, timedelta(minutes=5)))
    rompe(malo)
    api.docs["radar"] = malo
    espera_el_pedido_siguiente(page, api)
    pw.expect(page.locator(".ra-falla")).to_contain_text("llegó incompleto")
    assert "de las 07:00" in ciudad(page, "PIU") and page.locator("[data-radar] .ra-svg").count() == 2
    api.docs["radar"] = _corrido(RADAR, timedelta(minutes=5))
    antes = api.pedidos.count("tormentas")
    minutos(page, 20)
    pw.expect(page.locator("[data-radar=PIU] .ra-estado")).to_contain_text("de las 07:05")
    pw.expect(page.locator(".ra-falla")).to_have_text("")
    assert api.pedidos.count("tormentas") > antes


@pytest.mark.browser
@pytest.mark.parametrize("ancho", [1366, 390])
def test_con_lluvia_en_los_dos_radares_la_pagina_cumple_wcag_aa(con_radar, ancho):
    page, _ = con_radar(ancho=ancho)
    page.locator("[data-radar=LIM] .ra-svg").wait_for()
    for abre in page.locator("[data-radar] details > summary").all():
        abre.click()
    page.locator('[data-de="PIU"][data-paso="2"]').click()
    page.evaluate(_axe())
    assert page.evaluate(AXE, ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa"]) == []


@pytest.mark.browser
def test_con_mas_manchas_de_las_que_manda_el_documento_dice_cuantas_faltan(con_radar):
    doc = copy.deepcopy(RADAR)
    r = doc["radares"][0]
    r.update(manchas=[{**r["manchas"][0], "id": i + 1} for i in range(40)], manchasVistas=50)
    page, _ = con_radar(doc)
    page.locator("#ra-m-PIU > summary").click()
    pw.expect(page.locator("#ra-m-PIU > summary")).to_have_text("Las 40 más intensas de 50 manchas")
    pw.expect(page.locator("#ra-m-PIU .tb-nota")).to_have_text("En la imagen llevan flecha las 15 más intensas. Las otras 10 solo están pintadas en el mapa.")
    assert page.locator("#ra-m-PIU li").count() == 40 and page.locator("[data-radar=PIU] .to-tormenta").count() == 15
    assert page.locator("#ra-m-LIM").count() == 0, "una sola mancha ya está dicha arriba"


@pytest.mark.browser
def test_si_corrigen_la_hora_del_equipo_vuelve_a_pedir(con_radar):
    page, api = con_radar()
    page.locator("[data-radar=PIU] .ra-svg").wait_for()
    antes = api.pedidos.count("radar")
    page.clock.set_system_time(AHORA - timedelta(minutes=5))
    minutos(page, 6)
    assert antes < api.pedidos.count("radar")
    page.clock.set_system_time(AHORA - timedelta(hours=3))
    antes = api.pedidos.count("radar")
    minutos(page, 2)
    assert api.pedidos.count("radar") > antes


@pytest.mark.browser
def test_si_nunca_se_pudo_leer_no_dice_que_no_haya_prediccion(abre):  # noqa: F811
    page, api = abre(copy.deepcopy(DOC), falla_en={"radar": 503})
    pw.expect(page.locator("[data-radar=PIU] .ra-estado")).to_have_text("No se sabe: no se pudo leer el radar. No quiere decir que no llueva.")
    api.falla_en = {}
    minutos(page, 6)
    pw.expect(page.locator("[data-radar=PIU] .ra-estado")).to_have_text("Todavía no hay predicción con radar.")


@pytest.mark.browser
def test_el_boton_de_cada_hora_dice_cuanto_falta_desde_ahora(con_radar):
    """La imagen es de las 7:00 y son las 7:10; veinticinco minutos después, lo de las 7:30 ya pasó."""
    page, _ = con_radar()
    botones = page.locator("[data-de=PIU]")
    pw.expect(botones.nth(1)).to_contain_text("en 20 min")
    page.clock.fast_forward("25:00")
    pw.expect(botones.nth(1)).to_contain_text("ya pasó")
    pw.expect(botones.nth(2)).to_contain_text("en 25 min")


@pytest.mark.browser
@pytest.mark.parametrize("ancho, alto", [(1366, 768), (844, 390), (390, 844)])
def test_el_mapa_no_deja_en_blanco_lo_que_el_radar_no_ve(con_radar, ancho, alto):
    """En blanco quiere decir «sin lluvia»: la caja del mapa tiene que terminar donde termina la malla."""
    page, _ = con_radar(ancho=ancho, alto=alto)
    page.locator("[data-radar=PIU] .ra-svg").wait_for()
    for clave in ("PIU", "LIM"):
        caja, vista = page.evaluate("c => { const s = document.querySelector(`[data-radar=${c}] .ra-svg`), b = s.getBoundingClientRect(), v = s.viewBox.baseVal; return [b.width / b.height, v.width / v.height]; }", clave)
        assert caja == pytest.approx(vista, rel=0.02), clave


@pytest.mark.browser
def test_de_lo_que_esta_detras_de_un_cerro_dice_que_no_se_sabe(con_radar):
    page, _ = con_radar()
    for r in RADAR["radares"]:
        assert f"De {r['distritosSinSaber'][0]} de las {r['distritosVistos']} capitales de distrito a su alcance no se sabe" in ciudad(page, r["clave"])


@pytest.mark.browser
def test_una_falla_del_radar_se_dice_y_no_borra_lo_vigente_ni_el_satelite(con_radar):
    page, api = con_radar()
    page.locator("[data-radar=PIU] .ra-svg").wait_for()
    api.falla_en = {"radar": 503}
    espera_el_pedido_siguiente(page, api)
    pw.expect(page.locator(".ra-falla")).to_contain_text("HTTP 503")
    assert page.locator("[data-radar=PIU] .ra-svg").count() == 1 and "503" not in page.locator(".to-estado").inner_text()


@pytest.mark.browser
def test_se_cambia_de_hora_con_teclado_en_un_radar_sin_mover_el_otro(con_radar):
    page, _ = con_radar()
    boton = page.locator("[data-de=PIU][data-paso='3']")
    antes = page.locator("[data-radar=LIM] .ra-pasos").inner_html()
    boton.focus()
    page.keyboard.press("Enter")
    pw.expect(boton).to_have_attribute("aria-pressed", "true")
    assert page.evaluate("[document.activeElement.dataset.de, document.activeElement.dataset.paso]") == ["PIU", "3"]
    assert page.locator("[data-radar=PIU] .ra-pasos [aria-pressed=true]").count() == 1
    assert page.locator("[data-radar=LIM] .ra-pasos").inner_html() == antes
    assert "08:30" in boton.inner_text()


@pytest.mark.browser
def test_una_imagen_nueva_no_cierra_la_lista_que_alguien_lee(con_radar):
    page, api = con_radar()
    titulo = page.locator("#ra-d-PIU > summary")
    titulo.press("Enter")
    nuevo = _corrido(RADAR, timedelta(minutes=5))
    api.docs["radar"] = nuevo
    espera_el_pedido_siguiente(page, api)
    pw.expect(page.locator("[data-radar=PIU] .ra-estado")).to_contain_text("de las 07:05")
    pw.expect(page.locator("#ra-d-PIU")).to_have_attribute("open", "")
    assert page.evaluate("document.activeElement.parentElement.id") == "ra-d-PIU"


@pytest.mark.browser
def test_tocar_el_mapa_del_satelite_elige_ese_punto_aunque_haya_mapas_de_radar_arriba(con_radar):
    page, _ = con_radar()
    page.locator("[data-radar=PIU] .ra-svg").wait_for()
    antes = page.locator(".to-punto").inner_text()
    page.locator("[data-radar=PIU] .ra-svg").click()
    assert page.locator(".to-punto").inner_text() == antes and "Punto elegido" not in antes, "tocar el mapa del radar no elige nada en el del satélite"
    mapa = page.locator(".to-mapa svg")
    mapa.scroll_into_view_if_needed()
    caja = mapa.bounding_box()
    page.mouse.click(caja["x"] + caja["width"] / 2, caja["y"] + caja["height"] / 2)
    pw.expect(page.locator(".to-punto")).to_contain_text("Punto elegido")
