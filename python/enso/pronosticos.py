"""Los pronósticos de 24 horas del SENAMHI (lluvia y quebradas), y qué cambió de verdad en un departamento mientras falta el siguiente.

Cada capa (``DAILY``) trae un solo pronóstico, que rige de las 12:00 a las 12:00 del día siguiente, y el COEN lo repite en un boletín
de corto plazo que rige de la 1:00 a la 1:00. El SENAMHI publica el nuevo cuando el anterior ya terminó, a veces horas después:
el 28 de diciembre de 2026, en ese rato, 13 departamentos salieron del rojo sin que nadie hubiera dicho que el peligro bajó.

Por eso el Boletín compara la página con el último nivel que **dijo** de cada departamento (``Step.told``), que es el de la página
salvo en ese rato. Al terminar la edición, los dos son iguales o falta un pronóstico que daba al menos lo dicho; no hay otro caso. Así,
cada línea de un departamento parte del nivel en que quedó la anterior, y un correo que junta varias dice bien el cambio neto.
"""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import NamedTuple, Optional

from .plazos import moment
from .senamhi_idesep import SHORT_TERM

#: Capa → cómo se llama su pronóstico, en el orden en que se nombran.
DAILY = {"news-senamhi-lluvias": "lluvia", "news-senamhi-quebradas": "quebradas"}
#: Lo que dura un pronóstico.
SPAN = timedelta(hours=24)
#: Cuánto se espera al siguiente: hasta la 1:00 del otro día. Es una hora más de lo que dura, porque a esa hora termina el boletín del
#: COEN que repite uno: si se dejara de esperar antes, su fin parecería una baja.
WAIT = timedelta(hours=25)


def series(source: Optional[str], title: Optional[str]) -> Optional[str]:
    """La capa de la que es un aviso: la suya o, si es un boletín de corto plazo del COEN, la que repite. ``None`` si no es de estos."""
    if source in DAILY:
        return source
    text = (title or "").lower()
    return next((feed for words, feed in SHORT_TERM if "corto plazo" in text and words in text), None)


def just_ended(source: Optional[str], title: Optional[str], valid: Optional[dict], now: datetime) -> bool:
    """Si es uno de estos pronósticos y terminó hace menos de ``WAIT``, o de ``SPAN`` si es el boletín del COEN: los dos dejan de
    esperar a la misma hora."""
    end = moment((valid or {}).get("until"))
    return bool(end and series(source, title)) and timedelta(0) < now - end <= (WAIT if source in DAILY else SPAN)


class Step(NamedTuple):
    """El nivel de un departamento en dos ediciones seguidas. -1: sin avisos."""

    told: int  # el último que dijo el Boletín
    was: int  # el de la página, antes y ahora
    now: int
    missing: dict[str, int]  # capa → el nivel que daba un pronóstico que terminó y no tiene siguiente
    due: dict[str, int]  # los de ``missing`` que daban más que el nivel de hoy
    fresh: dict[str, int]  # los de ``due`` que la edición anterior no contaba
    blind: dict[str, int]  # capa → el último nivel leído allí, si su pronóstico más nuevo nombra al departamento sin nivel
    live: int  # el más alto que da el último pronóstico de cada capa

    @property
    def held(self) -> list[str]:
        """Las capas que faltan y daban al menos lo último que se dijo: mientras no lleguen, nadie sabe si bajó."""
        return [layer for layer in DAILY if max(self.missing.get(layer, -1), self.blind.get(layer, -1)) >= self.told]

    @property
    def change(self) -> bool:
        """Si hay un nivel nuevo que decir. No lo hay si vuelve el que ya se dijo, ni si baja y falta el pronóstico que lo daba."""
        return self.now > self.told or (self.now < self.told and not self.held)

    @property
    def moved(self) -> bool:
        """Si la página cambió. No cuenta si bajó porque terminó un pronóstico: ya lo dice su línea."""
        return self.now > self.was or (self.now < self.was and max(self.fresh.values(), default=-1) < self.was)


def missing(prev: dict, cur: dict, lapsed: list[dict], now: datetime) -> dict[str, dict]:
    """Capa → el pronóstico que terminó y no tiene siguiente: los de esta edición (``lapsed``) y, de una capa que ya no trae nada, el
    de la anterior, una sola vez: se dejó de esperar, y no por eso bajó."""
    known = cur.get("daily") or {}
    gone = {layer: f for layer, f in (prev.get("daily") or {}).items() if layer not in known and moment(f["until"]) <= now}
    return {**gone, **{a["layer"]: {"until": a["ended"], "ranks": a["ranks"]} for a in lapsed}}


def step(prev: dict, cur: dict, seg: dict, over: dict[str, dict]) -> Step:
    """Compara un departamento en los estados de dos ediciones. ``seg``: su fila de ahora; ``over``: ``missing``."""
    code = seg["code"]
    was = (prev.get("deps") or {}).get(code, -1)
    gave = _given(over, code)
    due = {layer: r for layer, r in gave.items() if r > today(seg)}
    fresh = {layer: r for layer, r in due.items() if not waited(prev, layer, over[layer]["until"], code)}
    live = _given(cur.get("daily") or {}, code)
    return Step(max(was, (prev.get("told") or {}).get(code, was)), was, seg["rank"], gave, due, fresh, _given(_unread(prev, cur), code), max(live.values(), default=-1))


def _unread(prev: dict, cur: dict) -> dict[str, dict]:
    """Capa → los niveles de antes donde el pronóstico más nuevo no se pudo leer; de una que ya no trae nada, los de la edición
    anterior, una sola vez, como en ``missing``."""
    known = cur.get("daily") or {}
    return {**{layer: f for layer, f in (prev.get("blind") or {}).items() if layer not in known}, **(cur.get("blind") or {})}


def _given(forecasts: dict[str, dict], code: str) -> dict[str, int]:
    """Capa → el nivel que da en un departamento, si le da alguno."""
    return {layer: f["ranks"][code] for layer, f in forecasts.items() if code in f["ranks"]}


def today(seg: dict) -> int:
    """El nivel de hoy: un rojo anunciado para mañana no reemplaza al que terminó."""
    return seg["rank"] if seg.get("now", True) else -1


def waited(prev: dict, layer: str, until: str, code: str) -> bool:
    """Si la edición anterior ya contaba al departamento como en espera de ese mismo pronóstico."""
    before = (prev.get("waits") or {}).get(layer) or {}
    return before.get("until") == until and code in before["deps"]
