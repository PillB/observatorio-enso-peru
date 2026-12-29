"""Cuántos avisos tiene un lugar en Mi zona, contado aparte del sitio (docs/niveles-de-aviso.md) para comparar con él.

La usan ``test_mi_zona_cuenta.py``, con una publicación guardada, y ``test_browser.py``, con la que se va a publicar. Las dos
exigen la misma cuenta: de menos es un aviso que no se ve, y de más, un aviso puesto en un lugar que no es el suyo.
"""

from __future__ import annotations

import re
from datetime import datetime

from enso import boletin

#: Lo que Mi zona lista: lo que rige, lo que está en curso y lo que viene.
OPEN = {"vigente", "en-curso", "proxima"}


def _when(s: str) -> datetime:
    return datetime.fromisoformat(s.replace("Z", "+00:00"))


def text_codes(a: dict) -> set[str]:
    """Los lugares que nombra el texto del aviso."""
    return {p["code"] for p in (a.get("geo") or {}).get("places") or [] if p.get("code")}


def _maps(a: dict, now: datetime) -> list[dict]:
    """Los mapas del aviso que a esa hora no terminaron. La estación de un río trae en ``zones`` nombres de lugares."""
    maps = [z for z in (a.get("detail") or {}).get("zones") or [] if isinstance(z, dict)]
    return [z for z in maps if not z.get("until") or _when(z["until"]) >= now]


def map_codes(a: dict, now: datetime) -> set[str]:
    """Los distritos con nivel (amarillo a rojo) en los mapas del aviso, de los días que a esa hora no terminaron."""
    return {c for z in _maps(a, now) for rank in "123" for c in (z.get("levels") or {}).get(rank, [])}


def touches(a: dict, code: str, now: datetime) -> bool:
    """Un aviso con mapas toca los distritos de sus mapas, los nombre o no el texto; si no tiene o ya terminaron, los del
    texto. Un código toca el lugar si es él, lo contiene o está dentro."""
    return any(c.startswith(code) or code.startswith(c) for c in map_codes(a, now) or text_codes(a))


def _warning(a: dict):
    """El aviso que es una entrada: su año y número (de la lista o del mapa que le dio el nivel) o, sin número, ella misma. Un
    «en este momento…» que cita un aviso no es ese aviso."""
    av, m = a.get("aviso") or {}, re.search(r"\baviso N° (\d+)-(\d{4})\b", (a.get("severity") or {}).get("basis") or "")
    if a.get("kind") == "pronostico" and av.get("num"):
        return av["year"], av["num"]
    return (int(m[2]), int(m[1])) if m else id(a)


def count(alerts: list[dict], code: str, now: datetime) -> int:
    """Los avisos que rigen o vienen en un lugar, cada uno una vez. Una detección de satélite no es un aviso: va aparte."""
    return len({_warning(a) for a in alerts if a.get("kind") != "deteccion" and boletin.phase(a, now) in OPEN and touches(a, code, now)})


def busiest_department(alerts: list[dict], now: datetime) -> str:
    return max((f"{n:02d}" for n in range(1, 26)), key=lambda c: count(alerts, c, now))
