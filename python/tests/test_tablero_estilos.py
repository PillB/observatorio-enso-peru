"""Cada estilo de «Personalizar» se lee, entra en la pantalla y no cambia ningún dato, en claro y en oscuro.

El contraste se mide como el del estilo de siempre (``test_tablero_legible.py``); aquí se recorre cada estilo por las vistas que cambian con él."""

from __future__ import annotations

import re
from datetime import datetime, timezone
from itertools import pairwise
from pathlib import Path

import pytest
from test_tablero_legible import SIN_LINDE
from test_tablero_maqueta import ENCIMADOS, _se_salen
from test_tablero_pantallas import abre, sitio  # noqa: F401
from test_tablero_periodo import dia_29  # noqa: F401
from test_tablero_personal import _pon, _vista, dia_con_modelos, dia_real  # noqa: F401
from test_tablero_vivo import _en_sala

from tools import tablero_legible as legible

pytestmark = pytest.mark.browser
expect = pytest.importorskip("playwright.sync_api").expect

RAIZ = Path(__file__).parents[2]
ESTILOS = re.findall(r"\{ id: '(\w+)'", (RAIZ / "public/assets/js/tablero/estilos.js").read_text().split("export const ESTILOS")[1].split("];")[0])
MODOS = ["light", "dark"]
EL_29 = datetime(2026, 12, 29, 18, 20, tzinfo=timezone.utc)
HTML = "() => { const { estilo = null, theme = null } = document.documentElement.dataset; return [estilo, theme]; }"
SOBRA = "() => [document.documentElement.scrollHeight - innerHeight, document.documentElement.scrollWidth - innerWidth]"


def _con(page, estilo: str, modo: str = "light", **mas) -> None:
    """La persona ya había elegido ese estilo. Se espera a que lleguen sus letras: con las del equipo la medida sería otra."""
    _pon(page, _vista(estilo=estilo, modo=modo, **mas))
    page.evaluate("async () => { await document.fonts.ready; }")
    assert page.evaluate(HTML) == [estilo, modo]


def test_la_lista_y_la_hoja_tienen_los_mismos_estilos():
    hoja = (RAIZ / "public/assets/css/tablero-estilos.css").read_text()
    assert len(ESTILOS) == 5
    for modo in (r":root\[data-estilo='(\w+)'\] \{ --tb", r":root\[data-theme='dark'\]:where\(\[data-estilo='(\w+)'\]\)"):
        assert re.findall(modo, hoja) == ESTILOS
    fuentes = set(re.findall(r"url\('\.\./fuentes/estilos/([\w-]+\.woff2)'\)", hoja))
    en_disco = {f.name for f in (RAIZ / "public/assets/fuentes/estilos").glob("*.woff2")}
    assert fuentes == en_disco
    licencias = (RAIZ / "public/assets/fuentes/estilos/OFL.txt").read_text()
    assert all(f in licencias for f in fuentes)
    assert not re.search(r"font(-size|-family)?:[^;}]*(!important|\dpx)", hoja), "la hoja de lectura tiene que poder ganarle"


VISTAS = [("", None), ("", "cursor"), ("", "[data-tema]"), ("", ".tb-i"), ("", "button:text-is('Personalizar')"), ("", "sala"), ("#/viene", None), ("#/indicadores", None)]


def _llega(page, a: str | None) -> str:
    if a == "sala":
        _en_sala(page)
    elif a == "cursor":
        legible.con_cursor(page)
    elif a:
        page.locator(a).first.click()
        page.wait_for_selector("dialog[open]")
        return "dialog[open]"
    return "body"


@pytest.mark.parametrize("modo", MODOS)
@pytest.mark.parametrize("estilo", ESTILOS)
@pytest.mark.parametrize(("ruta", "a"), VISTAS)
def test_se_lee_en_cada_estilo(abre, dia_con_modelos, estilo, modo, ruta, a):  # noqa: F811
    page, _ = abre(dia_con_modelos, ruta=ruta)
    _con(page, estilo, modo, marcas=a is None)
    raiz = _llega(page, a)
    assert len(legible.mide(page, raiz)) >= 3, "se midió algo"
    assert legible.no_se_leen(page, raiz) == []


def _no_llegan(c: dict, trazo: str, detras: list[str]) -> list[tuple]:
    """Los fondos contra los que ``trazo`` no llega a 3 a 1."""
    razones = [(trazo, k, float(legible.razon(c[trazo], c[k]))) for k in detras]
    return [r for r in razones if r[-1] < legible.GRANDE]


@pytest.mark.parametrize("modo", MODOS)
@pytest.mark.parametrize("estilo", ESTILOS)
def test_el_mapa_y_el_foco_se_distinguen_en_cada_estilo(abre, dia_real, estilo, modo):  # noqa: F811
    page, _ = abre(dia_real)
    _con(page, estilo, modo)
    tonos = [f"--tb-b{k}" for k in range(6)]
    c = legible.colores(page, [*tonos, "--tb-linde", "--focus", "--bg", "--bg-elev", "--bg-sunk"])
    luz = [float(legible.luminancia(c[t])) for t in tonos]
    assert luz == sorted(luz, reverse=modo == "light")
    pasos = [(max(a, b) + 0.05) / (min(a, b) + 0.05) for a, b in pairwise(luz)]
    assert min(pasos) >= 1.12, pasos
    assert _no_llegan(c, "--tb-linde", ["--tb-b0", "--tb-b1", "--tb-b2", "--bg-elev"]) + _no_llegan(c, "--focus", ["--bg", "--bg-elev", "--bg-sunk"]) == []
    assert page.evaluate(SIN_LINDE)


@pytest.mark.parametrize("periodo", ["hoy", "temporada"])
@pytest.mark.parametrize(("ancho", "alto"), [(1366, 600), (1366, 768), (1920, 1080), (390, 844)])
@pytest.mark.parametrize("estilo", ESTILOS)
def test_con_un_dia_de_verdad_entra_entero_en_cada_estilo(abre, dia_29, estilo, ancho, alto, periodo):  # noqa: F811
    page, _ = abre(dia_29, ancho=ancho, alto=alto, periodo=periodo, ahora=EL_29)
    de_siempre = page.evaluate(SOBRA)[0]
    _con(page, estilo, periodo=periodo)
    abajo, al_lado = page.evaluate(SOBRA)
    abajo -= max(0, de_siempre) if alto == 600 else 0  # la ventana baja ya se pasa con el estilo de siempre: ninguno puede ser peor
    assert al_lado <= 0 and (ancho < 640 or abajo <= 0), (abajo, al_lado)
    assert [x for x in _se_salen(page, ancho, False) if alto != 600 or x[0] != "ventana"] == [] and page.evaluate(ENCIMADOS) == []


@pytest.mark.parametrize("modo", MODOS)
@pytest.mark.parametrize("estilo", ESTILOS)
def test_el_renglon_de_lo_que_no_se_ve_se_lee_en_cada_estilo(abre, dia_29, estilo, modo):  # noqa: F811
    """Con «Frente externo» angosto, un renglón nombra los temas que quedaron abajo, con su color."""
    page, _ = abre(dia_29, ahora=EL_29)
    _con(page, estilo, modo, anchos={"afuera": 34, "mapa": 46, "adentro": 20})
    page.locator(".tb-saltos button:visible").first.wait_for()
    assert max(page.evaluate(SOBRA)) <= 0
    assert page.locator(".tb-saltos button:visible").evaluate_all("(l) => l.filter((e) => e.scrollWidth > e.clientWidth + 1).length") == 0
    assert legible.no_se_leen(page) == []


@pytest.mark.parametrize("modo", MODOS)
@pytest.mark.parametrize("estilo", ["", *ESTILOS])
def test_la_sombra_del_pie_no_tapa_ningun_renglon_entero(abre, dia_29, estilo, modo):  # noqa: F811
    """Qué renglón queda al pie de la lista depende de las letras de cada equipo: se desliza de a poco para que pasen varios."""
    page, _ = abre(dia_29, ahora=EL_29)
    _con(page, estilo or None, modo, anchos={"afuera": 34, "mapa": 46, "adentro": 20})
    lista = page.locator("[data-seccion='afuera'] .tb-temas")
    for baja in range(0, 40, 4):
        assert abs(lista.evaluate("(l, y) => { l.scrollTop = y; return l.scrollTop; }", baja) - baja) < 1, "queda lista por deslizar"
        assert legible.mide(page, solo=".tb-temas"), "se midió algo"
        assert legible.no_se_leen(page) == [], baja


@pytest.mark.parametrize("ruta", ["", "#/viene"])
@pytest.mark.parametrize("estilo", ESTILOS)
def test_en_la_sala_entra_y_se_lee_de_lejos_en_cada_estilo(abre, dia_con_modelos, estilo, ruta):  # noqa: F811
    page, _ = abre(dia_con_modelos, ancho=1920, alto=1080, ruta=ruta)
    _con(page, estilo, "dark")
    _en_sala(page)
    assert max(page.evaluate(SOBRA)) <= 0
    assert _se_salen(page, 1920, True) == [] and page.evaluate(ENCIMADOS) == []


def test_se_elige_en_personalizar_queda_al_volver_y_se_quita(abre, dia_real):  # noqa: F811
    page, _ = abre(dia_real)
    bajadas = []
    page.on("request", lambda r: bajadas.append(r.url) if "/fuentes/estilos/" in r.url else None)
    page.reload()
    page.wait_for_selector(".tb-tema")
    datos = page.locator("[data-pantalla='1'] .tb-cols")
    expect(datos).not_to_contain_text("Cargando el mapa")  # si el mapa llega entre las dos lecturas, el texto cambia sin que cambie un dato
    texto = datos.inner_text()
    assert page.evaluate(HTML) == [None, None] and bajadas == [], "sin elegir, nada cambia ni se baja"
    page.click("[data-personalizar='boton']")
    page.get_by_role("radio", name=re.compile("^Prensa")).check()
    page.get_by_role("radio", name="Oscuro").check()
    assert page.evaluate(HTML) == ["prensa", "dark"]
    page.evaluate("async () => { await document.fonts.ready; }")
    assert page.evaluate("[...document.fonts].some((f) => f.status === 'loaded')")
    page.get_by_role("button", name="Listo").click()
    assert datos.inner_text() == texto, "cambia el aspecto y ningún dato"
    expect(page.locator(".tb-personal")).to_have_count(0)  # no cambia qué se ve: la cabecera no avisa nada
    page.reload()
    page.wait_for_selector(".tb-tema")
    assert page.evaluate(HTML) == ["prensa", "dark"]
    page.click("[data-personalizar='boton']")
    expect(page.get_by_role("radio", name="Oscuro")).to_be_checked()
    page.get_by_role("button", name="Volver a la vista original").click()
    assert page.evaluate(HTML) == [None, None]


def test_segun_el_equipo_cambia_con_el_y_en_papel_sale_el_de_siempre(abre, dia_real):  # noqa: F811
    page, _ = abre(dia_real)
    _pon(page, _vista(estilo="fichas", modo="equipo"))
    assert page.evaluate(HTML) == ["fichas", "light"]
    page.emulate_media(color_scheme="dark")
    expect(page.locator("html")).to_have_attribute("data-theme", "dark")
    page.evaluate("window.dispatchEvent(new Event('beforeprint'))")
    assert page.evaluate(HTML) == [None, "light"]
    page.evaluate("window.dispatchEvent(new Event('afterprint'))")
    assert page.evaluate(HTML) == ["fichas", "dark"]


def test_el_modo_elegido_en_el_sitio_vale_hasta_que_se_elija_otro_aqui(abre, dia_real):  # noqa: F811
    page, _ = abre(dia_real)
    page.evaluate("localStorage.setItem('enso-theme', 'dark')")
    page.reload()
    page.wait_for_selector(".tb-tema")
    assert page.evaluate(HTML) == [None, "dark"]
    page.click("[data-personalizar='boton']")
    expect(page.get_by_role("radio", name="Oscuro")).to_be_checked()
    page.get_by_role("radio", name="Según el equipo").check()
    assert page.evaluate(HTML) == [None, None]
