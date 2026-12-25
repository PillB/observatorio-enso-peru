"""¿Qué canales oficiales llevan un mismo aviso?

Un aviso rojo o naranja se publica y se manda por correo en cuanto lo trae una fuente oficial: esperar a la segunda
dejaría sin avisar justo a quien tiene menos tiempo (docs/TRADEOFFS.md, T18). Pero una fuente tomada por un tercero (su
canal de Telegram, su portal) puede publicar un aviso que no existe. Por eso, donde el aviso está en un solo canal, se
nombra ese canal: «leído solo en los mapas del SENAMHI».

Se cuenta el *canal* por el que llegó (el feed que lo leyó), no la institución que lo firma ni el enlace que trae: casi
todos los avisos del Perú los emite el SENAMHI, y lo que un tercero puede tomar es un canal.

**La marca es lo normal.** Se quita solo si está probado que dos canales dicen lo mismo: los mismos peligros, en ese
departamento, con ese nivel (o uno mayor) y en esas fechas. Lo que nadie previó sale entonces con una marca de más, no con
una confirmación falsa. Cada canal responde solo por su propio registro (``witnesses``): los mapas, por el fenómeno, las
fechas y los distritos que ellos traen; la tabla, por su fila; un mensaje, por su texto. Enlazar un aviso real, o citar su
número, no hace que los mapas ni la tabla digan lo que el mensaje agrega. Si el nivel sale de los mapas o de la tabla, basta
otro canal que anuncie el mismo aviso sin decir un nivel único (los boletines del COEN traen «Varios niveles»; el Telegram
del SENAMHI a menudo no dice ninguno); un nivel que solo dice el texto de un mensaje necesita otro canal con ese nivel.

Cada lugar sin probar queda en ``loose``: ``{departamento: {"rank": el nivel que se le da, "in": los canales que llevan el
aviso ahí}}``, con «» si no se leyó ningún lugar.
"""

from __future__ import annotations

import re
from datetime import datetime, timedelta, timezone
from typing import Any, Iterable, Optional

from .senamhi_avisos import region_departments
from .senamhi_idesep import PAGE as IDESEP_PAGE
from .textnorm import and_, fold

MAPS, TABLE = "los mapas del SENAMHI", "la tabla de avisos del SENAMHI"
TELEGRAM, PORTAL = "el Telegram del SENAMHI", "el portal del INDECI"
#: Cómo se nombran en una frase que ya dijo de quién es el aviso.
ITS = {"del SENAMHI": {MAPS: "sus mapas", TABLE: "su tabla de avisos", TELEGRAM: "su Telegram"}, "del INDECI": {PORTAL: "su portal"}}
#: Los que dan el nivel oficial: lo que otro canal anuncia sin nivel los respalda.
LEVEL_SOURCES = frozenset({MAPS, TABLE})
#: Feed → canal, por el comienzo de su id. Las capas del SENAMHI salen de su GeoServer o de la copia del INDECI
#: (GEOSINPAD) según cuál responda: son el mismo dato y cuentan como un canal.
CHANNELS = (("senamhi-telegram", TELEGRAM), ("senamhi-avisos", TABLE), ("senamhi-", MAPS), ("indeci-", PORTAL),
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


#: «…del caudal del río Chira, estación…» en la capa y «…del río chira – estación…» en el COEN. Un nombre corto, solo de letras: es
#: texto de afuera que se copia en una frase.
_RIVER_NAME_RE = re.compile(r"\brío ([^\W\d_]+(?:[ .'-]{1,2}(?!en\b)[^\W\d_]+){0,4}\.?)\s*(?:[,–(]|- |\ben\b|$)", re.I)


def river_name(item: dict) -> str:
    m = _RIVER_NAME_RE.search(item.get("title") or "")
    return m.group(1) if m and len(m.group(1)) <= 30 else ""


def _river(item: dict) -> Optional[tuple[str, str]]:
    """(número, río) de un aviso hidrológico: quien trae el mismo número con otro río no habla del mismo."""
    number = river_number(item)
    return (number, fold(river_name(item))) if number else None


def _rank(item: dict) -> int:
    r = (item.get("severity") or {}).get("rank")
    return r if isinstance(r, int) and r > 0 else 0


def _basis(item: dict) -> str:
    return str((item.get("severity") or {}).get("basisUrl") or "")


def _own_rank(item: dict) -> int:
    """El nivel que da el propio canal; 0 si lo tomó de los mapas o de la tabla (``basisUrl``): entonces solo lo anuncia."""
    borrowed = _basis(item) and _basis(item) in (IDESEP_PAGE, (item.get("aviso") or {}).get("url"))
    return 0 if borrowed else _rank(item)


def row_ranks(title: str, rank: int, names: dict[str, str]) -> dict[str, int]:
    """El nivel que da una fila de la tabla en cada departamento: el suyo, en los que su título nombra uno por uno. De una región
    solo anuncia el aviso (0): «costa norte y sierra» son 19 departamentos, y los mapas de ese aviso dieron rojo en cinco."""
    regional = set(region_departments(title)[0])
    words = {code: rank for code, name in names.items() if re.search(rf"\b{re.escape(name)}\b", title, re.I)}
    return {code: 0 for code, name in names.items() if name in regional} | words | {WHOLE: rank}


#: El aviso entero, donde se pide un departamento: solo si no se leyó ninguno.
WHOLE = ""


def witnesses(item: dict, ev: dict, what: set[str], cited: dict[str, Optional[dict]]) -> list[dict]:
    """Lo que esta entrada atestigua: un registro por canal, el suyo primero.

    ``ev["claims"]``: los peligros que se le leen, todos por probar; ``what``: los que dice con sus palabras, lo único que vale
    para respaldar a otra. ``ranks`` y ``ever``: el nivel que ese canal da en cada departamento, en los días que quedan y en
    cualquiera (0: lo anuncia sin nivel). ``cited``: lo que dicen los otros canales que la entrada cita, cada uno en sus propias
    palabras (``{canal: registro}``; ``None``: no se leyó)."""
    if ev["phase"] == "cancelado":
        return []
    # Su nivel es el de los lugares que nombra uno por uno; en los de una región y en los que pintan los mapas que cita, lo anuncia.
    ranks = dict.fromkeys(ev["deps"], 0) | dict.fromkeys([WHOLE, *ev["named"]], _own_rank(item))
    own = {"id": ev["id"], "channel": channel(item), "river": _river(item), "late": ev["phase"] == "reciente", "kind": item.get("kind"),
           "claims": set(ev["claims"]), "what": what, "from": ev["from"], "until": ev["until"], "ranks": ranks, "ever": ranks}
    base = {"id": None, "river": None, "late": False, "kind": "pronostico"}
    return [own] + [{**base, "channel": name, **rec} for name, rec in cited.items() if rec]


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
    floods = me["claims"] <= RIVERS and bool(w["what"] & RIVERS)
    return floods and (me["channel"] == MAPS or not w["late"] and _covers(w, me, now))


def _same(me: dict, w: dict, now: datetime) -> bool:
    """¿El registro es de este mismo aviso? ``me``: el de la propia entrada. En los ríos, por su número; en los demás, porque
    dice todos sus peligros, cubre sus fechas y es de la misma clase: «en este momento llueve en Canta» no anuncia el aviso de
    mañana. A un aviso sin asunto, que se lee como lluvias sin que él lo diga, no lo respalda nadie: puede ser de calor."""
    if w is me or not me["claims"] <= me["what"]:
        return w is me
    if w["river"] and me["river"]:
        return w["river"] == me["river"] and _same_river(me, w, now)
    return w["kind"] == me["kind"] and not w["late"] and me["claims"] <= w["what"] and _covers(w, me, now)


def _said(place: str, days: str, same: list[dict]) -> list[tuple[str, int]]:
    """[(canal, nivel que da en el lugar)] de los que llevan el aviso ahí. ``days``: ``ranks`` o ``ever``."""
    return [(w["channel"], w[days][place]) for w in same if place in w[days]]


def _carriers(said: list[tuple[str, int]], rank: int, own: str) -> tuple[list[str], bool]:
    """(canales que llevan el aviso con ese nivel en un lugar, si está probado que son dos). Si ninguno le da ese nivel ahí, los
    que lo llevan con otro o sin ninguno; si nadie, ``own``, el de la propia entrada."""
    level = {c for c, r in said if r >= rank}
    if not level:
        return sorted({c for c, _ in said} or {own}), False
    if level & LEVEL_SOURCES:
        level |= {c for c, r in said if r == 0}
    return sorted(level), len(level) >= 2


def is_whole(ev: dict, rank_in) -> bool:
    """¿El nivel de un aviso naranja o rojo no es hoy el de ningún departamento? No se leyó dónde, los mapas dicen menos que el
    texto, o su día ya pasó."""
    return ev["rank"] >= 2 and ev["rank"] not in [rank_in(ev, d) for d in ev["deps"]]


def _given(ev: dict, same: list[dict]) -> list[str]:
    """Los departamentos del aviso donde alguien dio alguna vez su nivel, contando los días que ya pasaron; todos, si nadie."""
    return [d for d in ev["deps"] if any(w["ever"].get(d, 0) >= ev["rank"] for w in same)] or ev["deps"]


def _proofs(ev: dict, same: list[dict], me: dict, rank_in) -> dict[str, tuple[int, list[str], bool]]:
    """Lo que hay que probar de un aviso, lugar por lugar: {departamento: (nivel, canales, probado)}. Son los departamentos
    naranjas o rojos y los que nombra el texto sin que los mapas los pinten. Si el nivel del aviso no es hoy el de ninguno, ese
    nivel se prueba también donde alguien lo dio (``_given``); en un lugar donde faltan los dos, queda el de hoy."""
    def at(places, level, days):
        return {d: (level(d), *_carriers(_said(d, days, same), level(d), me["channel"])) for d in places}

    proofs = at([d for d in ev["deps"] if rank_in(ev, d) >= 2], lambda d: rank_in(ev, d), "ranks")
    if is_whole(ev, rank_in):
        whole = at(_given(ev, same), lambda _: ev["rank"], "ever")
        proofs = whole | {d: p for d, p in proofs.items() if not p[2] or d not in whole or whole[d][2]}
    return proofs | at(sorted(set(ev["named"]) - set(ev["deps"])), lambda d: me["ever"].get(d, 0) or 1, "ever")


def mark(ev: dict, wits: list[dict], rank_in, names: dict[str, str], now: datetime) -> None:
    """Anota en un aviso naranja o rojo ``channels`` (quiénes lo llevan), ``loose`` (lo que no está probado), ``alone``
    ({departamento: su único canal}) y ``single``, la frase que lo dice; «» solo si dos canales llevan el aviso, con su nivel, en
    cada departamento. Cuenta también el que dice «aviso amarillo» y enlaza mapas que pintan de rojo un departamento.
    ``rank_in(ev, dep)``: su nivel en un departamento."""
    ev.update(channels=[], loose={}, alone={}, single="")
    if ev["phase"] == "cancelado" or max([ev["rank"], *(rank_in(ev, d) for d in ev["deps"])]) < 2:
        return
    me = next(w for w in wits if w["id"] == ev["id"])
    same = [w for w in wits if _same(me, w, now)]
    if ev["deps"]:
        _mark_places(ev, _proofs(ev, same, me, rank_in), names)
    else:
        _mark_whole(ev, *_carriers(_said(WHOLE, "ever", same), ev["rank"], me["channel"]))


def _mark_places(ev: dict, proofs: dict[str, tuple[int, list[str], bool]], names: dict[str, str]) -> None:
    ev["channels"] = sorted({c for _, who, _ in proofs.values() for c in who})
    ev["loose"] = {d: {"rank": rank, "in": who} for d, (rank, who, proved) in sorted(proofs.items()) if not proved}
    ev["alone"] = {d: v["in"][0] for d, v in ev["loose"].items() if len(v["in"]) == 1}
    ev["single"] = _phrase(ev["loose"], len(proofs), names)


def _mark_whole(ev: dict, who: list[str], proved: bool) -> None:
    """Dos canales con el mismo peligro, fechas y nivel no prueban nada de un lugar que no se leyó («en todo el país»)."""
    ev["channels"], ev["loose"] = who, {WHOLE: {"rank": ev["rank"], "in": who}}
    ev["single"] = _read_only_in(who) if len(who) == 1 else f"leído en {_and(who)}, pero no {'en qué lugares' if proved else 'su nivel'}"


def _phrase(loose: dict[str, dict], total: int, names: dict[str, str]) -> str:
    """La marca de un aviso según lo que lleva cada departamento; con su nombre los que no están probados, si no son todos."""
    alone = {d: v["in"] for d, v in loose.items() if len(v["in"]) == 1}
    unrated = {d: v["in"] for d, v in loose.items() if d not in alone}
    parts = [(alone, _read_only_in), (unrated, _no_level)]
    return "; ".join((_where(p, names) if len(p) < total else "") + say(c for who in p.values() for c in who) for p, say in parts if p)


def _and(who: list[str]) -> str:
    return and_(who[-1]).join(filter(None, (", ".join(who[:-1]), who[-1])))


def _where(places: Iterable[str], names: dict[str, str]) -> str:
    """«en Lima y Callao, », «en 5 departamentos, »: dónde lo lleva un solo canal, si en los demás lo llevan dos."""
    places = list(places)
    return f"en {_and([names.get(d, d) for d in places]) if len(places) < 3 else f'{len(places)} departamentos'}, "


def _read_only_in(channels: Iterable[str], each: str = "en cada lugar") -> str:
    """«leído solo en los mapas del SENAMHI»: dice dónde se leyó, y sigue siendo cierto si otra fuente no respondió. Si no es
    siempre el mismo canal, «leído en un solo canal en cada lugar» (``each``)."""
    names = sorted(set(channels))
    return f"leído solo en {names[0]}" if len(names) == 1 else f"leído en un solo canal {each}"


def only_one(phrase: str) -> bool:
    """¿La marca dice que lo lleva un solo canal? Las otras dicen que se leyó en varios, pero no todo."""
    return "leído solo en" in phrase or "en un solo canal" in phrase


def _no_level(channels: Iterable[str]) -> str:
    """Dos canales llevan el aviso en un lugar para el que ninguno dice ese nivel: la tabla y los mapas no lo nombran o le dan
    otro, o sus zonas no se pudieron leer."""
    return f"leído en {_and(sorted(set(channels)))}, pero no su nivel ahí"


# --- Los departamentos ----------------------------------------------------------------------------------------------
#
# «Lima sube a rojo: lluvias intensas y huaicos» se arma aviso por aviso, solo con los que hoy le dan ese nivel (``top``) y cada uno
# con su propia marca. Un rojo que empieza pasado mañana, o el de otro peligro, no prueba el de hoy, y ningún peligro se calla.


def _in_doubt(ev: dict, dep: str, rank_in) -> dict[str, dict]:
    """Lo que falta probar de un aviso en un departamento, ``{}`` si nada. Que falte probar un nivel mayor (el rojo de otro día)
    no pone en duda el naranja que sí se probó."""
    loose = ev["loose"].get(dep)
    return {dep: loose} if loose and loose["rank"] <= rank_in(ev, dep) else {}


def dep_proof(top: Iterable[dict], dep: str, rank_in) -> dict:
    """Lo que se sabe del nivel de un departamento: ``sure``, los peligros de los avisos probados ahí, y ``loose``, {aviso: lo que
    dice y lo que falta probar}."""
    sure, loose = [], {}
    for ev in top:
        doubt = _in_doubt(ev, dep, rank_in)
        if doubt:
            loose[ev["key"]] = {**proof(ev), "hazards": ev["whatList"], "loose": doubt}
        else:
            sure += ev["whatList"]
    return {"sure": list(dict.fromkeys(sure)), "loose": loose}


def dep_hazards(known: dict) -> list[str]:
    """Los peligros por los que el departamento está en ese nivel: todos, los probados primero."""
    return list(dict.fromkeys([*known["sure"], *(h for v in known["loose"].values() for h in v["hazards"])]))


def _unproved(known: dict) -> list[tuple[list[str], list[str]]]:
    """[(peligros que ningún aviso probado dice, canales)] de cada aviso que falta probar. Sin ninguno probado, todos."""
    rest = [([h for h in v["hazards"] if h not in known["sure"]], next(iter(v["loose"].values()))["in"]) for v in known["loose"].values()]
    return [(hazards, who) for hazards, who in rest if hazards or not known["sure"]]


def _alone_and_unrated(known: dict) -> tuple[list, list]:
    """Lo que falta probar, en dos grupos: lo que se leyó en un solo canal, y lo que traen dos sin decir su nivel. Lo primero no se
    vuelve de dos porque otro aviso traiga los mismos peligros de dos."""
    rest = _unproved(known)
    alone = [x for x in rest if len(x[1]) == 1]
    said = {h for hazards, _ in alone for h in hazards}
    return alone, [x for x in rest if len(x[1]) > 1 and (not said or set(x[0]) - said)]


def dep_phrase(known: dict) -> str:
    """La marca de un departamento. «Leído solo en…» si ningún aviso de ese nivel está probado ahí; «huaicos, leído solo en…» si
    alguno lo está y falta otro peligro; «» si no falta nada."""
    alone, unrated = _alone_and_unrated(known)
    name = _naming if known["sure"] or alone and unrated else lambda part: ""
    parts = [(alone, lambda who: _read_only_in(who, "cada aviso")), (unrated, _no_level)]
    return "; ".join(name(part) + say(c for _, who in part for c in who) for part, say in parts if part)


def _naming(part: list[tuple[list[str], list[str]]]) -> str:
    return _and(list(dict.fromkeys(h for hazards, _ in part for h in hazards))) + ", "


def dep_alone(known: dict) -> bool:
    """¿Ese nivel lo llevan solo avisos que se leyeron en un canal cada uno?"""
    return not known["sure"] and only_one(dep_phrase(known))


# --- Los cambios de ediciones pasadas -------------------------------------------------------------------------------


def proof(ev: dict) -> dict:
    """Lo que dijo el cambio de un aviso con marca, para saber después si otro canal lo dijo también (``refresh``)."""
    return {"what": ev["claims"], "from": ev["from"], "until": ev["until"], "loose": ev["loose"]} if ev["loose"] else {}


def refresh(changes: Iterable[dict], doc: dict, rank_in) -> list[dict]:
    """Los cambios de ediciones pasadas con la marca de hoy: el resumen de mañana no puede decir que un aviso se leyó solo en
    Telegram cuando la tabla ya lo trae. Se quita, o se acota, solo si hoy se sabe más de *lo mismo que se dijo*: el aviso sigue
    con esos peligros, fechas, lugares y niveles, y ningún canal se perdió. Si no, queda como se escribió."""
    events = {e["key"]: e for e in doc.get("events") or []}
    return [_with_todays_mark(c, events, rank_in) for c in changes]


def _with_todays_mark(c: dict, events: dict[str, dict], rank_in) -> dict:
    """Un ``proof`` que no se entiende (un archivo a medio escribir, un formato viejo) no puede tumbar la edición de hoy: el cambio
    queda como estaba."""
    try:
        now, phrase = (_dep_today if c.get("dep") else _aviso_today)(c, c["proof"], events, rank_in)
        return c if now == c["proof"] else _rewritten(c, now, phrase)
    except (KeyError, TypeError, AttributeError, ValueError):
        return c


def _rewritten(c: dict, now: dict, phrase: str) -> dict:
    text = c["text"].replace(f" ({c['single']})", f" ({phrase})" if phrase else "")
    rest = {k: v for k, v in c.items() if k not in ("single", "proof")}
    return rest | {"text": text} | ({"single": phrase, "proof": now} if phrase else {})


def _aviso_today(c: dict, then: dict, events: dict[str, dict], rank_in) -> tuple[dict, str]:
    ev = events.get(c["key"])
    if not ev or not _still_says(ev, c["deps"], then, rank_in) or not _only_gained(then["loose"], ev["loose"]):
        return then, c["single"]
    return {**then, "loose": ev["loose"]}, ev["single"]


def _dep_today(c: dict, then: dict, events: dict[str, dict], rank_in) -> tuple[dict, str]:
    """Cada aviso por el que subió, con lo que se sabe hoy de ese mismo aviso; el que ya no está sigue como se dijo."""
    known = {"sure": list(then["sure"]), "loose": {}}
    for key, was in then["loose"].items():
        ev = events.get(key)
        doubt = _in_doubt(ev, c["dep"], rank_in) if ev and _still_says(ev, [c["dep"]], was, rank_in) else was["loose"]
        if doubt:
            known["loose"][key] = {**was, "loose": doubt if _only_gained(was["loose"], doubt) else was["loose"]}
        else:
            known["sure"] = list(dict.fromkeys([*known["sure"], *was["hazards"]]))
    return known, dep_phrase(known)


def _only_gained(then: dict[str, dict], now: dict[str, dict]) -> bool:
    """¿Hoy falta probar lo mismo o menos, sin que ningún canal de entonces haya dejado de llevarlo?"""
    return all(d in then and set(then[d]["in"]) <= set(v["in"]) for d, v in now.items())


def _still_says(ev: dict, deps: list[str], then: dict, rank_in) -> bool:
    """¿El aviso de hoy dice todo lo que decía el cambio? Los mismos peligros y lugares, el mismo nivel en cada lugar que
    faltaba probar, y las mismas fechas o más."""
    if ev["phase"] == "cancelado":
        return False
    places = {*deps, *(d for d in then["loose"] if d)}
    levels = all((rank_in(ev, d) if d else ev["rank"]) >= v["rank"] for d, v in then["loose"].items())
    return levels and set(then["what"]) <= set(ev["claims"]) and places <= set(ev["deps"]) and _dates_hold(ev, then)


def _dates_hold(ev: dict, then: dict) -> bool:
    return ((not then["from"] or bool(ev["from"]) and ev["from"] <= then["from"])
            and (not then["until"] or bool(ev["until"]) and ev["until"] >= then["until"]))


# --- La nota --------------------------------------------------------------------------------------------------------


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
    """Como lo dice la institución («umbral rojo», «nivel 4») si es el nivel del aviso; si es uno menor, por su color. Un lugar que
    el texto nombra sin nivel (1) va sin él."""
    level = (e.get("level") or "") if rank == e["rank"] else {2: "naranja", 3: "rojo"}.get(rank, "")
    return f", {level[:1].lower()}{level[1:]}" if level else ""


def _line(e: dict, names: dict[str, str], rank_in) -> str:
    """«lluvias intensas en Piura, nivel 4, y en Lima, naranja (leído solo en su Telegram)»: cada lugar con su nivel. Si hoy no es
    el de ninguno, el del aviso va sin lugares: «en Piura, rojo» diría un nivel que la institución no da ahí."""
    if is_whole(e, rank_in):
        return f"{e['what']}{_level_word(e, e['rank'])} ({e['single']})"
    by_level = [(r, [d for d in e["alone"] if e["loose"][d]["rank"] == r]) for r in (3, 2, 1)]
    where = ", y en ".join(_some(deps, names) + _level_word(e, r) for r, deps in by_level if deps)
    return f"{e['what']} en {where} ({_read_only_in(e['alone'].values())})"
