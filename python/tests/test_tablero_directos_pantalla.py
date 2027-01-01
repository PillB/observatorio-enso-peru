"""Los totales del frente interno en «Cómo amaneció», en un mal día: caben, y nada inventado queda al lado. Las cifras son inventadas."""

from __future__ import annotations

import json
import re
import subprocess

import pytest
from test_geo_console import _need_node
from test_tablero_pantallas import DESBORDES, ROOT, _lleno, abre, expect, sitio  # noqa: F401 — son fixtures

pytestmark = pytest.mark.browser


def _base() -> list[tuple[str, str, str]]:
    """Los indicadores que la consola ofrece de entrada: (tema, clave, nombre)."""
    codigo = "import('./public/assets/js/tablero/indicadores-base.js').then((m) => console.log(JSON.stringify(m.TEMAS_INTERNOS)))"
    temas = json.loads(subprocess.run([_need_node(), "-e", codigo], cwd=ROOT, capture_output=True, text=True, check=True, timeout=30).stdout)
    return [(t["id"], clave, nombre) for t in temas for clave, nombre in t["base"]]


def _con_directos() -> dict:
    """Un mal día de verdad afuera, lo interno todavía de ejemplo y todos los indicadores de la lista con su valor de hoy y el de hace una semana."""
    docs = _lleno()
    docs["externo"]["demo"] = False
    lista = []
    for k, (tema, clave, nombre) in enumerate(_base()):
        serie = [{"corte": "2026-12-28T12:00:00Z", "valor": 100 + k, "comentario": None}, {"corte": "2027-01-04T12:00:00Z", "valor": 150 + k, "comentario": "Dos regiones" if k == 0 else None}]
        lista.append({"id": f"indicador:{clave}", "tema": tema, "nombre": nombre, "unidad": None, "sentido": "peor", **serie[-1], "serie": serie})
    docs["indicadores"] = {"schema": "tablero-indicadores/1", "generadoEn": "2027-01-04T12:00:00Z", "indicadores": lista}
    return docs


@pytest.mark.parametrize("ancho, alto", [(1366, 768), (1366, 650), (1920, 1080)])
def test_todos_caben_en_la_pantalla_en_un_mal_dia(abre, ancho, alto):  # noqa: F811
    docs = _con_directos()
    page, _ = abre(docs, ancho=ancho, alto=alto)
    vistos = page.locator("[data-directo]")
    assert vistos.count() == len(docs["indicadores"]["indicadores"]) == 8
    assert page.evaluate(DESBORDES) == []


def test_junto_a_lo_de_verdad_no_queda_ningun_ejemplo(abre):  # noqa: F811
    page, _ = abre(_con_directos())
    adentro = page.locator("[data-seccion=adentro]")
    assert not re.search("ejemplo|vencido", adentro.inner_text(), re.I)
    page.evaluate("() => { location.hash = '#/detalle/continuidad'; }")
    expect(page.locator(".tb-hoja:not([hidden])")).to_contain_text("Agencias que no abrieron")
    assert "DEMO-" not in page.locator("body").inner_text()


def test_sin_sesion_no_se_dibuja_ninguno(abre):  # noqa: F811
    page, _ = abre(_con_directos(), sesion=False)
    assert page.locator("[data-directo]").count() == 0
    assert not re.search("impactados|Hospitalizados", page.content())
