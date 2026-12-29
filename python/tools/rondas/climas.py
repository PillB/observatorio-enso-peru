"""El mal tiempo de una ronda: la red, el reloj y el navegador que tiene de verdad una persona en una emergencia.

Cada clima se pone al abrir la página y dura toda la caminata. Los que rompen un archivo de datos sirven para el juez
``falla-silenciosa``: si una pestaña pidió ese archivo y no llegó, tiene que decirlo (docs/process/REVIEW_ROLES.md,
sección 0: «el nivel que no se leyó nunca sale verde ni vacío»).
"""

from __future__ import annotations

import random
import re

#: Archivos de datos que piden las pestañas. ``dashboard.json`` es el que arma todo el sitio.
ARCHIVOS = ["dashboard.json", "feed.json", "boletin.json", "weekly.json", "series.json", "news/clusters.json", "news/feeds.json", "escenario-distritos.json",
            "catalogo-fuentes.json", "archive/index.json", "assets/historico/", "assets/peru-map.json", "assets/capas/"]
RETO = "<!doctype html><title>One moment, please...</title><p>Checking your browser</p>"
#: Cómo se rompe un archivo: el servidor falla, la descarga se corta, un muro anti-robots contesta 200, nunca llega.
ROTURAS = {
    "500": lambda r: r.fulfill(status=500, body="error"),
    "404": lambda r: r.fulfill(status=404, body="no existe"),
    "cortado": lambda r: r.fulfill(status=200, content_type="application/json", body='{"schema":"x","items":[{"id":1,"ti'),
    "muro": lambda r: r.fulfill(status=200, content_type="text/html", body=RETO),
    "sin-respuesta": lambda r: r.abort("connectionreset"),
    "una-vez": lambda r: r.abort("connectionreset"),  # y desde la segunda vez contesta bien: un corte de un segundo
}
CLIMAS = ["bueno", "bueno", "bueno", "lento", "archivo", "archivo", "archivo", "sin-red", "sin-almacen", "reloj", "zona"]
#: Lo que dice una pantalla que reconoce que algo no llegó.
AVISA = re.compile(r"no (se )?(pud|cargó|carg[óo]|respond|lleg|est[áa]n? disponible|disponible)|sin conexi|reintent|intente|en proceso de validaci|otra publicaci|no est[áa] en esta publicaci|a[úu]n no hay|no hay datos", re.I)


def elegir(azar: random.Random) -> str:
    c = azar.choice(CLIMAS)
    return f"archivo:{azar.choice(ARCHIVOS)}:{azar.choice(list(ROTURAS))}" if c == "archivo" else c


def contexto(clima: str) -> dict:
    """Lo que el clima cambia al crear el contexto del navegador."""
    return {"timezone_id": "Asia/Tokyo"} if clima == "zona" else {"timezone_id": "America/Lima"}


def _reloj(horas: int) -> str:
    return f"{{ const D = Date, d = {horas} * 36e5; window.Date = class extends D {{ constructor(...a) {{ a.length ? super(...a) : super(D.now() + d); }} static now() {{ return D.now() + d; }} }}; }}"


GUION = {
    # Entre 0,2 y 1,4 s según el archivo: siempre lo mismo para el mismo, así la caminata se repite igual.
    "lento": "{ const f = window.fetch; window.fetch = (u, ...a) => { const s = String((u && u.url) || u); let h = 7; for (const c of s) h = (h * 31 + c.charCodeAt(0)) % 9973;"
             " return new Promise((ok) => setTimeout(ok, 200 + (h % 1200))).then(() => f(u, ...a)); }; }",
    "sin-almacen": "Object.defineProperty(window, 'localStorage', { get() { throw new DOMException('bloqueado', 'SecurityError'); } });",
    # Dos días después de abrir la publicación: la página tiene que decir que está vieja.
    "reloj": _reloj(48),
    "semana": _reloj(8 * 24),
}


def poner(ctx, clima: str, pedidos: list[str]) -> None:
    """Pone el clima en el contexto. ``pedidos`` recibe cada archivo roto que la página llegó a pedir."""
    if clima in GUION:
        ctx.add_init_script("if (location.protocol.startsWith('http')) {" + GUION[clima] + "}")
    elif clima.startswith("archivo:"):
        _, archivo, rotura = clima.split(":")

        ya: list[bool] = []

        def rompe(r):
            if rotura == "una-vez" and ya:
                r.fallback()
                return
            ya.append(True)
            pedidos.append(archivo)
            ROTURAS[rotura](r)
        ctx.route(re.compile(re.escape(archivo)), rompe)


def se_recupera(clima: str) -> bool:
    """Los climas en los que, al final, la página tiene que quedar igual que una recién abierta."""
    return clima in ("bueno", "zona", "sin-red", "lento") or clima.endswith(":una-vez")


def en_palabras(clima: str) -> str:
    if clima.startswith("archivo:"):
        _, archivo, rotura = clima.split(":")
        return {"500": f"el servidor falla con {archivo}", "404": f"falta {archivo}", "cortado": f"{archivo} llega cortado",
                "muro": f"un muro anti-robots contesta en vez de {archivo}", "sin-respuesta": f"se corta la conexión al pedir {archivo}",
                "una-vez": f"la conexión se corta una sola vez, al pedir {archivo}"}[rotura]
    return {"bueno": "todo normal", "lento": "conexión lenta", "sin-red": "se va la conexión a mitad de camino", "sin-almacen": "navegador que no deja guardar nada",
            "reloj": "la página queda abierta dos días", "semana": "ocho días sin publicación nueva", "zona": "computadora con la hora de Tokio"}[clima]
