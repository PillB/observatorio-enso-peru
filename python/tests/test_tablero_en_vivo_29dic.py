"""Lo que se halló al mirar el Tablero publicado el 29 de diciembre de 2026, con los datos de ese día, en portátil, teléfono y sala.
Cada prueba falla con la página de esa mañana."""

from __future__ import annotations

import copy

import pytest
from test_tablero_maqueta import ENCIMADOS, _con_rojos_adentro, _con_semanas, _se_salen
from test_tablero_pantallas import abre, sitio  # noqa: F401
from test_tablero_personal import dia_con_modelos, dia_real  # noqa: F401
from test_tablero_vivo import CHICAS, _en_sala

pytestmark = pytest.mark.browser

ESPERA = 400  # más de lo que la explicación tarda en cerrarse


def _ventana(page, tarjeta) -> str:
    tarjeta.locator(".tb-i").click()
    texto = page.locator("#detalle").inner_text()
    page.keyboard.press("Escape")
    return texto


def test_la_ventana_de_un_numero_con_aviso_oficial_dice_de_quien_es_el_color(abre, dia_con_modelos):  # noqa: F811
    """La luz roja del SENAMHI abría una ventana que decía «El equipo no tiene un corte para este número»."""
    page, _ = abre(dia_con_modelos)
    vistos = set()
    for tarjeta in page.locator("[data-seccion='afuera'] .tb-kpi:has(.tb-lz .tb-luz):has(.tb-i)", has_text="aviso oficial").all():
        color, ventana = tarjeta.locator(".tb-lz").text_content().split(",")[0].strip().lower(), _ventana(page, tarjeta)
        vistos.add(tarjeta.locator(".tb-num").get_attribute("data-kpi"))
        assert all(x in ventana for x in ("Aviso oficial", f": {color}", "Quién lo dice", "SENAMHI"))
        assert "no tiene un nivel de alerta" not in ventana
    assert {"lluvia", "rios"} <= vistos


def test_un_numero_sin_color_de_nadie_sigue_diciendo_que_no_tiene_corte(abre, dia_con_modelos):  # noqa: F811
    page, _ = abre(_con_rojos_adentro(dia_con_modelos))
    tarjeta = page.locator(".tb-kpi:has([data-kpi='victimas-huaicos'])")
    assert tarjeta.locator(".tb-lz .tb-luz").count() == 0
    assert "no tiene un nivel de alerta" in _ventana(page, tarjeta)


def test_la_explicacion_de_un_numero_no_tapa_las_listas_de_los_demas(abre):  # noqa: F811
    """Con el mouse en la «i» seguía abierta la explicación del número, encima de las «i» de abajo."""
    page, _ = abre()
    globo = page.locator("#explica")
    page.locator("[data-kpi='rios']").hover()
    assert globo.is_visible(), "sobre el número sí se explica"
    page.locator(".tb-i[data-lista='rios']").hover()
    page.clock.run_for(ESPERA)
    assert globo.is_hidden()


def test_en_la_sala_los_agravantes_se_nombran_y_no_queda_un_titulo_solo(abre, dia_con_modelos):  # noqa: F811
    page, _ = abre(dia_con_modelos, "#/viene", ancho=1920, alto=1080)
    nombres = page.locator(".tb-agrava + dl dt").all_inner_texts()
    assert nombres
    _en_sala(page)
    panel = page.locator("[data-seccion='previstos']").inner_text()
    renglon = next(x for x in panel.splitlines() if x.startswith("Agravantes"))
    assert all(n in renglon for n in nombres)
    assert page.evaluate(CHICAS) == [] and _se_salen(page, 1920, True) == []


def _callado(dia: dict) -> dict:
    """El robot de lo de afuera, detenido desde hace nueve horas: sale un aviso encima de las tres columnas."""
    dia = _con_semanas(_con_rojos_adentro(copy.deepcopy(dia)))
    dia["externo"]["generadoEn"] = "2027-01-04T03:10:00Z"
    return dia


@pytest.mark.parametrize("letra", ["browser", "browser_letras_anchas"])
@pytest.mark.parametrize("ruta", ["", "#/viene"])
@pytest.mark.parametrize(("ancho", "alto", "sala"), [(1366, 768, False), (1366, 625, False), (1920, 1080, True)])
def test_con_el_aviso_de_que_el_robot_callo_la_pantalla_entra(abre, request, dia_con_modelos, letra, ruta, ancho, alto, sala):  # noqa: F811
    page, _ = abre(_callado(dia_con_modelos), ruta, ancho=ancho, alto=alto, nav=request.getfixturevalue(letra))
    if sala:
        _en_sala(page)
    assert "no se actualizan desde hace 9 h" in page.locator(".tb-avisos").inner_text()
    assert page.evaluate("document.documentElement.scrollHeight - innerHeight") <= 0
    assert _se_salen(page, ancho, sala) == [] and page.evaluate(ENCIMADOS) == []


FICHA = """() => [...document.querySelectorAll('.tb-hoja:not([hidden]) .tb-lugares-t')].flatMap((t) => [...t.querySelectorAll('tbody tr')].filter((r) => r.getClientRects().length).slice(0, 12)
  .map((r) => [Math.max(...[...r.querySelectorAll('td, th, a')].map((e) => e.getBoundingClientRect().right)) - innerWidth, r.children[2].getBoundingClientRect().width / innerWidth, r.querySelector('a, td:last-child').getBoundingClientRect().width]))"""


@pytest.mark.parametrize("tema", ["lluvia", "agua", "salud", "enfermedades"])
def test_en_el_telefono_cada_lugar_del_detalle_entra_con_su_fuente(abre, dia_con_modelos, tema):  # noqa: F811
    """Con cinco columnas, «Qué dice» medía 55 px y la fuente quedaba fuera de la pantalla."""
    page, _ = abre(dia_con_modelos, f"#/detalle/{tema}", ancho=390, alto=844)
    filas = page.evaluate(FICHA)
    assert filas, "hay filas que medir"
    assert all(sale <= 0 and dice > 0.7 and fuente > 0 for sale, dice, fuente in filas), filas
