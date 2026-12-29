#!/usr/bin/env python3
"""El respaldo del pronóstico de tormentas al lado de un n8n (docs/tormentas.md, «El respaldo al lado de n8n»).

    python tormentas_servidor.py            espera en el puerto 8080: cada ``POST /vuelta`` da una vuelta y contesta cómo le fue
    python tormentas_servidor.py --vuelta   una vuelta; es lo que corre cada pedido

n8n es el reloj y quien avisa, y aquí se calcula: sus nodos no traen las bibliotecas ni esperan tanto. Es el mismo cálculo que en las otras
computadoras, siempre de respaldo: envía si lo publicado se quedó atrás, o una vez por semana para probar que puede.

Contesta 200 si anduvo, 500 si algo falló y 409 si ya hay una vuelta en marcha, siempre con ``CAMPOS`` en JSON. No pide clave: solo tiene que
llegar a él la red interna de Docker, y lo más que consigue quien llegue es que calcule."""

from __future__ import annotations

import json
import os
import subprocess
import sys
import threading
import time
import traceback
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Callable

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from tools import equipo, tormentas_equipo, tormentas_nube  # noqa: E402

PUERTO = 8080
#: La vuelta se suelta sola a los 8 minutos y se mata a los 9. Esto es por si ni eso.
TOPE_S = tormentas_nube.TRABADA_S + 30
#: ``hizo`` se dice aparte de ``resultado``: con otra falla en la misma vuelta también hay que saber que es él quien está enviando.
CAMPOS = ("resultado", "hizo", "imagen", "enviado", "titular", "segundos", "fallas", "avisos")


def da_una(raiz: Path) -> int:
    """Una vuelta, en este proceso. Siempre de respaldo, aunque se borre lo guardado."""
    def lee() -> str:
        return os.environ.get(tormentas_equipo.SECRETO, "").strip()
    tormentas_nube.a_tiempo(lambda: tormentas_equipo.una_vuelta(raiz, lee, tormentas_nube.TRABADA_S, respaldo=True))
    return 0


def aparte() -> str:
    """Una vuelta en otro proceso: si se traba o se queda sin memoria, este sigue contestando; y al terminar devuelve sus 800 MB. Devuelve por qué
    se cortó, o nada."""
    try:
        codigo = subprocess.run([sys.executable, __file__, "--vuelta"], timeout=TOPE_S).returncode
    except subprocess.TimeoutExpired:
        return f"la vuelta no terminó en {TOPE_S} segundos"
    if codigo == -9:
        return "la vuelta se cortó: casi siempre es que faltó memoria"
    return f"la vuelta terminó con {codigo}: el motivo está en «docker logs tormentas»" if codigo else ""


def una_vuelta(raiz: Path, corre: Callable[[], str] = aparte) -> tuple[int, dict]:
    """Con qué se contesta. Lo que dejó dicho una vuelta anterior no pasa por lo de esta."""
    empezo, desde = time.monotonic(), f"{datetime.now(timezone.utc):%Y-%m-%dT%H:%M:%SZ}"
    corte = corre()
    e = equipo.lee_estado(raiz)
    if e.get("ultimaVuelta", "") < desde:
        e = {"fallas": [] if corte else ["la vuelta no dejó dicho cómo le fue"]}
    fallas = [*([corte] if corte else []), *e.get("fallas", [])]
    dice = {"resultado": "falla" if fallas else e.get("hizo", "nada nuevo"), "segundos": round(time.monotonic() - empezo), "fallas": fallas, "avisos": e.get("avisos", [])}
    return 500 if fallas else 200, {k: dice.get(k, e.get(k)) for k in CAMPOS}


class Contesta(BaseHTTPRequestHandler):
    def do_POST(self) -> None:
        if self.path != "/vuelta":
            self._dice(404, {"error": "solo hay POST /vuelta"})
        elif self.server.turno.acquire(blocking=False):
            try:
                codigo, dice = una_vuelta(self.server.raiz)
            finally:
                self.server.turno.release()
            print(json.dumps(dice, ensure_ascii=False), flush=True)
            self._dice(codigo, dice)
        else:
            self._dice(409, {**dict.fromkeys(CAMPOS), "resultado": "ocupado", "fallas": [], "avisos": []})

    def _dice(self, codigo: int, x: dict) -> None:
        cuerpo = json.dumps(x, ensure_ascii=False).encode()
        self.send_response(codigo)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(cuerpo)))
        self.end_headers()
        self.wfile.write(cuerpo)

    def log_message(self, *_args) -> None:
        """Lo que importa ya se escribió: una línea por vuelta."""


class Servidor(ThreadingHTTPServer):
    def __init__(self, raiz: Path, puerto: int = PUERTO):
        super().__init__(("", puerto), Contesta)
        self.raiz, self.turno = raiz, threading.Lock()


def _termina(hace: Callable[[], int]) -> None:
    """Termina el proceso sin esperar a una descarga que no contesta, también si por ella se cortó la vuelta: ya está todo guardado."""
    codigo = 1
    try:
        codigo = hace()
    except Exception:  # noqa: BLE001 — sea lo que sea, el motivo queda dicho
        traceback.print_exc()
    finally:
        sys.stdout.flush()
        os._exit(codigo)


def main(argv: list[str]) -> int:
    raiz = equipo.carpeta("tormentas")
    if argv == ["--vuelta"]:
        return da_una(raiz)
    with Servidor(raiz) as s:
        print(f"Espera pedidos en el puerto {PUERTO}", flush=True)
        s.serve_forever()
    return 0


if __name__ == "__main__":
    if sys.argv[1:] == ["--vuelta"]:
        _termina(lambda: main(sys.argv[1:]))
    sys.exit(main(sys.argv[1:]))
