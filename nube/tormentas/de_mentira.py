"""Un tablero de mentira y quien da el pase de Google, para los ``prueba*.sh`` de esta carpeta y de ``nube/tablero``. De cada tipo de documento recibe como el de verdad: con su clave, con la huella
del documento y solo uno más nuevo que el que tiene. ``ESCUCHA`` es en qué dirección, y ``POST /la-otra``, que la otra computadora envió la misma
imagen un segundo después."""
import hashlib
import json
import os
from datetime import datetime, timedelta, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

PUERTO, CLAVE = 8099, "0123456789abcdef" * 4


def _hora(texto: str) -> datetime:
    return datetime.strptime(texto, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)


class Contesta(BaseHTTPRequestHandler):
    publicado: dict[str, bytes] = {}

    def _dice(self, codigo: int, cuerpo: bytes) -> None:
        self.send_response(codigo)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(cuerpo)))
        self.end_headers()
        self.wfile.write(cuerpo)

    def _hecho(self, tipo: str = "tormentas") -> str:
        return json.loads(self.publicado.get(tipo, b"{}")).get("generadoEn", "")

    def do_GET(self) -> None:
        if self.path.startswith("/computeMetadata/"):
            propio = self.headers.get("Metadata-Flavor") == "Google"
            self._dice(200 if propio else 403, b'{"access_token": "pase"}' if propio else b"{}")
        elif self.path.startswith("/api/tablero/salud"):
            horas = (datetime.now(timezone.utc) - _hora(self._hecho())).total_seconds() / 3600 if self._hecho() else None
            self._dice(200, json.dumps({"horasDesdeTormentas": horas}).encode())
        else:
            self._dice(200, self.publicado.get(self.path.rpartition("/")[2], b"null"))

    def do_POST(self) -> None:
        if self.path == "/la-otra":
            self.publicado["tormentas"] = json.dumps({**json.loads(self.publicado["tormentas"]), "generadoEn": f"{_hora(self._hecho()) + timedelta(seconds=1):%Y-%m-%dT%H:%M:%SZ}"}).encode()
            return self._dice(200, b"{}")
        cuerpo = self.rfile.read(int(self.headers["Content-Length"]))
        if self.headers["Authorization"] != f"Bearer {CLAVE}" or self.headers["X-Tablero-Sha256"] != hashlib.sha256(cuerpo).hexdigest():
            return self._dice(401, b'{"error": "No autorizado."}')
        tipo, hecho = self.path.rpartition("/")[2], json.loads(cuerpo)["generadoEn"]
        if hecho <= self._hecho(tipo):
            return self._dice(409, json.dumps({"error": "Ya hay un documento igual de nuevo o m\u00e1s nuevo.", "generadoEn": self._hecho(tipo)}).encode())
        self.publicado[tipo] = cuerpo
        self._dice(201, json.dumps({"ok": True, "generadoEn": hecho}).encode())


if __name__ == "__main__":
    ThreadingHTTPServer((os.environ.get("ESCUCHA", "127.0.0.1"), PUERTO), Contesta).serve_forever()
