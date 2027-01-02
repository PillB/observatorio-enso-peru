"""Lo que se lee en el Tablero es para quien decide con la cifra: sin notas para quien programa ni sobre cómo va el proyecto, y con mayúscula al empezar.
Abre todas las ventanas que se pueden abrir desde cada pantalla, y desde esas ventanas las que siguen, y mira lo mismo que vería una persona.
"""

from __future__ import annotations

import copy
import json
import os
import re

import pytest
from test_tablero_pantallas import abre, asentada, sitio  # noqa: F401
from test_tablero_personal import dia_con_modelos, dia_real  # noqa: F401
from test_tablero_sin_pendientes import PENDIENTE

pytestmark = pytest.mark.browser

#: Cómo va el proyecto (qué falta aprobar, quién juzga) o cómo está hecho el robot. Va en docs/, y no en la pantalla.
PARA_ADENTRO = re.compile(
    r"todavía no (?:lo |los |las )?(?:aprueba|acuerda|sabe)|sin aprobar|falta que (?:el equipo|los expertos)|resultado de la votación|juicio nuestro|propuest[ao]s? (?:del|por el|que el) "
    r"equipo|umbrales propuestos|los calculamos nosotros|nadie fij|\bborrador\b|(?<!\bcorte )\bprovisional|política experta|percentil|poisson|\brobot\b|\bcorrida\b|\bHTTP\b|omitido:|undefined|\bNaN\b|"
    r"magnitud para el umbral|\bMAE\b|ingenuo|\[object|\bJSON\b|\bAPI\b|\bendpoint|\bcommit\b|\.(?:js|py|mjs|yaml)\b|github", re.I)

#: Cada texto que empieza un bloque a la vista (tarjeta, título, casilla, renglón) y si se lee con minúscula. ``::first-letter`` no cambia el texto: se mira el estilo.
MIRA = r"""(raiz) => {
  const enLinea = /^(inline|contents|none|ruby)/, flota = (e) => /absolute|fixed/.test(getComputedStyle(e).position);
  const primero = (e) => { for (const n of e.childNodes) {
    if (n.nodeType === 3 && n.data.trim()) return n;
    if (n.nodeType !== 1 || !n.checkVisibility() || flota(n)) continue;
    const t = primero(n); if (t) return t; } return null; };
  const sube = (e) => ['::first-letter', undefined].some((p) => /uppercase|capitalize/.test(getComputedStyle(e, p).textTransform));
  const chicas = [], vistos = new Set();
  for (const e of [raiz, ...raiz.querySelectorAll('*')]) {
    if (e.matches('.visually-hidden, .tb-i, .tb-num > b, .tb-dos-f b, .tb-prob, .tb-muertes') || /^(SCRIPT|STYLE|OPTION|svg|TITLE)$/i.test(e.tagName) || e.closest('svg') || !e.checkVisibility() || enLinea.test(getComputedStyle(e).display)) continue;
    const t = primero(e); if (!t) continue;
    let p = t.parentElement; while (p !== e && enLinea.test(getComputedStyle(p).display)) p = p.parentElement;
    if (p !== e || vistos.has(t)) continue; vistos.add(t);
    const c = t.data.trim().replace(/^[«¿¡(“"]+/, '')[0];
    if (c && c !== c.toUpperCase() && !sube(e)) chicas.push(`${e.tagName.toLowerCase()}.${e.className} < ${e.parentElement?.className} | ${e.innerText.trim().slice(0, 70)}`);
  }
  return { texto: raiz.innerText, ayudas: [...raiz.querySelectorAll('[title],[aria-label]')].flatMap((e) => [e.title, e.getAttribute('aria-label')]).filter(Boolean), chicas }; }"""

#: Abre cada ventana con un botón igual al que la abre, dos por familia (los 25 departamentos dicen lo mismo). Con la sesión abierta y sin tocar la vista guardada.
RECORRE = """async () => {
  const mira = %s, d = document.querySelector('#detalle'), van = {}, visto = new Set(), cuenta = {};
  const espera = () => new Promise((r) => { const c = new MessageChannel(); let k = 0; c.port1.onmessage = () => (++k > 9 ? r() : c.port2.postMessage(0)); c.port2.postMessage(0); });
  const evita = /^(personalizar|sala|imprimir|salir|periodo|pausa|detiene|visto|actualiza|cerrar|kpi|depto)/;
  const claves = (raiz) => [...raiz.querySelectorAll('button')].map((b) => Object.entries(b.dataset)[0]).filter((x) => x && !evita.test(x[0]));
  const cola = claves(document.querySelector('#pantallas'));
  while (cola.length) {
    const [k, v] = cola.shift(), id = `${k}=${v}`, familia = /^\\d+$/.test(v) ? k : id.replace(/:\\d+$/, ':N');
    if (visto.has(id) || (cuenta[familia] = (cuenta[familia] || 0) + 1) > 2) continue;
    visto.add(id);
    const b = document.createElement('button'); b.setAttribute(`data-${k.replace(/[A-Z]/g, (m) => `-${m.toLowerCase()}`)}`, v);
    (d.open ? d : document.body).append(b); b.click(); b.remove(); await espera();
    if (d.open) { van[id] = mira(d); cola.push(...claves(d)); d.close(); await espera(); }
  }
  return van; }""" % MIRA
EXPLICA = """async () => { const van = {}; for (const e of document.querySelectorAll('[data-explica]')) { e.dispatchEvent(new PointerEvent('pointerover', { bubbles: true, pointerType: 'mouse' }));
  const g = document.querySelector('#explica'); if (g && !g.hidden) van[`explica ${e.dataset.explica}`] = (%s)(g); } return van; }""" % MIRA


def _reparos(van: dict) -> tuple[list, list]:
    """[lo que es para adentro], [lo que empieza con minúscula], cada uno con la ventana donde sale."""
    adentro = [f"{donde}: …{t[max(0, m.start() - 50):m.end() + 50]!r}" for donde, x in van.items() for t in [x["texto"], *x["ayudas"]] for p in (PARA_ADENTRO, PENDIENTE) for m in p.finditer(t)]
    return adentro, sorted({c for x in van.values() for c in x["chicas"]})


def _guarda(nombre, van):
    if carpeta := os.environ.get("TEXTO_VISIBLE"):  # para leerlo todo de corrido al revisar los textos
        os.makedirs(carpeta, exist_ok=True)
        with open(f"{carpeta}/{nombre}.json", "w", encoding="utf-8") as f:
            json.dump(van, f, ensure_ascii=False, indent=1)


@pytest.mark.parametrize("ruta, periodo, minimo", [("", "hoy", 40), ("", "temporada", 40), ("#/viene", "hoy", 5), ("#/indicadores", "hoy", 5), ("#/detalle", "hoy", 5)])
def test_ninguna_ventana_habla_del_proyecto_ni_empieza_con_minuscula(abre, dia_con_modelos, ruta, periodo, minimo):  # noqa: F811
    page, _ = abre(copy.deepcopy(dia_con_modelos), ruta, periodo=periodo)
    van = {"pantalla": page.evaluate(f"() => ({MIRA})(document.body)"), **page.evaluate(EXPLICA), **page.evaluate(RECORRE)}
    _guarda(f"{ruta.strip('#/') or 'uno'}-{periodo}", van)
    assert len(van) > minimo, "sin abrir ventanas no probaría nada"
    adentro, chicas = _reparos(van)
    assert not adentro, "\n".join(adentro)
    assert not chicas, "\n".join(chicas)


@pytest.mark.parametrize("tema", ["tormentas", "dengue", "dengue/aciertos", "agua", "vias", "combustible", "medicinas", "precios", "protestas", "alimentos", "visores", "combustibles"])
def test_la_pagina_publica_de_cada_tema_tampoco(abre, dia_con_modelos, tema):  # noqa: F811
    page, _ = abre(copy.deepcopy(dia_con_modelos), periodo="hoy")
    page.evaluate("(h) => { location.hash = h; }", f"#/publico/{tema}")
    page.clock.run_for(3000)
    page.locator("#publica h2, #publica h3").first.wait_for()
    page.evaluate("document.querySelectorAll('#publica details').forEach((d) => { d.open = true; })")
    van = {tema: page.evaluate(f"() => ({MIRA})(document.querySelector('#publica'))")}
    _guarda(f"publica-{tema.replace('/', '-')}", van)
    adentro, chicas = _reparos(van)
    assert not adentro, "\n".join(adentro)
    assert not chicas, "\n".join(chicas)


def _con_texto(page, nivel):
    page.evaluate("(n) => { const k = 'enso-tablero-preferencias-v1'; localStorage.setItem(k, JSON.stringify({ ...JSON.parse(localStorage.getItem(k)), texto: n })); }", nivel)
    page.reload()
    page.wait_for_selector(".tb-hoja:not([hidden]) .tb-kpi")
    asentada(page)


def test_con_todo_el_detalle_a_la_vista_tampoco(abre, dia_con_modelos):  # noqa: F811
    """«Con detalle» pone en la tarjeta lo que antes estaba solo en las ventanas."""
    page, _ = abre(copy.deepcopy(dia_con_modelos), periodo="hoy")
    _con_texto(page, 4)
    assert page.locator(".tb-nota-n").count() > 5, "sin el detalle no probaría nada"
    adentro, chicas = _reparos({"pantalla": page.evaluate(f"() => ({MIRA})(document.body)")})
    assert not adentro and not chicas, "\n".join(adentro + chicas)


#: «+8 %», «−34 %»: un cambio, y no una parte del total. Al lado, en el mismo renglón, contra qué.
CAMBIO = re.compile(r"[+−]\s?\d[\d.,]*\s?%")
CONTRA = re.compile(r"\bvs\b|frente a|contra |en un año|más que|menos que")


@pytest.mark.parametrize("texto", [1, 2, 3, 4])
@pytest.mark.parametrize("periodo", ["hoy", "semana", "mes", "temporada"])
def test_cada_porcentaje_de_cambio_dice_al_lado_contra_que(abre, dia_con_modelos, periodo, texto):  # noqa: F811
    """Con cualquier «Cuánto texto»: al quitar palabras no se puede ir contra qué se compara."""
    page, _ = abre(copy.deepcopy(dia_con_modelos), periodo=periodo)
    _con_texto(page, texto)
    renglones = [r for r in page.locator("[data-pantalla='1']").inner_text().split("\n") if CAMBIO.search(r)]
    assert renglones, "sin un cambio a la vista no probaría nada"
    assert not [r for r in renglones if not CONTRA.search(r)]
