"""Las páginas públicas por tema: la lista de fuentes es de fuentes que existen y ninguna la llena una persona; en el navegador."""

import json
import re

import pytest
from enso.tablero import ext_publico, externo
from test_tablero_pantallas import AHORA, CABECERAS, ROOT, documentos_publicos, sitio  # noqa: F401

LISTA = ROOT / "functions" / "_lib" / "tablero-publico.js"


def _lista(nombre: str) -> set[str]:
    return set(re.findall(r"'(\w[\w-]*)'", LISTA.read_text(encoding="utf-8").split(f"const {nombre} = new Set([")[1].split("])")[0]))


def _fuentes() -> set[str]:
    return _lista("FUENTES")


def test_la_lista_publica_solo_nombra_fuentes_que_existen_y_ninguna_manual():
    clases = {f.id: f.clase for f, _ in externo.LECTORES}
    assert len(_fuentes()) == 15 and {f: clases.get(f) for f in _fuentes() if clases.get(f) in (None, "manual")} == {}


def test_el_robot_y_el_tablero_tienen_la_misma_lista_y_los_mismos_campos():
    """Si difieren, el tablero rechaza el documento y las páginas se quedan con el anterior."""
    suyas = ext_publico.FUENTES, ext_publico._FICHA, ext_publico._INDICADOR
    assert [set(x) for x in suyas] == [_lista(n) for n in ("FUENTES", "FICHA", "INDICADOR")]


def test_la_parte_publica_no_lleva_lo_interno_lo_manual_ni_un_campo_de_mas():
    doc = _doc()
    ficha, dato = doc["fuentes"][0], doc["indicadores"][0]
    doc["fuentes"] += [{**ficha, "id": "banco-interno"}, {**ficha, "id": "mtc-vias", "clase": "manual"}, {**ficha, "id": "senamhi-avisos"}]
    doc["indicadores"] += [{**dato, "fuente": f, "nombre": "SECRETO"} for f in ("banco-interno", "mtc-vias", "senamhi-avisos", "sin-ficha")]
    doc["registros"], ficha["usuario"], dato["nota"] = "SECRETO", "SECRETO", "SECRETO"
    parte = ext_publico.parte(doc)
    assert [f["id"] for f in parte["fuentes"]] == ["sunass-cortes", "sunass-detalle", "contraloria-faltantes"]
    assert len(parte["indicadores"]) == 3 and "SECRETO" not in json.dumps(parte)
    assert set(parte) == _lista("DOCUMENTO") and parte["generadoEn"] == doc["generadoEn"]


def _nota() -> dict:
    lugar = {"nivel": "departamento", "codigo": "20", "nombre": "Piura"}
    return {"id": "medicina-falta:1", "dimension": "salud", "nombre": "Hospital sin sueros", "valor": None, "unidad": "nota", "denominador": None, "ambito": lugar, "nivel": None,
            "fuente": "contraloria-faltantes", "datosHasta": "2027-01-03T10:00:00Z", "estado": "vigente", "motivo": None, "anterior": None, "enlace": "https://www.gob.pe/nota-1"}


def _doc() -> dict:
    corte = {"id": "corte-imprevisto:1", "dimension": "agua", "nombre": "Tipo: imprevista. Servicio: agua potable. Motivo: rotura de tubería. SEDAPAL, Ate. "
             "Reposición prevista: 05/01 22:00", "valor": 900, "unidad": "conexiones", "denominador": None, "ambito": {"nivel": "distrito", "codigo": "150103", "nombre": "Ate (Lima)"},
             "nivel": {"rango": None, "texto": "20 horas seguidas", "escala": "equipo", "original": "rojo"}, "fuente": "sunass-detalle", "datosHasta": "2027-01-04T10:00:00Z",
             "estado": "vigente", "motivo": None, "anterior": None, "enlace": None}
    cuenta = {**corte, "id": "agua-cortes:PE", "nombre": "Cortes de agua en curso", "valor": 1, "unidad": "cortes", "nivel": None, "fuente": "sunass-cortes",
              "ambito": {"nivel": "nacional", "codigo": "PE", "nombre": "Perú"}}
    fuentes = [{"id": f, "institucion": "SUNASS", "producto": "Cortes", "url": "https://x.pe/", "licencia": "l", "clase": "reporte", "estado": "ok", "leidoEn": "2027-01-04T12:00:00Z",
                "datosHasta": "2027-01-04T12:00:00Z", "maxAtrasoHoras": 48, "censo": None, "detalle": None} for f in ("sunass-cortes", "sunass-detalle", "contraloria-faltantes")]
    return {"schema": "tablero-externo/1", "demo": False, "generadoEn": "2027-01-04T12:00:00Z", "corte": "2027-01-04T12:00:00Z", "fuentes": fuentes, "indicadores": [cuenta, corte, _nota()]}


@pytest.mark.browser
def test_la_pestana_del_mapa_queda_en_la_direccion_y_una_falla_no_borra_lo_que_se_mira_y_la_nota_lleva_su_enlace(browser, sitio):  # noqa: F811
    ctx = browser.new_context(viewport={"width": 390, "height": 844}, locale="es-PE")
    page, falla = ctx.new_page(), []
    page.clock.install(time=AHORA)
    page.route("**/api/tablero/**", lambda r: r.fulfill(status=503, body="") if falla else
               r.fulfill(headers=CABECERAS, body=json.dumps(_doc() if r.request.url.endswith("/publico") else {})))
    page.route("**/tablero/*/*.json", documentos_publicos)
    page.goto(f"{sitio}/tablero/#/publico/agua")
    page.locator("[data-agua=mapa]").click()
    page.locator(".tb-pais").wait_for()
    assert page.evaluate("location.hash") == "#/publico/agua/mapa" and page.evaluate("document.activeElement.dataset.agua") == "mapa"
    page.reload()
    page.locator(".tb-pais").wait_for()
    falla.append(1)
    with page.expect_response("**/api/tablero/publico"):
        page.clock.run_for(301_000)
    page.get_by_text("No llegó la última actualización").wait_for()
    assert page.locator(".tb-pais").count() == 1
    falla.clear()
    page.goto(f"{sitio}/tablero/#/publico/medicinas")
    fila = page.locator("tr", has_text="Hospital sin sueros")
    assert fila.get_by_role("link").get_attribute("href") == "https://www.gob.pe/nota-1"
    enfocado = "() => [document.activeElement.tagName, document.activeElement.href, document.activeElement.isConnected]"
    fila.get_by_role("link").focus()
    page.evaluate("() => { window.mismo = document.activeElement; }")
    with page.expect_response("**/api/tablero/publico"):
        page.clock.run_for(301_000)
    assert page.evaluate("() => document.activeElement === window.mismo"), "si nada cambió, no se dibuja otra vez"
    falla.append(1)
    with page.expect_response("**/api/tablero/publico"):
        page.clock.run_for(301_000)
    page.get_by_text("No llegó la última actualización").wait_for()
    assert page.evaluate(enfocado) == ["A", "https://www.gob.pe/nota-1", True] and not page.evaluate("() => window.mismo.isConnected")
    ctx.close()
