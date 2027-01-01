"""El color provisional del Chira en Sullana, en pantalla. Las cuentas están en ``tests/js/tablero-chira.test.mjs``; aquí, lo que se lee."""

from __future__ import annotations

import copy
import re
import shutil
import subprocess
from pathlib import Path

import pytest
from test_tablero_pantallas import abre, sitio  # noqa: F401
from test_tablero_personal import dia_con_modelos, dia_real  # noqa: F401

expect = pytest.importorskip("playwright.sync_api").expect


def _con_chira(docs: dict, valor: float) -> dict:
    """El día archivado, que ya trae el informe del PECHP, con otro máximo de 24 horas en Sullana."""
    docs = copy.deepcopy(docs)
    [suyo] = [i for i in docs["externo"]["indicadores"] if i["id"] == "caudal-maximo:PECHP-SULLANA"]
    suyo["valor"] = valor
    return docs


def test_las_cuentas_con_node():
    node = shutil.which("node") or pytest.skip("sin node")
    salida = subprocess.run([node, "--test", str(Path(__file__).parent / "js/tablero-chira.test.mjs")], capture_output=True, text=True, timeout=60)
    assert salida.returncode == 0, salida.stdout[-3000:]


@pytest.mark.browser
@pytest.mark.parametrize("valor, color, ancho", [(1799, "Conteo", 1280), (1800, "Naranja", 390), (2500, "Rojo", 1280)])
def test_el_detalle_de_rios_pinta_sullana_y_dice_que_es_provisional(abre, dia_real, valor, color, ancho):  # noqa: F811
    page, _ = abre(_con_chira(dia_real, valor), ruta="#/detalle/rios", periodo=None, ancho=ancho, alto=800)
    fila = page.locator("tr[data-id='caudal-maximo:PECHP-SULLANA']")
    expect(fila.locator("td").first).to_have_text(color)
    nota = page.get_by_text(re.compile("Es un corte provisional"))
    expect(nota).to_have_count(0 if valor < 1800 else 1)
