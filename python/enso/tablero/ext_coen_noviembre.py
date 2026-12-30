"""Lo que pasó antes del primer reporte del COEN que se guardó: del 1 de noviembre al 24 de diciembre de 2026.

El INDECI no guarda en un lugar alcanzable sus reportes viejos. El Congreso sí publica uno casi cada día hábil, con los datos del INDECI:
fecha, distrito, peligro y daños de cada emergencia. ``emergencias-noviembre.json`` trae las de lluvias y huaicos con alguna cifra, del
último reporte que las nombra. Se leyeron una vez, de 36 reportes, cuyas
frases están en ``tests/fixtures/sources/congreso-emergencias-2026.json``; ``sinReporte`` son los días hábiles sin ninguno.

* **Una emergencia, una vez.** Si el COEN ya la cuenta, vale el COEN. Se reconoce por su código SINPAD o por el lugar y la fecha, con el
  peligro que sea: ante la duda no se suma, porque la cuenta es un mínimo.
* **Aparte:** las tormentas eléctricas no entran en el total mientras los expertos no digan si son «lluvias». Tampoco las de los reportes nuevos.
"""

from __future__ import annotations

import json
import re
from datetime import date, timedelta
from functools import lru_cache
from pathlib import Path
from typing import Callable, Optional

DATOS = Path(__file__).resolve().parents[3] / "data" / "tablero" / "emergencias-noviembre.json"
_EN = re.compile(r"\b(distrito|provincia|departamento) de (.+?)(?:\s+-\s|$)")


@lru_cache(maxsize=1)
def datos() -> dict:
    return json.loads(DATOS.read_text(encoding="utf-8"))


def _reporte(h: dict) -> dict:
    """En la forma de un reporte del COEN ya leído (``ext_coen.lee_reporte``)."""
    return {"grupo": h.get("grupo", "electricas"), "titulo": h["peligro"], "hora": f"{h['reporte']}T17:00:00Z", "ocurrio": h["ocurrio"], "sinpad": h.get("sinpad"),
            "dep": h["dep"], "total": h["cifras"], "lugares": {h["distrito"] or "": h["cifras"]}}


def _sitios(emergencia: list[dict], distrito: Callable) -> set[str]:
    """Los códigos de los lugares que nombra: los de su cuadro y el de su título. Uno de todo el departamento da los dos dígitos."""
    out = {c for r in emergencia for c in r["lugares"] if c}
    for r in emergencia:
        m = _EN.search(r["titulo"])
        if m and r["dep"]:
            out.add((distrito(m[2], r["dep"], []) if m[1] == "distrito" else None) or (r["dep"] if m[1] != "distrito" else ""))
    return out - {""}


def _es(h: dict, emergencia: list[dict], sitios: set[str], cerca: Callable) -> bool:
    if h["sinpad"] and any(h["sinpad"] in (r["sinpad"], r["nombra"]) for r in emergencia):
        return True
    donde = next(iter(h["lugares"])) or h["dep"]
    return any(donde.startswith(s) or s.startswith(donde) for s in sitios) and any(cerca(h["ocurrio"], r["ocurrio"]) for r in emergencia)


def faltan(leidas: list[list[dict]], distrito: Callable, cerca: Callable) -> list[dict]:
    """Las que no están entre las emergencias ya leídas del COEN."""
    con_sitios = [(e, _sitios(e, distrito)) for e in leidas]
    return [h for h in map(_reporte, [*datos()["hechos"], *datos()["aparte"]]) if not any(_es(h, e, s, cerca) for e, s in con_sitios)]


def desde() -> Optional[str]:
    return f"{datos()['desde']}T05:00:00Z" if datos()["hechos"] else None


def sin_reportes(primero: str) -> Optional[str]:
    """Los días que nadie cubre, si el primer reporte del COEN guardado (su día) es posterior al último del Congreso. Pasa cuando se pierde
    la memoria y los de entonces ya salieron de la rama: el total baja, y hay que decirlo."""
    if not datos()["hechos"]:
        return None
    desde, hasta = date.fromisoformat(datos()["hasta"]) + timedelta(days=1), date.fromisoformat(primero) - timedelta(days=1)
    return f"Sin los reportes del {_dia(desde.isoformat())} al {_dia(hasta.isoformat())}, que se perdieron" if desde <= hasta else None


def _aparte(rayos: list[dict]) -> str:
    """«2 fallecidos y 3 heridos», de las tormentas eléctricas."""
    van = {k: sum(r["total"].get(k, 0) for r in rayos) for k in ("fallecidos", "heridos")}
    return " y ".join(f"{n} {k if n > 1 else k[:-1]}" for k, n in van.items() if n)


def aclara(rayos: list[dict]) -> Optional[str]:
    """Lo que no se suma, y de dónde sale lo anterior al COEN."""
    d, son = datos(), _aparte(rayos)
    sin_numero = sum(1 for h in d["hechos"] if h.get("sinNumero"))
    dichos = [f"Hasta el {_dia(d['hasta'])}, también de los reportes del Congreso con datos del INDECI" if d["hechos"] else "",
              f"Sin sumar {son} por tormentas eléctricas" if son else "",
              f"{sin_numero} derrumbe con fallecidos no dice cuántos" if sin_numero else ""]
    return ". ".join(filter(None, dichos)) or None


def _dia(iso: str) -> str:
    return f"{iso[8:10]}/{iso[5:7]}"
