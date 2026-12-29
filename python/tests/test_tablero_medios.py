"""Lo que cambia fuera de la pantalla de siempre: la hoja que no se ve, la sala, el papel sin gráficos de fondo y los colores forzados del sistema.
Se mira lo que se pinta, y no solo si el elemento está."""

from __future__ import annotations

import copy
import io
import re

import pytest
from playwright.sync_api import expect
from test_tablero_maqueta import ENCIMADOS, _con_rojos_adentro, _con_semanas, _se_salen
from test_tablero_pantallas import abre, sitio  # noqa: F401
from test_tablero_personal import dia_con_modelos, dia_real  # noqa: F401
from test_tablero_vivo import _en_sala

Image = pytest.importorskip("PIL.Image")

#: El color que se ve detrás de cada pieza.
FONDO = "(l) => l.filter((e) => e.getClientRects().length).map((e) => getComputedStyle(e).backgroundColor)"


def _tonos(page, selector: str) -> int:
    """Cuántos colores distintos tiene lo que se pinta en el centro de una pieza."""
    foto = Image.open(io.BytesIO(page.locator(selector).first.screenshot())).convert("RGB")
    w, h = foto.size
    return len(foto.crop((w // 3, h // 3, 2 * w // 3, 2 * h // 3)).getcolors(w * h))


@pytest.mark.browser
def test_la_trama_de_sin_dato_se_pinta_en_las_dos_pantallas(abre, dia_con_modelos):  # noqa: F811
    """Con un patrón por mapa y el mismo id, el navegador tomaba el de la hoja oculta, que no pinta nada: «sin dato» quedaba en blanco."""
    dia = copy.deepcopy(dia_con_modelos)
    dia["prospectiva"]["pronosticos"] = [p for p in dia["prospectiva"]["pronosticos"] if not p["ambito"]["codigo"].startswith("16")]
    page, _ = abre(dia)
    page.locator(".tb-nav a[href='#/viene']").click()
    sin_dato = ".tb-hoja:not([hidden]) .tb-mapa-svg path[data-depto='16']"
    # Hasta que la hoja cambia, ese departamento es el de «Cómo amaneció», que sí tiene dato: con la máquina cargada se leía ese.
    expect(page.locator(sin_dato)).to_have_class(re.compile(r"^tb-zsd"), timeout=20000)
    assert page.evaluate("() => { const p = [...document.querySelectorAll('pattern')].filter((e) => e.id === 'tb-trama-m'); return [p.length, Boolean(p[0].closest('[hidden]'))]; }") == [1, False]
    page.evaluate("() => document.querySelectorAll('.tb-mapa-svg text').forEach((e) => e.remove())")
    assert _tonos(page, sin_dato) > 4, "rayas, y no un solo color"


def _rojo_en_dos(dia: dict) -> dict:
    """El dengue del país no está en rojo, y el de Piura y Tumbes sí."""
    dia = copy.deepcopy(dia)
    molde = next(i for i in dia["externo"]["indicadores"] if i["id"] == "dengue-se:PE")
    serie = lambda valores: {"desde": "2026-10-04", "dias": 7, "incompletos": 0, "valores": valores}  # noqa: E731
    otros = [i for i in dia["externo"]["indicadores"] if not i["id"].startswith("dengue-se:")]
    lugares = [("PE", "nacional", serie([20000] * 10)), *((c, "departamento", serie([100] * 7 + [900] * 3)) for c in ("20", "24"))]
    dia["externo"]["indicadores"] = otros + [molde | {"id": f"dengue-se:{c}", "ambito": {"nivel": n, "codigo": c, "nombre": c}, "valor": s["valores"][-1], "serie": s} for c, n, s in lugares]
    return dia


@pytest.mark.browser
def test_en_la_sala_un_rojo_de_departamento_se_ve_aunque_el_pais_no_lo_este(abre, dia_con_modelos):  # noqa: F811
    page, _ = abre(_rojo_en_dos(dia_con_modelos), ancho=1920, alto=1080)
    tema = page.locator(".tb-tema:has([data-tema='enfermedades'])")
    assert "2 dep." in tema.inner_text(), "de cerca ya se decía"
    _en_sala(page)
    assert "dengue, 2 dep." in tema.inner_text()
    assert _se_salen(page, 1920, True) == [] and page.evaluate(ENCIMADOS) == []


@pytest.mark.browser
def test_en_la_sala_lo_que_va_en_un_renglon_trae_su_cifra(abre, dia_con_modelos):  # noqa: F811
    """«Papa» sin nada al lado no dice si subió, si bajó o si no llegó."""
    page, _ = abre(dia_con_modelos, ancho=1920, alto=1080)
    _en_sala(page)
    dichos = [" ".join(x.split()) for x in page.locator(".tb-hoja:not([hidden]) .tb-en-linea button").all_inner_texts()]
    assert dichos and [d for d in dichos if ": " not in d] == []
    assert any(d.endswith("Papa: s/d") for d in dichos), dichos


@pytest.mark.browser
def test_en_la_sala_la_luz_de_un_modelo_dice_que_es_de_un_modelo(abre, dia_con_modelos):  # noqa: F811
    """Tiene la forma de un aviso oficial: sin la palabra, un pronóstico pasa por una alerta."""
    page, _ = abre(dia_con_modelos, ruta="#/viene", ancho=1920, alto=1080)
    _en_sala(page)
    cabezas = page.locator(".tb-hoja:not([hidden]) .tb-tema-cab:has(.tb-luz)")
    assert cabezas.count() >= 1
    assert all("modelo" in x for x in cabezas.all_inner_texts())


@pytest.mark.browser
def test_en_papel_sin_graficos_de_fondo_la_leyenda_y_la_lista_conservan_su_color(abre, dia_con_modelos):  # noqa: F811
    page, _ = abre(dia_con_modelos)
    page.emulate_media(media="print")
    ajuste = "(l) => [...new Set(l.map((e) => getComputedStyle(e).printColorAdjust))]"
    for pieza in (".tb-leyenda-m i", ".tb-cuenta", ".tb-capa[aria-pressed='true']", ".tb-mapa-pie .tb-btn[aria-pressed='true']"):
        assert page.locator(f"[data-pantalla='1'] {pieza}").count(), pieza
        assert page.locator(f"[data-pantalla='1'] {pieza}").evaluate_all(ajuste) == ["exact"], pieza


@pytest.mark.browser
@pytest.mark.parametrize("letra", ["browser", "browser_letras_anchas"])
def test_en_papel_entra_todo_un_dia_con_fallecidos_y_semanas_completas(abre, request, dia_con_modelos, letra):  # noqa: F811
    """Con los datos del 29 de diciembre la hoja cortaba «Sistema sanitario», «Entorno» y la leyenda, y el día de ejemplo no lo mostraba."""
    page, _ = abre(_con_semanas(_con_rojos_adentro(dia_con_modelos)), nav=request.getfixturevalue(letra))
    page.emulate_media(media="print")
    page.set_viewport_size({"width": 1069, "height": 740})  # A4 apaisada con 7 mm de margen
    fuera = page.evaluate("""() => [...document.querySelectorAll('.tb-hoja')].filter((h) => h.offsetHeight).flatMap((h) => {
      const fondo = h.getBoundingClientRect().bottom + 1;
      return [...h.querySelectorAll('*')].filter((e) => { const r = e.getBoundingClientRect(); return r.width && r.bottom > fondo; }).map((e) => `${e.className.baseVal ?? e.className}: ${e.textContent.slice(0, 40)}`);
    }).slice(0, 8)""")
    assert fuera == []


@pytest.mark.browser
@pytest.mark.parametrize("ruta", ["", "#/viene"])
def test_con_colores_forzados_se_distingue_lo_elegido_y_la_leyenda(abre, dia_con_modelos, ruta):  # noqa: F811
    page, _ = abre(dia_con_modelos, ruta=ruta)
    page.emulate_media(forced_colors="active")
    hoja = ".tb-hoja:not([hidden])"
    leyenda = page.locator(f"{hoja} .tb-leyenda-m i:not(.tb-m-sd)").evaluate_all(FONDO)
    assert len(set(leyenda)) == len(leyenda) >= 4, leyenda
    for elegido, otro in ((f"{hoja} .tb-capa[aria-pressed='true']", f"{hoja} .tb-capa[aria-pressed='false']"), (".tb-nav a[aria-current]", ".tb-nav a:not([aria-current])")):
        si, no = (set(page.locator(s).evaluate_all(FONDO)) for s in (elegido, otro))
        assert si and no and not si & no, (elegido, si, no)
