"""Avisos meteorológicos del SENAMHI desde su API de interoperabilidad (``interoperabilidad.senamhi.gob.pe/api``).

Desde el 17-12-2026 la tabla de avisos (``?p=aviso-meteorologico``) es una aplicación que solo responde desde el
Perú y no trae las filas en el HTML (``senamhi_avisos``, #193). La propia aplicación publica la guía de una API de
interoperabilidad (``/management/catalog``, leída el 23-12-2026 desde el Perú por ``scripts/senamhi/descubrir_api.py``)
que sí responde desde fuera del Perú, pero pide una clave (cabecera ``apikey``; sin ella, HTTP 401 «Missing API key
in request»). Con la clave en el secreto ``SENAMHI_API_KEY``, la corrida lee ``/weather-warnings/active`` y
``/weather-warnings/issued`` y arma la misma ``senamhi_avisos.Table`` que daba la página: número, título, vigencia y
nivel de cada aviso. Sin clave no se pide nada y la tabla sale, como antes, de la copia del recolector del Perú.

El sobre de cada respuesta es ``{status, message, trace, data}``; ``level`` es el nivel del aviso (2 amarillo, 3
naranja, 4 rojo; el de un aviso es el mayor entre sus días). Las dos API lo escriben distinto: la de interoperabilidad,
como texto (``"3"``) y con fechas ISO; el servicio de la aplicación, como objeto (``{"code": 3, "name": "Fuerte"}``) y
con fechas ``24/12/2026 10:00 horas`` (respuesta real del 24-12-2026 en ``tests/fixtures/senamhi``)."""

from __future__ import annotations

import json
import os
from datetime import datetime, timezone
from typing import Callable, Optional

from .senamhi_avisos import LIMA, Aviso, Shape, Table

BASE = "https://interoperabilidad.senamhi.gob.pe/api"
PATHS = ("/weather-warnings/active", "/weather-warnings/issued")
#: El servicio de la propia aplicación (sin clave, solo desde el Perú), que el recolector del Perú copia cada noche: una
#: sola lista con los avisos vigentes y los ya emitidos que aún no empiezan. No tiene las rutas de la API pública:
#: ``/active`` e ``/issued`` responden 404 (24-12-2026).
RELAY_URL = "https://servicios.senamhi.gob.pe/api/risks/weather-warnings"
#: Lo que dice la guía de la API (sección «Autenticación») de cada respuesta del gateway: la clave se entrega al
#: aprobar la cuenta y solo vale desde las IP de origen registradas en ella.
WHY = {401: " (falta la clave o no existe)",
       403: " (la IP de origen no está registrada en la cuenta, o la cuenta no tiene acceso a los avisos)",
       429: " (se superó el límite de consultas por día o por minuto de la cuenta)"}
ENV = "SENAMHI_API_KEY"
#: Nivel del aviso (``level``) → clase de la escala del observatorio. 0 y 1 no son avisos (nivel verde).
LEVEL = {"2": "amarillo", "3": "naranja", "4": "rojo"}

#: ``get(url, headers) -> (status, body)``; la corrida pasa uno con httpx.
Getter = Callable[[str, dict], tuple[int, bytes]]


def _moment(s: object) -> Optional[datetime]:
    """El instante, en Lima, de una fecha ISO o de una ``dd/mm/aaaa hh:mm horas``."""
    text = str(s).removesuffix("horas").strip()
    for read in (datetime.fromisoformat, lambda t: datetime.strptime(t, "%d/%m/%Y %H:%M"),
                 lambda t: datetime.strptime(t[:10], "%d/%m/%Y")):
        try:
            d = read(text)
        except ValueError:
            continue
        return d.astimezone(LIMA) if d.tzinfo else d.replace(tzinfo=LIMA)
    return None


def _timed(s: object, d: Optional[datetime]) -> Optional[datetime]:
    """``d`` si el texto trae la hora: un día sin hora no dice a qué hora empieza ni termina el aviso."""
    return d if d is not None and ":" in str(s) else None


def _level(item: dict, shape: Shape) -> Optional[str]:
    """La clase del nivel del aviso, o ``None`` si es verde (no es aviso) o no está en la escala (se cuenta)."""
    raw = item.get("level")
    level = str((raw.get("code") if isinstance(raw, dict) else raw) or "").strip()
    if level in LEVEL or level in ("0", "1"):
        return LEVEL.get(level)
    label = f"level {level or '—'}"
    shape.unknown[label] = shape.unknown.get(label, 0) + 1
    return None


def _ints(item: dict) -> Optional[tuple[int, int, int]]:
    try:
        return int(item["id"]), int(item["number"]), int(item["year"])
    except (KeyError, TypeError, ValueError):
        return None


def _aviso(item: dict, shape: Shape) -> Optional[Aviso]:
    """Un aviso de la API, o ``None`` (y ``shape`` cuenta por qué) si le falta el nivel, el número o una fecha."""
    level = _level(item, shape)
    if level is None:
        return None
    raw = [item.get("activeStartDate") or item.get("startDate"), item.get("activeEndDate") or item.get("endDate"),
           item.get("publishedDate") or item.get("emissionDate")]
    start, end, issued = map(_moment, raw)
    ints = _ints(item)
    if ints is None or start is None or end is None:
        shape.bad += 1
        return None
    ident, num, year = ints
    return Aviso(id=ident, year=year, num=num, title=str(item.get("title") or "").strip(),
                 issued=(issued or start).date(), start=start.date(), end=end.date(), level=level,
                 cancelled=bool(item.get("cancelled")), current=True, issued_at=_timed(raw[2], issued),
                 start_at=_timed(raw[0], start), end_at=_timed(raw[1], end))


def parse(bodies: list[bytes], shape: Optional[Shape] = None) -> list[Aviso]:
    """Los avisos de las respuestas (vigentes y emitidos), sin repetir ``id``. Lanza ``ValueError`` si una respuesta
    no tiene el sobre de la API (``status`` verdadero y ``data`` lista)."""
    shape = shape if shape is not None else Shape(form="api")
    out: dict[int, Aviso] = {}
    for body in bodies:
        env = json.loads(body)
        if not isinstance(env, dict) or env.get("status") is not True or not isinstance(env.get("data"), list):
            raise ValueError(f"respuesta sin el sobre de la API: {str(env)[:120]}")
        for item in env["data"]:
            shape.rows += 1
            a = _aviso(item, shape) if isinstance(item, dict) else None
            if a is not None:
                out.setdefault(a.id, a)
    return list(out.values())


def load(get: Getter, key: Optional[str] = None, now: Optional[datetime] = None) -> tuple[Optional[Table], str]:
    """La tabla de avisos desde la API y, si no se pudo, por qué («» sin clave: no se intenta)."""
    key = key if key is not None else os.environ.get(ENV, "").strip()
    if not key:
        return None, ""
    bodies = []
    for path in PATHS:
        try:
            status, body = get(BASE + path, {"apikey": key, "Accept": "application/json"})
        except Exception as exc:  # noqa: BLE001 — sin la API queda la copia del Perú
            return None, f"{path}: {type(exc).__name__}: {exc}"[:200]
        if status != 200:
            return None, f"{path}: HTTP {status}" + WHY.get(status, "")
        bodies.append(body)
    shape = Shape(form="api")
    try:
        avisos = parse(bodies, shape)
    except ValueError as exc:
        return None, str(exc)[:200]
    when = (now or datetime.now(timezone.utc)).isoformat(timespec="seconds")
    return Table(avisos, when, json.dumps([json.loads(b) for b in bodies], ensure_ascii=False).encode(), shape), ""


def origin(table) -> Optional[tuple[str, str]]:
    """(URL, canal) de una tabla que salió de una API: la de interoperabilidad (directa) o el servicio de la
    aplicación copiado en el Perú. ``None`` si salió de la página."""
    form = getattr(getattr(table, "shape", None), "form", "")
    return {"api": (BASE + PATHS[0], "direct"), "api-peru": (RELAY_URL, "relay-peru")}.get(form)


def from_relay(relay) -> tuple[Optional[Table], str]:
    """La tabla de avisos de la copia del Perú del servicio de la aplicación (``RELAY_URL``) y, si no, por qué («»
    sin copia del Perú). Si ese servicio cambia o pide una sesión, la copia no trae el sobre de la API y se dice."""
    if relay is None:
        return None, ""
    copy = relay.get(RELAY_URL)
    if copy is None:
        return None, "la copia del Perú no trae el servicio de avisos de la aplicación"
    shape = Shape(form="api-peru")
    try:
        avisos = parse([copy.body], shape)
    except ValueError as exc:
        return None, str(exc)[:200]
    return Table(avisos, getattr(copy, "archived_at", None), copy.body, shape), ""
