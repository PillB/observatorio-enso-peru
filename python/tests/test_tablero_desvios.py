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
TRAZOS = json.loads((RAIZ / "public/assets/capas/desvios/trazos.json").read_text(encoding="utf-8"))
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
    antes = page.locator(f"{MAPA} path[data-depto]:not(.tb-senal)").evaluate_all(colores)
    assert page.locator(BOTON).get_attribute("aria-pressed") == "false" and page.locator(".tb-desvios").count() == 0 and pedidos == []
    page.locator(BOTON).click()
    page.wait_for_selector(".tb-desvios > g[data-depto='15']", state="attached")
    assert page.locator(BOTON).get_attribute("aria-pressed") == "true" and pedidos == [1]
    assert page.locator(f"{MAPA} path[data-depto]:not(.tb-senal)").evaluate_all(colores) == antes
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
    assert page.locator(".tb-desvios > g:not(.tb-cierre)").count() == 2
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
        [u, "_blank", "noopener noreferrer"] for u in ("https://x.pe/mapa", "https://x.pe/nota")]
    _cierra(page)


@pytest.mark.browser
def test_donde_no_hay_desvio_se_dice_y_se_ven_los_cierres(con_rutas):
    page = con_rutas(depto="20")
    assert "No se encontró ninguna de los tipos elegidos. Última búsqueda" in page.locator(".tb-vacio").inner_text()
    page.locator("[data-cierres='20']").click()
    texto = page.locator(DIALOGO).inner_text()
    assert "Puente Caído Inventado" in texto and "sin desvío publicado. Pregunte antes de viajar" in texto
    _cierra(page)
    page.locator("[data-pais]").click()
    _acerca(page, "08")
    assert "Sin datos de desvíos en este departamento" in page.locator(".tb-vacio").inner_text()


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
    dice = page.locator(".tb-mapa-l:has(.tb-rutas)")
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
@pytest.mark.parametrize("ancho, alto, letra", [(1366, 768, "browser"), (1366, 600, "browser"), (1366, 768, "browser_letras_anchas"), (1366, 600, "browser_letras_anchas"), (1920, 1080, "browser")])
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
    altos = page.locator(f"{BOTON}, [data-tiporuta], .tb-rutas button, .tb-mapa-l > .tb-link").evaluate_all("l => l.filter(e => e.offsetParent).map(e => [e.textContent.trim().slice(0, 30), e.getBoundingClientRect().height])")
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
    assert page.locator(f"{DIALOGO} tbody tr").count() >= len(REALES["cierres"])


@pytest.mark.browser
@pytest.mark.parametrize("tema", ["light", "dark"])
def test_las_marcas_se_leen_y_no_llevan_un_color_de_nivel(con_rutas, tema):
    page = con_rutas()
    page.evaluate("t => { document.documentElement.dataset.theme = t; }", tema)
    v = page.evaluate("""() => { const c = (s, p) => getComputedStyle(document.querySelector(s))[p], raiz = getComputedStyle(document.documentElement);
      return { rombo: c('.tb-desvios > g[data-depto] path', 'fill'), cifra: c('.tb-desvios text', 'fill'), texto: c('.tb-mapa-l h3', 'color') }; }""")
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


# --- El plano de cada desvío ---------------------------------------------------------------------------------------------

VIAS = "[data-plano] .tb-plano-caja"


def _abre_ruta(page, id_: str) -> None:
    """Desde la lista de todo el país, como la abre una persona."""
    page.locator(".tb-mapa-l > [data-rutas]").click()
    page.locator(f"{DIALOGO} [data-ruta='{id_}']").first.click()


def _zoom(page) -> int:
    return int(re.search(r"tb-zoom-(\d)", page.locator(".tb-plano-svg").get_attribute("class"))[1])


def _toca_cada_sentido(page, id_: str) -> None:
    lados = page.locator(f"{DIALOGO} [data-lado]:not([data-lado='-1'])").count()
    assert page.locator(f"{DIALOGO} .tb-l").count() == max(lados, 1), id_
    for k in range(lados if lados > 1 else 0):
        page.locator(f"[data-lado='{k}']").click()
        assert page.locator(f"[data-lado='{k}']").get_attribute("aria-pressed") == "true"
        assert [page.locator(x).count() for x in (".tb-l.tb-atras", ".tb-calles li")] == [lados - 1, 1], id_


def _acerca_y_aleja(page, id_: str) -> None:
    ancho = lambda: page.locator(".tb-plano-svg").evaluate("e => e.getBoundingClientRect().width")  # noqa: E731
    antes, medida = _zoom(page), ancho()
    page.locator("[data-acerca='1']").click()
    assert _zoom(page) == antes + 1 and ancho() > medida * 1.4, id_
    assert page.evaluate("document.activeElement.dataset.acerca") == "1", "el foco se pierde al volver a dibujar"
    page.locator("[data-acerca='-1']").click()
    assert _zoom(page) == antes


@pytest.mark.browser
@pytest.mark.parametrize("ancho, alto", [(390, 844), (1366, 768)])
def test_cada_plano_publicado_se_dibuja_y_todos_sus_botones_hacen_algo(con_rutas, ancho, alto):
    page = con_rutas(REALES, ancho=ancho, alto=alto)
    errores = []
    page.on("pageerror", lambda e: errores.append(str(e)))
    for id_ in [*TRAZOS["ciudad"], *TRAZOS["carretera"]]:
        _abre_ruta(page, id_)
        page.wait_for_selector(VIAS)
        _toca_cada_sentido(page, id_)
        _acerca_y_aleja(page, id_)
        assert page.locator("#detalle .tb-dialogo-cuerpo").evaluate("e => e.scrollWidth <= e.clientWidth"), id_
        _cierra(page)
    assert errores == []


@pytest.mark.browser
def test_el_plano_de_lima_abre_cada_desvio_desde_su_punto_y_desde_su_nombre(con_rutas):
    page = con_rutas(REALES, "15")
    ids = list(TRAZOS["ciudad"])
    for donde in ("[data-plano] .tb-plano-lista button", ".tb-plano-rutas > g"):
        for id_ in ids:
            page.locator(".tb-mapa-l > [data-planolima]").click()
            page.wait_for_selector(".tb-plano-rutas")
            assert page.locator(donde).count() == len(ids) == 19
            if donde.startswith("."):
                page.locator(f"{donde}[data-ruta='{id_}'] circle").first.dispatch_event("click")
            else:
                page.locator(f"{donde}[data-ruta='{id_}']").click()
            page.wait_for_selector(f"[data-plano='{id_}'] .tb-l")
            _cierra(page)
    page.locator(".tb-mapa-l > [data-planolima]").click()
    page.locator(".tb-plano-rutas > g[data-ruta='atu-higuereta'] circle").click()  # con el puntero de verdad
    page.wait_for_selector("[data-plano='atu-higuereta'] .tb-l")
    _cierra(page)
    page.mouse.move(2, 2)  # el puntero quedó sobre otra cosa, y su globo tapa el botón
    page.locator(".tb-mapa-l > [data-planolima]").click()
    page.locator(f"{DIALOGO} [data-rutas='15']").click()
    assert page.locator(f"{DIALOGO} table").count() == 1


@pytest.mark.browser
def test_la_carretera_del_mapa_se_toca_y_se_apaga_con_su_tipo(con_rutas):
    page = con_rutas(REALES)
    lineas = page.locator(f"{MAPA} .tb-carretera")
    page.wait_for_selector(f"{MAPA} .tb-carretera", state="attached")
    assert set(lineas.evaluate_all("l => l.map(e => e.dataset.ruta)")) == set(TRAZOS["carretera"])
    punto = page.locator(f"{MAPA} .tb-carretera[data-ruta='aqp-01'] .tb-via").evaluate("""e => { const m = e.getScreenCTM();
      for (let k = 1; k < 200; k += 1) { const p = e.getPointAtLength(e.getTotalLength() * k / 200).matrixTransform(m);
        if (document.elementFromPoint(p.x, p.y)?.closest('.tb-carretera')?.dataset.ruta === 'aqp-01') return [p.x, p.y]; } return null; }""")
    page.mouse.click(*punto)
    page.wait_for_selector("[data-plano='aqp-01'] .tb-l")
    assert "Panamericana Sur, entre Atico y Ocoña" in page.locator(DIALOGO).inner_text()
    _cierra(page)
    _tipo(page, "alterna").click()
    assert lineas.count() == 0
    _tipo(page, "alterna").click()
    assert lineas.count() == len(TRAZOS["carretera"])


@pytest.mark.browser
def test_si_el_plano_no_llega_se_dice_y_el_boton_lo_vuelve_a_pedir(con_rutas):
    page = con_rutas(REALES)
    pedidos = []
    plano = "**/capas/desvios/atu-angamos.json"
    page.route(plano, lambda r: (pedidos.append(1), r.fulfill(status=503, body="")))
    _abre_ruta(page, "atu-angamos")
    page.wait_for_selector("[data-otravez]")
    page.wait_for_timeout(300)
    assert len(pedidos) == 1 and "Av. Angamos" in page.locator(DIALOGO).inner_text()  # las calles escritas siguen ahí
    page.unroute(plano)
    page.locator("[data-otravez]").click()
    page.wait_for_selector(VIAS)


@pytest.mark.browser
@pytest.mark.parametrize("tema", ["light", "dark"])
def test_las_lineas_del_plano_se_ven_y_se_distinguen_sin_el_color(con_rutas, tema):
    page = con_rutas(REALES)
    page.evaluate("t => { document.documentElement.dataset.theme = t; }", tema)
    _abre_ruta(page, "atu-higuereta")
    page.wait_for_selector(VIAS)
    v = page.evaluate("""() => { const e = (s) => getComputedStyle(document.querySelector(s));
      return { fondo: e('.tb-plano-caja').backgroundColor, lineas: [0, 1, 2, 3].map((k) => [e(`.tb-l${k} .tb-via`).stroke, e(`.tb-l${k} .tb-via`).strokeDasharray]), rotulo: [e('.tb-rotulo').fill, e('.tb-rotulo').stroke] }; }""")
    color = lambda c: _rgb("rgba(" + ",".join([*re.findall(r"[\d.]+", c)[:3], "1)"]))  # noqa: E731
    assert [k for k, (c, _) in enumerate(v["lineas"]) if _contrast(color(c), color(v["fondo"])) < 3] == [], v
    assert _contrast(color(v["rotulo"][0]), color(v["rotulo"][1])) >= 4.5, v
    assert len({c for c, _ in v["lineas"]}) == 4 and len({r for _, r in v["lineas"]}) >= 3, v


# --- Las vías cerradas, junto a las rutas ------------------------------------------------------------------------------------


@pytest.mark.browser
def test_las_vias_cerradas_se_ven_con_las_rutas_y_se_prenden_y_apagan_solas(con_rutas):
    page = con_rutas(REALES)
    page.wait_for_selector(f"{MAPA} .tb-carretera", state="attached")
    boton, cruces, marcas = page.locator("[data-vercierres]"), page.locator(f"{MAPA} .tb-cierre"), page.locator(f"{MAPA} .tb-desvios > g[data-depto]")
    ve = lambda: (boton.get_attribute("aria-pressed"), cruces.count(), marcas.count())  # noqa: E731
    _, n, antes = ve()
    assert n >= 20 and antes >= 20
    boton.click()
    assert ve() == ("false", 0, antes)
    boton.click()
    assert ve() == ("true", n, antes)
    for t in ("desvio", "alterna"):  # y las rutas se apagan sin llevarse las cruces
        _tipo(page, t).click()
    assert (cruces.count(), page.locator(f"{MAPA} .tb-carretera").count()) == (n, 0)


@pytest.mark.browser
def test_la_cruz_con_punto_cae_ahi_y_la_que_no_lo_tiene_lleva_un_aro(con_rutas, dia_real):  # noqa: F811
    """Un cierre de Arequipa con el punto del MTC (kilómetro 780 de la Panamericana Sur) y otro sin él."""
    dia = json.loads(json.dumps(dia_real))
    suyo = next(i for i in dia["externo"]["indicadores"] if i["id"].startswith("tramo:") and i["ambito"]["codigo"][:2] == "04")
    suyo["ambito"] |= {"codigo": "040206", "nombre": "Ocoña (Arequipa)", "punto": [-16.4364, -73.1176]}
    page = con_rutas(REALES, "04", dia=dia)
    con, sin = page.locator(f"{MAPA} .tb-cierre:not(:has(.tb-aro))"), page.locator(f"{MAPA} .tb-cierre:has(.tb-aro)")
    assert (con.count(), sin.count()) == (1, page.locator(f"{MAPA} .tb-cierre").count() - 1) and sin.count() >= 1
    p = json.loads((RAIZ / "public/assets/peru-map.json").read_text(encoding="utf-8"))["lonLat"]
    donde = con.locator(".tb-toca").evaluate("e => [e.getAttribute('cx'), e.getAttribute('cy')].map(Number)")
    assert donde == pytest.approx([(-73.1176 - p["lon0"]) * p["cos"] * p["k"], (p["lat1"] + 16.4364) * p["k"]], abs=0.01)
    assert "con aro, lugar aproximado" in page.locator(".tb-pie-rutas").inner_text()
    con.locator(".tb-aspa").click()
    filas = page.locator(f"{DIALOGO} tbody tr", has_text="Ocoña").all_inner_texts()
    assert sorted("Sin punto exacto" in f for f in filas) == [False, True], "ese distrito tiene los dos: uno con punto y otro sin él"


@pytest.mark.browser
def test_de_la_cruz_a_su_cierre_y_de_ahi_a_la_ruta_que_lo_rodea(con_rutas):
    page = con_rutas(REALES, "04")
    page.locator(f"{MAPA} .tb-cierre[data-cierres='040303'] .tb-aspa").click()
    texto = page.locator(DIALOGO).inner_text()
    assert "Vías cerradas y por dónde ir: Arequipa" in texto and "Ruta alterna: Lima → Ica" in texto
    page.locator(f"{DIALOGO} [data-ruta='aqp-01']").click()
    page.wait_for_selector("[data-plano='aqp-01'] .tb-l")


@pytest.mark.browser
def test_la_ruta_cortada_lo_dice_en_la_ventana_y_en_su_plano(con_rutas):
    page = con_rutas(REALES)
    _abre_ruta(page, "pun-02")
    page.wait_for_selector("[data-plano='pun-02'] .tb-cierre")
    assert "Esta ruta también tiene un cierre" in page.locator(DIALOGO).inner_text()
    lejos = page.locator("[data-plano='pun-02']").evaluate("""e => { const v = e.querySelector('.tb-via'), c = e.querySelector('.tb-aspa').getBoundingClientRect(), m = v.getScreenCTM();
      let d = Infinity; for (let k = 0; k <= 800; k += 1) { const p = v.getPointAtLength(v.getTotalLength() * k / 800).matrixTransform(m); d = Math.min(d, Math.hypot(p.x - c.x - c.width / 2, p.y - c.y - c.height / 2)); } return d; }""")
    assert lejos < 30, "la cruz va en el centro del distrito, junto a la línea"


@pytest.mark.browser
def test_si_el_recorrido_llega_con_la_ventana_abierta_el_cierre_sale_solo(abre, dia_real):  # noqa: F811
    """Con una conexión lenta la ventana se abre antes que las líneas: lo dice, y al llegar pone el cierre sin volver a abrirla."""
    page, _ = abre(dia_real)
    frenado = []
    page.route(LISTA, lambda r: r.fulfill(json=REALES))
    page.route("**/capas/desvios/trazos.json", lambda r: frenado.append(r))
    page.locator(BOTON).click()
    page.wait_for_selector(".tb-tipos-ruta")
    page.wait_for_selector(".tb-vacio:has-text('Cargando')", state="detached")
    _abre_ruta(page, "pun-02")
    aviso = page.locator(f"{DIALOGO} [data-cortes='pun-02']")
    assert "El recorrido de esta ruta no ha cargado" in aviso.inner_text() and len(frenado) == 1
    frenado[0].fulfill(json=TRAZOS)
    page.wait_for_selector("[data-plano='pun-02'] .tb-cierre")
    assert "Esta ruta también tiene un cierre" in aviso.inner_text() and "no ha cargado" not in aviso.inner_text()
