"""Las rondas (``tools/rondas``): un usuario automático que camina por el sitio y unos jueces que dicen si algo se rompió.

Cada juez se prueba con una página que tiene la falla y otra igual sin ella: un juez que nunca avisa, o que avisa
siempre, falla aquí. Las páginas son sintéticas y mínimas; lo que hallan en el sitio de verdad lo mide el banco
(``tools/rondas/banco.py``, con fallas reales ya arregladas).
"""

import json
import random

import pytest

from tools.rondas import __main__ as ronda
from tools.rondas import banco, climas, pasos, perder, repaso
from tools.rondas import caminata as cam
from tools.rondas.reduce import acortar

BASE = "http://ronda.test/"


# --- Sin navegador --------------------------------------------------------------------------------------------------

def test_acortar_deja_los_pasos_que_hacen_falta_y_en_orden():
    """La falla necesita el 3 y después el 7: de 20 pasos quedan esos dos."""
    def falla(xs):
        return 3 in xs and 7 in xs and xs.index(3) < xs.index(7)
    assert acortar(list(range(20)), falla, 200) == [3, 7]


def test_acortar_no_gasta_mas_repeticiones_que_su_presupuesto():
    veces = []
    acortar(list(range(64)), lambda xs: veces.append(1) or 63 in xs, 10)
    assert len(veces) <= 10


def test_acortar_no_inventa_si_la_falla_no_se_repite():
    assert acortar([1, 2, 3], lambda _xs: False, 50) == [1, 2, 3]


def test_la_misma_semilla_da_la_misma_caminata():
    assert [cam.planear(s) for s in range(40)] == [cam.planear(s) for s in range(40)]
    assert len({(p.version, p.pantalla, p.clima.split(":")[0]) for p in map(cam.planear, range(200))}) > 20


def _control(k, **kw):
    return {"k": k, "n": 0, "tag": "button", "tipo": "", "texto": k, "href": "", **kw}


def test_se_toca_primero_lo_que_menos_se_ha_tocado():
    azar = random.Random(1)
    controles = [_control("gastado"), _control("nuevo")]
    elegidos = [pasos.elegir(azar, controles, {"gastado": 30}).a for _ in range(200)]
    assert elegidos.count("nuevo") > 180


@pytest.mark.parametrize("c,en_vivo,toca", [
    (_control("Ver", href="#/mapa"), True, True),
    (_control("SENAMHI", href="https://www.senamhi.gob.pe/"), False, False),
    (_control("Llamar", href="tel:115"), False, False),
    (_control("Tablero", href="tablero/"), False, False),
    (_control("Suscribirme"), False, True),
    (_control("Suscribirme"), True, False),
    (_control("correo", tag="input", tipo="email"), True, False),
])
def test_lo_que_una_ronda_puede_tocar(c, en_vivo, toca):
    """Nunca un sitio ajeno, una llamada ni las páginas con cuenta; en el sitio publicado, tampoco lo que escribe."""
    assert pasos.tocable(c, BASE, en_vivo) is toca


def _falla(juez="tapado", vista="mapa", detalle="tocar «A»: lo tapa div", n=3):
    return cam.Falla(juez, vista, detalle, cam.Plan(1), [["clic", "a", 0]] * n)


def test_dos_tropiezos_con_lo_mismo_son_una_falla_y_queda_el_mas_corto():
    a, b, otra = _falla(detalle="mide 415 px en 390", n=9), _falla(detalle="mide 402 px en 390", n=2), _falla(vista="zona")
    distintas, veces = ronda.unicas([a, b, otra])
    assert [len(f.pasos) for f in distintas] == [2, 3]
    assert veces[a.firma] == 2


def test_el_informe_dice_los_pasos_en_palabras():
    f = {**cam.a_json(_falla(n=1)), "caminatas": 2, "foto": None, "veces": "3 de 3"}
    doc = {"caminatas": 5, "pasos": 40, "controles_distintos": 7, "segundos": 9, "semilla": 1, "fallas": [f], "rotas": []}
    t = ronda.informe(doc)
    assert "### tapado en #/mapa (2 caminatas; repetida: 3 de 3)" in t and "1. tocar «" in t


def test_el_banco_cuenta_solo_la_alarma_que_sale_con_la_falla_y_no_sin_ella():
    caso = {"id": "x", "senal": "tapado .*Más"}
    malo = {"firmas": {"1": "tapado · #/boletin · tocar «Más»", "2": "red · #/ · 404"}}
    assert banco.evaluar(caso, malo, {"firmas": {}}) == {"id": "x", "hallada": True, "con": ["tapado · #/boletin · tocar «Más»"], "otras": 1}
    assert not banco.evaluar(caso, malo, malo)["hallada"]


def test_los_climas_se_dicen_en_palabras_y_solo_los_que_pasan_exigen_recuperarse():
    for s in range(300):
        c = cam.planear(s).clima
        assert ":" not in climas.en_palabras(c)
    assert climas.se_recupera("archivo:feed.json:una-vez") and not climas.se_recupera("archivo:feed.json:500")


# --- Con navegador: cada juez, con la falla y sin ella ----------------------------------------------------------------

LARGO = "Texto de relleno para que la página no parezca vacía a quien la mira. "
MARCO = """<!doctype html><html lang="es"><head><title>x</title><style>body{{margin:0;font:16px/1.4 sans-serif}}{css}</style></head><body>
<header><nav id="nav"><a href="#/" data-route="" aria-current="{actual}">Resumen</a> <a href="#/mapa" data-route="mapa">Mapa</a></nav></header><div id="banner"></div>
<main id="main"><h1>Título</h1><p>{largo}</p>{cuerpo}</main>
<script>{js}; document.dispatchEvent(new Event('view:ready'));</script></body></html>"""
PANEL = '<button aria-expanded="true" aria-controls="p">Más</button><ul id="p" style="{estilo}"><li>Una opción</li></ul>'
FILA = "<li>Aviso meteorológico del SENAMHI por lluvias intensas en la costa norte</li>"
#: juez: (con la falla, sin ella). Lo que cambia entre las dos es solo la falla.
JUECES = {
    "error-js": ({"js": "setTimeout(() => { nada.x })"}, {"js": "dispatchEvent(new ErrorEvent('error', { message: 'ResizeObserver loop completed with undelivered notifications.' }))"}),
    "texto-roto": ({"cuerpo": "<p>Hay undefined avisos</p>"}, {"cuerpo": "<p>Hay dos avisos</p>"}),
    "uno-plural": ({"cuerpo": "<p>Los <b>1</b> datos de esta vista</p>"}, {"cuerpo": "<p>Los <b>11</b> datos de esta vista y 0,1 puntos</p>"}),
    "desborde": ({"cuerpo": '<div style="width:3000px">ancho</div>'}, {"cuerpo": '<div style="overflow:auto"><div style="width:3000px">ancho</div></div>'}),
    "encimado": ({"cuerpo": '<div style="position:relative"><p>Una frase cualquiera</p><p style="position:absolute;margin:0;top:2px;left:3px">Otra frase encima</p></div>'},
                 {"cuerpo": "<div><p>Una frase cualquiera</p><p>Otra frase debajo</p></div>"}),
    "vacia": ({"largo": "", "cuerpo": ""}, {}),
    "titular": ({"cuerpo": "<h1>Otro</h1>"}, {"cuerpo": "<h2>Otro</h2>"}),
    "pestana": ({"actual": "false"}, {}),
    "id-repetido": ({"cuerpo": '<i id="a"></i><i id="a"></i>'}, {"cuerpo": '<i id="a"></i><i id="b"></i>'}),
    "sin-nombre": ({"cuerpo": '<button><svg aria-hidden="true" width="9" height="9"></svg></button>'},
                   {"cuerpo": '<button aria-label="Cerrar"><svg aria-hidden="true" width="9" height="9"></svg></button>'}),
    "abierto-sin-verse": ({"cuerpo": PANEL.format(estilo="visibility:hidden")}, {"cuerpo": PANEL.format(estilo="")}),
    "icono-gigante": ({"cuerpo": '<p><svg aria-hidden="true" width="300" height="300" viewBox="0 0 9 9"><path d="M0 0h9"/></svg> Aviso</p>'},
                      {"cuerpo": '<p><svg aria-hidden="true" width="18" height="18" viewBox="0 0 9 9"><path d="M0 0h9"/></svg> Aviso</p>'}),
    "duplicado": ({"cuerpo": f"<ul>{FILA}{FILA}</ul>"}, {"cuerpo": f"<ul>{FILA}{FILA.replace('norte', 'sur')}</ul>"}),
}
FICHA = "<tr><td>2023-03-15</td><td>Huaico en Cuenca, Huarochirí, Lima</td><td><details><summary>El…</summary>El código es {}</details></td></tr>"
#: Lo que las rondas tomaron por una falla y no lo era: la del 28-12-2026 a las 13:19, en la Memoria.
FALSAS = [
    ("duplicado", "<table><tbody>" + FICHA.format(167521) + FICHA.format(167522) + "</tbody></table>"),
    ("encimado", "<table><tbody>" + ("<tr><td style='width:120px'><details><summary>Huaico registrado en el SINPAD</summary>" + "Emergencia registrada en el SINPAD. " * 9
                                     + "</details></td></tr>") * 2 + "</tbody></table>"),
]


def _html(kw: dict) -> str:
    return MARCO.format(**{"css": "", "largo": LARGO, "cuerpo": "", "js": "", "actual": "page", **kw})


@pytest.fixture
def sirve(browser):
    """Una caminata que abre estas páginas sintéticas en vez del sitio."""
    abiertas = []

    def _abre(html: str, jueces=cam.TODOS, clima="bueno"):
        class Navegador:
            @staticmethod
            def new_context(**kw):
                ctx = browser.new_context(**kw)
                ctx.route(f"{BASE}**", lambda r: r.fulfill(status=200, content_type="application/json", body="{}") if ".json" in r.request.url
                          else r.fulfill(status=200, content_type="text/html; charset=utf-8", body=html))
                return ctx
        c = cam.Caminata(Navegador, BASE, cam.Plan(1, clima=clima), jueces)
        c.paciencia = 300
        abiertas.append(c)
        c.abrir()
        return c
    yield _abre
    for c in abiertas:
        c.cerrar()


@pytest.mark.browser
def test_cada_juez_de_pagina_tiene_su_par():
    assert set(JUECES) == set(cam.DE_PAGINA)


@pytest.mark.browser
@pytest.mark.parametrize("juez", list(JUECES))
def test_el_juez_ve_su_falla_y_calla_sin_ella(sirve, juez):
    mala, buena = JUECES[juez]
    for kw, espera in ((mala, True), (buena, False)):
        c = sirve(_html(kw), (juez,))
        c.juzgar()
        assert [f.juez for f in c.res.fallas] == ([juez] if espera else []), f"{juez}, con la falla: {espera}: {[f.detalle for f in c.res.fallas]}"


@pytest.mark.browser
@pytest.mark.parametrize("juez, cuerpo", FALSAS)
def test_una_falsa_alarma_de_una_ronda_no_vuelve(sirve, juez, cuerpo):
    c = sirve(_html({"cuerpo": cuerpo}), (juez,))
    c.juzgar()
    assert [f.detalle for f in c.res.fallas] == []


def _un_paso(c, tipo: str, texto: str, valor=0) -> list:
    k = next(x["k"] for x in c._js("window.__ronda.controles()") if texto in x["texto"])
    c.dar(pasos.Paso(tipo, k, valor))
    return [f.juez for f in c.res.fallas]


@pytest.mark.browser
@pytest.mark.parametrize("cuerpo,js,espera", [
    ("<button>Actualizar</button>", "", ["sin-efecto"]),
    ("<button>Actualizar</button>", "document.querySelector('button').onclick = (e) => { e.target.dataset.x = 1; }", []),
    ("<button>Actualizar</button>", "document.querySelector('button').onclick = () => setTimeout(() => document.body.append('listo'), 900)", []),
    ('<button>Actualizar</button><div style="position:fixed;inset:0;background:#fff8"></div>', "", ["tapado"]),
    ('<details><summary>Actualizar</summary>Más</details>', "", []),
    ("<button>Actualizar</button>", "document.querySelector('button').onclick = () => location.reload()", []),
])
def test_tocar_un_control_que_no_hace_nada_o_que_algo_tapa(sirve, cuerpo, js, espera):
    c = sirve(_html({"cuerpo": cuerpo, "js": js}), ("sin-efecto", "tapado"))
    assert _un_paso(c, "clic", "Actualizar") == espera


@pytest.mark.browser
@pytest.mark.parametrize("cierra", [True, False])
def test_escape_cierra_lo_que_esta_abierto(sirve, cierra):
    js = "addEventListener('keydown', (e) => { if (e.key === 'Escape') document.querySelector('.nav-menu').hidden = true; })" if cierra else ""
    c = sirve(_html({"cuerpo": '<div class="nav-menu">Menú</div>', "js": js}), ("no-cierra",))
    c.dar(pasos.Paso("tecla", "Escape", 1))
    assert [f.juez for f in c.res.fallas] == ([] if cierra else ["no-cierra"])


@pytest.mark.browser
@pytest.mark.parametrize("siempre", ["", "Dato actual no disponible."])
@pytest.mark.parametrize("dice,espera", [("No se pudo leer el mapa.", []), ("Sin novedades.", ["falla-silenciosa"])])
def test_un_archivo_que_no_llega_se_tiene_que_decir(sirve, siempre, dice, espera):
    """Con ``siempre``: lo que la página dice todos los días de otra cosa no cuenta como aviso."""
    js = "fetch('data/feed.json').then((r) => r.json()).catch(() => { document.querySelector('main').append(%s); })" % json.dumps(dice)
    c = sirve(_html({"js": js, "cuerpo": f"<p>{siempre}</p>"}), ("falla-silenciosa",), "archivo:feed.json:500")
    c.juzgar()
    assert [f.juez for f in c.res.fallas] == espera


@pytest.mark.browser
@pytest.mark.parametrize("dice,espera", [("", ["no-carga"]), ("No se pudo cargar la publicación.", [])])
def test_una_pestana_que_nunca_termina_de_cargar(sirve, dice, espera):
    c = sirve(_html({"cuerpo": f"<p>{dice}</p>"}).replace("document.dispatchEvent(new Event('view:ready'));", ""), ("no-carga",))
    c.juzgar()
    assert [f.juez for f in c.res.fallas] == espera


@pytest.mark.browser
@pytest.mark.parametrize("queda", [True, False])
def test_la_gemela_ve_lo_que_quedo_pegado_de_la_caminata(sirve, queda):
    """Tocar «Atenuar» deja la cabecera apagada. Si al cambiar de pestaña se quita, no hay falla."""
    js = ("document.querySelector('button').onclick = () => { for (const a of document.querySelectorAll('#nav a')) a.style.opacity = .3; };"
          "addEventListener('hashchange', () => { %s document.dispatchEvent(new Event('view:ready')); });"
          % ("" if queda else "for (const a of document.querySelectorAll('#nav a')) a.style.opacity = '';"))
    c = sirve(_html({"cuerpo": "<button>Atenuar</button>", "js": js}), ("gemela",))
    _un_paso(c, "clic", "Atenuar")
    c.gemela()
    assert [f.juez for f in c.res.fallas] == (["gemela"] if queda else [])


def test_la_muestra_no_cambia_la_firma_y_la_cabecera_es_una_sola():
    """Veinte filas repetidas en la misma tabla son una falla; el mismo botón sin nombre en doce pestañas, también."""
    a, b = (_falla("duplicado", detalle=f"una línea sale dos veces en tbody · por ejemplo «{x}»") for x in ("uno", "dos"))
    assert a.firma == b.firma != _falla("duplicado", detalle="una línea sale dos veces en ul · por ejemplo «uno»").firma
    assert _falla("sin-nombre", "mapa").firma == _falla("sin-nombre", "zona").firma
    assert _falla("tapado", "mapa").firma != _falla("tapado", "zona").firma


# --- El repaso: lo mismo en todas partes ------------------------------------------------------------------------------

def test_el_repaso_pasa_por_cada_pestana_version_y_pantalla_y_mezcla_los_tipos():
    todas = repaso.tareas()
    assert len(todas) == len(set(todas)) and {t.tipo for t in todas} == set(repaso.TIPOS) == set(repaso.DONDE)
    assert {(t.vista, t.version, t.pantalla) for t in todas if t.tipo == "abrir" and not t.arg} == {(v, s, p) for v in pasos.RUTAS for s in "AB" for p in repaso.PANTALLAS}
    # Un plazo corto no deja un tipo entero afuera: los primeros son uno de cada uno.
    assert {t.tipo for t in todas[:len(repaso.TIPOS)]} == set(repaso.TIPOS)
    assert {t.tipo for t in repaso.tareas(["mirar"])} == {"mirar"}


ABRE = "const b = document.querySelector('main button'), p = document.querySelector('#p'); const pon = (si) => { p.hidden = !si; b.setAttribute('aria-expanded', si); }; b.onclick = () => pon(p.hidden);"
ESCAPE = "addEventListener('keydown', (e) => { if (e.key === 'Escape') pon(false); });"
AFUERA = "addEventListener('click', (e) => { if (!p.contains(e.target) && e.target !== b) pon(false); });"
LISTA = '<button aria-expanded="false" aria-controls="p">Más</button><ul id="p" hidden style="position:absolute;background:#cde;{}"><li><a href="#/mapa">Una opción</a></li></ul>'


@pytest.mark.browser
@pytest.mark.parametrize("estilo,js,espera", [
    ("", ESCAPE + AFUERA, []),
    ("", AFUERA, ["no-cierra"]),
    ("", ESCAPE, ["no-cierra"]),
    # Está en la página, ocupa su lugar y no se ve: lo que pasaba con los menús de la versión B.
    ("clip-path:inset(0 0 100% 0)", ESCAPE + AFUERA, ["abierto-sin-verse", "tapado"]),
    # Fijo y con la lista bajo el borde de la pantalla: desplazar la página no la trae.
    ("position:fixed;top:700px;padding-top:200px", ESCAPE + AFUERA, ["tapado"]),
])
def test_lo_que_se_abre_se_ve_se_puede_tocar_y_se_cierra(sirve, estilo, js, espera):
    c = sirve(_html({"cuerpo": LISTA.format(estilo), "js": ABRE + js}), ("abierto-sin-verse", "tapado", "no-cierra"))
    repaso._abrir(c, repaso.Tarea("abrir", "A", "computadora", "mapa"))
    assert [f.juez for f in c.res.fallas] == espera, [f.detalle for f in c.res.fallas]


@pytest.mark.browser
@pytest.mark.parametrize("color,espera", [("#ff6b6b", ["contraste"]), ("#a00000", [])])
def test_el_contraste_se_mide_en_los_dos_temas(sirve, color, espera):
    """La falla solo está en el tema oscuro: con el claro no basta."""
    css = f".x{{{{color:#fff;background:#700}}}} @media (prefers-color-scheme: dark) {{{{ .x{{{{background:{color}}}}} }}}}".replace("{{", "{").replace("}}", "}")
    c = sirve(_html({"css": css, "cuerpo": '<p class="x">Rojo</p>'}), ("contraste",))
    repaso._mirar(c, None)
    assert [f.juez for f in c.res.fallas] == espera
    assert all("tema oscuro" in f.detalle for f in c.res.fallas)


@pytest.mark.browser
@pytest.mark.parametrize("contesta,espera", [("No encontré una respuesta.", 4), ("Llame al 116.", 0)])
def test_una_pregunta_de_todos_los_dias_tiene_respuesta(sirve, contesta, espera):
    """La página ya dice «No encontré…» en su ayuda: cuenta solo lo que contesta."""
    js = "document.querySelector('input').onkeydown = (e) => { if (e.key === 'Enter') document.querySelector('#r').textContent = %s + ' ' + e.target.value; }" % json.dumps(contesta)
    c = sirve(_html({"cuerpo": '<p>Si no encontré la respuesta, lo digo.</p><input aria-label="Pregunta"><p id="r"></p>', "js": js}), ("no-entiende",))
    repaso._preguntar(c, repaso.Tarea("preguntar", "A", "computadora", "asistente"))
    assert len(c.res.fallas) == espera


@pytest.mark.browser
@pytest.mark.parametrize("a,b,espera", [
    ("La publicación tiene 8 días sin actualizarse.", "Al día", ["se-contradice"]),
    ("La publicación tiene 8 días sin actualizarse.", "Sin revisar", []),
    ("Se actualiza cada día.", "Al día", []),
])
def test_dos_frases_que_no_pueden_ser_ciertas_a_la_vez(sirve, a, b, espera):
    c = sirve(_html({"cuerpo": f"<p>{a}</p><p>{b}</p>"}), ("se-contradice",))
    repaso._contradecir(c, None)
    assert [f.juez for f in c.res.fallas] == espera


@pytest.mark.browser
@pytest.mark.parametrize("olvida", [True, False])
def test_cambiar_de_version_no_cambia_lo_que_se_estaba_viendo(sirve, olvida):
    panel = ('<button id="ver-btn">Versión</button><div id="ver-pop"><label><input type="radio" name="sitio" value="A">A</label><label><input type="radio" name="sitio" value="B">B</label></div>'
             '<a href="#" aria-current="true">Cuencas</a><a href="#">Resumen</a>')
    arriba = "document.querySelector('header').append(document.querySelector('#ver-btn'), document.querySelector('#ver-pop'));"
    js = "document.querySelector('[value=B]').onchange = () => { const [c, r] = document.querySelectorAll('main > a'); c.removeAttribute('aria-current'); r.setAttribute('aria-current', 'true'); }" if olvida else ""
    c = sirve(_html({"cuerpo": panel, "js": arriba + js}), ("olvida",))
    repaso._conservar(c, repaso.Tarea("conservar", "A", "computadora", ""))
    assert [f.detalle for f in c.res.fallas] == (["cambiar de versión: estaba elegido «Cuencas» y ahora «Resumen»"] if olvida else [])


# --- Perder un archivo --------------------------------------------------------------------------------------------------

#: Una página que pinta tres renglones con un archivo. ``PIDE`` cambia según lo que hace cuando no llega.
PIDE = """let guardado = null;
const pinta = (d) => { document.querySelector('#d').innerHTML = (d || []).map((x) => `<p>${x}</p>`).join(''); };
const lee = () => { const ctl = new AbortController(); setTimeout(() => ctl.abort(), PLAZO); return fetch('data/lista.json', { signal: ctl.signal }).then((r) => r.json()); };
const abre = () => { (guardado || (guardado = lee().catch(() => FALLA))).then(pinta, () => {}).then(() => document.dispatchEvent(new Event('view:ready'))); };
addEventListener('hashchange', abre); abre();"""
DICE = "document.querySelector('#banner').textContent = 'No se pudo leer la lista.'"


@pytest.fixture
def sirve_lista(browser):
    abiertas = []

    def _abre(js: str):
        class Navegador:
            @staticmethod
            def new_context(**kw):
                ctx = browser.new_context(**kw)
                ctx.route(f"{BASE}**", lambda r: r.fulfill(status=200, content_type="application/json", body='["Piura uno", "Tumbes dos", "Lima tres"]') if "lista.json" in r.request.url
                          else r.fulfill(status=200, content_type="text/html; charset=utf-8", body=_html({"cuerpo": '<div id="d"></div>', "js": js}).replace("; document.dispatchEvent(new Event('view:ready'));", "")))
                return ctx
        c = cam.Caminata(Navegador, BASE, cam.Plan(1, inicio="mapa"), ("falla-silenciosa", "no-se-recupera"))
        abiertas.append(c)
        c.abrir()
        return c
    yield _abre
    for c in abiertas:
        c.cerrar()


@pytest.mark.browser
@pytest.mark.parametrize("plazo,falla,espera", [
    # Lo dice, lo vuelve a pedir y pone un plazo: ninguna.
    ("20000", f"{{ guardado = null; {DICE}; return []; }}", []),
    # Recuerda la falla como una lista vacía: no dice nada, y al volver sigue vacía.
    ("20000", "[]", ["falla-silenciosa", "no-se-recupera", "falla-silenciosa"]),
    # Lo dice, pero no lo vuelve a pedir.
    ("20000", f"{{ {DICE}; return []; }}", ["no-se-recupera"]),
    # Sin plazo: si el servidor no contesta, se queda callada para siempre.
    ("1e9", f"{{ guardado = null; {DICE}; return []; }}", ["falla-silenciosa"]),
])
def test_perder_un_archivo_se_dice_y_se_arregla_solo(sirve_lista, plazo, falla, espera):
    c = sirve_lista(PIDE.replace("PLAZO", plazo).replace("FALLA", falla if falla.startswith("{") else f"({falla})"))
    perder.repasar(c, repaso.Tarea("perder", "A", "computadora", "mapa"))
    assert [f.juez for f in c.res.fallas] == espera, [f.detalle for f in c.res.fallas]
    assert all("lista.json" in f.detalle for f in c.res.fallas)
