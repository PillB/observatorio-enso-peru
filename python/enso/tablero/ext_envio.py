"""Envía al tablero el documento externo y, aparte, lo que de él se ve sin cuenta, y comprueba que quedaron guardados.

Uso:
    TABLERO_INGESTA_TOKEN=... python -m enso.tablero.ext_envio --doc DOC.json --url https://enso-peru.pages.dev

Salidas: 0, quedó guardado (o no hay token: el tablero aún no está configurado); 1, el tablero no lo guardó; 2, no pudo
correr. El token no se imprime ni viaja sin cifrar.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
import time
from pathlib import Path
from typing import Callable, Optional
from urllib.parse import urlsplit

import httpx

from .ext_publico import parte

RUTA = "/api/tablero/ingesta/"
ESPERAS_S = (2, 8)
TOKEN = "TABLERO_INGESTA_TOKEN"
#: El plan gratuito de D1 admite 500 MB por base. Llena, no guarda nada más: ni los documentos ni lo que cargan las áreas.
BASE_MAXIMA_MB = 500


class NoGuardado(RuntimeError):
    """El tablero respondió que no, o no respondió. El texto dice por qué, y ``guardado``, la hora del que tiene si es que no es más viejo."""

    def __init__(self, texto: str, guardado: str = ""):
        super().__init__(texto)
        self.guardado = guardado


def destino(url: str, tipo: str = "externo") -> str:
    """La dirección de la ingesta. Sin https el token viajaría a la vista; solo se admite para una prueba local."""
    p = urlsplit(url)
    if p.scheme != "https" and p.hostname not in ("localhost", "127.0.0.1"):
        raise ValueError(f"la dirección del tablero tiene que ser https: {url!r}")
    return f"{p.scheme}://{p.netloc}{RUTA}{tipo}"


def _dice(r: httpx.Response) -> dict:
    try:
        datos = r.json()
    except ValueError:
        return {}
    return datos if isinstance(datos, dict) else {}


def _un_intento(cliente: httpx.Client, url: str, cuerpo: bytes, cabeceras: dict) -> Optional[httpx.Response]:
    """La respuesta, o ``None`` si vale la pena repetir: la red falló o el servidor está en problemas."""
    try:
        r = cliente.post(url, content=cuerpo, headers=cabeceras)
    except httpx.HTTPError:
        return None
    return None if r.status_code >= 500 and r.status_code != 503 else r


def _anota_base(mb: object) -> None:
    """Lo que ocupa la base, para el registro y para ``tablero-vigila.cjs``, que abre la incidencia. Sin el dato no se anota un cero."""
    if isinstance(mb, bool) or not isinstance(mb, (int, float)):
        print("::notice::el tablero no dijo cuánto ocupa su base")
        return
    print(f"base del tablero: {mb} MB de {BASE_MAXIMA_MB}")
    if salida := os.environ.get("GITHUB_OUTPUT"):
        with open(salida, "a", encoding="utf-8") as f:
            f.write(f"base_mb={mb}\n")


def _rechazo(codigo: int, dicho: dict) -> NoGuardado:
    return NoGuardado(f"HTTP {codigo}: {str(dicho.get('error') or 'respuesta que no es de la ingesta')[:300]}",
                      str(dicho.get("generadoEn") or "") if codigo == 409 else "")


def envia(cuerpo: bytes, url: str, token: str, cliente: httpx.Client, dormir: Callable[[float], None] = time.sleep) -> str:
    """Repetir es seguro: el mismo documento no se guarda dos veces. Un 200 no basta: la respuesta tiene que nombrar la
    hora de este documento, porque una página de Cloudflare también responde 200."""
    cabeceras = {"Authorization": f"Bearer {token}", "Content-Type": "application/json",
                 "X-Tablero-Sha256": hashlib.sha256(cuerpo).hexdigest()}
    hora = json.loads(cuerpo)["generadoEn"]
    r = _un_intento(cliente, url, cuerpo, cabeceras)
    for espera in ESPERAS_S:
        if r is not None:
            break
        dormir(espera)
        r = _un_intento(cliente, url, cuerpo, cabeceras)
    if r is None:
        raise NoGuardado(f"el tablero no respondió en {len(ESPERAS_S) + 1} intentos")
    dicho = _dice(r)
    if r.status_code not in (200, 201) or dicho.get("ok") is not True or dicho.get("generadoEn") != hora:
        raise _rechazo(r.status_code, dicho)
    if dicho.get("repetido"):
        return "ya estaba guardado"
    _anota_base(dicho.get("baseMB"))
    return "guardado"


def envios(cuerpo: bytes) -> dict[str, bytes]:
    """Lo que se envía: el documento tal cual y su parte pública."""
    publico = json.dumps(parte(json.loads(cuerpo)), ensure_ascii=False, separators=(",", ":"))
    return {"externo": cuerpo, "publico": publico.encode()}


def envia_todo(cuerpo: bytes, url: str, token: str, cliente: httpx.Client, dormir: Callable[[float], None] = time.sleep) -> int:
    """Que uno no se guarde no frena al otro: son dos pantallas."""
    fallas = 0
    for tipo, suyo in envios(cuerpo).items():
        try:
            print(f"{tipo}: {envia(suyo, destino(url, tipo), token, cliente, dormir)}: {len(suyo) / 1000:.0f} kB")
        except NoGuardado as exc:
            print(f"::error::el tablero no guardó el documento {tipo}: {exc}")
            fallas = 1
    return fallas


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--doc", type=Path, required=True)
    ap.add_argument("--url", required=True)
    a = ap.parse_args(argv)
    token = os.environ.get(TOKEN, "")
    if not token:
        print(f"::notice::no hay {TOKEN}: el tablero no está configurado y el documento no se envía")
        return 0
    try:
        cuerpo = a.doc.read_bytes()
        with httpx.Client(timeout=30) as cliente:
            return envia_todo(cuerpo, a.url, token, cliente)
    except (OSError, ValueError, KeyError) as exc:
        print(f"no pudo correr: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
