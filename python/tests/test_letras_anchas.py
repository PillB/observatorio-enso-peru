"""Con letras anchas del sistema (DejaVu Sans), el sitio sigue funcionando: RCA de la corrida 47033467026.

El sitio usa la pila de letras del sistema (``system-ui`` primero), así que cada máquina lo ve con la suya. El PR #153
pasó sus pruebas en la imagen de Playwright y la corrida diaria las repitió en el runner de Ubuntu, donde la letra del
sistema es DejaVu Sans, más ancha: en el menú agrupado del teléfono, «Asistente» quedó debajo de otro enlace, y el
boletín en mosaico ocupó dos hojas A4. La publicación se detuvo tres días (del 30 de noviembre al 3 de diciembre).

Ahora las dos corridas usan la misma imagen (scripts/ci/browser-checks.sh), y estas pruebas fijan la letra ancha en
cualquier máquina: un Chromium que solo ve DejaVu Sans (``browser_letras_anchas`` en conftest.py). Es también la letra
de muchos escritorios Linux de personas reales, no solo del runner.

Prueba de mutación (AGENT.md §3): con el app.css de 2669935 (antes del arreglo) fallan exactamente las mismas tres
comprobaciones que fallaron en la corrida: el barrido de B/boletin y B/zona («Asistente»: no se puede tocar) y el
mosaico impreso (2 hojas).
"""

from __future__ import annotations

import re

import pytest

from test_browser import _bol_page, _Pinned, bol, expect, site  # noqa: F401 — fixtures del sitio construido
from tools import barrido

pytestmark = pytest.mark.browser

MEDIR = """(familia) => {
  const c = document.createElement('canvas').getContext('2d');
  c.font = `16px ${familia}`;
  return c.measureText('Asistente · Boletín · Océano y atmósfera · ÁÉÍÓÚ ñ 0123456789').width;
}"""


def test_the_wide_font_browser_really_draws_with_dejavu(browser_letras_anchas, site):  # noqa: F811
    """Sin esto, una configuración que no se aplicara dejaría pasar todo lo demás sin probar nada."""
    ctx = browser_letras_anchas.new_context()
    pg = ctx.new_page()
    try:
        pg.goto(site[0])
        ancho = {f: pg.evaluate(MEDIR, f) for f in ("system-ui", "sans-serif", "Arial", "'DejaVu Sans'", "'DejaVu Sans Mono'")}
    finally:
        ctx.close()
    # La letra del sitio (system-ui) se dibuja con DejaVu Sans…
    assert ancho["system-ui"] == ancho["'DejaVu Sans'"] == ancho["sans-serif"], ancho
    # …y Arial, más atrás en la pila, también. En la imagen de Playwright las reglas del sistema le redondean cada letra: hasta medio
    # píxel de diferencia por letra. La familia más parecida, DejaVu Serif, se va 1,7 %…
    assert abs(ancho["Arial"] - ancho["'DejaVu Sans'"]) < 0.01 * ancho["'DejaVu Sans'"], ancho
    # …con las reglas de letra del sistema: sin ellas cada letra ocupa píxeles enteros y los altos no son los de GitHub…
    assert ancho["'DejaVu Sans'"] % 1, ancho
    # …y las letras se leen de verdad de sus archivos: otra de la misma carpeta (de ancho fijo) mide distinto.
    assert ancho["'DejaVu Sans Mono'"] != ancho["'DejaVu Sans'"], ancho


@pytest.mark.parametrize(("version", "ruta"), [("A", ""), ("A", "boletin"), ("B", "boletin"), ("B", "zona")])
def test_the_sweep_finds_nothing_with_wide_system_fonts(site, browser_letras_anchas, version, ruta):  # noqa: F811
    """El barrido de test_barrido.py, con la letra ancha: cada control se puede tocar y hace algo."""
    base, _ = site
    mapa = "localStorage.setItem('enso-vista-boletin', JSON.stringify({v: 'mapa', chosen: true, at: '2000-01-01'}));"
    pag = barrido.barrer_pagina(browser_letras_anchas, base, version, "telefono", ruta, maximo=60, extra=mapa)
    assert pag.tocados > 10
    assert not pag.fallas and not pag.red and not pag.consola and not pag.pequenos, barrido._lineas(pag)


@pytest.mark.parametrize("site_version", ["A", "B"])
@pytest.mark.parametrize("variant", ["mapa", "mosaico", "ficha"])
def test_boletin_prints_on_one_a4_page_with_wide_system_fonts(site, browser_letras_anchas, bol, variant, site_version):  # noqa: F811
    ctx, pg = _bol_page(_Pinned(browser_letras_anchas), site, bol, variant=variant, site_version=site_version)
    try:
        expect(pg.locator("#bol-sheet")).to_have_attribute("data-form", variant)
        pdf = pg.pdf(format="A4", print_background=True)
        hojas = len(re.findall(rb"/Type\s*/Page[^s]", pdf))
        assert hojas == 1, f"{site_version}/{variant}: {hojas} hojas A4 con DejaVu Sans, se esperaba una"
        assert not pg.errors, pg.errors
    finally:
        ctx.close()
