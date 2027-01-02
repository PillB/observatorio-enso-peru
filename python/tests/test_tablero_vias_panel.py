"""El panel de vías, al lado del mapa: en el navegador, con el documento publicado el 30 de diciembre de 2026."""

import gzip
import json
from datetime import datetime, timezone

import pytest
from test_tablero_pantallas import CABECERAS, EJEMPLOS, ROOT, abre, sitio  # noqa: F401

DIA = json.loads(gzip.decompress((ROOT / "python/tests/fixtures/tablero/dia-2026-12-30.json.gz").read_bytes()))
#: La copia no guarda los campos vacíos, y el contrato los exige.
VACIOS = dict.fromkeys(("valor", "denominador", "nivel", "motivo", "anterior", "enlace"))
EXTERNO = {**DIA, "schema": EJEMPLOS["externo"]["schema"], "indicadores": [VACIOS | i for i in DIA["indicadores"]]}
AHORA = datetime(2026, 12, 30, 5, 58, tzinfo=timezone.utc)


@pytest.mark.browser
@pytest.mark.parametrize(("ancho", "alto"), [(1366, 768), (1280, 680), (390, 844)])
def test_el_panel_de_vias_muestra_todo_sin_salirse_de_lado(abre, ancho, alto, monkeypatch):  # noqa: F811
    monkeypatch.setitem(CABECERAS, "Date", "Wed, 30 Dec 2026 05:58:00 GMT")
    page, _ = abre({"interno": None, "prospectiva": None, "externo": EXTERNO}, ancho=ancho, alto=alto, ahora=AHORA)
    page.locator("[data-seccion=mapa] [data-capa=agua-gente]").first.click()
    page.locator("[data-seccion=mapa] [data-capa=transporte]").click()
    panel = page.locator("[data-seccion=mapa] .tb-mapa-l")
    panel.locator(".tb-vias-dos").wait_for()
    assert panel.locator(".tb-vias-dos b").all_inner_texts() == ["15", "124"]
    assert panel.locator(".tb-vias-l li").count() == 15 and panel.locator(".tb-vias-cuenta tfoot td").all_inner_texts() == ["15", "124"]
    # Lo que no cabe hacia abajo se desliza; hacia el lado no se corta nada: así se perdía la segunda columna.
    assert panel.locator(".tb-vias-corre").evaluate("(e) => e.scrollWidth - e.clientWidth") <= 0
    assert panel.locator(".tb-vias-corre").evaluate("(e) => e.clientHeight") >= 90
    panel.locator(".tb-vias-corre").evaluate("(e) => { e.scrollTop = e.scrollHeight; }")
    panel.locator(".tb-vias-cuenta [data-depto='20']").click()
    panel.locator("h3", has_text="Piura").wait_for()
    assert panel.locator(".tb-vias-dos b").all_inner_texts() == ["4", "40"] == panel.locator(".tb-vias-cuenta tfoot td").all_inner_texts()
    # Se tocó desde el final de la lista del país: la del departamento empieza por sus vías cerradas.
    assert panel.locator(".tb-vias-corre").evaluate("(e) => e.scrollTop") == 0


@pytest.mark.browser
def test_al_actualizarse_la_lista_de_vias_no_se_mueve(abre, monkeypatch):  # noqa: F811
    monkeypatch.setitem(CABECERAS, "Date", "Wed, 30 Dec 2026 05:58:00 GMT")
    page, api = abre({"interno": None, "prospectiva": None, "externo": EXTERNO}, ahora=AHORA)
    page.locator("[data-seccion=mapa] [data-capa=agua-gente]").first.click()
    page.locator("[data-seccion=mapa] [data-capa=transporte]").click()
    lista = page.locator(".tb-vias-corre")
    lista.evaluate("(e) => { e.scrollTop = 200; }")
    antes = len(api.pedidos)
    with page.expect_response("**/api/tablero/**"):
        page.clock.run_for(130_000)
    page.clock.run_for(1_000)
    assert len(api.pedidos) > antes and lista.evaluate("(e) => e.scrollTop") == 200


def sin_reporte_nuevo(documento: dict, generado: str) -> dict:
    """El mismo documento dos días después, leído al día, con el MTC sin publicar nada desde entonces."""
    tarde = {"estado": "atrasado", "motivo": "El último reporte es el del 29/12"}
    de_vias = ("mtc-vias", "mtc-tramos")
    assert sum(i["fuente"] in de_vias for i in documento["indicadores"]) > 50, "la copia trae el reporte del MTC"
    return {**documento, "generadoEn": generado, "indicadores": [i | tarde if i["fuente"] in de_vias else i for i in documento["indicadores"]]}


@pytest.mark.browser
@pytest.mark.parametrize(("ancho", "alto"), [(1366, 768), (390, 844)])
def test_sin_reporte_nuevo_cada_via_cerrada_sigue_en_su_lugar_y_con_su_fecha(abre, ancho, alto, monkeypatch):  # noqa: F811
    monkeypatch.setitem(CABECERAS, "Date", "Fri, 01 Jan 2027 02:00:00 GMT")
    page, _ = abre({"interno": None, "prospectiva": None, "externo": sin_reporte_nuevo(EXTERNO, "2027-01-01T01:55:00Z")}, ancho=ancho, alto=alto,
                   ahora=datetime(2027, 1, 1, 2, tzinfo=timezone.utc))
    mapa = page.locator("[data-seccion=mapa]")
    mapa.locator(".tb-cierres-m polygon").first.wait_for()
    assert "reporte del 29 dic" in mapa.locator(".tb-leyenda-i").inner_text()
    assert "Panamericana" in " ".join(mapa.locator(".tb-cierres-m title").all_text_contents())
    mapa.locator("[data-capa=agua-gente]").first.click()
    mapa.locator("[data-capa=transporte]").click()
    assert mapa.locator(".tb-vias-l li").count() == 15
    assert "Vías cerradas en el reporte del 29 dic" in mapa.locator(".tb-vias-corre h3").first.inner_text()
    assert "ninguna en el reporte del 29 dic" in " ".join(mapa.locator("path[data-depto].tb-borde title").all_text_contents())
    # Tocar la marca abre su departamento, y ahí sigue, dentro de lo que se ve.
    mapa.locator(".tb-cierres-m polygon[data-depto='20']").first.click()
    mapa.locator("h3", has_text="Piura").wait_for()
    fuera = mapa.locator(".tb-mapa-svg").evaluate("""(svg) => { const m = svg.getBoundingClientRect();
      return [...svg.querySelectorAll('.tb-cierres-m polygon')].map((p) => p.getBoundingClientRect()).filter((r) => r.width < 4 || r.left < m.left || r.right > m.right || r.top < m.top || r.bottom > m.bottom).length; }""")
    assert mapa.locator(".tb-cierres-m polygon").count() > 0 and fuera == 0
