"""¿Se lee? Mide el contraste de cada texto del Tablero contra los píxeles que de verdad tiene detrás.

El fondo no se deduce del CSS: una trama, una transparencia o el mapa lo cambian. Se toma una foto de la página con las letras
borradas y se mira qué quedó bajo cada renglón. Los límites son los de WCAG 2.2, nivel AA: 4,5 en texto, 3 en texto grande y en
los íconos que informan. ``simula`` rehace los colores como los ve una persona con daltonismo (Machado, 2009).
"""

from __future__ import annotations

import io
from collections.abc import Iterable
from typing import NamedTuple

import numpy as np
from PIL import Image

TEXTO, GRANDE = 4.5, 3.0
#: Qué parte del fondo puede quedar por debajo del límite: el borde suavizado de un ícono vecino no es el fondo de la letra.
TOLERA = 5
#: 24 px, o 18,66 px en negrita, es «texto grande» para WCAG.
_GRANDE_PX, _GRANDE_NEGRITA = 24, 18.66

#: Cada renglón a la vista: caja, color, opacidad y tamaño. En un texto de mapa con halo, el halo es su fondo.
_RENGLONES = """([raiz, solo]) => {
  const opaca = (e) => { let o = 1; for (; e; e = e.parentElement) o *= Number(getComputedStyle(e).opacity); return o; };
  const recorte = (e) => { let c = [0, 0, innerWidth, innerHeight]; for (let p = e; p && p !== document.body; p = p.parentElement) { const s = getComputedStyle(p); if (p instanceof SVGElement && !(p instanceof SVGSVGElement)) continue; if (/hidden|auto|scroll|clip/.test(s.overflowX + s.overflowY)) { const r = p.getBoundingClientRect(); c = [Math.max(c[0], r.left), Math.max(c[1], r.top), Math.min(c[2], r.right), Math.min(c[3], r.bottom)]; } if (s.position === 'fixed') break; } return c; };
  const tapado = (e, x, y) => { const a = document.elementFromPoint(x, y); return !a || !(a.contains(e) || e.contains(a) || (e.ownerSVGElement && a.ownerSVGElement === e.ownerSVGElement)); };
  const salen = [], nodos = document.createTreeWalker(document.querySelector(raiz), NodeFilter.SHOW_TEXT);
  while (nodos.nextNode()) {
    const e = nodos.currentNode.parentElement;
    if (!nodos.currentNode.data.trim() || (solo && !e.closest(solo)) || e.closest('.visually-hidden, script, style, title, option, :disabled') || !e.checkVisibility({ visibilityProperty: true, opacityProperty: true })) continue;
    const s = getComputedStyle(e), svg = e instanceof SVGElement, c = recorte(e), r = document.createRange(); r.selectNodeContents(nodos.currentNode);
    const escala = svg ? e.getScreenCTM()?.a || 1 : 1, halo = svg && s.stroke !== 'none' && parseFloat(s.strokeWidth) * escala >= 2 ? s.stroke : null;
    for (const l of r.getClientRects()) {
      const caja = [Math.max(c[0], l.left), Math.max(c[1], l.top), Math.min(c[2], l.right), Math.min(c[3], l.bottom)];
      if (caja[2] - caja[0] < 2 || caja[3] - caja[1] < 4 || tapado(e, (caja[0] + caja[2]) / 2, (caja[1] + caja[3]) / 2)) continue;
      salen.push({ texto: nodos.currentNode.data.trim().slice(0, 40), clase: `${e.tagName.toLowerCase()}.${[...e.classList].join('.') || [...e.parentElement.classList].join('.')}`, caja, color: svg ? s.fill : s.color, opaca: opaca(e), halo, px: parseFloat(s.fontSize) * escala, peso: Number(s.fontWeight) });
    }
  }
  return salen;
}"""
#: Los íconos que dicen algo con su color: la luz de cada nivel.
_ICONOS = """(raiz) => [...document.querySelectorAll(`${raiz} .tb-luz`)].filter((e) => e.checkVisibility({ visibilityProperty: true })).map((e) => { const r = e.getBoundingClientRect(); return { texto: e.textContent.trim().slice(0, 40), clase: [...e.classList].join('.'), caja: [r.left, r.top, r.right, r.bottom], color: getComputedStyle(e.querySelector('path') || e).stroke, opaca: 1, halo: null, px: 24, peso: 400 }; }).filter((x) => x.caja[0] >= 0 && x.caja[1] >= 0 && x.caja[2] <= innerWidth && x.caja[3] <= innerHeight && x.caja[2] - x.caja[0] > 3)"""
#: Sin estilo en línea: la página no los admite.
_BORRA = """(si) => { const h = window.__sinLetras ??= new CSSStyleSheet(); h.replaceSync(si ? '*, *::before, *::after { -webkit-text-fill-color: transparent !important; text-decoration-color: transparent !important; text-shadow: none !important; transition: none !important; animation: none !important; } svg text, svg tspan { fill: transparent !important; } .tb-luz svg { visibility: hidden !important; }' : '*, *::before, *::after { transition: none !important; animation: none !important; }'); if (!document.adoptedStyleSheets.includes(h)) document.adoptedStyleSheets = [...document.adoptedStyleSheets, h]; }"""
#: El navegador resuelve ``color-mix`` y ``oklch``: se pinta un punto y se lee.
_RESUELVE = """(l) => { const x = new OffscreenCanvas(1, 1).getContext('2d', { willReadFrequently: true }); return l.map((c) => { x.clearRect(0, 0, 1, 1); x.fillStyle = c; x.fillRect(0, 0, 1, 1); const d = x.getImageData(0, 0, 1, 1).data; return [d[0], d[1], d[2], d[3] / 255]; }); }"""


class Falla(NamedTuple):
    razon: float
    pide: float
    texto: str
    clase: str

    def __str__(self) -> str:
        return f"{self.razon:.2f} de {self.pide} · «{self.texto}» · {self.clase}"


# --- Las cuentas ---------------------------------------------------------------------------------------------------------

def _lineal(rgb) -> np.ndarray:
    c = np.asarray(rgb, dtype=float) / 255
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)


def luminancia(rgb) -> np.ndarray:
    return _lineal(rgb) @ np.array([0.2126, 0.7152, 0.0722])


#: La luz que WCAG supone que la pantalla refleja, frente a la de su blanco.
REFLEJO = 0.05


def razon(a, b, reflejo: float = REFLEJO) -> np.ndarray:
    la, lb = luminancia(a), luminancia(b)
    return (np.maximum(la, lb) + reflejo) / (np.minimum(la, lb) + reflejo)


#: Cómo llega el color a quien no tiene un tipo de cono.
_DALTONISMO = {
    "protanopia": [[0.152286, 1.052583, -0.204868], [0.114503, 0.786281, 0.099216], [-0.003882, -0.048116, 1.051998]],
    "deuteranopia": [[0.367322, 0.860646, -0.227968], [0.280085, 0.672501, 0.047413], [-0.011820, 0.042940, 0.968881]],
    "tritanopia": [[1.255528, -0.076749, -0.178779], [-0.078411, 0.930809, 0.147602], [0.004733, 0.691367, 0.303900]],
}
VISTAS = ("normal", *_DALTONISMO)


def _oklab(lineal: np.ndarray) -> np.ndarray:
    lms = np.cbrt(np.array([[0.4122214708, 0.5363325363, 0.0514459929], [0.2119034982, 0.6806995451, 0.1073969566], [0.0883024619, 0.2817188376, 0.6299787005]]) @ lineal)
    return np.array([[0.2104542553, 0.7936177850, -0.0040720468], [1.9779984951, -2.4285922050, 0.4505937099], [0.0259040371, 0.7827717662, -0.8086757660]]) @ lms


def simula(rgb, vista: str) -> np.ndarray:
    """El color, en luz lineal, como lo ve esa persona."""
    c = _lineal(rgb)
    return c if vista == "normal" else np.clip(np.array(_DALTONISMO[vista]) @ c, 0, 1)


def distancia(a, b, vista: str = "normal") -> float:
    """Cuánto se separan dos colores (OKLab × 100): menos de 6 se confunden, y desde 8 se distinguen lado a lado."""
    return float(100 * np.linalg.norm(_oklab(simula(a, vista)) - _oklab(simula(b, vista))))


# --- La página -----------------------------------------------------------------------------------------------------------

def colores(page, nombres: Iterable[str]) -> dict[str, tuple]:
    """El color de cada variable CSS, ya resuelto."""
    nombres = list(nombres)
    crudos = page.evaluate("(l) => { const s = getComputedStyle(document.querySelector('.tb-main') || document.documentElement); return l.map((n) => s.getPropertyValue(n).trim()); }", nombres)
    return {n: tuple(c[:3]) for n, c in zip(nombres, page.evaluate(_RESUELVE, crudos))}


def _fondo(foto: np.ndarray, caja: list[float]) -> np.ndarray:
    """Los píxeles a la altura de las letras: la caja de un renglón sobresale arriba y abajo de lo que se escribe."""
    margen = 0.2 * (caja[3] - caja[1])
    x0, y0, x1, y1 = (round(v) for v in (caja[0], caja[1] + margen, caja[2], caja[3] - margen))
    return foto[max(0, y0):max(y0 + 1, y1), max(0, x0):max(x0 + 1, x1), :3].reshape(-1, 3)


def _peor(foto: np.ndarray, x: dict, tinta: list, halo: list | None, reflejo: float) -> float:
    fondo = np.array([halo[:3]], dtype=float) if halo else _fondo(foto, x["caja"]).astype(float)
    a = tinta[3] * x["opaca"]
    return float(np.percentile(razon(np.array(tinta[:3]) * a + fondo * (1 - a), fondo, reflejo), TOLERA))


def _pide(x: dict) -> float:
    return GRANDE if x["px"] >= _GRANDE_PX or (x["px"] >= _GRANDE_NEGRITA and x["peso"] >= 700) else TEXTO


def mide(page, raiz: str = "body", solo: str | None = None, luz_de_sala: float = REFLEJO) -> list[Falla]:
    """Todos los textos e íconos a la vista dentro de ``raiz``, del menos al más legible. ``raiz`` es también lo que está encima: una ventana abierta.
    ``solo``: nada más lo que está dentro de ese selector. ``luz_de_sala``: cuánto aclara el negro, frente al blanco."""
    page.evaluate(_BORRA, False)
    son = page.evaluate(_RENGLONES, [raiz, solo]) + ([] if solo else page.evaluate(_ICONOS, raiz))
    page.evaluate(_BORRA, True)
    try:
        foto = np.asarray(Image.open(io.BytesIO(page.screenshot(scale="css"))).convert("RGB"))
    finally:
        page.evaluate(_BORRA, False)
    tintas = page.evaluate(_RESUELVE, [x["color"] for x in son])
    halos = page.evaluate(_RESUELVE, [x["halo"] or "#000" for x in son])
    return sorted(Falla(_peor(foto, x, t, h if x["halo"] else None, luz_de_sala), _pide(x), x["texto"], x["clase"]) for x, t, h in zip(son, tintas, halos))


def no_se_leen(page, raiz: str = "body") -> list[str]:
    """Lo que no llega a su límite, un ejemplo por clase."""
    son: dict[str, Falla] = {}
    for f in mide(page, raiz):
        if round(f.razon, 2) < f.pide:
            son.setdefault(f.clase, f)
    return [str(f) for f in son.values()]


def con_cursor(page, selector: str = "button, a, summary, select, [tabindex]") -> None:
    """Pone todo lo que se toca como si tuviera el cursor encima: así se mide de una vez y no botón por botón. El foco no, porque su
    aro pisa a los vecinos cuando lo tienen todos."""
    cdp = page.context.new_cdp_session(page)
    cdp.send("DOM.enable")
    cdp.send("CSS.enable")
    raiz = cdp.send("DOM.getDocument", {"depth": 0})["root"]["nodeId"]
    for nodo in cdp.send("DOM.querySelectorAll", {"nodeId": raiz, "selector": selector})["nodeIds"]:
        cdp.send("CSS.forcePseudoState", {"nodeId": nodo, "forcedPseudoClasses": ["hover"]})
    page.__dict__["_cursor"] = cdp  # al cerrarse la sesión, el navegador olvida el estado
