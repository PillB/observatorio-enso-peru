"""Los desvíos del mapa de «Cómo amaneció», en un navegador: el botón, sus tipos, la lista, las marcas y las ventanas.

Las rutas de estas pruebas son inventadas y su lista lleva «demo»: ninguna puede pasar por una de verdad. Solo
``REALES`` lee la lista publicada, para comprobar que entra en la pantalla y que cada ruta abre su ventana.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

import pytest

from test_expert_review import _contrast, _rgb
from test_tablero_maqueta import ENCIMADOS, _se_salen
from test_tablero_pantallas import abre, sitio  # noqa: F401
from test_tablero_personal import dia_real  # noqa: F401

RAIZ = Path(__file__).resolve().parents[2]
REALES = json.loads((RAIZ / "public/assets/capas/desvios.json").read_text(encoding="utf-8"))
LISTA = "**/assets/capas/desvios.json"
BOTON, MAPA, DIALOGO = "[data-desvios]", "[data-aparte='mapa']", "#detalle[open]"


def _ruta(**mas) -> dict:
    return {
        "id": "a", "tipo": "desvio", "estado": "previsto", "lugar": "Puente Inventado", "codigo": "150101", "porque": "Si se inunda",
        "sentidos": [{"hacia": "Ambos sentidos", "por": ["Calle Falsa Uno", "Calle Falsa Dos"]}], "vehiculos": "Buses de ejemplo",
        "emisor": "Entidad de ejemplo", "fecha": "2027-01-03", "fuentes": ["f"], **mas,
    }


INVENTADA = {
    "demo": True, "revisado": "2027-01-03", "mapaOficial": "https://x.pe/mapa", "cobertura": {"15": "2027-01-03", "20": "2027-01-03"}, "faltan": {},
    "fuentes": {"f": {"medio": "Diario de ejemplo", "fecha": "2027-01-03", "url": "https://x.pe/nota"}},
    "rutas": [
        _ruta(), _ruta(id="b", codigo="1501", lugar="Óvalo Inventado"), _ruta(id="c", codigo="1501", tipo="contingencia", lugar="Línea Inventada"),
        _ruta(id="d", codigo="150722", tipo="alterna", lugar="Carretera Inventada", **{"pasa": ["12"], "aviso": "Corte inventado", "ojo": "Un tramo inventado se corta.", "oficial": False}),
    ],
    "cierres": [{"codigo": "200101", "lugar": "Puente Caído Inventado", "via": "Vía Falsa, km 1", "estado": "cerrado", "dice": "Sin paso.", "fecha": "2027-01-03", "fuentes": ["f"]}],
}


@pytest.fixture
def con_rutas(abre, dia_real):  # noqa: F811
    """El mapa con la capa encendida. Sin ``doc``, la lista inventada; ``REALES``, la publicada."""
    def _abre(doc=INVENTADA, depto=None, dia=None, **como):
        page, _ = abre(dia or dia_real, **como)
        page.route(LISTA, lambda r: r.fulfill(json=doc))
        page.locator(BOTON).click()
        page.wait_for_selector(".tb-tipos-ruta")
        page.wait_for_selector(".tb-vacio:has-text('Cargando')", state="detached")
        if depto:
            _acerca(page, depto)
        return page
    return _abre


def _acerca(page, depto: str) -> None:
    page.locator(f"{MAPA} path[data-depto='{depto}']").dispatch_event("click")
    page.wait_for_selector(f"{MAPA} svg:not(:has(path[data-depto]))", state="attached")


def _cierra(page) -> None:
    page.keyboard.press("Escape")
    page.wait_for_selector(DIALOGO, state="detached")


def _tipo(page, id_: str):
    return page.locator(f"[data-tiporuta='{id_}']")


@pytest.mark.browser
def test_el_boton_enciende_y_apaga_la_capa_sin_cambiar_el_color_del_mapa(abre, dia_real):  # noqa: F811
    page, _ = abre(dia_real)
    pedidos = []
    page.route(LISTA, lambda r: (pedidos.append(1), r.fulfill(json=INVENTADA)))
    colores = "l => l.map(x => x.getAttribute('class'))"
    antes = page.locator(f"{MAPA} path[data-depto]").evaluate_all(colores)
    assert page.locator(BOTON).get_attribute("aria-pressed") == "false" and page.locator(".tb-desvios").count() == 0 and pedidos == []
    page.locator(BOTON).click()
    page.wait_for_selector(".tb-desvios > g[data-depto='15']", state="attached")
    assert page.locator(BOTON).get_attribute("aria-pressed") == "true" and pedidos == [1]
    assert page.locator(f"{MAPA} path[data-depto]").evaluate_all(colores) == antes
    assert "No indican que hoy haya un cierre" in page.locator(".tb-pie-rutas").inner_text()
    page.locator(BOTON).click()
    assert page.locator(".tb-desvios, .tb-pie-rutas, .tb-tipos-ruta").count() == 0
    page.locator(BOTON).click()
    page.wait_for_selector(".tb-desvios > g", state="attached")
    assert pedidos == [1]  # la lista ya está: no se vuelve a pedir


@pytest.mark.browser
def test_los_tipos_filtran_la_lista_y_las_marcas_y_el_ultimo_no_se_apaga(con_rutas):
    page = con_rutas(depto="15")
    lugares = page.locator(".tb-rutas strong")
    assert set(lugares.all_inner_texts()) >= {"Puente Inventado", "Óvalo Inventado", "Línea Inventada", "Carretera Inventada"}
    _tipo(page, "alterna").click()
    _tipo(page, "contingencia").click()
    assert lugares.all_inner_texts() == ["Puente Inventado", "Óvalo Inventado"]
    assert page.locator(".tb-desvios > g").count() == 2
    _tipo(page, "desvio").click()
    assert _tipo(page, "desvio").get_attribute("aria-pressed") == "true" and lugares.count() == 2
    _tipo(page, "contingencia").click()
    _tipo(page, "desvio").click()
    assert lugares.all_inner_texts() == ["Línea Inventada"]


@pytest.mark.browser
def test_cada_marca_lleva_a_lo_suyo(con_rutas):
    page = con_rutas()
    page.locator(".tb-desvios > g[data-depto='15'] path").click()  # del país al departamento
    page.wait_for_selector(".tb-desvios > g[data-ruta='a']", state="attached")
    page.locator(".tb-desvios > g[data-ruta='a'] path").click()  # una sola ruta: su ventana
    assert "Puente Inventado" in page.locator(DIALOGO).inner_text()
    _cierra(page)
    page.locator(".tb-desvios > g[data-rutas='1501'] path").click()  # dos en el mismo punto: su lista
    texto = page.locator(DIALOGO).inner_text()
    assert "Óvalo Inventado" in texto and "Línea Inventada" in texto and "Puente Inventado" not in texto
    page.locator(f"{DIALOGO} [data-ruta='c']").click()  # y de la lista, a una
    assert "Qué cambia" in page.locator(DIALOGO).inner_text()
    page.locator(f"{DIALOGO} [data-rutas='15']").click()
    assert page.locator(f"{DIALOGO} [data-ruta]").count() >= 4
    _cierra(page)
    page.locator("[data-pais]").click()
    page.wait_for_selector(".tb-desvios > g[data-depto='15']", state="attached")


@pytest.mark.browser
def test_la_ventana_de_una_ruta_trae_sus_datos_y_la_advertencia_primero(con_rutas):
    page = con_rutas(depto="15")
    fila = page.locator(".tb-rutas li", has=page.locator("[data-ruta='d']"))
    assert fila.locator(".tb-ruta-corto").is_visible() and "Corte inventado" in fila.inner_text()  # sin abrir nada
    page.locator(".tb-rutas [data-ruta='d']").focus()
    page.keyboard.press("Enter")  # también sin puntero
    page.wait_for_selector(DIALOGO)
    texto = page.locator(DIALOGO).inner_text()
    assert texto.index("Un tramo inventado se corta") < texto.index("Calle Falsa Uno → Calle Falsa Dos")
    for trozo in ("Entidad de ejemplo (no oficial)", "Buses de ejemplo", "Si se inunda", "Solo si se cierra", "Aquí no se dibuja su recorrido"):
        assert trozo in texto, trozo
    enlaces = page.locator(f"{DIALOGO} a")
    assert enlaces.evaluate_all("l => l.map(a => [a.href, a.target, a.rel])") == [
        [u, "_blank", "noopener noreferrer"] for u in ("https://x.pe/nota", "https://x.pe/mapa")]
    _cierra(page)


@pytest.mark.browser
def test_donde_no_hay_desvio_se_dice_y_se_ven_los_cierres(con_rutas):
    page = con_rutas(depto="20")
    assert "No se encontró ninguna de los tipos elegidos. Última búsqueda" in page.locator(".tb-vacio").inner_text()
    page.locator("[data-cierres='20']").click()
    texto = page.locator(DIALOGO).inner_text()
    assert "Puente Caído Inventado" in texto and "Eso no prueba que no exista" in texto
    _cierra(page)
    page.locator("[data-pais]").click()
    _acerca(page, "08")
    assert "Todavía no se revisan los planes de este departamento" in page.locator(".tb-vacio").inner_text()


@pytest.mark.browser
def test_si_la_lista_no_carga_lo_dice_y_el_mapa_sigue(abre, dia_real):  # noqa: F811
    page, _ = abre(dia_real)
    page.route(LISTA, lambda r: r.fulfill(status=503, body=""))
    page.locator(BOTON).click()
    page.wait_for_selector(".tb-vacio:has-text('no cargó')")
    assert page.locator(f"{MAPA} path[data-depto]").count() == 25
    page.unroute(LISTA)
    page.route(LISTA, lambda r: r.fulfill(json=INVENTADA))
    page.locator(BOTON).click()
    page.locator(BOTON).click()
    page.wait_for_selector(".tb-desvios > g[data-depto='15']", state="attached")


@pytest.mark.browser
def test_una_lista_con_errores_no_detiene_la_pantalla_y_lo_dice(con_rutas):
    malas = [_ruta(id="m", lugar="Ruta Mal Escrita", fecha="ayer"), None]
    page = con_rutas({**INVENTADA, "rutas": [*INVENTADA["rutas"], *malas]}, "15")
    assert set(page.locator(".tb-rutas strong").all_inner_texts()) == {r["lugar"] for r in INVENTADA["rutas"]}
    dice = page.locator(".tb-mapa-l")
    assert "2 registros no se pudieron leer y no salen: Ruta Mal Escrita; ruta número 6." in dice.inner_text()
    page.unroute(LISTA)
    page.route(LISTA, lambda r: r.fulfill(status=503, body=""))
    page.clock.run_for(31 * 60_000)  # el televisor sigue encendido y la lista nueva no llega
    page.locator(BOTON).click()
    page.locator(BOTON).click()
    page.wait_for_selector(".tb-de-la-lista:has-text('No se pudo volver a leer: es la copia de')")
    assert page.locator(".tb-desvios > g").count() >= 3


@pytest.mark.browser
def test_un_numero_elegido_y_los_desvios_no_se_mezclan(con_rutas):
    page = con_rutas()
    page.locator(".tb-num[data-kpi]").first.click()
    assert page.locator(".tb-desvios").count() == 0 and page.locator(BOTON).get_attribute("aria-pressed") == "false"
    page.locator(BOTON).click()
    page.wait_for_selector(".tb-desvios > g", state="attached")
    assert page.locator(".tb-pines").count() == 0


@pytest.mark.browser
@pytest.mark.parametrize("depto", [None, "15", "20"])
@pytest.mark.parametrize("ancho, alto, letra", [(1366, 768, "browser"), (1366, 600, "browser"), (1366, 768, "browser_letras_anchas"), (1920, 1080, "browser")])
def test_con_la_lista_publicada_nada_se_sale_ni_se_encima(con_rutas, request, depto, ancho, alto, letra):
    page = con_rutas(REALES, depto, nav=request.getfixturevalue(letra), ancho=ancho, alto=alto)
    assert page.evaluate(ENCIMADOS) == [] and _se_salen(page, ancho, False) == []
    assert page.evaluate("document.documentElement.scrollHeight - innerHeight") <= 0
    lista, panel = page.locator(".tb-rutas").evaluate("e => [e.getBoundingClientRect(), e.closest('.tb-panel').getBoundingClientRect()]")
    assert lista["height"] >= 60 and lista["bottom"] <= panel["bottom"]  # se corre por dentro, pero se ve


@pytest.mark.browser
def test_en_un_telefono_todo_se_puede_tocar_y_nada_se_sale(con_rutas):
    page = con_rutas(REALES, "15", ancho=390, alto=844)
    ancho = "document.documentElement.scrollWidth <= innerWidth"
    assert page.evaluate(ancho)
    altos = page.locator(f"{BOTON}, [data-tiporuta], .tb-rutas button, .tb-mapa-l > .tb-link").evaluate_all("l => l.map(e => [e.textContent.trim().slice(0, 30), e.getBoundingClientRect().height])")
    assert [a for a in altos if a[1] < 44] == []
    page.locator(".tb-rutas [data-ruta]").first.click()
    assert page.locator("#detalle .tb-dialogo-cuerpo").evaluate("e => e.scrollWidth <= e.clientWidth")
    _cierra(page)
    page.locator(".tb-mapa-l > [data-rutas='15']").click()
    assert page.evaluate(ancho)


@pytest.mark.browser
@pytest.mark.parametrize("ancho, alto", [(390, 844), (1366, 768)])
def test_cada_ruta_y_cada_cierre_publicados_se_abren(con_rutas, ancho, alto):
    page = con_rutas(REALES, ancho=ancho, alto=alto)
    page.locator(".tb-mapa-l > [data-rutas]").click()
    for r in REALES["rutas"]:
        page.locator(f"{DIALOGO} [data-ruta='{r['id']}']").first.click()
        texto = page.locator(DIALOGO).inner_text()
        assert r["lugar"] in texto and all(p in texto for s in r["sentidos"] for p in s["por"]), r["id"]
        if "ojo" in r:
            assert r["ojo"] in texto, r["id"]
        page.locator(f"{DIALOGO} [data-rutas]").click()
        page.wait_for_selector(f"{DIALOGO} table")
        if not page.locator(f"{DIALOGO} [data-ruta='{REALES['rutas'][-1]['id']}']").count():  # volvió a su departamento: se abre otra vez la del país
            _cierra(page)
            page.locator(".tb-mapa-l > [data-rutas]").click()
    _cierra(page)
    page.locator(".tb-mapa-l > [data-cierres]").click()
    assert page.locator(f"{DIALOGO} tbody tr").count() == len(REALES["cierres"])


@pytest.mark.browser
@pytest.mark.parametrize("tema", ["light", "dark"])
def test_las_marcas_se_leen_y_no_llevan_un_color_de_nivel(con_rutas, tema):
    page = con_rutas()
    page.evaluate("t => { document.documentElement.dataset.theme = t; }", tema)
    v = page.evaluate("""() => { const c = (s, p) => getComputedStyle(document.querySelector(s))[p], raiz = getComputedStyle(document.documentElement);
      return { rombo: c('.tb-desvios path', 'fill'), cifra: c('.tb-desvios text', 'fill'), texto: c('.tb-mapa-l h3', 'color') }; }""")
    a, b, c = (_rgb("rgba(" + ",".join([*re.findall(r"[\d.]+", v[k])[:3], "1)"])) for k in ("rombo", "cifra", "texto"))
    assert _contrast(a, b) >= 4.5 and a == c, v


@pytest.mark.browser
def test_en_modo_sala_se_ve_que_una_marca_no_es_un_cierre_de_hoy(con_rutas):
    page = con_rutas(REALES, "20", ancho=1920, alto=1080)
    page.locator("[data-sala]").click()
    pie = page.locator(".tb-pie-rutas")
    assert pie.is_visible() and "No indican que hoy haya un cierre" in pie.inner_text()
    abajo, tarjeta = pie.evaluate("e => [e.getBoundingClientRect().bottom, e.closest('.tb-panel').getBoundingClientRect().bottom]")
    assert abajo <= min(tarjeta, 1080)
