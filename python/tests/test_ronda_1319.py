"""Lo que halló la ronda del 29 de diciembre a las 13:19, con datos publicados de ese día."""
from __future__ import annotations

import pytest

from enso import hazardparse
from test_browser import browser, expect, site  # noqa: F401 — fixtures


@pytest.mark.parametrize("cuantos, dice", [(4, "y 1 departamento más"), (5, "y 2 departamentos más")])
def test_los_departamentos_que_no_se_nombran_se_cuentan_bien(cuantos, dice):
    per = [(f"{i:02d}", 10 - i) for i in range(cuantos)]  # sintético
    titulo, _ = hazardparse._firms_text(per, {}, [], "N20")
    assert titulo.endswith(dice), titulo


@pytest.mark.browser
@pytest.mark.parametrize("ancho, alto", [(390, 844), (1280, 900)])
def test_la_costa_del_peru_se_lee_sin_letras_gigantes_ni_cortadas(site, browser, ancho, alto):  # noqa: F811
    base, _ = site
    p = browser.new_page(viewport={"width": ancho, "height": alto})
    p.goto(f"{base}#/mapa")
    expect(p.locator("#map-svg svg")).to_be_visible(timeout=20000)
    p.locator("[data-view=peru]").click()
    expect(p.locator("#map-svg svg.map-peru")).to_be_visible()
    marco, rotulos = p.evaluate("""() => { const s = document.querySelector('#map-svg svg').getBoundingClientRect();
      const dentro = (r) => r.right > s.left && r.left < s.right && r.bottom > s.top && r.top < s.bottom;
      return [[s.left, s.top, s.right, s.bottom], [...document.querySelectorAll('#map-svg .region-label, #map-svg .country-label')]
        .map((t) => [t.textContent, t.getBoundingClientRect()]).filter(([, r]) => dentro(r))
        .map(([t, r]) => [t, r.left, r.top, r.right, r.bottom])]; }""")
    assert len(rotulos) >= 3, rotulos  # Niño 3, Niño 1+2 y PERÚ
    for texto, x0, y0, x1, y1 in rotulos:
        assert 8 <= y1 - y0 <= 36, (texto, y1 - y0)
        assert x0 >= marco[0] - 1 and y0 >= marco[1] - 1 and x1 <= marco[2] + 1 and y1 <= marco[3] + 1, (texto, marco, x0, y0, x1, y1)
    p.close()


@pytest.mark.browser
def test_sin_la_publicacion_tocar_dos_veces_una_pestana_no_rompe(site, browser):  # noqa: F811
    base, _ = site
    p = browser.new_page(viewport={"width": 1280, "height": 900})
    errores = []
    p.on("pageerror", lambda e: errores.append(str(e)))
    p.route("**/data/dashboard.json*", lambda r: r.fulfill(status=503, body="no"))
    p.goto(f"{base}#/pacifico")
    p.wait_for_load_state("networkidle")
    mapa = p.locator("#nav a[data-route=mapa]")
    mapa.click()
    mapa.click()
    p.wait_for_timeout(500)
    assert errores == []
    p.close()
