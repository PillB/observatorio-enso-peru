"""Las copias de pantalla del mapa del Tablero: abre cada pantalla en un navegador con datos inventados y guarda lo que se ve.

No son imágenes: son el HTML ya dibujado y quieto, con las reglas de estilo que usa. Así una sola copia sirve para
escritorio, teléfono, claro y oscuro, el texto se puede leer y buscar, y el archivo pesa la novena parte que con JPEG.
Lo llama ``python -m tools.tablero_mapa --capturas``; necesita Playwright (``requirements-dev.txt``) y un Chromium
(``PW_CHROMIUM`` si no es el de Playwright).
"""

from __future__ import annotations

import functools
import http.server
import json
import os
import subprocess
import threading
from contextlib import contextmanager
from pathlib import Path

from tools import tablero_mapa_ejemplo as ejemplo

VISTAS = {"escritorio": (1366, 768), "telefono": (390, 844)}
_CABECERAS = {"Date": ejemplo.AHORA.strftime("%a, %d %b %Y %H:%M:%S GMT"), "ETag": '"a"'}
_LISTA = ".tb-hoja:not([hidden]) > :not(.tb-papel)"
#: Mientras no haya ninguna vista pública, se dibuja la página que la aloja con un hueco adentro.
_SIN_VISTAS = "export const SUBPESTANAS = [{ id: 'la-tuya', nombre: 'Una vista pública', carga: () => import('./publico/la-tuya.js') }];"
_HUECO = """export const montar = (caja) => { caja.innerHTML = '<section class="tb-panel mapa-hueco"><header><h2>Aquí se dibuja la vista</h2></header>'
+ '<p>Todo este espacio es de quien la hace: sus secciones, su mapa, sus tablas y sus enlaces.</p></section>'; };"""


class _Mudo(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *_a):
        pass


@contextmanager
def servidor(publico: Path):
    s = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(_Mudo, directory=str(publico)))
    threading.Thread(target=s.serve_forever, daemon=True).start()
    try:
        yield f"http://127.0.0.1:{s.server_port}"
    finally:
        s.shutdown()


def _api(datos: dict, cuenta: bool):
    publicos = {"tormentas": datos["tormentas"], "publico": datos["estado"]["externo"]}
    respuestas = {"estado": datos["estado"], "ayer": datos["ayer"], **publicos}

    def atiende(ruta):
        pedido = ruta.request.url.split("/api/tablero/")[1].split("?")[0]
        if not cuenta and pedido not in publicos:
            return ruta.fulfill(status=401, headers=_CABECERAS, json={"error": "sin sesión"})
        return ruta.fulfill(status=200, headers=_CABECERAS, json=respuestas.get(pedido, {"veTablero": True, "expiresAt": "2027-01-04T23:00:00Z"}))

    return atiende


def _publicos(raiz: Path):
    def atiende(ruta):
        doc = ejemplo.publico(raiz, ruta.request.url)
        return ruta.fulfill(json=doc) if doc else ruta.fallback()

    return atiende


def _abre_lo_plegado(p, id_: str) -> None:
    """El mapa enseña también lo que empieza plegado, como «No cuadra». Por nombre: al abrir una, la lista de las cerradas cambia."""
    cerradas = p.locator(".tb-hoja:not([hidden]) [data-pliega][aria-expanded='false']")
    nombres = "(l) => l.map((x) => x.dataset.pliega)"
    for seccion in cerradas.evaluate_all(nombres):
        p.click(f"[data-pliega='{seccion}']")
    if siguen := cerradas.evaluate_all(nombres):
        raise RuntimeError(f"{id_}: no se abre {', '.join(siguen)}. El mapa saldría sin lo que lleva adentro.")


class Camara:
    """Un navegador con los datos de ejemplo, y las reglas de estilo que van usando las pantallas que copia."""

    def __init__(self, navegador, raiz: Path, base: str, guion: str):
        interno, tormentas = (json.loads((raiz / f"docs/tablero/contrato/ejemplos/{n}.json").read_text(encoding="utf-8")) for n in ("interno", "tormentas"))
        self.datos = {**ejemplo.documentos(interno["configuracion"]), "tormentas": tormentas}
        self.navegador, self.raiz, self.base, self.guion = navegador, raiz, base, guion
        self.reglas: dict[tuple, tuple] = {}

    @contextmanager
    def pagina(self, vista: str, pantalla: dict):
        """La pantalla abierta y ya dibujada, a la hora de los datos de ejemplo salvo que ella diga otra."""
        ancho, alto = VISTAS[vista]
        contexto = self.navegador.new_context(viewport={"width": ancho, "height": alto}, locale="es-PE", color_scheme="light")
        try:
            p = contexto.new_page()
            p.clock.install(time=pantalla.get("hora", ejemplo.AHORA))
            p.route("**/api/tablero/**", _api(self.datos, pantalla["cuenta"]))
            p.route("**/tablero/*/*.json", _publicos(self.raiz))
            if pantalla.get("maqueta"):
                p.route("**/tablero/subpestanas.js", lambda r: r.fulfill(content_type="text/javascript", body=_SIN_VISTAS))
                p.route("**/publico/la-tuya.js", lambda r: r.fulfill(content_type="text/javascript", body=_HUECO))
            p.goto(f"{self.base}/tablero/{pantalla['ruta']}")
            p.wait_for_selector(pantalla["espera"])
            p.wait_for_timeout(250)
            yield p
        finally:
            contexto.close()

    def una(self, vista: str, pantalla: dict) -> dict:
        with self.pagina(vista, pantalla) as p:
            if pantalla.get("maqueta_html"):
                p.evaluate("(x) => { document.body.innerHTML = x; }", pantalla["maqueta_html"])
            _abre_lo_plegado(p, pantalla["id"])
            if pantalla.get("abre"):
                p.locator(pantalla["abre"]).first.click()
                p.wait_for_selector("dialog[open]")
            p.evaluate(f"globalThis.mapa = {self.guion}")
            copia = p.evaluate("(x) => mapa.congela(x)", {"lugares": pantalla["lugares"]})
            for orden, dentro, texto in p.evaluate("() => mapa.reglas()"):
                self.reglas[tuple(orden)] = (tuple(dentro), texto)
            return copia

    def copia(self, pantalla: dict) -> dict:
        por_vista = {v: self.una(v, pantalla) for v in VISTAS}
        una, otra = por_vista.values()
        # Casi todas cambian solo de estilo con el ancho. «Cómo amaneció» también cambia de orden: ahí va una copia por ancho.
        propia = {} if una["html"] == otra["html"] else {"telefono": otra["html"]}
        return {"html": una["html"], **propia, "ventana": una["ventana"], "alto": {v: c["alto"] for v, c in por_vista.items()}, "puestos": una["puestos"]}

    def temas(self) -> dict:
        """Los temas de «Detalle» y las vistas públicas, como los declara el código: el mapa no lleva una lista aparte."""
        with self.pagina("escritorio", {"ruta": "#/", "cuenta": True, "espera": _LISTA}) as p:
            return p.evaluate("""async () => {
              const de = (m) => import(`/assets/js/tablero/${m}.js`);
              const [m1, p3, sub] = await Promise.all([de('modelo1'), de('pantalla3'), de('subpestanas')]);
              return { 'Frente externo': m1.DIMENSIONES, 'Frente interno': p3.BLOQUES, Decidir: p3.DECIDIR, publicas: sub.SUBPESTANAS.filter((s) => !s.desde).map((s) => [s.id, s.enMenu || s.nombre]) };
            }""")


def css(reglas: dict[tuple, tuple]) -> str:
    """Las reglas usadas en su orden original; las seguidas que comparten un @media van juntas."""
    salida, abierto = [], ()
    for _, (dentro, texto) in sorted(reglas.items()):
        if dentro != abierto:
            salida += ["}"] * len(abierto) + [f"{d} {{" for d in dentro]
            abierto = dentro
        salida.append(texto)
    return "\n".join(salida + ["}"] * len(abierto))


@contextmanager
def camara(raiz: Path, publico: Path):
    from playwright.sync_api import sync_playwright

    guion = (raiz / "docs/tablero/mapa/fuente/captura.js").read_text(encoding="utf-8").rstrip().rstrip(";")
    with sync_playwright() as p, servidor(publico) as base:
        navegador = p.chromium.launch(executable_path=os.environ.get("PW_CHROMIUM") or None)
        try:
            yield Camara(navegador, raiz, base, guion)
        finally:
            navegador.close()


def commit(raiz: Path) -> str:
    return subprocess.run(["git", "-C", str(raiz), "rev-parse", "--short=8", "HEAD"], capture_output=True, text=True, check=True).stdout.strip()


def _con_id(lugares: list[dict], prefijo: str) -> list[dict]:
    return [{**x, "id": f"{prefijo}/{x['id']}"} for x in lugares]


def _fijas(fuente: dict, temas: dict, nuevo: str) -> list[dict]:
    """Las que no dependen de los temas. La vista pública de muestra sobra en cuanto hay una de verdad."""
    comunes, salida = fuente["comunes"], []
    especiales = {"publico": {"ruta": "#/publico/la-tuya", "espera": ".mapa-hueco"}, "ingreso": {"ruta": ""}, "nuevo": {"ruta": "", "maqueta": False, "maqueta_html": nuevo}}
    for p in fuente["pantallas"]:
        if p["id"] != "publico" or not temas["publicas"]:
            cabecera = comunes["lugares"] if p["id"] in comunes["de"] else []
            espera = _LISTA if p["cuenta"] else "#ingreso-form"
            salida.append({**p, "espera": espera, "lugares": [*cabecera, *p["lugares"]], **especiales.get(p["id"], {})})
    return salida


def pantallas(fuente: dict, temas: dict, nuevo: str) -> list[dict]:
    """Qué hay que abrir para cada pantalla del mapa: dirección, qué esperar y dónde está cada lugar."""
    comunes, salida = fuente["comunes"]["lugares"], _fijas(fuente, temas, nuevo)
    detalle = fuente["detalle"]["lugares"]
    for tema, _ in temas["Frente externo"] + temas["Frente interno"] + temas["Decidir"]:
        salida.append({"id": f"detalle/{tema}", "ruta": f"#/detalle/{tema}", "cuenta": True, "espera": ".tb-p3", "lugares": [*comunes, *_con_id(detalle, f"detalle/{tema}")]})
    publico = next(p for p in fuente["pantallas"] if p["id"] == "publico")["lugares"]
    for id_, _ in temas["publicas"]:
        salida.append({"id": f"publico/{id_}", "ruta": f"#/publico/{id_}", "cuenta": False, "espera": ".tb-publica > *",
                       "lugares": [{**x, "id": x["id"].replace("publico/", f"publico/{id_}/", 1)} for x in publico]})
    return salida


def toma(raiz: Path, fuente: dict) -> dict:
    """Todas las pantallas de esta copia del repositorio."""
    with camara(raiz, raiz / "public") as c:
        temas = c.temas()
        nuevo = (raiz / "docs/tablero/mapa/fuente/nuevo.html").read_text(encoding="utf-8")
        copias = {p["id"]: c.copia(p) for p in pantallas(fuente, temas, nuevo)}
        return {"commit": commit(raiz), "temas": temas, "css": css(c.reglas), "pantallas": copias}


def toma_propuesta(raiz: Path, fuente: dict, otra: Path) -> dict:
    """La vista de un PR abierto, desde otra copia del repositorio (``git worktree``): se muestra como propuesta sin lugar."""
    p = fuente["propuesta"]
    lugares = [{"id": f"propuesta/{b['id']}", "sel": b["sel"]} for b in fuente["bloques"]]
    with camara(raiz, otra / "public") as c:
        copia = c.copia({"id": "propuesta", "ruta": f"#/{p['ruta']}", "cuenta": False, "espera": p["espera"], "hora": p["hora"], "lugares": lugares})
        return {"commit": commit(otra), "css": css(c.reglas), **copia}
