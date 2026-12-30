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
