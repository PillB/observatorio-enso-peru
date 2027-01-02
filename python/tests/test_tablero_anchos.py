"""Cambiar el ancho de las secciones de «Cómo amaneció»: el borde, las vistas listas y que nada se corte. Las cuentas, en ``tablero-anchos.test.mjs``."""

from __future__ import annotations

import copy
import json
import re
import subprocess
from pathlib import Path

import pytest
from test_geo_console import _need_node
from test_tablero_pantallas import abre, firefox, sitio, webkit  # noqa: F401
from test_tablero_personal import _abre_ventana, _guardada, _llega, _pon, _vista, dia_real  # noqa: F401
from test_tablero_vivo import _en_sala

expect = pytest.importorskip("playwright.sync_api").expect
ANCHOS = "() => Object.fromEntries([...document.querySelectorAll('.tb-p1 .tb-panel')].map((e) => [e.dataset.seccion, e.getBoundingClientRect().width]))"
#: Texto que se sale de su sección, sin contar lo que se esconde a propósito para el lector de pantalla ni lo que se alcanza corriendo su tabla de lado.
SALIDOS = """() => [...document.querySelectorAll('.tb-p1 .tb-panel')].flatMap((p) => { const r = p.getBoundingClientRect();
  return [...p.querySelectorAll('*')].filter((e) => !e.closest('.visually-hidden, svg') && ![...function* () { for (let c = e.parentElement; c && c !== p; c = c.parentElement) yield c; }()].some((c) => ['auto', 'scroll'].includes(getComputedStyle(c).overflowX) && c.getBoundingClientRect().right <= r.right + 1) && e.getClientRects().length && (e.getBoundingClientRect().right > r.right + 1 || e.getBoundingClientRect().left < r.left - 9)).map((e) => `${p.dataset.seccion}: ${e.className || e.tagName}`); })"""


@pytest.mark.parametrize("cual", ["tablero-anchos", "tablero-fuera-de-vista"])
def test_la_logica_con_node(cual):
    archivo = Path(__file__).parent / "js" / f"{cual}.test.mjs"
    r = subprocess.run([_need_node(), "--test", str(archivo)], capture_output=True, text=True, timeout=120)
    assert r.returncode == 0, r.stdout[-6000:] + r.stderr[-2000:]
    assert "# fail 0" in r.stdout and "# skipped 0" in r.stdout


def _arrastra(page, cual: str, dx: int, suelta: bool = True):
    c = page.locator(f"[data-borde='{cual}']").bounding_box()
    x, y = c["x"] + c["width"] / 2, c["y"] + c["height"] / 2
    page.mouse.move(x, y)
    page.mouse.down()
    page.mouse.move(x + dx, y, steps=6)
    if suelta:
        page.mouse.up()


@pytest.mark.browser
def test_arrastrar_el_borde_da_ancho_a_una_y_se_lo_quita_a_su_vecina_y_queda_al_recargar(abre, dia_real):  # noqa: F811
    page, _ = abre(dia_real)
    antes = page.evaluate(ANCHOS)
    _arrastra(page, "afuera:mapa", 60)
    luego = page.evaluate(ANCHOS)
    assert 40 < luego["afuera"] - antes["afuera"] < 80 and luego["mapa"] < antes["mapa"] - 40
    assert abs(luego["adentro"] - antes["adentro"]) < 15
    page.reload()
    expect(page.locator("[data-borde='afuera:mapa']")).to_be_visible()
    assert page.evaluate(ANCHOS) == pytest.approx(luego, abs=1)
    page.locator("[data-borde='afuera:mapa']").dblclick()
    assert page.evaluate(ANCHOS) == pytest.approx(antes, abs=1), "doble clic, el normal"


@pytest.mark.browser
def test_escape_deja_el_ancho_como_estaba_y_no_guarda(abre, dia_real):  # noqa: F811
    page, _ = abre(dia_real, periodo=None)
    antes = page.evaluate(ANCHOS)
    _arrastra(page, "afuera:mapa", 60, suelta=False)
    assert page.evaluate(ANCHOS)["afuera"] > antes["afuera"] + 30
    page.keyboard.press("Escape")
    page.mouse.up()
    assert page.evaluate(ANCHOS) == pytest.approx(antes, abs=1)
    assert page.evaluate("() => localStorage.getItem('enso-tablero-preferencias-v1')") is None


@pytest.mark.browser
def test_con_el_teclado_cada_flecha_mueve_lo_mismo_no_se_pierde_el_foco_y_enter_pliega(abre, dia_real):  # noqa: F811
    page, _ = abre(dia_real)
    borde = page.locator("[data-borde='mapa:adentro']")
    borde.focus()
    valores = []
    for tecla in ("ArrowLeft", "ArrowLeft", "ArrowRight", "ArrowRight"):
        page.keyboard.press(tecla)
        valores.append(int(borde.get_attribute("aria-valuenow")))
        expect(borde).to_be_focused()
    assert valores[0] - valores[1] == 2 and valores[2] == valores[0] and valores[3] - valores[2] == 2, valores
    page.keyboard.press("Enter")
    expect(page.locator("[data-pliega='mapa']")).to_have_attribute("aria-expanded", "false")
    expect(page.locator("[data-pliega='mapa']")).to_be_focused()


@pytest.mark.browser
def test_sin_arrastrar_se_llega_a_lo_mismo_y_una_vista_lista_da_casi_todo_el_ancho(abre, dia_real):  # noqa: F811
    page, _ = abre(dia_real)
    ventana = _abre_ventana(page)
    antes = page.evaluate(ANCHOS)
    ventana.locator("[data-ensancha='afuera:5']").click()
    assert page.evaluate(ANCHOS)["afuera"] > antes["afuera"] + 30
    for reparto, sola in (("externo", "afuera"), ("mapa", "mapa"), ("interno", "adentro")):
        ventana.locator(f"[data-reparto='{reparto}']").check()
        assert page.evaluate(ANCHOS)[sola] > 1366 * 0.88
    expect(ventana.locator("[data-casilla='plegadas:adentro']")).to_be_disabled()
    ventana.locator("[data-siempre]").click()
    assert page.evaluate(ANCHOS) == pytest.approx(antes, abs=1)


@pytest.mark.browser
def test_plegada_frente_externo_sigue_diciendo_su_peor_color(abre, dia_real):  # noqa: F811
    page, _ = abre(dia_real)
    for plegadas in (["afuera"], ["afuera", "adentro"]):
        _pon(page, _vista(plegadas=plegadas))
        expect(page.locator("[data-seccion='afuera'] .tb-peor")).to_be_visible()
        expect(page.locator("[data-seccion='afuera'] .tb-peor")).to_contain_text("Rojo")
        expect(page.locator("[data-seccion='afuera'] .tb-peor")).to_contain_text("2 temas")


@pytest.mark.browser
@pytest.mark.parametrize("ancho, alto", [(1366, 768), (1920, 1080), (1100, 768)])
def test_con_ningun_ancho_se_corta_ni_se_sale_un_texto(abre, dia_real, ancho, alto):  # noqa: F811
    page, _ = abre(dia_real, ancho=ancho, alto=alto)
    casos = [{"anchos": {"afuera": a, "mapa": m, "adentro": d}} for a, m, d in ((57, 28, 15), (34, 51, 15), (34, 28, 38), (46, 34, 20), (5, 5, 100))] + [{"diseno": d, "anchos": {"afuera": 34, "mapa": 28, "adentro": 38}} for d in ("tira", "matriz")] + [{"anchos": {"afuera": 34, "adentro": 66}}]
    casos += [{"plegadas": p} for p in (["afuera"], ["adentro"], ["mapa"], ["afuera", "mapa"], ["mapa", "adentro"], ["afuera", "adentro"])]
    malos = {}
    for caso in casos:
        _pon(page, _vista(**caso))
        salen = page.evaluate(SALIDOS)
        libre = page.evaluate("() => { const l = [...document.querySelectorAll('.tb-p1 .tb-panel')].map((e) => e.getBoundingClientRect().right); return innerWidth - Math.max(...l); }")
        if libre > 40:
            salen.append(f"sobran {libre:.0f} px sin usar")
        if salen or page.evaluate("() => document.documentElement.scrollWidth > innerWidth"):
            malos[str(caso)] = salen[:6]
    assert malos == {}


@pytest.mark.browser
def test_la_sala_y_un_telefono_no_siguen_los_anchos(abre, dia_real):  # noqa: F811
    page, _ = abre(dia_real)
    _pon(page, _vista(anchos={"afuera": 34, "mapa": 51, "adentro": 15}))
    _en_sala(page)
    assert page.locator("[data-borde]").count() == 0
    sala = page.evaluate(ANCHOS)
    assert sala["afuera"] > sala["mapa"], "la sala es de todos: va como siempre"
    otra, _ = abre(dia_real, ancho=390, alto=844)
    _pon(otra, _vista(anchos={"afuera": 34, "mapa": 51, "adentro": 15}))
    assert len({round(w) for w in otra.evaluate(ANCHOS).values() if w}) == 1
    expect(otra.locator("[data-borde]").first).to_be_hidden()


@pytest.mark.browser
def test_si_la_pantalla_se_redibuja_al_arrastrar_el_borde_no_queda_pegado_al_puntero(abre, dia_real):  # noqa: F811
    """El borde que se tomó desaparece y se suelta fuera de la hoja: la página nunca recibe ese «soltar»."""
    page, _ = abre(dia_real)
    antes = page.evaluate(ANCHOS)
    _arrastra(page, "afuera:mapa", 40, suelta=False)
    page.evaluate("() => { const b = document.querySelector('[data-borde=\"afuera:mapa\"]'); b.replaceWith(b.cloneNode(true)); }")
    page.mouse.move(700, 20)
    page.mouse.up()
    page.mouse.move(700, 400)
    queda = page.evaluate(ANCHOS)
    assert queda["afuera"] > antes["afuera"] + 20, "lo que ya se había movido se guarda"
    page.mouse.move(900, 420, steps=4)
    assert page.evaluate(ANCHOS) == pytest.approx(queda, abs=1), "sin botón apretado no se mueve nada"
    assert _guardada(page)["anchos"]


TODOS_PROMEDIO = {t: {"metodo": "promedio", "pesos": {}} for t in ("enfermedades", "inundacion", "huaicos", "servicios", "sanitario")}


@pytest.mark.browser
def test_plegado_frente_externo_no_calla_un_rojo_tapado_ni_el_estado_de_el_nino(abre, dia_real):  # noqa: F811
    page, _ = abre(dia_real)
    _pon(page, _vista(niveles=TODOS_PROMEDIO))
    assert page.locator(".tb-tapado").count() >= 1, "abierta, la tarjeta lo dice"
    for plegadas in (["afuera"], ["afuera", "adentro"]):
        _pon(page, _vista(plegadas=plegadas, niveles=TODOS_PROMEDIO))
        tira = page.locator("[data-seccion='afuera']")
        assert "Rojo sin reflejar: 1 tema" in tira.inner_text(), tira.inner_text()
        assert "ENFEN" in tira.inner_text() and "El Niño Costero" in tira.inner_text()


@pytest.mark.browser
def test_plegado_y_sin_datos_no_parece_que_todo_esta_en_calma(abre, dia_real):  # noqa: F811
    dia = copy.deepcopy(dia_real)
    dia["externo"]["indicadores"] = []
    page, _ = abre(dia)
    for plegadas in (["afuera"], ["afuera", "adentro"]):
        _pon(page, _vista(plegadas=plegadas))
        expect(page.locator("[data-seccion='afuera'] .tb-peor")).to_contain_text("Falta dato: 5 temas")


@pytest.mark.browser
def test_en_un_diseno_con_los_temas_arriba_el_ancho_se_reparte_solo_entre_las_de_abajo(abre, dia_real):  # noqa: F811
    page, _ = abre(dia_real)
    _pon(page, _vista(diseno="tira"))
    ventana, antes = _abre_ventana(page), page.evaluate(ANCHOS)
    assert ventana.locator("[data-ensancha^='afuera']").count() == 0, "va sola en su renglón"
    ventana.locator("[data-ensancha='mapa:5']").click()
    luego = page.evaluate(ANCHOS)
    assert luego["mapa"] > antes["mapa"] + 20 and luego["adentro"] < antes["adentro"] - 20
    assert luego["afuera"] == pytest.approx(antes["afuera"], abs=1)


@pytest.mark.browser
def test_la_primera_flecha_mueve_dos_y_volver_deja_la_vista_de_siempre(abre, dia_real):  # noqa: F811
    page, _ = abre(dia_real, periodo=None)
    borde = page.locator("[data-borde='afuera:mapa']")
    borde.focus()
    page.keyboard.press("ArrowRight")
    expect(borde).to_have_attribute("aria-valuenow", "48")
    assert _guardada(page)["anchos"] == {"afuera": 48, "mapa": 32, "adentro": 20}
    page.keyboard.press("ArrowLeft")
    expect(page.locator(".tb-personal")).to_have_count(0)
    assert page.evaluate("() => localStorage.getItem('enso-tablero-preferencias-v1')") is None


@pytest.mark.browser
def test_un_dato_que_llega_mientras_se_arrastra_no_mueve_el_borde(abre, dia_real):  # noqa: F811
    page, _ = abre(dia_real)
    _arrastra(page, "afuera:mapa", 60, suelta=False)
    va = page.evaluate(ANCHOS)
    page.clock.run_for(61_000)
    page.wait_for_load_state("networkidle")
    assert page.evaluate(ANCHOS) == pytest.approx(va, abs=2)
    page.mouse.up()
    assert _guardada(page)["anchos"]


@pytest.mark.browser
def test_en_la_sala_el_boton_del_tema_y_su_explicacion_dicen_el_mismo_color(abre, dia_real):  # noqa: F811
    page, _ = abre(dia_real)
    _pon(page, _vista(niveles=TODOS_PROMEDIO))
    _en_sala(page)
    page.locator("[data-explica='tema:servicios']").hover()
    globo = page.get_by_role("tooltip")
    expect(globo).to_contain_text("servicios esenciales: rojo", ignore_case=True)
    expect(globo).not_to_contain_text("Usted eligió")


@pytest.mark.browser
def test_la_tabla_por_departamento_no_ofrece_cambiar_su_ancho_ni_sigue_uno_guardado(abre, dia_real):  # noqa: F811
    page, _ = abre(dia_real)
    _pon(page, _vista(diseno="matriz"))
    antes = page.evaluate(ANCHOS)
    _pon(page, _vista(diseno="matriz", anchos={"afuera": 34, "mapa": 28, "adentro": 38}))
    assert page.evaluate(ANCHOS) == pytest.approx(antes, abs=1)
    assert page.locator("[data-borde]").count() == 0
    ventana = _abre_ventana(page)
    expect(ventana).to_contain_text("los bordes no se arrastran")
    assert ventana.locator("[data-ensancha]").count() == 0


@pytest.mark.browser
def test_plegado_frente_externo_cuenta_tambien_el_tema_que_la_persona_quito(abre):  # noqa: F811
    """Abierta, al pie de la sección dice qué se quitó. Plegada, ese aviso no se ve: sin contarlo, su color no saldría en ninguna parte."""
    page, _ = abre()
    dice = {}
    for nombre, ocultos in (("todos", {}), ("sin enfermedades", {"tarjetas": {"enfermedades": 2}})):
        _pon(page, _vista(ocultos=ocultos))
        assert page.locator(".tb-tema [data-tema='enfermedades']").count() == (nombre == "todos"), "abierta, se quitó de verdad"
        _pon(page, _vista(plegadas=["afuera"], ocultos=ocultos))
        dice[nombre] = sorted(page.locator("[data-seccion='afuera']").inner_text().splitlines())  # entre dos iguales, el quitado va después
    assert any("Enfermedades" in x for x in dice["todos"])
    assert dice["sin enfermedades"] == dice["todos"]


@pytest.mark.browser
def test_ensanchar_una_que_otra_pestana_acaba_de_plegar_no_cambia_nada_ni_da_error(abre, dia_real):  # noqa: F811
    page, _ = abre(dia_real)
    errores = []
    page.on("pageerror", lambda e: errores.append(str(e)))
    ventana = _abre_ventana(page)
    otra = _vista(plegadas=["mapa"])
    page.evaluate("(x) => localStorage.setItem('enso-tablero-preferencias-v1', x)", json.dumps(otra))  # el aviso de la otra pestaña todavía no llega
    ventana.locator("[data-ensancha='mapa:5']").click()
    assert errores == []
    assert _guardada(page)["plegadas"] == ["mapa"] and not _guardada(page).get("anchos")


@pytest.mark.browser
@pytest.mark.parametrize("como", ["raton", "flecha"])
@pytest.mark.parametrize("plego", [False, True])
def test_mover_un_borde_no_pisa_lo_que_otra_pestana_acaba_de_guardar(abre, dia_real, como, plego):  # noqa: F811
    page, _ = abre(dia_real)
    page.locator("[data-borde='afuera:mapa']").wait_for()
    otra = _vista(plegadas=["mapa"]) if plego else _vista(anchos={"afuera": 35, "mapa": 30, "adentro": 35})
    page.evaluate("(x) => localStorage.setItem('enso-tablero-preferencias-v1', x)", json.dumps(otra))  # el aviso de la otra pestaña todavía no llega
    if como == "raton":
        _arrastra(page, "afuera:mapa", 60)
    else:
        page.locator("[data-borde='afuera:mapa']").press("ArrowRight")
    queda = _guardada(page)
    if plego:
        assert queda["plegadas"] == ["mapa"] and not queda.get("anchos"), "ese borde ya no existe"
    else:
        assert queda["anchos"]["adentro"] == pytest.approx(35, abs=0.5) and 36 <= queda["anchos"]["afuera"] <= 41


@pytest.mark.browser
@pytest.mark.parametrize("ancho", [1100, 1366, 1920])
def test_el_borde_no_tapa_la_flecha_que_pliega_ni_otro_boton(abre, dia_real, ancho):  # noqa: F811
    page, _ = abre(dia_real, ancho=ancho, alto=768)
    expect(page.locator("[data-borde]")).to_have_count(2)
    for seccion in ("mapa", "adentro"):
        boton = page.locator(f"[data-pliega='{seccion}']")
        caja = boton.bounding_box()
        page.mouse.click(caja["x"] + 3, caja["y"] + caja["height"] / 2)
        expect(boton).to_have_attribute("aria-expanded", "false")
        boton.click()
        expect(boton).to_have_attribute("aria-expanded", "true")


@pytest.mark.browser
def test_con_dos_plegadas_el_mapa_y_lo_interno_dicen_lo_suyo_y_nada_se_corta(abre, dia_real):  # noqa: F811
    page, _ = abre(dia_real)
    _pon(page, _vista(plegadas=["mapa"]))
    assert "en rojo" in page.locator("[data-seccion='mapa'] .tb-resumen").inner_text(), "este día el mapa tiene rojos"
    expect(page.locator("[data-seccion='mapa'] .tb-peor")).to_be_hidden()
    _pon(page, _vista(plegadas=["mapa", "adentro"]))
    expect(page.locator("[data-seccion='mapa'] .tb-peor")).to_be_visible()
    expect(page.locator("[data-seccion='mapa'] .tb-peor")).to_contain_text("dep.")
    assert page.evaluate(SALIDOS) == []


@pytest.mark.browser
def test_con_dos_plegadas_y_sin_sesion_lo_interno_dice_que_no_hay_datos(abre, dia_real):  # noqa: F811
    page, _ = abre({**dia_real, "interno": None})
    _pon(page, _vista(plegadas=["adentro", "mapa"]))
    expect(page.locator("[data-seccion='adentro'] .tb-peor")).to_be_visible()
    expect(page.locator("[data-seccion='adentro'] .tb-peor")).to_contain_text("s/d: sin datos internos")


@pytest.mark.browser
def test_plegado_dice_tambien_un_ambar_tapado_y_separa_sus_frases(abre, dia_real):  # noqa: F811
    sin = {"servicios": {"metodo": "peor", "pesos": {"combustible": 0, "luz": 0, "agua": 0, "transporte": 0}}}
    dia = copy.deepcopy(dia_real)
    dia["externo"]["indicadores"] = [i for i in dia["externo"]["indicadores"] if "gas natural" not in json.dumps(i, ensure_ascii=False).lower()]
    page, _ = abre(dia)
    _pon(page, _vista(plegadas=["afuera", "adentro"], niveles=sin))
    tira = page.locator("[data-seccion='afuera'] .tb-peor")
    expect(tira).to_contain_text("Ámbar sin reflejar: 1 tema")
    assert "temaFalta" not in tira.text_content() and " · " in tira.text_content()


@pytest.mark.browser
def test_al_comparar_disenos_no_hay_borde_que_arrastrar(abre, dia_real):  # noqa: F811
    page, _ = abre(dia_real)
    ventana = _abre_ventana(page)
    ventana.locator("[data-compara]").first.click()
    expect(page.locator("[data-prueba='1']")).to_be_visible()
    page.locator("[data-prueba='1']").click()
    expect(page.locator("[data-borde]")).to_have_count(0)


@pytest.mark.browser
def test_el_estilo_del_borde_no_toca_los_departamentos_del_mapa(abre, dia_real):  # noqa: F811
    como = "() => { const e = getComputedStyle(document.querySelector('path.tb-borde')); return [e.display, e.cursor]; }"
    for ancho, alto in ((390, 844), (1366, 768)):
        page, _ = abre(dia_real, ancho=ancho, alto=alto)
        page.locator("[data-corte]").first.click()  # con el detalle por provincia, el departamento es un borde que se toca
        page.locator("path.tb-borde").first.wait_for(state="attached")
        display, cursor = page.evaluate(como)
        assert display != "none" and cursor != "col-resize", (ancho, display, cursor)


@pytest.mark.browser
@pytest.mark.parametrize("guardado", ["{mal", _vista(niveles={"servicios": {"metodo": "promedio", "pesos": {"agua": 0.1}}})])
def test_lo_que_otra_pestana_guardo_no_se_pierde_aunque_aqui_haya_un_aviso(abre, dia_real, guardado):  # noqa: F811
    page, _ = abre(dia_real)
    _pon(page, guardado)
    expect(page.locator(".tb-avisos")).to_contain_text("no se pudo leer" if guardado != "{mal" else "No se pudo leer")
    # otra pestaña plegó el mapa, y su aviso todavía no llega aquí
    page.evaluate("(x) => localStorage.setItem('enso-tablero-preferencias-v1', x)", json.dumps(_vista(plegadas=["mapa"])))
    page.locator("[data-pliega='adentro']").click()
    assert sorted(_guardada(page)["plegadas"]) == ["adentro", "mapa"]


@pytest.mark.browser
def test_deshacer_en_la_ventana_no_borra_lo_que_otra_pestana_plego(abre, dia_real):  # noqa: F811
    page, _ = abre(dia_real)
    ventana = _abre_ventana(page)
    ventana.locator("[data-metodo='servicios']").select_option("promedio")
    otra = {**_guardada(page), "plegadas": ["adentro"]}
    page.evaluate("(x) => localStorage.setItem('enso-tablero-preferencias-v1', x)", json.dumps(otra))
    ventana.locator("[data-deshacer]").click()
    assert (_guardada(page)["plegadas"], _guardada(page)["niveles"]) == (["adentro"], {})
    expect(ventana.locator("[data-deshacer]")).to_have_attribute("aria-disabled", "true")


@pytest.mark.browser
def test_un_segundo_dedo_no_mueve_ni_suelta_el_borde_que_tomo_el_primero(abre, dia_real):  # noqa: F811
    page, _ = abre(dia_real)
    page.evaluate("""() => { const el = document.querySelector("[data-borde='afuera:mapa']"), x = el.getBoundingClientRect().x + 12; el.setPointerCapture = () => {};
      const va = (que, id, dx, buttons = 1) => el.dispatchEvent(new PointerEvent(que, { bubbles: true, pointerId: id, isPrimary: id === 1, clientX: x + dx, clientY: 400, buttons }));
      va('pointerdown', 1, 0); va('pointermove', 1, 40); window.primero = document.querySelector("[data-seccion='afuera']").getBoundingClientRect().width;
      va('pointerdown', 2, 0); va('pointermove', 2, 200); va('pointerup', 2, 200, 0); window.segundo = document.querySelector("[data-seccion='afuera']").getBoundingClientRect().width; va('pointerup', 1, 40, 0); }""")
    assert page.evaluate("() => window.segundo") == pytest.approx(page.evaluate("() => window.primero"), abs=0.5)
    assert page.evaluate(ANCHOS)["afuera"] == pytest.approx(page.evaluate("() => window.primero"), abs=2)
    assert _guardada(page)["anchos"]


@pytest.mark.browser
@pytest.mark.parametrize("que", ["pointerup", "lostpointercapture"])
def test_un_dedo_que_se_suelta_donde_no_se_oye_no_deja_la_pantalla_a_medio_arrastrar(abre, dia_real, que):  # noqa: F811
    page, _ = abre(dia_real)
    page.evaluate("""(que) => { const el = document.querySelector("[data-borde='afuera:mapa']"), x = el.getBoundingClientRect().x + 12; el.setPointerCapture = () => {};
      const ev = (tipo, dx) => new PointerEvent(tipo, { bubbles: true, pointerId: 4, isPrimary: true, pointerType: 'touch', clientX: x + dx, clientY: 400, buttons: 1 });
      el.dispatchEvent(ev('pointerdown', 0)); el.dispatchEvent(ev('pointermove', 40)); el.remove(); document.dispatchEvent(ev(que, 40)); }""", que)
    assert page.locator(".tb-arrastra").count() == 0
    assert _guardada(page)["anchos"], "lo que se movió queda"


#: Lo que sobra de la página, y de cada caja que se corre por dentro: cuánto le falta por mostrar a lo alto y a lo ancho.
CORRE = """() => ({ pagina: document.documentElement.scrollHeight - innerHeight, cajas: Object.fromEntries(['.tb-temas', '.tb-mapa-y', '.tb-bloques'].map((s) => { const e = document.querySelector(`.tb-hoja:not([hidden]) .tb-p1 ${s}`); return [s, [e.scrollHeight - e.clientHeight, e.scrollWidth - e.clientWidth]]; })) })"""
#: Los píxeles libres entre un número y el que va debajo, en «Enfermedades».
ENTRE_NUMEROS = """() => { const l = [...document.querySelectorAll("[data-seccion='afuera'] .tb-tema:first-child .tb-kpi")].map((e) => e.getBoundingClientRect()); return Math.min(...l.slice(1).map((r, k) => r.top - l[k].bottom)); }"""


@pytest.mark.browser
@pytest.mark.parametrize("letra", ["browser", "browser_letras_anchas"])
@pytest.mark.parametrize("ancho, alto", [(1366, 625), (1366, 768), (1879, 996)])
def test_angostar_frente_externo_no_alarga_la_pagina_y_sus_temas_se_corren_por_dentro(abre, request, dia_real, letra, ancho, alto):  # noqa: F811
    """Lo informó una persona del equipo: con la sección angosta la página crecía hasta 392 px y los números quedaban pegados."""
    page, _ = abre(dia_real, ancho=ancho, alto=alto, nav=request.getfixturevalue(letra))
    for anchos in ((34, 46, 20), (40, 40, 20), (57, 28, 15), (34, 28, 38)):
        _pon(page, _vista(anchos=dict(zip(("afuera", "mapa", "adentro"), anchos, strict=True))))
        mide = page.evaluate(CORRE)
        assert mide["pagina"] <= 0, (anchos, mide)
        assert all(x <= 0 for _, x in mide["cajas"].values()), (anchos, mide)
        if anchos[0] == 34:
            assert mide["cajas"][".tb-temas"][0] > 20 and page.evaluate(ENTRE_NUMEROS) >= 7, mide
    _pon(page, _vista(anchos={"afuera": 34, "mapa": 46, "adentro": 20}))
    ultimo, caja = page.locator("[data-seccion='afuera'] .tb-tema").last, page.locator("[data-seccion='afuera'] .tb-temas")
    caja.hover()
    page.mouse.wheel(0, 5000)
    expect(ultimo.locator(".tb-kpi").last).to_be_in_viewport(ratio=1)  # espera a que la rueda termine de mover la lista
    assert caja.evaluate("(e) => e.scrollHeight - e.clientHeight - e.scrollTop") <= 1
    r, c = ultimo.bounding_box(), caja.bounding_box()
    assert r["y"] + r["height"] <= c["y"] + c["height"] + 1 <= alto, "el último tema se alcanza entero"
    expect(page.locator("[data-seccion='afuera'] .tb-contexto")).to_be_in_viewport(ratio=1)  # el estado de El Niño no se corre


@pytest.mark.browser
def test_mientras_se_arrastra_tampoco_crece_y_un_dato_nuevo_no_devuelve_la_lista_arriba(abre, dia_real):  # noqa: F811
    page, api = abre(copy.deepcopy(dia_real))
    _arrastra(page, "afuera:mapa", -150, suelta=False)
    assert page.evaluate(CORRE)["pagina"] <= 0
    page.mouse.up()
    assert page.evaluate(CORRE)["pagina"] <= 0
    page.evaluate("() => { document.querySelector('[data-seccion=afuera] .tb-temas').scrollTop = 90; }")
    fila = next(i for i in api.docs["externo"]["indicadores"] if i["id"] == "dengue-se:PE")
    fila["valor"] = 77_777
    _llega(page, api)
    expect(page.locator("[data-seccion='afuera'] [data-kpi='dengue'] > b")).to_have_text("77.777")
    assert page.evaluate("() => document.querySelector('[data-seccion=afuera] .tb-temas').scrollTop") == pytest.approx(90, abs=1)


@pytest.mark.browser
def test_con_el_teclado_se_llega_al_ultimo_tema_aunque_no_se_vea(abre, dia_real):  # noqa: F811
    page, _ = abre(dia_real)
    _pon(page, _vista(anchos={"afuera": 34, "mapa": 46, "adentro": 20}))
    boton = page.locator("[data-seccion='afuera'] .tb-tema h3 button").last
    page.locator("[data-seccion='afuera'] .tb-tema button").first.focus()
    for _ in range(80):
        if boton.evaluate("(e) => e === document.activeElement"):
            break
        page.keyboard.press("Tab")
    expect(boton).to_be_focused()
    expect(boton).to_be_in_viewport(ratio=1)


def _se_ve_la_sombra(page, caja) -> bool:
    """La sombra es un fondo: se compara lo pintado al pie de la caja con ella y sin ella."""
    r = caja.bounding_box()
    pie = {"x": int(r["x"]) - 1, "y": int(r["y"] + r["height"]) - 8, "width": int(r["width"]) + 4, "height": 10}  # un píxel más por lado: ahí queda la raya
    con = page.screenshot(clip=pie, animations="disabled")
    caja.evaluate("(e) => e.style.setProperty('background', 'none', 'important')")
    sin = page.screenshot(clip=pie, animations="disabled")
    caja.evaluate("(e) => e.style.removeProperty('background')")
    return con != sin


@pytest.mark.browser
def test_el_separador_de_un_renglon_no_tapa_la_raya_que_dice_que_hay_mas(abre, dia_real):  # noqa: F811
    """El pie de la caja, puesto a cada píxel alrededor de un separador: con una raya de 1 px, en uno de ellos no se veía."""
    page, _ = abre(dia_real, ancho=1100, alto=545)
    _pon(page, _vista(anchos={"afuera": 57, "mapa": 28, "adentro": 15}))
    caja = page.locator("[data-seccion='adentro'] .tb-bloques")
    corte = caja.evaluate("(e) => e.children[2].getBoundingClientRect().bottom - e.getBoundingClientRect().top")
    for mas in range(6):
        caja.evaluate("(e, h) => Object.assign(e.style, { flex: 'none', height: `${h}px` })", corte + mas)
        assert _se_ve_la_sombra(page, caja), f"a {mas} px del separador no se ve"


@pytest.mark.browser
@pytest.mark.parametrize("seccion, clase", [("afuera", ".tb-temas"), ("mapa", ".tb-mapa-y"), ("adentro", ".tb-bloques")])
def test_una_sombra_dice_que_hay_mas_debajo_y_se_va_al_llegar_al_final(abre, dia_real, seccion, clase):  # noqa: F811
    """Donde la barra se esconde, sin ella un cierre de «Frente interno» quedaría oculto y nada lo diría."""
    page, _ = abre(dia_real, ancho=1100, alto=545)
    _pon(page, _vista(anchos={"afuera": 34, "mapa": 46, "adentro": 20} if seccion == "afuera" else {"afuera": 57, "mapa": 28, "adentro": 15}))
    caja = page.locator(f"[data-seccion='{seccion}'] {clase}")
    falta = caja.evaluate("(e) => e.scrollHeight - e.clientHeight")
    assert falta > 10, "si todo entra, esta medida no prueba nada"
    assert _se_ve_la_sombra(page, caja)
    caja.evaluate("(e) => { e.scrollTop = e.scrollHeight; }")
    assert caja.evaluate("(e) => e.scrollTop") >= falta - 1
    assert not _se_ve_la_sombra(page, caja)


#: Lo que se sale por debajo de su sección, sin contar lo que se alcanza corriéndola.
BAJO = """() => [...document.querySelectorAll('.tb-hoja:not([hidden]) .tb-p1 .tb-panel')].flatMap((p) => { const pie = p.getBoundingClientRect().bottom;
  return [...p.querySelectorAll('*')].filter((e) => !e.closest('.visually-hidden, .tb-temas, .tb-mapa-y, .tb-bloques') && e.getClientRects().length && e.getBoundingClientRect().bottom > pie + 1).map((e) => `${p.dataset.seccion}: ${e.className || e.tagName}`); })"""


@pytest.mark.browser
@pytest.mark.parametrize("letra", ["browser", "browser_letras_anchas"])
def test_una_seccion_plegada_no_se_sale_por_debajo_en_una_ventana_baja(abre, request, dia_real, letra):  # noqa: F811
    """La tira no se corre: con el alto fijo, el estado de El Niño caía 76 px sobre «Lo próximo»."""
    page, _ = abre(dia_real, ancho=1100, alto=545, nav=request.getfixturevalue(letra))
    malos = {}
    for plegadas in (["afuera"], ["adentro"], ["mapa"], ["afuera", "mapa"], ["afuera", "adentro"], ["mapa", "adentro"]):
        for anchos in ({}, {"afuera": 34, "mapa": 46, "adentro": 20}):
            _pon(page, _vista(plegadas=plegadas, anchos=anchos))
            if salen := page.evaluate(BAJO):
                malos[f"{plegadas} {anchos}"] = salen[:4]
    assert malos == {}


@pytest.mark.browser
@pytest.mark.parametrize("ancho, alto", [(1100, 768), (1366, 768), (1366, 625), (1920, 1080)])
def test_los_renglones_se_separan_solo_si_frente_externo_es_mas_angosta_que_la_de_siempre(abre, dia_real, ancho, alto):  # noqa: F811
    """Mover el borde del mapa con «Frente interno» no la toca: separados, los últimos temas quedarían debajo sin que nadie la angoste."""
    page, _ = abre(dia_real, ancho=ancho, alto=alto)
    relleno = "() => parseFloat(getComputedStyle(document.querySelector('[data-seccion=afuera] .tb-tema')).paddingTop) / parseFloat(getComputedStyle(document.documentElement).fontSize)"
    dice = {}
    for anchos in ((46, 38, 16), (48, 32, 20), (45, 35, 20), (34, 46, 20)):
        _pon(page, _vista(anchos=dict(zip(("afuera", "mapa", "adentro"), anchos, strict=True))))
        dice[anchos[0]] = page.evaluate(relleno) > 0.5
    assert dice == {46: False, 48: False, 45: True, 34: True}


@pytest.mark.browser
def test_en_una_ventana_baja_lo_que_solo_lee_un_lector_de_pantalla_no_alarga_la_pagina(abre, dia_real):  # noqa: F811
    page, _ = abre(dia_real, ancho=1100, alto=545)
    malos = {}
    for anchos in ((57, 28, 15), (34, 28, 38), (34, 46, 20)):
        _pon(page, _vista(anchos=dict(zip(("afuera", "mapa", "adentro"), anchos, strict=True))))
        fuera = page.evaluate("""() => ['.tb-temas', '.tb-mapa-y', '.tb-bloques'].flatMap((s) => { const caja = document.querySelector(`.tb-hoja:not([hidden]) .tb-p1 ${s}`);
          return [...caja.querySelectorAll('.visually-hidden')].filter((e) => e.offsetParent && !caja.contains(e.offsetParent)).map(() => s); })""")
        if fuera or page.evaluate(CORRE)["pagina"] > 0:
            malos[anchos] = (fuera[:3], page.evaluate(CORRE))
    assert malos == {}


@pytest.mark.browser
def test_el_marco_del_teclado_se_ve_entero_en_lo_que_se_corre(abre, dia_real):  # noqa: F811
    page, _ = abre(dia_real)
    _pon(page, _vista(anchos={"afuera": 34, "mapa": 46, "adentro": 20}))
    for caja in ("[data-seccion='afuera'] .tb-temas", "[data-seccion='mapa'] .tb-mapa-l", "[data-seccion='adentro'] .tb-bloques"):
        page.locator(f"{caja} button").first.focus()
        page.keyboard.press("Tab")
        page.keyboard.press("Shift+Tab")
        ancho, corre, visible = page.evaluate("() => { const e = document.activeElement, c = getComputedStyle(e); return [parseFloat(c.outlineWidth), parseFloat(c.outlineOffset), e.matches(':focus-visible')]; }")
        assert visible and ancho > 0 and ancho + corre <= 0, (caja, ancho, corre)


#: Los temas que de verdad no se ven, medidos aparte del código que los nombra, y los que dice el renglón.
LEJOS = """() => { const h = document.querySelector('.tb-hoja:not([hidden]) .tb-p1'), l = h.querySelector('.tb-temas').getBoundingClientRect();
  const hacia = (e) => { const t = e.querySelector('.tb-tema-cab').getBoundingClientRect(), n = (e.querySelector('.tb-kpi') || e).getBoundingClientRect(); return t.top < l.top - 2 ? '↑' : n.bottom > l.bottom + 2 ? '↓' : ''; };
  const no = Object.fromEntries([...h.querySelectorAll('.tb-tema')].map((e) => [e.querySelector('[data-tema]').dataset.tema, hacia(e)]).filter(([, x]) => x));
  const r = h.querySelector('.tb-saltos'), dice = Object.fromEntries((r.hidden || getComputedStyle(r).visibility === 'hidden' ? [] : [...r.querySelectorAll('[data-salta]:not([hidden])')]).map((b) => [b.dataset.salta, b.querySelector('.tb-hacia').textContent]));
  return { no, dice }; }"""
TAPADO = "() => { const l = document.querySelector(\"[data-seccion='afuera'] .tb-temas\"); return l.scrollHeight - l.clientHeight - l.scrollTop; }"
ANGOSTA = {"anchos": {"afuera": 34, "mapa": 46, "adentro": 20}}


def _cuadra(page, donde: str) -> dict:
    """Lo que el renglón nombra es lo que no se ve. Se entera al dibujar el cuadro siguiente: se le dan hasta 60."""
    for _ in range(60):
        page.evaluate("() => new Promise((ya) => requestAnimationFrame(() => requestAnimationFrame(ya)))")
        m = page.evaluate(LEJOS)
        if m["dice"] == m["no"]:
            return m["dice"]
    raise AssertionError(f"{donde}: el renglón dice {m['dice']} y no se ven {m['no']}")


@pytest.mark.browser
@pytest.mark.parametrize("letra, ancho, alto", [("browser", 1366, 768), ("browser_letras_anchas", 1920, 1080), ("browser_letras_anchas", 1280, 600)])
@pytest.mark.parametrize("diseno", ["temas", "columnas", "certeza", "desglose"])
def test_el_renglon_nombra_los_temas_que_no_se_ven_y_ninguno_mas(abre, request, dia_real, diseno, letra, ancho, alto):  # noqa: F811
    """Con la sección angosta, «Servicios esenciales» en rojo quedaba debajo y nada lo decía."""
    page, _ = abre(dia_real, ancho=ancho, alto=alto, nav=request.getfixturevalue(letra))
    _pon(page, _vista(diseno=diseno, **ANGOSTA))
    lista = page.locator("[data-seccion='afuera'] .tb-temas")
    assert "↓" in _cuadra(page, "al entrar").values(), "si todo entra, esta medida no prueba nada"
    altos = {lista.evaluate("(e) => e.clientHeight")}
    for donde in (0.3, 0.6, 1):
        lista.evaluate("(e, d) => { e.scrollTop = d * (e.scrollHeight - e.clientHeight); }", donde)
        dice = _cuadra(page, f"corrida al {donde:.0%}")
        altos.add(lista.evaluate("(e) => e.clientHeight"))
    assert len(altos) == 1, f"al correrla, la lista cambia de alto y su final se mueve: {altos}"
    assert set(dice.values()) == {"↑"}, dice
    assert page.evaluate(CORRE)["pagina"] <= 0


@pytest.mark.browser
def test_el_renglon_muestra_el_rojo_que_no_se_ve_y_lleva_hasta_el(abre, dia_real):  # noqa: F811
    page, _ = abre(dia_real)
    _pon(page, _vista(**ANGOSTA))
    renglon, tema = page.locator(".tb-saltos"), page.locator("[data-seccion='afuera'] [data-tema='servicios']")
    boton = renglon.locator("[data-salta='servicios']")
    expect(boton).to_be_visible()
    expect(boton.locator(".tb-luz")).to_have_class(re.compile("tb-luz-r?3"))
    expect(boton).to_have_attribute("title", "Ir a este tema, más abajo")
    assert boton.bounding_box()["height"] >= 24
    assert renglon.locator("[data-salta]:visible").first.get_attribute("data-salta") == "servicios", "el peor va primero"
    boton.focus()
    page.keyboard.press("Enter")
    expect(tema).to_be_focused()
    expect(tema).to_be_in_viewport(ratio=1)
    expect(boton).to_be_hidden()
    assert page.evaluate("() => scrollY") == 0, "se corre la lista y no la página"
    assert "↑" in _cuadra(page, "después del salto").values()


@pytest.mark.browser
def test_el_renglon_no_sale_si_todo_se_ve_y_se_va_cuando_vuelve_a_entrar(abre, dia_real):  # noqa: F811
    page, _ = abre(dia_real, ancho=1879, alto=996)
    renglon = page.locator(".tb-saltos")
    expect(renglon).to_be_hidden()
    # El último tema con dos filas de números: con una sola, o se ve entero o falta todo, y nunca queda tapado solo su final.
    _pon(page, _vista(**ANGOSTA, numeros={"sanitario": ["camas", "medicinas", "camas-uci-ocupacion", "camas-dengue-uci"]}))
    assert _cuadra(page, "angosta") and renglon.is_visible()
    # Más ventana, sin dibujar de nuevo: solo cambió el alto de la lista.
    # Con todos los títulos a la vista y el final del último tapado, nada lo decía: ahora lo nombra. El alto se busca, porque depende de la letra
    # y de cuántas cifras lleva cada tema: con 1500 fijos y la cifra de la luz, en GitHub lo tapado era el tema y no solo su final.
    for alto in range(1300, 1700, 25):
        page.set_viewport_size({"width": 1879, "height": alto})
        if not _cuadra(page, f"a {alto} de alto"):
            break
    falta = page.evaluate(TAPADO)
    assert falta > 2, f"a {alto} de alto ya entra todo: ningún alto deja tapado solo el final"
    expect(renglon.locator(".tb-sobra-abajo")).to_be_visible()
    page.set_viewport_size({"width": 1879, "height": alto + falta})
    expect(renglon).to_be_hidden()
    assert page.locator("[data-seccion='afuera'] .tb-temas").evaluate("(e) => e.scrollHeight - e.clientHeight") == 0
    assert _cuadra(page, "con más alto") == {}
    page.set_viewport_size({"width": 1879, "height": 996})
    expect(renglon).to_be_visible()
    assert _cuadra(page, "de vuelta")


@pytest.mark.browser
def test_el_renglon_sigue_al_borde_que_se_arrastra_y_un_dato_nuevo_no_lo_borra(abre, dia_real):  # noqa: F811
    page, api = abre(copy.deepcopy(dia_real))
    _arrastra(page, "afuera:mapa", -170, suelta=False)
    antes = _cuadra(page, "a medio arrastrar")
    assert antes
    page.mouse.up()
    assert _cuadra(page, "al soltar") == antes
    fila = next(i for i in api.docs["externo"]["indicadores"] if i["id"] == "dengue-se:PE")
    fila["valor"] = 77_777
    _llega(page, api)
    expect(page.locator("[data-seccion='afuera'] [data-kpi='dengue'] > b")).to_have_text("77.777")
    assert _cuadra(page, "con el dato nuevo") == antes
    # Leyendo el final de la lista, con el foco en el renglón: otro dato no mueve nada ni quita el foco.
    lista = page.locator("[data-seccion='afuera'] .tb-temas")
    lista.evaluate("(e) => { e.scrollTop = e.scrollHeight; }")
    _cuadra(page, "al final")
    arriba = page.locator(".tb-saltos [data-salta='enfermedades']")
    arriba.focus()
    donde = lista.evaluate("(e) => e.scrollTop")
    fila["valor"] = 88_888
    _llega(page, api)
    expect(page.locator("[data-seccion='afuera'] [data-kpi='dengue'] > b")).to_have_text("88.888")
    assert lista.evaluate("(e) => e.scrollTop") == pytest.approx(donde, abs=1)
    expect(arriba).to_be_focused()


#: Anota cada vez que un aviso de cambio de alto cambia, ahí mismo, el alto de la lista que se observa: eso es lo que Safari informa como error.
VIGILA_AVISOS = """window.vueltas = []; window.avisos = 0; window.ResizeObserver = class extends ResizeObserver {
  constructor(f) { super((...a) => { const alto = () => document.querySelector('.tb-hoja:not([hidden]) .tb-temas')?.clientHeight, antes = alto(); f(...a); window.avisos += 1; if (alto() !== antes) window.vueltas.push([antes, alto()]); }); }
};"""


@pytest.mark.browser
@pytest.mark.parametrize("motor", ["browser", "firefox", "webkit"])
def test_medir_el_renglon_no_vuelve_a_llamar_al_que_avisa_del_alto(abre, request, dia_real, motor):  # noqa: F811
    """Al arrastrar el borde y al cambiar el tamaño de la ventana. En Safari el error salía solo; ``abre`` falla también con él."""
    page, _ = abre(dia_real, nav=request.getfixturevalue(motor))
    page.context.add_init_script(VIGILA_AVISOS)
    page.reload()
    expect(page.locator("[data-borde='afuera:mapa']")).to_be_visible()
    _arrastra(page, "afuera:mapa", -170)
    expect(page.locator(".tb-saltos")).to_be_visible()
    for ancho, alto in ((1500, 820), (1366, 768), (1920, 1080), (1280, 640), (1366, 768)):
        page.set_viewport_size({"width": ancho, "height": alto})
        page.wait_for_timeout(120)
    _cuadra(page, "después de cambiar la ventana")
    assert page.evaluate("window.avisos") >= 3
    assert page.evaluate("window.vueltas") == []


#: Con los temas arriba: lo que crece la página, si alguna plegada se corta y cuánto ancho queda sin nada a la derecha de la última caja.
ARRIBA = """() => { const p = document.querySelector('.tb-hoja:not([hidden]) .tb-p1'), r = p.getBoundingClientRect(); return { crece: document.documentElement.scrollHeight - innerHeight,
  corta: [...p.querySelectorAll('.tb-plegada')].map((e) => Math.max(e.scrollHeight - e.clientHeight, e.scrollWidth - e.clientWidth)),
  vacio: [...p.querySelectorAll('.tb-cols')].map((c) => r.right - Math.max(...[...c.children].map((e) => e.getBoundingClientRect().right))) }; }"""


@pytest.mark.browser
@pytest.mark.parametrize("letra, ancho, alto", [("browser", 1366, 768), ("browser_letras_anchas", 1366, 768), ("browser", 1280, 600)])
@pytest.mark.parametrize("diseno", ["tira", "matriz"])
def test_con_los_temas_arriba_la_pagina_no_crece_ni_deja_un_hueco_al_plegar(abre, request, dia_real, diseno, letra, ancho, alto):  # noqa: F811
    """«Números arriba» crecía hasta 181 px sin tocar nada, y hasta 514 px con «Frente externo» plegada, con una franja vacía al lado."""
    page, _ = abre(dia_real, ancho=ancho, alto=alto, nav=request.getfixturevalue(letra))
    for plegadas in ([], ["afuera"], ["adentro"], ["mapa", "adentro"], ["afuera", "mapa"]):
        _pon(page, _vista(diseno=diseno, plegadas=plegadas))
        m = page.evaluate(ARRIBA)
        assert m["crece"] <= 0, (plegadas, m)
        assert all(x <= 2 for x in m["corta"]), (plegadas, m)
        assert all(x <= 2 for x in m["vacio"]), (plegadas, m)


@pytest.mark.browser
def test_donde_no_falta_nada_no_queda_una_raya_al_pie(abre, dia_real):  # noqa: F811
    """La capa que tapa la sombra se redondea: con una caja de 574,33 px quedaba a la vista una columna de un píxel."""
    page, _ = abre(dia_real)
    rayas, medidas = [], 0
    for ancho in (1366, 1440, 1500, 1920):
        page.set_viewport_size({"width": ancho, "height": 900})
        for reparto in ((34, 46, 20), (45, 33, 22)):
            _pon(page, _vista(anchos=dict(zip(("afuera", "mapa", "adentro"), reparto, strict=True))))
            for clase in (".tb-mapa-y", ".tb-bloques"):
                caja = page.locator(f".tb-hoja:not([hidden]) {clase}")
                if caja.evaluate("(e) => e.scrollHeight - e.clientHeight") > 0:
                    continue
                medidas += 1
                if _se_ve_la_sombra(page, caja):
                    rayas.append((ancho, reparto, clase))
    assert medidas >= 8, "si casi todo se corre, esta medida no prueba nada"
    assert rayas == []


@pytest.mark.browser
def test_al_imprimir_con_la_seccion_angosta_salen_todos_los_temas_y_no_el_renglon(abre, dia_real):  # noqa: F811
    page, _ = abre(dia_real)
    _pon(page, _vista(**ANGOSTA))
    expect(page.locator(".tb-saltos")).to_be_visible()
    page.emulate_media(media="print")
    expect(page.locator(".tb-saltos")).to_be_hidden()
    # Al imprimir de verdad no se espera a que la página se entere: tampoco sale si nadie lo escondió.
    assert page.locator(".tb-saltos").evaluate("(e) => { e.hidden = false; return getComputedStyle(e).display; }") == "none"
    assert page.locator("[data-seccion='afuera'] .tb-temas").evaluate("(e) => e.scrollHeight - e.clientHeight") <= 1, "en el papel nada se corre"
