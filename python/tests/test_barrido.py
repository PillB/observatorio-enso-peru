"""El barrido con navegador (tools.barrido) encuentra los controles rotos y no inventa fallas en los que andan.

Se prueba contra el sitio construido (``--site-dir``), con controles rotos puestos a propósito: uno que lanza un error,
uno que no hace nada, uno tapado por otro elemento y uno de 16 px en el teléfono. Sin ellos, la misma página no tiene
fallas: así se ve que el barrido no da falsos positivos con lo que el sitio hace a propósito (el tutorial que se pone
encima, las secciones plegadas de la versión B, la trampa para robots del formulario, las formas del mapa).
"""

from __future__ import annotations

import functools
import http.server
import threading
import time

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


#: Deja a la vista solo el enlace al Tablero, y en el Tablero agrega (o no) una petición que falla.
SOLO_TABLERO = """addEventListener('DOMContentLoaded', () => {
  const st = document.createElement('style'); st.textContent = 'a:not(#tablero-link), button, select, input, summary { display: none !important }';
  if (!location.pathname.includes('/tablero/')) document.head.append(st); else if (%s) fetch('/api/tablero/estado');
});"""


@pytest.fixture
def lento(site):  # noqa: F811
    """El mismo sitio, con el programa del Tablero tardando dos segundos en llegar: como en una red mala o un equipo cargado."""

    class Lento(http.server.SimpleHTTPRequestHandler):
        def do_GET(self):
            time.sleep(2 if self.path.endswith("/js/tablero/app.js") else 0)
            super().do_GET()

        def log_message(self, *a, **k):
            pass

    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Lento, directory=str(site[1])))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{srv.server_address[1]}/"
    srv.shutdown()


def test_the_sweep_waits_for_a_slow_page_before_leaving_it(lento, browser):
    """Irse a los 0,65 s dejaba sin ver lo que falla en la página a la que llevó el enlace, y la prueba de abajo fallaba a ratos."""
    pag = barrido.barrer_pagina(browser, lento, "A", "escritorio", "", maximo=4, extra=SOLO_TABLERO % "true")
    assert len(pag.red) == 1 and pag.red[0].endswith("/api/tablero/estado"), barrido._lineas(pag)


def test_the_sweep_follows_the_dashboard_link_and_only_forgives_its_session_question(site, browser):  # noqa: F811
    """Sin cuenta, «¿hay sesión?» responde 401 y no es una falla; cualquier otra petición rota de esa página sí lo es."""
    base, _ = site
    limpia, rota = (barrido.barrer_pagina(browser, base, "A", "escritorio", "", maximo=4, extra=SOLO_TABLERO % x) for x in ("false", "true"))
    assert limpia.tocados and (limpia.fallas, limpia.red, limpia.consola) == ([], [], []), barrido._lineas(limpia)
    assert len(rota.red) == 1 and rota.red[0].endswith("/api/tablero/estado") and len(rota.consola) == 1, barrido._lineas(rota)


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


RECUERDA = """
addEventListener('DOMContentLoaded', () => {
  const box = document.createElement('div');
  box.innerHTML = '<button type="button" id="b-recordar">Recordar</button> <button type="button" id="b-bajar">Bajar</button>'
    + (localStorage.getItem('barrido-prueba') ? '' : ' <button type="button" id="b-nada">Nada</button>');
  document.body.prepend(box);
  document.getElementById('b-recordar').addEventListener('click', () => {
    localStorage.setItem('barrido-prueba', '1'); location.hash = '#/costero';
  });
  document.getElementById('b-bajar').addEventListener('click', () => scrollTo(0, document.body.scrollHeight));
});
"""


def test_what_a_tap_leaves_behind_does_not_hide_the_next_control(site, browser):  # noqa: F811
    """Un toque que guarda algo en el navegador (como la vista elegida en la Memoria) y otro que baja por la página no
    hacen que el barrido pierda los controles siguientes: «Nada» se sigue probando (y se informa) aunque, sin reponer el
    localStorage, ya no se pintaría, y aunque quede arriba, fuera de la pantalla."""
    base, _ = site
    pag = barrido.barrer_pagina(browser, base, "A", "escritorio", "", maximo=6, extra=RECUERDA)
    assert _fallas(pag).get("Nada") == "no hace nada", pag.fallas


ENCIMA = """
addEventListener('DOMContentLoaded', () => {
  const box = document.createElement('div');
  box.style.position = 'relative';
  box.innerHTML = '<details><summary>Menú</summary><div style="position:absolute;top:0;left:0;width:300px;height:120px;'
    + 'background:#fff;z-index:9">opciones</div></details><button type="button" id="b-debajo">Debajo</button>';
  document.body.prepend(box);
  document.getElementById('b-debajo').addEventListener('click', (e) => { e.target.textContent = 'Tocado'; });
});
"""


def test_a_menu_opened_by_a_tap_does_not_cover_the_next_control(site, browser):  # noqa: F811
    """Un plegable que se abre encima de lo que sigue (como «Más» del Boletín) se vuelve a cerrar después de tocarlo: si
    no, el control de abajo quedaba tapado y el barrido lo informaba como «no se puede tocar» (en CI, con otras letras)."""
    base, _ = site
    pag = barrido.barrer_pagina(browser, base, "A", "escritorio", "", maximo=4, extra=ENCIMA)
    assert pag.tocados >= 2
    assert "Debajo" not in _fallas(pag), pag.fallas


FORMAS = """
addEventListener('DOMContentLoaded', () => {
  const box = document.createElement('div');
  box.innerHTML = '<svg width="200" height="200" viewBox="0 0 200 200">'
    + '<path id="f-ele" role="button" tabindex="0" aria-label="Ele" d="M0 0H200V40H40V200H0Z" fill="#888"></path>'
    + '<rect x="60" y="60" width="140" height="140" fill="#ccc"></rect></svg>';
  document.body.prepend(box);
  document.getElementById('f-ele').addEventListener('click', (e) => e.target.setAttribute('fill', '#c00'));
});
"""


def test_a_map_shape_whose_box_centre_is_on_its_neighbour_is_still_tapped(site, browser):  # noqa: F811
    """Una forma en «L» (como un departamento) tiene el centro de su caja sobre la forma vecina: el barrido en vivo
    informaba 22 departamentos del mapa de Noticias como «no se puede tocar». Se toca la forma misma."""
    base, _ = site
    pag = barrido.barrer_pagina(browser, base, "A", "escritorio", "", maximo=3, extra=FORMAS)
    assert pag.tocados >= 1
    assert "Ele" not in _fallas(pag), pag.fallas


IMPRIMIR = """
addEventListener('DOMContentLoaded', () => {
  const b = document.createElement('button');
  b.type = 'button'; b.textContent = 'Imprimir esto';
  b.addEventListener('click', () => window.print());
  document.body.prepend(b);
});
"""


def test_a_print_button_counts_as_doing_something(site, browser):  # noqa: F811
    """«Imprimir o PDF» solo llama a window.print(): no deja rastro en la página. En CI salía «no hace nada»."""
    base, _ = site
    pag = barrido.barrer_pagina(browser, base, "A", "escritorio", "", maximo=2, extra=IMPRIMIR)
    assert pag.tocados >= 1
    assert "Imprimir esto" not in _fallas(pag), pag.fallas
