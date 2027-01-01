"""La página de dengue por distrito, en el navegador y con el ejemplo de su contrato: lo que pasa al tocar cada cosa y lo que
dice cuando falta algo. Los cálculos van en ``js/tablero-dengue.test.mjs``. No se llama ``test_tablero_dengue_…`` a propósito:
el robot que hace la lista corre esas pruebas, y no tiene navegador.
"""

from __future__ import annotations

import json
import re
import subprocess

import pytest
from test_geo_console import _need_node
from test_tablero_pantallas import AXE, CONTRATO, JS, ROOT, expect, sitio  # noqa: F401
from test_tablero_publico import CAJA, _axe, abre, revisa  # noqa: F401
from tools import build_distritos_mapa

DOC = json.loads((CONTRATO / "ejemplos" / "dengue.json").read_text(encoding="utf-8"))
PUNTOS = json.loads((ROOT / "public" / "assets" / "peru-map.json").read_text(encoding="utf-8"))["points"]
MAPAS = ROOT / "public" / "assets" / "distritos"


def test_los_calculos_con_node():
    r = subprocess.run([_need_node(), "--test", str(JS / "tablero-dengue.test.mjs")], capture_output=True, text=True, timeout=120)
    assert r.returncode == 0 and "# fail 0" in r.stdout and "# skipped 0" in r.stdout, r.stdout[-6000:] + r.stderr[-1000:]


# --- Los límites de los distritos ----------------------------------------------------------------------------------------

def _anillos(d: str) -> list[list[tuple[float, float]]]:
    """Las esquinas de un trazo «M x y l dx dy …z», sumadas como lo hace el navegador."""
    out = []
    for trozo in d.split("z")[:-1]:
        n = [float(x) for x in re.findall(r"-?[\d.]+(?:e-?\d+)?", trozo)]
        x, y = n[:2]
        anillo = [(x, y)]
        for dx, dy in zip(n[2::2], n[3::2]):
            x, y = x + dx, y + dy
            anillo.append((x, y))
        out.append(anillo)
    return out


def _dentro(punto, anillo) -> bool:
    x, y = punto
    cruces = sum((y1 > y) != (y2 > y) and x < (x2 - x1) * (y - y1) / (y2 - y1) + x1
                 for (x1, y1), (x2, y2) in zip(anillo, anillo[1:] + anillo[:1]))
    return cruces % 2 == 1


def _limites() -> dict[str, str]:
    """Los de todos los archivos juntos. Cada uno trae solo los de su departamento."""
    todos = {}
    for archivo in sorted(MAPAS.glob("*.json")):
        suyos = json.loads(archivo.read_text(encoding="utf-8"))["districts"]
        assert {c[:2] for c in suyos} == {archivo.stem}
        todos.update(suyos)
    return todos


def test_cada_distrito_del_pais_tiene_su_limite_y_su_punto_cae_dentro():
    limites = _limites()
    assert set(limites) == {c for c in PUNTOS if len(c) == 6} and len(limites) == 1891
    assert [c for c, d in limites.items() if not any(_dentro(PUNTOS[c], a) for a in _anillos(d))] == []


def test_los_limites_del_repositorio_son_los_que_escribe_el_programa():
    for depto, doc in build_distritos_mapa.build().items():
        assert json.loads((MAPAS / f"{depto}.json").read_text(encoding="utf-8")) == doc, depto


def test_un_distrito_tan_chico_que_se_borraria_al_simplificar_conserva_su_forma():
    cuadra = [-770000, -120000, -770010, -120000, -770010, -120010, -770000, -120010]
    assert len(_anillos(build_distritos_mapa.dibuja("020101", [[cuadra]], 10000))[0]) >= 3


# --- La página -------------------------------------------------------------------------------------------------------------

@pytest.fixture
def dengue(abre):  # noqa: F811
    def _dengue(resto="", dia=None, tarda=None, **opciones):
        page, api, fallas = abre("#/ingreso", ids=None, **opciones)
        for ruta, atiende in (dia or {}).items():
            page.route(ruta, atiende)
        if tarda:  # en la página, y no en ``route``: ahí la espera detendría también a la prueba
            page.evaluate("""(que) => { const pide = window.fetch, t = performance.now.bind(performance);
              window.fetch = async (u, o) => { const r = await pide(u, o), fin = t() + 1500;
                while (String(u?.url || u).includes(que) && t() < fin) await new Promise((ok) => { setTimeout(ok, 50); });
                return r; }; }""", tarda)
        page.evaluate(f"location.hash = '#/publico/dengue{resto}'")
        # «Cargando…» es también un aviso, y no dice que ya se pueda mirar.
        page.locator(f"{CAJA} h2").or_(page.locator("#publica .tb-avisos p", has_not_text="cargando")).first.wait_for()
        page.wait_for_load_state("networkidle")
        page.locator(".den-falta", has_text="Cargando el mapa").wait_for(state="detached")
        return page, fallas
    return _dengue


def codigos(page, tabla=".den-tabla:not(.den-tabla-otros)") -> list[str]:
    return page.locator(f"{tabla} tbody tr").evaluate_all("x => x.map((t) => t.dataset.cod)")


def en_pantalla(page, selector: str) -> dict:
    page.locator(selector).first.scroll_into_view_if_needed()
    return page.locator(selector).first.bounding_box()


def toca(page, selector: str) -> None:
    c = en_pantalla(page, selector)
    page.mouse.click(c["x"] + c["width"] / 2, c["y"] + c["height"] / 2)


@pytest.mark.browser
def test_si_la_lista_tarda_las_pruebas_la_esperan(dengue):
    """«Cargando «Dengue»…» también es un aviso: con el equipo lleno, una prueba miraba la página antes de que existiera."""
    page, _ = dengue(tarda="tablero/dengue/lista.json")
    assert page.locator(".den-lista").count() == 1


@pytest.mark.browser
def test_al_abrir_salen_las_quince_primeras_y_el_boton_trae_las_demas_sin_perder_el_foco(dengue):
    page, fallas = dengue()
    assert codigos(page) == [f["codigo"] for f in DOC["alto"][:15]]
    page.get_by_role("button", name="Ver los otros 35").click()
    assert codigos(page) == [f["codigo"] for f in DOC["alto"]]
    assert page.evaluate("document.activeElement.closest('tr').dataset.cod") == DOC["alto"][15]["codigo"]
    assert fallas == []


@pytest.mark.browser
def test_el_departamento_elegido_filtra_la_tabla_acerca_el_mapa_y_sigue_en_la_otra_lista(dengue):
    page, fallas = dengue()
    page.select_option("[name=depto]", "20")
    page.locator(".den-depto").wait_for()
    de = lambda k: [f["codigo"] for f in DOC[k] if f["codigo"].startswith("20")]  # noqa: E731
    assert codigos(page) == de("alto") and codigos(page, ".den-tabla-otros") == de("otros")
    assert page.locator(".den-depto .den-distrito").count() == sum(c.startswith("20") and len(c) == 6 for c in PUNTOS)
    page.get_by_role("link", name="«Puede empezar un brote»").click()
    page.locator("h2", has_text="Dónde puede empezar").wait_for()
    page.locator(".den-depto").wait_for()
    assert page.input_value("[name=depto]") == "20" and codigos(page) == de("entra")
    page.select_option("[name=depto]", "")
    page.locator(".den-pais").wait_for()
    assert fallas == []


@pytest.mark.browser
def test_en_puede_empezar_la_tabla_de_los_demas_empieza_por_el_de_mas_casos_y_el_menu_conserva_el_departamento(dengue):
    page, _ = dengue("/puede-empezar/20")
    page.locator(".den-depto").wait_for()
    alto = [f["codigo"] for f in DOC["alto"] if f["codigo"].startswith("20")]
    assert codigos(page, ".den-tabla-otros")[0] == alto[0]
    page.locator(".den-menu a", has_text="Más casos esperados").click()
    page.locator("h2", has_text="Dónde se esperan más casos").wait_for()
    page.locator(".den-depto").wait_for()
    assert page.input_value("[name=depto]") == "20" and codigos(page) == alto


@pytest.mark.browser
def test_tocar_un_circulo_lleva_a_su_fila_aunque_no_este_a_la_vista(dengue):
    page, _ = dengue()
    lejos = "160201"  # Yurimaguas: está en la lista, pasada la fila quince, y ningún otro círculo lo tapa
    assert lejos in [f["codigo"] for f in DOC["alto"][15:]] and lejos not in codigos(page)
    toca(page, f".den-circulo[data-cod='{lejos}']")
    fila = page.locator(f"tr[data-cod='{lejos}']")
    assert "den-elegido" in fila.get_attribute("class") and fila.is_visible()
    assert page.locator(".den-elegido").count() == 2
    assert page.get_by_role("button", pressed=True).count() == 1


@pytest.mark.browser
def test_con_el_teclado_se_marca_un_distrito_y_se_vuelve_a_soltar(dengue):
    """Falla si el nombre deja de ser un botón: sin ratón no habría cómo hallar el distrito en el mapa."""
    page, _ = dengue()
    for _ in range(30):
        page.keyboard.press("Tab")
        if page.evaluate("document.activeElement.matches('.den-nombre')"):
            break
    codigo = DOC["alto"][0]["codigo"]
    page.keyboard.press("Enter")
    assert page.locator(".den-elegido").evaluate_all("x => x.map((e) => e.dataset.cod)") == [codigo, codigo]
    page.keyboard.press("Space")
    assert page.locator(".den-elegido").count() == 0


@pytest.mark.browser
def test_tocar_el_departamento_o_un_punto_gris_abre_su_mapa(dengue):
    page, _ = dengue()
    caja = en_pantalla(page, ".den-pais .den-tierra[data-depto='17']")
    page.mouse.click(caja["x"] + caja["width"] * 0.7, caja["y"] + caja["height"] * 0.45)
    page.locator(".den-depto").wait_for()
    assert page.input_value("[name=depto]") == "17"
    page.select_option("[name=depto]", "")
    page.locator(".den-pais").wait_for()
    solo = next(f["codigo"] for f in DOC["otros"] if f["codigo"].startswith("21"))
    toca(page, f".den-pais .den-otro[data-cod='{solo}']")
    page.locator(".den-depto").wait_for()
    assert page.input_value("[name=depto]") == "21"
    assert page.locator(f".den-tabla-otros tr[data-cod='{solo}'].den-elegido").count() == 1


@pytest.mark.browser
def test_tocar_el_mapa_del_dengue_no_cambia_el_del_tablero(dengue):
    """Los dos mapas marcan sus departamentos con ``data-depto``: al volver, el del Tablero salía parado en el que se tocó aquí."""
    page, _ = dengue(sesion=True)
    page.locator(".den-tierra[data-depto='01']").first.dispatch_event("click")
    page.locator(".den-depto").wait_for()
    page.evaluate("location.hash = '#/'")
    titulo = page.locator(".tb-hoja[data-pantalla='1']:not([hidden]) [data-seccion='mapa'] > header")
    expect(titulo).to_contain_text("Mapa")
    expect(titulo).not_to_contain_text("Amazonas")


def mira(page, selector: str) -> str:
    c = en_pantalla(page, selector)
    page.mouse.move(c["x"] + c["width"] / 2, c["y"] + c["height"] / 2)
    return page.locator(".den-lee").inner_text()


@pytest.mark.browser
def test_al_pasar_el_puntero_se_lee_el_numero_sin_tapar_ni_mover_el_mapa(dengue):
    """Falla si lo que se lee vuelve a flotar sobre los círculos o se borra al salir de uno (WCAG 1.4.13)."""
    page, _ = dengue("/puede-empezar")
    f = DOC["entra"][0]
    en_pantalla(page, f".den-circulo[data-cod='{f['codigo']}']")
    antes = page.locator(".den-pais .den-svg").bounding_box()
    dicho = mira(page, f".den-circulo[data-cod='{f['codigo']}']")
    assert f["nombre"] in dicho and f"{f['de100']} de cada 100" in dicho
    assert page.locator(".den-mirado").get_attribute("data-cod") == f["codigo"]
    renglon = page.locator(".den-lee").bounding_box()
    assert renglon["y"] + renglon["height"] <= antes["y"] and page.locator(".den-pais .den-svg").bounding_box() == antes
    page.mouse.move(renglon["x"] + 5, renglon["y"] + 5)
    assert page.locator(".den-lee").inner_text() == dicho


@pytest.mark.browser
def test_en_puede_empezar_los_distritos_con_mas_casos_salen_en_gris_con_su_nombre(dengue):
    """Falla si el que más casos espera queda en blanco: ahí el blanco se lee como «sin dengue»."""
    page, _ = dengue("/puede-empezar")
    en_gris = set(page.locator(".den-mapas .den-otro[data-cod]").evaluate_all("x => x.map((c) => c.dataset.cod)"))
    assert {f["codigo"] for f in DOC["alto"]} <= en_gris
    primero = DOC["alto"][0]
    antes = page.locator(".den-capital .den-svg").bounding_box()  # el texto pasa de un renglón a dos y el mapa no se mueve
    assert re.match(rf"{primero['nombre']} \({primero['departamento']}\): No está en esta lista\. 7\s000 casos esperados", mira(page, f".den-otro[data-cod='{primero['codigo']}']"))
    assert page.locator(".den-capital .den-svg").bounding_box() == antes
    toca(page, f".den-otro[data-cod='{primero['codigo']}']")
    page.locator(f".den-tabla-otros tr[data-cod='{primero['codigo']}'].den-elegido").wait_for()


@pytest.mark.browser
def test_el_departamento_queda_en_la_direccion_y_sale_igual_al_recargar(dengue):
    """Con cuenta, que es cuando la consulta de cada minuto vuelve a mirar la dirección."""
    page, fallas = dengue(sesion=True)
    page.evaluate("document.querySelector('.den-lista').dataset.misma = 'si'")
    page.select_option("[name=depto]", "25")
    page.locator(".den-depto").wait_for()
    assert page.evaluate("location.hash") == "#/publico/dengue/25"
    assert page.locator(".den-menu a").evaluate_all("x => x.map((a) => a.hash.endsWith('/25'))") == [True] * 3
    for _ in range(2):
        with page.expect_response("**/api/tablero/estado"):
            page.clock.run_for(61_000)
    assert page.locator(".den-lista").get_attribute("data-misma") == "si"
    page.reload()
    page.locator(".den-depto").wait_for()
    assert page.input_value("[name=depto]") == "25" and all(c.startswith("25") for c in codigos(page))
    page.go_back()
    assert page.evaluate("location.hash") == "#/ingreso"
    assert fallas == []


@pytest.mark.browser
def test_anotar_despues_de_irse_no_devuelve_a_la_persona(dengue):
    """E26: la dirección cambia en el acto y la página, recién con el «hashchange». Lo elegido en ese hueco no manda."""
    page, _ = dengue()
    page.evaluate("""() => {
      location.hash = '#/publico/dengue/aciertos';
      const s = document.querySelector('[name=depto]');
      s.value = '20';
      s.dispatchEvent(new Event('change', { bubbles: true }));
    }""")
    page.locator("h2", has_text="En los años pasados").wait_for()
    assert page.evaluate("location.hash") == "#/publico/dengue/aciertos"


@pytest.mark.browser
def test_si_mientras_llegan_los_limites_se_elige_otra_cosa_manda_lo_ultimo(dengue):
    page, _ = dengue()
    pendientes = []
    page.route("**/distritos/21.json", pendientes.append)
    solo = next(f["codigo"] for f in DOC["otros"] if f["codigo"].startswith("21"))
    toca(page, f".den-pais .den-otro[data-cod='{solo}']")
    expect(page.locator("[name=depto]")).to_have_value("21")
    page.select_option("[name=depto]", "")
    with page.expect_response("**/distritos/21.json"):
        pendientes[0].continue_()
    page.wait_for_load_state("networkidle")
    page.evaluate("new Promise((listo) => requestAnimationFrame(() => requestAnimationFrame(listo)))")
    assert page.input_value("[name=depto]") == "" and len(codigos(page)) == 15
    assert page.locator(".den-elegido").count() == 0


@pytest.mark.browser
def test_al_cambiar_de_lista_el_foco_sigue_en_su_menu_y_lo_que_cambia_se_anuncia(dengue):
    page, _ = dengue()
    page.locator(".den-menu a", has_text="Puede empezar un brote").focus()
    page.keyboard.press("Enter")
    page.locator("h2", has_text="Dónde puede empezar").wait_for()
    expect(page.locator(".den-menu a", has_text="Puede empezar un brote")).to_be_focused()
    estado = page.locator(".den-dicho[role=status]")
    assert estado.inner_text() == ""
    page.select_option("[name=depto]", "23")
    n = sum(f["codigo"].startswith("23") for f in DOC["entra"])
    assert re.match(rf"Tacna: {n} distritos? en esta lista y \d+ más con casos\.", estado.inner_text())


@pytest.mark.browser
@pytest.mark.parametrize("cual, tecla", [("Más casos", []), ("Puede empezar", ["Control"]), ("Puede empezar", ["Alt"])])
def test_un_toque_que_no_cambia_de_parte_no_mueve_el_foco_la_proxima_vez(dengue, cual, tecla):
    """Tocar la parte en que ya se está, abrir otra en una pestaña nueva o bajarla."""
    page, _ = dengue()
    page.locator(".den-menu a", has_text=cual).click(modifiers=tecla)
    page.evaluate("location.hash = '#/ingreso'")
    page.locator("#ingreso").wait_for()
    page.evaluate("location.hash = '#/publico/dengue'")
    page.locator(".den-tabla tbody tr").first.wait_for()
    page.wait_for_load_state("networkidle")
    assert page.evaluate("document.activeElement.matches('.den-menu a')") is False


@pytest.mark.browser
def test_en_el_telefono_al_tocar_un_departamento_su_mapa_queda_a_la_vista(dengue):
    """La tabla va antes y se acorta de 15 filas a las de ese departamento. Sin el anclaje del navegador, que no todos tienen."""
    page, _ = dengue(ancho=390, alto=844)
    page.evaluate("document.documentElement.style.overflowAnchor = 'none'")
    en_pantalla(page, ".den-pais .den-tierra[data-depto='18']")
    page.locator(".den-pais .den-tierra[data-depto='18']").dispatch_event("click", {"clientX": -500, "clientY": -500})  # lejos de todo círculo
    page.locator(".den-depto").wait_for()
    mapa = page.locator(".den-lienzo").bounding_box()
    assert mapa["y"] >= 0 and mapa["y"] + mapa["height"] <= 844


@pytest.mark.browser
def test_el_mismo_circulo_se_vuelve_a_leer_despues_de_rehacer_el_mapa(dengue):
    page, _ = dengue()
    circulo = f".den-circulo[data-cod='{DOC['alto'][0]['codigo']}']"
    dicho = mira(page, circulo)
    page.select_option("[name=depto]", "15")
    page.locator(".den-depto").wait_for()
    assert page.locator(".den-lee").inner_text().startswith("Pase el puntero")
    assert mira(page, circulo) == dicho


@pytest.mark.browser
def test_el_mapa_de_lima_se_parte_y_en_el_se_ven_los_distritos_de_la_capital(dengue):
    page, _ = dengue()
    page.select_option("[name=depto]", "15")
    page.locator(".den-depto").wait_for()
    de = [f["codigo"] for f in DOC["alto"]]
    assert set(page.locator(".den-capital .den-circulo").evaluate_all("x => x.map((c) => c.dataset.cod)")) == {c for c in de if c.startswith(("1501", "0701"))}
    assert not any(c.startswith("1501") for c in page.locator(".den-depto .den-circulo").evaluate_all("x => x.map((c) => c.dataset.cod)"))


def _responde(status=200, **cambios):
    return lambda route: route.fulfill(status=status, content_type="application/json", body=json.dumps({**DOC, **cambios}))


@pytest.mark.browser
def test_una_lista_vieja_lo_dice_primero_y_un_aviso_del_programa_se_ve(dengue):
    aviso = {"codigo": "den-salto", "texto": "Un distrito multiplicó sus casos de golpe."}
    page, _ = dengue(dia={"**/dengue/lista.json": _responde(corte="2026-12-24", avisos=[aviso])})  # la página se abre el 4 de enero
    dicho = page.locator(".den-aviso").all_inner_texts()
    assert re.match(r"No use la lista para decidir hoy\. Los casos son del 24 dic, hace 11 días", dicho[0]) and dicho[1] == aviso["texto"]
    page.locator(".den-menu a", has_text="¿Cuánto acierta?").click()
    page.locator("h2", has_text="En los años pasados").wait_for()
    assert page.locator(".den-aviso").all_inner_texts() == dicho


@pytest.mark.browser
@pytest.mark.parametrize("resto", ["", "/aciertos"])
def test_una_pagina_que_quedo_abierta_avisa_cuando_la_lista_vence(dengue, resto):
    page, _ = dengue(resto, dia={"**/dengue/lista.json": _responde(corte="2027-01-03", avisos=[])})
    assert page.locator(".den-aviso").count() == 0
    page.clock.fast_forward(11 * 86_400_000)
    page.locator("[role=status] .den-aviso", has_text="Los casos son del 3 ene").wait_for()
    page.evaluate("""() => {
      window.leido = 0;
      new MutationObserver((x) => { window.leido += x.length; }).observe(document.querySelector('.den-cabeza'), { childList: true, subtree: true });
    }""")
    page.clock.run_for(2 * 3_600_000)  # se mira cada hora, y se lee en voz alta: sin cambios no se vuelve a escribir
    assert page.evaluate("window.leido") == 0


@pytest.mark.browser
@pytest.mark.parametrize("resto", ["", "/puede-empezar", "/aciertos"])
def test_cada_parte_dice_quien_la_hace_con_que_datos_y_de_cuando(dengue, resto):
    page, _ = dengue(resto)
    texto = re.sub(r"\s+", " ", page.locator(CAJA).inner_text())
    assert re.search(r"Es un pronóstico del Observatorio ENSO Perú, no un aviso oficial del MINSA\. Usa los casos que el CDC Perú había recibido hasta el \d+ \w{3}\.", texto)
    for dice in ("Licencia CC BY 4.0", "Los porcentajes son un cálculo propio", "INDECI (GEOSINPAD)", "Aquí, «brote» es llegar a 30 casos o más en cuatro semanas"):
        assert dice in texto, dice


@pytest.mark.browser
def test_en_enero_sin_una_semana_la_pagina_no_dice_cero_casos(dengue):
    page, _ = dengue(dia={"**/dengue/lista.json": _responde(pais={**DOC["pais"], "ultimas4": None, "anteriores4": None})})
    intro = page.locator(".den-intro").inner_text()
    assert "No hay un total de casos notificados" in intro and not re.search(r"\b0 casos|null|fueron 0", intro)


@pytest.mark.browser
def test_con_la_lista_al_dia_no_sale_ninguna_advertencia(dengue):
    page, _ = dengue(dia={"**/dengue/lista.json": _responde(corte="2027-01-03", avisos=[])})
    assert page.locator(".den-aviso").count() == 0


@pytest.mark.browser
@pytest.mark.parametrize("ruta, atiende, dice, filas", [
    ("**/dengue/lista.json", lambda r: r.fulfill(status=404, body=""), "tablero/dengue/lista.json: HTTP 404", 0),
    ("**/dengue/lista.json", _responde(schema="tablero-dengue/2"), "vino con otro formato (tablero-dengue/2)", 0),
    ("**/assets/peru-map.json", lambda r: r.fulfill(status=503, body=""), "No llegó el mapa (assets/peru-map.json: HTTP 503). La tabla está completa.", 15),
])
def test_lo_que_no_llega_se_dice_con_su_nombre_y_lo_demas_sigue(dengue, ruta, atiende, dice, filas):
    page, _ = dengue(dia={ruta: atiende})
    assert dice in page.locator("#publica").inner_text()
    assert len(codigos(page)) == filas


@pytest.mark.browser
def test_la_lista_no_espera_a_un_mapa_que_no_contesta(abre):  # noqa: F811
    page, _, _ = abre("#/ingreso", ids=None)
    for ruta in ("**/assets/peru-map.json", "**/assets/distritos/*.json"):
        page.route(ruta, lambda r: None)
    page.evaluate("location.hash = '#/publico/dengue'")
    page.locator(".den-mapas", has_text="Cargando el mapa… La tabla está completa.").wait_for()
    assert len(codigos(page)) == 15 and page.locator("#publica .tb-avisos").inner_text() == ""


@pytest.mark.browser
def test_sin_el_mapa_un_departamento_sin_distritos_en_la_lista_conserva_su_nombre(dengue):
    con = {f["codigo"][:2] for k in ("alto", "entra", "otros") for f in DOC[k]}
    vacio = min({f"{i:02d}" for i in range(1, 26)} - con)
    page, _ = dengue(f"/{vacio}", dia={"**/assets/peru-map.json": lambda r: r.fulfill(status=503, body="")})
    nombre = page.locator("[name=depto] option:checked").inner_text().split(" (")[0]
    assert page.input_value("[name=depto]") == vacio and f"Ningún distrito de {nombre} está en esta lista" in page.locator(".den-lista").inner_text()
@pytest.mark.browser
def test_sin_los_limites_de_un_departamento_quedan_sus_circulos_y_se_dice(dengue):
    page, _ = dengue(dia={"**/distritos/20.json": lambda r: r.fulfill(status=503, body="")})
    page.select_option("[name=depto]", "20")
    page.locator(".den-falta", has_text="No llegaron los límites de los distritos de Piura").wait_for()
    assert page.locator(".den-dicho").inner_text().endswith("No llegaron los límites de sus distritos.")
    assert page.locator(".den-depto .den-circulo").count() == sum(f["codigo"].startswith("20") for f in DOC["alto"])


@pytest.mark.browser
@pytest.mark.parametrize("resto", ["/puede-empezar", "/aciertos"])
def test_las_otras_dos_vistas_cumplen_la_vara_de_las_subpestanas(abre, resto):  # noqa: F811
    assert revisa(abre, f"dengue{resto}", ids=None) == []


@pytest.mark.browser
@pytest.mark.parametrize("resto", ["", "/puede-empezar", "/aciertos"])
def test_a_320_pixeles_nada_se_sale_de_la_pantalla(dengue, resto):
    """WCAG 1.4.10. La vara de las subpestañas mira 390."""
    page, _ = dengue(resto, ancho=320, alto=640)
    assert page.evaluate("document.documentElement.scrollWidth") == 320


@pytest.mark.browser
def test_en_el_telefono_los_nombres_van_antes_que_el_mapa(dengue):
    page, _ = dengue(ancho=390, alto=844)
    assert page.locator(".den-tabla tbody tr").first.bounding_box()["y"] < page.locator(".den-lienzo").bounding_box()["y"]


@pytest.mark.browser
@pytest.mark.parametrize("ancho", [1366, 390])
@pytest.mark.parametrize("tema", ["light", "dark"])
@pytest.mark.parametrize("resto", ["", "/aciertos"])
def test_en_claro_y_en_oscuro_el_texto_se_lee_tambien_en_la_fila_marcada(dengue, resto, tema, ancho):
    page, _ = dengue(resto, ancho=ancho)
    page.emulate_media(color_scheme=tema)
    if not resto:
        page.locator(".den-nombre").first.click()
        assert page.locator("tr.den-elegido").count() == 1
        color = "getComputedStyle(document.querySelector('tr.den-elegido %s'), %s).color"  # axe no mira lo que escribe el CSS
        assert page.evaluate(color % ("td", "'::before'")) == page.evaluate(color % (".den-nota", "null")) or ancho > 719
    page.clock.resume()
    page.evaluate(_axe())
    assert page.evaluate(AXE, ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa"]) == []
