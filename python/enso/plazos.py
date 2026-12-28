"""El nivel de un aviso **en un lugar y en un momento**: la única cuenta de la que salen todas las partes del boletín.

Un aviso del SENAMHI por zonas dura varios días y cada día pinta distinto: el N° 530 de diciembre de 2026 era rojo en
cinco departamentos el 24, en tres el 25, y naranja o amarillo en otros diecinueve. El boletín usaba en unas partes el
nivel de cada departamento y en otras el del aviso entero: la línea de tiempo pintaba de rojo diecinueve, «hasta
cuándo» era el fin de todo el aviso y no el del rojo, y el cambio decía «nuevo aviso rojo en Áncash, Apurímac y
Arequipa», que eran naranjas. Aquí cada aviso se parte en **tramos** (desde, hasta, nivel) por departamento, y el
nivel de hoy, hasta cuándo y el de cada plazo se leen de esos tramos.

Los instantes en que algo cambia (``transitions``) sirven además para dejar hechos los **momentos** siguientes
(``boletin.moments``): los niveles del SENAMHI cambian a medianoche y la actualización corre a las 23:37.
"""

from __future__ import annotations

import re
from datetime import datetime, timedelta, timezone
from typing import Any, Iterable, Iterator, Optional

from .zonas import by_unit, zone_ranks

#: Un tramo: (inicio o None si ya venía, fin o None si el aviso no lo dice, nivel).
Span = tuple[Optional[datetime], Optional[datetime], int]
#: Dos días seguidos de un aviso terminan 23:59 y empiezan 00:00: con hasta una hora entre uno y otro, siguen.
JOIN = timedelta(hours=1)
#: Los plazos de la línea de tiempo, en horas desde el corte: (id, etiqueta, desde, hasta).
WINDOWS = [("ahora", "Ahora", None, None), ("24h", "Próximas 24 h", 0, 24), ("72h", "De 24 a 72 h", 24, 72),
           ("despues", "Más adelante", 72, None)]


def moment(v: Any) -> Optional[datetime]:
    """Una fecha ISO con su zona (UTC si no la trae), o None si falta, no se entiende o es un «sin fecha» escrito como
    fecha (9999-12-31): sumarle una hora detenía el boletín entero."""
    try:
        d = datetime.fromisoformat(str(v or "").replace("Z", "+00:00"))
    except ValueError:
        return None
    return None if not 1900 < d.year < 9000 else d if d.tzinfo else d.replace(tzinfo=timezone.utc)


#: Hasta cuándo vale un aviso cuya fuente escribe «sin término» como una fecha: 9999-12-31.
NEVER = datetime(8999, 12, 31, tzinfo=timezone.utc)


def end_moment(v: Any) -> Optional[datetime]:
    """El fin de una vigencia: ``moment``, o ``NEVER`` si es un «sin término» escrito como fecha."""
    return NEVER if re.match(r"9\d{3}-", str(v or "")) else moment(v)


def zone_days(item: dict, now: datetime) -> list[dict]:
    """Los días por zonas de un aviso que aún no terminan: [{from, until, deps: {departamento: nivel más alto}}]."""
    out = []
    for z in _days(item):
        until = moment(z.get("until"))
        deps = by_unit(dict(sorted(zone_ranks(z.get("levels") or {}), key=lambda cr: cr[1])), 2)
        if deps and (until is None or until >= now):
            out.append({"from": z.get("from"), "until": z.get("until"), "deps": deps})
    return out


def drawn_rank(item: dict) -> int:
    """El nivel más alto que dieron los mapas de un aviso en cualquiera de sus días, también los que ya terminaron."""
    return max((r for z in _days(item) for _, r in zone_ranks(z.get("levels") or {})), default=0)


def days_over(item: dict, now: datetime) -> bool:
    """Un aviso vigente cuyos días por zonas ya terminaron todos: su nivel más alto era el de un día que pasó, quizá en
    otro lugar, y no se le da a ninguno (``sinMapaHoy`` en zones.js). No es verde: ese nivel no se sabe."""
    days = [z for z in _days(item) if any(zone_ranks(z.get("levels") or {}))]
    until = moment((item.get("valid") or {}).get("until"))
    return bool(days) and (until is None or until >= now) and not zone_days(item, now)


def spans(ev: dict, dep: str) -> list[Span]:
    """Los tramos de un aviso en un departamento, en orden: los de sus días por zonas allí o, si no es por zonas, uno
    solo con el nivel del aviso."""
    days = ev.get("zoneDays")
    if not days:
        return [(moment(ev.get("from")), moment(ev.get("until")), ev["rank"])]
    rows = [(moment(d["from"]), moment(d["until"]), d["deps"][dep]) for d in days if dep in d["deps"]]
    return _by_start(rows)


def _by_start(rows: list[Span]) -> list[Span]:
    return sorted(rows, key=lambda s: (s[0] is not None, s[0] or 0))


def _running(span: Span, now: datetime) -> bool:
    start, end, _ = span
    return (start is None or start <= now) and (end is None or end >= now)


def level_until(ev: dict, dep: str, rank: int, now: datetime) -> tuple[bool, Optional[datetime]]:
    """(se sabe, fin) del nivel ``rank`` de un aviso en un departamento: el del tramo que corre a la hora ``now`` —o,
    si aún no empieza, el primero que viene—, seguido por los días contiguos con el mismo nivel. «Rojo hasta» es el
    fin del rojo allí, no el del aviso. ``(False, None)``: el aviso no dice cuándo termina."""
    mine = [s for s in spans(ev, dep) if s[2] == rank]
    end = _end_of(mine, now)
    return end is not None, end


def _end_of(mine: list[Span], now: datetime) -> Optional[datetime]:
    """El fin de la racha que corre (o de la primera que viene); None si alguno de sus tramos no dice cuándo termina."""
    ends = [stop for _, stop, _ in _current(mine, now)]
    return _run_on(mine, max(ends)) if ends and None not in ends else None


def level_span(ev: dict, dep: str, rank: int, now: datetime) -> tuple[Optional[datetime], Optional[datetime]]:
    """(desde, hasta) del nivel ``rank`` de un aviso en un departamento, como en ``level_until``. ``desde`` es None si ya
    corre; ``hasta``, si el aviso no dice cuándo termina."""
    here = _current([s for s in spans(ev, dep) if s[2] == rank], now)
    starts = [s[0] for s in here if s[0] and s[0] > now]
    return min(starts) if starts and len(starts) == len(here) else None, level_until(ev, dep, rank, now)[1]


def _current(mine: list[Span], now: datetime) -> list[Span]:
    """Los tramos que corren a la hora ``now`` o, si no hay, el primero que viene."""
    return [s for s in mine if _running(s, now)] or [s for s in mine if s[0] and s[0] > now][:1]


def _run_on(mine: list[Span], end: datetime) -> datetime:
    """El fin de la racha que llega a ``end``: los tramos que siguen sin un hueco la alargan."""
    for start, stop, _ in mine:
        if start and stop and start <= end + JOIN:
            end = max(end, stop)
    return end


def level_run(evs: Iterable[dict], dep: str, rank: int, now: datetime, running: bool = False) -> tuple[bool, Optional[datetime], int]:
    """(se sabe, fin, después) del nivel ``rank`` de un departamento con todos sus avisos: hasta cuándo sigue, también si
    otro aviso lo continúa, y el nivel más alto que le queda después de ese fin (0 si ninguno). «Rojo hasta el jueves»
    a secas se lee como que ahí termina, y el viernes seguía en naranja. ``running``: el nivel ya rige; si ningún tramo
    corre a esta hora (un aviso «en curso» cuya hora de fin ya pasó), no se le da el fin del que viene."""
    every = [s for e in evs for s in spans(e, dep)]
    same = _by_start([s for s in every if s[2] == rank])
    end = None if running and not _in_force(same, now) else _end_of(same, now)
    if end is None or any(_open_by(s, end) for s in same):
        return False, None, 0
    return True, end, _top_after(every, end)


def _in_force(same: list[Span], now: datetime) -> bool:
    return any(_running(s, now) for s in same)


def _top_after(every: list[Span], end: datetime) -> int:
    return max((s[2] for s in every if s[1] is None or s[1] > end), default=0)


def _open_by(span: Span, end: datetime) -> bool:
    """Un tramo sin fecha de término que ya empezó, o que empieza sin un hueco después de ``end``."""
    return span[1] is None and (span[0] is None or span[0] <= end + JOIN)


def _overlaps(span: Span, a: datetime, b: Optional[datetime]) -> bool:
    """El tramo toca el plazo (a, b]. Uno sin fin conocido no se da por vigente más adelante: solo cuenta en el plazo
    en que empieza."""
    start, end, _ = span
    if end is None:
        return start is not None and start > a and (b is None or start <= b)
    return end > a and (start is None or b is None or start <= b)


def rank_between(ev: dict, dep: str, a: datetime, b: Optional[datetime]) -> Optional[int]:
    """El nivel más alto de un aviso en un departamento dentro del plazo (a, b]; None si no rige allí en ese plazo."""
    return max((s[2] for s in spans(ev, dep) if _overlaps(s, a, b)), default=None)


def windows(evs: Iterable[dict], now: datetime, rank_now) -> Iterator[tuple[str, str, dict[str, int]]]:
    """(id, etiqueta, {departamento: nivel más alto}) de cada plazo. ``rank_now(ev, dep)``: el nivel de hoy, o None si
    el aviso no rige hoy allí (la regla del mapa, que ya usa el color del departamento)."""
    evs = list(evs)
    for wid, label, a, b in WINDOWS:
        best: dict[str, int] = {}
        for e in evs:
            for d in e["deps"]:
                r = (rank_now(e, d) if a is None else
                     rank_between(e, d, now + timedelta(hours=a), None if b is None else now + timedelta(hours=b)))
                if r is not None and r > best.get(d, -1):
                    best[d] = r
        yield wid, label, best


def _edges(item: dict) -> Iterator[datetime]:
    """Los instantes en que un aviso cambia algo: su inicio, su fin, los de cada día por zonas y, si es una detección
    o un aviso sin vigencia, cuándo deja de contar como de ahora (``boletin.phase``)."""
    parts = [item.get("valid") or {}, *_days(item)]
    yield from filter(None, (moment(x.get("from")) for x in parts))
    ends = [*(moment(x.get("until")) for x in parts), _fades(item, parts[0])]
    yield from (t + timedelta(seconds=1) for t in ends if t)


def _days(item: dict) -> list[dict]:
    """Los días por zonas de un aviso (la estación de un río trae ahí nombres de lugares, que no son días)."""
    return [z for z in (item.get("detail") or {}).get("zones") or [] if isinstance(z, dict)]


def _fades(item: dict, valid: dict) -> Optional[datetime]:
    """Cuándo deja de contar como de ahora lo que no trae su vigencia completa; None si la trae."""
    seen = moment(item.get("date"))
    complete = valid.get("from") and valid.get("until")
    return None if complete or not seen else seen + timedelta(hours=item.get("currentHours") or 24)


def transitions(items: Iterable[dict], now: datetime, hours: int) -> list[datetime]:
    """Los instantes de las próximas ``hours`` horas en que cambia el nivel de algún lugar, en orden."""
    last = now + timedelta(hours=hours)
    return sorted({t.astimezone(timezone.utc) for it in items for t in _edges(it) if now < t <= last})
