"""El repaso: lo mismo en todas partes, sin azar.

Una caminata al azar halla combinaciones que nadie pensó, y se salta lo que no le tocó: en 12 caminatas no se abre cada
menú de cada pestaña con el teléfono acostado. El repaso sí, y siempre lo mismo:

* ``mirar``: cada pestaña, en cada versión, pantalla y tema, con los jueces de página y el contraste de axe-core.
* ``abrir``: cada cosa que se abre. Tiene que verse (se compara la pantalla con ella y sin ella), todo lo que trae tiene
  que poder tocarse, y si queda encima de la página se cierra con Escape y tocando afuera.
* ``conservar``: cambiar de versión, o quedarse con la vista de un enlace, no cambia lo que la persona estaba viendo.
* ``preguntar``: lo que alguien escribe con buena letra tiene que servir.
* ``perder``: cada pestaña sin cada uno de sus archivos (``perder.py``).
* ``contradecir``: dos frases de la misma página que no pueden ser ciertas a la vez, con la publicación de hace ocho días.
"""

from __future__ import annotations

import functools
import importlib.util
import itertools
import re
from collections import Counter
from pathlib import Path
from typing import NamedTuple

from . import caminata as cam
from . import pasos, perder
from .pasos import Paso

PANTALLAS = ("computadora", "telefono", "acostado")
#: Vistas que solo se alcanzan con un enlace o eligiendo dentro de la pestaña.
CON_VISTA = ("memoria?vista=cuencas", "memoria?vista=puntos", "memoria?vista=riesgo", "memoria?area=200101&vista=resumen", "memoria?area=20&vista=cuencas",
             "zona?area=200101", "noticias?dep=20")
#: Lo que la persona escribe, en qué pestaña, y lo que no puede contestarle el sitio.
PREGUNTAS = {
    "zona": (("Piura", "piura", "Catacaos", "trujillo"), re.compile(r"elija un lugar|no (se )?encontr", re.I)),
    "asistente": (("¿Qué debo hacer si se inunda mi casa?", "¿Cómo está El Niño hoy?", "¿Va a llover en Piura?", "¿A qué número llamo en una emergencia?"), re.compile(r"no encontré|no tengo una respuesta|no puedo responder", re.I)),
}
#: Pares de frases que no pueden estar juntas en la misma página.
CONTRADICE = ((re.compile(r"(\d+ días? sin (?:actualizar|publicar)\w*|publicación (?:es )?de hace \d+ días?)", re.I), re.compile(r"\b(Al día\b.{0,60})")),)


class Tarea(NamedTuple):
    tipo: str
    version: str
    pantalla: str
    vista: str
    arg: str = ""


#: Qué se repasa de cada tipo: versiones, pantallas y vistas (todas con todas).
DONDE = {
    "mirar": ("AB", PANTALLAS, (*pasos.RUTAS, *CON_VISTA)),
    "abrir": ("AB", PANTALLAS, pasos.RUTAS),
    "conservar": ("AB", PANTALLAS[:1], CON_VISTA),
    "preguntar": ("AB", PANTALLAS[:2], tuple(PREGUNTAS)),
    "contradecir": ("AB", PANTALLAS[:1], pasos.RUTAS),
    "perder": ("A", PANTALLAS[:1], (*pasos.RUTAS, *CON_VISTA)),
}
#: Además: los menús de la versión B cuando se llega a ella desde la A, y no con un enlace.
ADEMAS = {"abrir": [Tarea("abrir", "A", p, "", "cambio") for p in PANTALLAS]}


def tareas(tipos=()) -> list[Tarea]:
    """Todo el repaso, en un orden que mezcla los tipos para que un plazo corto no deje siempre lo mismo afuera."""
    listas = [[Tarea(t, *x) for x in itertools.product(*DONDE[t])] + ADEMAS.get(t, []) for t in (tipos or DONDE)]
    return [t for fila in itertools.zip_longest(*listas) for t in fila if t]


def hacer(navegador, base: str, t: Tarea, jueces: tuple = cam.TODOS) -> cam.Resultado:
    clima = "semana" if t.tipo == "contradecir" else "bueno"
    c = cam.Caminata(navegador, base, cam.Plan(0, t.version, t.pantalla, clima, t.vista), jueces)
    c.res.pasos = [Paso("repaso", t.tipo, t.arg)]
    try:
        c.abrir()
        c.juzgar()
        TIPOS[t.tipo](c, t)
    finally:
        c.cerrar()
    c.res.tocados[f"repaso {t.tipo}"] += 1
    return c.res


# --- mirar ----------------------------------------------------------------------------------------------------------

@functools.cache
def _axe() -> str:
    spec = importlib.util.find_spec("axe_playwright_python")
    return (Path(spec.origin).parent / "axe.min.js").read_text(encoding="utf-8") if spec and spec.origin else ""


CONTRASTE = """() => axe.run(document, { runOnly: ['color-contrast'], resultTypes: ['violations'] }).then((r) => r.violations.flatMap((v) => v.nodes).slice(0, 6)
  .map((n) => { const d = n.any[0]?.data || {}, e = document.querySelector(n.target[0]); return `${d.contrastRatio}:1 en «${(e?.innerText || '').trim().slice(0, 40)}» (${e?.tagName.toLowerCase()}.${[...(e?.classList || [])].slice(0, 2).join('.')})`; }))"""


def _mirar(c, _t: Tarea) -> None:
    for tema in ("light", "dark"):
        c.page.emulate_media(color_scheme=tema)
        c._calma()
        c.juzgar()
        contraste(c, "oscuro" if tema == "dark" else "claro")


def contraste(c, tema: str) -> None:
    if "contraste" not in c.jueces or not _axe():
        return
    c._js(_axe())
    for x in c._js(CONTRASTE):
        c._anota("contraste", f"tema {tema}: {x}")


# --- abrir ----------------------------------------------------------------------------------------------------------

def _abrir(c, t: Tarea) -> None:
    if t.arg == "cambio":
        cambia_version(c, "B")
    for donde in ("header", "main") if not t.vista else ("main",):
        for x in _una_de_cada(c._js("(d) => window.__ronda.abridores(d)", donde)):
            _abre_y_cierra(c, x)


def _una_de_cada(controles: list[dict]) -> list[dict]:
    """Uno por forma y lugar: veinte «Ver fuente» de la misma tabla son el mismo control."""
    vistos: dict = {}
    for x in controles:
        tag, ident, nombre, _d, lugar = (x["k"].split("|") + [""] * 5)[:5]
        vistos.setdefault((tag, re.sub(r"\d+", "#", ident) or nombre[:12], lugar), x)
    return list(vistos.values())


def _toca(c, x: dict) -> dict | None:
    try:
        pasos.hacer(c.page, Paso("clic", x["k"], x["n"]))
    except (pasos.NoSePudo, pasos.Destruida):
        return None
    c._calma()
    return c._js("window.__ronda.panel()")


def _abre_y_cierra(c, x: dict) -> None:
    panel = _toca(c, x)
    if not panel or panel["vacio"]:
        return
    que = f"{pasos.en_palabras(Paso('clic', x['k'], x['n']))}"
    if not _se_ve(c, panel):
        c._anota("abierto-sin-verse", f"{que}: dice que abrió {panel['quien']} y en la pantalla no aparece nada")
    c.juzgar()
    if panel["flota"]:
        _alcance(c, que, panel)
        _se_cierra(c, x, que, panel)
    elif c._js("window.__ronda.panelAbierto()"):
        _toca(c, x)


def _se_ve(c, panel: dict) -> bool:
    """La pantalla con el panel y sin él: si es la misma, nadie lo ve, diga lo que diga la página."""
    clip = c._js("window.__ronda.panel()")
    if not clip or not clip["clip"]:
        return False
    con = c.page.screenshot(clip=clip["clip"], animations="disabled")
    c._js("window.__ronda.esconde(true)")
    sin = c.page.screenshot(clip=clip["clip"], animations="disabled")
    c._js("window.__ronda.esconde(false)")
    return con != sin


def _alcance(c, que: str, panel: dict) -> None:
    for x in c._js("window.__ronda.inalcanzables()"):
        c._anota("tapado", f"{que}: en {panel['quien']}, {x} no se puede tocar ni desplazando la página")


def _se_cierra(c, x: dict, que: str, panel: dict) -> None:
    c.page.keyboard.press("Escape")
    c._calma()
    if c._js("window.__ronda.panelAbierto()"):
        c._anota("no-cierra", f"{que}: Escape no cerró {panel['quien']}")
        _toca(c, x)
    if not _toca(c, x):
        return
    p = c._js("window.__ronda.afuera()")
    if p:
        (c.page.touchscreen.tap if c._js("navigator.maxTouchPoints > 0") else c.page.mouse.click)(*p)
        c._calma()
    if p and c._js("window.__ronda.panelAbierto()"):
        c._anota("no-cierra", f"{que}: tocar afuera no cerró {panel['quien']}")
        _toca(c, x)


# --- conservar ------------------------------------------------------------------------------------------------------

def cambia_version(c, v: str) -> bool:
    """Con los controles de la página, como una persona: el botón de la versión, la opción y Escape."""
    try:
        c.page.locator("#ver-btn").click(timeout=3000)
        c.page.locator(f"#ver-pop input[name=sitio][value={v}]").check(timeout=3000)
    except Exception:  # noqa: BLE001 — una versión del sitio sin ese selector: no hay nada que repasar
        return False
    c.page.keyboard.press("Escape")
    c._calma(300, 5000)
    return True


def _conservar(c, t: Tarea) -> None:
    antes, vista = c._js("window.__ronda.elegidos()"), c.vista()
    c.page.locator("#ver-btn").click(timeout=3000)
    adopta = c.page.locator("#ver-pop button", has_text=re.compile("quedarme con esta", re.I))
    if adopta.count():
        adopta.first.click(timeout=3000)
        c.page.keyboard.press("Escape")
        c._calma(300, 5000)
        _sigue_igual(c, "«Quedarme con esta»", antes, vista)
    else:
        c.page.keyboard.press("Escape")
    if cambia_version(c, "B" if t.version == "A" else "A"):
        _sigue_igual(c, "cambiar de versión", antes, vista)


def _sigue_igual(c, que: str, antes: list[str], vista: str) -> None:
    ahora = c._js("window.__ronda.elegidos()")
    if c.vista() != vista:
        c._anota("olvida", f"{que} llevó de #/{vista} a #/{c.vista()}")
    falta = list((Counter(antes) - Counter(ahora)).elements())
    if falta:
        c._anota("olvida", f"{que}: estaba elegido «{'», «'.join(falta)}» y ahora «{'», «'.join((Counter(ahora) - Counter(antes)).elements())}»")


# --- preguntar ------------------------------------------------------------------------------------------------------

def _preguntar(c, t: Tarea) -> None:
    textos, no_sirve = PREGUNTAS[t.vista]
    for texto in textos:
        c.page.evaluate("(h) => { location.hash = h; }", f"#/{t.vista}")
        c._calma(300, 5000)
        caja = c.page.locator("main input[type=search], main input[type=text], main input:not([type]), main textarea").locator("visible=true").first
        antes = Counter(c._js("window.__ronda.textos()"))
        caja.fill(texto, timeout=4000)
        caja.press("Enter")
        c._calma(500, 5000)
        nuevo = " ".join((Counter(c._js("window.__ronda.textos()")) - antes).elements())
        m = no_sirve.search(nuevo)
        if m:
            c._anota("no-entiende", f"a «{texto}» contesta «{nuevo[max(0, m.start() - 20):m.end() + 60]}»")


# --- contradecir ----------------------------------------------------------------------------------------------------

def _contradecir(c, _t: Tarea) -> None:
    texto = " ".join(c._js("window.__ronda.textos()"))
    for una, otra in CONTRADICE:
        a, b = una.search(texto), otra.search(texto)
        if a and b:
            c._anota("se-contradice", f"dice «{a[0]}» y también «{b[0].strip()}»")


TIPOS = {"mirar": _mirar, "abrir": _abrir, "conservar": _conservar, "preguntar": _preguntar, "contradecir": _contradecir, "perder": perder.repasar}
