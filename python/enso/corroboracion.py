"""¿Qué canales oficiales llevan un mismo aviso?

Un aviso rojo o naranja se publica y se manda por correo en cuanto lo trae una fuente oficial: esperar a la segunda
dejaría sin avisar justo a quien tiene menos tiempo (docs/TRADEOFFS.md, T18). Pero una fuente tomada por un tercero (su
canal de Telegram, su portal) puede publicar un aviso que no existe. Por eso, donde el aviso está en un solo canal, se
nombra ese canal: «leído solo en los mapas del SENAMHI».

Se cuenta el *canal* por el que llegó (el feed que lo leyó), no la institución que lo firma ni el enlace que trae: casi
todos los avisos del Perú los emite el SENAMHI, y lo que un tercero puede tomar es un canal. La regla, por departamento:

- dos canales que le dan ese nivel, o uno mayor, se respaldan;
- si el nivel sale de los mapas o de la tabla de avisos del SENAMHI, basta otro canal que anuncie el mismo aviso sin
  decir un nivel único (los boletines del COEN traen «Varios niveles»; el Telegram del SENAMHI a menudo no dice ninguno);
- un nivel que solo dice el texto de un mensaje necesita otro canal con ese nivel.

Cada canal responde solo por su propio registro (``witnesses``): los mapas, por el fenómeno, las fechas y los distritos que
ellos traen; la tabla, por su fila; un mensaje, por su texto. Un mensaje que enlaza un aviso real no hace que los mapas ni
la tabla digan lo que el mensaje agrega, y citar el mismo número no prueba nada. El mismo aviso es otro registro que dice
todos sus peligros y cubre sus fechas; en los ríos, el que lleva el mismo número (``_same``).
"""

from __future__ import annotations

import re
from datetime import datetime, timedelta, timezone
from typing import Any, Iterable, Optional

from .senamhi_avisos import region_departments
from .senamhi_idesep import PAGE as IDESEP_PAGE

MAPS, TABLE = "los mapas del SENAMHI", "la tabla de avisos del SENAMHI"
TELEGRAM, PORTAL = "el Telegram del SENAMHI", "el portal del INDECI"
#: Cómo se nombran en una frase que ya dijo de quién es el aviso.
ITS = {"del SENAMHI": {MAPS: "sus mapas", TABLE: "su tabla de avisos", TELEGRAM: "su Telegram"}, "del INDECI": {PORTAL: "su portal"}}
#: Los que dan el nivel oficial: lo que otro canal anuncia sin nivel los respalda.
LEVEL_SOURCES = frozenset({MAPS, TABLE})
#: Feed → canal, por el comienzo de su id. Las capas del SENAMHI salen de su GeoServer o de la copia del INDECI
#: (GEOSINPAD) según cuál responda: son el mismo dato y cuentan como un canal.
CHANNELS = (("senamhi-telegram", TELEGRAM), ("senamhi-", MAPS), ("indeci-", PORTAL),
            ("dhn-", "el sitio de la DHN"), ("igp-", "el sitio del IGP"), ("ptwc-", "los mensajes del PTWC"))
#: Cada aviso hidrológico es de una estación: dos con distinto número no son el mismo, aunque sean del mismo río.
_RIVER_NUMBER_RE = re.compile(r"aviso hidrol[óo]gico N° ?(\d+)", re.I)


def channel(item: dict) -> str:
    """El canal por el que llegó la entrada, según el feed que la leyó (nunca según un enlace que ella misma trae)."""
    feed = str(item.get("source") or "").removeprefix("news-")
    return next((name for prefix, name in CHANNELS if feed.startswith(prefix)), feed or "una fuente sin nombre")


def river_number(item: dict) -> Optional[str]:
    m = _RIVER_NUMBER_RE.search(item.get("title") or "")
    return m.group(1) if m else None


def _rank(item: dict) -> int:
    r = (item.get("severity") or {}).get("rank")
    return r if isinstance(r, int) and r > 0 else 0


def _basis(item: dict) -> str:
    return str((item.get("severity") or {}).get("basisUrl") or "")


def _own_rank(item: dict) -> int:
    """El nivel que da el propio canal; 0 si lo tomó de los mapas o de la tabla (``basisUrl``): entonces solo lo anuncia."""
    borrowed = _basis(item) and _basis(item) in (IDESEP_PAGE, (item.get("aviso") or {}).get("url"))
    return 0 if borrowed else _rank(item)


def named_departments(title: str, names: dict[str, str]) -> set[str]:
    """Los departamentos que nombra el título de un aviso en la tabla, por su nombre o por su región («costa norte»)."""
    regional = set(region_departments(title)[0])
    return {code for code, name in names.items() if name in regional or re.search(rf"\b{re.escape(name)}\b", title, re.I)}


def witnesses(item: dict, ev: dict, what: set[str], cited: dict[str, Optional[dict]]) -> list[dict]:
    """Lo que esta entrada atestigua: un registro por canal. ``what``: los peligros que dice; ``ranks``: el nivel que ese
    canal da en cada departamento (0: lo anuncia sin nivel); ``says``: el más alto que da en todo el aviso, también en los días
    que ya pasaron. ``cited``: lo que dicen los otros canales que la entrada cita, cada uno en sus propias palabras (``{canal:
    {what, from, until, ranks, says}}``; ``None``: no se leyó)."""
    if ev["phase"] == "cancelado":
        return []
    own = _own_rank(item)
    out = [{"id": ev["id"], "channel": channel(item), "river": river_number(item), "late": ev["phase"] == "reciente", "says": own,
            "what": what, "from": ev["from"], "until": ev["until"], "ranks": dict.fromkeys(ev["deps"], own)}]
    return out + [{"id": None, "channel": name, "river": None, "late": False, **rec} for name, rec in cited.items() if rec]


#: Cuánto antes puede terminar el otro registro, y cuánto después puede empezar: la capa de lluvias va de mediodía a mediodía
#: y el aviso, por días enteros.
_ENDS_WITHIN, _STARTS_WITHIN = timedelta(days=1), timedelta(hours=12)
#: Los peligros de un aviso hidrológico, que el SENAMHI y el COEN nombran distinto en el mismo aviso.
RIVERS = frozenset({"caudal de ríos", "inundaciones"})
#: Lo que no dice hasta cuándo («situación actual del caudal») vale por unos días, no por las tres semanas que diga otro.
_OPEN = timedelta(days=3)
_FIRST, _LAST = datetime.min.replace(tzinfo=timezone.utc), datetime.max.replace(tzinfo=timezone.utc)


def _at(when: Optional[str], default: datetime) -> datetime:
    return datetime.fromisoformat(when) if when else default


def _covers(w: dict, me: dict, now: datetime) -> bool:
    """¿Las fechas del registro cubren lo que queda del aviso? Un aviso que empieza pasado mañana no respalda un rojo de hoy,
    y uno que termina mañana no respalda tres semanas."""
    first, last = _at(me["from"], _FIRST), _at(me["until"], _LAST)
    start, end = _at(w["from"], _FIRST), _at(w["until"], now + _OPEN if me["until"] else _LAST)
    return start <= max(first, now) + _STARTS_WITHIN and start <= last and first <= end and last - _ENDS_WITHIN <= end


def _same_river(me: dict, w: dict, now: datetime) -> bool:
    """Con el mismo número, los dos tienen que hablar de una crecida. De lo que dicen los mapas no se miran las fechas: el COEN
    repite el aviso un día y la capa lo mantiene tres."""
    floods = me["what"] <= RIVERS and bool(w["what"] & RIVERS)
    return floods and (me["channel"] == MAPS or not w["late"] and _covers(w, me, now))


def _same(me: dict, w: dict, now: datetime) -> bool:
    """¿El registro es de este mismo aviso? ``me``: el de la propia entrada. En los ríos, por su número; en los demás, porque
    dice todos sus peligros y cubre sus fechas."""
    if w is me:
        return True
    if w["river"] and me["river"]:
        return w["river"] == me["river"] and _same_river(me, w, now)
    return not w["late"] and me["what"] <= w["what"] and _covers(w, me, now)


#: El aviso entero, donde se pide un departamento.
WHOLE = None


def _carriers(place: Optional[str], rank: int, same: list[dict], own: str) -> tuple[list[str], bool]:
    """(canales que llevan el aviso con ese nivel en el lugar, si está probado que son dos). Si ninguno le da ese nivel ahí (la
    tabla no nombra el departamento que un mensaje le suma), los que lo anuncian; si ninguno, ``own``, el de la propia entrada."""
    said = [(w["channel"], w["says"] if place is WHOLE else w["ranks"].get(place, -1)) for w in same]
    level = _channels(said, lambda r: r >= rank)
    who = level if level and not level & LEVEL_SOURCES else level | _channels(said, lambda r: r == 0)
    return sorted(who or {own}), bool(level) and len(who) >= 2


def _channels(said: list[tuple[str, int]], keep) -> set[str]:
    return {c for c, r in said if keep(r)}


def mark(ev: dict, wits: list[dict], rank_in, names: dict[str, str], now: datetime) -> None:
    """Anota en un aviso naranja o rojo ``channels`` (quiénes lo llevan), ``alone`` ({departamento: su único canal}), ``unrated``
    ({departamento: los que lo anuncian}, donde ninguno dice ese nivel) y ``single``, la frase que lo dice. ``single`` es «»
    solo si dos canales llevan el aviso, con su nivel, en cada departamento: lo que no está probado se dice. ``rank_in(ev,
    dep)``: su nivel en un departamento."""
    ev.update(channels=[], alone={}, unrated={}, single="")
    if ev["phase"] == "cancelado" or ev["rank"] < 2:
        return
    me = next(w for w in wits if w["id"] == ev["id"])
    same = [w for w in wits if _same(me, w, now)]
    high = {d: _carriers(d, rank_in(ev, d), same, me["channel"]) for d in ev["deps"] if rank_in(ev, d) >= 2}
    _mark_places(ev, high, names)
    if is_whole(ev, rank_in):
        _mark_whole(ev, *_carriers(WHOLE, ev["rank"], same, me["channel"]))


def is_whole(ev: dict, rank_in) -> bool:
    """¿El nivel del aviso no es hoy el de ningún departamento? No se leyó dónde, los mapas dicen menos que el texto, o su día
    ya pasó. Entonces hay que probar también el del aviso entero."""
    return ev["rank"] not in [rank_in(ev, d) for d in ev["deps"]]


def _mark_whole(ev: dict, who: list[str], backed: bool) -> None:
    if not backed or not ev["deps"]:
        ev["channels"], ev["single"] = who, _whole_phrase(who, backed)
    else:
        ev["channels"] = sorted({*ev["channels"], *who})


def _whole_phrase(who: list[str], backed: bool) -> str:
    """Dos canales con el mismo peligro, fechas y nivel no prueban nada de un lugar que no se leyó («en todo el país»)."""
    if len(who) == 1:
        return _read_only_in(who)
    return f"leído en {_and(who)}, pero no {'en qué lugares' if backed else 'su nivel'}"


def _mark_places(ev: dict, high: dict[str, tuple[list[str], bool]], names: dict[str, str]) -> None:
    """La marca de un aviso según lo que lleva cada departamento donde es naranja o rojo (``high``: ``_carriers``)."""
    ev["channels"] = sorted(set().union(*(who for who, _ in high.values())))
    loose = {d: who for d, (who, backed) in sorted(high.items()) if not backed}
    ev["alone"] = {d: who[0] for d, who in loose.items() if len(who) == 1}
    ev["unrated"] = {d: _and(who) for d, who in loose.items() if d not in ev["alone"]}
    parts = [_part(p, phrase, len(high), names) for p, phrase in ((ev["alone"], _read_only_in), (ev["unrated"], _no_level))]
    ev["single"] = "; ".join(filter(None, parts))


def _part(part: dict[str, str], phrase, total: int, names: dict[str, str]) -> str:
    """La frase de esos departamentos, con su nombre si no son todos los naranjas y rojos; «» si no hay."""
    return (_where(part, names) if len(part) < total else "") + phrase(part.values()) if part else ""


def _and(who: list[str]) -> str:
    return " y ".join(filter(None, (", ".join(who[:-1]), who[-1])))


def _where(part: dict[str, str], names: dict[str, str]) -> str:
    """«en Lima y Callao, », «en 5 departamentos, »: dónde lo lleva un solo canal, si en los demás lo llevan dos."""
    return f"en {_and([names.get(d, d) for d in part]) if len(part) < 3 else f'{len(part)} departamentos'}, "


def _read_only_in(channels: Iterable[str]) -> str:
    """«leído solo en los mapas del SENAMHI»: dice dónde se leyó, y sigue siendo cierto si otra fuente no respondió."""
    names = sorted(set(channels))
    return f"leído solo en {names[0]}" if len(names) == 1 else ONE_EACH


ONE_EACH = "leído en un solo canal en cada lugar"


def only_one(phrase: str) -> bool:
    """¿La marca dice que lo lleva un solo canal? Las otras dicen que se leyó en varios, pero no todo."""
    return "leído solo en" in phrase or ONE_EACH in phrase


def _no_level(who: Iterable[str]) -> str:
    """Dos canales citan el aviso en un lugar para el que no se leyó ese nivel: la tabla y los mapas no lo nombran, o sus zonas
    no se pudieron leer."""
    names = sorted(set(who))
    return f"leído en {names[0] if len(names) == 1 else 'varios canales'}, pero no su nivel ahí"


def _gives(ev: dict, dep: str, rank: int, rank_in) -> bool:
    return ev["phase"] != "cancelado" and dep in ev["deps"] and rank_in(ev, dep) >= rank


def dep_phrase(events: Iterable[dict], dep: str, rank: int, rank_in) -> str:
    """El único canal de lo que lleva un departamento a ese nivel; «» si alguno de sus avisos está respaldado allí."""
    up = [e for e in events if _gives(e, dep, rank, rank_in)]
    if not up or any(dep not in {**e["alone"], **e["unrated"]} for e in up):
        return ""
    alone = [e["alone"][dep] for e in up if dep in e["alone"]]
    return _read_only_in(alone) if alone else _no_level(e["unrated"][dep] for e in up)


def refresh(changes: Iterable[dict], doc: dict, rank_in) -> list[dict]:
    """Los cambios de ediciones pasadas con la marca de hoy: el resumen de mañana no puede decir que un aviso se leyó solo
    en Telegram cuando la tabla ya lo trae. La marca se quita si otro canal lo respalda en todos sus departamentos y se
    acota si lo respalda en algunos. Lo que sigue solo, bajó de nivel o ya no está, queda como se escribió."""
    events = {e["key"]: e for e in doc.get("events") or []}
    return [_marked_today(c, events, rank_in) for c in changes]


def _marked_today(c: dict, events: dict[str, dict], rank_in) -> dict:
    was = c.get("single")
    if not isinstance(was, str) or not was:
        return c
    now = _mark_today(c, events, rank_in)
    if now == was:
        return c
    text = c["text"].replace(f" ({was})", f" ({now})" if now else "")
    return {k: v for k, v in c.items() if k != "single"} | {"text": text} | ({"single": now} if now else {})


def _mark_today(c: dict, events: dict[str, dict], rank_in) -> str:
    dep, rank = c.get("dep"), c.get("rank", 0)
    if c.get("key"):
        ev = events.get(c["key"])
        return c["single"] if ev is None or _nothing_new(ev, rank) else ev["single"]
    there = [e for e in events.values() if _gives(e, dep, rank, rank_in)]
    return dep_phrase(there, dep, rank, rank_in) if there else c["single"]


def _nothing_new(ev: dict, rank: int) -> bool:
    """El aviso ya no tiene el nivel del cambio (bajó, se canceló: nadie lo respaldó), o sigue en el mismo único canal."""
    return ev["phase"] == "cancelado" or ev["rank"] < rank or ev["single"] == _read_only_in(ev["channels"])


NOTE_TEXT = ("«Leído solo en…» quiere decir que este observatorio todavía no encontró este aviso, con este nivel, en otro canal oficial; "
             "no que sea falso. Haga ya lo que se pide para su nivel. Si está junto a un río o a una quebrada, aléjese: no espere "
             "otra confirmación.")


def note(events: Iterable[dict], names: dict[str, str], rank_in, unread: Iterable[str] = (), limit: int = 3) -> Optional[dict[str, Any]]:
    """Los avisos naranjas o rojos activos que en algún departamento lleva un solo canal, dónde y cuál, y qué quiere decir;
    ``None`` si no hay. ``unread``: los canales que no se pudieron leer en esta edición."""
    events = list(events)
    alone = [e for e in events if only_one(e["single"])]
    if not alone:
        return None
    others = [e for e in events if e not in alone and e["phase"] != "cancelado"]
    return {"title": "Leído en un solo canal oficial", "items": [_line(e, names, rank_in) for e in alone[:limit]],
            "more": max(0, len(alone) - limit), "text": NOTE_TEXT + _not_placed(others, alone) + _not_read(list(unread))}


def _not_placed(others: list[dict], alone: list[dict]) -> str:
    """El boletín que anuncia el mismo peligro sin que se haya leído dónde: no respalda ningún lugar, pero tampoco falta."""
    hazards = {h for e in alone for h in e["whatList"]}
    titles = [e["title"] for e in others if not e["deps"] and e["kind"] == "pronostico" and hazards & set(e["whatList"])]
    return f" También hay «{titles[0]}», pero no se pudo leer en qué lugares." if titles else ""


def _not_read(unread: list[str]) -> str:
    return f" En esta edición no se pudo leer: {', '.join(unread[:3])}{' y otras' if len(unread) > 3 else ''}." if unread else ""


def _some(deps: list[str], names: dict[str, str]) -> str:
    return ", ".join(names.get(d, d) for d in deps[:3]) + (f" y {len(deps) - 3} más" if len(deps) > 3 else "")


def _level_word(e: dict, rank: int) -> str:
    """Como lo dice la institución («umbral rojo», «nivel 4») si es el nivel del aviso; si es uno menor, por su color."""
    level = (e.get("level") or "") if rank == e["rank"] else {2: "naranja", 3: "rojo"}[rank]
    return f", {level[:1].lower()}{level[1:]}" if level else ""


def _line(e: dict, names: dict[str, str], rank_in) -> str:
    """«lluvias intensas en Piura, nivel 4, y en Lima, naranja (leído solo en su Telegram)»: cada lugar con su nivel."""
    if is_whole(e, rank_in):
        return f"{e['what']}{' en ' if e['deps'] else ''}{_some(e['deps'], names)}{_level_word(e, e['rank'])} ({e['single']})"
    by_level = [(r, [d for d in e["alone"] if rank_in(e, d) == r]) for r in (3, 2)]
    where = ", y en ".join(_some(deps, names) + _level_word(e, r) for r, deps in by_level if deps)
    return f"{e['what']} en {where} ({_read_only_in(e['alone'].values())})"
