"""«Cómo amaneció» suma desde el 1 de noviembre y deja mirar el último mes, la última semana o hoy. Con el periodo cambian el número, su variación y su
color, y la pantalla tiene que seguir entrando entera. Las cuentas están en ``tests/js/tablero-periodo.test.mjs``; aquí, lo que se ve y se toca."""

from __future__ import annotations

import copy
import gzip
import json
import re
from datetime import datetime, timezone
from pathlib import Path

import pytest
import test_tablero_pantallas
from test_tablero_maqueta import ENCIMADOS, MARCAS_ENCIMA, TAMANOS, _con_rojos_adentro, _se_salen
from test_tablero_pantallas import abre, sitio  # noqa: F401
from test_tablero_personal import dia_con_modelos, dia_real  # noqa: F401
from test_tablero_vivo import _en_sala

pytestmark = pytest.mark.browser
expect = pytest.importorskip("playwright.sync_api").expect

GUARDADO = "() => JSON.parse(localStorage.getItem('enso-tablero-preferencias-v1') || '{}').periodo"
DIA_29 = Path(__file__).parent / "fixtures/tablero/periodo/externo-20261229.json.gz"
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


def test_la_primera_vez_abre_con_el_total_y_cada_boton_cambia_la_parte_reciente(abre, dia_real):  # noqa: F811
    """El total no se mueve con el periodo: cambia la columna de la derecha, que dice qué parte es reciente."""
    page, _ = abre(_con_historia(dia_real), periodo=None)
    agua, lepto = _numero(page, "agua"), _numero(page, "leptospirosis")
    filas = lepto.locator(".tb-dos-f")
    expect(page.get_by_role("button", name="Total", exact=True)).to_have_attribute("aria-pressed", "true")
    expect(lepto.locator("> b")).to_have_text("126.000")  # 10 + 11 + … + 18
    expect(filas).to_have_text([re.compile(r"2 meses, .*: 116\.000, 92 % del total"), re.compile(r"1 semana, .*: 18\.000, 16 % de esos 2 meses; \+6 % frente a la semana anterior")])
    expect(agua.locator("> b")).to_have_text("2520")
    expect(agua.locator(".tb-dos-f").last).to_contain_text("280, 13 % de esos 2 meses; 0 % frente a la semana anterior")
    expect(_numero(page, "lluvia").locator("> b")).to_have_text("44")
    expect(_numero(page, "lluvia")).to_contain_text("con aviso naranja o rojo hoy")
    page.get_by_role("button", name="Última semana").click()
    expect(lepto.locator("> b")).to_have_text("126.000")
    expect(filas).to_have_text([re.compile(r"1 semana, .*: 18\.000, 14 % del total")])
    expect(agua.locator("> b")).to_have_text("2520")
    page.get_by_role("button", name="Último mes").click()
    expect(lepto.locator("> b")).to_have_text("126.000")
    expect(filas).to_have_text([re.compile(r"1 mes, .*: 66\.000, 52 % del total; \+32 %"), re.compile(r"1 semana, .*: 18\.000, 27 % de ese mes")])
    page.locator("[data-pantalla='1'] [data-lista='leptospirosis']").click()
    expect(page.locator("dialog[open]")).to_contain_text("El total y qué parte es reciente")
    expect(page.locator("dialog[open] .tb-de-donde").first).to_contain_text("66.000, 52 % del total")


def test_al_pie_del_tema_se_dice_en_cuantos_departamentos_esta_en_rojo(abre, dia_29):  # noqa: F811
    page, _ = abre(dia_29, ancho=1920, alto=1080, periodo="temporada", ahora=datetime(2026, 12, 29, 18, 20, tzinfo=timezone.utc))
    expect(page.locator(".tb-tema").first.locator(".tb-tema-mas.tb-de-cerca")).to_contain_text("diarrea, 5 dep.; hospitalizados por dengue")


def test_en_una_portatil_los_departamentos_en_rojo_estan_en_la_ventana_del_tema(abre, dia_29):  # noqa: F811
    """Con menos de 800 px de alto el pie del tema no se ve: lo dice la ventana que abre su botón."""
    page, _ = abre(dia_29, ancho=1366, alto=650, periodo="temporada", ahora=datetime(2026, 12, 29, 18, 20, tzinfo=timezone.utc))
    page.locator(".tb-tema").first.locator("[data-tema]").first.click()
    diarrea = page.locator("dialog[open] .tb-en-deptos", has_text="diarrea").first
    expect(diarrea.locator(".tb-sem-dep")).to_be_visible()
    expect(diarrea.locator(".tb-sem-dep")).to_contain_text("5 dep.")


def _con_lo_de_hoy(dia: dict) -> dict:
    """Las filas de la sala diaria del 29 de diciembre: lo que va hasta ese día, y cuántos confirmados."""
    todos = {i["id"]: i for i in dia["externo"]["indicadores"]}
    for e, total, firmes, semana in (("dengue", 125296, 57852, 7410), ("leptospirosis", 9497, 1330, 210)):
        base = {k: v for k, v in todos[f"{e}-se:PE"].items() if k != "serie"}
        nuevas = {"a-hoy": (f"Casos de {e} del 01/11 al 29/12, confirmados y probables: puede subir", total, None),
                  "a-hoy-confirmados": (f"Casos confirmados de {e} del 01/11 al 29/12", firmes, total),
                  "confirmados-se": (f"Casos confirmados de {e} de la SE 50, del 13/12 al 19/12", semana, base["valor"])}
        todos |= {f"{e}-{f}:PE": base | {"id": f"{e}-{f}:PE", "nombre": n, "valor": v, "denominador": d} for f, (n, v, d) in nuevas.items()}
    dia["externo"]["indicadores"] = list(todos.values())
    return dia


def test_hoy_suma_hasta_el_ultimo_dato_y_la_ventana_separa_confirmados_y_probables(abre, dia_29):  # noqa: F811
    page, _ = abre(_con_lo_de_hoy(dia_29), periodo="hoy", ahora=datetime(2026, 12, 29, 18, 20, tzinfo=timezone.utc))
    dengue = _numero(page, "dengue")
    expect(dengue.locator("> b")).to_have_text("125.296")
    expect(dengue).to_contain_text(re.compile(r"13–19\sdic: van 21\.620"))
    expect(dengue).to_contain_text(re.compile(r"1\snov–29\sdic; parcial"))
    expect(dengue).not_to_contain_text(re.compile("confirmad|probable"))
    page.locator("[data-pantalla='1'] [data-lista='dengue']").first.click()
    tipos = page.locator("dialog[open] table").first
    expect(tipos.locator("tbody tr").first).to_contain_text("57.852 (46 %)67.444 (54 %)125.296")
    expect(tipos.locator("tbody tr")).to_have_count(2)


#: Con la letra ancha de la CI, los datos del 29 de diciembre ya se pasaban antes de este cambio (38 y 43 px). Ahora se pasan menos, y no debe volver a crecer. En la sala, nada.
SE_PASABA = {(1366, 768, "browser_letras_anchas", "hoy"): 34, (1920, 1080, "browser_letras_anchas", "hoy"): 18}


#: El dengue del 29 de diciembre y lo que dice al pie su tema en la sala: en «Hoy», desde noviembre; en «Total», el año.
EN_LA_TARJETA = {"hoy": ("125.296", "Casos parciales desde el 1 nov, al 29 dic"), "temporada": ("207.064", "Muertes 2026")}


@pytest.mark.parametrize("periodo", ["hoy", "temporada"])
@pytest.mark.parametrize("letra", ["browser", "browser_letras_anchas"])
@pytest.mark.parametrize(("ancho", "alto", "sala"), [(1366, 768, False), (1366, 600, False), (1536, 730, False), (1920, 1080, False), (1920, 1080, True), (390, 844, False)])
def test_con_lo_que_va_hasta_hoy_la_pantalla_entra(abre, request, dia_29, ancho, alto, sala, letra, periodo):  # noqa: F811
    dengue, pie = EN_LA_TARJETA[periodo]
    page, _ = abre(_con_lo_de_hoy(dia_29), ancho=ancho, alto=alto, nav=request.getfixturevalue(letra), periodo=periodo, ahora=datetime(2026, 12, 29, 18, 20, tzinfo=timezone.utc))
    if sala:
        _en_sala(page)
        expect(page.locator(".tb-tema").first).to_contain_text(pie)
    expect(_numero(page, "dengue").locator("> b")).to_have_text(dengue)
    assert page.evaluate(ENCIMADOS) == [] and [x for x in _se_salen(page, ancho, sala) if x[0] != "ventana"] == []
    assert ancho < 640 or page.evaluate("document.documentElement.scrollHeight - innerHeight") <= (0 if sala else SE_PASABA.get((ancho, alto, letra, periodo), 0))


@pytest.mark.parametrize("ancho, alto, sala", [x for x in TAMANOS if x[1] != 600])  # a 600 px ya se tocaban en main: camas con su «i»
def test_en_hoy_las_marcas_de_los_demas_temas_no_tapan_nada(abre, dia_29, ancho, alto, sala):  # noqa: F811
    page, _ = abre(dia_29, ancho=ancho, alto=alto, ahora=datetime(2026, 12, 29, 18, 20, tzinfo=timezone.utc))
    if sala:
        _en_sala(page)
    visto = page.evaluate(MARCAS_ENCIMA)
    assert visto["marcas"] and visto["encima"] == []


def test_hoy_deja_las_enfermedades_en_cantidad(abre, dia_29):  # noqa: F811
    page, _ = abre(dia_29, periodo="hoy", ahora=datetime(2026, 12, 29, 18, 20, tzinfo=timezone.utc))
    expect(_numero(page, "dengue").locator("> b")).to_have_text("120.850")  # sin el total de hoy, la suma de sus semanas
    expect(page.locator(".tb-kpi-pct")).to_have_count(0)
    # Tocar la tarjeta abre el mapa por casos: una sola cifra de Lima, con su semana en la leyenda. La ventana dice la suya, que es otra.
    _numero(page, "dengue").click()
    mapa = page.locator("[data-seccion='mapa']")
    expect(mapa.locator(".tb-leyenda-m")).to_contain_text("Casos en la semana al 12 dic")
    expect(mapa.locator(".tb-lugares li").first).to_contain_text("6009 Lima")
    expect(mapa).not_to_contain_text("7218")
    page.locator("[data-pantalla='1'] [data-lista='dengue']").first.click()
    expect(page.locator("dialog[open] .tb-donde")).to_contain_text("7218 casos en la semana, del 13/12 al 19/12")


def test_el_mapa_del_dengue_cuenta_el_periodo_elegido(abre, dia_29):  # noqa: F811
    page, _ = abre(dia_29, periodo="temporada", ahora=datetime(2026, 12, 29, 18, 20, tzinfo=timezone.utc))
    mapa = page.locator("[data-seccion='mapa']")
    mapa.locator("[data-capa='enfermedades'], [data-capa='dengue']").first.click()
    primero = mapa.locator(".tb-lugares li").first
    for boton, casos in (("Último mes", "15.155"), ("Última semana", "6009"), ("Total", "27.304")):
        page.get_by_role("button", name=boton, exact=True).click()
        expect(primero).to_contain_text(re.compile(rf"{casos}\s*Lima"))
        expect(mapa.locator(".tb-leyenda-m")).to_contain_text(f"{casos}: Lima, donde hay más")
        assert page.evaluate(ENCIMADOS) == []


@pytest.mark.parametrize("tema", ["light", "dark"])
def test_el_mapa_del_dengue_deja_ver_que_departamento_tiene_mas(abre, dia_29, tema):  # noqa: F811
    """Con cortes fijos y todo en azules, Lima, con 6009 casos, tenía el mismo tono que otros. Ahora es la única de su color, con el borde grueso y su cifra."""
    page, _ = abre(dia_29, periodo="hoy", ahora=datetime(2026, 12, 29, 18, 20, tzinfo=timezone.utc))
    page.evaluate("t => { document.documentElement.dataset.theme = t; }", tema)
    mapa = page.locator("[data-seccion='mapa']")
    mapa.locator("[data-capa='enfermedades'], [data-capa='dengue']").first.click()
    lima = mapa.locator("path.tb-lider")
    expect(lima).to_have_count(1)
    expect(lima).to_have_attribute("data-depto", "15")
    expect(mapa.locator(".tb-lugares li").first).to_contain_text("Lima 28 % del país; +35 % vs. sem. antes")
    expect(mapa.locator(".tb-marca", has_text="6009")).to_have_count(1)
    expect(mapa.locator(".tb-leyenda-m")).to_contain_text("6009: Lima, donde hay más")
    tonos = mapa.locator("path[data-depto]").evaluate_all("l => Object.fromEntries(l.map(p => [p.dataset.depto, getComputedStyle(p).fill]))")
    assert [d for d, t in tonos.items() if t == tonos["15"]] == ["15"]
    assert page.evaluate(ENCIMADOS) == [] and page.evaluate("document.documentElement.scrollHeight - innerHeight") <= 0
    lima.click()
    expect(mapa.locator(".tb-mapa-l")).to_contain_text("6009 casos, 28 % del país; +35 % vs. sem. antes")
    mapa.get_by_role("button", name="Todo el Perú").click()
    expect(mapa.locator("header .tb-clave")).to_have_text("Dengue")
    mapa.get_by_role("button", name="Por habitante").click()
    expect(mapa.locator("path.tb-lider")).to_have_count(0)
    expect(mapa.get_by_role("button", name="Por habitante")).to_have_attribute("aria-pressed", "true")
    expect(mapa.locator(".tb-leyenda-m")).to_contain_text("Casos por 100 000 habitantes en la semana al 12 dic")
    expect(mapa.locator("header .tb-clave")).to_have_text("Dengue, por 100 000 habitantes")  # en un teléfono la leyenda queda fuera de la pantalla
    mapa.locator("path[data-depto='15']").click()
    expect(mapa.locator(".tb-mapa-l")).to_contain_text("(6009 en total)")
    # «Todo lo de Lima» y la ventana del tema cuentan la misma semana que el mapa, y la escriben.
    ventana = page.locator("dialog[open]")
    mapa.get_by_role("button", name="Todo lo de Lima").click()
    expect(ventana).to_contain_text("en la semana al 12 dic (6009 en total)")
    expect(ventana).to_contain_text("7218 casos, del 13/12 al 19/12, y entonces 10.256")  # contra su peor semana va la última que llegó, con su fecha
    page.keyboard.press("Escape")
    page.locator(".tb-tema").first.locator("[data-tema]").first.click()
    expect(ventana.locator(".tb-de-capas")).to_contain_text("en la semana al 12 dic (6009 en total)")
    # La tabla por tema dice lo mismo que la ventana que se abre desde ella; sin número, la trama y no el tono más bajo.
    page.keyboard.press("Escape")
    mapa.get_by_role("button", name="Todo el Perú").click()
    mapa.locator("[data-lugares]").click()
    expect(ventana).to_contain_text("En «Enfermedades», casos por 100 000 habitantes en la semana al 12 dic")
    expect(ventana.locator("tr", has=page.locator("[data-lugar='15']"))).to_contain_text("Dengue 51")
    ventana.locator("[data-lugar='23']").click()
    sin_numero = ventana.locator("p", has_text="sin número: menos de 5, oculto o no llegó").first
    expect(sin_numero.locator(".tb-cuadro")).to_have_class(re.compile("tb-m-sd"))
    # La lista de un departamento queda a la vista, sin las tablas del país delante.
    page.keyboard.press("Escape")
    page.get_by_role("button", name="Total", exact=True).click()
    page.locator("[data-pantalla='1'] [data-lista='dengue']").first.click()
    expect(ventana.locator("table")).not_to_have_count(1)
    ventana.locator("[data-lista='dengue:15']").first.click()
    expect(ventana.locator("table")).to_have_count(1)
    expect(ventana.locator(".tb-donde tbody tr").first).to_be_in_viewport()


@pytest.mark.parametrize("letra", ["browser", "browser_letras_anchas"])
def test_en_la_sala_va_el_cambio_de_la_semana_y_no_alarga_la_pantalla(abre, request, dia_29, letra):  # noqa: F811
    """Con una letra ancha, la de GitHub, la sala ya se pasaba 33 px con los datos de ese día. Aquí se compara con la misma tarjeta sin sus cambios: no puede ser más alta."""
    page, _ = abre(dia_29, ancho=1920, alto=1080, nav=request.getfixturevalue(letra), periodo="temporada", ahora=datetime(2026, 12, 29, 18, 20, tzinfo=timezone.utc))
    _en_sala(page)
    semana = _numero(page, "dengue").locator(".tb-dos-f").last
    expect(semana).to_contain_text("6–12 dic: 21.590, 18 % de esos 2 meses; +11 % frente a la semana anterior")
    expect(semana.locator("> i")).to_have_text("▲")
    sobra, antes = "document.documentElement.scrollHeight - innerHeight", page.evaluate("document.documentElement.scrollHeight - innerHeight")
    assert page.evaluate(ENCIMADOS) == []
    assert page.locator("[data-seccion='mapa'] .tb-iconos .tb-senal").first.bounding_box()["width"] > 5, "la sala dibuja los íconos que nombra su leyenda"
    page.evaluate("document.querySelectorAll('.tb-dos').forEach(e => e.remove())")
    assert antes <= max(0, page.evaluate(sobra))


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
    page.get_by_role("button", name="Total", exact=True).click()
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
    expect(dice).to_contain_text("Total")
    assert page.evaluate("document.documentElement.scrollHeight - innerHeight") <= 0
    page.get_by_role("button", name="Ver último mes").click()
    expect(dice).to_contain_text("Último mes")
    expect(dengue.locator(".tb-dos-f").first).to_contain_text("66.000")


def test_plegado_frente_externo_el_selector_sigue_a_la_vista(abre, dia_real):  # noqa: F811
    page, _ = abre(_con_historia(dia_real), periodo=None)
    page.locator("[data-seccion='afuera'] > header h2 button").click()
    expect(page.locator(".tb-cab [data-periodo='mes']")).to_be_visible()
    expect(page.locator("[data-periodo='mes']:visible")).to_have_count(1)


@pytest.fixture
def dia_29(dia_real, monkeypatch) -> dict:  # noqa: F811
    """El documento del 29 de diciembre a la 1:12 p. m., con sus nombres y sus cifras largas, a su hora. Se le agrega la fila de avisos de lluvia, que llega después.
    Con los datos inventados todo entraba, y con este la portátil se pasaba 53 px."""
    monkeypatch.setitem(test_tablero_pantallas.CABECERAS, "Date", "Tue, 29 Dec 2026 18:20:00 GMT")
    dia = copy.deepcopy(dia_real)
    dia["externo"] = json.loads(gzip.decompress(DIA_29.read_bytes()))
    base = next(i for i in dia["externo"]["indicadores"] if i["id"] == "agua-cortes:PE")
    cuentas = {"nuevos": [int(k % 4 < 3) for k in range(58)], "rojos": [int(k >= 14) for k in range(58)]}
    dia["externo"]["indicadores"].append({**base, "id": "avisos-lluvia:PE", "dimension": "lluvia", "nombre": "Avisos de lluvia vigentes", "unidad": "avisos", "valor": 4, "denominador": None,
                                          "nivel": None, "acumula": {c: {"desde": "2026-11-01", "dias": 1, "valores": v} for c, v in cuentas.items()}})
    return dia


@pytest.mark.parametrize("periodo", ["temporada", "mes", "semana"])
@pytest.mark.parametrize(("ancho", "alto", "letra"), [*((a, h, x) for a, h in ((1366, 600), (1366, 768), (1536, 730)) for x in ("browser", "browser_letras_anchas")), (1920, 1080, "browser")])
def test_con_un_dia_de_verdad_la_pantalla_entra_en_cada_periodo(abre, request, dia_29, ancho, alto, letra, periodo):  # noqa: F811
    page, _ = abre(dia_29, ancho=ancho, alto=alto, nav=request.getfixturevalue(letra), periodo=periodo, ahora=datetime(2026, 12, 29, 18, 20, tzinfo=timezone.utc))
    expect(_numero(page, "lluvia")).to_contain_text("con aviso naranja o rojo hoy")
    assert page.evaluate("document.documentElement.scrollHeight - innerHeight") <= 0
    assert _se_salen(page, ancho, False) == [] and page.evaluate(ENCIMADOS) == []


@pytest.mark.parametrize("periodo", ["hoy", "temporada"])
@pytest.mark.parametrize("letra", ["browser", "browser_letras_anchas"])
def test_la_luz_en_grande_entra_en_la_sala_con_un_dia_de_verdad(abre, request, dia_29, letra, periodo):  # noqa: F811
    page, _ = abre(dia_29, ancho=1920, alto=1080, nav=request.getfixturevalue(letra), periodo=periodo, ahora=datetime(2026, 12, 29, 18, 20, tzinfo=timezone.utc))
    _en_sala(page)
    tarjeta = page.locator(".tb-tema", has=page.locator("[data-tema=servicios]"))
    dice = {"hoy": r"9\s+cortes de luz", "temporada": r"710\s+registros de luz"}[periodo]
    assert re.search(dice, tarjeta.locator(".tb-kpi [data-kpi=luz]").inner_text(), re.I), "710 registros no son 710 cortes: 65 son de una falla"
    for nombre in ("Alimentos", "Papa", "Energía"):
        assert tarjeta.get_by_text(nombre, exact=True).last.is_visible(), nombre
    assert page.evaluate("document.documentElement.scrollHeight - innerHeight") <= 0


def test_en_una_pantalla_alta_los_renglones_tambien_dicen_cuanto_cambio(abre, dia_29):  # noqa: F811
    """Allí se decía «7302 t al día, en promedio; · al 26 dic», sin el cambio."""
    page, _ = abre(dia_29, ancho=1920, alto=1080, periodo="semana", ahora=datetime(2026, 12, 29, 18, 20, tzinfo=timezone.utc))
    alimentos, papa = (t.replace("\xa0", " ").strip() for t in page.locator(".tb-en-linea .tb-breve").filter(visible=True).all_inner_texts())
    luz = page.locator(".tb-kpi [data-kpi=luz]").inner_text().replace("\xa0", " ")
    assert "220, 31 % del total; −4 % frente a la semana anterior" in luz and "65 de una falla" in luz, luz
    assert alimentos == "+5 % vs. sem. antes"
    assert papa == "+55 % vs. sem. antes"


def _atrasa(dia: dict, prefijo: str, motivo: str, hasta: str = "2026-12-24T11:00:00Z") -> dict:
    """El día con los indicadores de un prefijo atrasados, como los deja el recolector cuando su fuente se calla."""
    dia = copy.deepcopy(dia)
    for i in dia["externo"]["indicadores"]:
        if i["id"].startswith(prefijo):
            i.update(estado="atrasado", motivo=motivo, datosHasta=hasta)
    return dia


@pytest.mark.parametrize(("ancho", "alto", "periodo", "dice"), [
    (1366, 600, "hoy", r"S/ 4,28\s+\(atrasado, 24 dic\)"), (1366, 600, "semana", r"S/ 4,28\s+\(atrasado, 24 dic\)"), (1366, 768, "hoy", r"S/ 4,28\s+\(atrasado, 24 dic\)"),
    (1920, 1080, "hoy", r"S/ 4,28.*24 dic"), (390, 844, "hoy", r"S/ 4,28.*24 dic")])
def test_un_precio_atrasado_lo_dice_en_cualquier_pantalla(abre, dia_29, ancho, alto, periodo, dice):  # noqa: F811
    """En una ventana baja quedaba «Papa: S/ 4,28», y un precio de hace cinco días pasaba por el de hoy."""
    page, _ = abre(_atrasa(dia_29, "precio-papa", "No llegó un dato más nuevo"), ancho=ancho, alto=alto, periodo=periodo, ahora=datetime(2026, 12, 29, 18, 20, tzinfo=timezone.utc))
    renglon = page.locator(".tb-en-linea button[data-lista=papa]")
    visto = renglon.evaluate("(b) => [...b.querySelectorAll('.tb-entero, .tb-breve')].filter((e) => getComputedStyle(e).display !== 'none' && e.getBoundingClientRect().width > 2).map((e) => e.innerText).join(' ')")
    assert re.search(dice, f"{renglon.locator('b').inner_text()} {visto}".replace("\xa0", " "), re.S), visto


@pytest.mark.parametrize(("motivo", "tarjeta"), [("Copia del 28/12: Osinergmin no respondió", "es una copia"), ("No llegó un dato más nuevo", "No llegó un dato más nuevo")])
def test_la_ventana_de_la_luz_dice_por_que_no_es_de_hoy(abre, dia_29, motivo, tarjeta):  # noqa: F811
    page, _ = abre(_atrasa(dia_29, "luz-", motivo), ahora=datetime(2026, 12, 29, 18, 20, tzinfo=timezone.utc))
    expect(page.locator(".tb-kpi [data-kpi=luz]")).to_contain_text(tarjeta)
    page.locator(".tb-kpi .tb-i[data-lista=luz]").click()
    expect(page.locator("#detalle")).to_contain_text(motivo)


def test_la_ventana_de_la_luz_dice_por_que_es_un_minimo(abre, dia_29):  # noqa: F811
    page, _ = abre(dia_29, ahora=datetime(2026, 12, 29, 18, 20, tzinfo=timezone.utc))
    page.locator(".tb-kpi .tb-i[data-lista=luz]").click()
    expect(page.locator("#detalle")).to_contain_text("las empresas registran tarde: puede haber más")


def test_al_abrir_el_tema_el_cambio_de_la_luz_sale_una_vez(abre, dia_29):  # noqa: F811
    page, _ = abre(dia_29, periodo="semana", ahora=datetime(2026, 12, 29, 18, 20, tzinfo=timezone.utc))
    page.locator("[data-tema=servicios]").first.click()
    texto = page.locator("#detalle .tb-kpi", has=page.locator("[data-kpi=luz]")).inner_text().replace("\xa0", " ")
    assert texto.count("frente a la semana anterior") == 1 and "22–28 dic" in texto, texto


def test_lo_que_sigue_sin_retorno_va_en_un_renglon_con_la_letra_ancha(abre, dia_29, browser_letras_anchas):  # noqa: F811
    """«sin retorno confirmado» partía en dos: a 1366 × 768 la pantalla crecía 7 px, y solo lo vio la CI."""
    page, _ = abre(dia_29, nav=browser_letras_anchas, ahora=datetime(2026, 12, 29, 18, 20, tzinfo=timezone.utc))
    dice = page.locator(".tb-kpi [data-kpi=luz] small").first
    assert "En total, 2" in dice.inner_text().replace("\xa0", " ")
    renglones = dice.evaluate("(e) => { const r = document.createRange(); r.selectNodeContents(e); return new Set([...r.getClientRects()].map((c) => Math.round(c.top))).size; }")
    assert renglones == 1, dice.inner_text()


def test_el_mapa_y_su_lista_siguen_al_periodo_y_lo_que_no_cambia_dice_hoy(abre, dia_real):  # noqa: F811
    dia = _con_historia(dia_real)
    agua = next(i for i in dia["externo"]["indicadores"] if i["id"] == "agua-cortes:PE")
    agua["acumula"]["nuevos"]["deptos"] = {"desde": "2026-11-01", "son": {"15": [30] * DIAS, "20": [10] * DIAS}}
    next(i for i in dia["externo"]["indicadores"] if i["id"] == "rio-umbral:PE").pop("altos")  # el robot todavía no los anotó
    page, _ = abre(dia, periodo="temporada")
    mapa = page.locator("[data-seccion='mapa']")
    _numero(page, "agua").click()
    lista = mapa.locator(".tb-lugares li")
    expect(lista).to_have_text([re.compile(r"1890\s*Lima"), re.compile(r"630\s*Piura")])
    expect(mapa).to_contain_text("Color, agua hoy:")
    page.get_by_role("button", name="Última semana").click()
    expect(lista).to_have_text([re.compile(r"210\s*Lima"), re.compile(r"70\s*Piura")])
    expect(_numero(page, "rios").locator(".tb-de-hoy")).to_have_text("Hoy")
    expect(_numero(page, "rios").locator(".tb-que")).to_have_text("estación de río")
    page.get_by_role("button", name="Hoy", exact=True).click()
    expect(mapa.locator(".tb-pines")).to_be_visible()
    expect(page.locator(".tb-de-hoy")).to_have_count(0)
    expect(mapa).not_to_contain_text("Color, agua hoy:")


@pytest.mark.parametrize("periodo", ["hoy", "temporada", "semana"])
@pytest.mark.parametrize(("ancho", "alto"), [(1366, 768), (1920, 1080)])
def test_la_tarjeta_dice_hasta_que_dia_se_compara_una_enfermedad(abre, dia_29, ancho, alto, periodo):  # noqa: F811
    """El 29 de diciembre, sin «al 12», «+39 % vs. 2 sem. antes» se leía como lo de la última semana: lo comparado termina 17 días antes."""
    page, _ = abre(_con_lo_de_hoy(dia_29), ancho=ancho, alto=alto, periodo=periodo, ahora=datetime(2026, 12, 29, 18, 20, tzinfo=timezone.utc))
    dengue = _numero(page, "dengue")
    if periodo == "hoy":
        expect(dengue.locator(".tb-al")).to_be_visible()
        assert re.search(r"% vs\. (?:2 )?sem\. antes,? al 12\b", dengue.locator(".tb-corre-v").inner_text().replace("\xa0", " "))
    else:
        expect(dengue.locator(".tb-dos-f").last).to_have_attribute("title", re.compile("^1 semana, 6–12 dic: "))


def _con_altos(dia):
    """Lo que el robot anota desde el 18 de diciembre: 25 ríos y 797 distritos."""
    for id_, deptos in (("rio-umbral:PE", {"20": 21, "24": 4}), ("quebradas-distritos:PE", {"02": 119, "20": 678})):
        uno = {"valor": sum(deptos.values()), "rojos": 12, "desde": "2026-12-18", "hasta": "2026-12-29", "deptos": deptos}
        next(i for i in dia["externo"]["indicadores"] if i["id"] == id_)["altos"] = {p: uno for p in ("temporada", "mes", "semana")}
    return dia


@pytest.mark.parametrize("letra", ["browser", "browser_letras_anchas"])
@pytest.mark.parametrize(("ancho", "alto"), [(1366, 768), (1920, 1080), (390, 844)])
def test_los_rios_y_los_avisos_de_huaico_del_periodo_caben_y_van_al_mapa(abre, request, dia_29, ancho, alto, letra):  # noqa: F811
    page, _ = abre(_con_altos(dia_29), ancho=ancho, alto=alto, nav=request.getfixturevalue(letra), periodo="temporada", ahora=datetime(2026, 12, 29, 18, 20, tzinfo=timezone.utc))
    expect(_numero(page, "rios")).to_contain_text("12 llegaron a rojo y 13, a naranja; desde 18 dic")
    expect(_numero(page, "quebradas")).to_contain_text("12 rojo, 785 naranja; desde 18 dic")
    expect(page.locator(".tb-de-hoy")).to_have_count(0)
    assert page.evaluate(ENCIMADOS) == [] and [x for x in _se_salen(page, ancho, False) if x[0] != "ventana"] == []
    assert ancho < 640 or page.evaluate("document.documentElement.scrollHeight - innerHeight") <= 0
    _numero(page, "quebradas").click()
    expect(page.locator("[data-seccion='mapa'] .tb-lugares li")).to_have_text([re.compile(r"678\s*Piura"), re.compile(r"119\s*Áncash")])
