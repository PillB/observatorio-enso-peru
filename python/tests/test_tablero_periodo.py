"""«Cómo amaneció» suma desde el 1 de noviembre y deja mirar el último mes, la última semana o hoy. Con el periodo cambian el número, su variación y su
color, y la pantalla tiene que seguir entrando entera. Las cuentas están en ``tests/js/tablero-periodo.test.mjs``; aquí, lo que se ve y se toca."""

from __future__ import annotations

import copy

import pytest
from test_tablero_maqueta import ENCIMADOS, _con_rojos_adentro, _se_salen
from test_tablero_pantallas import abre, sitio  # noqa: F401
from test_tablero_personal import dia_con_modelos, dia_real  # noqa: F401
from test_tablero_vivo import _en_sala

pytestmark = pytest.mark.browser
expect = pytest.importorskip("playwright.sync_api").expect

GUARDADO = "() => JSON.parse(localStorage.getItem('enso-tablero-preferencias-v1') || '{}').periodo"
DIAS = 63  # del 1 de noviembre al 2 de enero


def _con_historia(dia: dict) -> dict:
    """El dengue por semana y los cortes de agua por día desde noviembre: 9 semanas de 10 000 a 18 000 casos, y 40 cortes cada día."""
    dia = _con_rojos_adentro(copy.deepcopy(dia))
    todos = {i["id"]: i for i in dia["externo"]["indicadores"]}
    base = todos["dengue-se:PE"] | {"estado": "vigente", "motivo": None, "datosHasta": "2027-01-04T10:00:00Z"}
    semanas = {"desde": "2026-10-04", "dias": 7, "incompletos": 0, "valores": [5000] * 4 + [1000 * n for n in range(10, 19)], "haceUnAno": [5000] * 13}
    todos |= {f"{e}-se:PE": base | {"id": f"{e}-se:PE", "dimension": d, "valor": 18000, "serie": semanas}
              for e, d in {"dengue": "salud", "leptospirosis": "salud", "neumonias": "enfermedades"}.items()}
    todos["agua-cortes:PE"] = todos["agua-cortes:PE"] | {"estado": "vigente", "motivo": None, "acumula": {
        "nuevos": {"desde": "2026-11-01", "dias": 1, "valores": [40] * DIAS, "haceUnAno": [50] * DIAS}}}
    # 63 días, los últimos 44 con algún distrito en rojo: la tarjeta más larga, con lo de hoy al lado.
    cuentas = {"nuevos": [k % 2 for k in range(DIAS)], "rojos": [int(k >= DIAS - 44) for k in range(DIAS)]}
    todos["avisos-lluvia:PE"] = todos["agua-cortes:PE"] | {"id": "avisos-lluvia:PE", "dimension": "lluvia", "nombre": "Avisos de lluvia vigentes", "unidad": "avisos", "valor": 4, "denominador": None,
                                                           "nivel": None, "acumula": {c: {"desde": "2026-11-01", "dias": 1, "valores": v} for c, v in cuentas.items()}}
    dia["externo"]["indicadores"] = list(todos.values())
    return dia


def _numero(page, cual):
    return page.locator(f"[data-pantalla='1'] [data-kpi='{cual}']")


def test_la_primera_vez_abre_con_lo_que_suma_desde_noviembre_y_cada_boton_cambia_numero_y_variacion(abre, dia_real):  # noqa: F811
    page, _ = abre(_con_historia(dia_real), periodo=None)
    agua, dengue = _numero(page, "agua"), _numero(page, "dengue")
    expect(page.get_by_role("button", name="Desde el 1 nov")).to_have_attribute("aria-pressed", "true")
    expect(dengue.locator("> b")).to_have_text("126.000")  # 10 + 11 + … + 18
    expect(dengue).to_contain_text("+81.000 (+180 %) vs. 2025")
    expect(agua.locator("> b")).to_have_text("2520")
    expect(agua).to_contain_text("−630 (−20 %) vs. 2025")
    expect(_numero(page, "lluvia").locator("> b")).to_have_text("44")
    expect(_numero(page, "lluvia")).to_contain_text("con aviso naranja o rojo hoy")
    page.get_by_role("button", name="Última semana").click()
    expect(dengue.locator("> b")).to_have_text("18.000")
    expect(dengue).to_contain_text("+1000 (+6 %) vs. sem. antes")
    expect(agua.locator("> b")).to_have_text("280")
    page.get_by_role("button", name="Último mes").click()
    expect(dengue.locator("> b")).to_have_text("66.000")
    expect(dengue).to_contain_text("+16.000 (+32 %) vs. 4 sem. antes")


def test_lo_elegido_queda_al_volver_vale_en_indicadores_y_no_es_una_vista_personal(abre, dia_real):  # noqa: F811
    page, _ = abre(_con_historia(dia_real), periodo=None)
    page.get_by_role("button", name="Última semana").click()
    assert page.evaluate(GUARDADO) == "semana"
    page.reload()
    expect(page.get_by_role("button", name="Última semana")).to_have_attribute("aria-pressed", "true")
    expect(page.locator(".tb-personal")).to_have_count(0)
    page.get_by_role("link", name="Indicadores").click()
    hoja = page.locator("[data-pantalla='4']")
    expect(hoja).to_contain_text("18.000 en total")
    page.get_by_role("button", name="Desde el 1 nov").click()
    expect(hoja).to_contain_text("126.000 en total")


@pytest.mark.parametrize("periodo", ["temporada", "mes", "semana"])
@pytest.mark.parametrize("letra", ["browser", "browser_letras_anchas"])
@pytest.mark.parametrize("ancho, alto", [(1366, 768), (1920, 1080), (390, 844)])
def test_en_cada_periodo_nada_se_encima_ni_se_sale_y_la_pantalla_entra(abre, request, dia_con_modelos, periodo, letra, ancho, alto):  # noqa: F811
    page, _ = abre(_con_historia(dia_con_modelos), ancho=ancho, alto=alto, nav=request.getfixturevalue(letra), periodo=periodo)
    assert page.evaluate(ENCIMADOS) == [] and _se_salen(page, ancho, False) == []
    assert ancho < 640 or page.evaluate("document.documentElement.scrollHeight - innerHeight") <= 0


def test_en_la_sala_el_panel_dice_el_periodo_y_un_boton_pasa_al_siguiente(abre, dia_con_modelos):  # noqa: F811
    page, _ = abre(_con_historia(dia_con_modelos), ancho=1920, alto=1080, periodo=None)
    _en_sala(page)
    dice, dengue = page.locator("[data-seccion='afuera'] > header"), _numero(page, "dengue")
    expect(dice).to_contain_text("Desde el 1 nov")
    assert page.evaluate("document.documentElement.scrollHeight - innerHeight") <= 0
    page.get_by_role("button", name="Ver último mes").click()
    expect(dice).to_contain_text("Último mes")
    expect(dengue.locator("> b")).to_have_text("66.000")


def test_plegado_frente_externo_el_selector_sigue_a_la_vista(abre, dia_real):  # noqa: F811
    page, _ = abre(_con_historia(dia_real), periodo=None)
    page.locator("[data-seccion='afuera'] > header h2 button").click()
    expect(page.locator(".tb-cab [data-periodo='mes']")).to_be_visible()
    expect(page.locator("[data-periodo='mes']:visible")).to_have_count(1)
