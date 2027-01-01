"""Todo texto del Tablero se lee contra lo que de verdad tiene detrás, en claro y en oscuro, y en cada estado en que se lo puede dejar.
Los límites son los de WCAG 2.2 AA. La medida está en ``tools/tablero_legible.py``."""

from __future__ import annotations

import copy
import re
from itertools import combinations, pairwise

import pytest
from test_tablero_maqueta import ENCIMADOS
from test_tablero_pantallas import DESBORDES, abre, sitio  # noqa: F401
from test_tablero_personal import _pon as _guarda
from test_tablero_personal import _vista, dia_con_modelos, dia_real  # noqa: F401
from test_tablero_vivo import _en_sala

from tools import tablero_legible as legible

MODOS = ["light", "dark"]
DIALOGO = "dialog[open]"


def _pon(page, modo: str) -> None:
    page.evaluate("(m) => { document.documentElement.dataset.theme = m; }", modo)


def _toca(selector: str, cual: int = 0):
    def va(page) -> str:
        page.locator(selector).nth(cual).click()
        page.wait_for_selector(DIALOGO)
        return DIALOGO
    return va


def _capa(*ids: str):
    """Elige el tema en el mapa y, si tiene varias, la capa."""
    def va(page) -> str:
        for id_ in ids:
            page.locator(f"[data-capa='{id_}']").last.click()
        return "body"
    return va


def _plegado(*secciones):
    """Siempre queda una abierta: se mide cada sección plegada en alguna de las vistas."""
    def llega(page) -> str:
        for s in secciones:
            page.locator(f"[data-seccion='{s}'] .tb-pliega[aria-expanded='true']").click()
        assert page.locator(".tb-plegada:visible").count() == len(secciones)
        return "body"
    return llega


def _anchos(afuera: int, mapa: int, adentro: int):
    """El ancho que la persona dejó guardado: aquí, el mínimo de una sección o de dos."""
    def llega(page) -> str:
        _guarda(page, _vista(anchos={"afuera": afuera, "mapa": mapa, "adentro": adentro}))
        page.wait_for_selector(".tb-p1.tb-anchos")
        return "body"
    return llega


def _cursor(page) -> str:
    legible.con_cursor(page)
    return "body"


def _globo(page) -> str:
    page.locator("[data-explica^='tema:']").first.hover()
    page.locator("[role=tooltip]:visible").first.wait_for()
    return "[role=tooltip]"


def _sala(page) -> str:
    _en_sala(page)
    return "body"


def _igual(page) -> str:
    return "body"


#: Cada estado: en qué pantalla, cómo se llega a él y qué queda encima.
ESTADOS = {
    "como abre": ("", _igual), "con el cursor encima": ("", _cursor), "plegados el mapa y el frente interno": ("", _plegado("mapa", "adentro")), "plegado el frente externo": ("", _plegado("afuera")),
    "el frente externo angosto": ("", _anchos(34, 51, 15)), "el mapa angosto": ("", _anchos(57, 28, 15)), "en la sala": ("", _sala), "un globo": ("", _globo),
    "un tema": ("", _toca("[data-tema]")), "la «i» de un número": ("", _toca(".tb-i")), "Personalizar": ("", _toca("button:text-is('Personalizar')")),
    "el mapa, lo más grave": ("", _capa("grave")), "el mapa, lluvia": ("", _capa("lluvia-gente", "lluvia")), "el mapa, dengue": ("", _capa("dengue")),
    "lo que viene": ("#/viene", _igual), "lo que viene, con el cursor": ("#/viene", _cursor), "lo que viene, en la sala": ("#/viene", _sala),
    "indicadores": ("#/indicadores", _igual),
}


@pytest.mark.browser
@pytest.mark.parametrize("modo", MODOS)
@pytest.mark.parametrize("estado", ESTADOS)
def test_todo_se_lee(abre, dia_con_modelos, estado, modo):  # noqa: F811
    ruta, llega = ESTADOS[estado]
    page, _ = abre(dia_con_modelos, ruta=ruta)
    _pon(page, modo)
    raiz = llega(page)
    assert len(legible.mide(page, raiz)) >= 3, "se midió algo"
    assert legible.no_se_leen(page, raiz) == []


def _sin_datos(dia: dict) -> dict:
    dia = copy.deepcopy(dia)
    for i in dia["externo"]["indicadores"]:
        i.update(estado="sin_dato", valor=None, nivel=None, motivo="No respondió", datosHasta=None)
    return dia


@pytest.mark.browser
@pytest.mark.parametrize("modo", MODOS)
@pytest.mark.parametrize("ruta", ["", "#/viene"])
def test_lo_que_falta_tambien_se_lee(abre, dia_con_modelos, ruta, modo):  # noqa: F811
    page, _ = abre(_sin_datos(dia_con_modelos), ruta=ruta)
    _pon(page, modo)
    assert legible.no_se_leen(page) == []


@pytest.mark.browser
@pytest.mark.parametrize("modo", MODOS)
@pytest.mark.parametrize("ruta", ["", "#/viene"])
def test_en_el_celular_se_lee_entero(abre, dia_con_modelos, ruta, modo):  # noqa: F811
    page, _ = abre(dia_con_modelos, ruta=ruta, ancho=390, alto=5000)
    _pon(page, modo)
    assert legible.no_se_leen(page) == []


@pytest.mark.browser
@pytest.mark.parametrize("modo", MODOS)
def test_los_niveles_no_se_confunden_con_daltonismo(abre, modo):  # noqa: F811
    """Cada par de niveles se separa en las cuatro formas de ver, en la luz y en el mapa. Aparte, cada nivel tiene su figura."""
    page, _ = abre()
    _pon(page, modo)
    luces, mapa = ([f"{de}{k}" for k in niveles] for de, niveles in (("--tb-luz-", (3, 2, 1, 0)), ("--amap-r", (3, 2, 1))))
    assert _se_confunden(legible.colores(page, luces)) + _se_confunden(legible.colores(page, mapa)) == []


def _se_confunden(son: dict[str, tuple]) -> list[tuple]:
    """Los pares que alguien no separa lado a lado."""
    pares = [(a, b, vista, round(legible.distancia(son[a], son[b], vista), 1)) for a, b in combinations(son, 2) for vista in legible.VISTAS]
    return [p for p in pares if p[-1] < 8]


def tonos_del_mapa(page, cinco: bool) -> list[tuple]:
    """Los colores que de verdad pinta el mapa, del más bajo al más alto. ``cinco``: el de cinco cortes («Dónde coinciden» y los de alimentos)."""
    crudos = page.evaluate("""(cinco) => { const caja = document.createElement('div'); if (cinco) caja.className = 'tb-de-5';
      caja.innerHTML = `<svg class="tb-mapa-svg">${[0, 1, 2, 3, 4, 5].map((k) => `<path class="tb-zt${k}"/>`).join('')}</svg>`; document.querySelector('.tb-main').append(caja);
      const son = [...caja.querySelectorAll('path')].map((e) => getComputedStyle(e).fill); caja.remove(); return son; }""", cinco)
    son = [tuple(int(x) for x in re.findall(r"\d+", c)[:3]) for c in crudos]
    return son if cinco else son[:5]


def _van_oscureciendo(son: list[tuple], modo: str) -> None:
    luz = [float(legible.luminancia(c)) for c in son]
    pasos = [(max(a, b) + 0.05) / (min(a, b) + 0.05) for a, b in pairwise(luz)]
    assert modo == "dark" or luz == sorted(luz, reverse=True), luz
    assert min(pasos) >= 1.12, pasos


def semaforo(son: list[tuple], modo: str) -> None:
    _van_oscureciendo(son, modo)
    gris, *amarillos, ambar, rojo = son
    assert max(gris) - min(gris) < 40, "lo normal es gris"
    assert all(min(c[:2]) > c[2] for c in amarillos), "amarillos"
    assert 100 < ambar[1] < 170 and rojo[1] < 60 < rojo[0], "ámbar y rojo"


@pytest.mark.browser
@pytest.mark.parametrize("modo", MODOS)
def test_los_tonos_del_mapa_van_en_escalera(abre, modo):  # noqa: F811
    """Gris, amarillos, ámbar y rojo. En claro, cada uno es más oscuro que el anterior; en oscuro el rojo no puede ser el más claro sin volverse rosado,
    y basta con que dos seguidos no se confundan sin color. En los dos, también en un proyector lavado."""
    page, _ = abre()
    _pon(page, modo)
    for cinco in (False, True):
        semaforo(tonos_del_mapa(page, cinco), modo)


#: Los trazos del mapa que casi igualan al fondo y no llevan el linde.
SIN_LINDE = """() => [...document.querySelectorAll('.tb-mapa-svg path[data-depto]:is(.tb-zt0, .tb-zt1, .tb-zt2, .tb-z0)')].filter((e) => e.checkVisibility())
  .map((e) => getComputedStyle(e).stroke)"""


@pytest.mark.browser
@pytest.mark.parametrize("modo", MODOS)
def test_el_contorno_de_los_tonos_bajos_dibuja_el_pais(abre, dia_real, modo):  # noqa: F811
    """El gris no llega a 3 a 1 contra el fondo: sin su contorno, el país pierde la forma."""
    page, _ = abre(dia_real)
    _pon(page, modo)
    c = legible.colores(page, ["--tb-linde", "--tb-gris", "--bg-elev", "--bg-sunk"])
    linde = c.pop("--tb-linde")
    assert {k: float(legible.razon(linde, v)) for k, v in c.items() if legible.razon(linde, v) < legible.GRANDE} == {}
    trazos = page.evaluate(SIN_LINDE)
    assert trazos and set(trazos) == {"rgb({}, {}, {})".format(*(round(x) for x in linde[:3]))}


#: De cada «i» y cada color de tema, si el dedo la acierta a ``y`` px de su centro hacia arriba o abajo y a 20 hacia afuera.
ACIERTA = """() => [...document.querySelectorAll('.tb-tema .tb-i, .tb-tema .tb-tono')].filter((e) => e.checkVisibility()).flatMap((e) => {
  e.scrollIntoView({ block: 'center' });
  const r = e.getBoundingClientRect(), x = r.right - 12, y = r.top + r.height / 2, mal = [];
  for (const [dx, dy] of e.matches('.tb-i') ? [[0, -18], [0, 18], [-20, 0], [20, 0]] : [[0, -24], [20, 0], [0, 0]])
    if (!e.contains(document.elementFromPoint(x + dx, y + dy))) mal.push([e.className, e.closest('.tb-tema').querySelector('h3').innerText, dx, dy]);
  return mal; })"""


@pytest.mark.browser
def test_en_el_telefono_la_i_y_el_color_se_tocan_mas_grandes_de_lo_que_se_ven(abre, dia_real):  # noqa: F811
    page, _ = abre(dia_real, ancho=390, alto=844)
    assert page.locator(".tb-tema .tb-i:visible").count() > 5
    assert page.evaluate(ACIERTA) == []
    assert page.evaluate("document.documentElement.scrollWidth") <= 390
    page.locator(".tb-tema .tb-i:visible").first.scroll_into_view_if_needed()
    assert page.locator(".tb-tema .tb-i:visible").first.bounding_box()["width"] == 24, "se ve igual de chica"


@pytest.mark.browser
@pytest.mark.parametrize("modo", MODOS)
def test_el_aro_del_foco_se_ve(abre, modo):  # noqa: F811
    page, _ = abre()
    _pon(page, modo)
    c = legible.colores(page, ["--focus", "--bg", "--bg-elev", "--bg-sunk"])
    assert min(float(legible.razon(c["--focus"], c[f])) for f in ("--bg", "--bg-elev", "--bg-sunk")) >= legible.GRANDE


def test_las_cuentas_dan_lo_que_ya_se_sabe():
    """Contra valores publicados: negro sobre blanco es 21 (WCAG) y #767676 es el gris más claro que pasa 4,5."""
    assert legible.razon((0, 0, 0), (255, 255, 255)) == pytest.approx(21)
    assert legible.razon((118, 118, 118), (255, 255, 255)) >= 4.5 > legible.razon((119, 119, 119), (255, 255, 255))
    assert legible.distancia((0, 0, 0), (255, 255, 255)) == pytest.approx(100, abs=0.01)
    assert legible.distancia((255, 0, 0), (0, 160, 0), "deuteranopia") < legible.distancia((255, 0, 0), (0, 160, 0))


@pytest.mark.parametrize("malos, sale", [(5, 9.0), (6, 2.0)])
def test_un_borde_suavizado_se_tolera_y_una_mancha_no(malos, sale):
    assert legible.en_el_corte([(9.0, 101 - malos), (2.0, malos)], legible.TOLERA) == sale


# --- Lo que lo pone difícil ------------------------------------------------------------------------------------------------

#: Lo que nadie puede dejar de leer: la frase de arriba, las cifras y los nombres de los temas.
LO_PRINCIPAL = (".tb-cab h1", ".tb-num > b", ".tb-tema-cab h3", ".tb-bloque-num b")


@pytest.mark.browser
@pytest.mark.parametrize("modo", MODOS)
@pytest.mark.parametrize("ruta", ["", "#/viene"])
def test_con_un_proyector_lavado_se_lee_lo_principal(abre, dia_con_modelos, ruta, modo):  # noqa: F811
    """Con la luz de la sala prendida, el negro del proyector llega a un quinto del blanco: el contraste de 21 baja a menos de 6."""
    page, _ = abre(dia_con_modelos, ruta=ruta, ancho=1920, alto=1080)
    _pon(page, modo)
    son = [f for s in LO_PRINCIPAL if page.locator(f"{s}:visible").count() for f in legible.mide(page, "body", luz_de_sala=0.2, solo=s)]
    assert len(son) >= 10
    assert [str(f) for f in son if f.razon < 3] == []


@pytest.mark.browser
@pytest.mark.parametrize("modo", MODOS)
@pytest.mark.parametrize("ruta", ["", "#/viene"])
def test_al_doble_de_tamano_no_se_corta_ni_se_desliza_de_lado(abre, dia_con_modelos, ruta, modo):  # noqa: F811
    """Un zoom del 200 % en una portátil deja la mitad de ancho: es lo que pide WCAG 1.4.4 y 1.4.10."""
    page, _ = abre(dia_con_modelos, ruta=ruta, ancho=683, alto=6000)
    _pon(page, modo)
    assert page.evaluate("document.documentElement.scrollWidth") <= 683
    assert page.evaluate(ENCIMADOS) == []
    assert legible.no_se_leen(page) == []


def _con_textos_largos(dia: dict) -> dict:
    """Nombres y motivos que ninguna fuente ha dado todavía, pero puede dar."""
    dia = copy.deepcopy(dia)
    for i in dia["externo"]["indicadores"]:
        i["ambito"]["nombre"] += " de Todos los Santos y Alrededores" if i["ambito"]["nivel"] != "nacional" else ""
        if i.get("motivo"):
            i["motivo"] = "El servidor de la institución contestó con una página de mantenimiento sin fecha de retorno, y se conserva la última lectura"
    return dia


@pytest.mark.browser
@pytest.mark.parametrize("ruta", ["", "#/viene"])
@pytest.mark.parametrize("ancho, alto", [(1366, 768), (1920, 1080)])
def test_con_textos_largos_nada_se_encima_ni_se_corta(abre, dia_con_modelos, ruta, ancho, alto):  # noqa: F811
    page, _ = abre(_con_textos_largos(dia_con_modelos), ruta=ruta, ancho=ancho, alto=alto)
    assert page.evaluate(ENCIMADOS) == []
    assert page.evaluate(DESBORDES) == []
    assert legible.no_se_leen(page) == []


def test_la_medida_reconoce_lo_que_no_se_lee():
    """Los extremos conocidos: negro sobre blanco es 21, y el gris #777 no llega a 4,5 por poco."""
    assert round(float(legible.razon((0, 0, 0), (255, 255, 255))), 1) == 21
    assert round(float(legible.razon((119, 119, 119), (255, 255, 255))), 2) == 4.48
    assert legible.distancia((201, 106, 0), (168, 132, 0), "deuteranopia") < 2, "el ámbar y el amarillo de antes, iguales para uno de cada veinte hombres"


@pytest.mark.parametrize("fila, se_ve", [(97, False), (94, True)])
def test_lo_que_toca_solo_el_borde_de_la_franja_de_las_letras_no_es_su_fondo(fila, se_ve):
    """Un renglón de 14 px que termina en 100,4: sus letras llegan a 97,6. En GitHub la raya del pie de una lista, un píxel más abajo que ellas, contaba
    como fondo de «13:12» y daba 4,30 a 1."""
    foto = legible.Image.new("RGB", (40, 120), "white")
    foto.paste((90, 90, 90), (0, fila, 40, fila + 1))
    assert (len(legible._fondo(foto, [0, 86.4, 40, 100.4])) == 2) is se_ve


@pytest.mark.browser
def test_lo_que_corre_se_mide_contra_su_propio_fondo(browser, monkeypatch):
    """La cinta de avisos sigue andando mientras se toma la foto: en un equipo lento, el borde de al lado quedaba donde estaba la hora."""
    page = browser.new_page()
    # Va y viene sin salir de la ventana, con una raya a cada lado: así da igual en qué momento se mida.
    raya = '<i style="width:600px;background:#555"></i>'
    page.set_content(f"""<div id="tren" style="display:flex;width:max-content;margin-left:-600px">{raya}<span style="color:#555;margin:0 3px">10:00</span>{raya}</div>""")
    page.evaluate("document.querySelector('#tren').animate([{ transform: 'translateX(20px)' }, { transform: 'translateX(620px)' }], { duration: 3000, iterations: Infinity, direction: 'alternate' })")
    page.wait_for_timeout(300)  # ya andando, como la cinta: la que se para en su primer cuadro se dibuja unos píxeles corrida
    foto = page.screenshot
    monkeypatch.setattr(page, "screenshot", lambda **k: (page.wait_for_timeout(400), foto(**k))[1])
    assert [f.texto for f in legible.mide(page)] == ["10:00"]
    assert legible.no_se_leen(page) == []
    assert page.evaluate("document.getAnimations().map((a) => a.playState)") == ["running"], "después de medir, sigue"
    page.close()
