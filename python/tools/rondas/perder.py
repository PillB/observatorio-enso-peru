"""Perder un archivo: cada pestaña, sin cada uno de los archivos que pide.

La página se compara con ella misma sana (dos cargas buenas: lo que cambia entre ellas no cuenta). De tres formas:

* ``nunca``: el archivo no llega. Si falta algo y nada de lo que se agregó lo dice, es una ``falla-silenciosa``.
* ``una-vez``: no llega mientras se abre la pestaña y después sí. Al salir y volver tiene que estar todo: si no, es un
  ``no-se-recupera``.
* ``cuelga``: el servidor no contesta. Al minuto y medio (del reloj de la página) tiene que estar lo demás y dicho lo que falta.
"""

from __future__ import annotations

import re
from collections import Counter

from . import caminata as cam
from . import climas
from .pasos import Paso

MODOS = ("nunca", "una-vez", "cuelga")
#: En partes: el segundo intento pone su plazo cuando vence el del primero.
ESPERA_MS = (11_000,) * 8
#: Desde cuántos textos, o qué parte de los trazos de un gráfico, se dice que falta algo.
TEXTOS = 3
TRAZOS = 0.8
ARCHIVO = re.compile(r"\.(json|geojson|csv)$")


def _corto(url: str, base: str) -> str:
    return url.split("?")[0].replace(base, "").removeprefix("data/")


class Vista:
    """Lo que se lee y se ve en la pestaña en un momento."""

    def __init__(self, c, page):
        c.page = page
        self.textos = Counter(c._js("window.__ronda.textos()"))
        self.trazos = c._js("window.__ronda.trazos()")

    def falta(self, sana: "Vista") -> list[str]:
        """Textos de la página sana que aquí no están; o, si solo se fueron los trazos, eso."""
        xs = list((sana.textos - self.textos).elements())
        if len(xs) < TEXTOS:
            xs = [f"{sana.trazos - self.trazos} trazos de {sana.trazos}"] if self.trazos < TRAZOS * sana.trazos else []
        return sorted(xs, key=len, reverse=True)

    def lo_dice(self, sana: "Vista") -> bool:
        """Solo cuenta lo que se agregó: en cuatro pestañas el texto normal ya dice «no disponible» de otra cosa."""
        return any(climas.AVISA.search(x) for x in (self.textos - sana.textos))


def _abre(c, archivo: str = "", modo: str = "", pedidos: list | None = None):
    """Otra página en la misma dirección, sin ese archivo. Devuelve el contexto y la página, ya quieta."""
    ctx = c._contexto(c.guardado)
    red = {"volvio": False}

    def ruta(r):
        if red["volvio"]:
            r.fallback()
        elif modo != "cuelga":
            r.abort("connectionreset")
    if archivo:
        ctx.route(re.compile(re.escape(archivo) + r"(\?|$)"), ruta)
    page = ctx.new_page()
    if pedidos is not None:
        page.on("request", lambda q: ARCHIVO.search(q.url.split("?")[0]) and q.url.startswith(c.base) and pedidos.append(_corto(q.url, c.base)))
    if modo == "cuelga":
        page.clock.install()
    page.goto(f"{c.base}?sitio={c.plan.version}#/{c.plan.inicio}", wait_until="domcontentloaded", timeout=30000)
    c.page = page
    _quieta(c, modo)
    red["volvio"] = modo == "una-vez"
    return ctx, page


def _quieta(c, modo: str = "") -> None:
    c._calma(900, 1500 if modo == "cuelga" else 6000)
    if modo == "cuelga":
        for ms in ESPERA_MS:
            c.page.clock.fast_forward(ms)
            c.page.wait_for_timeout(250)
        c.page.wait_for_timeout(700)
    c.page.wait_for_timeout(300)


def _sana(c, pedidos: list) -> Vista:
    vistas = []
    for _ in range(2):
        ctx, page = _abre(c, pedidos=pedidos)
        vistas.append(Vista(c, page))
        ctx.close()
    a, b = vistas
    a.textos, a.trazos = a.textos & b.textos, min(a.trazos, b.trazos)
    return a


def _casos(pedidos: list, arg: str) -> list[tuple[str, str]]:
    if arg:
        archivo, _, modo = arg.rpartition(":")
        return [(archivo, modo)]
    return [(a, m) for a in sorted(set(pedidos) - {"dashboard.json"}) for m in MODOS]


def repasar(c, t) -> None:
    principal, pedidos = c.page, []
    # Las versiones de los mapas se sortean por visitante: con el mismo sorteo, lo que cambia es el archivo que falta.
    c.guardado = c._js("JSON.stringify({ ...localStorage })")
    try:
        sana = _sana(c, pedidos)
        for archivo, modo in _casos(pedidos, t.arg):
            c.res.pasos = [Paso("repaso", "perder", f"{archivo}:{modo}")]
            _un_caso(c, sana, archivo, modo)
    finally:
        c.page = principal


def _un_caso(c, sana: Vista, archivo: str, modo: str) -> None:
    ctx, page = _abre(c, archivo, modo)
    try:
        if modo == "una-vez":
            c._ida_y_vuelta(c.vista())
            _quieta(c)
        v = Vista(c, page)
        falta = v.falta(sana)
        if not falta:
            return
        if modo == "una-vez":
            c._anota("no-se-recupera", f"{archivo} se cortó una vez: al salir y volver, sigue faltando · por ejemplo «{falta[0][:90]}»")
        elif not v.lo_dice(sana):
            c._anota("falla-silenciosa", f"no {'llegó' if modo == 'nunca' else 'contesta'} {archivo} y nada en la página lo dice · por ejemplo falta «{falta[0][:90]}»")
    finally:
        ctx.close()
