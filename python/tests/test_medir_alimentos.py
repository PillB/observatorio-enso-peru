"""Desechable, no va a main: «Cómo amaneció» y «Alimentos» lado a lado, con las mismas ventanas y los mismos estilos, y sus medidas."""
import json
from datetime import datetime, timezone
from pathlib import Path

import pytest
from test_tablero_estilos import ESTILOS
from test_tablero_pantallas import abre, sitio  # noqa: F401
from test_tablero_periodo import dia_29  # noqa: F401
from test_tablero_personal import _pon, _vista, dia_real  # noqa: F401
from test_tablero_vivo import _en_sala

pytestmark = pytest.mark.browser
FUERA = Path(__file__).parents[2] / "docs/capturas/alimentos-estilo"
EL_30 = datetime(2026, 12, 30, 15, tzinfo=timezone.utc)
MIDE = """() => {
  const ver = (e) => e && e.getClientRects().length, S = ['fontSize','fontWeight','lineHeight','fontFamily','color','backgroundColor','padding','gap','border','borderRadius','height'];
  const de = (sel) => { const e = [...document.querySelectorAll(sel)].find(ver); if (!e) return null; const c = getComputedStyle(e), r = e.getBoundingClientRect(); return { ...Object.fromEntries(S.map((k) => [k, c[k]])), caja: [r.x, r.y, r.width, r.height].map(Math.round), texto: e.innerText.slice(0, 80) }; };
  const raiz = document.documentElement;
  const chicos = [...document.querySelectorAll('button, a, select, summary')].filter(ver).map((e) => [e.innerText.slice(0, 30), Math.round(e.getBoundingClientRect().width), Math.round(e.getBoundingClientRect().height)]).filter((x) => x[2] < 24);
  const letras = {}; for (const e of document.querySelectorAll('body *')) if (ver(e) && [...e.childNodes].some((n) => n.nodeType === 3 && n.data.trim())) { const k = getComputedStyle(e).fontSize; letras[k] = (letras[k] || 0) + 1; }
  return { sobra: [raiz.scrollHeight - innerHeight, raiz.scrollWidth - innerWidth], base: getComputedStyle(raiz).fontSize, h1: de('.tb-cab h1'), menu: de('.tb-cab nav a'), activo: de('.tb-cab nav a[aria-current]'), personalizar: de("[data-personalizar='boton']"),
    franja: de('.tb-franja'), panel: de('.tb-cols > .tb-panel:not(.tb-plegada)'), cab: de('.tb-cols > .tb-panel > header'), h2: de('.tb-panel > header h2'), tema: de('.tb-tema'), h3: de('.tb-tema h3'), numero: de('.tb-num, .ali-cifra'), nota: de('.tb-nota'), leyenda: de('.tb-leyenda-m, .tb-leyenda'), mapa: de('.tb-mapa-caja, .tb-mapa-y'), i: de('.tb-i'), select: de('select'),
    cabecera: [...document.querySelectorAll('.tb-cab :is(h1, nav a, button, .tb-franja, .tb-periodo)')].filter(ver).map((e) => e.innerText.replace(/\\s+/g, ' ').slice(0, 60)), letras, chicos: chicos.slice(0, 25), nchicos: chicos.length };
}"""


def _foto(page, nombre, entera=False):
    FUERA.mkdir(parents=True, exist_ok=True)
    page.screenshot(path=FUERA / f"{nombre}.jpg", type="jpeg", quality=72, full_page=entera)
    (FUERA / f"{nombre}.json").write_text(json.dumps(page.evaluate(MIDE), ensure_ascii=False, indent=1))


def _alimentos(page):
    page.locator(".tb-cab:visible nav a", has_text="Alimentos").first.click()
    page.locator(".tb-publica [data-seccion=ali-mapa] path[data-depto]").first.wait_for()
    page.wait_for_timeout(400)


@pytest.mark.parametrize("letra", ["browser", "browser_letras_anchas"])
@pytest.mark.parametrize(("ancho", "alto"), [(1366, 768), (1366, 600), (1920, 1080), (390, 844)])
def test_ventanas(abre, request, dia_29, ancho, alto, letra):  # noqa: F811
    page, _ = abre(dia_29, ancho=ancho, alto=alto, nav=request.getfixturevalue(letra), ahora=EL_30)
    cual = f"{ancho}x{alto}{'-ancha' if 'anchas' in letra else ''}"
    _foto(page, f"{cual}-amanecio", ancho < 640)
    _alimentos(page)
    _foto(page, f"{cual}-alimentos", ancho < 640)


@pytest.mark.parametrize("modo", ["light", "dark"])
@pytest.mark.parametrize("estilo", [None, *ESTILOS])
def test_estilos(abre, dia_29, estilo, modo):  # noqa: F811
    page, _ = abre(dia_29, ahora=EL_30)
    _pon(page, _vista(estilo=estilo, modo=modo))
    page.evaluate("async () => { await document.fonts.ready; }")
    _foto(page, f"estilo-{estilo or 'siempre'}-{modo}-amanecio")
    _alimentos(page)
    _foto(page, f"estilo-{estilo or 'siempre'}-{modo}-alimentos")


@pytest.mark.parametrize(("ancho", "alto"), [(1366, 768), (1920, 1080)])
def test_sala(abre, dia_29, ancho, alto):  # noqa: F811
    page, _ = abre(dia_29, ancho=ancho, alto=alto, ahora=EL_30)
    _en_sala(page)
    _foto(page, f"sala-{ancho}-amanecio")
    try:
        page.mouse.move(5, 5)
        page.locator(".tb-cab:visible nav a", has_text="Alimentos").first.click(timeout=5000)
    except Exception as e:  # noqa: BLE001
        (FUERA / f"sala-{ancho}.txt").write_text(str(e)[:1500])
        page.evaluate("location.hash = '#/publico/alimentos'")
    page.locator(".tb-publica [data-seccion=ali-mapa] path[data-depto]").first.wait_for()
    page.wait_for_timeout(400)
    _foto(page, f"sala-{ancho}-alimentos")


def test_papel(abre, dia_29):  # noqa: F811
    page, _ = abre(dia_29, ahora=EL_30)
    for cual, va in (("amanecio", lambda: None), ("alimentos", lambda: _alimentos(page))):
        va()
        page.evaluate("window.dispatchEvent(new Event('beforeprint'))")
        page.emulate_media(media="print")
        _foto(page, f"papel-{cual}", True)
        page.emulate_media(media="screen")
        page.evaluate("window.dispatchEvent(new Event('afterprint'))")
