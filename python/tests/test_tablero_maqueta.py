"""La maqueta medida con las cajas y no a ojo: columnas a plomo, separaciones iguales, nada encimado y ningún renglón que empiece con un punto.
Con cifras de uno a seis dígitos y con textos cortos y largos, en portátil, televisor, sala y celular.
"""

from __future__ import annotations

import copy

import pytest
from test_tablero_pantallas import DESBORDES, abre, sitio  # noqa: F401
from test_tablero_personal import dia_con_modelos, dia_real  # noqa: F401
from test_tablero_vivo import _en_sala

expect = pytest.importorskip("playwright.sync_api").expect

#: De cada número: el borde de su semáforo, de su cifra, de su texto y de su «i»; y la altura de la cifra y de su primer renglón de texto.
CAJAS = """() => [...document.querySelectorAll('.tb-hoja:not([hidden]) .tb-tema')].flatMap((t, tema) => [...t.querySelectorAll('.tb-kpi')].filter((k) => k.getClientRects().length).map((k) => {
  const caja = (s) => k.querySelector(s)?.getBoundingClientRect(), b = caja('.tb-num > b'), txt = caja('.tb-num > span:last-child'), i = caja('.tb-i'), luz = caja('.tb-lz .tb-luz'), propia = k.getBoundingClientRect();
  return { tema, id: k.querySelector('.tb-num').dataset.kpi || k.querySelector('.tb-num').dataset.previsto, col: Math.round(propia.left), cifra: b.right, texto: txt.left, i: i ? i.right : null, luz: luz ? luz.left : null, dy: txt.top - b.top, arriba: propia.top, abajo: propia.bottom, hueco: txt.left - b.right };
}))"""
#: Los renglones que se ven de cada texto, palabra por palabra, para saber con qué empieza cada uno.
RENGLONES = """() => [...document.querySelectorAll('.tb-hoja:not([hidden]) :is(.tb-num > span:last-child, .tb-bloque > span, .tb-tema-mas)')].filter((e) => e.getClientRects().length).flatMap((e) => {
  const lineas = new Map(), w = document.createTreeWalker(e, NodeFilter.SHOW_TEXT);
  while (w.nextNode()) for (const m of w.currentNode.data.matchAll(/\\S+/g)) { const r = document.createRange(); r.setStart(w.currentNode, m.index); r.setEnd(w.currentNode, m.index + m[0].length); const c = r.getBoundingClientRect(); if (c.width > 1.5) { const y = Math.round(c.bottom / 6); const k = [y, y - 1, y + 1].find((q) => lineas.has(q)) ?? y; lineas.set(k, [...(lineas.get(k) || []), m[0]]); } }
  return [...lineas.values()].map((l) => l.join(' '));
})"""
ENCIMADOS = """() => ['.tb-tema', '.tb-kpi', '.tb-bloques > li', '.tb-lugares > li', '.tb-tema-mas'].flatMap((s) => { const l = [...document.querySelectorAll(`.tb-hoja:not([hidden]) ${s}`)].map((e) => [e, e.getBoundingClientRect()]).filter(([, r]) => r.width);
  return l.flatMap(([a, x], k) => l.slice(k + 1).filter(([b, y]) => !a.contains(b) && x.left < y.right - 1 && y.left < x.right - 1 && x.top < y.bottom - 1.5 && y.top < x.bottom - 1.5).map(([b]) => `${s}: ${a.textContent.trim().slice(0, 30)} con ${b.textContent.trim().slice(0, 30)}`)); })"""

def con_marcas(page) -> None:
    """Prende las marcas de color como lo haría una persona: de siempre no se ven."""
    page.locator("[data-personalizar='boton']").click()
    page.locator("[data-marcas]").check()
    page.locator("[data-listo]").click()


TAMANOS = [(1366, 768, False), (1366, 600, False), (1920, 1080, False), (1920, 1080, True), (390, 844, False)]


def _con_cifras(dia: dict, digitos: int | None) -> dict:
    """El día real con las cifras del país de ``digitos`` dígitos: la columna de números tiene que aguantar 9 y 987 654. Sin ``digitos``, tal cual."""
    dia = copy.deepcopy(dia)
    if digitos is None:
        return dia
    cifra = int("987654"[:digitos])
    for i in dia["externo"]["indicadores"]:
        if i["ambito"]["nivel"] == "nacional" and i["familia" if "familia" in i else "id"].split(":")[0] in {"dengue-se", "leptospirosis-se", "neumonias-se", "diarreas-se", "vias", "agua-cortes", "camas-disponibles", "camas-uviclin-libres"} and i["valor"] is not None:
            i["valor"] = cifra
    return dia


def _dispares(cajas: list[dict], medida: str, tope: float) -> list[str]:
    """La medida de estas cajas, si no es la misma en todas."""
    suyas = [(c["id"], round(c[medida], 1)) for c in cajas if c[medida] is not None]
    valores = [v for _, v in suyas]
    return [f"{medida}: {suyas}"] if valores and max(valores) - min(valores) > tope else []


def _desalineados(cajas: list[dict]) -> list[str]:
    columnas: dict[tuple, list[dict]] = {}
    for c in cajas:
        columnas.setdefault((c["tema"], c["col"]), []).append(c)
    por_columna = [malo for suyas in columnas.values() for borde in ("cifra", "texto", "i", "luz") for malo in _dispares(suyas, borde, 1.5)]
    return por_columna + _dispares(cajas, "dy", 3) + _dispares(cajas, "hueco", 3)


def _se_salen(page, ancho: int, sala: bool) -> list:
    """En un celular la página se desliza: ahí no se mide. En la sala los botones flotan."""
    return [x for x in page.evaluate(DESBORDES) if not (sala and x[0] == "tb-cab")] if ancho > 1000 else []


@pytest.mark.browser
@pytest.mark.parametrize("ruta", ["", "#/viene"])
@pytest.mark.parametrize("ancho, alto, sala", TAMANOS)
@pytest.mark.parametrize("digitos", [1, 6, None])
def test_las_cifras_van_a_plomo_y_nada_se_encima(abre, dia_con_modelos, ruta, ancho, alto, sala, digitos):  # noqa: F811
    page, _ = abre(_con_cifras(dia_con_modelos, digitos), ruta=ruta, ancho=ancho, alto=alto)
    if sala:
        _en_sala(page)
    cajas = page.evaluate(CAJAS)
    assert len(cajas) >= 6
    assert _desalineados(cajas) == []
    assert page.evaluate(ENCIMADOS) == []
    renglones = page.evaluate(RENGLONES)
    assert [r for r in renglones if r.startswith(("·", ";", ",", "%"))] == []
    assert _se_salen(page, ancho, sala) == []


#: Cada enfermedad: dónde están su tarjeta y sus piezas, y cuántos renglones ocupa su texto.
ENFERMEDADES = """() => [...document.querySelectorAll(".tb-tema:has([data-tema='enfermedades']) .tb-kpi")].map((k) => {
  const caja = (s) => { const e = k.querySelector(s); return e ? e.getBoundingClientRect() : null; };
  const r = document.createRange(); r.selectNodeContents(k.querySelector('.tb-num > span:last-child'));
  const pies = [...r.getClientRects()].filter((c) => c.width > 2).map((c) => c.bottom).sort((a, b) => a - b);
  return { id: k.querySelector('.tb-num').dataset.kpi, x: k.getBoundingClientRect().left, y: k.getBoundingClientRect().top, renglones: pies.filter((v, i) => !i || v - pies[i - 1] > 6).length,
    cifra: caja('.tb-num > b'), suma: caja('.tb-suma-n'), texto: caja('.tb-num > span:last-child > .tb-que'), i: caja('.tb-i') };
})"""


def _con_semanas(dia: dict) -> dict:
    """Las cuatro enfermedades con diez semanas de casos, aunque ese día faltaran: sin ellas no se dice cuánto suma, y no habría nada que medir."""
    todos = dia["externo"]["indicadores"]
    dengue = next(i for i in todos if i["id"] == "dengue-se:PE")
    serie = {"desde": "2026-10-04", "dias": 7, "incompletos": 0, "valores": [17000, 18000, 19000, 20000, 21000, 22000, 23000, 24000, 25000, 26000]}
    otras = {"dengue": "salud", "leptospirosis": "salud", "neumonias": "enfermedades", "diarreas": "enfermedades"}
    dia["externo"]["indicadores"] = [i for i in todos if i["id"] not in {f"{e}-se:PE" for e in otras}] + [dengue | {"id": f"{e}-se:PE", "dimension": d, "serie": serie} for e, d in otras.items()]
    return dia


@pytest.mark.browser
@pytest.mark.parametrize("ancho, alto", [(1366, 768), (1920, 1080)])
def test_las_enfermedades_guardan_su_forma(abre, dia_con_modelos, ancho, alto):  # noqa: F811
    """La forma que eligió el equipo: cuatro tarjetas, dos por renglón, con lo que suman debajo de la cifra. Si cambia, que sea a propósito."""
    page, _ = abre(_con_semanas(_con_cifras(dia_con_modelos, 5)), ancho=ancho, alto=alto)
    son = page.evaluate(ENFERMEDADES)
    assert [x["id"] for x in son] == ["dengue", "leptospirosis", "neumonias", "diarreas"]
    a, b, c, d = [(x["x"], x["y"]) for x in son]
    assert (a[1], c[1]) == pytest.approx((b[1], d[1]), abs=1), "de a dos por renglón"
    assert (a[0], b[0]) == pytest.approx((c[0], d[0]), abs=1), "en dos columnas"
    assert min((c[1] - a[1]) / 30, (b[0] - a[0]) / 200) > 1, "separadas"
    assert [malo for x in son for malo in _fuera_de_sitio(x)] == []


def _fuera_de_sitio(x: dict) -> list[str]:
    """Qué pieza de una enfermedad no está donde va: cifra, texto y «i» de izquierda a derecha, y lo que suma debajo de la cifra."""
    if not x["suma"]:
        return [f"{x['id']}: falta lo que suma"]
    reglas = {
        "cifra, texto e «i» en orden": x["cifra"]["right"] < x["texto"]["left"] < x["i"]["left"],
        "no más de cinco renglones": x["renglones"] <= 5,
        "la «i» se toca en 24 px": min(x["i"]["width"], x["i"]["height"]) >= 24,
        "lo que suma, debajo de la cifra": x["suma"]["top"] >= x["cifra"]["bottom"] - 2,
        "y a plomo con ella": abs(x["suma"]["right"] - x["cifra"]["right"]) < 1.5,
    }
    return [f"{x['id']}: {regla}" for regla, va in reglas.items() if not va]


@pytest.mark.browser
def test_la_luz_del_equipo_se_explica_con_el_teclado_y_al_tocarla_sin_cambiar_el_mapa(abre, dia_con_modelos):  # noqa: F811
    page, _ = abre(dia_con_modelos)
    con_marcas(page)
    boton = page.locator(".tb-num:has(.tb-sem)").first
    luz, globo, antes = boton.locator(".tb-sem"), page.locator("#explica"), boton.get_attribute("aria-pressed")
    caja = luz.bounding_box()
    page.mouse.click(caja["x"] + caja["width"] / 2, caja["y"] + caja["height"] / 2)
    expect(globo).to_contain_text("Corte")
    assert boton.get_attribute("aria-pressed") == antes == "false"
    page.keyboard.press("Escape")
    expect(globo).to_be_hidden()
    boton.evaluate("(b) => { const t = [...document.querySelectorAll('button, a[href], [tabindex=\"0\"]')].filter((e) => e.offsetParent); t[t.indexOf(b) - 1].focus(); }")
    page.keyboard.press("Tab")
    expect(globo).to_contain_text("Semáforo del equipo")
    assert boton.get_attribute("aria-describedby") == "explica"
    page.keyboard.press("Tab")
    assert boton.get_attribute("aria-describedby") is None


def _con_rojos_adentro(dia: dict) -> dict:
    """Lo que pasó la madrugada del 29 de diciembre: fallecidos por los dos peligros, camas llenas en varios departamentos, sin que nadie tuviera esos números a la vista."""
    dia = copy.deepcopy(dia)
    molde = next(i for i in dia["externo"]["indicadores"] if i["id"] == "dengue-se:PE")
    def cama(que, codigo, libres):
        nivel = "nacional" if codigo == "PE" else "departamento"
        return molde | {"id": f"{que}:{codigo}", "dimension": "salud", "ambito": {"nivel": nivel, "codigo": codigo, "nombre": codigo}, "valor": libres, "denominador": 100, "serie": None}
    dia["externo"]["indicadores"] += [cama(que, codigo, libres) for que in ("camas-disponibles", "camas-uci-disponibles", "camas-uviclin-libres") for codigo, libres in (("PE", 60), ("20", 0), ("24", 0))]
    ayer = "2027-01-03T23:21:00Z"  # de madrugada todo dice «ayer», y cada renglón es más largo
    for que, cuantos in (("fallecidos", 90), ("desaparecidos", 44), ("viviendas-destruidas", 110), ("damnificados", 494), ("afectados", 7361)):
        for peligro in ("lluvias", "huaicos"):
            dia["externo"]["indicadores"].append(cama(f"{que}-{peligro}", "PE", cuantos) | {"dimension": "impacto", "denominador": None, "nombre": f"Al menos: {que.replace(chr(45), chr(32))}, en reportes del COEN desde el 24/12"})
    for i in dia["externo"]["indicadores"]:
        if i["dimension"] in {"impacto", "agua"} or i["id"].startswith("camas-"):
            i["datosHasta"] = ayer
    return dia


@pytest.mark.browser
@pytest.mark.parametrize("letra", ["browser", "browser_letras_anchas"])
@pytest.mark.parametrize("ancho, alto, sala", [*TAMANOS, (1280, 600, False)])
def test_los_rojos_que_nadie_puso_a_la_vista_se_nombran_y_la_pantalla_entra(abre, request, dia_con_modelos, ancho, alto, sala, letra):  # noqa: F811
    """Con las dos letras: GitHub y algunos equipos no tienen Arial, y con DejaVu la pantalla se pasaba 69 px (29 de diciembre de 2026)."""
    page, _ = abre(_con_semanas(_con_rojos_adentro(dia_con_modelos)), ancho=ancho, alto=alto, nav=request.getfixturevalue(letra))
    if sala:
        _en_sala(page)
    sanitario = page.locator(".tb-tema:has([data-tema='sanitario'])").inner_text()
    assert ("solo en algunos dep." if sala else "UCI ocupada") in sanitario
    assert _se_salen(page, ancho, sala) == []
    assert page.evaluate(ENCIMADOS) == []


#: Cada marca de subió o bajó que toca una palabra, una luz o una «i» de su propia tarjeta o de la vecina.
MARCAS_ENCIMA = """() => { const ve = (r) => r.width > 1.5 && r.height > 1.5, hoja = document.querySelector('.tb-hoja:not([hidden])');
  const cosas = [...hoja.querySelectorAll('.tb-tema .tb-luz, .tb-tema .tb-i')].map((e) => [e.className.baseVal ?? e.className, e.getBoundingClientRect()]);
  const w = document.createTreeWalker(hoja, NodeFilter.SHOW_TEXT);
  while (w.nextNode()) { if (!w.currentNode.parentElement.closest('.tb-tema') || w.currentNode.parentElement.closest('.tb-giro, .tb-dos, .tb-i, .visually-hidden')) continue; for (const m of w.currentNode.data.matchAll(/\\S+/g)) { const r = document.createRange(); r.setStart(w.currentNode, m.index); r.setEnd(w.currentNode, m.index + m[0].length); cosas.push([m[0], r.getBoundingClientRect()]); } }
  const marcas = [...hoja.querySelectorAll('.tb-giro, .tb-dos')].map((e) => [e.closest('.tb-kpi').querySelector('.tb-num').dataset.kpi, e.getBoundingClientRect()]).filter(([, r]) => ve(r));
  return { marcas: marcas.map(([id]) => id), encima: marcas.flatMap(([id, a]) => cosas.filter(([, b]) => ve(b) && a.left < b.right - 1 && b.left < a.right - 1 && a.top < b.bottom - 4 && b.top < a.bottom - 4).map(([que]) => `${id}: la marca sobre ${que}`)) }; }"""


def _con_cambio(dia: dict, cambio: int) -> dict:
    """La última semana de las cuatro enfermedades cambia ``cambio`` % frente a la anterior."""
    dia = _con_semanas(copy.deepcopy(dia))
    for i in dia["externo"]["indicadores"]:
        if i["id"].endswith("-se:PE") and i.get("serie"):
            *antes, previa, _ = i["serie"]["valores"]
            i["serie"] = i["serie"] | {"valores": [*antes, previa, round(previa * (1 + cambio / 100))]}
    return dia


@pytest.mark.browser
@pytest.mark.parametrize("ancho, alto, sala", TAMANOS)
@pytest.mark.parametrize("cambio", [39, 0, -23])
def test_la_marca_de_subio_o_bajo_no_tapa_nada(abre, dia_con_modelos, ancho, alto, sala, cambio):  # noqa: F811
    """Las cuatro enfermedades con su columna de la derecha a la vez, que lleva la flecha de cada plazo: en la sala, la marca caía sobre «leptospirosis»."""
    page, _ = abre(_con_cambio(dia_con_modelos, cambio), ancho=ancho, alto=alto, periodo="temporada")
    if sala:
        _en_sala(page)
    visto = page.evaluate(MARCAS_ENCIMA)
    son = ("dengue", "leptospirosis", "neumonias", "diarreas")
    assert set(son) <= set(visto["marcas"])
    assert [x for x in visto["encima"] if x.startswith(son)] == []


@pytest.mark.browser
@pytest.mark.parametrize("atrasadas", [1, 2, 4])
def test_en_la_sala_lo_atrasado_dice_su_dia_y_la_pantalla_entra(abre, dia_con_modelos, atrasadas):  # noqa: F811
    dia = _con_semanas(_con_rojos_adentro(dia_con_modelos))
    for n, i in enumerate(i for i in dia["externo"]["indicadores"] if i["id"].endswith("-se:PE")):
        if n < atrasadas:
            i.update(nombre="Casos de la SE 45, del 08/11 al 14/11", estado="atrasado", motivo="no respondió")
    page, _ = abre(dia, ancho=1920, alto=1080)
    _en_sala(page)
    tema = page.locator(".tb-tema:has([data-tema='enfermedades'])").inner_text()
    assert "al 14 nov" in tema and ("desde el 1 nov" in tema) == (atrasadas < 4)
    assert _se_salen(page, 1920, True) == [] and page.evaluate(ENCIMADOS) == []
    assert page.evaluate("() => document.documentElement.scrollHeight - innerHeight") <= 0
