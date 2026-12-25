"""¿Cuántos canales oficiales distintos llevan un mismo aviso?

Un aviso rojo o naranja se publica y se manda por correo en cuanto lo trae una fuente oficial: esperar a la segunda
dejaría sin avisar justo a quien tiene menos tiempo (docs/TRADEOFFS.md, T18). Pero una fuente tomada por un tercero (su
canal de Telegram, su portal) puede publicar un aviso que no existe, así que el aviso dice cuándo es «una sola fuente».

Se cuenta el *canal* por el que llegó (el feed que lo leyó), no la institución que lo firma ni el enlace que trae: casi
todos los avisos del Perú los emite el SENAMHI, y lo que un tercero puede tomar es un canal. Un canal respalda un aviso en
un departamento si lleva el mismo peligro, con un nivel igual o mayor allí, en fechas que se cruzan. Un aviso está
respaldado si lo está en todos los departamentos donde alcanza su nivel.
"""

from __future__ import annotations

from typing import Any, Iterable, Optional

from .senamhi_idesep import PAGE as IDESEP_PAGE

SINGLE = "una sola fuente"
MAPS, TABLE = "los mapas del SENAMHI", "la tabla de avisos del SENAMHI"
#: Feed → canal, por el comienzo de su id. Las capas del SENAMHI salen de su GeoServer o de la copia del INDECI
#: (GEOSINPAD) según cuál responda: son el mismo dato y cuentan como un canal.
CHANNELS = (("senamhi-telegram", "el canal de Telegram del SENAMHI"), ("senamhi-", MAPS),
            ("indeci-", "el portal del INDECI"), ("dhn-", "la DHN"), ("igp-", "el IGP"), ("ptwc-", "el PTWC"))


def channel(item: dict) -> str:
    """El canal por el que llegó la entrada, según el feed que la leyó (nunca según un enlace que ella misma trae)."""
    feed = str(item.get("source") or "").removeprefix("news-")
    return next((name for prefix, name in CHANNELS if feed.startswith(prefix)), feed or "una fuente sin nombre")


def _rank(item: dict) -> int:
    r = (item.get("severity") or {}).get("rank")
    return r if isinstance(r, int) and r > 0 else 0


def _map_rank(item: dict) -> int:
    """El nivel que le dan los mapas del SENAMHI (``senamhi_idesep`` los busca por número, fechas y fenómeno); 0 sin mapa.
    Puede ser menor que el del texto: entonces los mapas no respaldan el nivel del texto. Las zonas sin ``map`` son
    las que un boletín del COEN toma prestadas de la capa (``short_term``): no son otra lectura."""
    if (item.get("severity") or {}).get("basisUrl") == IDESEP_PAGE:
        return _rank(item)
    zones = (item.get("detail") or {}).get("zones") or []
    return max((int(r) for z in zones if z.get("map") for r in z.get("levels") or {}), default=0)


def attestations(item: dict) -> list[tuple[str, int]]:
    """[(canal, nivel que le da)]: el canal por el que llegó y, si su nivel o sus zonas se leyeron también allí, los
    mapas o la tabla de avisos del SENAMHI."""
    out = [(channel(item), _rank(item)), (MAPS, _map_rank(item))]
    if item.get("aviso"):
        out.append((TABLE, _rank(item)))
    return [(ch, rank) for ch, rank in out if rank]


def witnesses(item: dict, ev: dict, ranks: dict[str, int]) -> list[dict]:
    """Lo que esta entrada atestigua: un registro por canal. ``ranks``: su nivel en cada departamento."""
    if ev["phase"] == "cancelado":
        return []
    return [{"channel": ch, "key": ev["key"], "rank": rank, "what": set(ev["whatList"]), "from": ev["from"], "until": ev["until"],
             "ranks": {d: min(r, rank) for d, r in ranks.items()}} for ch, rank in attestations(item)]


def _overlap(a: dict, b: dict) -> bool:
    """Fechas que se cruzan (ISO en UTC, comparables como texto); sin fecha, abiertas."""
    return (a["from"] or "") <= (b["until"] or "9") and (b["from"] or "") <= (a["until"] or "9")


def _backers(ev: dict, dep: str, rank: int, wits: Iterable[dict]) -> set[str]:
    return {w["channel"] for w in wits
            if w["what"] & set(ev["whatList"]) and _overlap(w, ev) and w["ranks"].get(dep, 0) >= rank}


def _by_dep(ev: dict, wits: list[dict], rank_in) -> dict[str, set[str]]:
    """{departamento: canales que llevan el aviso allí con su nivel}, donde tiene nivel."""
    ranks = {d: rank_in(ev, d) for d in ev["deps"]}
    return {d: _backers(ev, d, r, wits) for d, r in ranks.items() if r > 0}


def _own_channels(ev: dict, wits: Iterable[dict]) -> set[str]:
    """Quién le da su nivel a este aviso, cuando ningún departamento lo alcanza (el texto dice rojo y sus mapas no)."""
    return {w["channel"] for w in wits if w["key"] == ev["key"] and w["rank"] >= ev["rank"]}


def mark(ev: dict, wits: list[dict], rank_in) -> None:
    """Anota en el aviso ``channels`` (quiénes lo llevan a su nivel), ``backedIn`` (los departamentos donde lo llevan dos
    o más) y ``single``. ``rank_in(ev, dep)``: su nivel en un departamento."""
    if ev["phase"] == "cancelado":  # solo la tabla del SENAMHI dice que un aviso se canceló (``boletin.phase``)
        ev.update(channels=[TABLE], backedIn=[], single=True)
        return
    by_dep = _by_dep(ev, wits, rank_in)
    top = {d for d in by_dep if rank_in(ev, d) == ev["rank"]}
    backed = {d for d, who in by_dep.items() if len(who) >= 2}
    who_top = set().union(*(by_dep[d] for d in top)) or _own_channels(ev, wits)
    ev.update(channels=sorted(who_top), backedIn=sorted(backed), single=ev["rank"] > 0 and not (top and top <= backed))


def backed_at(events: Iterable[dict], dep: str, rank: int, rank_in) -> bool:
    """¿Algún aviso que lleva el departamento a ese nivel está respaldado allí por otro canal?"""
    return any(dep in (e.get("backedIn") or []) and rank_in(e, dep) >= rank for e in events if e["phase"] != "cancelado")


def note(events: Iterable[dict], names: dict[str, str], limit: int = 3) -> Optional[dict[str, Any]]:
    """Los avisos naranjas o rojos activos con una sola fuente, y qué quiere decir; ``None`` si no hay."""
    alone = [e for e in events if e.get("single") and e["rank"] >= 2 and e["phase"] != "cancelado"]
    if not alone:
        return None
    return {"title": "Con una sola fuente por ahora", "items": [_line(e, names) for e in alone[:limit]],
            "more": max(0, len(alone) - limit),
            "text": "«Una sola fuente» quiere decir que lo publica un canal oficial y que ningún otro de los que lee este "
                    "observatorio lo repite todavía. No quiere decir que sea falso: prepárese igual y confírmelo en el sitio "
                    "de la institución o con su municipalidad."}


def _line(e: dict, names: dict[str, str]) -> str:
    where = ", ".join(names.get(d, d) for d in e["deps"][:3]) + (" y más" if len(e["deps"]) > 3 else "")
    src = " y ".join(e["channels"]) or "fuente sin nombre"
    level = f", {e['level'][:1].lower()}{e['level'][1:]}" if e.get("level") else ""
    return f"{e['what']}{' en ' + where if where else ''}{level} ({src})"
