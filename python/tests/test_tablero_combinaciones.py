"""Las opciones de «Personalizar» juntas: cada una se probaba sola, y las fallas salían al cruzarlas (T710, T711).

El 30 de diciembre de 2026 se corrieron una vez las 8.064 combinaciones de diseño, estilo, plegadas, marcas y periodo en cuatro
pantallas, y 404 mezclas con lo demás. Aquí queda un recorrido corto: cada diseño con cada estilo, y lo que falló.
"""
import copy
import itertools
from datetime import datetime, timezone

import pytest
from test_tablero_maqueta import ENCIMADOS
from test_tablero_pantallas import abre, sitio  # noqa: F401 — fixtures
from test_tablero_periodo import dia_29  # noqa: F401 — fixture
from test_tablero_personal import _vista, dia_con_modelos, dia_real  # noqa: F401 — fixtures
from tools import tablero_legible as legible

pytestmark = pytest.mark.browser
expect = pytest.importorskip("playwright.sync_api").expect

EL_29 = datetime(2026, 12, 29, 18, 20, tzinfo=timezone.utc)
DISENOS = ["temas", "desglose", "certeza", "tira", "columnas", "matriz"]
ESTILOS = ["actual", "informe", "prensa", "control", "senal", "fichas"]
PERIODOS = ["temporada", "mes", "semana", "hoy"]
PERIODO_DICHO = {"temporada": "Total", "mes": "Último mes", "semana": "Última semana", "hoy": "Hoy"}
PLEGADAS = [[], ["afuera"], ["mapa"], ["adentro"], ["afuera", "mapa"], ["afuera", "adentro"], ["mapa", "adentro"]]
TEMAS = ["enfermedades", "inundacion", "huaicos", "servicios", "sanitario"]
#: Cambios de sobra para que «Vista personal» no entre junto al titular.
MUCHOS = {"marcas": True, "orden": {"tarjetas": TEMAS[::-1]}, "anchos": {"afuera": 57, "mapa": 28, "adentro": 15},
          "niveles": {t: {"metodo": "promedio", "pesos": {}} for t in TEMAS}}

#: Cambia la vista como si la cambiara otra pestaña, sin recargar, y espera a que quede dibujada.
_PON = """async (p) => {
  localStorage.setItem('enso-tablero-preferencias-v1', JSON.stringify(p));
  dispatchEvent(new StorageEvent('storage', { key: 'enso-tablero-preferencias-v1' }));
  for (let i = 0; i < 2; i++) { await new Promise((r) => requestAnimationFrame(() => requestAnimationFrame(r))); await document.fonts.ready; }
}"""
_ESTADO = """() => {
  const son = (s) => [...document.querySelectorAll(`.tb-hoja:not([hidden]) ${s}`)], pantalla = son('.tb-p1')[0], raiz = document.documentElement;
  return {
    clases: [...pantalla.classList], estilo: raiz.dataset.estilo || 'actual', modo: raiz.dataset.theme,
    plegadas: son('.tb-panel.tb-plegada').map((e) => e.dataset.seccion).sort(), marcas: son('.tb-tema .tb-luz svg').some((e) => e.checkVisibility()),
    periodo: [...document.querySelectorAll('[data-periodo][aria-pressed=true]')].map((e) => e.dataset.periodo)[0],
    alto: raiz.scrollHeight - innerHeight, lado: raiz.scrollWidth - innerWidth,
  };
}"""
#: En la cabecera de cada tema, un texto a la vista que pisa a otro o se sale del tema; en cada sección, una pieza de su cabecera que se sale.
_SALIDOS = """() => {
  const mal = [], ve = (e) => e.checkVisibility();
  for (const tema of document.querySelectorAll('.tb-hoja:not([hidden]) .tb-tema')) {
    const nodos = document.createTreeWalker(tema.querySelector('.tb-tema-cab'), NodeFilter.SHOW_TEXT), son = [];
    while (nodos.nextNode()) {
      const n = nodos.currentNode, r = document.createRange(); r.selectNodeContents(n);
      if (n.data.trim() && ve(n.parentElement) && !n.parentElement.closest('.visually-hidden, title')) for (const c of r.getClientRects()) if (c.width > 2) son.push({ c, t: n.data.trim().slice(0, 30), n });
    }
    for (const { c, t } of son) if (c.right > tema.getBoundingClientRect().right + 1) mal.push(`«${t}» se sale de su tema`);
    for (const a of son) for (const b of son) if (a.n !== b.n && a.c.left <= b.c.left && a.c.right > b.c.left + 1.5 && Math.min(a.c.bottom, b.c.bottom) - Math.max(a.c.top, b.c.top) > 8) mal.push(`«${a.t}» pisa «${b.t}»`);
  }
  for (const p of document.querySelectorAll('.tb-hoja:not([hidden]) .tb-cols > .tb-panel')) {
    const suyo = p.getBoundingClientRect();
    for (const e of p.querySelectorAll(':scope > header, :scope > header > *')) { const r = e.getBoundingClientRect(); if (ve(e) && r.width && (r.right > suyo.right + 1 || r.left < suyo.left - 1)) mal.push(`${p.dataset.seccion}: ${e.className || e.tagName} se sale ${Math.round(Math.max(r.right - suyo.right, suyo.left - r.left))} px`); }
  }
  return mal;
}"""


def _abre(abre, dia, request, ancho, alto, letra="browser", ahora=EL_29):  # noqa: F811
    return abre(dia, ancho=ancho, alto=alto, nav=request.getfixturevalue(letra), **({"ahora": ahora} if ahora else {}))[0]


def _no_se_aplico(p: dict, e: dict) -> list[str]:
    """Qué opción elegida no llegó a la pantalla."""
    pares = {"diseno": (f"tb-d-{p['diseno']}" in e["clases"], True), "estilo": (e["estilo"], p["estilo"]), "modo": (e["modo"], p["modo"]),
             "plegadas": (e["plegadas"], sorted(p["plegadas"])), "periodo": (e["periodo"], p["periodo"]),
             "marcas": (e["marcas"], p["marcas"] and "afuera" not in p["plegadas"])}
    return [f"{que}: se ve {ve}, se eligió {pide}" for que, (ve, pide) in pares.items() if ve != pide]


def _fallas(page, p: dict, ancho: int) -> list[str]:
    page.evaluate(_PON, p)
    e = page.evaluate(_ESTADO)
    mal = _no_se_aplico(p, e) + page.evaluate(_SALIDOS) + [f"encimados: {x}" for x in page.evaluate(ENCIMADOS)]
    if e["lado"] > 0:
        mal.append(f"se corre de lado {e['lado']} px")
    if ancho >= 1100 and e["alto"] > 0:
        mal.append(f"no entra: le faltan {e['alto']} px")
    return mal


def _revisa(page, vistas: list[dict], ancho: int) -> None:
    mal = {f"{p['diseno']}, {p['estilo']}, {p['modo']}, plegadas {p['plegadas']}, marcas {p['marcas']}, {p['periodo']}": f for p in vistas if (f := _fallas(page, p, ancho))}
    assert mal == {}, "\n" + "\n".join(f"{k}: {v}" for k, v in mal.items())


@pytest.mark.parametrize("ancho, alto", [(1100, 768), (1366, 768), (1920, 1080), (390, 844)])
def test_cada_diseno_con_cada_estilo_se_aplica_entra_y_no_pisa_nada(abre, request, dia_29, ancho, alto):  # noqa: F811
    """Son 36 vistas: las plegadas, las marcas, el periodo y el modo van rotando entre ellas."""
    page = _abre(abre, dia_29, request, ancho, alto)
    cruce = list(enumerate(itertools.product(DISENOS, ESTILOS)))
    _revisa(page, [_vista(diseno=d, estilo=e, marcas=(i + i // 6) % 2 == 0, plegadas=PLEGADAS[i % 7], periodo=PERIODOS[(i + i // 6) % 4], modo="dark" if (i // 2) % 2 else "light") for i, (d, e) in cruce], ancho)


ANGOSTAS = """() => [...document.querySelectorAll('.tb-hoja:not([hidden]) .tb-kpi-dos')].flatMap((e) => {
  const caja = (x) => { const r = document.createRange(); r.selectNodeContents(x); return r.getBoundingClientRect(); }, pisa = (a, b) => a.left < b.right - 1 && b.left < a.right - 1 && a.top < b.bottom - 4 && b.top < a.bottom - 4;
  const dos = e.querySelector('.tb-dos').getBoundingClientRect(), b = e.querySelector('.tb-num > b'), que = [...e.querySelectorAll('.tb-que, .tb-lejos')].map(caja).filter((r) => r.width > 1.5);
  return [pisa(caja(b), dos) && `${b.textContent} debajo de sus columnas`, que.some((r) => pisa(r, dos)) && `el nombre de ${b.textContent} debajo de sus columnas`, que.some((r) => r.height > 5 * parseFloat(getComputedStyle(e.querySelector('.tb-que')).fontSize)) && `el nombre de ${b.textContent} en más de tres renglones`].filter(Boolean); })"""


@pytest.mark.parametrize("letra", ["browser", "browser_letras_anchas"])
@pytest.mark.parametrize("ancho, alto", [(1100, 768), (1366, 600), (1366, 768), (1536, 730), (1920, 1080)])
def test_en_cinco_tiras_el_numero_el_nombre_y_sus_columnas_no_se_pisan(abre, request, dia_29, ancho, alto, letra):  # noqa: F811
    """En una tira la tarjeta tiene 122 px: el nombre salía de a una letra por renglón, y el número quedaba debajo de «2 meses»."""
    page = _abre(abre, dia_29, request, ancho, alto, letra)
    for diseno in ("temas", "tira"):
        _revisa(page, [_vista(diseno=diseno, periodo="temporada", modo="light")], ancho)
        assert page.locator(".tb-hoja:not([hidden]) .tb-kpi-dos").count() >= 8
        assert page.evaluate(ANGOSTAS) == [], diseno


@pytest.mark.parametrize("letra", ["browser", "browser_letras_anchas"])
@pytest.mark.parametrize("ancho, alto", [(1100, 768), (1366, 768), (1920, 1080)])
def test_con_muchos_cambios_y_dos_plegadas_la_pagina_no_crece(abre, request, dia_29, ancho, alto, letra):  # noqa: F811
    """La lista de cambios llegaba a doce renglones junto al titular, y el texto de costado de una tira, en un solo renglón, alargaba la página hasta 347 px."""
    page = _abre(abre, dia_29, request, ancho, alto, letra)
    _revisa(page, [_vista(**{**MUCHOS, "diseno": d, "estilo": e, "plegadas": pl, "periodo": "semana", "modo": "light"}) for d in ("desglose", "certeza") for e in ("prensa", "control", "senal") for pl in PLEGADAS[4:]], ancho)
    boton = page.locator(".tb-personal")
    assert boton.inner_text().split() == ["Vista", "personal:", "6", "cambios"]
    assert boton.get_attribute("title").count(",") == 5, "cuáles son, al pasar por encima"


@pytest.mark.parametrize("letra", ["browser", "browser_letras_anchas"])
@pytest.mark.parametrize("ancho, alto", [(1366, 768), (1920, 1080)])
def test_en_la_sala_entra_con_cada_estilo_marcas_y_periodo(abre, request, dia_29, ancho, alto, letra):  # noqa: F811
    """En la pared nadie corre la página: lo que no entra no se ve. Con marcas y «Desde el 1 nov» se pasaba hasta 63 px."""
    page = _abre(abre, dia_29, request, ancho, alto, letra)
    page.click("[data-sala]")
    mal = {}
    for estilo, marcas, periodo in itertools.product(ESTILOS, [False, True], PERIODOS):
        page.evaluate(_PON, _vista(estilo=estilo, marcas=marcas, periodo=periodo))
        e = page.evaluate(_ESTADO)
        dice = page.locator("[data-seccion='afuera'] > header .tb-clave").inner_text()  # en la sala no hay botones de periodo: el panel lo dice
        if (e["estilo"], dice) != (estilo, PERIODO_DICHO[periodo]) or max(e["alto"], e["lado"]) > 0:
            mal[estilo, marcas, periodo] = e
    assert mal == {}


@pytest.mark.parametrize("ancho, alto", [(1366, 768), (1920, 1080)])
@pytest.mark.parametrize("letra", ["browser", "browser_letras_anchas"])
def test_con_los_temas_arriba_y_marcas_entra_el_dia_de_hoy(abre, request, dia_29, ancho, alto, letra):  # noqa: F811
    page = _abre(abre, dia_29, request, ancho, alto, letra)
    _revisa(page, [_vista(diseno=d, estilo="fichas", marcas=True, periodo="hoy", modo="light", plegadas=pl) for d in ("tira", "matriz") for pl in PLEGADAS[:4]], ancho)


def test_el_texto_de_una_tira_de_pie_sigue_en_otro_renglon(abre, request, dia_29):  # noqa: F811
    """En un solo renglón, la tira crecía y con ella la página: 137 px en una ventana baja."""
    page = _abre(abre, dia_29, request, 1366, 600)
    _revisa(page, [_vista(diseno="columnas", estilo=e, modo="light", periodo="semana", niveles=MUCHOS["niveles"], plegadas=["afuera", "adentro"]) for e in ESTILOS], 1366)
    sobra = page.locator("[data-seccion='afuera'] .tb-peor").evaluate("(e) => e.getBoundingClientRect().bottom - e.closest('.tb-panel').getBoundingClientRect().bottom")
    assert sobra <= 0, "el texto tampoco se sale de su tira"


def _sin_imprevistos(dia: dict) -> dict:
    """El día sin la cuenta de cortes de agua imprevistos: a «Servicios esenciales» le falta un dato que da color."""
    dia = copy.deepcopy(dia)
    cuenta = next(i for i in dia["externo"]["indicadores"] if i["id"] == "agua-imprevistos:PE")
    cuenta.update(estado="sin_dato", motivo="No respondió", valor=None, serie=None)
    return dia


def test_falta_otro_dato_no_pisa_el_promedio(abre, request, dia_con_modelos):  # noqa: F811
    page = _abre(abre, _sin_imprevistos(dia_con_modelos), request, 1100, 768, "browser_letras_anchas", ahora=None)
    _revisa(page, [_vista(diseno="certeza", estilo="fichas", modo="dark", periodo="temporada", niveles=MUCHOS["niveles"], anchos={"afuera": 34, "mapa": 51, "adentro": 15}, plegadas=["adentro"], orden={"amanecio": ["mapa", "adentro", "afuera"]})], 1100)
    assert page.locator(".tb-parcial >> visible=true").count() > 0, "si no está a la vista, no se probó nada"


def test_el_ambar_de_fichas_se_distingue_sobre_el_gris_de_la_pagina(abre, request, dia_29):  # noqa: F811
    page = _abre(abre, dia_29, request, 1366, 768)
    page.evaluate(_PON, _vista(diseno="certeza", estilo="fichas", modo="light", marcas=True, plegadas=["afuera"], periodo="semana"))
    assert page.locator(".tb-luz-2 >> visible=true").count() > 0, "si no está a la vista, no se probó nada"
    assert [f for f in legible.no_se_leen(page) if "tb-luz-2" in f] == []


@pytest.mark.parametrize("modo", ["light", "dark"])
def test_en_senal_una_seccion_plegada_dice_cuantos_vencidos_y_se_lee(abre, request, dia_29, modo):  # noqa: F811
    """Salía negro sobre negro. ``no_se_leen`` no mira aquí: el botón que abre la sección la cubre entera."""
    page = _abre(abre, dia_29, request, 1366, 768)
    page.evaluate(_PON, _vista(estilo="senal", modo=modo, plegadas=["adentro"]))
    letra, fondo = page.locator(".tb-plegada > header .tb-vencido").evaluate("(e) => [getComputedStyle(e).color, getComputedStyle(e.closest('header')).backgroundColor].map((c) => c.match(/\\d+/g).map(Number))")
    oscuro, claro = sorted(map(legible.luminancia, (letra, fondo)))
    assert (claro + 0.05) / (oscuro + 0.05) >= legible.TEXTO


@pytest.mark.parametrize("ancho, alto", [(1920, 1080), (390, 844)])
def test_con_lectura_agrandada_las_pestanas_no_se_cortan_ni_la_pagina_se_corre_de_lado(abre, request, dia_29, ancho, alto):  # noqa: F811
    """Con «Frente externo» plegado, los periodos van junto a las pestañas y las dejaban en 70 px; en un teléfono, el rótulo de ejemplo y el titular se salían (T712)."""
    page, mal = _abre(abre, dia_29, request, ancho, alto), {}
    for tamano, estilo in itertools.product([115, 200], ["actual", "control", "senal"]):
        page.evaluate(_PON, _vista(diseno="desglose", estilo=estilo, modo="light", plegadas=["afuera", "mapa"], periodo="mes", lectura={"tamano": tamano, "espacio": "mas", "letra": "legible"} if estilo == "actual" else {"tamano": tamano, "espacio": "mas"}))
        lado = page.evaluate(_ESTADO)["lado"]
        cortadas = page.evaluate("() => { const n = document.querySelector('.tb-nav'); return Math.max(n.scrollWidth - n.clientWidth, n.scrollHeight - n.clientHeight); }")
        if lado > 0 or cortadas > 1:
            mal[tamano, estilo] = lado, cortadas
    assert mal == {}


#: Lo que falta de alto en «Frente externo», y lo que faltaría sin reservar el lugar de la barra.
_LISTA = """() => {
  const l = document.querySelector('.tb-hoja:not([hidden]) .tb-temas'), falta = () => l.scrollHeight - l.clientHeight, ve = falta(), aire = parseFloat(getComputedStyle(l).paddingRight);
  const renglon = l.parentElement.querySelector('.tb-saltos'), avisa = renglon.checkVisibility({ visibilityProperty: true });
  l.style.cssText = 'padding-right: 0; scrollbar-gutter: auto'; renglon.style.display = 'none';
  const sin = falta(); l.style.cssText = ''; renglon.style.display = '';
  return { ve, sin, aire, avisa };
}"""


def _se_corre(v: dict) -> bool:
    return v["ve"] > 2


def _mal_reservada(v: dict) -> str:
    """Qué falla con el lugar de la barra en una vista, o nada."""
    if not _se_corre(v):
        return ""
    if v["sin"] <= 2:
        return "entraba entero y se esconde"
    return "" if v["aire"] and v["avisa"] else "se corre, y la barra toca el texto o ningún renglón dice qué falta"


@pytest.mark.parametrize("ancho, alto", [(1366, 768), (1920, 1080)])
def test_lo_que_entra_sin_el_lugar_de_la_barra_se_ve_entero(abre, request, dia_29, ancho, alto):  # noqa: F811
    """Con ese lugar reservado siempre, en «Prensa» y «Hoy» un rótulo partía en dos y escondía los últimos 61 px sin decirlo (T710)."""
    page, vistas = _abre(abre, dia_29, request, ancho, alto), {}
    for diseno, estilo, periodo in itertools.product(["temas", "certeza", "columnas"], ESTILOS, PERIODOS):
        page.evaluate(_PON, _vista(diseno=diseno, estilo=estilo, periodo=periodo))
        vistas[diseno, estilo, periodo] = page.evaluate(_LISTA)
    assert {k: (mal, v) for k, v in vistas.items() if (mal := _mal_reservada(v))} == {}
    assert set(map(_se_corre, vistas.values())) == {True, False}, "sin las dos clases de vista no se probó nada"
    assert ancho != 1920 or not _se_corre(vistas["temas", "prensa", "hoy"])


def test_un_tema_fuera_de_la_vista_dice_el_rojo_que_su_color_no_cuenta(abre, dia_real):  # noqa: F811
    """El botón decía solo «Ámbar: Servicios esenciales»; que un rojo no cuenta lo decía la tarjeta, que no se ve."""
    page, _ = abre(_sin_imprevistos(dia_real), ancho=1366, alto=768)
    page.evaluate(_PON, _vista(anchos={"afuera": 34, "mapa": 46, "adentro": 20}, niveles={"servicios": {"metodo": "promedio", "pesos": {}}}))
    boton = page.locator(".tb-saltos [data-salta='servicios']")
    assert boton.is_visible(), "si el tema está a la vista, no se probó nada"
    assert "Servicios esenciales: 1 en rojo no se refleja; falta otro dato" in boton.inner_text()


def test_plegar_en_lo_que_viene_no_cambia_como_amanecio(abre, request, dia_29):  # noqa: F811
    page = _abre(abre, dia_29, request, 1366, 768)
    for solo_de_alla in ({"plegadas": ["medidas"]}, {"orden": {"viene": ["mapa-viene", "previstos", "medidas"]}}):
        page.evaluate(_PON, _vista(**solo_de_alla))
        assert "tb-cabe" not in page.evaluate(_ESTADO)["clases"], solo_de_alla
    page.evaluate(_PON, _vista(plegadas=["medidas", "adentro"]))
    assert "tb-cabe" in page.evaluate(_ESTADO)["clases"]


@pytest.mark.parametrize("ancho", [320, 390])
def test_agrandar_la_letra_nunca_achica_el_titular(abre, request, dia_29, ancho):  # noqa: F811
    """En 320 px, pasar de 150 a 200 % lo achicaba de 32,4 a 30,4 px (T712)."""
    page = _abre(abre, dia_29, request, ancho, 844)
    for estilo in ESTILOS:
        medidas = []
        for tamano in (90, 100, 115, 130, 150, 200):
            page.evaluate(_PON, _vista(estilo=estilo, lectura={"espacio": "mas", **({"tamano": tamano} if tamano != 100 else {})}))
            medidas.append(page.locator(".tb-cab h1").evaluate("(e) => parseFloat(getComputedStyle(e).fontSize)"))
        assert medidas == sorted(medidas) and medidas[0] < medidas[-1], (estilo, medidas)


def test_si_solo_se_tapa_el_final_del_ultimo_tema_el_renglon_lo_dice(abre, request, dia_29):  # noqa: F811
    """Con todos los títulos a la vista el renglón callaba, y al final de un tema puede haber un rojo. En GitHub pasaba con «Control» y «Hoy»."""
    page = _abre(abre, dia_29, request, 1920, 1080)
    page.evaluate(_PON, _vista(diseno="columnas", estilo="control", periodo="hoy"))
    page.evaluate("""() => { // lo justo para que no entre, con la letra que haya: con una cantidad fija dependía de cuánto ocupa cada texto
      const lista = document.querySelector("[data-seccion='afuera'] .tb-temas"), ultimo = lista.querySelector('.tb-tema:last-child');
      for (let p = 0; p < 200 && lista.scrollHeight - lista.clientHeight < 15; p += 5) ultimo.style.setProperty('padding-bottom', `${p}px`, 'important'); }""")
    page.set_viewport_size({"width": 1920, "height": 1079})
    resto, lista = page.locator(".tb-saltos .tb-sobra-abajo"), page.locator("[data-seccion='afuera'] .tb-temas")
    expect(resto).to_be_visible()
    assert resto.inner_text() == "el final de Sistema sanitario ↓"
    assert page.locator(".tb-saltos [data-salta]:visible").count() == 0, "si un título está tapado, no se probó nada"
    alto = lista.evaluate("(e) => { e.scrollTop = e.scrollHeight; return e.clientHeight; }")
    expect(resto).to_be_hidden()
    assert lista.evaluate("(e) => e.clientHeight") == alto, "si cambia de alto, el final se mueve justo al llegar"
