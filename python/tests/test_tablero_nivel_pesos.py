"""Elegir cómo se calcula el color de un tema y cuánto pesa cada indicador: lo que solo se ve en un navegador.
La cuenta se prueba en ``tablero-nivel-pesos.test.mjs``.
"""

from __future__ import annotations

import importlib.util
import subprocess
from pathlib import Path

import pytest
from test_geo_console import _need_node
from test_tablero_pantallas import AXE, _lleno, abre, sitio  # noqa: F401
from test_tablero_personal import WCAG, _abre_ventana, _guardada, dia_real  # noqa: F401

expect = pytest.importorskip("playwright.sync_api").expect


def test_la_logica_con_node():
    archivo = Path(__file__).parent / "js" / "tablero-nivel-pesos.test.mjs"
    r = subprocess.run([_need_node(), "--test", str(archivo)], capture_output=True, text=True, timeout=120)
    assert r.returncode == 0, r.stdout[-6000:] + r.stderr[-2000:]
    assert "# fail 0" in r.stdout and "# skipped 0" in r.stdout


def _boton(page, tema: str):
    return page.locator(f".tb-tema [data-explica='tema:{tema}']")


@pytest.mark.browser
def test_el_metodo_cambia_el_boton_muestra_la_cuenta_y_sigue_al_volver(abre, dia_real):  # noqa: F811
    """Ese día «Servicios esenciales» tiene uno en rojo, tres en ámbar y dos en verde: el peor es rojo y el promedio, (2 + 1 + 1 + 1 + 0 + 0) ÷ 6 = 0,83, ámbar."""
    page, _ = abre(dia_real)
    expect(_boton(page, "servicios")).to_contain_text("Rojo")
    ventana = _abre_ventana(page)
    ventana.locator("[data-metodo='servicios']").select_option("promedio")
    expect(ventana).to_contain_text("1 en rojo no se refleja en el color de este tema")
    ventana.get_by_role("button", name="Listo").click()
    page.reload()
    expect(_boton(page, "servicios")).to_contain_text("Ámbar")
    expect(page.locator(".tb-tema", has=page.locator("[data-tema='servicios']"))).to_contain_text("1 en rojo no se refleja en el color del tema")
    _boton(page, "servicios").hover()
    globo = page.get_by_role("tooltip")
    for dice in ("Usted eligió el promedio", "(2 + 1 + 1 + 1 + 0 + 0) ÷ 6 ≈ 0,83", "1 en rojo no se refleja"):
        expect(globo).to_contain_text(dice)


@pytest.mark.browser
def test_el_peso_cero_no_borra_la_alerta_de_la_franja_y_deshacer_lo_devuelve(abre, dia_real):  # noqa: F811
    page, _ = abre(dia_real)
    franja = page.locator(".tb-cinta").first.inner_text()
    ventana = _abre_ventana(page)
    ventana.locator("[data-peso='servicios:combustible']").select_option("0")
    expect(_boton(page, "servicios")).to_contain_text("Ámbar")
    assert _guardada(page)["niveles"] == {"servicios": {"metodo": "peor", "pesos": {"combustible": 0}}}
    assert page.locator(".tb-cinta").first.inner_text() == franja, "un peso es de esta vista: el aviso no se toca"
    ventana.locator("[data-deshacer]").click()
    expect(_boton(page, "servicios")).to_contain_text("Rojo")


@pytest.mark.browser
def test_lo_que_pone_una_institucion_no_ofrece_peso(abre, dia_real):  # noqa: F811
    page, _ = abre(dia_real)
    ventana = _abre_ventana(page)
    assert ventana.locator("[data-peso='inundacion:lluvia']").count() == 0
    expect(ventana).to_contain_text("cuenta siempre: lo pone una institución")


@pytest.mark.browser
@pytest.mark.parametrize("tema", ["light", "dark"])
@pytest.mark.parametrize("ancho, alto", [(390, 844), (1366, 768)])
def test_la_ventana_cumple_wcag_y_sus_controles_se_leen(abre, tema, ancho, alto):  # noqa: F811
    page, _ = abre(_lleno(), ancho=ancho, alto=alto)
    axe = (Path(importlib.util.find_spec("axe_playwright_python").origin).parent / "axe.min.js").read_text(encoding="utf-8")
    page.clock.resume()  # axe espera con temporizadores
    page.emulate_media(color_scheme=tema)
    ventana = _abre_ventana(page)
    ventana.locator("[data-metodo='servicios']").select_option("promedio")
    page.evaluate(axe)
    assert page.evaluate(AXE, WCAG) == []
    angostos = ventana.locator("[data-peso]").evaluate_all("l => l.filter((e) => e.getBoundingClientRect().width < 90).map((e) => e.dataset.peso)")
    assert angostos == [], "un selector aplastado no deja leer cuánto pesa"
