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


def witnesses(item: dict, ev: dict, deps: Iterable[str], cited: dict[str, Optional[dict]]) -> list[dict]:
    """Lo que esta entrada atestigua: un registro por canal, con el nivel que ese canal da en cada departamento (0: lo
    anuncia sin nivel). ``deps``: los departamentos de la entrada. ``cited``: lo que dicen los otros canales que
    la entrada cita, cada uno en sus propias palabras (``{canal: {what, from, until, ranks, says}}``; ``None``: no se leyó). ``says``:
    el nivel más alto que ese canal da en todo el aviso, también en los días que ya pasaron."""
    if ev["phase"] == "cancelado":
        return []
    own = _own_rank(item)
    out = [{"id": ev["id"], "channel": channel(item), "river": river_number(item), "late": ev["phase"] == "reciente", "says": own,
            "what": set(ev["whatList"]), "from": ev["from"], "until": ev["until"], "ranks": dict.fromkeys(deps, own)}]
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


def _covers(w: dict, ev: dict, now: datetime) -> bool:
    """¿Las fechas del registro cubren lo que queda del aviso? Un aviso que empieza pasado mañana no respalda un rojo de hoy,
    y uno que termina mañana no respalda tres semanas."""
    first, last = _at(ev["from"], _FIRST), _at(ev["until"], _LAST)
    start, end = _at(w["from"], _FIRST), _at(w["until"], now + _OPEN if ev["until"] else _LAST)
    return start <= max(first, now) + _STARTS_WITHIN and start <= last and first <= end and last - _ENDS_WITHIN <= end


def _same_river(ev: dict, me: dict, w: dict, now: datetime) -> bool:
    """Con el mismo número, los dos tienen que hablar de una crecida. De lo que dicen los mapas no se miran las fechas: el COEN
    repite el aviso un día y la capa lo mantiene tres."""
    floods = set(ev["whatList"]) <= RIVERS and bool(w["what"] & RIVERS)
    return floods and (me["channel"] == MAPS or not w["late"] and _covers(w, ev, now))


def _same(ev: dict, me: dict, w: dict, now: datetime) -> bool:
    """¿El registro es de este mismo aviso? ``me``: el de la propia entrada. En los ríos, por su número; en los demás, porque
    dice todos sus peligros y cubre sus fechas."""
    if w is me:
        return True
    if w["river"] and me["river"]:
        return w["river"] == me["river"] and _same_river(ev, me, w, now)
    return not w["late"] and set(ev["whatList"]) <= w["what"] and _covers(w, ev, now)


def _carriers(dep: str, rank: int, same: list[dict]) -> tuple[set[str], bool]:
    """(canales que llevan el aviso en el departamento, si se respaldan). Si ninguno le da ese nivel allí (la tabla no
    nombra el departamento que un mensaje le suma), los que lo anuncian, sin respaldo."""
    here = [w for w in same if dep in w["ranks"]]
    level = {w["channel"] for w in here if w["ranks"][dep] >= rank}
    announce = level | {w["channel"] for w in here if w["ranks"][dep] == 0}
    who = announce if level & LEVEL_SOURCES or not level else level
    return who, bool(level) and len(who) >= 2


def mark(ev: dict, wits: list[dict], rank_in, names: dict[str, str], now: datetime) -> None:
    """Anota en un aviso naranja o rojo ``channels`` (quiénes lo llevan), ``alone`` ({departamento: su único canal}, donde
    ningún otro lo respalda), ``unrated`` ({departamento: los que lo anuncian}, donde ninguno dice ese nivel) y ``single``
    (la frase que lo dice; «» si está respaldado en todos). ``rank_in(ev, dep)``: su nivel en un departamento."""
    ev.update(channels=[], alone={}, unrated={}, single="")
    if ev["phase"] == "cancelado" or ev["rank"] < 2:
        return
    same = _same_aviso(ev, wits, now)
    ranks = {d: rank_in(ev, d) for d in ev["deps"]}
    say = _say(same, ev["rank"])
    if _only_a_text(say) and ev["rank"] not in ranks.values():
        _mark_whole(ev, say)
    else:
        _mark_places(ev, {d: _carriers(d, r, same) for d, r in ranks.items() if r >= 2}, names)


def _same_aviso(ev: dict, wits: list[dict], now: datetime) -> list[dict]:
    me = next(w for w in wits if w["id"] == ev["id"])
    return [w for w in wits if _same(ev, me, w, now)]


def _say(same: list[dict], rank: int) -> set[str]:
    """Los canales que dan ese nivel al aviso, en algún lugar y algún día."""
    return {w["channel"] for w in same if w["says"] >= rank}


def _only_a_text(say: set[str]) -> bool:
    """¿El nivel del aviso lo dicen solo textos? Si ningún lugar lo tiene hoy, los mapas dicen menos y la marca es del aviso
    entero. Si lo dieron los mapas o la tabla, su día ya pasó, y cada lugar se marca por lo que le queda."""
    return bool(say) and not say & LEVEL_SOURCES


def _mark_whole(ev: dict, say: set[str]) -> None:
    ev["channels"] = sorted(say)
    ev["single"] = _read_only_in(say) if len(say) == 1 else ""


def _loose(high: dict[str, tuple[set[str], bool]]) -> tuple[dict[str, str], dict[str, str]]:
    """(departamentos con un solo canal, departamentos que varios anuncian sin que ninguno diga ese nivel)."""
    loose = {d: sorted(who) for d, (who, backed) in sorted(high.items()) if not backed}
    return ({d: who[0] for d, who in loose.items() if len(who) == 1},
            {d: " y ".join(who) for d, who in loose.items() if len(who) > 1})


def _mark_places(ev: dict, high: dict[str, tuple[set[str], bool]], names: dict[str, str]) -> None:
    """La marca de un aviso según lo que lleva cada departamento donde es naranja o rojo (``high``: ``_carriers``)."""
    ev["channels"] = sorted(set().union(*(who for who, _ in high.values())))
    ev["alone"], ev["unrated"] = _loose(high)
    part = ev["alone"] or ev["unrated"]
    if part:
        phrase = (_read_only_in if ev["alone"] else _no_level)(part.values())
        ev["single"] = _where(part, names) * (len(part) < len(high)) + phrase


def _where(part: dict[str, str], names: dict[str, str]) -> str:
    """«en Lima y Callao, », «en 5 departamentos, »: dónde lo lleva un solo canal, si en los demás lo llevan dos."""
    return f"en {' y '.join(names.get(d, d) for d in part) if len(part) < 3 else f'{len(part)} departamentos'}, "


def _read_only_in(channels: Iterable[str]) -> str:
    """«leído solo en los mapas del SENAMHI»: dice dónde se leyó, y sigue siendo cierto si otra fuente no respondió."""
    names = sorted(set(channels))
    return f"leído solo en {names[0]}" if len(names) == 1 else "leído en un solo canal en cada lugar"


def _no_level(who: Iterable[str]) -> str:
    """Dos canales citan el aviso en un lugar que ni la tabla ni los mapas nombran: lo anuncian, pero nadie dice ese nivel."""
    names = sorted(set(who))
    return (f"leído en {names[0]}, " if len(names) == 1 else "") + "sin ese nivel en los mapas ni en la tabla"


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
    acota si lo respalda en algunos. Lo que sigue solo, o ya no está, queda como se escribió."""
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
    if c.get("key"):
        ev = events.get(c["key"])
        return c["single"] if ev is None or _alone_everywhere(ev) else ev["single"]
    dep, rank = c.get("dep"), c.get("rank", 0)
    there = [e for e in events.values() if _gives(e, dep, rank, rank_in)]
    return c["single"] if not there or dep_phrase(there, dep, rank, rank_in) else ""


def _alone_everywhere(ev: dict) -> bool:
    return ev["single"] == _read_only_in(ev["alone"].values() or ev["channels"])


NOTE_TEXT = ("«Leído solo en…» quiere decir que este observatorio todavía no encontró este aviso, con este nivel, en otro canal oficial; "
             "no que sea falso. Haga ya lo que se pide para su nivel. Si está junto a un río o a una quebrada, aléjese: no espere "
             "otra confirmación.")


def note(events: Iterable[dict], names: dict[str, str], rank_in, unread: Iterable[str] = (), limit: int = 3) -> Optional[dict[str, Any]]:
    """Los avisos naranjas o rojos activos que en algún departamento lleva un solo canal, dónde y cuál, y qué quiere decir;
    ``None`` si no hay. ``unread``: los canales que no se pudieron leer en esta edición."""
    events = list(events)
    alone = [e for e in events if e["single"] and (e["alone"] or not e["unrated"])]
    if not alone:
        return None
    return {"title": "Leído en un solo canal oficial", "items": [_line(e, names, rank_in) for e in alone[:limit]],
            "more": max(0, len(alone) - limit), "text": NOTE_TEXT + _not_placed(events, alone) + _not_read(list(unread))}


def _not_placed(events: list[dict], alone: list[dict]) -> str:
    """El boletín que anuncia el mismo peligro sin que se haya leído dónde: no respalda ningún lugar, pero tampoco falta."""
    hazards = {h for e in alone for h in e["whatList"]}
    titles = [e["title"] for e in events if not e["deps"] and e["kind"] == "pronostico" and hazards & set(e["whatList"])]
    return f" También hay «{titles[0]}», pero no se pudo leer en qué lugares." if titles else ""


def _not_read(unread: list[str]) -> str:
    return f" En esta edición no se pudo leer: {', '.join(unread[:3])}{' y otras' if len(unread) > 3 else ''}." if unread else ""


def _line(e: dict, names: dict[str, str], rank_in) -> str:
    deps = list(e["alone"]) or e["deps"]
    where = ", ".join(names.get(d, d) for d in deps[:3]) + (f" y {len(deps) - 3} más" if len(deps) > 3 else "")
    # En esos departamentos el aviso puede tener menos nivel que en los demás.
    top = max((rank_in(e, d) for d in e["alone"]), default=e["rank"])
    level = e.get("level") if top == e["rank"] else {2: "naranja", 3: "rojo"}[top]
    said = f", {level[:1].lower()}{level[1:]}" if level else ""
    return f"{e['what']}{' en ' + where if where else ''}{said} ({_read_only_in(e['alone'].values() or e['channels'])})"
