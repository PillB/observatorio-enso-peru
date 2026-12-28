"""Un tablero de mentira y quien da el pase de Google, para ``prueba.sh``. Recibe como el de verdad: con su clave y con la huella del documento."""
import hashlib
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

PUERTO, CLAVE = 8099, "0123456789abcdef" * 4


class Contesta(BaseHTTPRequestHandler):
    publicado = b"null"

    def _dice(self, codigo: int, cuerpo: bytes) -> None:
        self.send_response(codigo)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(cuerpo)))
        self.end_headers()
        self.wfile.write(cuerpo)

    def do_GET(self) -> None:
        if self.path.startswith("/computeMetadata/"):
            propio = self.headers.get("Metadata-Flavor") == "Google"
            self._dice(200 if propio else 403, b'{"access_token": "pase"}' if propio else b"{}")
        else:
            self._dice(200, Contesta.publicado)

    def do_POST(self) -> None:
        cuerpo = self.rfile.read(int(self.headers["Content-Length"]))
        bien = self.headers["Authorization"] == f"Bearer {CLAVE}" and self.headers["X-Tablero-Sha256"] == hashlib.sha256(cuerpo).hexdigest()
        if bien:
            Contesta.publicado = cuerpo
        self._dice(201 if bien else 401, json.dumps({"ok": bien, "generadoEn": json.loads(cuerpo)["generadoEn"]}).encode())


if __name__ == "__main__":
    ThreadingHTTPServer(("127.0.0.1", PUERTO), Contesta).serve_forever()
