"""Ubicación de todo el histórico de noticias y correcciones hechas a mano en la consola.

En cada corrida:

1. Se vuelve a ubicar cada nota del histórico con el nomenclátor actual (``geo.locate_item``), así una
   mejora de las reglas llega también a las notas viejas. Si la nota no guardó sus pistas (``geoHint``)
   y la nueva ubicación sale vacía, se conserva la que tenía.
2. Se aplican las correcciones de la consola (``/api/geo/overrides`` del sitio en Cloudflare). Si la
   consola no responde se usan las de la publicación anterior (``geo/overrides.json``): una corrección
   nunca se pierde porque un servicio esté caído.
3. Se publican ``geo/items.json`` (lo que la consola revisa), ``geo/overrides.json`` (lo aplicado, sin
   nombres de usuarios) y ``geo/quality.json`` (cuántas notas tienen lugar, con qué método y confianza).

Formato de una corrección (lo que devuelve la consola)::

    {"id": "<id de la nota>", "action": "set" | "confirm" | "none" | "foreign",
     "places": ["150101", "1501"], "rev": 3, "at": "2026-10-21T15:04:05Z", "admin": true}

``set`` reemplaza los lugares; ``confirm`` marca revisados los lugares que la persona vio (``places``; si el
ubicador cambió después, se vuelven a poner esos); ``none`` dice que la nota
no es de un lugar (alcance nacional o sin lugar); ``foreign`` dice que no ocurre en el Perú.

``admin`` dice si la hizo la cuenta que administra. En un aviso oficial (``severity.official_warning``) solo valen
esas: sacar del mapa un aviso rojo, o llevarlo a otro departamento, se lo oculta a la gente que debe verlo. La consola ya
rechaza las demás; esta es la segunda barrera, y no depende de la consola.
"""

from __future__ import annotations

import os
import time
from collections import Counter
from datetime import datetime, timedelta, timezone
from typing import Any, Optional

from .geo import GEO_VERSION, PUBLISH_MIN, gazetteer, legacy_fields, locate_item
from .severity import official_warning

ACTIONS = {"set", "confirm", "none", "foreign"}
#: Dirección de las correcciones; vacía, solo se usan las de la publicación anterior.
OVERRIDES_URL_ENV = "GEO_OVERRIDES_URL"
#: Notas que la consola recibe: las de los últimos días, hasta un máximo.
CONSOLE_DAYS = 120
CONSOLE_MAX = 4000
#: Por debajo de esta confianza una nota entra en la cola de revisión de la consola.
REVIEW_BELOW = 0.8


def _legacy_geo(item: dict) -> Optional[dict]:
    """El objeto ``geo`` de una nota guardada antes de que existiera (solo ``places``/``departments``)."""
    gz = gazetteer()
    if item.get("geoSource") == "medio":
        return None  # el departamento del medio no es evidencia: la versión nueva decide
    places = [gz.label(p["code"]) for p in item.get("places") or [] if gz.valid(p.get("code", ""))]
    if not places:
        return None
    conf = 0.7
    for p in places:
        p.update(confidence=conf, method="anterior", evidence="ubicación guardada por una versión anterior")
    return {"country": "PE", "scope": "local" if any(p["level"] != "departamento" for p in places) else "regional",
            "places": places, "departments": list(dict.fromkeys(p["code"][:2] for p in places)), "suggested": [],
            "confidence": conf, "method": "anterior", "v": 0}


def _stored_place(item: dict) -> Optional[dict]:
    """El lugar que la nota ya tenía. El que puso una corrección no se reusa: si vale, se vuelve a aplicar; si se deshizo o se
    retuvo, no."""
    old = item.get("geo") if (item.get("geo") or {}).get("places") else _legacy_geo(item)
    return None if any(p.get("method") == "correccion" for p in (old or {}).get("places") or []) else old


def relocate(item: dict, feeds: dict) -> Optional[dict]:
    """Ubica de nuevo una nota del histórico."""
    hint = item.get("geoHint") or {}
    entry = {"title": item.get("title") or "", "summary": item.get("summary") or "", "outlet": item.get("outlet") or "",
             **hint}
    f = feeds.get(item.get("feed") or "")
    try:
        g = locate_item(entry, f, item.get("region") or "peru")
    except Exception:  # noqa: BLE001 — una nota rara conserva lo que tenía
        g = None
    old = _stored_place(item)
    if (not g or not g["places"]) and old and not hint:
        return old
    return g


def _apply(item: dict, ov: dict) -> bool:
    gz = gazetteer()
    action = ov.get("action")
    stamp = {"rev": ov.get("rev"), "at": ov.get("at")}
    g = dict(item.get("geo") or {"country": "PE", "places": [], "departments": [], "suggested": []})
    if action == "set":
        codes = [c for c in dict.fromkeys(str(c) for c in ov.get("places") or []) if gz.valid(c)]
        if not codes:
            return False
        codes = [c for c in codes if not any(o != c and o.startswith(c) for o in codes)]
        places = []
        for c in codes:
            p = gz.label(c)
            p.update(confidence=1.0, method="correccion", evidence="corrección en la consola")
            places.append(p)
        g.update(country="PE", places=places, departments=list(dict.fromkeys(c[:2] for c in codes)),
                 suggested=[], confidence=1.0, method="correccion",
                 scope="local" if any(p["level"] != "departamento" for p in places) else
                 "regional" if len({c[:2] for c in codes}) <= 3 else "nacional")
    elif action == "confirm":
        seen = [c for c in dict.fromkeys(str(c) for c in ov.get("places") or []) if gz.valid(c)]
        current = [p["code"] for p in g.get("places") or []]
        if seen and set(seen) != set(current):
            # El ubicador cambió desde que alguien confirmó: vale lo que esa persona vio, no lo nuevo.
            return _apply(item, dict(ov, action="set", places=seen)) and _mark(item, "confirm")
        if not current:
            return False
        g["places"] = [dict(p, confidence=1.0) for p in g["places"]]
        g.update(confidence=1.0, suggested=[])
    elif action == "none":
        g.update(country="PE", scope="nacional", places=[], departments=[], suggested=[], confidence=None,
                 method="correccion")
    elif action == "foreign":
        g.update(country=None, scope="internacional", places=[], departments=[], suggested=[], confidence=None,
                 method="correccion")
    else:
        return False
    g["review"] = {"action": action, **stamp}
    item["geo"] = g
    for k in ("departments", "places", "geoSource"):
        item.pop(k, None)
    item.update(legacy_fields(g))
    return True


def _mark(item: dict, action: str) -> bool:
    item["geo"]["review"]["action"] = action
    return True


def _admin_flag(row: dict) -> Optional[bool]:
    """La marca «admin» tal como la da la API; cualquier otra cosa es que no lo dijo."""
    return row.get("admin") if isinstance(row.get("admin"), bool) else None


def valid_overrides(data: Any) -> list[dict]:
    """Correcciones bien formadas, la última revisión de cada nota. ``admin``: si la hizo la cuenta que administra, o
    ``None`` si la respuesta no lo dice (la consola publicada es anterior a esa marca)."""
    rows = (data or {}).get("overrides") if isinstance(data, dict) else None
    out: dict[str, dict] = {}
    for r in rows or []:
        if not isinstance(r, dict) or r.get("action") not in ACTIONS or not isinstance(r.get("id"), str):
            continue
        if r["action"] == "set" and not isinstance(r.get("places"), list):
            continue
        prev = out.get(r["id"])
        if prev is None or (r.get("rev") or 0) >= (prev.get("rev") or 0):
            out[r["id"]] = {**{k: r.get(k) for k in ("id", "action", "places", "rev", "at")}, "admin": _admin_flag(r)}
    return list(out.values())


#: Pedidos a la consola por corrida: un corte de red o un 5xx pasajero de Cloudflare no deja la publicación del día
#: sin las correcciones de las últimas horas (se usarían las de la publicación anterior). La lectura es idempotente.
OVERRIDES_TRIES = 3
OVERRIDES_BACKOFF_S = 3.0


def fetch_overrides(client, previous, log, url: Optional[str] = None, sleep=None) -> tuple[list[dict], str]:
    """(correcciones, origen). ``client`` es un ``httpx.Client`` o ``None`` (sin red). Reintenta los fallos de red, los
    429 y los 5xx con espera exponencial (``fetch.backoff_s``, o lo que pida ``Retry-After``); cualquier otra respuesta
    es definitiva. Si no hay respuesta buena, las correcciones de la publicación anterior (dato conservado)."""
    from .fetch import backoff_s, retry_after_s

    sleep = sleep or time.sleep
    url = url if url is not None else os.environ.get(OVERRIDES_URL_ENV, "")
    if url and client is not None:
        for i in range(OVERRIDES_TRIES):
            last = i + 1 >= OVERRIDES_TRIES
            try:
                # La consola es del observatorio, no una fuente: sus redirecciones se siguen sin robots.txt.
                r = client.get(url, headers={"Accept": "application/json"}, timeout=20, follow_redirects=True)
            except Exception as exc:  # noqa: BLE001
                if not last:
                    sleep(backoff_s(i, OVERRIDES_BACKOFF_S))
                    continue
                log.add("warning", "geo", "fetch", "overrides-down",
                        f"No se pudo leer la consola de lugares ({type(exc).__name__}); se usan las correcciones anteriores.")
                break
            if r.status_code == 200:
                try:
                    return valid_overrides(r.json()), "consola"
                except ValueError:
                    log.add("warning", "geo", "fetch", "overrides-http",
                            "La consola de lugares respondió algo que no es JSON; se usan las correcciones anteriores.")
                    break
            if (r.status_code == 429 or r.status_code >= 500) and not last:
                wait = retry_after_s(r.headers.get("retry-after"))
                sleep(min(30.0, wait) if wait is not None else backoff_s(i, OVERRIDES_BACKOFF_S))
                continue
            log.add("warning", "geo", "fetch", "overrides-http",
                    f"La consola de lugares respondió HTTP {r.status_code}; se usan las correcciones anteriores.")
            break
    prev = previous.get("geo/overrides.json") if previous is not None else None
    return valid_overrides(prev), "publicacion-anterior" if prev else "ninguna"


def _codes(item: dict) -> list[str]:
    return [p["code"] for p in (item.get("geo") or {}).get("places") or []]


def _relocate_all(items: list[dict], feeds: dict) -> None:
    for it in items:
        g = relocate(it, feeds)
        for k in ("departments", "places", "geoSource"):
            it.pop(k, None)
        it.pop("geo", None)
        if g:
            it["geo"] = g
            it.update(legacy_fields(g))


def _apply_one(it: Optional[dict], ov: dict, feeds: dict) -> tuple[str, bool]:
    """(qué pasó con la corrección, si movió un aviso oficial)."""
    if it is None:
        return "unknownItem", False
    warning = official_warning(feeds.get(it.get("feed") or ""), it)
    if warning and ov.get("admin") is not True:
        return "held", False
    before = _codes(it)
    if not _apply(it, ov):
        return "rejected", False
    return "applied", warning and _codes(it) != before


def apply_all(items: list[dict], overrides: list[dict], feeds: dict, log=None, now: Optional[datetime] = None) -> dict:
    """Ubica de nuevo cada nota y aplica las correcciones. Devuelve la calidad de la ubicación. Con ``log``, avisa de
    las que tocan un aviso oficial que sigue en el mapa (``_log_warnings``)."""
    _relocate_all(items, feeds)
    by_id = {i["id"]: i for i in items}
    stats = {"applied": 0, "unknownItem": 0, "rejected": 0, "held": 0}
    held, unknown, moved = [], [], []
    for ov in overrides:
        it = by_id.get(ov["id"])
        result, moves = _apply_one(it, ov, feeds)
        stats[result] += 1
        if result == "held":
            (unknown if ov.get("admin") is None else held).append(it)
        elif moves:
            moved.append(it)
    if log is not None:
        _log_warnings(held, unknown, moved, log, now or datetime.now(timezone.utc))
    return quality(items, stats)


def _on_map(items: list[dict], now: datetime) -> list[str]:
    """Los titulares de los que siguen en el mapa de alertas: la incidencia se cierra sola cuando el aviso sale de él."""
    from .sourcefeed import ALERTS_DAYS

    since = (now - timedelta(days=ALERTS_DAYS)).isoformat()
    return [i.get("title") or "" for i in items if (i.get("published") or i.get("first_seen") or "") >= since]


def _titles(titles: list[str]) -> str:
    return "; ".join(f"«{t[:140]}»" for t in titles[:4]) + (f"; y {len(titles) - 4} más" if len(titles) > 4 else "")


def _log_warnings(held: list[dict], unknown: list[dict], moved: list[dict], log, now: datetime) -> None:
    """``override-held-warning``: alguien sin permiso intentó cambiar el lugar de un aviso oficial y no se aplicó.
    ``override-moved-warning``: la cuenta que administra lo cambió; se avisa para que no pase en silencio."""
    stopped, unsigned, changed = _on_map(held, now), _on_map(unknown, now), _on_map(moved, now)
    if stopped:
        log.add("warning", "geo", "validate", "override-held-warning",
                f"{len(stopped)} corrección(es) de lugar sobre avisos oficiales no se aplicaron: solo valen las de la "
                f"cuenta que administra. {_titles(stopped)}. El mapa y el boletín siguen con el lugar automático. Ver en "
                "el registro de la consola de lugares quién la hizo: si el lugar automático está mal, corregirlo con la "
                "cuenta que administra; si nadie la reconoce, renovar la contraseña de esa cuenta.")
    if unsigned:
        log.add("warning", "geo", "validate", "override-held-warning",
                f"{len(unsigned)} corrección(es) de lugar sobre avisos oficiales no se aplicaron, porque la consola publicada "
                f"todavía no dice qué cuenta las hizo. {_titles(unsigned)}. Pasa una vez, en la publicación que estrena esa "
                "marca: volver a correr la publicación al terminar esta. Si se repite, revisar /api/geo/overrides.")
    if changed:
        log.add("warning", "geo", "validate", "override-moved-warning",
                f"La cuenta que administra cambió el lugar de {len(changed)} aviso(s) oficial(es): {_titles(changed)}. El "
                "mapa y el boletín usan el lugar corregido. Si nadie reconoce el cambio, deshacerlo en la consola de "
                "lugares y renovar la contraseña de esa cuenta. Se cierra sola cuando el aviso sale del mapa.")


def quality(items: list[dict], ov_stats: dict) -> dict:
    peru = [i for i in items if (i.get("geo") or {}).get("country") == "PE" or i.get("region") == "peru"]
    placed = [i for i in peru if (i.get("geo") or {}).get("places")]
    methods = Counter(p["method"] for i in placed for p in i["geo"]["places"])
    levels = Counter(max((p["level"] for p in i["geo"]["places"]), key=["departamento", "provincia", "distrito"].index)
                     for i in placed)
    low = sum(1 for i in placed if (i["geo"].get("confidence") or 0) < REVIEW_BELOW)
    return {"version": GEO_VERSION, "items": len(items), "peru": len(peru), "placed": len(placed),
            "nationalScope": sum(1 for i in peru if (i.get("geo") or {}).get("scope") == "nacional"),
            "finestLevel": dict(levels), "methods": dict(methods), "needsReview": low,
            "withSuggestions": sum(1 for i in peru if (i.get("geo") or {}).get("suggested")),
            "reviewed": sum(1 for i in items if (i.get("geo") or {}).get("review")),
            "overrides": ov_stats, "publishMin": PUBLISH_MIN, "reviewBelow": REVIEW_BELOW}


_CONSOLE_DROP = {"department", "province"}


def _recent(items: list[dict], now: datetime) -> list[dict]:
    since = (now - timedelta(days=CONSOLE_DAYS)).isoformat()
    return [i for i in items if (i.get("published") or i.get("first_seen") or "") >= since]


def official_ids(items: list[dict], now: datetime, feeds: dict) -> dict:
    """``geo/official.json``: los avisos oficiales de los últimos ``CONSOLE_DAYS``. La API lo lee para no aceptar en ellos
    correcciones de una cuenta revisora; ``geo/items.json`` pesa varios MB y no cabe en el tiempo de CPU de la función.
    Van todos, no solo los de la lista de la consola: en una semana con muchas noticias esa lista no llega a cubrir los
    siete días del mapa, y un aviso que quedara fuera podría corregirse por la API."""
    return {"ids": sorted(i["id"] for i in _recent(items, now) if official_warning(feeds.get(i.get("feed") or ""), i))}


def console_items(items: list[dict], now: datetime, feeds: dict) -> list[dict]:
    """Las notas recientes con su ubicación, para la consola (``geo/items.json``). ``official``: es un aviso oficial."""
    recent = _recent(items, now)
    recent.sort(key=lambda i: i.get("published") or i.get("first_seen") or "", reverse=True)
    return [_console_item(i, feeds) for i in recent[:CONSOLE_MAX]]


def _console_geo(geo: Optional[dict]) -> Optional[dict]:
    """La ubicación sin los nombres de departamento y provincia: la consola los saca del nomenclátor (geo/ubigeo.json)."""
    if not geo or not geo.get("places"):
        return geo
    return {**geo, "places": [{k: v for k, v in p.items() if k not in _CONSOLE_DROP} for p in geo["places"]]}


def _console_item(i: dict, feeds: dict) -> dict:
    texts = {k: i.get(k) or "" for k in ("title", "summary", "link", "outlet", "kind", "region", "relevance")}
    official = {"official": True} if official_warning(feeds.get(i.get("feed") or ""), i) else {}
    return {"id": i["id"], **texts, "summary": texts["summary"][:400],
            "published": i.get("published") or i.get("first_seen"), "geo": _console_geo(i.get("geo")), **official}


def console_gazetteer() -> dict:
    """Departamentos, provincias y distritos con sus nombres, para los selectores de la consola (``geo/ubigeo.json``)."""
    gz = gazetteer()
    return {"source": "INEI (UBIGEO)", "departments": {c: d["name"] for c, d in sorted(gz.deps.items())},
            "provinces": {c: d["name"] for c, d in sorted(gz.provs.items())},
            "districts": {c: d["name"] for c, d in sorted(gz.dists.items())}}

