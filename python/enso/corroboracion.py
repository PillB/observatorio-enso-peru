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

El mismo aviso: el del río con el mismo número; en los demás, otro con todos sus peligros y que cubre sus fechas.
"""

from __future__ import annotations

import re
from datetime import datetime, timedelta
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


def _has_map_zones(item: dict) -> bool:
    """¿Los mapas del SENAMHI dijeron en qué distritos rige? Las zonas sin ``map`` son las que un boletín del COEN toma
    prestadas de la capa (``short_term``): no son otra lectura."""
    return any(z.get("map") for z in (item.get("detail") or {}).get("zones") or [])


def named_departments(title: str, names: dict[str, str]) -> set[str]:
    """Los departamentos que nombra el título de un aviso en la tabla, por su nombre o por su región («costa norte»)."""
    regional = set(region_departments(title)[0])
    return {code for code, name in names.items() if name in regional or re.search(rf"\b{re.escape(name)}\b", title, re.I)}


def witnesses(item: dict, ev: dict, ranks: dict[str, int], row: Optional[dict] = None) -> list[dict]:
    """Lo que esta entrada atestigua: un registro por canal, con el nivel que ese canal le da en cada departamento (0: lo
    anuncia sin nivel). ``ranks``: el nivel del aviso en cada departamento. ``row``: lo que dice la fila de la tabla de
    avisos que la entrada cita (``what``, ``from``, ``until``, ``deps``).

    Cada canal cuenta solo por lo que dice él: un mensaje puede enlazar un aviso real de otro lugar, otras fechas u otro
    peligro, y ni la tabla ni los mapas responden por lo que el mensaje agrega."""
    if ev["phase"] == "cancelado":
        return []
    own = {"key": ev["key"], "river": river_number(item), "late": ev["phase"] == "reciente", "what": set(ev["whatList"]),
           "from": ev["from"], "until": ev["until"]}
    out = [{**own, "channel": channel(item), "ranks": {d: min(r, _own_rank(item)) for d, r in ranks.items()}}]
    if _has_map_zones(item) and ev.get("depRanks"):
        out.append({**own, "channel": MAPS, "ranks": dict(ranks)})
    if row:
        out.append({**own, "key": None, **{k: row[k] for k in ("what", "from", "until")}, "channel": TABLE,
                    "ranks": {d: _rank(item) for d in row["deps"]}})
    return out


#: Cuánto antes puede terminar el otro aviso: la capa de lluvias va de mediodía a mediodía y el aviso, por días enteros.
_ENDS_WITHIN = timedelta(days=1)


def _covers(w: dict, ev: dict) -> bool:
    """¿Las fechas del registro cubren las del aviso? Se cruzan, y no termina más de un día antes (sin fecha, abiertas)."""
    if (w["from"] or "") > (ev["until"] or "9") or (ev["from"] or "") > (w["until"] or "9"):
        return False
    if not w["until"] or not ev["until"]:
        return not w["until"]
    return datetime.fromisoformat(ev["until"]) <= datetime.fromisoformat(w["until"]) + _ENDS_WITHIN


def _same(ev: dict, river: Optional[str], w: dict) -> bool:
    """¿El registro es de este mismo aviso? El del río, por su número; los demás, si tienen todos sus peligros y cubren sus
    fechas: un mensaje que a un aviso real le suma huaicos, o tres semanas, dice algo que nadie más dice."""
    if ev["key"] == w["key"]:
        return True
    if w["late"] or (river and w["river"]):
        return river is not None and river == w["river"]
    return set(ev["whatList"]) <= w["what"] and _covers(w, ev)


def _of_this_warning(ev: dict, wits: list[dict]) -> list[dict]:
    river = next((w["river"] for w in wits if w["key"] == ev["key"]), None)
    return [w for w in wits if _same(ev, river, w)]


def _carriers(dep: str, rank: int, same: list[dict]) -> tuple[set[str], bool]:
    """(canales que llevan el aviso en el departamento, si se respaldan). Si ninguno le da ese nivel allí (la tabla no
    nombra el departamento que un mensaje le suma), los que lo anuncian, sin respaldo."""
    here = [w for w in same if dep in w["ranks"]]
    level = {w["channel"] for w in here if w["ranks"][dep] >= rank}
    announce = level | {w["channel"] for w in here if w["ranks"][dep] == 0}
    who = announce if level & LEVEL_SOURCES or not level else level
    return who, bool(level) and len(who) >= 2


def mark(ev: dict, wits: list[dict], rank_in, names: dict[str, str]) -> None:
    """Anota en un aviso naranja o rojo ``channels`` (quiénes lo llevan), ``alone`` ({departamento: su único canal}, donde
    ningún otro lo respalda) y ``single`` (la frase que lo dice; «» si está respaldado en todos). ``rank_in(ev, dep)``: su
    nivel en un departamento."""
    ev.update(channels=[], alone={}, single="")
    if ev["phase"] == "cancelado" or ev["rank"] < 2:
        return
    same = _of_this_warning(ev, wits)
    ranks = {d: rank_in(ev, d) for d in ev["deps"]}
    if ev["rank"] in ranks.values():
        _mark_places(ev, {d: _carriers(d, r, same) for d, r in ranks.items() if r >= 2}, names)
    else:  # el texto dice rojo y sus mapas, menos: el rojo es solo del texto
        ev["channels"] = sorted({w["channel"] for w in same if w["key"] == ev["key"]} - {MAPS})
        ev["single"] = _read_only_in(ev["channels"])


def _mark_places(ev: dict, high: dict[str, tuple[set[str], bool]], names: dict[str, str]) -> None:
    """La marca de un aviso según lo que lleva cada departamento donde es naranja o rojo (``high``: ``_carriers``)."""
    ev["channels"] = sorted(set().union(*(who for who, _ in high.values())))
    ev["alone"] = {d: " y ".join(sorted(who)) for d, (who, backed) in sorted(high.items()) if not backed}
    if ev["alone"]:
        ev["single"] = _where(ev["alone"], names) * (len(ev["alone"]) < len(high)) + _read_only_in(ev["alone"].values())


def _where(alone: dict[str, str], names: dict[str, str]) -> str:
    """«en Lima y Callao, », «en 5 departamentos, »: dónde lo lleva un solo canal, si en los demás lo llevan dos."""
    return f"en {' y '.join(names.get(d, d) for d in alone) if len(alone) < 3 else f'{len(alone)} departamentos'}, "


def _read_only_in(channels: Iterable[str]) -> str:
    """«leído solo en los mapas del SENAMHI»: dice dónde se leyó, y sigue siendo cierto si otra fuente no respondió."""
    names = sorted(set(channels))
    return f"leído solo en {names[0]}" if len(names) == 1 else "leído en un solo canal en cada lugar"


def dep_phrase(events: Iterable[dict], dep: str, rank: int, rank_in) -> str:
    """El único canal de lo que lleva un departamento a ese nivel; «» si alguno de sus avisos está respaldado allí."""
    up = [e for e in events if e["phase"] != "cancelado" and dep in e["deps"] and rank_in(e, dep) >= rank]
    if not up or any(dep not in e["alone"] for e in up):
        return ""
    return _read_only_in(e["alone"][dep] for e in up)


def refresh(changes: Iterable[dict], doc: dict, rank_in) -> list[dict]:
    """Los cambios de ediciones pasadas sin la marca de lo que ya se respaldó: el resumen de mañana no puede decir que un
    aviso se leyó solo en Telegram cuando la tabla ya lo trae. Lo que sigue solo, o ya no está, queda como se escribió."""
    events = {e["key"]: e for e in doc.get("events") or []}
    return [_backed_now(c, events, rank_in) for c in changes]


def _backed_now(c: dict, events: dict[str, dict], rank_in) -> dict:
    single = c.get("single")
    if not isinstance(single, str) or not single or _still_alone(c, events, rank_in):
        return c
    text = c["text"].replace(f" ({single})", "")
    return {k: v for k, v in c.items() if k != "single"} | {"text": text}


def _still_alone(c: dict, events: dict[str, dict], rank_in) -> bool:
    """¿Lo que dijo el cambio sigue en un solo canal, o ya no está para saberlo?"""
    if c.get("key"):
        ev = events.get(c["key"])
        return ev is None or bool(ev["single"])
    dep, rank = c.get("dep"), c.get("rank", 0)
    there = [e for e in events.values() if dep in e["deps"] and rank_in(e, dep) >= rank]
    return not there or bool(dep_phrase(there, dep, rank, rank_in))


NOTE_TEXT = ("«Leído solo en…» quiere decir que este observatorio todavía no encontró el mismo aviso en otro canal oficial; no "
             "que sea falso. Haga ya lo que se pide para su nivel. Si está junto a un río o a una quebrada, aléjese: no espere "
             "otra confirmación.")


def note(events: Iterable[dict], names: dict[str, str], failed: Iterable[str] = (), limit: int = 3) -> Optional[dict[str, Any]]:
    """Los avisos naranjas o rojos activos que en algún departamento lleva un solo canal, dónde y cuál, y qué quiere decir;
    ``None`` si no hay. ``failed``: las fuentes que no se pudieron leer en esta edición."""
    alone = [e for e in events if e["single"]]
    if not alone:
        return None
    unread = list(failed)
    text = NOTE_TEXT + (f" En esta edición no se pudo leer: {', '.join(unread[:3])}{' y otras' if len(unread) > 3 else ''}." if unread else "")
    return {"title": "Leído en un solo canal oficial", "items": [_line(e, names) for e in alone[:limit]],
            "more": max(0, len(alone) - limit), "text": text}


def _line(e: dict, names: dict[str, str]) -> str:
    deps = list(e["alone"]) or e["deps"]
    where = ", ".join(names.get(d, d) for d in deps[:3]) + (f" y {len(deps) - 3} más" if len(deps) > 3 else "")
    level = f", {e['level'][:1].lower()}{e['level'][1:]}" if e.get("level") else ""
    return f"{e['what']}{' en ' + where if where else ''}{level} ({_read_only_in(e['alone'].values() or e['channels'])})"
