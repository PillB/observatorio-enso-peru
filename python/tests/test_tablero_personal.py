"""La vista de cada persona en el tablero: ordenar, plegar y quitar, sin perder un aviso ni salirse de la pantalla.
La lógica se prueba con ``tablero-personal.test.mjs``; aquí, lo que solo se ve en un navegador.
"""

from __future__ import annotations

import copy
import importlib.util
import itertools
import json
import re
import subprocess
import sys
from datetime import date, datetime
from pathlib import Path

import pytest
from capas_senamhi import senamhi
from test_geo_console import _need_node
from test_tablero_pantallas import (  # noqa: F401
    AHORA,
    AXE,
    DESBORDES,
    EJEMPLOS,
    _callan,
    _lleno,
    abre,
    firefox,
    sitio,
    webkit,
)
from test_tablero_vivo import CHICAS, _en_sala

from enso.tablero import ext_luz, ext_sunass_detalle, pro_senamhi

expect = pytest.importorskip("playwright.sync_api").expect

CLAVE = "enso-tablero-preferencias-v1"
WCAG = ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa"]
BASE = {"v": 1, "orden": {}, "plegadas": [], "ocultos": {}}
#: Las secciones de la página por su lugar en la pantalla: arriba antes que abajo, izquierda antes que derecha.
A_LA_VISTA = """() => [...document.querySelectorAll('.tb-hoja:not([hidden]) [data-seccion]')].map((e) => ({ id: e.dataset.seccion, r: e.getBoundingClientRect() }))
  .sort((a, b) => Math.abs(a.r.top - b.r.top) > 4 ? a.r.top - b.r.top : a.r.left - b.r.left).map((x) => x.id)"""
EN_EL_DOCUMENTO = "() => [...document.querySelectorAll('.tb-hoja:not([hidden]) [data-seccion]')].map((e) => e.dataset.seccion)"
ANCHO = "(id) => document.querySelector(`[data-seccion=${id}]`).getBoundingClientRect().width"
#: Lo que lee un lector de pantalla de cada fila de «Afuera», sin lo que se agrega con el ancho de sobra.
FILAS = "() => Object.fromEntries([...document.querySelectorAll('[data-dimension]')].map((e) => [e.dataset.dimension, [...e.children].filter((x) => !x.matches('.tb-mas')).map((x) => x.textContent).join('|')]))"


def test_la_logica_con_node():
    archivo = Path(__file__).parent / "js" / "tablero-personal.test.mjs"
    r = subprocess.run([_need_node(), "--test", str(archivo)], capture_output=True, text=True, timeout=120)
    assert r.returncode == 0, r.stdout[-6000:] + r.stderr[-2000:]
    assert "# fail 0" in r.stdout and "# skipped 0" in r.stdout


AQUI = Path(__file__).resolve().parent


@pytest.fixture(scope="session")
def dia_real(tmp_path_factory) -> dict:
    """Lo que las instituciones respondieron el 24 de diciembre de 2026, leído por el robot y corrido a la hora de estas pruebas.
    Los días inventados no traían esto: 1255 indicadores, nombres largos, tres niveles a la vez y embalses casi vacíos."""
    salida, corte = tmp_path_factory.mktemp("real") / "externo.json", "2026-12-24T15:00:00Z"
    orden = [sys.executable, "-m", "enso.tablero.externo", "--fixtures", str(AQUI / "fixtures/tablero/externo"), "--corte", corte, "--out", str(salida)]
    r = subprocess.run(orden, cwd=AQUI.parent, capture_output=True, text=True, timeout=120)
    assert r.returncode == 0, r.stdout[-2000:] + r.stderr[-2000:]
    pasa = AHORA - datetime.fromisoformat(corte)
    texto = re.sub(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ", lambda m: (datetime.fromisoformat(m[0]) + pasa).strftime("%Y-%m-%dT%H:%M:%SZ"), salida.read_text(encoding="utf-8"))
    return {**_lleno(), "externo": json.loads(texto)}


@pytest.fixture(scope="session")
def dia_con_modelos(dia_real) -> dict:
    """El mismo día con las capas de crecidas y deslizamientos que el SENAMHI publicaba, leídas por el robot."""
    hoy, iso = date(2027, 1, 4), "2027-01-04T12:00:00Z"
    modelos = [lee(senamhi(hoy=hoy), hoy, iso) for lee in (pro_senamhi.sonics, pro_senamhi.silvia)]
    antes = dia_real["prospectiva"]
    lluvia, su_corrida = ([x for x in antes[lista] if x["fuente"] == "ecmwf-ens"] for lista in ("pronosticos", "corridas"))
    return {**dia_real, "prospectiva": {
        **antes, "pronosticos": lluvia + sum((m.pronosticos for m in modelos), []), "expuestos": sum((m.expuestos for m in modelos), []),
        "corridas": su_corrida + [m.ficha for m in modelos]}}


def test_todo_estado_oficial_sin_color_es_de_un_tema_que_no_se_puede_quitar(dia_real):
    """Sin color, ninguna regla de niveles lo trae de vuelta si empeora: de «No activo» a «Alerta de El Niño» no cambia nada que se mida.
    Las horas de un corte de agua no son un estado oficial, y el tablero sí les pone color: con él vuelven."""
    sin_color = {i["dimension"]: i["nivel"]["texto"] for i in dia_real["externo"]["indicadores"] if i["nivel"] and i["nivel"]["rango"] is None and i["nivel"]["escala"] not in (ext_luz.ESCALA, ext_sunass_detalle.ESCALA)}
    assert sin_color, "el día real trae al menos uno: el estado del ENFEN"
    modulo = (AQUI.parents[1] / "public/assets/js/tablero/disposicion.js").as_uri()
    r = subprocess.run([_need_node(), "--input-type=module", "-e", f"import {{ esFijo }} from '{modulo}'; console.log(JSON.stringify({json.dumps(list(sin_color))}.filter((d) => !esFijo(d))))"], capture_output=True, text=True, timeout=30)
    assert r.returncode == 0, r.stderr
    assert json.loads(r.stdout) == [], sin_color


def _vista(**cambios) -> dict:
    return {**BASE, **cambios}


def _llega(page, api, minuto: int = 1) -> None:
    """Pasa un minuto y espera a que lo nuevo esté dibujado. Sin esperar, la prueba sigue con lo de antes: a veces falla y a
    veces, peor, pasa sin haber visto el cambio."""
    hora = f"07:{minuto:02d}"
    api.docs["externo"]["corte"] = f"2027-01-04T12:{minuto:02d}:00Z"
    page.clock.run_for(61_000)
    expect(page.locator(".tb-cab")).to_contain_text(hora)


def _guardada(page):
    return json.loads(page.evaluate(f"localStorage.getItem('{CLAVE}')") or "null")


def _pon(page, pref) -> None:
    """Como si la persona ya hubiera elegido esa vista en una visita anterior."""
    page.evaluate(f"(x) => localStorage.setItem('{CLAVE}', x)", pref if isinstance(pref, str) else json.dumps(pref))
    page.reload()
    page.wait_for_selector(".tb-hoja:not([hidden]) > :not(.tb-papel)")
    page.locator(".tb-avances", has_text="Cargando").wait_for(state="hidden")
    page.wait_for_load_state("networkidle")  # como en ``abre``: adelantar el reloj vence lo que todavía se está leyendo


def _abre_ventana(page):
    page.click("[data-personalizar='boton']")
    return page.locator("#personalizar")


# --- Plegar -----------------------------------------------------------------------------------------------------------

@pytest.mark.browser
@pytest.mark.parametrize("ancho, alto", [(1366, 768), (390, 844)])
def test_no_cuadra_empieza_plegada_con_sus_casos_a_la_vista_y_quien_la_abre_la_encuentra_abierta(abre, ancho, alto):  # noqa: F811
    page, _ = abre(ancho=ancho, alto=alto)
    boton, tira = page.get_by_role("button", name="No cuadra", exact=True), page.locator("[data-seccion='nocuadra']")
    expect(boton).to_have_attribute("aria-expanded", "false")
    casos, quienes = tira.locator(".tb-resumen li").all_inner_texts()[:2]
    assert _guardada(page) is None and page.locator(".tb-personal").count() == 0, "es la vista de todos: no lleva el aviso de «Vista personal»"
    boton.click()
    tarjetas = [t.split("\n") for t in tira.locator(".tb-tarjeta h3").all_inner_texts()]
    chocan = [nombre for chip, nombre in tarjetas if chip == "No cuadra"]
    assert casos.split() == [str(len(chocan)), "no", "cuadra"] and chocan[0] in quienes, (casos, quienes, tarjetas)
    page.reload()
    expect(boton).to_have_attribute("aria-expanded", "true")
    page.get_by_role("button", name="Personalizar", exact=True).click()
    page.get_by_role("button", name="Volver a la vista original").click()
    expect(boton).to_have_attribute("aria-expanded", "false", timeout=5000)
    assert _guardada(page) is None


@pytest.mark.browser
@pytest.mark.parametrize("ancho, alto", [(1366, 768), (1920, 1080)])
def test_plegar_no_cuadra_le_da_su_ancho_a_afuera_y_mas_informacion(abre, ancho, alto):  # noqa: F811
    page, _ = abre(ancho=ancho, alto=alto)
    _pon(page, _vista())
    antes, adentro, filas = page.evaluate(ANCHO, "afuera"), page.evaluate(ANCHO, "adentro"), page.evaluate(FILAS)
    boton = page.get_by_role("button", name="No cuadra", exact=True)
    expect(boton).to_have_attribute("aria-expanded", "true")
    boton.press("Enter")
    expect(boton).to_have_attribute("aria-expanded", "false")
    expect(boton).to_be_focused()
    assert page.evaluate(ANCHO, "afuera") > antes * 1.5
    assert page.evaluate(ANCHO, "adentro") == pytest.approx(adentro, abs=1), "lo demás no se mueve de su sitio"
    assert page.evaluate(FILAS) == filas, "se agrega; lo que ya decía cada fila no cambia"
    expect(page.locator("[data-dimension='lluvia'] .tb-mas")).to_contain_text("SENAMHI")
    tira = page.locator("[data-seccion='nocuadra']")
    expect(tira).to_contain_text("no cuadra")
    expect(tira.locator(".tb-tarjeta")).to_have_count(0)
    tira.click(position={"x": 30, "y": 300})  # toda la tira abre, no solo su título
    expect(boton).to_have_attribute("aria-expanded", "true")
    assert page.evaluate(ANCHO, "afuera") == pytest.approx(antes, abs=1)
    assert page.locator(".tb-mas").count() == 0


@pytest.mark.browser
def test_la_tira_dice_cuantos_no_cuadran_aunque_cambien_mientras_esta_plegada(abre):  # noqa: F811
    page, api = abre()
    _pon(page, _vista(plegadas=["nocuadra"]))
    numero = page.locator("[data-seccion='nocuadra'] .tb-resumen li").first
    expect(numero).to_have_text("1 no cuadra")
    titular = page.locator(".tb-cab h1")
    expect(titular).to_contain_text("un dato no cuadra")
    api.docs["interno"]["registros"] = [r for r in api.docs["interno"]["registros"] if r["tipo"] != "continuidad"]
    _llega(page, api)
    expect(titular).not_to_contain_text("no cuadra")
    expect(numero).to_have_text("0 no cuadran")


ORDENES = list(itertools.permutations(["afuera", "nocuadra", "adentro"]))
PLIEGUES = [[], ["nocuadra"], ["adentro"], ["nocuadra", "adentro"]]
RENGLONES = "(e) => Math.round(e.getBoundingClientRect().height / parseFloat(getComputedStyle(e).lineHeight))"


@pytest.mark.browser
@pytest.mark.parametrize("letra", ["browser", "browser_letras_anchas"])
@pytest.mark.parametrize("ancho, alto", [(1366, 768), (1920, 1080)])
@pytest.mark.parametrize("dia", [_lleno, _callan])
def test_un_mal_dia_cabe_en_los_seis_ordenes_y_con_cada_pliegue(abre, request, letra, ancho, alto, dia):  # noqa: F811
    page, _ = abre(dia(), ancho=ancho, alto=alto, nav=request.getfixturevalue(letra))
    malos = {}
    for orden, plegadas in itertools.product(ORDENES, PLIEGUES):
        _pon(page, _vista(orden={"amanecio": orden}, plegadas=plegadas, ocultos={"temas": {"salud": 2, "social": 2}}))
        vistas = page.evaluate(A_LA_VISTA)
        assert vistas == list(orden) == page.evaluate(EN_EL_DOCUMENTO)
        if desborda := page.evaluate(DESBORDES):
            malos[f"{'-'.join(orden)} plegadas {plegadas}"] = desborda
    assert malos == {}


@pytest.mark.browser
@pytest.mark.parametrize("letra", ["browser", "browser_letras_anchas"])
@pytest.mark.parametrize("ancho, alto", [(1366, 768), (1366, 625), (1920, 1080)])
def test_un_dia_real_cabe_con_cada_pliegue_y_con_todo_quitado(abre, request, dia_real, letra, ancho, alto):  # noqa: F811
    todos = {"temas": dict.fromkeys(("lluvia", "rios", "quebradas", "agua", "transporte", "salud", "social", "alimentos"), 2)}
    malos = {}
    for nombre, dia in {"real": dia_real, "sin avisos": _callan()}.items():
        page, _ = abre(copy.deepcopy(dia), ancho=ancho, alto=alto, nav=request.getfixturevalue(letra))
        for plegadas, ocultos, orden in itertools.product(PLIEGUES, ({}, todos), ({}, {"amanecio": ["nocuadra", "afuera", "adentro"]})):
            _pon(page, _vista(plegadas=plegadas, ocultos=ocultos, orden=orden))
            if desborda := page.evaluate(DESBORDES):
                malos[f"{nombre}, plegadas {plegadas}, {'todo quitado' if ocultos else 'nada quitado'}, {'orden propio' if orden else 'orden de siempre'}"] = desborda
    assert malos == {}


def _textos_largos(dia: dict) -> dict:
    """El día real con nombres de lugar más largos que los de ese día: ninguna cuenta de filas hecha de antemano lo prevé."""
    dia = copy.deepcopy(dia)
    for i in dia["externo"]["indicadores"]:
        if i["ambito"]["nivel"] != "nacional":
            i["ambito"]["nombre"] = f"{i['ambito']['nombre']} y sus centros poblados"
    return dia


@pytest.mark.browser
@pytest.mark.parametrize("sala", [False, True])
@pytest.mark.parametrize("letra", ["browser", "browser_letras_anchas", "firefox", "webkit"])
@pytest.mark.parametrize("ancho, alto", [(1366, 768), (1920, 1080)])
def test_un_dia_con_textos_mas_largos_tambien_cabe_y_no_pierde_ningun_tema(abre, request, dia_real, letra, ancho, alto, sala):  # noqa: F811
    page, _ = abre(_textos_largos(dia_real), ancho=ancho, alto=alto, nav=request.getfixturevalue(letra))
    if sala:
        _en_sala(page)
    assert page.evaluate("document.documentElement.scrollHeight - innerHeight") == 0
    enteras = page.locator("[data-seccion='afuera'] .tb-fila").count()
    assert 3 <= enteras < (5 if sala else 9), "se acomodó: con todas las filas no entraba"
    if not sala:
        assert page.locator("[data-seccion='afuera'] [data-dimension]").count() == 13


@pytest.mark.browser
@pytest.mark.parametrize("alto", [768, 625])
def test_cada_cifra_que_se_agrega_en_un_dia_real_va_con_su_fuente(abre, dia_real, alto):  # noqa: F811
    page, _ = abre(copy.deepcopy(dia_real), alto=alto)
    _pon(page, _vista(plegadas=["nocuadra"]))
    agregado = page.evaluate("() => Object.fromEntries([...document.querySelectorAll('.tb-fila[data-dimension]')].map((f) => [f.dataset.dimension, f.querySelector('.tb-mas').innerText.replace(/\\s+/g, ' ').trim()]))")
    assert {d: agregado[d] for d in ("lluvia", "rios", "transporte", "salud")} == {
        "lluvia": "Rojo además, Lambayeque, Tumbes y partes de La Libertad Naranja Arequipa, partes de Áncash y Lima, y 5 más Amarillo Apurímac, partes de Puno y Cusco, y 4 más SENAMHI",  # «La Libertad» a secas serían sus doce provincias
        "rios": "Amarillo Santa María De Nanay (Loreto) y Requena (Loreto) (03:10) Donde más: Loreto 2 y Piura 1 (03:10) SENAMHI",  # por su estación, y no otra vez por su departamento
        "transporte": "Donde más: Arequipa 2, Lambayeque 2, Lima 1 y 2 más (ayer 21:10) MTC, centro de emergencias",
        "salud": "Dengue, donde más: Lima 5836, La Libertad 3469, Piura 3021 y 19 más MINSA, CDC Perú y Minsa, SINADEF",
    }
    expect(page.locator(".tb-mas > .tb-fuente:last-child").filter(visible=True)).to_have_count(9 if alto == 768 else 7)


@pytest.mark.browser
@pytest.mark.parametrize("ancho, alto", [(1366, 600), (1366, 625), (1280, 600)])
def test_en_lo_que_el_navegador_deja_de_una_portatil_siguen_las_tres_columnas(abre, ancho, alto):  # noqa: F811
    """La pantalla mide 768 de alto, pero las pestañas y la barra de direcciones se llevan más de cien: ahí todo se apilaba."""
    page, _ = abre(_lleno(), ancho=ancho, alto=alto)
    malos = {}
    for plegadas in ([], ["nocuadra"]):
        _pon(page, _vista(plegadas=plegadas))
        assert page.evaluate("new Set([...document.querySelectorAll('.tb-p1 [data-seccion]')].map((s) => Math.round(s.getBoundingClientRect().top))).size") == 1
        if desborda := page.evaluate(DESBORDES):
            malos[str(plegadas)] = desborda
    assert malos == {}


def _con_catorce_zonas() -> dict:
    """Un mal día con lluvia probable en catorce departamentos: más de los que entran con cualquier pliegue."""
    docs = _lleno()
    piura = [x for x in docs["prospectiva"]["pronosticos"] if x["peligro"] == "lluvia" and x["ambito"]["codigo"] == "20"]
    docs["prospectiva"]["pronosticos"] += [{**copy.deepcopy(x), "ambito": {"nivel": "departamento", "codigo": c, "nombre": "Madre de Dios"}}
                                           for c in ("15", "16", "17", "18", "19", "21") for x in piura]
    return docs


@pytest.mark.browser
@pytest.mark.parametrize("letra", ["browser", "browser_letras_anchas"])
@pytest.mark.parametrize("ancho, alto", [(1366, 768), (1920, 1080)])
def test_lo_que_viene_cabe_en_cada_orden_y_pliegue_y_dice_cuantas_faltan(abre, request, letra, ancho, alto):  # noqa: F811
    page, _ = abre(_con_catorce_zonas(), "#/viene", ancho=ancho, alto=alto, nav=request.getfixturevalue(letra))
    malos = {}
    for orden, plegadas in itertools.product([["lluvia", "zonas", "medidas"], ["medidas", "zonas", "lluvia"]], [[], ["zonas"], ["medidas"], ["zonas", "medidas"]]):
        _pon(page, _vista(orden={"viene": orden}, plegadas=plegadas))
        assert page.evaluate(A_LA_VISTA) == orden == page.evaluate(EN_EL_DOCUMENTO)
        if desborda := page.evaluate(DESBORDES):
            malos[f"{'-'.join(orden)} plegadas {plegadas}"] = desborda
        expect(page.locator("[data-tabla]")).to_have_text("Ver las 14 zonas")
        assert page.locator(".tb-lluvia tbody tr").count() == (9 if len(plegadas) == 2 else 5), "con los agravantes a la vista cabe una zona menos"
        assert page.locator(".tb-zonas tbody tr").count() == (0 if "zonas" in plegadas else 2)
    assert malos == {}


@pytest.mark.browser
def test_riesgo_plegada_dice_donde_esta_el_peor_rio_o_que_no_se_sabe(abre):  # noqa: F811
    page, api = abre(_lleno(), "#/viene")
    _pon(page, _vista(plegadas=["zonas"]))
    tira = page.locator("[data-seccion='zonas']")
    expect(tira.locator(".tb-ojo")).to_have_text("Ríos Rojo el mié 6 en Piura (modelo)")
    api.docs["prospectiva"]["pronosticos"] = [x for x in api.docs["prospectiva"]["pronosticos"] if x["peligro"] != "inundacion_fluvial"]
    _llega(page, api)
    expect(tira).to_contain_text("Ríos Sin dato: no llegó un pronóstico vigente")
    expect(tira.locator(".tb-ojo")).to_have_count(0)


@pytest.mark.browser
def test_con_los_modelos_de_verdad_riesgo_plegada_nombra_todo_peligro_de_la_tabla(abre, dia_con_modelos):  # noqa: F811
    """Tres revisiones hallaron un nivel que la tira callaba. La última, los deslizamientos: rojo en doce departamentos."""
    page, _ = abre(copy.deepcopy(dia_con_modelos), "#/viene")
    page.locator("[data-zonas]").click()
    en_la_tabla = {tuple(x) for x in re.findall(r"(ríos|deslizamientos) en (rojo|naranja|amarillo)", page.locator("#detalle").inner_text())}
    assert {("ríos", "rojo"), ("deslizamientos", "rojo")} <= en_la_tabla, "si no, el día archivado no prueba nada"
    _pon(page, _vista(plegadas=["zonas"]))
    lineas = page.locator("[data-seccion='zonas'] .tb-ojo").all_inner_texts()
    assert [x.split(" en ")[0] for x in lineas] == ["Ríos Rojo hoy", "Deslizamientos Rojo hoy"]


@pytest.mark.browser
@pytest.mark.parametrize("letra", ["browser", "browser_letras_anchas"])
@pytest.mark.parametrize("ancho, alto", [(1366, 768), (1280, 720), (1920, 1080), (1366, 600)])
@pytest.mark.parametrize("dia", ["dia_real", "dia_con_modelos"])
def test_en_un_dia_real_plegar_no_hace_mas_alto_lo_que_viene(abre, request, dia, letra, ancho, alto):  # noqa: F811
    """Con las frases de las señales en su tira, plegar «Medidas» dejaba 21 px fuera de la pantalla, y sin plegar entraba todo. En
    una ventana baja no entra de ningún modo (T175): ahí se admite un renglón más."""
    page, _ = abre(copy.deepcopy(request.getfixturevalue(dia)), "#/viene", ancho=ancho, alto=alto, nav=request.getfixturevalue(letra))
    sobra = {}
    for plegadas in ([], ["zonas"], ["medidas"], ["zonas", "medidas"]):
        _pon(page, _vista(plegadas=plegadas))
        sobra["-".join(plegadas) or "nada"] = page.evaluate("document.documentElement.scrollHeight - innerHeight")
    assert max(sobra.values()) <= sobra["nada"] + (18 if alto == 600 else 0), sobra
    if alto != 600:  # con las dos letras: la de este equipo pudo no ser la de GitHub, y ahí falló lo que aquí pasaba
        assert sobra["nada"] == 0, sobra
        for plegadas in ([], ["zonas", "medidas"]):  # el aviso «Vista personal» y la etiqueta de ejemplo más larga empujaban el titular
            _pon(page, _vista(plegadas=plegadas, orden={"viene": ["medidas", "zonas", "lluvia"]}))
            assert page.evaluate("document.documentElement.scrollHeight - innerHeight") == 0, plegadas
            assert page.locator(".tb-cab h1").evaluate(RENGLONES) == 1, plegadas


@pytest.mark.browser
@pytest.mark.parametrize("ancho, alto", [(1366, 768), (1920, 1080)])
def test_el_aviso_y_la_etiqueta_ceden_antes_que_el_titular(abre, dia_real, ancho, alto):  # noqa: F811
    """Con el titular más largo que entra en un renglón cuando los otros dos ocupan lo mínimo: 11 y 12 rem en tablero.css."""
    page, _ = abre(copy.deepcopy(dia_real), "#/viene", ancho=ancho, alto=alto)
    _pon(page, _vista(plegadas=["zonas", "medidas"], orden={"viene": ["medidas", "zonas", "lluvia"]}))
    page.evaluate("""() => {
      const titular = document.querySelector('.tb-cab h1'), caja = titular.parentElement, rem = parseFloat(getComputedStyle(document.documentElement).fontSize);
      const libre = caja.clientWidth - 2 * parseFloat(getComputedStyle(caja).columnGap) - 24 * rem, regla = document.createRange();
      const ancho = () => { titular.style.whiteSpace = 'nowrap'; regla.selectNodeContents(titular); const x = regla.getBoundingClientRect().width; titular.style.whiteSpace = ''; return x; };
      let texto = 'Lluvia';
      do { titular.textContent = texto; texto += ' en Piura'; } while (ancho() < libre);
      titular.textContent = texto.slice(0, -' en Piura en Piura'.length);
    }""")
    assert page.locator(".tb-cab h1").evaluate(RENGLONES) == 1


@pytest.mark.browser
def test_con_las_dos_de_abajo_plegadas_cada_cifra_queda_junto_a_su_nombre_y_lejos_de_la_vecina(abre):  # noqa: F811
    """Van en renglones seguidos: con 3 px entre una y otra se leía «0 medidas vencidas 2 por decidir 5…» y el 2 parecía de «vencidas»."""
    page, _ = abre(None, "#/viene")
    _pon(page, _vista(plegadas=["zonas", "medidas"]))
    juntos = page.evaluate("""() => [...document.querySelectorAll('.tb-p2 .tb-resumen')].flatMap((ul) => {
      const cajas = [...ul.children].map((li) => li.getBoundingClientRect()), espacio = parseFloat(getComputedStyle(ul).fontSize) * 0.3;
      return cajas.slice(1).map((c, k) => [c, cajas[k]]).filter(([c, antes]) => Math.abs(c.top - antes.top) < 2).map(([c, antes]) => (c.left - antes.right) / espacio);
    })""")
    assert len(juntos) >= 3 and min(juntos) >= 2, juntos


@pytest.mark.browser
def test_en_una_tira_resalta_lo_que_preocupa_y_un_nombre_largo_no_va_en_letra_de_cifra(abre):  # noqa: F811
    page, _ = abre()
    _pon(page, _vista(plegadas=["nocuadra"]))
    peso, letra = page.evaluate("""() => {
      const lineas = [...document.querySelectorAll("[data-seccion='nocuadra'] .tb-resumen li")];
      const de = (que, cual, si) => lineas.filter((l) => cual(l) === si).map((l) => parseFloat(getComputedStyle(l.querySelector(que === 'fontSize' ? 'b' : 'span'))[que]));
      const ojo = (l) => l.matches('.tb-ojo'), largo = (l) => l.querySelector('b').textContent.length > 14;
      return [[de('fontWeight', ojo, true), de('fontWeight', ojo, false)], [de('fontSize', largo, true), de('fontSize', largo, false)]];
    }""")
    assert min(peso[0]) > max(peso[1])  # si faltara una de las dos clases de línea, ``min`` o ``max`` de nada falla
    assert max(letra[0]) < min(letra[1])


@pytest.mark.browser
def test_la_flecha_de_plegar_no_le_quita_sitio_al_titulo(abre):  # noqa: F811
    """Con letra ancha partía en dos el título de «Medidas y señales» y «Lo que viene» no entraba."""
    page, _ = abre()
    _pon(page, _vista())
    sangria = page.evaluate("""() => [...document.querySelectorAll('.tb-p1 [data-seccion]')].map((s) => {
      const r = document.createRange(), letras = document.createTreeWalker(s.querySelector('h2'), NodeFilter.SHOW_TEXT);
      while (!letras.nextNode().data.trim());
      r.selectNodeContents(letras.currentNode);
      return [s.dataset.seccion, Math.round(r.getBoundingClientRect().left - s.getBoundingClientRect().left)];
    })""")
    sin_flecha = dict(sangria).pop("afuera")
    assert all(abs(x - sin_flecha) <= 1 for _, x in sangria), sangria


# --- Elegir y ordenar -------------------------------------------------------------------------------------------------

@pytest.mark.browser
def test_se_ordena_con_el_teclado_sin_perder_el_foco_y_queda_al_recargar(abre):  # noqa: F811
    page, _ = abre()
    ventana = _abre_ventana(page)
    expect(page.locator("#personalizar-titulo")).to_be_focused()
    subir = ventana.get_by_role("button", name="Subir Salud", exact=True)
    subir.focus()
    for _ in range(7):
        page.keyboard.press("Enter")
        expect(subir).to_be_focused()
    dice = ventana.locator("[role=status]")
    expect(dice).to_have_text("")
    page.clock.run_for(600)
    expect(dice).to_have_text("Salud: ahora 1 de 13, antes 8.")
    expect(subir).to_have_attribute("aria-disabled", "true")
    page.keyboard.press("Enter")  # en el borde no hace nada ni pierde el foco
    expect(subir).to_be_focused()
    ventana.get_by_role("button", name="Bajar Afuera").click()
    page.keyboard.press("Escape")
    expect(page.locator("[data-personalizar='boton']")).to_be_focused()
    page.reload()
    page.wait_for_selector("[data-dimension]")
    assert list(page.evaluate(FILAS))[:4] == ["agua", "lluvia", "rios", "salud"], "primero la crisis, después el riesgo con lo rojo arriba; lo demás, en su orden"
    assert page.evaluate(A_LA_VISTA) == ["nocuadra", "afuera", "adentro"]
    expect(page.locator(".tb-personal")).to_have_text("Vista personal: orden propio")


@pytest.mark.browser
@pytest.mark.parametrize("ancho", [1366, 390])
def test_bajar_algo_y_volver_a_subirlo_es_volver_a_la_vista_original(abre, ancho):  # noqa: F811
    page, _ = abre(ancho=ancho, alto=844)
    filas, secciones = page.evaluate(FILAS), page.evaluate(EN_EL_DOCUMENTO)
    ventana = _abre_ventana(page)
    for que in ("Salud", "Afuera", "Infraestructura"):
        for hacia in ("Bajar", "Subir"):
            assert (_guardada(page) is None) == (hacia == "Bajar")
            ventana.get_by_role("button", name=f"{hacia} {que}", exact=True).click()
    assert _guardada(page) is None
    ventana.get_by_role("button", name="Listo").click()
    assert (list(page.evaluate(FILAS)), page.evaluate(EN_EL_DOCUMENTO)) == (list(filas), secciones)
    expect(page.locator(".tb-personal")).to_have_count(0)


@pytest.mark.browser
def test_la_voz_nombra_lo_que_se_movio_y_dice_por_que_algo_no_se_fue(abre):  # noqa: F811
    page, _ = abre()
    ventana = _abre_ventana(page)
    dice = ventana.locator("[role=status]")
    ventana.get_by_role("button", name="Bajar Lluvia", exact=True).click()  # hay una sección que por dentro también se llama lluvia
    page.clock.run_for(600)
    expect(dice).to_have_text("Lluvia: ahora 2 de 13, antes 1.")
    ventana.get_by_role("checkbox", name="Lluvia", exact=True).uncheck()
    page.clock.run_for(600)
    expect(dice).to_have_text("Lluvia se ve igual: en alerta.")
    assert _guardada(page)["ocultos"] == {"temas": {"lluvia": 2}}, "quitado en rojo pesa como una alerta: no vuelve solo por bajar a amarillo"
    page.evaluate("() => { Storage.prototype.setItem = () => { throw new DOMException('lleno', 'QuotaExceededError'); }; }")
    ventana.get_by_role("button", name="Bajar Salud", exact=True).click()
    page.clock.run_for(600)
    expect(dice).to_contain_text("Salud: ahora 9 de 13, antes 8. Este navegador no deja guardar su vista")
    expect(ventana.locator("li", has_text="Agencias que atienden")).to_contain_text("se ve siempre")
    expect(ventana.get_by_role("checkbox", name="ENFEN")).to_have_count(0)


@pytest.mark.browser
def test_si_no_se_pudo_guardar_la_voz_lo_dice_tambien_al_tocar_una_casilla(abre):  # noqa: F811
    page, _ = abre()
    ventana = _abre_ventana(page)
    page.evaluate("() => { Storage.prototype.setItem = () => { throw new DOMException('lleno', 'QuotaExceededError'); }; }")
    ventana.get_by_role("checkbox", name="Salud", exact=True).uncheck()
    page.clock.run_for(600)
    expect(ventana.locator("[role=status]")).to_contain_text("Este navegador no deja guardar su vista")


@pytest.mark.browser
@pytest.mark.parametrize("ancho, alto", [(1366, 768), (1920, 1080), (390, 844)])
def test_en_la_ventana_el_motivo_no_tapa_ni_el_nombre_ni_la_casilla(abre, ancho, alto):  # noqa: F811
    """«se ve igual: empeoró desde que lo quitó» dejaba el nombre en 0 px, y al tocar la casilla se tocaba el motivo."""
    page, api = abre(EJEMPLOS | {"externo": copy.deepcopy(EJEMPLOS["externo"])}, ancho=ancho, alto=alto)
    _con_salud(api, 1)
    _pon(page, _vista(ocultos={"temas": {"salud": 0, "lluvia": 0, "quebradas": 0, "transporte": 0}}))
    ventana = _abre_ventana(page)
    expect(ventana.locator("li", has_text="Salud").first).to_contain_text("se ve igual: empeoró desde que lo quitó")
    tapados = page.evaluate("""() => [...document.querySelectorAll('#personalizar label.tb-ver')].filter((l) => {
      l.scrollIntoView({ block: 'center' });
      const caja = l.querySelector('input').getBoundingClientRect(), nombre = l.querySelector('span').getBoundingClientRect();
      const toca = (x, y) => l.contains(document.elementFromPoint(x, y));
      return !toca(caja.left + caja.width / 2, caja.top + caja.height / 2) || !toca(nombre.left + 1, nombre.top + nombre.height / 2) || !toca(nombre.right - 1, nombre.top + nombre.height / 2);
    }).map((l) => l.textContent.trim())""")
    assert tapados == []


@pytest.mark.browser
def test_la_cabecera_cuenta_tambien_un_bloque_quitado(abre):  # noqa: F811
    """Es lo que avisa a quien recibe una captura que ahí falta algo."""
    page, _ = abre()
    _pon(page, _vista(ocultos={"bloques": {"infraestructura": 1}}))
    expect(page.locator(".tb-personal")).to_have_text("Vista personal: 1 quitado")
    _pon(page, _vista(ocultos={"bloques": {"infraestructura": 1}, "temas": {"salud": 2}}))
    expect(page.locator(".tb-personal")).to_have_text("Vista personal: 2 quitados")


@pytest.mark.browser
def test_el_teclado_no_se_pierde_cuando_el_boton_que_se_uso_desaparece(abre):  # noqa: F811
    page, _ = abre()
    boton = page.locator("[data-personalizar='boton']")
    _pon(page, _vista(ocultos={"temas": {"salud": 2}}))
    page.locator("[data-muestra='temas']").press("Enter")
    expect(page.locator("[data-dimension='salud']")).to_be_focused()  # sigue desde lo que volvió
    _pon(page, _vista(ocultos={"bloques": {"infraestructura": 1}}))
    page.locator("[data-muestra='bloques']").press("Enter")
    expect(page.locator("[data-bloque='infraestructura']")).to_be_focused()
    _pon(page, _vista(ocultos={"temas": {"salud": 2}}))
    page.locator(".tb-personal").press("Enter")
    page.get_by_role("button", name="Volver a la vista original").click()
    page.keyboard.press("Escape")
    expect(boton).to_be_focused()


@pytest.mark.browser
@pytest.mark.parametrize("quitados, sigue_en", [
    (["salud", "social"], "salud"),
    (["lluvia", "salud", "social"], "salud"),  # Lluvia está en alerta y nunca se fue: no es lo que volvió
    (["lluvia"], "enfen"),  # no volvió nada: sigue donde estaba, en lo último de la lista
])
def test_en_un_telefono_mostrar_todo_no_sube_la_pagina(abre, quitados, sigue_en):  # noqa: F811
    page, _ = abre(ancho=390, alto=844)
    _pon(page, _vista(ocultos={"temas": dict.fromkeys(quitados, 2)}))
    boton = page.locator("[data-muestra='temas']")
    boton.scroll_into_view_if_needed()
    antes = page.evaluate("scrollY")
    boton.click()
    sigue = page.locator(f"[data-dimension='{sigue_en}']")
    expect(sigue).to_be_focused()
    expect(sigue).to_be_in_viewport()
    assert antes - page.evaluate("scrollY") < 844 / 2, "la página subió más de media pantalla: quien tocó el botón perdió su lugar"


@pytest.mark.browser
def test_la_ventana_dice_por_que_un_bloque_quitado_se_ve_igual(abre):  # noqa: F811
    interno = copy.deepcopy(EJEMPLOS["interno"])
    for r in interno["registros"]:
        if r["tipo"] == "infraestructura":
            r["corte"] = "2026-11-04T12:00:00Z"
    page, _ = abre(EJEMPLOS | {"interno": interno})
    _pon(page, _vista(ocultos={"bloques": {"infraestructura": 0}}))
    expect(page.locator("[data-seccion='adentro'] .tb-otros")).to_contain_text("Sigue a la vista: Infraestructura (tiene datos vencidos)")
    expect(_abre_ventana(page).locator("li", has_text="Infraestructura")).to_contain_text("se ve igual: tiene datos vencidos")


@pytest.mark.browser
def test_quitar_un_tema_lo_dice_donde_estaba_y_se_devuelve_con_un_toque(abre):  # noqa: F811
    page, _ = abre()
    titular, filas = page.locator(".tb-cab h1").inner_text(), page.evaluate(FILAS)
    ventana = _abre_ventana(page)
    ventana.get_by_role("checkbox", name="Salud", exact=True).uncheck()
    ventana.get_by_role("checkbox", name="Lluvia", exact=True).uncheck()
    expect(ventana.locator("li", has_text="Lluvia")).to_contain_text("se ve igual: en alerta")
    ventana.get_by_role("button", name="Listo").click()
    ahora = page.evaluate(FILAS)
    assert ahora == {k: v for k, v in filas.items() if k != "salud"}
    expect(page.locator(".tb-cab h1")).to_have_text(titular)
    pie = page.locator("[data-seccion='afuera'] .tb-otros")
    expect(pie).to_contain_text("Fuera de su vista: Salud")
    expect(pie).to_contain_text("Sigue a la vista: Lluvia (en alerta)")
    expect(page.locator(".tb-personal")).to_have_text("Vista personal: 1 quitado")
    pie.get_by_role("button").click()
    assert page.evaluate(FILAS) == filas
    assert _guardada(page) is None


@pytest.mark.browser
def test_un_tema_quitado_vuelve_solo_cuando_sube_a_naranja_y_no_se_va_si_la_fuente_calla(abre):  # noqa: F811
    page, api = abre(EJEMPLOS | {"externo": copy.deepcopy(EJEMPLOS["externo"])})
    dengue = next(i for i in api.docs["externo"]["indicadores"] if i["dimension"] == "salud")
    _pon(page, _vista(ocultos={"temas": {"salud": 2}}))
    expect(page.locator("[data-dimension='salud']")).to_have_count(0)
    dengue.update(estado="vigente", datosHasta="2027-01-04T12:00:00Z", nivel={"rango": 2, "texto": "Alerta", "escala": "CDC", "original": 2})
    _llega(page, api)
    expect(page.locator("[data-dimension='salud']")).to_contain_text("Naranja")
    expect(page.locator("[data-seccion='afuera'] .tb-otros")).to_contain_text("Sigue a la vista: Salud (en alerta)")
    api.docs["externo"]["indicadores"] = [i for i in api.docs["externo"]["indicadores"] if i["dimension"] != "salud"]
    _llega(page, api, 2)
    expect(page.locator("[data-dimension='salud']")).to_contain_text("Sin dato")
    expect(page.locator("[data-seccion='afuera'] .tb-otros")).to_contain_text("Salud (estuvo en alerta y no se sabe si bajó)")


def _con_salud(api, chip: int | None) -> None:
    """Deja a Salud con el nivel que se pide, o sin ninguna fuente."""
    otros = [i for i in api.docs["externo"]["indicadores"] if i["dimension"] != "salud"]
    uno = next(i for i in EJEMPLOS["externo"]["indicadores"] if i["dimension"] == "salud")
    nivel = {"rango": chip, "texto": "x", "escala": "CDC", "original": chip}
    api.docs["externo"]["indicadores"] = otros + ([] if chip is None else [{**uno, "estado": "vigente", "datosHasta": "2027-01-04T12:00:00Z", "nivel": nivel}])


@pytest.mark.browser
def test_lo_que_se_puso_en_alerta_durante_la_sala_sigue_a_la_vista_al_volver(abre):  # noqa: F811
    page, api = abre(EJEMPLOS | {"externo": copy.deepcopy(EJEMPLOS["externo"])})
    _pon(page, _vista(ocultos={"temas": {"salud": 2}}))
    page.click("[data-sala]")
    for minuto, chip in ((1, 3), (2, None)):
        _con_salud(api, chip)
        _llega(page, api, minuto)
    page.mouse.move(300, 300)
    page.click("[data-sala]")
    expect(page.locator("[data-seccion='afuera'] .tb-otros")).to_contain_text("Salud (estuvo en alerta y no se sabe si bajó)")
    expect(page.locator("[data-dimension='salud']")).to_contain_text("Sin dato")


@pytest.mark.browser
def test_un_amarillo_nuevo_despues_de_un_verde_vuelve_a_la_vista(abre):  # noqa: F811
    page, api = abre(EJEMPLOS | {"externo": copy.deepcopy(EJEMPLOS["externo"])})
    _pon(page, _vista(ocultos={"temas": {"salud": 2}}))
    for minuto, chip, a_la_vista, peso in ((1, 1, 0, 2), (2, 0, 0, 0), (3, 1, 1, 0)):
        _con_salud(api, chip)
        _llega(page, api, minuto)
        expect(page.locator("[data-dimension='salud']")).to_have_count(a_la_vista)
        assert _guardada(page)["ocultos"]["temas"] == {"salud": peso}


@pytest.mark.browser
def test_deshacer_no_trae_de_vuelta_el_peso_de_un_amarillo_que_ya_termino(abre):  # noqa: F811
    """Si «Deshacer» lo trajera, el próximo amarillo de Salud se tomaría por el de antes y no se vería."""
    page, api = abre(EJEMPLOS | {"externo": copy.deepcopy(EJEMPLOS["externo"])})
    _con_salud(api, 1)
    _pon(page, _vista(ocultos={"temas": {"salud": 2}}))
    ventana = _abre_ventana(page)
    deshacer = ventana.get_by_role("button", name="Deshacer estos cambios")
    _con_salud(api, 0)
    _llega(page, api)
    expect(deshacer).to_have_attribute("aria-disabled", "true")  # la persona no cambió nada
    ventana.get_by_role("checkbox", name="Plegada: Adentro").check()
    deshacer.click()
    assert _guardada(page) == _vista(ocultos={"temas": {"salud": 0}})


@pytest.mark.browser
def test_deshacer_no_trae_ese_peso_aunque_la_persona_ya_hubiera_devuelto_el_tema(abre):  # noqa: F811
    page, api = abre(EJEMPLOS | {"externo": copy.deepcopy(EJEMPLOS["externo"])})
    _con_salud(api, 1)
    _pon(page, _vista(ocultos={"temas": {"salud": 2}}))
    ventana = _abre_ventana(page)
    ventana.get_by_role("checkbox", name="Salud", exact=True).check()
    for minuto, chip in ((1, 0), (2, 1)):
        _con_salud(api, chip)
        _llega(page, api, minuto)
    ventana.get_by_role("button", name="Deshacer estos cambios").click()
    assert _guardada(page) == _vista(ocultos={"temas": {"salud": 0}})
    expect(page.locator("[data-dimension='salud']")).to_have_count(1)  # es un amarillo nuevo


@pytest.mark.browser
def test_deshacer_y_volver_a_la_vista_de_siempre(abre):  # noqa: F811
    page, _ = abre()
    _pon(page, _vista(plegadas=["adentro"]))
    ventana = _abre_ventana(page)
    casilla = ventana.get_by_role("checkbox", name="Plegada: Adentro")
    expect(casilla).to_be_checked()
    casilla.uncheck()
    ventana.get_by_role("checkbox", name="Salud", exact=True).uncheck()
    ventana.get_by_role("button", name="Deshacer estos cambios").click()
    expect(casilla).to_be_checked()
    expect(ventana.get_by_role("checkbox", name="Salud", exact=True)).to_be_checked()
    assert _guardada(page) == _vista(plegadas=["adentro"])
    siempre = ventana.get_by_role("button", name="Volver a la vista original")
    siempre.click()
    expect(siempre).to_have_attribute("aria-disabled", "true")
    expect(casilla).not_to_be_checked()
    assert _guardada(page) is None
    assert page.evaluate(EN_EL_DOCUMENTO) == ["afuera", "nocuadra", "adentro"]


@pytest.mark.browser
def test_con_la_ventana_abierta_el_cambio_de_cada_minuto_no_la_molesta(abre):  # noqa: F811
    page, api = abre(EJEMPLOS | {"externo": copy.deepcopy(EJEMPLOS["externo"])})
    ventana = _abre_ventana(page)
    salud = ventana.locator(".tb-orden > li", has_text="Salud").locator(".tb-chip")
    expect(salud).not_to_have_text("Naranja")
    bajar = ventana.get_by_role("button", name="Bajar Transporte")
    bajar.focus()
    antes = ventana.locator(".tb-dialogo-cuerpo").evaluate("(e) => { e.scrollTop = 80; return e.scrollTop; }")
    _con_salud(api, 2)
    _llega(page, api)
    expect(salud).to_have_text("Naranja")  # y dice cómo está hoy lo que se va a quitar, no cómo estaba al abrirla
    expect(bajar).to_be_focused()
    assert ventana.locator(".tb-dialogo-cuerpo").evaluate("(e) => e.scrollTop") == antes > 0


@pytest.mark.browser
def test_abrir_la_ventana_apenas_se_cierra_no_la_deja_vacia(abre):  # noqa: F811
    """El aviso de que se cerró llega después: si ya se abrió otra vez, no es para vaciarla."""
    page, _ = abre()
    ventana = _abre_ventana(page)
    page.evaluate("""() => new Promise((listo) => {
      const d = document.querySelector('#personalizar');
      d.addEventListener('close', listo, { once: true });
      d.querySelector('[data-listo]').click();
      document.querySelector('[data-personalizar=boton]').click();
    })""")
    expect(ventana.get_by_role("button", name="Listo")).to_be_visible()


# --- Lo que no es de una persona ---------------------------------------------------------------------------------------

@pytest.mark.browser
def test_el_papel_y_la_sala_llevan_todo_en_su_orden_de_siempre(abre):  # noqa: F811
    page, _ = abre()
    todas = page.evaluate(FILAS)
    _pon(page, _vista(orden={"amanecio": ["adentro", "nocuadra", "afuera"], "temas": ["enfen", "agua"]}, plegadas=["nocuadra", "adentro"], ocultos={"temas": {"salud": 2, "social": 2}}))
    assert set(todas) - set(page.evaluate(FILAS)) == {"salud", "social"}
    page.evaluate("dispatchEvent(new Event('beforeprint'))")
    assert list(page.evaluate(FILAS).items()) == list(todas.items())
    assert page.evaluate(EN_EL_DOCUMENTO) == ["afuera", "nocuadra", "adentro"]
    assert page.locator(".tb-plegada").count() == 0
    page.evaluate("dispatchEvent(new Event('afterprint'))")
    assert page.locator(".tb-plegada").count() == 2
    page.click("[data-sala]")
    assert page.evaluate(EN_EL_DOCUMENTO) == ["afuera", "nocuadra", "adentro"]
    assert page.locator(".tb-plegada, .tb-mas, .tb-personal, [data-personalizar], [data-pliega]").count() == 0, "plegar en la sala no se vería ahí y le cambiaría la vista a quien venga después"
    expect(page.locator("[data-seccion='afuera'] .tb-otros")).to_contain_text("Otros 8 temas")
    page.click("[data-sala]")
    assert page.locator(".tb-plegada").count() == 2


@pytest.mark.browser
@pytest.mark.parametrize("letra", ["browser", "browser_letras_anchas"])
@pytest.mark.parametrize("estado", ["vigente", "atrasado"])
def test_en_un_dia_real_la_sala_nombra_el_estado_del_enfen_aunque_no_entre_su_fila(abre, request, dia_real, letra, estado):  # noqa: F811
    """El 24-12-2026 el televisor decía «Otros 5 temas: 2 sin dato» con una «Alerta de El Niño Costero» vigente: no tiene color y
    ninguna cuenta la veía."""
    dia = copy.deepcopy(dia_real)
    enfen = next(i for i in dia["externo"]["indicadores"] if i["dimension"] == "enfen")
    enfen["estado"] = estado
    page, _ = abre(dia, ancho=1920, alto=1080, nav=request.getfixturevalue(letra))
    _pon(page, _vista(orden={"amanecio": ["adentro", "nocuadra", "afuera"], "temas": ["enfen", "agua"]}, plegadas=["nocuadra"], ocultos={"temas": {"salud": 2, "social": 2}}))
    _en_sala(page)
    assert "enfen" not in page.evaluate(FILAS), "si su fila entra, esta prueba no mide la línea"
    linea = page.locator("[data-seccion='afuera'] .tb-otros")
    expect(linea).to_contain_text(f"ENFEN: {enfen['nivel']['texto']}{', sin actualizar' if estado == 'atrasado' else ''}. Otros 7 temas: ")
    assert page.evaluate(CHICAS) == []
    page.evaluate("document.querySelectorAll('.tb-nav, .tb-botones').forEach((e) => { e.hidden = true; })")  # flotan sobre la pantalla
    assert page.evaluate(DESBORDES) == []


@pytest.mark.browser
@pytest.mark.parametrize("como", ["abierta", "con «Listo»", "con Escape"])
@pytest.mark.parametrize("fin", ["salir", "vence"])
def test_al_terminar_la_sesion_la_ventana_no_deja_nada_de_adentro(abre, como, fin):  # noqa: F811
    """Cerrada tampoco: no se ve, pero cualquiera la lee con las herramientas del navegador."""
    page, api = abre()
    ventana = _abre_ventana(page)
    ventana.get_by_role("button", name="Bajar Salud", exact=True).click()  # y lo que iba a decir la voz no puede fallar después
    if como == "con «Listo»":
        ventana.get_by_role("button", name="Listo").click()
    elif como == "con Escape":
        page.keyboard.press("Escape")
    if fin == "salir":
        page.evaluate("document.querySelector('[data-salir]').click()")
    else:
        api.sesion = False
    page.clock.run_for(61_000)
    expect(ventana.locator("[data-casilla^='bloques'], [data-mueve^='bloques']")).to_have_count(0)
    if (como, fin) == ("abierta", "vence"):  # lo de afuera es público y sigue en la pantalla: se puede seguir ordenando
        expect(ventana.locator("[data-casilla^='temas']")).not_to_have_count(0)
        return
    expect(ventana).to_be_hidden()
    expect(ventana.locator("li")).to_have_count(0)


@pytest.mark.browser
def test_una_tira_no_dice_cero_cuando_la_sesion_vence(abre):  # noqa: F811
    page, api = abre(_lleno(), "#/viene")
    _pon(page, _vista(plegadas=["zonas", "medidas", "adentro", "nocuadra"]))
    tira = page.locator("[data-seccion='medidas'] .tb-resumen")
    expect(tira).to_contain_text("6 medidas vencidas")
    expect(page.locator(".tb-personal")).to_have_text("Vista personal: 2 plegadas")
    api.sesion = False
    page.clock.run_for(61_000)
    expect(tira).to_contain_text("s/d sin datos internos")
    expect(tira).not_to_contain_text("medidas")
    page.goto(page.url.split("#")[0] + "#/")
    for id_ in ("adentro", "nocuadra"):
        expect(page.locator(f"[data-seccion='{id_}'] .tb-resumen")).to_have_text("s/d sin datos internos")


@pytest.mark.browser
def test_una_tira_dice_si_lo_que_cuenta_es_inventado(abre):  # noqa: F811
    docs = copy.deepcopy(EJEMPLOS)
    docs["externo"]["demo"] = False
    page, _ = abre(docs)
    _pon(page, _vista(plegadas=["nocuadra", "adentro"]))
    expect(page.locator("[data-seccion='nocuadra'] .tb-ejemplo")).to_have_text("Adentro: datos de ejemplo")
    expect(page.locator("[data-seccion='adentro'] .tb-ejemplo")).to_have_text("Datos de ejemplo")
    expect(page.locator("[data-seccion='afuera'] .tb-ejemplo")).to_have_count(0)


# --- Lo que puede fallar -----------------------------------------------------------------------------------------------

@pytest.mark.browser
def test_una_vista_guardada_ilegible_se_dice_y_se_puede_borrar(abre):  # noqa: F811
    page, _ = abre()
    _pon(page, '{"v":2,"tema":"nuevo"}')
    aviso = page.locator(".tb-avisos p", has_text="No se pudo leer la vista que tenía guardada")
    expect(aviso).to_be_visible()
    assert len(page.evaluate(FILAS)) == 13
    assert page.evaluate(f"localStorage.getItem('{CLAVE}')") == '{"v":2,"tema":"nuevo"}', "puede ser de una versión más nueva: no se borra sola"
    page.click("[data-sala]")
    expect(aviso).to_have_count(0)  # la sala no sigue la vista de nadie, y no tiene el botón que el aviso nombra
    page.click("[data-sala]")
    _abre_ventana(page).get_by_role("button", name="Volver a la vista original").click()
    expect(aviso).to_have_count(0)
    assert _guardada(page) is None


@pytest.mark.browser
def test_si_el_navegador_no_deja_guardar_la_vista_sirve_y_se_dice(abre):  # noqa: F811
    page, _ = abre()
    page.evaluate("() => { Storage.prototype.setItem = () => { throw new DOMException('lleno', 'QuotaExceededError'); }; }")
    page.get_by_role("button", name="Adentro", exact=True).click()
    assert page.locator(".tb-plegada").count() == 2
    expect(page.locator(".tb-avisos")).to_contain_text("Este navegador no deja guardar su vista")


@pytest.mark.browser
def test_dos_pestanas_del_mismo_navegador_no_se_pisan(abre):  # noqa: F811
    page, api = abre()
    otra = page.context.new_page()
    otra.clock.install(time=page.evaluate("Date.now()"))
    otra.route("**/api/tablero/**", api.atiende)
    otra.goto(page.url)
    otra.wait_for_selector("[data-dimension]")
    otra.get_by_role("button", name="No cuadra", exact=True).click()
    expect(page.locator(".tb-plegada")).to_have_count(0)
    page.get_by_role("button", name="Adentro", exact=True).click()
    assert _guardada(page)["plegadas"] == ["adentro"]
    expect(otra.locator("[data-seccion='adentro']")).to_have_class("tb-panel tb-plegada")
    otra.evaluate("localStorage.clear()")
    expect(page.locator(".tb-plegada")).to_have_count(1)
    expect(page.locator("[data-seccion='nocuadra']")).to_have_class("tb-panel tb-plegada")


@pytest.mark.browser
def test_una_pestana_que_dejo_de_recibir_datos_no_deshace_lo_quitado_en_otra(abre):  # noqa: F811
    """Se vuelve a dibujar cada minuto con lo último que tuvo: ese verde de hace horas no quiere decir que hoy esté en calma."""
    docs = EJEMPLOS | {"externo": copy.deepcopy(EJEMPLOS["externo"])}
    page, api = abre(docs)
    _con_salud(api, 0)
    _llega(page, api)
    otra = page.context.new_page()
    otra.goto(page.url.split("/tablero/")[0] + "/favicon.svg")
    page.route("**/api/tablero/**", lambda r: r.abort())
    otra.evaluate(f"(x) => localStorage.setItem('{CLAVE}', x)", json.dumps(_vista(ocultos={"temas": {"salud": 2}})))
    expect(page.locator("[data-dimension='salud']")).to_have_count(0)
    page.clock.run_for(3 * 61_000)
    assert _guardada(page) == _vista(ocultos={"temas": {"salud": 2}})


@pytest.mark.browser
@pytest.mark.parametrize("ancho", [1366, 390])
def test_con_el_texto_mas_espaciado_el_nombre_de_una_senal_no_pisa_lo_que_dice(abre, ancho):  # noqa: F811
    """WCAG 2.2, 1.4.12: quien necesita más aire entre letras lo pone desde su navegador."""
    page, _ = abre(ruta="#/viene", ancho=ancho, alto=844)
    page.evaluate("""() => {
      const hoja = new CSSStyleSheet();
      hoja.replaceSync('* { letter-spacing: 0.12em !important; word-spacing: 0.16em !important; line-height: 1.5 !important; }');
      document.adoptedStyleSheets = [hoja];
    }""")
    pisan = page.evaluate("""() => [...document.querySelectorAll('.tb-senales:not(.tb-avances) > div')].map((d) => {
      const r = document.createRange(); r.selectNodeContents(d.querySelector('dt'));
      return [d.querySelector('dt').textContent, d.querySelector('dd').getBoundingClientRect().left - r.getBoundingClientRect().right];
    }).filter(([, aire]) => aire < 0)""")
    assert page.locator(".tb-senales:not(.tb-avances) > div").count() == 4
    assert pisan == []


@pytest.mark.browser
def test_un_cambio_parte_de_lo_guardado_aunque_el_aviso_de_la_otra_pestana_no_haya_llegado(abre):  # noqa: F811
    page, _ = abre()
    page.evaluate(f"(x) => localStorage.setItem('{CLAVE}', x)", json.dumps(_vista(orden={"temas": ["agua"]})))  # sin evento: es la misma página
    page.get_by_role("button", name="Adentro", exact=True).click()
    assert _guardada(page) == _vista(orden={"temas": ["agua"]}, plegadas=["adentro"])


@pytest.mark.browser
@pytest.mark.parametrize("otra, queda, se_ve", [
    ({"orden": {"temas": ["agua"]}, "ocultos": {"temas": {"salud": 2}}}, {"orden": {"temas": ["agua"]}, "ocultos": {"temas": {"salud": 0}}}, 0),
    ({"orden": {"temas": ["agua"]}}, {"orden": {"temas": ["agua"]}}, 1),
])
def test_cuando_un_dato_se_calma_no_se_pisa_lo_que_cambio_otra_pestana(abre, otra, queda, se_ve):  # noqa: F811
    """Nadie tocó nada en esta: el tablero anota solo que Salud ya no pesa. Partir de lo que tiene en memoria borraba lo de la otra."""
    page, api = abre(EJEMPLOS | {"externo": copy.deepcopy(EJEMPLOS["externo"])})
    _con_salud(api, 1)
    _pon(page, _vista(ocultos={"temas": {"salud": 2}}))
    page.evaluate(f"(x) => localStorage.setItem('{CLAVE}', x)", json.dumps(_vista(**otra)))  # sin evento: es la misma página
    _con_salud(api, 0)
    _llega(page, api)
    _llega(page, api, 2)  # el primer verde pudo salir antes de que la otra la cambiara: se anota con el siguiente
    assert _guardada(page) == _vista(**queda)
    expect(page.locator("[data-dimension='salud']")).to_have_count(se_ve)


@pytest.mark.browser
def test_el_aviso_de_que_no_se_guarda_se_va_cuando_vuelve_a_guardar(abre):  # noqa: F811
    page, api = abre(EJEMPLOS | {"externo": copy.deepcopy(EJEMPLOS["externo"])})
    _con_salud(api, 1)
    _pon(page, _vista(ocultos={"temas": {"salud": 2}}))
    page.evaluate("() => { window.guarda = Storage.prototype.setItem; Storage.prototype.setItem = () => { throw new DOMException('lleno', 'QuotaExceededError'); }; }")
    page.get_by_role("button", name="No cuadra", exact=True).click()
    aviso = page.locator(".tb-avisos p", has_text="no deja guardar su vista")
    expect(aviso).to_be_visible()
    page.evaluate("() => { Storage.prototype.setItem = window.guarda; }")
    _con_salud(api, 0)
    _llega(page, api)
    expect(aviso).to_have_count(0)
    assert _guardada(page) == _vista(plegadas=["nocuadra"], ocultos={"temas": {"salud": 0}})


@pytest.mark.browser
def test_si_otra_pestana_arregla_la_vista_guardada_el_aviso_se_va(abre):  # noqa: F811
    page, api = abre()
    _pon(page, '{"v":2}')
    aviso = page.locator(".tb-avisos p", has_text="No se pudo leer la vista que tenía guardada")
    expect(aviso).to_be_visible()
    otra = page.context.new_page()
    otra.route("**/api/tablero/**", api.atiende)
    otra.goto(page.url)
    otra.evaluate("localStorage.clear()")
    expect(aviso).to_have_count(0)


@pytest.mark.browser
@pytest.mark.parametrize("plegadas, donde", [([], "zonas"), (["zonas"], "medidas"), (["zonas", "medidas"], "lluvia")])
def test_las_lineas_de_otros_equipos_no_se_van_con_la_seccion_que_se_pliega(abre, plegadas, donde):  # noqa: F811
    page, _ = abre(ruta="#/viene")
    _pon(page, _vista(plegadas=plegadas))
    lineas = page.locator(".tb-avances")
    expect(lineas).to_have_count(1)
    expect(lineas).to_be_visible()
    assert lineas.evaluate("(e) => e.closest('[data-seccion]').dataset.seccion") == donde


@pytest.mark.browser
def test_al_girar_o_achicar_la_ventana_las_secciones_se_acomodan_en_el_acto(abre):  # noqa: F811
    page, _ = abre()
    assert page.evaluate(A_LA_VISTA) == ["afuera", "nocuadra", "adentro"]
    page.set_viewport_size({"width": 390, "height": 844})
    expect(page.locator("[data-pantalla='1'] [data-seccion]").first).to_have_attribute("data-seccion", "nocuadra")
    assert page.evaluate(A_LA_VISTA) == ["nocuadra", "afuera", "adentro"]


@pytest.mark.browser
@pytest.mark.parametrize("ancho, alto, juntas", [(1100, 768, True), (1099, 768, False), (1366, 540, True), (1366, 539, False)])
@pytest.mark.parametrize("sala", [False, True])
def test_el_programa_y_el_estilo_apilan_las_secciones_en_la_misma_ventana(abre, ancho, alto, juntas, sala):  # noqa: F811
    """El corte está en dos archivos: si uno cambia solo, el teléfono muestra el orden de escritorio o al revés."""
    page, _ = abre(ancho=ancho, alto=alto)
    if sala:
        page.click("[data-sala]")
    arriba = page.locator(".tb-p1 [data-seccion]").evaluate_all("(l) => new Set(l.map((s) => Math.round(s.getBoundingClientRect().top))).size")
    assert (arriba == 1) == juntas
    if not sala:
        assert (page.evaluate(EN_EL_DOCUMENTO)[0] == "afuera") == juntas
        assert (page.evaluate("parseFloat(getComputedStyle(document.documentElement).fontSize)") < 16) == juntas, "tres columnas en una ventana chica solo entran con la letra que se mide con ella"
    elif juntas:
        assert page.evaluate("parseFloat(getComputedStyle(document.documentElement).fontSize)") >= 16, "un televisor no se lee con letra chica"


# --- Teléfono y accesibilidad -------------------------------------------------------------------------------------------

@pytest.mark.browser
@pytest.mark.parametrize("ancho, alto", [(320, 568), (390, 844), (1093, 700), (1366, 530)])
def test_apiladas_se_leen_en_el_orden_en_que_se_ven(abre, ancho, alto):  # noqa: F811
    page, _ = abre(ancho=ancho, alto=alto)
    assert page.evaluate(A_LA_VISTA) == ["nocuadra", "afuera", "adentro"] == page.evaluate(EN_EL_DOCUMENTO)
    page.get_by_role("button", name="No cuadra", exact=True).click()
    assert page.locator(".tb-mas").count() == 0, "apiladas no sobra ancho"
    assert page.evaluate("document.documentElement.scrollWidth") <= ancho
    ventana = _abre_ventana(page)
    assert ventana.locator(".tb-dialogo-cuerpo").evaluate("(e) => e.scrollWidth - e.clientWidth") == 0
    chicos = ventana.locator("button, label").evaluate_all("(l) => l.map((e) => e.getBoundingClientRect()).filter((r) => r.height < 44 || r.width < 44).length")
    assert chicos == 0


@pytest.mark.browser
def test_la_etiqueta_de_ejemplo_mas_larga_no_ensancha_un_telefono_de_320(abre):  # noqa: F811
    docs = _lleno()
    docs["externo"]["demo"] = False
    page, _ = abre(docs, ancho=320, alto=568)
    expect(page.locator(".tb-ejemplo-g")).to_have_text("Adentro y Lluvia prevista: datos de ejemplo")
    assert page.evaluate("document.documentElement.scrollWidth") == 320


@pytest.mark.browser
@pytest.mark.parametrize("tema", ["light", "dark"])
@pytest.mark.parametrize("ancho, alto", [(390, 844), (1366, 768)])
def test_la_ventana_y_las_tiras_cumplen_wcag_segun_axe(abre, tema, ancho, alto):  # noqa: F811
    page, _ = abre(_lleno(), ancho=ancho, alto=alto)
    _pon(page, _vista(plegadas=["nocuadra", "adentro"], ocultos={"temas": {"salud": 1, "lluvia": 0}}, orden={"temas": ["agua"]}))
    page.clock.resume()  # axe espera con temporizadores
    page.emulate_media(color_scheme=tema)
    page.evaluate((Path(importlib.util.find_spec("axe_playwright_python").origin).parent / "axe.min.js").read_text(encoding="utf-8"))
    malas = {"tablero": page.evaluate(AXE, WCAG)}
    _abre_ventana(page)
    malas["ventana"] = page.evaluate(AXE, WCAG)
    assert malas == {"tablero": [], "ventana": []}
