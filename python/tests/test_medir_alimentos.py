"""Desechable, no va a main: cuánto se pasa el diagrama del mapa a 1366 × 768, y con qué ancho de la columna entra."""
import json
from pathlib import Path

import pytest
from test_tablero_mapa import *  # noqa: F403
from test_tablero_mapa import MARCAS, abre, mapa  # noqa: F401

FUERA = Path(__file__).parents[2] / "docs/capturas/alimentos-estilo"
MIDE = """() => ({ alto: document.documentElement.scrollHeight, partes: [...document.querySelectorAll('.cab, .pasos, .cuenta, .lado > .zona, .publicas, .publicas li, .det, .pan, .bandeja, .lamina')].map((e) => [e.className || e.innerText, e.innerText.slice(0, 24), Math.round(e.getBoundingClientRect().top), Math.round(e.getBoundingClientRect().height)]) })"""


@pytest.mark.browser
def test_medir_el_diagrama(abre):  # noqa: F811
    mapa.pasa_marcas(json.dumps(MARCAS))
    p = abre(viewport={"width": 1366, "height": 768}, color_scheme="light")
    p.evaluate("location.hash = '#/'")
    p.wait_for_selector(".lamina")
    sale = {"asi": p.evaluate(MIDE)}
    FUERA.mkdir(parents=True, exist_ok=True)
    p.screenshot(path=FUERA / "mapa-asi.png", full_page=True)
    for ancho in ("14.5rem", "15.5rem", "16.5rem"):
        p.evaluate("(a) => { document.querySelector('.plano').style.gridTemplateColumns = `minmax(0, 1fr) ${a}`; }", ancho)
        sale[ancho] = p.evaluate(MIDE)["alto"]
    p.screenshot(path=FUERA / "mapa-ancha.png", full_page=True)
    (FUERA / "mapa.json").write_text(json.dumps(sale, ensure_ascii=False, indent=1))
