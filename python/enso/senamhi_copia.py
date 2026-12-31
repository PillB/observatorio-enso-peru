"""Copia, desde el Perú, de lo que da la API de interoperabilidad del SENAMHI con la clave de una cuenta.

La API acepta la clave solo desde las direcciones de internet registradas en la cuenta. GitHub Actions cambia de dirección en
cada corrida y no puede registrarse: la clave vive en el ``.env`` del equipo del recolector (``SENAMHI_API_KEY``), que pide
estas rutas una vez por noche y sube las respuestas a ``data-peru`` como cualquier otra fuente. Sin clave no se pide nada.

Rutas y límites: guía de la API 1.4.0 (``servicios.senamhi.gob.pe/api/management/catalog``, leída el 29-12-2026): 1.000
consultas al día en esta cuenta y una por segundo. Una noche usa 8, más una por cada aviso de río en curso (``MAX_RIOS``).

La clave no sale de aquí: no se sigue ninguna redirección (``httpx`` llevaría la cabecera ``apikey`` a otro servidor), de una
respuesta que no es 200 solo se guarda el código (la del 403 puede traer la dirección del equipo), y una que repita la clave
no se guarda.
"""

from __future__ import annotations

import time
from datetime import datetime, timezone
from typing import Callable, Iterator, Optional

import httpx

from .error_con_200 import lee_json
from .reach import BAD_LOCATION, Robots, RobotsHop
from .senamhi_api import BASE, PATHS, WHY

GRUPO = "senamhi-api"
CABECERA = "apikey"
RIOS = "/hydrological-warnings/active"
RUTAS = (*PATHS, RIOS, "/hydrological-warnings?days=2", "/short-term-warnings/active", "/short-term-warnings/issued",
         "/variables/LLUVIA/stations", "/climate-forecasts/scales")
#: Avisos de río en curso de los que se pide el detalle (hidrograma, umbrales y centros poblados).
MAX_RIOS = 40
#: La guía permite una consulta por segundo.
PAUSA_S = 1.1
MAX_BYTES = 8_000_000
#: Con estas respuestas la siguiente ruta daría lo mismo: se deja de pedir y no se gasta el cupo del día.
CORTE = frozenset(WHY)

Pide = Callable[[str], httpx.Response]


def _datos(body: bytes) -> object:
    """``data`` del sobre de la API. Lanza ``ValueError`` si la respuesta no lo tiene."""
    sobre = lee_json(body)
    if not isinstance(sobre, dict) or sobre.get("status") is not True or "data" not in sobre:
        raise ValueError("respuesta sin el sobre de la API")
    return sobre["data"]


def _problema(r: httpx.Response, clave: str) -> tuple[str, str]:
    """(clase, motivo) de una respuesta que no se guarda; («ok», «») si sirve. El motivo nunca cita la respuesta."""
    if r.status_code != 200:
        clase = "blocked" if r.status_code in CORTE else "http"
        return clase, f"HTTP {r.status_code}{WHY.get(r.status_code, '')}"
    if len(r.content) > MAX_BYTES:
        return "ok", f"más de {MAX_BYTES // 1_000_000} MB: no se guarda"
    if clave.encode() in r.content:
        return "parse_error", "la respuesta repite la clave: no se guarda"
    try:
        _datos(r.content)
    except ValueError:
        return "parse_error", "respuesta sin el sobre de la API"
    return "ok", ""


def lee(pide: Pide, ruta: str, clave: str) -> dict:
    """Una ruta, con la forma de las demás entradas del recolector (``peru_collector.fetch``)."""
    inicio = time.monotonic()
    out: dict = {"url": BASE + ruta, "status": None, "expect": "json", "body": b""}
    try:
        r = pide(BASE + ruta)
    except httpx.HTTPError as exc:
        out.update({"class": "connection", "error": type(exc).__name__})
    else:
        clase, motivo = _problema(r, clave)
        out.update({"status": r.status_code, "class": clase, "bytes": len(r.content), "detected": "json",
                    "content_type": r.headers.get("content-type", "")})
        out.update({"error": motivo} if motivo else {"body": r.content})
    return {**out, "fetched_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "elapsed_s": round(time.monotonic() - inicio, 1)}


def _detalles(r: dict) -> list[str]:
    """Las rutas del detalle de cada aviso de río en curso, de la respuesta de ``RIOS``."""
    if r["url"] != BASE + RIOS or not r["body"]:
        return []
    filas = _datos(r["body"])
    ids = [f.get("id") for f in filas if isinstance(f, dict)] if isinstance(filas, list) else []
    return [f"/hydrological-warnings/{i}" for i in ids if type(i) is int][:MAX_RIOS]


def _corridas(pide: Pide, clave: str, queda: Callable[[], float], espera: Callable[[float], None]) -> Iterator[dict]:
    rutas, fallos = list(RUTAS), 0
    while rutas and queda() > 0 and fallos < 2:
        r = lee(pide, rutas.pop(0), clave)
        yield r
        if r["status"] in CORTE:
            return
        fallos = fallos + 1 if r["status"] is None else 0
        rutas += _detalles(r)
        espera(PAUSA_S)


def pedidor(client, robots: Robots, clave: str) -> Pide:
    """Pide con la clave en su cabecera y sin seguir redirecciones: ``httpx`` la llevaría al otro servidor. Antes, la regla de
    todos los pedidos: ``Robots.allowed`` (sin la clave) y el ``Crawl-delay`` del servidor."""
    cabeceras = {CABECERA: clave, "Accept": "application/json"}

    def pide(url: str) -> httpx.Response:
        permiso = robots.allowed(url)
        if permiso is not True:
            raise RobotsHop(url, permiso, "robots.txt")
        robots.pace(url)
        try:
            return client.get(url, headers=cabeceras, follow_redirects=False)
        except BAD_LOCATION:  # httpx arma el salto aunque no lo siga: error del servidor, no de la corrida
            raise httpx.RemoteProtocolError("Location no válido") from None
    return pide


def copia(client, robots: Robots, clave: Optional[str], queda: Callable[[], float] = lambda: float("inf"),
          espera: Callable[[float], None] = time.sleep) -> list[dict]:
    """Las respuestas de esta noche, o ninguna si no hay clave. ``queda``: segundos del plazo de la corrida."""
    clave = (clave or "").strip()
    return list(_corridas(pedidor(client, robots, clave), clave, queda, espera)) if clave else []
