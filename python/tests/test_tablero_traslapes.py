"""Ningún texto de las tarjetas se escribe encima de otro, y el recuadro que se abre al pasar por un número no tapa un título ni una cifra.
Lo pidió nuestro equipo el 30 de diciembre de 2026, al ver textos encimados. Se miden las letras: la prueba de la maqueta mide las cajas de los bloques, y un texto que se sale de la suya no la mueve.
"""

from __future__ import annotations

from datetime import datetime, timezone

import pytest
from tablero_traslapes import SE_PISAN, TAPADOS
from test_tablero_pantallas import abre, sitio  # noqa: F401
from test_tablero_periodo import dia_29  # noqa: F401
from test_tablero_personal import dia_con_modelos, dia_real  # noqa: F401

PERIODOS = ("Desde el 1 nov", "Último mes", "Última semana", "Hoy")


@pytest.mark.browser
@pytest.mark.parametrize("ancho, alto", [(1280, 720), (1366, 768), (1920, 1080), (390, 844)])
def test_ningun_texto_se_escribe_encima_de_otro(abre, dia_con_modelos, ancho, alto):  # noqa: F811
    page, _ = abre(dia_con_modelos, ancho=ancho, alto=alto)
    malos = {}
    for periodo in PERIODOS:
        page.get_by_role("button", name=periodo, exact=True).first.click()
        page.wait_for_timeout(200)
        if pisan := page.evaluate(f"({SE_PISAN})('.tb-temas')"):
            malos[periodo] = pisan
    assert malos == {}


ANCHOS_ALZA = ((1100, 768), (1240, 700), (1260, 768), (1280, 600), (1366, 768), (1920, 1080), (390, 844), (340, 700))
#: Cuánto más alta es la tarjeta del dengue con el cambio de 4 semanas que sin él.
CRECE = """(e) => { const alto = () => e.closest('.tb-kpi').getBoundingClientRect().height, con = alto();
  e.style.setProperty('display', 'none', 'important'); const sin = alto(); e.style.removeProperty('display'); return con - sin; }"""


def _con_tipos(dia: dict) -> dict:
    """El día con el total desde noviembre y sus confirmados: sin los tipos no hay a quién pisar."""
    todos = dia["externo"]["indicadores"]
    base = {k: v for k, v in next(i for i in todos if i["id"] == "dengue-se:PE").items() if k != "serie"} | {"nombre": "Casos de dengue del 01/11 al 29/12, confirmados y probables: puede subir"}
    todos += [base | {"id": f"dengue-{que}:PE", "valor": valor} for que, valor in (("a-hoy", 125296), ("a-hoy-confirmados", 57852))]
    return dia


@pytest.mark.browser
@pytest.mark.parametrize("texto", ["▲ +132 %", "4 sem. no"])
@pytest.mark.parametrize("letra", ["browser", "browser_letras_anchas"])
def test_el_cambio_de_4_semanas_no_pisa_nada_ni_agranda_la_tarjeta(abre, request, dia_29, letra, texto):  # noqa: F811
    """Va al lado de los tipos o, donde no cabe, en su renglón. A 1100 px caía sobre «confirmados»."""
    page, _ = abre(_con_tipos(dia_29), nav=request.getfixturevalue(letra), periodo="temporada", ahora=datetime(2026, 12, 29, 18, 20, tzinfo=timezone.utc))
    alza = page.locator("[data-kpi=dengue] .tb-alza")
    assert page.locator("[data-kpi=dengue] .tb-tipo-confirmados").count() > 0
    alza.locator("b").evaluate("(b, t) => { b.textContent = t; }", texto)
    pisan, crece = {}, {}
    for ancho, alto in ANCHOS_ALZA:
        page.set_viewport_size({"width": ancho, "height": alto})
        page.wait_for_timeout(150)
        assert alza.is_visible()
        pisan[ancho], crece[ancho] = page.evaluate(f"({SE_PISAN})('.tb-tema')"), alza.evaluate(CRECE)
    assert not any(pisan.values()), pisan
    assert [crece[a] for a in (1280, 1366, 1920, 390)] == [0, 0, 0, 0], crece


@pytest.mark.browser
@pytest.mark.parametrize("ancho, alto", [(1366, 768), (1920, 1080), (1093, 614)])
def test_el_recuadro_no_tapa_un_titulo_ni_una_cifra(abre, dia_con_modelos, ancho, alto):  # noqa: F811
    """1093 × 614 es la portátil con la letra al 125 %: ahí no hay dónde ponerlo, y al pasar por encima no se abre."""
    page, _ = abre(dia_con_modelos, ancho=ancho, alto=alto)
    tapa, abiertos = {}, 0
    for num in page.locator(".tb-temas .tb-num:visible, .tb-temas .tb-i:visible").all():
        num.hover(force=True)
        page.wait_for_timeout(200)
        malos = page.evaluate(f"({TAPADOS})()")
        abiertos += malos != ["no se abrió"]
        if malos and malos != ["no se abrió"]:
            tapa[" ".join(num.inner_text().split())[:40]] = malos
    assert tapa == {}
    assert abiertos >= 6 or ancho < 1200, "si ninguno se abrió, la prueba no miró nada"


@pytest.mark.browser
def test_la_medida_ve_un_texto_encimado_y_un_recuadro_que_tapa(abre, dia_con_modelos):  # noqa: F811
    """Con un traslape puesto a propósito, las dos medidas lo dicen."""
    page, _ = abre(dia_con_modelos, ancho=1366, alto=768)
    page.locator(".tb-temas .tb-kpi[data-explica] .tb-num:visible").first.hover()
    page.locator("#explica").wait_for(state="visible")
    page.evaluate("() => { const g = document.querySelector('#explica'), b = document.querySelector('.tb-tema .tb-num > b').getBoundingClientRect(); g.style.left = `${b.left}px`; g.style.top = `${b.top}px`; }")
    assert page.evaluate(f"({TAPADOS})()")
    page.evaluate("document.querySelector('.tb-temas .tb-num > span:last-child').style.marginLeft = '-6rem'")
    assert page.evaluate(f"({SE_PISAN})('.tb-temas')")
