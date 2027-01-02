"""«Visores» en el navegador: su lugar en el menú, los diez dibujos, la historia, el teléfono y si se lee en claro y en oscuro.

Los cálculos y los textos van en ``js/tablero-visores.test.mjs`` y ``js/tablero-visores-tarde.test.mjs``. Cada prueba pone su fecha.
"""

from __future__ import annotations

import json
import re
import subprocess
from datetime import datetime, timezone
from pathlib import Path

import pytest
from test_geo_console import _need_node
from test_tablero_pantallas import AXE, JS, ROOT, expect, sitio  # noqa: F401
from test_tablero_publico import CAJA, _axe, abre  # noqa: F401

from tools import tablero_visores as lleva

FIJOS = json.loads((ROOT / "python/tests/fixtures/visores/datos-2026-12-31.json").read_text(encoding="utf-8"))
EL_1 = datetime(2027, 1, 1, 17, tzinfo=timezone.utc)
RUTA = "#/publico/visores"
DIEZ = ["motor", "rios", "capas", "bloques", "red", "tablero", "cascada", "quiebre", "loma", "bifurca"]
FOTOS = Path("test-results/visores")
#: Cuántos puntos del dibujo no son del color de su esquina: un lienzo que no se pintó da cero.
PINTADO = """() => { const c = document.querySelector('.vis-lienzo canvas'); if (!c) return document.querySelectorAll('.vis-lienzo svg *').length;
  const d = c.getContext('2d').getImageData(0, 0, c.width, c.height).data; let n = 0;
  for (let i = 0; i < d.length; i += 4 * 97) n += Number(Math.abs(d[i] - d[0]) + Math.abs(d[i + 1] - d[1]) + Math.abs(d[i + 2] - d[2]) > 24);
  return n; }"""
#: Guarda lo que cada lienzo escribió en su último cuadro: ``setTransform`` abre el cuadro y ``fillText`` escribe.
APUNTA = """(() => { const P = CanvasRenderingContext2D.prototype, abre = P.setTransform, pone = P.fillText;
  P.setTransform = function (...a) { if (a[1] === 0 && a[2] === 0) this.canvas.rotulos = []; return abre.apply(this, a); };
  P.fillText = function (t, x, y, ...z) { const m = this.getTransform(), b = this.measureText(t);
    if (this.globalAlpha > 0.3 && Math.abs(m.b) < 0.01 && t.trim()) this.canvas.rotulos?.push({ t, x0: m.a * (x - b.actualBoundingBoxLeft) + m.e,
      x1: m.a * (x + b.actualBoundingBoxRight) + m.e, y0: m.d * (y - b.actualBoundingBoxAscent) + m.f, y1: m.d * (y + b.actualBoundingBoxDescent) + m.f });
    return pone.call(this, t, x, y, ...z); }; })()"""
#: Los rótulos que se salen del dibujo y los que se pisan. Las medidas quedan en píxeles del teléfono o de la laptop.
MAL_PUESTOS = """() => { const n = document.querySelector('.vis-lienzo').firstElementChild, c = n.getBoundingClientRect(), k = c.width / n.width;
  const L = n.rotulos ? n.rotulos.map((r) => ({ t: r.t, x0: r.x0 * k, x1: r.x1 * k, y0: r.y0 * k, y1: r.y1 * k }))
    : [...n.querySelectorAll('text:not(.d-borde)')].filter((x) => Number(x.getAttribute('opacity') ?? 1) > 0.3)
      .map((x) => { const q = x.getBoundingClientRect(), a = q.height * 0.2; return { t: x.textContent, x0: q.left - c.left, x1: q.right - c.left, y0: q.top - c.top + a, y1: q.bottom - c.top - a }; });
  const sale = L.filter((r) => r.x0 < 0 || r.x1 > c.width || r.y0 < 0 || r.y1 > c.height).map((r) => `«${r.t}» se sale`), pisa = [];
  L.forEach((p, i) => L.slice(i + 1).forEach((q) => { if (Math.min(p.x1, q.x1) - Math.max(p.x0, q.x0) > 0 && Math.min(p.y1, q.y1) - Math.max(p.y0, q.y0) > 1)
    pisa.push(`«${p.t}» pisa a «${q.t}»`); }));
  return { cuantos: L.length, mal: [...sale, ...pisa] }; }"""
#: Cuánto se distingue el número del botón elegido de su fondo (de 1 a 21), con el ratón todavía encima.
SE_LEE = """() => { const b = document.querySelector('.vis-pasos [aria-current]'), e = getComputedStyle(b);
  const luz = (c) => { const [r, g, a] = c.match(/[\\d.]+/g).slice(0, 3).map((x) => x / 255).map((x) => (x <= 0.03928 ? x / 12.92 : ((x + 0.055) / 1.055) ** 2.4));
    return 0.2126 * r + 0.7152 * g + 0.0722 * a; };
  const [x, y] = [luz(e.color), luz(e.backgroundColor)]; return (Math.max(x, y) + 0.05) / (Math.min(x, y) + 0.05); }"""


@pytest.mark.parametrize("cual", ["tablero-visores", "tablero-visores-tarde"])
def test_los_calculos_con_node(cual):
    r = subprocess.run([_need_node(), "--test", str(JS / f"{cual}.test.mjs")], capture_output=True, text=True, timeout=120, check=False)
    assert r.returncode == 0 and "# fail 0" in r.stdout and "# skipped 0" in r.stdout, r.stdout[-6000:] + r.stderr[-1000:]


# --- El archivo que arma la corrida diaria ------------------------------------------------------------------------------------

def test_lo_publicado_ya_paso_por_la_limpieza():
    doc = json.loads(lleva.DESTINO.read_text(encoding="utf-8"))
    assert lleva.limpia(doc) == doc


@pytest.mark.parametrize("texto", ["sale de modelos/salidas/variables.csv", "escribir a ana@example.com", "ver https://example.com", "/mnt/datos"])
def test_no_se_publica_una_ruta_un_correo_ni_una_direccion(texto):
    doc = json.loads(json.dumps(FIJOS))
    doc["bloques"]["precio"]["fuente"] += f" ({texto})"
    with pytest.raises(ValueError, match="no se publica"):
        lleva.limpia(doc)


def test_la_limpieza_quita_lo_que_la_pagina_no_usa_y_nada_mas():
    doc = {**json.loads(json.dumps(FIJOS)), "variables": [1], "avisos": ["x"]}
    doc["pruebas"]["nota"] = "para adentro, en modelos/salidas/variables.csv"
    doc["historia"]["parecidas"]["gatillo"] = {"dia": "2027-01-24", "sube": [15, 8]}  # la regla de compra: no se publica
    assert lleva.limpia(doc) == FIJOS
    for historia in (None, {}, {"parecidas": None}):
        sin = {**FIJOS, "historia": historia}
        assert lleva.limpia(sin) == sin, "sin veces parecidas no hay nada que quitar"


def test_un_archivo_viejo_no_pisa_al_nuevo(tmp_path):
    destino = tmp_path / "datos.json"
    assert lleva.escribe(FIJOS, destino) is True
    assert lleva.escribe(FIJOS, destino) is False, "sin cambios no hay nada que publicar"
    with pytest.raises(ValueError, match="más nuevo que lo que llega: 2026-12-30"):
        lleva.escribe({**FIJOS, "hoy": "2026-12-30"}, destino)
    assert lleva.escribe({**FIJOS, "hoy": "2027-01-01"}, destino) is True


# --- En el navegador ----------------------------------------------------------------------------------------------------------

@pytest.fixture
def pagina(abre):  # noqa: F811
    def _pagina(resto="", ahora=EL_1, datos=FIJOS, tema=None, **opciones):
        page, _, fallas = abre(f"{RUTA}{resto}", ids=None, **opciones)
        page.clock.set_fixed_time(ahora)
        page.route("**/tablero/visores/datos.json", lambda r: r.fulfill(json=datos) if datos else r.fulfill(status=503, body=""))
        if tema:
            page.emulate_media(color_scheme=tema)
        fallas.clear()
        page.reload()
        page.locator(f"{CAJA} .vis-visor, #publica .tb-avisos :text('No se pudo abrir')").first.wait_for()
        return page, fallas
    return _pagina


def _propias(fallas):
    return [f for f in fallas if "/data/" not in f and "Failed to load resource" not in f]


def _dibujado(page):
    """Mira cada décima de segundo, hasta cinco: ``wait_for_function`` usa eval y la CSP del sitio lo prohíbe."""
    puntos = 0
    for _ in range(50):
        puntos = page.evaluate(PINTADO)
        if puntos > 30:
            return
        page.wait_for_timeout(100)
    pytest.fail(f"el dibujo no se pintó: {puntos} puntos")


def _guarda(que, nombre):
    """``que``: la pantalla o una parte de ella. En el teléfono, el visor entero: su dibujo queda más abajo que la pantalla."""
    FOTOS.mkdir(parents=True, exist_ok=True)
    que.screenshot(path=str(FOTOS / f"{nombre}.png"))


@pytest.mark.browser
def test_va_entre_alimentos_y_combustibles_y_se_llega_por_el_menu(pagina):
    page, _ = pagina()
    menu = page.locator(".tb-cab:visible nav a")
    assert menu.all_inner_texts() == ["Cómo amaneció", "Alimentos", "Visores", "Combustibles", "Camas", "Lo que viene", "Datos públicos"]
    menu.filter(has_text="Alimentos").click()
    expect(page.locator(".tb-cab:visible nav a[aria-current=page]")).to_have_text("Alimentos")
    page.locator(".tb-cab:visible nav a", has_text="Visores").click()
    expect(page.locator(".tb-cab:visible h1")).to_have_text("Diez visores de alimentos")
    expect(page.locator(f"{CAJA} .vis-quien strong")).to_have_text("1. El motor")


def _elige(page, id_, ancho):
    """En una laptop se toca la tira de dibujos; en un teléfono, la lista."""
    if ancho > 900:
        page.locator(f"{CAJA} [data-visor={id_}]").click()
    else:
        page.locator(f"{CAJA} .vis-salto select").select_option(id_)


def _recorre(page, id_) -> set[str]:
    """Abre cada escena: la dirección y el foco la siguen. Devuelve los títulos que se leyeron."""
    pasos, titulos = page.locator(f"{CAJA} .vis-pasos button"), set()
    assert pasos.count() >= 3, id_
    for n in range(pasos.count()):
        pasos.nth(n).click()
        titulos.add(page.locator(f"{CAJA} .vis-dice h2").inner_text())
        assert page.evaluate("location.hash") == f"{RUTA}/{id_}" + (f"/{n + 1}" if n else "")
        assert page.evaluate("document.activeElement.dataset.paso") == str(n), "el foco sigue en la escena elegida"
        assert page.evaluate(SE_LEE) >= 4.5, f"{id_}: no se lee el número {n + 1} con el ratón encima"
    return titulos


@pytest.mark.browser
@pytest.mark.parametrize(("ancho", "alto"), [(1366, 768), (390, 844)])
def test_los_diez_se_dibujan_y_cada_escena_cambia_lo_que_dice(pagina, ancho, alto):
    page, fallas = pagina(ancho=ancho, alto=alto)
    titulos, donde = set(), "laptop" if ancho > 900 else "celular"
    for k, id_ in enumerate(DIEZ, 1):
        _elige(page, id_, ancho)
        titulos |= _recorre(page, id_)
        _dibujado(page)
        page.wait_for_timeout(1500)
        _guarda(page if ancho > 900 else page.locator(f"{CAJA} .vis-visor"), f"{donde}-{k:02d}-{id_}")
        assert page.evaluate("document.documentElement.scrollWidth") <= ancho, id_
    assert len(titulos) >= 40, "cada escena dice lo suyo"
    assert _propias(fallas) == []


@pytest.mark.browser
@pytest.mark.parametrize(("ancho", "alto"), [(1366, 768), (390, 844)])
def test_ningun_rotulo_se_corta_ni_pisa_a_otro(pagina, ancho, alto):
    page, _ = pagina(ancho=ancho, alto=alto)
    page.add_init_script(APUNTA)
    page.emulate_media(reduced_motion="reduce")
    page.reload()
    _dibujado(page)
    malo, leidos = {}, 0
    for id_ in DIEZ:
        _elige(page, id_, ancho)
        pasos = page.locator(f"{CAJA} .vis-pasos button")
        for n in range(pasos.count()):
            pasos.nth(n).click()
            page.wait_for_timeout(120)
            visto = page.evaluate(MAL_PUESTOS)
            leidos += visto["cuantos"]
            if visto["mal"]:
                malo[f"{id_}, escena {n + 1}"] = visto["mal"]
    assert malo == {} and leidos > 300, leidos


#: Dónde termina cada pedazo de la pantalla, contado desde arriba de la página, y cuánto mide.
TERMINA = """() => Object.fromEntries(['.vis-lienzo', '.vis-visor', '.vis-debajo'].map((c) => { const r = document.querySelector(c).getBoundingClientRect();
  return [c, { desde: Math.round(r.top + scrollY), hasta: Math.round(r.bottom + scrollY), ancho: Math.round(r.width) }]; }))"""
VENTANAS = [(1366, 768), (1280, 600), (1440, 900), (1920, 1080), (1024, 768), (768, 1024), (390, 844), (390, 664), (360, 640)]


def _no_entra(m, ancho, alto):
    """Lo que se pasa de la ventana. En dos columnas cuenta el visor entero; en una, hasta el dibujo: su explicación va debajo."""
    primero, abajo = m[".vis-visor" if ancho > 900 else ".vis-lienzo"], m[".vis-debajo"]
    asoma = (alto - abajo["desde"]) / (abajo["hasta"] - abajo["desde"])
    return primero["hasta"] > alto or (asoma > 0.8 and abajo["hasta"] > alto)


@pytest.mark.browser
@pytest.mark.parametrize(("ancho", "alto"), VENTANAS)
def test_la_primera_pantalla_entra_entera_en_la_ventana(pagina, ancho, alto):
    page, _ = pagina(ancho=ancho, alto=alto)
    _dibujado(page)
    _guarda(page, f"entra-{ancho}x{alto}")
    pasa, chico = {}, {}
    for id_ in DIEZ:
        _elige(page, id_, ancho)
        m = page.evaluate(TERMINA)
        if _no_entra(m, ancho, alto):
            pasa[id_] = m
        if m[".vis-lienzo"]["ancho"] < min(ancho * 0.4, 560):
            chico[id_] = m
    assert (pasa, chico) == ({}, {})


@pytest.mark.browser
def test_las_miniaturas_salen_de_a_una_y_vuelven_si_la_ventana_crece(pagina):
    page, _ = pagina("/rios", ancho=1280, alto=520)
    expect(page.locator(f"{CAJA} .vis-tira i").first).to_be_hidden()
    page.set_viewport_size({"width": 1366, "height": 900})
    expect(page.locator(f"{CAJA} .vis-tira :is(canvas, svg):visible")).to_have_count(10)


@pytest.mark.browser
def test_en_el_telefono_el_dibujo_no_se_mueve_al_pasar_de_escena(pagina):
    page, _ = pagina(ancho=390, alto=844)
    for id_ in DIEZ:
        _elige(page, id_, 390)
        topes = set()
        for n in range(page.locator(f"{CAJA} .vis-pasos button").count()):
            page.locator(f"{CAJA} .vis-pasos button").nth(n).click()
            topes.add(page.evaluate(TERMINA)[".vis-lienzo"]["desde"])
        assert len(topes) == 1, (id_, topes)


@pytest.mark.browser
def test_contar_la_historia_avanza_sola_y_se_detiene(pagina):
    page, _ = pagina("/cascada")
    corto = page.locator(f"{CAJA} .vis-bajada").inner_text()
    page.get_by_role("button", name="Contar la historia").click()
    assert page.locator(f"{CAJA} .vis-bajada").inner_text() != corto
    page.clock.run_for(30_000)
    expect(page.locator(f"{CAJA} .vis-pasos [aria-current=step]")).not_to_have_text("1")
    page.get_by_role("button", name="Dejar de contar").click()
    escena = page.locator(f"{CAJA} .vis-pasos [aria-current=step]").inner_text()
    page.clock.run_for(60_000)
    expect(page.locator(f"{CAJA} .vis-pasos [aria-current=step]")).to_have_text(escena)


@pytest.mark.browser
def test_presentar_ocupa_la_pantalla_y_escape_vuelve(pagina):
    page, _ = pagina("/quiebre/3")
    page.get_by_role("button", name="Presentar").click()
    _dibujado(page)
    page.wait_for_timeout(800)
    grande = page.locator(f"{CAJA} .vis-lienzo").bounding_box()
    _guarda(page, "laptop-presentar")
    assert page.locator(f"{CAJA} .vis-tira").is_hidden() and grande["width"] >= 800
    page.keyboard.press("Escape")
    expect(page.locator(f"{CAJA} .vis-tira")).to_be_visible()
    expect(page.locator(f"{CAJA} .vis-pasos [aria-current=step]")).to_have_text("3")


@pytest.mark.browser
def test_sin_movimiento_todo_se_dibuja_ya_y_nada_sigue_andando(pagina):
    page, _ = pagina("/bifurca", ancho=1366, alto=768)
    page.emulate_media(reduced_motion="reduce")
    page.reload()
    _dibujado(page)
    foto = "document.querySelector('.vis-lienzo canvas').toDataURL()"
    page.wait_for_timeout(600)
    antes = page.evaluate(foto)
    page.wait_for_timeout(600)
    assert page.evaluate(foto) == antes
    expect(page.get_by_role("button", name="Mover")).to_be_visible()


@pytest.mark.browser
def test_tocar_una_ciudad_dice_sus_precios(pagina):
    page, _ = pagina("/bloques/2")
    _dibujado(page)
    page.wait_for_timeout(2500)
    caja = page.locator(f"{CAJA} .vis-lienzo canvas").bounding_box()
    dicho = []
    for fx in range(15, 90, 5):
        for fy in range(25, 85, 5):
            page.mouse.move(caja["x"] + caja["width"] * fx / 100, caja["y"] + caja["height"] * fy / 100)
            globo = page.locator(f"{CAJA} .vis-globo")
            if globo.is_visible():
                dicho.append(globo.inner_text())
    assert any(re.search(r"S/ \d+,\d\d", t) for t in dicho), dicho[:3]


@pytest.mark.browser
def test_la_tabla_lleva_los_numeros_del_dibujo(pagina):
    page, _ = pagina("/bloques")
    page.locator(f"{CAJA} .vis-datos summary").click()
    filas = page.locator(f"{CAJA} .vis-datos tbody tr")
    assert filas.count() == len(FIJOS["ciudades"])
    mayor = max(FIJOS["ciudades"], key=lambda c: c["s"])
    assert filas.first.inner_text().split("\t")[0] == mayor["n"] and f"+{mayor['s']} %" in filas.first.inner_text()


@pytest.mark.browser
def test_con_datos_viejos_lo_dice_arriba_y_en_cada_visor(pagina):
    page, _ = pagina("/cascada", ahora=datetime(2027, 1, 20, 17, tzinfo=timezone.utc))
    expect(page.locator(f"{CAJA} .vis-al")).to_contain_text("Precio atrasado, última semana completa al 27 dic 2026")
    expect(page.locator(f"{CAJA} .vis-marca")).to_contain_text("atrasado: último dato del 27 dic 2026")
    expect(page.locator(f"{CAJA} .vis-tarde")).to_contain_text("el último dato es del 27 dic 2026")


@pytest.mark.browser
def test_sin_los_limites_de_los_cultivos_solo_falta_ese_visor(pagina):
    doc = json.loads(json.dumps(FIJOS))
    doc["limites"] = None
    doc["bloques"]["limites"].update(hasta=None, estado="sin_dato")
    page, fallas = pagina("/loma", datos=doc)
    expect(page.locator(f"{CAJA} .vis-falta")).to_contain_text("No llegó: Calor contra el límite de cada cultivo")
    assert page.locator(f"{CAJA} .vis-manos").is_hidden()
    page.locator(f"{CAJA} [data-visor=bifurca]").click()
    _dibujado(page)
    assert page.locator(f"{CAJA} .vis-falta").is_hidden() and _propias(fallas) == []


@pytest.mark.browser
@pytest.mark.parametrize("datos", [None, {**FIJOS, "esquema": 9}])
def test_si_los_datos_no_llegan_o_no_cumplen_lo_dice_con_palabras(pagina, datos):
    page, _ = pagina(datos=datos)
    expect(page.locator("#publica .tb-avisos")).to_contain_text("No se pudo abrir «Diez visores de alimentos»")
    assert page.locator(CAJA).inner_html() == ""


@pytest.mark.browser
@pytest.mark.parametrize("tema", ["light", "dark"])
@pytest.mark.parametrize("ancho", [1366, 390])
def test_se_lee_en_claro_y_en_oscuro_en_los_diez(pagina, tema, ancho):
    page, _ = pagina(tema=tema, ancho=ancho, alto=844)
    page.evaluate(_axe())
    malo = {}
    for id_ in DIEZ:
        page.evaluate("(h) => { location.hash = h; }", f"{RUTA}/{id_}/2")
        expect(page.locator(f"{CAJA} .vis-pasos [aria-current=step]")).to_have_text("2")
        page.locator(f"{CAJA} .vis-datos").evaluate("(d) => { d.open = true; }")
        if m := page.evaluate(AXE, ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa"]):
            malo[id_] = m
    if ancho > 900:
        expect(page.locator(f"{CAJA} .vis-tira canvas, {CAJA} .vis-tira svg")).to_have_count(10)
    _guarda(page, f"{'laptop' if ancho > 900 else 'celular'}-{tema}")
    assert malo == {}
