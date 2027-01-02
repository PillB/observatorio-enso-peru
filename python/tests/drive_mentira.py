"""Un Google Drive de mentira, con la puerta de verdad adentro: corre ``tools/drive_puerta.js`` en node (``drive_google.mjs``). No es una prueba."""
from __future__ import annotations

import hashlib
import json
import subprocess
from pathlib import Path

from tools import drive

URL = "https://script.google.com/macros/s/AKfycb" + "x" * 40 + "/exec"
CLAVE, LEE = "e" * 64, "1" * 64


class Google:
    """``manda`` hace lo que ``drive._manda``. ``reloj``: la hora del Google, en segundos."""

    def __init__(self, **con):
        self.node = subprocess.Popen(["node", str(Path(__file__).with_name("drive_google.mjs"))], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True,
                                     encoding="utf-8")
        self.pedidos: list[str] = []
        self.bytes, self.pasa, self.reloj = 0, [], lambda: 0
        h = [hashlib.sha256(c.encode()).hexdigest() for c in (CLAVE, LEE)]
        self.orden("empieza", puerta=str(drive.PUERTA), escribe=h[0], lee=h[1], con=con)

    def orden(self, hace: str, **con) -> dict:
        self.node.stdin.write(json.dumps({"hace": hace, **con}) + "\n")
        self.node.stdin.flush()
        r = json.loads(self.node.stdout.readline())
        assert "error" not in r, r["error"]
        return r

    def manda(self, url: str, cuerpo: bytes) -> tuple[int, bytes]:
        """``pasa``: lo que le pasa a los pedidos que siguen, en orden. Una respuesta ya hecha, una excepción, o ``"se pierde"``: el pedido se
        cumple y la respuesta no llega."""
        self.pedidos.append(json.loads(cuerpo)["hace"])
        self.bytes += len(cuerpo)
        pasa = self.pasa.pop(0) if self.pasa else None
        if isinstance(pasa, tuple):
            return pasa
        if isinstance(pasa, Exception):
            raise pasa
        r = self.orden("pide", cuerpo=cuerpo.decode(), segundo=self.reloj())
        if pasa == "se pierde":
            raise ConnectionResetError("cortada")
        return r["codigo"], r["cuerpo"].encode()

    def hay(self) -> dict[str, dict]:
        """Lo guardado, por su lugar en Drive. Las carpetas terminan en /."""
        return {f["donde"] + ("" if "size" in f else "/"): f for f in self.orden("hay")["archivos"]}

    def cambia(self, **con) -> None:
        self.orden("cambia", con=con)

    def toca(self, donde: str, **con) -> None:
        texto = {"texto": con.pop("texto")} if "texto" in con else {}
        self.orden("toca", id=self.hay()[donde]["id"], con=con, **texto)

    def borra(self, donde: str) -> None:
        self.orden("borra", id=self.hay()[donde]["id"])

    def cierra(self) -> None:
        self.node.stdin.close()
        self.node.stdout.close()
        self.node.wait(10)

    def elegido(self) -> dict:
        r = drive.Drive({"id": "drive:", "ruta": URL}, self.manda, CLAVE).pide("prepara")
        return {"id": f"drive:{r['carpeta']}", "ruta": URL}

    def drive(self, elegido: dict, clave: str = CLAVE) -> drive.Drive:
        return drive.Drive(elegido, self.manda, clave)
