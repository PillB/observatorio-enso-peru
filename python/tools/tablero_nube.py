#!/usr/bin/env python3
"""Las lecturas de cada 15 minutos en Google Cloud (docs/tablero/nube.md): todo lo de afuera del Tablero, y «Alimentos».

    python tablero_nube.py            espera pedidos en el puerto ``PORT``: ``POST /vuelta`` lee y envía; ``POST /ensayo`` lee y solo cuenta qué vio
    python tablero_nube.py --vuelta   una vuelta; es lo que corre cada pedido. También ``--ensayo``

Corre los mismos lectores que ``tablero.yml``, sin cambiarles nada, y guarda lo que recuerdan en el depósito de ``tormentas_nube.py``. Es un
servicio y no un trabajo, como el de las tormentas, por lo que cuesta: casi todo el tiempo se espera a las fuentes, y a un servicio se le puede
pedir un cuarto de procesador.

**Cuándo no envía.** Una institución puede no atender a Google y sí a GitHub. Con más de ``CAIDAS`` de las fuentes sin responder, o si una de
«Alimentos» rechaza el pedido, lo de esta vuelta es peor que lo que lee el otro: no se envía, se dice, y a los 45 minutos GitHub lo cubre."""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import threading
import time
from datetime import UTC, datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Callable, NamedTuple, Optional

import httpx

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from enso.nombre import UA  # noqa: E402
from enso.tablero import ext_envio  # noqa: E402
from tools import equipo, tormentas_equipo, tormentas_nube  # noqa: E402

RAIZ = Path(__file__).resolve().parents[2]
SECRETO, MEMORIA = "TABLERO_NUBE_TOKEN", "tablero.tar"
#: Los boletines que pesan mucho los baja GitHub una vez al día y los deja aquí (``tablero.yml``, trabajo «memoria»).
LENTO = "https://raw.githubusercontent.com/PillB/observatorio-enso-peru/data-tablero/lento.json"
#: Segundos para cada paso. Suman menos que ``tormentas_nube.BASTA_S``: si uno se pasa se corta ese, y lo de los otros se envía y se guarda.
ALIMENTOS_S, EXTERNO_S, CONTRATO_S = 90, 340, 30
#: La vuelta se suelta sola a los 8 minutos (``tormentas_nube.a_tiempo``). Esto es por si no puede, y es menos que lo que espera Google.
TOPE_S = tormentas_nube.TRABADA_S
#: Qué parte de las fuentes puede faltar. En un día normal faltan una o dos de 46.
CAIDAS = 0.25
RECHAZOS = ("rechaza", "comprobacion")
#: Los archivos de la página (functions/_lib/alimentos-archivos.js). De los que esta carpeta no tenga, el sitio usa el suyo; ``estado.json`` está siempre.
ALIMENTOS = ("precios.json", "periodos.json", "generales.json", "estado.json")


class Paso(NamedTuple):
    """Cómo terminó un programa: su código, y lo último que dijo si terminó mal."""

    codigo: int
    dijo: str


def corre(orden: list[str], segundos: int) -> Paso:
    """Un lector en su propio proceso, desde ``python/``. Lo que dice va al registro de Google."""
    entorno = {k: v for k, v in os.environ.items() if k != SECRETO}  # lee archivos de internet: no necesita la clave
    try:
        r = subprocess.run([sys.executable, *orden], cwd=RAIZ / "python", timeout=segundos, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, env=entorno)
    except subprocess.TimeoutExpired:
        return Paso(-1, f"no terminó en {segundos} segundos")
    print(r.stdout, end="", flush=True)
    return Paso(r.returncode, "faltó memoria" if r.returncode == -9 else (r.stdout.strip().splitlines() or ["no dijo nada"])[-1][:300])


class Vuelta:
    """Una lectura entera sobre la carpeta de la memoria. Cada parte puede fallar sin detener a la otra: son dos pantallas."""

    def __init__(self, raiz: Path, sale: Path, cliente: httpx.Client, corre: Callable[[list[str], int], Paso] = corre, clave: Optional[str] = None):
        self.raiz, self.sale, self.cliente, self.corre, self.clave = raiz, sale, cliente, corre, clave
        self.fallas: list[str] = []
        self.dice: dict = {"fuentes": None, "faltan": [], "alimentos": []}

    def hace(self) -> dict:
        for que, parte in (("alimentos", self._alimentos), ("el Tablero", self._externo)):
            try:
                parte()
            except (OSError, KeyError, ValueError, ext_envio.NoGuardado) as e:
                self.fallas.append(f"{que}: {type(e).__name__}: {e}"[:300])
        return {**self.dice, "fallas": self.fallas}

    # --- «Alimentos» ---

    def _alimentos(self) -> None:
        carpeta = self.raiz / "alimentos"
        paso = self.corre(["-m", "tools.alimentos_refresca", "--carpeta", str(carpeta)], ALIMENTOS_S)
        if paso.codigo:
            self.fallas.append(f"alimentos: {paso.dijo}")
            return
        archivos = {n: _lee(carpeta / n) for n in ALIMENTOS if n == "estado.json" or (carpeta / n).exists()}
        malas = [f for f in archivos["estado.json"]["fuentes"] if f["falla"]]
        self.dice["alimentos"] = [f"{f['nombre']}: {f['falla']['que']} ({f['falla']['detalle']})" for f in malas]
        if any(f["falla"]["causa"] in RECHAZOS for f in malas):
            self.fallas.append(f"alimentos: no se envía, lo lee GitHub. {'; '.join(self.dice['alimentos'])}")
            return
        doc = {"schema": "tablero-alimentos-nube/1", "demo": False, "generadoEn": archivos["estado.json"]["revisado"], "archivos": archivos}
        self._envia("alimentos", json.dumps(doc, ensure_ascii=False, separators=(",", ":")).encode())

    # --- Lo de afuera del Tablero ---

    def _externo(self) -> None:
        doc = self.sale / "externo.json"
        self._lento()
        paso = self.corre(["-m", "enso.tablero.externo", "--out", str(doc), "--estado", str(self.raiz / "externo.json"), "--lento", str(self.raiz / "lento.json"),
                           "--reporte", str(self.sale / "reporte.json"), "--modo", "real"], EXTERNO_S)
        if paso.codigo:  # 1: ninguna fuente respondió
            self.fallas.append(f"el Tablero: {paso.dijo}")
            return
        fuentes = _lee(doc)["fuentes"]
        faltan = [f for f in fuentes if f["estado"] in ("error", "sin_dato")]
        self.dice.update(fuentes=len(fuentes), faltan=[f"{f['institucion']}, {f['producto']}: {f['detalle']}"[:200] for f in faltan])
        if len(faltan) > CAIDAS * len(fuentes):
            self.fallas.append(f"el Tablero: no respondieron {len(faltan)} de {len(fuentes)} fuentes. No se envía: lo lee GitHub")
            return
        contrato = self.corre([str(RAIZ / "docs/tablero/contrato/validar.py"), "externo", str(doc)], CONTRATO_S)
        if contrato.codigo:
            self.fallas.append(f"el Tablero: el documento no cumple el contrato y no se envía: {contrato.dijo}")
            return
        for tipo, cuerpo in ext_envio.envios(doc.read_bytes()).items():
            self._envia(tipo, cuerpo)

    def _lento(self) -> None:
        """Si no llega, sirve el de la vuelta anterior: son boletines semanales."""
        try:
            r = self.cliente.get(LENTO)
            if r.status_code == 200 and isinstance(r.json(), dict):
                (self.raiz / "lento.json").write_bytes(r.content)
        except (httpx.HTTPError, ValueError) as e:
            print(f"los boletines lentos no llegaron ({type(e).__name__}): sirven los de antes", flush=True)

    def _envia(self, tipo: str, cuerpo: bytes) -> None:
        if self.clave is None:  # es un ensayo
            return
        try:
            print(f"{tipo}: {ext_envio.envia(cuerpo, ext_envio.destino(tormentas_equipo._sitio(), tipo), self.clave, self.cliente)}: {len(cuerpo) / 1000:.0f} kB", flush=True)
        except ext_envio.NoGuardado as e:
            if e.guardado:  # GitHub envió uno más nuevo mientras tanto: el tablero está al día
                print(f"{tipo}: el tablero ya tenía uno del {e.guardado}", flush=True)
            else:
                self.fallas.append(f"el tablero no guardó {tipo}: {e}")


def _lee(ruta: Path) -> dict:
    return json.loads(ruta.read_text(encoding="utf-8"))


# --- Un pedido ----------------------------------------------------------------------------------------------------------------

def _linea(dice: dict, segundos: float) -> dict:
    """La línea que el registro de Google entiende. Los segundos son lo que se paga (docs/tablero/nube.md, «Lo que cuesta»)."""
    fallas = dice.get("fallas") or []
    bien = f"bien: faltan {len(dice.get('faltan') or [])} de {dice.get('fuentes')} fuentes del Tablero y {len(dice.get('alimentos') or [])} de Alimentos"
    return {"severity": "ERROR" if fallas else "INFO", "message": "; ".join(fallas) or bien, "segundos": round(segundos), **dice}


def ensayo(cliente: httpx.Client) -> dict:
    """Lee todo sin enviar ni guardar nada. ``instala.sh`` lo corre antes de encender el reloj: dice qué instituciones no atienden a Google, y si
    ``sirve`` encenderlo, que es cuando al menos una de las dos pantallas se pudo leer."""
    with tempfile.TemporaryDirectory() as raiz, tempfile.TemporaryDirectory() as sale:
        dice = Vuelta(Path(raiz), Path(sale), cliente).hace()
    return {**dice, "sirve": len(dice["fallas"]) < 2}


def vuelta(cliente: httpx.Client) -> dict:
    clave = os.environ.get(SECRETO, "").strip()
    if not clave:
        return {"fallas": [f"falta {SECRETO}"]}
    deposito = tormentas_nube.Deposito(cliente, os.environ["ENSO_CUBETA"], memoria=MEMORIA)
    with tempfile.TemporaryDirectory() as raiz_, tempfile.TemporaryDirectory() as sale:
        raiz = Path(raiz_)
        fallas = tormentas_nube.una_vuelta(deposito, raiz, datetime.now(UTC),
                                           lambda r: equipo.guarda_estado(r, Vuelta(r, Path(sale), cliente, clave=clave).hace()))
        return {**equipo.lee_estado(raiz), "fallas": fallas}


def una(que: str) -> int:
    empezo = time.monotonic()
    with httpx.Client(timeout=60, headers={"User-Agent": UA}) as cliente:
        dice = _linea({"--vuelta": vuelta, "--ensayo": ensayo}[que](cliente), time.monotonic() - empezo)
    print(json.dumps(dice, ensure_ascii=False), flush=True)
    return int(bool(dice["fallas"]))


def aparte(que: str) -> tuple[int, dict]:
    """En otro proceso: si se traba o se queda sin memoria, este contesta igual y dice por qué."""
    try:
        r = subprocess.run([sys.executable, __file__, que], timeout=TOPE_S, stdout=subprocess.PIPE, text=True)
    except subprocess.TimeoutExpired:
        return 500, _corte(f"la vuelta no terminó en {TOPE_S} segundos")
    print(r.stdout, end="", flush=True)
    try:
        dice = json.loads(r.stdout.strip().splitlines()[-1])
        return 500 if dice["fallas"] else 200, dice
    except (IndexError, KeyError, TypeError, ValueError):
        return 500, _corte("la vuelta se cortó: faltó memoria" if r.returncode == -9 else f"la vuelta terminó con {r.returncode} sin decir cómo le fue")


def _corte(por: str) -> dict:
    dice = _linea({"fallas": [por]}, 0)
    print(json.dumps(dice, ensure_ascii=False), flush=True)
    return dice


class Contesta(BaseHTTPRequestHandler):
    PEDIDOS = {"/vuelta": "--vuelta", "/ensayo": "--ensayo"}
    turno = threading.Lock()

    def do_POST(self) -> None:
        que = self.PEDIDOS.get(self.path)
        if que is None:
            self._dice(404, {"fallas": ["solo hay POST /vuelta y POST /ensayo"]})
        elif self.turno.acquire(blocking=False):
            try:
                sale = aparte(que)
            finally:
                self.turno.release()  # antes de contestar: quien recibe la respuesta ya puede pedir la siguiente
            self._dice(*sale)
        else:
            self._dice(409, {"fallas": ["ya hay una vuelta en marcha"]})

    def _dice(self, codigo: int, x: dict) -> None:
        cuerpo = json.dumps(x, ensure_ascii=False).encode()
        self.send_response(codigo)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(cuerpo)))
        self.end_headers()
        self.wfile.write(cuerpo)

    def log_message(self, *_args) -> None:
        """Lo que importa ya se escribió: una línea por vuelta."""


def main(argv: list[str]) -> int:
    if argv in (["--vuelta"], ["--ensayo"]):
        return una(argv[0])
    with ThreadingHTTPServer(("", int(os.environ.get("PORT", "8080"))), Contesta) as s:
        s.serve_forever()
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
