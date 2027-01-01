"""El servidor de las pruebas de navegador: el sitio construido y, si la prueba lo pide, las respuestas de mentira.

Por qué no ``page.route`` para todo: con una sola ruta puesta, Playwright detiene **cada** pedido de la página y apaga la caché del
navegador (https://playwright.dev/python/docs/network, «Enabling routing disables http cache»). El tablero tiene unos 150 módulos y muchas
pruebas lo recargan decenas de veces: eso era la mitad de su tiempo (31-12-2026). Aquí las respuestas de mentira salen del
servidor, que reconoce a cada prueba por una cabecera propia, y el programa se baja una vez por contexto, como en la visita de una persona.

Una prueba que corta la conexión o la deja colgada sigue usando ``page.route``: eso no lo hace igual un servidor.
"""

from __future__ import annotations

import functools
import http.server
import itertools
import json as _json
import threading
from contextlib import contextmanager
from pathlib import Path
from types import SimpleNamespace

CABECERA = "X-Prueba"
_NUMERO = itertools.count(1)
_ATIENDEN: dict[str, object] = {}


class _Ruta:
    """Lo que las respuestas de mentira usan de una ``Route`` de Playwright: el pedido, ``fulfill`` y ``fallback``."""

    def __init__(self, url: str, metodo: str):
        self.request, self.respuesta = SimpleNamespace(url=url, method=metodo), None

    def fulfill(self, *, status: int = 200, headers: dict | None = None, body: str | bytes | None = None, json=None) -> None:
        cuerpo = _json.dumps(json) if body is None else body
        cabeceras = {"Content-Type": "application/json", **(headers or {})} if body is None else dict(headers or {})
        self.respuesta = status, cabeceras, cuerpo.encode() if isinstance(cuerpo, str) else cuerpo

    def fallback(self) -> None:
        self.respuesta = None


class _Sitio(http.server.SimpleHTTPRequestHandler):
    protocol_version = "HTTP/1.1"  # una conexión para muchos archivos, como cualquier servidor de verdad
    disable_nagle_algorithm = True

    def log_message(self, *args):
        pass

    def end_headers(self):
        if self.path.startswith("/assets/"):  # solo el programa y los dibujos: no cambian durante una prueba
            self.send_header("Cache-Control", "max-age=86400")
        super().end_headers()

    def _de_mentira(self) -> bool:
        atiende = _ATIENDEN.get(self.headers.get(CABECERA, ""))
        if atiende is None:
            return False
        self.rfile.read(int(self.headers.get("Content-Length") or 0))
        ruta = _Ruta(f"http://{self.headers['Host']}{self.path}", self.command)
        atiende(ruta)
        if ruta.respuesta is None:
            return False
        codigo, cabeceras, cuerpo = ruta.respuesta
        self.send_response_only(codigo)  # sin la hora de esta máquina: el reloj de la prueba va en su cabecera
        for k, v in {**cabeceras, "Cache-Control": "no-store", "Content-Length": str(len(cuerpo))}.items():
            self.send_header(k, v)
        http.server.BaseHTTPRequestHandler.end_headers(self)
        self.wfile.write(cuerpo)
        return True

    def do_GET(self):
        if not self._de_mentira():
            super().do_GET()

    def do_POST(self):
        if not self._de_mentira():
            self.send_error(501)

    do_PUT = do_DELETE = do_POST


class _Servidor(http.server.ThreadingHTTPServer):
    request_queue_size = 128
    daemon_threads = True

    def handle_error(self, request, client_address):
        """Una página que se cierra a mitad de un pedido no es noticia."""


@contextmanager
def sirve(carpeta: str | Path):
    """La dirección, sin barra final, de ``carpeta`` servida en un puerto libre."""
    s = _Servidor(("127.0.0.1", 0), functools.partial(_Sitio, directory=str(Path(carpeta).resolve())))
    threading.Thread(target=s.serve_forever, daemon=True).start()
    try:
        yield f"http://127.0.0.1:{s.server_port}"
    finally:
        s.shutdown()
        s.server_close()


def responde(contexto, atiende) -> None:
    """Desde ahora, a lo que pida ``contexto`` le contesta primero ``atiende(ruta)``; si no contesta, sale el archivo del sitio."""
    clave = str(next(_NUMERO))
    _ATIENDEN[clave] = atiende
    contexto.set_extra_http_headers({CABECERA: clave})
    contexto.on("close", lambda *_: _ATIENDEN.pop(clave, None))
