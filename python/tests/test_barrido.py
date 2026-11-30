"""El barrido con navegador (tools.barrido) encuentra los controles rotos y no inventa fallas en los que andan.

Se prueba contra el sitio construido (``--site-dir``), con controles rotos puestos a propósito: uno que lanza un error,
uno que no hace nada, uno tapado por otro elemento y uno de 16 px en el teléfono. Sin ellos, la misma página no tiene
fallas: así se ve que el barrido no da falsos positivos con lo que el sitio hace a propósito (el tutorial que se pone
encima, las secciones plegadas de la versión B, la trampa para robots del formulario, las formas del mapa).
"""

from __future__ import annotations

import pytest

from test_browser import site  # noqa: F401 — el servidor del sitio construido
from tools import barrido

pytestmark = pytest.mark.browser

ROTOS = """
addEventListener('DOMContentLoaded', () => {
  const m = document.querySelector('main');
  const box = document.createElement('div');
  box.id = 'rotos';
  box.innerHTML = '<button type="button" id="b-error">Romper</button> <button type="button" id="b-nada">Nada</button>'
    + '<div style="position:relative;height:50px"><button type="button" id="b-tapado">Tapado</button>'
    + '<div style="position:absolute;inset:0;z-index:5;background:#fff"></div></div>'
    + '<button type="button" id="b-chico" style="min-height:0;width:16px;height:16px;padding:0">x</button>';
  document.body.prepend(box);
  document.getElementById('b-error').addEventListener('click', () => { throw new Error('roto a propósito'); });
  document.getElementById('b-chico').addEventListener('click', (e) => e.target.textContent = 'y');
});
"""


def _fallas(pag):
    return {f["text"]: f["falla"] for f in pag.fallas}


@pytest.mark.parametrize("pantalla", ["escritorio", "telefono"])
def test_the_sweep_reports_each_broken_control(site, browser, pantalla):  # noqa: F811
    base, _ = site
    pag = barrido.barrer_pagina(browser, base, "A", pantalla, "", maximo=12, extra=ROTOS)
    f = _fallas(pag)
    assert f.get("Romper", "").startswith("error de JavaScript") and "roto a propósito" in f["Romper"], f
    assert f.get("Nada") == "no hace nada", f
    assert f.get("Tapado", "").startswith("no se puede tocar: DIV"), f
    chico = [x for x in pag.pequenos if "«x»" in x or "«y»" in x]
    assert bool(chico) == (pantalla == "telefono"), pag.pequenos
    assert barrido._informe([pag]) == 1


@pytest.mark.parametrize(("version", "ruta"), [("A", ""), ("A", "boletin"), ("B", "boletin"), ("B", "zona")])
def test_the_sweep_finds_nothing_on_pages_that_work(site, browser, version, ruta):  # noqa: F811
    base, _ = site
    # El boletín, en la forma con el mapa (la versión de una primera visita sale al azar): sus formas son pequeñas.
    mapa = "localStorage.setItem('enso-vista-boletin', JSON.stringify({v: 'mapa', chosen: true, at: '2000-01-01'}));"
    pag = barrido.barrer_pagina(browser, base, version, "telefono", ruta, maximo=60, extra=mapa)
    if ruta == "boletin":
        assert pag.controles > 60, "con el mapa, el boletín tiene más de 60 controles (las formas de los departamentos)"
    assert pag.tocados > 10
    assert not pag.fallas and not pag.red and not pag.consola and not pag.pequenos, barrido._lineas(pag)


def test_the_sweep_says_it_could_not_check_when_the_site_is_down(capsys):
    assert barrido.main(["--base", "http://127.0.0.1:9/", "--rutas", "", "--versiones", "A", "--pantallas", "escritorio"]) == 2
    assert "no se pudo hacer el barrido" in capsys.readouterr().err


def test_the_sweep_never_reports_measurement_or_sends_it():
    """Los avisos de medición se cortan (no ensucian los experimentos) y no cuentan como peticiones fallidas."""
    assert barrido.MEDICION.search("https://enso-peru.pages.dev/api/ab/e")
    assert barrido.MEDICION.search("https://enso-peru.pages.dev/api/uso/e")
    assert not barrido.MEDICION.search("https://enso-peru.pages.dev/api/ab/stats")
    assert "enso-medicion-no" in barrido.INIT


LENTO = """
addEventListener('DOMContentLoaded', () => {
  const b = document.createElement('button');
  b.type = 'button'; b.id = 'b-lento'; b.textContent = 'Lento';
  b.addEventListener('click', () => setTimeout(() => { b.textContent = 'Listo'; }, 800));
  document.body.prepend(b);
});
"""


def test_a_slow_control_is_confirmed_before_it_is_called_dead(site, browser):  # noqa: F811
    """Un control que responde en 800 ms (un sitio lento, una red lenta) parece muerto a los 350 ms: el barrido lo
    vuelve a probar en una página recién abierta, con más tiempo, antes de informarlo."""
    base, _ = site
    pag = barrido.barrer_pagina(browser, base, "A", "escritorio", "", maximo=6, extra=LENTO)
    assert "Lento" not in _fallas(pag), pag.fallas
    assert pag.tocados >= 1
