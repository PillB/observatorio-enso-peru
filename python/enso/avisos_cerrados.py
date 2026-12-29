"""Días de un aviso meteorológico que el SENAMHI canceló o reemplazó por los de otro aviso.

Su lista no lo dice: el 28 de diciembre de 2026 daba el aviso 540 por vigente hasta el 29, y el 541 ya lo había reemplazado
desde el 28. El sitio pintaba los dos, y el 29 había 274 distritos con más nivel que el que el SENAMHI les daba. Lo dice cada mapa
del aviso (``senamhi_idesep.CLOSED``):

* un día cancelado se quita;
* un día reemplazado se quita cuando ya se ve el aviso que lo reemplaza: uno posterior, del mismo fenómeno, que ese día cubre al
  menos la mitad de sus distritos. En los seis días reemplazados de los avisos 331 a 542 (451, 515 y 540), el que reemplaza
  cubre del 80 al 100 % y los demás, 3 % o menos. Si no se ve (sus mapas no se pudieron leer), el día queda y se anota
  (``idesep-replaced-unseen``): mejor un nivel de más que un aviso que nadie ve;
* si no le queda por delante ningún día con zonas, el aviso está cerrado (``aviso.cancelled`` o ``aviso.replaced``): no se pinta, y
  el Boletín lo dice en los departamentos que pintaba.

Cada corrida decide de nuevo desde lo que dio el SENAMHI (``original``), que es también con lo que se comparan los mensajes que
repiten el aviso: ellos traen todos los días.
"""

from __future__ import annotations

from datetime import datetime
from typing import Iterable, Optional

from .senamhi_idesep import ACTIVE, FEN_WORDS, LIMA, _iso, _same_day, _when
from .textnorm import fold

Key = tuple[int, int]
#: Un aviso leído en esta corrida: la entrada, su número, su año y sus mapas (``senamhi_idesep.Reader.read``).
Read = tuple[dict, int, int, list[dict]]
#: Lo que cambia en la entrada al cerrarle días.
CHANGED = ("valid", "text", "aviso")
#: Parte de los distritos de un día que cubre el aviso que lo reemplaza.
SHARE = 0.5


def reopen(alert: dict, now: datetime) -> None:
    """La entrada como la dio el SENAMHI, antes de quitarle días en una publicación anterior."""
    if alert.get("original"):
        alert.update({k: v for k, v in alert["original"].items() if k in CHANGED})
        _set_phase(alert, now)


def _set_phase(alert: dict, now: datetime) -> None:
    from .severity import phase

    alert["phaseAtPublication"] = phase("pronostico", alert["valid"], alert.get("date"), now)


def close_days(alerts: list[dict], read: list[Read], now: datetime) -> list[str]:
    """Quita de los avisos leídos los días cerrados, y devuelve los reemplazados que quedan porque el aviso nuevo no se ve."""
    shown = _shown(alerts, read)
    read = [r for r in read if r[0].get("phaseAtPublication") in ACTIVE]  # a lo que ya terminó no hay qué quitarle
    # Primero se decide todo: un aviso reemplaza a otro con los días que dibujó, aunque también a él le cierren alguno.
    shut = [[m for m in maps if m["closed"] and _is_shut(a, (year, num), m, shown, now)] for a, num, year, maps in read]
    for r, days in zip(read, shut):
        _close(r, days, now)
    return list(dict.fromkeys(w for r, days in zip(read, shut) for w in _waiting(r, days)))


def _shown(alerts: list[dict], read: list[Read]) -> list[tuple[Key, dict]]:
    """Los avisos del SENAMHI que se ven, también los de la publicación anterior cuyos mapas no se leyeron ahora."""
    from .sourcefeed import DIRECT

    official = [a for a in alerts if a.get("source") == DIRECT]
    return [((year, num), a) for a, num, year, _ in read] + [((a["aviso"]["year"], a["aviso"]["num"]), a) for a in official]


def _waiting(r: Read, shut: list[dict]) -> list[str]:
    _, num, year, maps = r
    return [f"el mapa {m['k']} del aviso {num}-{year}" for m in maps if m["closed"] and m not in shut]


def _is_shut(alert: dict, key: Key, m: dict, shown: Iterable[tuple[Key, dict]], now: datetime) -> bool:
    if m["closed"] == "cancelled" or _harmless(m, now):
        return True
    mine = _districts(alert, m["from"])
    if not mine:  # su dibujo no se leyó: queda como en la publicación anterior
        return m["k"] in ((alert.get("original") or {}).get("closed") or [])
    return any(k > key and _same_hazard(m, row) and len(mine & _districts(row, m["from"])) >= SHARE * len(mine) for k, row in shown)


def _harmless(m: dict, now: datetime) -> bool:
    """Un día sin zonas de aviso, o que ya pasó: quitarlo no deja a nadie sin saber."""
    warns = m["unread"] or any(r > 0 for r in m["ranks"])
    return not warns or bool(m["until"] and m["until"] <= now)


def _same_hazard(m: dict, row: dict) -> bool:
    return FEN_WORDS.get(m["fen"], "") in fold(row.get("title") or "")


def _districts(row: dict, at: Optional[datetime]) -> set[str]:
    """Los distritos que el aviso pinta el día (en Lima) de ``at``."""
    from .zonas import zone_ranks

    return {c for z in _zones(row) if _same_day(_when(z.get("from")), at) for c, _ in zone_ranks(z.get("levels") or {})}


def _zones(row: dict) -> list[dict]:
    return [z for z in (row.get("detail") or {}).get("zones") or [] if isinstance(z, dict)]


def _close(r: Read, shut: list[dict], now: datetime) -> None:
    alert, num, year, maps = r
    alert.pop("original", None)
    if shut and not (alert.get("aviso") or {}).get("cancelled"):  # si lo canceló la lista, ya está cerrado entero
        alert["original"] = _original(alert, shut)
        live = [m for m in maps if m not in shut]
        left = _left(alert["valid"], live, now)
        if left:
            _trim(alert, left, shut)
        else:
            _finish(alert, {"num": num, "year": year}, shut)
        _say(alert, _said(shut, bool(live)))
        _set_phase(alert, now)


def _original(alert: dict, shut: list[dict]) -> dict:
    return {**{k: alert[k] for k in CHANGED if k in alert}, "closed": [m["k"] for m in shut]}


def _left(valid: dict, live: list[dict], now: datetime) -> Optional[dict]:
    """La vigencia sin los días cerrados del comienzo o del final, o ``None`` si por delante no le queda ninguno con zonas: con uno
    de nivel 1, los mapas del sitio pintaban los departamentos del título con el nivel de los días cancelados. Un mensaje puede
    nombrar solo parte de los días. La hora que da la lista queda si su día sigue."""
    if all(_harmless(m, now) for m in live):
        return None
    start = max(filter(None, (live[0]["from"], _when(valid.get("from")))))
    end = min(filter(None, (live[-1]["until"], _when(valid.get("until")))), default=start)
    return {**valid, "from": _iso(start), "until": _iso(end)} if start < end else None


def _trim(alert: dict, left: dict, shut: list[dict]) -> None:
    """Le quedan días: rige solo en ellos."""
    gone = {m["k"] for m in shut}
    alert["valid"] = left
    if _zones(alert):
        alert["detail"]["zones"] = [z for z in _zones(alert) if z.get("map") not in gone]


def _finish(alert: dict, who: dict, shut: list[dict]) -> None:
    """No le queda ninguno. Sus zonas siguen en la entrada, sin pintarse: dicen a qué departamentos les toca saberlo."""
    replaced = any(m["closed"] == "replaced" for m in shut)
    alert["aviso"] = {**who, **(alert.get("aviso") or {}), "cancelled": not replaced, "replaced": replaced}


def _said(shut: list[dict], part: bool) -> str:
    """Lo que se lee en la entrada: que el SENAMHI cerró el aviso o, si no fue entero (``part``), qué días."""
    verbs = {"replaced": "reemplazó este aviso por otro", "cancelled": "canceló este aviso"}
    days = {how: [m["from"].astimezone(LIMA) for m in shut if m["closed"] == how and m["from"]] for how in verbs}
    return " ".join(f"El SENAMHI {verb}{_on(days[how]) if part or all(days.values()) else ''}." for how, verb in verbs.items()
                    if any(m["closed"] == how for m in shut))


def _on(days: list[datetime]) -> str:
    from .boletin import MESES, join_es

    return f" para {join_es([f'el {d.day} de {MESES[d.month - 1]}' for d in days])}" if days else ""


def _say(alert: dict, said: str) -> None:
    """Solo en la entrada del SENAMHI: el texto de un mensaje es de quien lo escribió."""
    from .sourcefeed import DIRECT

    text = alert.get("text") or ""
    if alert.get("source") == DIRECT and said not in text:
        alert["text"] = f"{said} {text}".strip()
