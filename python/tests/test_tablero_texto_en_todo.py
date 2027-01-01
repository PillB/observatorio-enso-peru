"""«Cuánto texto» vale en todo el Tablero: cada texto que explica dice desde qué nivel se ve (``data-desde``), en páginas, mapas, gráficos y ventanas.

Dos redes. La primera lee el código y falla si alguien agrega un texto largo sin decir su nivel. La segunda abre las páginas en un navegador y mira lo que de
verdad queda a la vista: la primera no ve un texto que llega en una variable, y la segunda no ve una ventana que nadie abrió.
"""
import json
import re
from pathlib import Path

import pytest
from test_tablero_combinaciones import EL_29
from test_tablero_pantallas import abre, asentada, sitio  # noqa: F401 — fixtures
from test_tablero_periodo import dia_29  # noqa: F401 — fixture
from test_tablero_personal import dia_real  # noqa: F401 — fixture

TABLERO = Path(__file__).resolve().parents[2] / "public" / "assets" / "js" / "tablero"
#: Más letras fijas que estas, sin contar lo que pone un dato, ya es una frase que explica.
MAXIMO = 60
ABRE = re.compile(r"<(p|li|dd|small|span|figcaption|h3|h4)\b([^>]*)>")
NOTA = re.compile(r'class="[^"]*\b(?:tb-nota|tb-pie|tb-porque|den-nota|den-intro|den-lee|to-aviso|to-que|ali-frase|com-que)\b')


def _sin_datos(texto: str) -> str:
    """El texto sin lo que va dentro de ``${…}``, también si adentro hay otra plantilla."""
    fuera, hondo, k = [], 0, 0
    while k < len(texto):
        if texto.startswith("${", k):
            hondo, k = hondo + 1, k + 2
            continue
        if hondo:
            hondo += {"{": 1, "}": -1}.get(texto[k], 0)
        else:
            fuera.append(texto[k])
        k += 1
    return "".join(fuera)


def _letras(cuerpo: str) -> int:
    propio = re.sub(r"<(\w+)[^>]*\bdata-desde=.*?</\1>", "", _sin_datos(cuerpo), flags=re.S)
    return len(re.sub(r"<[^>]*>", "", propio).strip())


def sin_nivel(codigo: str) -> list[tuple[int, str]]:
    """Las frases que explican algo y no dicen desde qué nivel se ven: (línea, cómo empieza)."""
    mal = []
    for m in ABRE.finditer(codigo):
        etiqueta, atributos = m.groups()
        if "data-desde" in atributos or "visually-hidden" in atributos:
            continue
        cuerpo = codigo[m.end():codigo.find(f"</{etiqueta}>", m.end())]
        nota = etiqueta == "p" and NOTA.search(atributos)
        if nota or _letras(cuerpo) >= MAXIMO:
            mal.append((codigo.count("\n", 0, m.start()) + 1, cuerpo[:90]))
    return mal


@pytest.mark.parametrize("codigo, falla", [
    ("html`<p>" + "El color lo pone el equipo del Tablero y no es un nivel oficial de nadie." + "</p>`", True),
    ("html`<p data-desde=\"3\">" + "El color lo pone el equipo del Tablero y no es un nivel oficial de nadie." + "</p>`", False),
    ("html`<p class=\"tb-nota\">${NOTA}</p>`", True),
    ("html`<p>${v.nombre}: ${v.cifra} casos</p>`", False),
    ("html`<p>${hay ? html`<b>${x}</b> un texto larguísimo que va dentro de un dato y no es de esta plantilla` : ''} 3 casos</p>`", False),
    ("html`<li>12 casos <span data-desde=\"2\">y una explicación larga que ya dice su nivel, así que no cuenta aquí</span></li>`", False),
])
def test_la_red_atrapa_un_texto_sin_nivel_y_deja_pasar_un_dato(codigo, falla):
    assert bool(sin_nivel(codigo)) is falla


def test_ningun_texto_que_explica_se_escapa_del_control():
    mal = [f"{ruta.relative_to(TABLERO)}:{linea}: {texto}" for ruta in sorted(TABLERO.rglob("*.js")) for linea, texto in sin_nivel(ruta.read_text())]
    assert not mal, "Ponga data-desde (1 siempre, 2 «Breve», 3 «Completo», 4 «Con detalle») en:\n" + "\n".join(mal)


#: Lo que con «Esencial» se queda aunque sea largo, y por qué.
SE_QUEDAN = {
    "Cálculo automático con imágenes": "enlaces a los avisos oficiales",
    "Datos: lluvia del satélite GOES-19": "el crédito que pide la licencia de ECMWF y la NOAA",
    "Desde el 1 de noviembre: los últimos 7 días": "va plegado: es parte de «Cómo se elige y se calcula»",
    "También puede tocar el mapa": "lleva dentro el botón para cargar lugares",
}


def test_con_esencial_solo_se_queda_lo_corto():
    """Poner ``data-desde="1"`` a un párrafo largo haría pasar las otras pruebas sin acortar nada. Lo plegado en un método no cuenta: se abre a propósito."""
    mal = []
    for ruta in sorted(TABLERO.rglob("*.js")):
        codigo = ruta.read_text()
        for m in ABRE.finditer(codigo):
            cuerpo, antes = codigo[m.end():codigo.find(f"</{m[1]}>", m.end())], codigo[:m.start()]
            plegado = antes.rfind("<details") > antes.rfind("</details>")
            if 'data-desde="1"' in m[2] and _letras(cuerpo) >= 100 and not plegado and not cuerpo.startswith(tuple(SE_QUEDAN)):
                mal.append(f"{ruta.relative_to(TABLERO)}: {cuerpo[:90]}")
    assert not mal, "\n".join(mal)


NO_OFICIAL = re.compile(r"\bno (?:es |son |un |una )*(?:avisos? |nivel )?oficial", re.I)


def test_ninguna_frase_que_dice_no_oficial_espera_mas_texto():
    """Con poco texto, una proyección nuestra sin su «no oficial» pasa por un aviso del SENAMHI."""
    mal, vistas = [], 0
    for ruta in sorted(TABLERO.rglob("*.js")):
        codigo = ruta.read_text()
        vistas += len(NO_OFICIAL.findall(codigo))
        for m in ABRE.finditer(codigo):
            if re.search(r'data-desde="[234]"', m[2]) and NO_OFICIAL.search(codigo[m.end():codigo.find(f"</{m[1]}>", m.end())]):
                mal.append(f"{ruta.relative_to(TABLERO)}: {codigo[m.end():m.end() + 90]}")
    assert vistas > 15 and not mal, "\n".join(mal)


def test_el_nivel_de_cada_texto_es_uno_de_los_cuatro():
    vistos = {n: 0 for n in "1234"}
    for ruta in TABLERO.rglob("*.js"):
        for n in re.findall(r'data-desde="([^"$]*)"', ruta.read_text()):
            assert n in vistos, f"{ruta.name}: data-desde={n!r}"
            vistos[n] += 1
    assert all(vistos.values()), vistos


# --- En el navegador -------------------------------------------------------------------------------------------------------------

PROPIAS = ["", "#/viene", "#/indicadores", "#/detalle/rios", "#/detalle/agua"]
PUBLICAS = ["tormentas", "dengue", "agua", "vias", "combustible", "precios", "alimentos", "visores", "combustibles"]
RUTAS = PROPIAS + [f"#/publico/{x}" for x in PUBLICAS]
#: Una frase de este largo, a la vista con «Esencial», explica: los datos del día 29 más largos son listas de nombres, y esas van en ``li``, ``td`` o ``dd``.
LARGO = 110
PON = """(n) => { const k = 'enso-tablero-preferencias-v1', v = JSON.stringify({ ...JSON.parse(localStorage[k] || '{}'), v: 1, texto: n });
  localStorage[k] = v; dispatchEvent(new StorageEvent('storage', { key: k, newValue: v, storageArea: localStorage })); }"""
HOJA = "#pantallas:not([hidden]) .tb-hoja:not([hidden]), #publica:not([hidden])"
MIRA = f"""() => {{ const hojas = [...document.querySelectorAll('{HOJA}')], sueltos = [];
  for (const h of hojas) for (const e of h.querySelectorAll('p, figcaption, small, [class*="nota"]')) {{
    if (e.closest('[data-desde="1"], button, .visually-hidden, [role="status"]') || e.querySelector('button, a, select, input') || !e.checkVisibility()) continue;
    if (e.innerText.trim().length > {LARGO}) sueltos.push(e.innerText.trim().slice(0, 120));
  }}
  return {{ largo: hojas.reduce((n, h) => n + h.innerText.length, 0), ancho: document.documentElement.scrollWidth - innerWidth, sueltos, niveles: [...new Set(hojas.flatMap((h) => [...h.querySelectorAll('[data-desde]')].filter((e) => e.checkVisibility()).map((e) => Number(e.dataset.desde))))] }}; }}"""


def _va(page, ruta: str) -> None:
    if ruta:
        page.evaluate("(r) => { location.hash = r; }", ruta)
        page.wait_for_timeout(400)
    asentada(page)


@pytest.mark.browser
@pytest.mark.parametrize("ancho, alto", [(1366, 768), (390, 844)])
@pytest.mark.parametrize("ruta", RUTAS)
def test_cada_pagina_obedece_los_cuatro_niveles(abre, dia_29, ruta, ancho, alto):  # noqa: F811
    page, _ = abre(dia_29, ancho=ancho, alto=alto, ahora=EL_29)
    _va(page, ruta)
    salen = {}
    for nivel in (1, 2, 3, 4):
        page.evaluate(PON, nivel)
        page.wait_for_timeout(150)
        salen[nivel] = page.evaluate(MIRA)
        assert salen[nivel]["ancho"] <= 0, f"nivel {nivel}: la página se corre de costado"
        assert all(n <= nivel for n in salen[nivel]["niveles"]), (nivel, salen[nivel]["niveles"])
    largos = [salen[n]["largo"] for n in (1, 2, 3, 4)]
    assert largos == sorted(largos) and largos[0] < largos[3], largos
    assert not salen[1]["sueltos"], salen[1]["sueltos"]


@pytest.mark.browser
def test_una_pagina_sin_personalizar_lleva_su_control_y_el_nivel_sigue_en_las_demas(abre, dia_29):  # noqa: F811
    page, _ = abre(dia_29, ahora=EL_29)
    _va(page, "#/publico/vias")
    control = page.locator("#publica").get_by_role("slider", name="Cuánto texto")
    explica = page.locator("#publica [data-desde='3']").first
    assert control.input_value() == "3" and explica.is_visible()
    control.press("Home")
    assert control.get_attribute("aria-valuetext") == "Esencial" and not explica.is_visible()
    _va(page, "#/publico/dengue")
    assert page.locator("#publica").get_by_role("slider", name="Cuánto texto").input_value() == "1"
    page.reload()
    asentada(page)
    assert page.evaluate("document.documentElement.dataset.texto") == "1"


@pytest.mark.browser
def test_una_ventana_con_poco_texto_ofrece_verlo_todo_y_la_siguiente_vuelve_a_lo_elegido(abre, dia_29):  # noqa: F811
    page, _ = abre(dia_29, ahora=EL_29)
    ventana, todo = page.locator("#detalle"), page.get_by_role("button", name="Ver todo el texto")
    page.locator("[data-lista='dengue']").first.click()
    assert ventana.locator("[data-desde='3']").first.is_visible() and not todo.is_visible()
    page.keyboard.press("Escape")
    page.evaluate(PON, 1)
    page.locator("[data-lista='dengue']").first.click()
    escondido = ventana.locator("[data-desde='3']").first
    assert not escondido.is_visible()
    todo.click()
    assert escondido.is_visible() and not todo.is_visible()
    page.keyboard.press("Escape")
    page.locator("[data-lista='dengue']").first.click()
    assert not ventana.locator("[data-desde='3']").first.is_visible() and todo.is_visible()


@pytest.mark.browser
@pytest.mark.parametrize("ruta", ["#/publico/alimentos", "#/publico/visores", "#/publico/combustibles", "#/publico/tormentas"])
def test_lo_plegado_que_se_abre_se_lee_con_poco_texto(abre, dia_29, ruta):  # noqa: F811
    """Abrir un plegable ya es pedir lo que lleva: con «Esencial» salía vacío, y ahí no hay «Ver todo el texto»."""
    page, _ = abre(dia_29, ahora=EL_29)
    _va(page, ruta)
    page.evaluate(PON, 1)
    vacios = page.evaluate("""() => { const l = [...document.querySelectorAll('#publica details')].filter((d) => d.checkVisibility() && d.textContent.length > d.querySelector('summary').textContent.length + 5);
      for (const d of l) d.open = true;
      return [l.length, l.filter((d) => d.innerText.trim().length <= d.querySelector('summary').innerText.trim().length + 5).map((d) => d.querySelector('summary').innerText)]; }""")
    assert vacios[0] and not vacios[1], vacios


@pytest.mark.browser
def test_con_esencial_el_mapa_sigue_diciendo_lo_que_falta(abre, dia_29):  # noqa: F811
    """Un color sin decir qué peligros no se pudieron leer parece completo."""
    docs = json.loads(json.dumps(dia_29))
    for i in docs["externo"]["indicadores"]:
        if i["dimension"] in ("quebradas", "rios"):
            i |= {"valor": None, "nivel": None, "datosHasta": None, "estado": "sin_dato", "motivo": "SENAMHI: no respondió a tiempo"}
    page, _ = abre(docs, ahora=EL_29)
    page.evaluate(PON, 1)
    mapa = page.locator("[data-seccion='mapa']")
    mapa.locator("[data-capa='grave']").first.click()
    falta = mapa.get_by_text("Falta: posible huaico y ríos.")
    assert falta.is_visible()


@pytest.mark.browser
def test_con_esencial_lo_nuestro_sigue_diciendo_que_no_es_oficial(abre, dia_29):  # noqa: F811
    page, _ = abre(dia_29, ahora=EL_29)
    page.evaluate(PON, 1)
    ventana = page.locator("#detalle")
    page.locator("[data-pantalla='1'] [data-lista='transporte']").first.click()
    assert NO_OFICIAL.search(ventana.inner_text()), "vías"
    page.keyboard.press("Escape")
    _va(page, "#/publico/tormentas")
    for trozo in ("no un aviso oficial", "Pronóstico de este observatorio, no oficial"):
        assert trozo in page.locator("#publica").inner_text(), trozo
    _va(page, "#/publico/vias")
    assert "Color del tablero, no oficial" in page.locator("#publica").inner_text()


@pytest.mark.browser
def test_con_detalle_abre_los_metodos_y_explica_el_mapa(abre, dia_29):  # noqa: F811
    page, _ = abre(dia_29, ahora=EL_29)
    que = page.locator(".tb-que-muestra")
    assert que.count() and not que.first.is_visible()
    page.evaluate(PON, 4)
    assert que.first.is_visible() and "Qué dice" in que.first.inner_text()
    _va(page, "#/publico/alimentos")
    metodo = page.locator("#publica details[data-metodo]").first
    assert metodo.evaluate("(d) => d.open")
    page.evaluate(PON, 3)
    assert not metodo.evaluate("(d) => d.open")
    assert page.evaluate(f"({PON})(4) ?? document.querySelector('#publica details[data-metodo]').open"), "se abre al elegir el nivel, sin esperar otro cambio"
    metodo.evaluate("(d) => { d.open = false; }")
    page.evaluate(PON, 4)
    assert not metodo.evaluate("(d) => d.open"), "lo que la persona cerró no se vuelve a abrir"


@pytest.mark.browser
def test_en_papel_y_en_la_sala_va_el_texto_de_siempre(abre, dia_29):  # noqa: F811
    page, _ = abre(dia_29, ahora=EL_29)
    _va(page, "#/publico/vias")
    page.evaluate(PON, 1)
    explica = page.locator("#publica [data-desde='3']").first
    assert not explica.is_visible()
    page.emulate_media(media="print")
    assert explica.is_visible() and not page.locator("#publica .tb-mini-texto").is_visible()
    page.emulate_media(media="screen")
    _va(page, "#/")
    assert page.evaluate("document.documentElement.dataset.texto") == "1"
    page.get_by_role("button", name="Modo sala").click()
    page.locator("html:not([data-texto])").wait_for()


def test_cada_capa_que_se_explica_trae_algo_que_decir():
    """``seExplica`` y ``explicaCifra`` salen del mismo cuadro: una capa que dice que se explica nunca muestra «Esta página todavía no conoce»."""
    import subprocess
    sale = subprocess.run(["node", "--input-type=module", "-e", f"""
      import {{ CAPAS }} from '{TABLERO}/capas.js'; import {{ explicaCifra, seExplica }} from '{TABLERO}/niveles.js';
      console.log(JSON.stringify(Object.keys(CAPAS).map((id) => [id, seExplica(id), explicaCifra(id).lineas.map(([, d]) => d).join(' ')])));"""],
                         capture_output=True, text=True, check=True).stdout
    capas = json.loads(sale)
    assert len(capas) > 10
    for capa, explica, dice in capas:
        assert not explica or ("todavía no conoce" not in dice and len(dice) > 20), capa
