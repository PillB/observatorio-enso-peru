"""Feed de las fuentes oficiales: la última novedad de cada una, agrupada por tipo.

Se arma con los mismos datos de la publicación (no descarga nada): cada
entrada dice qué publicó la institución, cuándo, con qué valor y categoría,
y enlaza al documento o archivo original.
"""

from __future__ import annotations

import calendar
import re
from datetime import datetime, timedelta
from typing import Optional

from . import rios
from .pronosticos import just_ended

GROUPS = [
    ("alertas", "Alertas y reportes de peligros (últimos 7 días)"),
    ("oficial", "Comunicados y avisos oficiales"),
    ("indices", "Índices oficiales"),
    ("mar", "Temperatura del mar"),
    ("atmosfera", "Atmósfera"),
    ("subsuperficie", "Océano bajo la superficie"),
    ("peru", "Fuentes peruanas vía recolector"),
]

SERIES_GROUPS = {
    "indices": ["icen", "roni", "oni"],
    "mar": ["nino12_oisst", "nino34_oisst", "nino3_oisst", "nino4_oisst", "nino12", "nino34"],
    "atmosfera": ["soi_troup", "soi", "epac850_anom", "cpac850_anom", "wpac850_anom"],
    "subsuperficie": ["heat_180w100w", "heat_160e80w", "heat_130e80w"],
}

WEEKLY_LABEL = {"nino12": "Niño 1+2", "nino3": "Niño 3", "nino34": "Niño 3.4", "nino4": "Niño 4"}


def _period_date(period: str) -> str:
    """Fecha ISO del último día del periodo («2026-08» → 2026-08-31)."""
    if len(period) == 7 and period[4] == "-":
        y, m = int(period[:4]), int(period[5:])
        return f"{period}-{calendar.monthrange(y, m)[1]:02d}"
    return period[:10]


#: Avisos y reportes de las fuentes oficiales de peligros que se muestran como máximo (``_fit``: lo vigente, siempre).
ALERTS_MAX = 60
ALERTS_DAYS = 7
#: Los reportes de daños de estas horas los cuenta el Boletín, por departamento y en total: tampoco salen de la lista.
REPORT_HOURS = 72


def _geo_brief(g: Optional[dict]) -> Optional[dict]:
    """Lo que el sitio necesita de la ubicación de un aviso: lugares con su confianza y cómo se obtuvieron."""
    if not g:
        return None
    keep = ("code", "level", "name", "department", "confidence", "method")
    return {"scope": g.get("scope"), "confidence": g.get("confidence"), "method": g.get("method"),
            "places": [{k: p[k] for k in keep if k in p} for p in g.get("places") or []],
            "reviewed": bool(g.get("review"))}


#: Puntos que se publican como máximo por aviso (los focos de calor de un día llegan a cientos de celdas). Los distritos no llevan tope: son
#: 1891 a lo más, y con uno de 600 el 30-12-2026 faltaban 41 en naranja y 304 en amarillo de los avisos de quebradas.
DETAIL_MAX_POINTS = 400


def _detail(i: dict) -> Optional[dict]:
    """Lo que ubica un aviso más fino que su distrito, para el mapa de alertas.

    - ``points``: lo que trae la fuente (estaciones hidrológicas con su cuenca, epicentros, volcanes, focos de calor)
      o el centro poblado que nombra (el PDF del COEN, ``documentos``, o el texto del aviso, ``lugares.localities``)
      y, si no nombra uno, el río, la quebrada o la laguna que nombra (``aguas.waters``), con su radio y su cuenca
      (ANA). En el texto el nombre debe ir tras una palabra que lo presente («caserío», «sector», «río»…).
    - ``shapes``: los polígonos de los avisos del SENAMHI (lluvias, peligro de incendios), simplificados.
    - ``areas``: los distritos con quebradas en un aviso de activación de quebradas, con cuántas, y las provincias
      expuestas de un aviso de corto plazo del COEN (``kind`` = provincia)."""
    d = i.get("detail") if isinstance(i.get("detail"), dict) else {}
    points = [p for p in d.get("points") or [] if isinstance(p, dict)]
    if not points:
        points = [p for p in i.get("localities") or [] if isinstance(p, dict)]
    codes = [p.get("code") or "" for p in (i.get("geo") or {}).get("places") or [] if len(p.get("code") or "") == 6]
    if not points and codes and not d.get("areas") and not d.get("shapes"):
        from .aguas import waters
        from .lugares import localities

        text = f"{i.get('title') or ''}. {i.get('summary') or ''}"
        try:
            points = localities(codes, text) or waters(codes, text)
        except Exception:  # noqa: BLE001 — sin el punto fino el aviso sigue en su distrito
            points = []
    out = {}
    if points:
        out["points"] = points[:DETAIL_MAX_POINTS]
    if d.get("shapes"):
        out["shapes"] = d["shapes"]
    areas = list(d.get("areas") or [])
    if i.get("provinces"):
        from .geo import gazetteer

        gz = gazetteer()
        areas += [{"code": c, "name": gz.label(c)["name"], "kind": "provincia"}
                  for c in i["provinces"] if isinstance(c, str) and len(c) == 4 and gz.valid(c)]
    if areas:
        out["areas"] = areas
    return out or None


#: Lo que rige ahora o se espera: nunca sale del mapa por falta de lugar.
IN_FORCE = ("vigente", "proxima", "en-curso")
#: Lugares que lo ya ocurrido conserva aunque lo vigente llene la lista (un sismo de hace minutos, un huaico de hoy).
PAST_MIN = 15


def _is_alert(i: dict, f, when: str, since: str, rivers) -> bool:
    """Si es de una fuente oficial de peligros y de estos días, o un aviso de río que sigue en la lista del SENAMHI."""
    from .hazardparse import TG_KINDS

    if not f or not f.covers or not (when >= since or rios.en_lista(f.id, i["title"], when, rivers)):
        return False
    # El canal del SENAMHI mezcla avisos con notas de prensa («Senamhi capacita a…»).
    return f.adapter != "telegram" or i["title"].startswith(tuple(TG_KINDS.values()))


def _recent(news_items: list[dict], now: datetime, rivers=None) -> list[tuple[dict, object, str]]:
    """(entrada, feed, fecha) de las fuentes oficiales de peligros de los últimos ``ALERTS_DAYS`` días, y los avisos de
    ríos que siguen en la lista del SENAMHI (``rivers``), una por enlace y lo más nuevo primero."""
    from .news import FEED_BY_ID, latest_versions

    since = (now - timedelta(days=ALERTS_DAYS)).isoformat()
    out, seen = [], set()
    # Una línea por aviso (``latest_versions``): la versión vista después. Ordenar por fecha no basta: el USGS, al
    # revisar el sismo us6000u1kt (magnitud 5,2 → 5,3), le corrigió también la hora en un segundo hacia atrás, y la
    # versión vieja quedaba primero y tapaba a la nueva.
    for i in sorted(latest_versions(news_items), key=lambda i: (i.get("published") or i["first_seen"], i["first_seen"]),
                    reverse=True):
        f = FEED_BY_ID.get(i.get("feed") or "")
        when = i.get("published") or i["first_seen"]
        if i["link"] not in seen and _is_alert(i, f, when, since, rivers):
            seen.add(i["link"])
            out.append((i, f, when))
    return out


#: El número de un boletín de la DHN en su enlace: «#31-2025-5» es el quinto del sismo 31 de 2025.
_DHN_NUM_RE = re.compile(r"#(\d+-\d{4})-(\d+)$")
#: La hora del sismo en el resumen de un mensaje del PTWC y el número del mensaje en su enlace («#2026-10-09T19:39-4»).
#: El lugar no sirve: una réplica en el mismo sitio, con «no hay amenaza», apagaría la amenaza del sismo grande.
_PTWC_EVENT_RE = re.compile(r"Sismo de las (\d{4} UTC \w{3} \d{1,2} \d{4})\.")
PTWC = "ptwc-wepa40"
_PTWC_NUM_RE = re.compile(r"#\d{4}-[\d:T-]+?-(\d+)$")


def open_quakes(before: Optional[dict]) -> tuple[str, ...]:
    """Los sismos cuya amenaza del PTWC está en la publicación anterior (``before``: su ``feed.json``). El mensaje que la
    termina puede no nombrar al Perú, y sin él la amenaza seguía en rojo hasta cumplir 24 horas (``news.Feed.follow``)."""
    texts = [str(a.get("text")) for g in (before or {}).get("groups") or [] if g.get("id") == "alertas"
             for a in g.get("items") or [] if a.get("source") == f"news-{PTWC}"]
    return tuple(dict.fromkeys(m[0] for m in map(_PTWC_EVENT_RE.search, texts) if m))


def _bulletin(feed_id: str, i: dict) -> Optional[tuple[str, int]]:
    """El sismo del que trata un boletín de tsunami y su número, o ``None`` si no es uno."""
    if feed_id == "dhn-tsunamis":
        m = _DHN_NUM_RE.search(i["link"])
        return (m[1], int(m[2])) if m else None
    if feed_id != PTWC:
        return None
    event, num = _PTWC_EVENT_RE.search(i.get("summary") or ""), _PTWC_NUM_RE.search(i["link"])
    return (event[1], int(num[1])) if event and num else None


def _over(level: dict, by: dict, name: str) -> dict:
    """Lo que un boletín más nuevo reemplazó. Terminado, no ``reporte``: ese tipo es un reporte de daños (``rios``). La nota dice
    con la palabra de ese boletín qué cambió: «mantiene la alerta» no era cierto cuando pasaba a alarma."""
    says = (by["severity"] or by.get("levelStatus") or {}).get("label", "")
    ended = by["severity"] and by["severity"]["rank"] < 2
    note = f"{'Terminó' if ended else 'Reemplazado'}: {name}, del mismo sismo, dice «{says}»."
    return {**level, "currentHours": rios.YA_NO, "phaseAtPublication": "terminado", "ended": True, "note": note}


UNREAD, EVALUATING = "no-leido", "en-evaluacion"


def _status_code(level: dict) -> str:
    return (level.get("levelStatus") or {}).get("code") or ""


def _last_by_quake(of: list, rows: list[tuple[tuple, dict]], silent: tuple[str, ...]) -> dict[str, int]:
    """Sismo → número de su último boletín, sin los que tienen un estado de ``silent``."""
    last: dict[str, int] = {}
    for b, (_, level) in zip(of, rows):
        if b and _status_code(level) not in silent:
            last[b[0]] = max(b[1], last.get(b[0], 0))
    return last


def end_replaced_bulletins(rows: list[tuple[tuple, dict]]) -> list[tuple[tuple, dict]]:
    """De cada sismo solo vale el último boletín de la DHN y el último mensaje del PTWC: la cancelación, o el que
    confirma la alerta, termina los anteriores. Antes de ``_fit``: la cancelación no es algo vigente, así que puede quedar
    fuera por falta de lugar, y su alerta seguiría «en curso» sin nadie que la termine. Un boletín cuyo nivel no se pudo
    leer no termina nada: puede ser el que la confirma. Uno que aún evalúa solo termina a otro que evaluaba, no a una
    alerta: la misma regla de la franja de la portada (``porSismo``, public/assets/js/avisos-hoy.js)."""
    of = [_bulletin(f.id, i) for (i, f, _), _ in rows]
    read = _last_by_quake(of, rows, (UNREAD,))
    firm = _last_by_quake(of, rows, (UNREAD, EVALUATING))

    def last(b, level: dict) -> int:
        in_force = b and level["phaseAtPublication"] in IN_FORCE
        return (read if _status_code(level) == EVALUATING else firm).get(b[0], 0) if in_force else 0

    levels = {b: (level, f"el {'mensaje' if entry[1].id == PTWC else 'boletín'} N° {b[1]}") for b, (entry, level) in zip(of, rows) if b}
    return [(entry, _over(level, *levels[b[0], last(b, level)])) if b and b[1] < last(b, level) else (entry, level)
            for (entry, level), b in zip(rows, of)]


def _awaits_next(row: tuple[tuple, dict], now: datetime) -> bool:
    """Un pronóstico de 24 horas recién terminado: hasta que llega el siguiente, el Boletín dice que falta (``boletin.lapsed``)."""
    (i, f, _), level = row
    return just_ended(f"news-{f.id}", i["title"], level.get("valid"), now)


def _magnitude(row: tuple[tuple, dict]) -> float:
    """La de un reporte de sismo («Sismo de magnitud 6.1 a 48 km al SO de…»), o 0."""
    m = re.match(r"Sismo de magnitud (\d+(?:\.\d+)?)", row[0][0]["title"])
    return float(m.group(1)) if m else 0.0


def _counted(rows: list[tuple[tuple, dict]], now: datetime):
    """Qué hechos no se recortan aunque haya otros más nuevos: los reportes de daños de ``REPORT_HOURS`` horas, el sismo mayor de
    la semana y los pronósticos de 24 horas que esperan el siguiente (``_awaits_next``). Con 203 reportes en tres días, el Boletín decía 60; y 60 réplicas sacaban de la lista al sismo que las causó."""
    from .severity import is_coen

    since = _instant((now - timedelta(hours=REPORT_HOURS)).isoformat())
    biggest = max(filter(_magnitude, rows), key=_magnitude, default=None)

    def stays(row) -> bool:
        (_, f, when), level = row
        return _awaits_next(row, now) or level["kind"] == "reporte" and (is_coen(f.id) and _instant(when) >= since or row is biggest)
    return stays


def _fit(rows: list[tuple[tuple, dict]], stays=lambda row: False) -> list[tuple[tuple, dict]]:
    """Las que caben (``ALERTS_MAX``): todo lo vigente, próximo o en curso y, en los lugares que queden, lo pasado más
    nuevo. Hasta el 25-12-2026 el límite contaba solo por fecha: los reportes de daños de dos días sacaron del mapa tres
    avisos rojos del SENAMHI que seguían vigentes (530, 531 y 532). También caben los que nadie pudo volver a leer
    (``unread``, ``rios``): sin ellos, el Boletín decía que su departamento «baja a sin avisos». Y los de ``stays`` (``_counted``)."""
    keep = lambda r: r[1]["phaseAtPublication"] in IN_FORCE or r[1].get("unread") or stays(r)  # noqa: E731
    room = max(PAST_MIN, ALERTS_MAX - sum(1 for r in rows if keep(r)))
    out = []
    for r in rows:
        if not keep(r):
            if room <= 0:
                continue
            room -= 1
        out.append(r)
    return out


def _hazards_shown(hazards: list[str]) -> list[str]:
    """Los peligros de un aviso para el mapa. «Mochila de emergencia», «rutas de evacuación»: consejo, no otro peligro."""
    hz = [h for h in hazards if h != "enso"]
    return [h for h in hz if h != "emergencia"] if len(hz) > 1 else hz


def _alert_hazards(i: dict) -> list[str]:
    """Los de un aviso del histórico. Del titular «Aviso hidrológico N° 2017…: situación actual del caudal del río Chira» solo se
    lee «emergencia», que el Boletín y su correo anunciaban como «lluvias en curso»: sin ella dicen «caudal de ríos». No se
    pone «inundaciones»: con ese título llegó también el río Napo, N° 1745, cuatro días después de su «descenso», N° 1707."""
    hz = _hazards_shown(i.get("hazards") or [])
    return [h for h in hz if h != "emergencia"] if rios.numero(i["title"]) else hz


def _where(places: list[dict], deps: dict[str, str]) -> list[str]:
    return [p["name"] if p.get("level") == "departamento" else f"{p['name']} ({deps.get(p['code'][:2], '')})".replace(" ()", "")
            for p in places]


def _alert_row(i: dict, f, when: str, level: dict, deps: dict[str, str]) -> dict:
    """La entrada de ``feed.json`` de un aviso o reporte del histórico, con su nivel (``severity.assess``)."""
    from .archive import news_page
    from .enlaces import addresses

    det = _detail(i)
    return {"group": "alertas", "id": f"alert-{i['id']}", "source": f"news-{f.id}",
            "institution": f.name.split("·")[0].strip(), "kind": f.name.split("·", 1)[-1].strip(),
            "title": i["title"], "text": i.get("summary") or "", "date": when, **addresses(i["link"], f),
            "archive": news_page(i), "hazards": _alert_hazards(i),
            "where": _where(i.get("places") or [], deps), "geo": _geo_brief(i.get("geo")), "stale": False,
            **({"document": i["document"]} if i.get("document") else {}),
            **({"detail": det} if det else {}), **level}


def alerts(news_items: list[dict], now: datetime, avisos=None, unlisted: Optional[dict] = None,
           feed_status: Optional[list[dict]] = None) -> list[dict]:
    """Lo último de las fuentes oficiales de peligros (INDECI, SENAMHI, IGP, DHN, USGS…), sin agrupar.

    Cada aviso enlaza a la fuente en vivo y a la página del archivo del día en que se vio. ``avisos``: la
    tabla de avisos meteorológicos del SENAMHI (``senamhi_avisos``), de donde sale el nivel de los avisos
    que llegan por Telegram o por el COEN, y cada aviso que no terminó (``direct_avisos``; si la lista no se leyó entera,
    los de la publicación anterior, ``unlisted``). La entrada de la lista manda: lo que la repite va dentro
    (``fold_copies``). ``feed_status``: de ahí sale qué avisos de ríos tiene el SENAMHI en curso (``rios``)."""
    from .geo import department_names
    from .severity import assess

    deps = department_names()
    rivers = rios.lecturas(feed_status)
    rows = [((i, f, when), assess(f.id, i["title"], i.get("summary") or "", when, now, avisos))
            for i, f, when in _recent(news_items, now, rivers)]
    rows = rios.rige(end_replaced_bulletins(rows), rivers, now)
    rows = _fit(rows, _counted(rows, now))
    out = [{**_alert_row(*entry, level, deps), **_other_aviso(avisos, *entry, level)} for entry, level in rows]
    hidro = hidro_levels(news_items)
    for a in out:
        cross_level(a, hidro)
    out = rios.junta_copias(out, _copy)
    official = direct_avisos(avisos, now) + carried_avisos(unlisted, now, avisos)
    _share_places(official + out)
    # Los que salieron de los mapas se vuelven a leer (``avisos_mapas.add``), y ahí se ve qué mensajes los repiten.
    out = official + fold_copies([o for o in official if not o.get("fromMaps")], out)
    return sorted(out, key=lambda a: _instant(a["date"]), reverse=True)


def _other_aviso(table, i: dict, f, when: str, level: dict) -> dict:
    """``otherAviso``: el boletín trae el número de un aviso de la lista y habla de otra cosa. No toma el nivel ni las zonas
    de los mapas de ese número (``senamhi_idesep.aviso_number``), tampoco cuando el aviso ya terminó y no está en la lista."""
    other = table is not None and table.is_other(f.id, i["title"], when, level.get("valid"))
    return {"otherAviso": True} if other else {}


def _instant(iso: str) -> float:
    """Para ordenar: las fuentes escriben la misma hora con «Z», con «+00:00» o con «-05:00»."""
    from .senamhi_avisos import _when

    d = _when(iso)
    return d.timestamp() if d else 0.0


#: Fuente de un aviso tomado de la tabla del SENAMHI.
DIRECT = "news-senamhi-avisos"


def _number(row: dict) -> Optional[tuple[int, int]]:
    """(año, número) del aviso del SENAMHI que es la entrada. Un mensaje «en este momento…» que cita un aviso no es el
    aviso."""
    a = row.get("aviso") or {}
    return (a["year"], a["num"]) if row.get("kind") == "pronostico" and {"num", "year"} <= set(a) else None


def direct_avisos(table, now: datetime) -> list[dict]:
    """Los avisos de la tabla del SENAMHI que no terminaron, los hayan difundido o no su canal de Telegram y el COEN. Hasta
    el 25-12-2026 la tabla solo daba el nivel a lo que llegaba por otro lado, y el aviso rojo 537 no se vio."""
    out = [_direct_row(a, now, table) for a in (table.avisos if table is not None else []) if a.current is not False]
    return [r for r in out if r["phaseAtPublication"] in IN_FORCE]


def fold_copies(official: list[dict], rows: list[dict]) -> list[dict]:
    """Mete en la entrada de cada aviso del SENAMHI (``official``) los mensajes de ``rows`` que lo repiten (``copies``: quién
    y dónde) y devuelve los demás. El título, el peligro, el nivel, las fechas y los lugares son siempre los del SENAMHI, y
    el aviso sale una vez."""
    rest = []
    for r in rows:
        o = next((o for o in official if _is_copy(r, o)), None)
        if o is None:
            rest.append(r)
        elif r["id"] not in _copied(o):
            o["copies"] = [*(o.get("copies") or []), _copy(r)]
    return rest


def _copied(official: dict) -> set[str]:
    return {c["id"] for c in official.get("copies") or []}


def _is_copy(row: dict, official: dict) -> bool:
    """``row`` repite un aviso si la tabla le dio su número (``Table.find``). Sin la lista no se lo da: ya iba dentro en la
    publicación anterior, o es un boletín del COEN que lo dice en su titular y cabe en él."""
    n = _number(official)
    if n is None or _number(row) is not None:
        return n is not None and _number(row) == n
    return row["id"] in _copied(official) or (row.get("kind") == "pronostico" and _cites(row, official) and fits(official, row))


def fits(official: dict, row: dict) -> bool:
    """Todo lo que dice una entrada cabe en un aviso del SENAMHI (``senamhi_avisos.repeats``)."""
    from .senamhi_avisos import days_of, repeats, whole_valid

    level = (official.get("severity") or {}).get("label") or ""
    return repeats(official["title"], days_of(whole_valid(official)), row["title"], row.get("valid"), level)


def _cites(row: dict, official: dict) -> bool:
    """El boletín del COEN trae el número del aviso; el mensaje de Telegram, su enlace en el sitio del SENAMHI."""
    from .senamhi_avisos import coen_number, page_id

    page = page_id(f"{row['title']} {row.get('text') or ''}") if row.get("source") == "news-senamhi-telegram" else None
    return coen_number(row["title"]) == official["aviso"]["num"] or bool(
        page and re.search(rf"\b{page}\b", str(official.get("url") or "")))


def _copy(row: dict) -> dict:
    """Lo que se publica de un mensaje que repite un aviso: quién, cuándo y dónde leerlo."""
    from .news import FEED_BY_ID

    return {"name": FEED_BY_ID[row["source"].removeprefix("news-")].name,
            **{k: row[k] for k in ("id", "institution", "title", "date", "url", "document", "archive", "hazards") if row.get(k)}}


def _listed_rows(feed: Optional[dict]) -> list[dict]:
    """Las entradas de un ``feed.json`` que salieron de la lista de avisos del SENAMHI. De sus mensajes (``copies``) quedan los
    que se pueden leer: uno roto no quita el aviso."""
    group = next((g for g in (feed or {}).get("groups") or [] if g.get("id") == "alertas"), {})
    return [{**_restorable(r), "copies": _readable(r.get("copies"))} for r in group.get("items") or []
            if r.get("source") == DIRECT and _usable(r)]


def _readable(copies) -> list[dict]:
    return [c for c in (copies if isinstance(copies, list) else []) if isinstance(c, dict) and c.get("id") and _legible(c)]


def _legible(copy: dict) -> bool:
    """Textos, y en ``hazards`` una lista de textos."""
    hazards = copy.get("hazards", [])
    return isinstance(hazards, list) and all(isinstance(v, str) for v in [*hazards, *(v for k, v in copy.items() if k != "hazards")])


def _restorable(row: dict) -> dict:
    """La entrada, sin lo que dio el SENAMHI antes de cerrarle días (``avisos_cerrados``) si no se puede volver a poner."""
    from .senamhi_avisos import days_of

    was, parts = row.get("original"), (("text", str), ("valid", dict), ("aviso", dict), ("closed", list))
    if isinstance(was, dict) and all(isinstance(was.get(k), t) for k, t in parts) and _usable(was) and days_of(was["valid"]):
        return row
    return {k: v for k, v in row.items() if k != "original"}


def _usable(row: dict) -> bool:
    return bool(row.get("valid")) and {"num", "year"} <= set(row.get("aviso") or {})


def carried_avisos(before: Optional[dict], now: datetime, table=None) -> list[dict]:
    """Una corrida que no pudo leer la lista del SENAMHI, o no entera (``table``), conserva los avisos que la publicación
    anterior (``before``) tomó de ella, que siguen vigentes o por empezar y que ahora no están. Sin esto desaparecían, y el
    boletín decía «baja de rojo a sin avisos»."""
    from .senamhi_avisos import whole_valid
    from .severity import phase

    shown = {(a.year, a.num) for a in (table.avisos if table is not None else [])}
    state = lambda r, valid: phase("pronostico", valid, r.get("date"), now)  # noqa: E731
    # Con todos los días que dio el SENAMHI: el que perdió los últimos sigue siendo de quien repiten los mensajes.
    return [{**r, "phaseAtPublication": state(r, r["valid"])} for r in _listed_rows(before)
            if (r["aviso"]["year"], r["aviso"]["num"]) not in shown and state(r, whole_valid(r)) in IN_FORCE]


def _read_from(table) -> dict:
    """De dónde y cuándo se leyó la lista: una copia de anoche no trae lo que el SENAMHI cambió después."""
    from .senamhi_api import origin
    from .senamhi_avisos import LIMA, _when
    from .boletin import MESES

    at, channel = _when(table.copy_at), (origin(table) or ("", "relay-peru"))[1]
    d = at.astimezone(LIMA) if at and 1 < at.year < 9999 else None
    when = f", {'copiada' if channel == 'relay-peru' else 'leída'} el {d.day} de {MESES[d.month - 1]} a las {d:%H:%M} (hora de Lima)" if d else ""
    return {"text": f"Leído de la lista de avisos del SENAMHI{when}.", "channel": channel,
            **({"retrievedAt": table.copy_at} if d else {})}


def _listed_hazards(headline: str) -> list[str]:
    """Los peligros del título. La llovizna no es uno: de ella solo se leía «emergencia» (de «Aviso meteorológico N° 535…»), y el
    Boletín la anunciaba como «lluvias en curso»."""
    from .news import hazards

    found = _hazards_shown(hazards(headline))
    return [] if found == ["emergencia"] and re.search(r"\bllovizna", headline, re.I) else found


def _direct_row(a, now: datetime, table) -> dict:
    """La entrada de ``feed.json`` de un aviso de la tabla del SENAMHI."""
    from .severity import assess_aviso

    read = _read_from(table)
    if a.cancelled:
        read["text"] = f"El SENAMHI canceló este aviso. {read['text']}"
    return {"group": "alertas", "id": f"alert-senamhi-aviso-{a.year}-{a.num}", "source": DIRECT,
            "institution": "SENAMHI", "title": a.headline,
            **read, "date": a.issued_iso, "url": a.url,
            "hazards": _listed_hazards(a.headline), "where": [], "geo": None, "stale": False, **assess_aviso(a, now)}


_HIDRO_NUM_RE = re.compile(r"aviso hidrol[óo]gico N° (\d+)", re.I)


def hidro_levels(news_items: list[dict]) -> dict[int, dict]:
    """Nivel de cada aviso hidrológico en la capa del SENAMHI (``senamhi-hidrologicos``), por su número: la
    segunda fuente del nivel de los avisos hidrológicos que difunde el COEN."""
    from .severity import severity

    out: dict[int, dict] = {}
    for i in news_items or []:
        if i.get("feed") != "senamhi-hidrologicos":
            continue
        m, sev = _HIDRO_NUM_RE.search(i.get("title") or ""), severity("senamhi-hidrologicos", i.get("title") or "", "")
        if m and sev:
            out[int(m.group(1))] = {**sev, "basis": f"nivel del aviso hidrológico N° {m.group(1)} en la capa del "
                                                    "SENAMHI en GEOSINPAD"}
    return out


def cross_level(alert: dict, hidro: dict[int, dict]) -> None:
    """Un aviso hidrológico del COEN toma el nivel de la capa del SENAMHI si su PDF no lo dio, y anota
    (``levelConflict``) si las dos fuentes no coinciden: ninguna de las dos se descarta en silencio."""
    from .severity import is_coen

    m = _HIDRO_NUM_RE.match(alert.get("title") or "")
    other = hidro.get(int(m.group(1))) if m and is_coen(alert["source"].removeprefix("news-")) else None
    if other is None:
        return
    own = alert.get("severity")
    if own is None:
        alert["severity"] = other
        alert.pop("levelStatus", None)
    elif own.get("rank") != other.get("rank"):
        alert["levelConflict"] = {"label": other["label"], "basis": other["basis"]}


#: Cuánto puede esperar un aviso que cita su número a que se lea el documento con su nivel antes de contar como
#: no leído (dos corridas diarias con su PDF o su tabla).
PENDING_HOURS = 48
_CITES_NUM_RE = re.compile(r"\bN°\s*\d+")


def _escalate(a: dict, now: datetime) -> None:
    st = a.get("levelStatus") or {}
    if st.get("code") != "pendiente" or not _CITES_NUM_RE.search(a.get("title") or ""):
        return
    try:
        age = (now - datetime.fromisoformat(a["date"].replace("Z", "+00:00"))).total_seconds() / 3600
    except (KeyError, ValueError, AttributeError):
        return
    if age > PENDING_HOURS:
        from .severity import STATUS

        label, _, _ = STATUS["no-leido"]
        a["levelStatus"] = {"code": "no-leido", "label": label, "loud": True,
                            "why": f"el aviso cita su número y su nivel sigue sin leerse después de {age:.0f} h "
                                   "(el PDF del COEN no lo dice o la tabla de avisos del SENAMHI no lo trae)"}


def _level_lines(bad: list[dict]) -> str:
    return "; ".join(f"«{a['title'][:110]}» ({a.get('url', '')}): {a['levelStatus']['why']}" for a in bad[:4]) + (
        f"; y {len(bad) - 4} más" if len(bad) > 4 else "")


def _classify_levels(alerts_: list[dict], now: datetime) -> tuple[dict[str, int], dict[tuple[str, str], list[dict]]]:
    """Cuántos avisos hay por razón, y los que abren incidencia agrupados por (fuente, razón)."""
    counts: dict[str, int] = {}
    by: dict[tuple[str, str], list[dict]] = {}
    for a in alerts_:
        _escalate(a, now)
        st = a.get("levelStatus")
        code = st["code"] if st else ("conflicto" if a.get("levelConflict") else None)
        if code:
            counts[code] = counts.get(code, 0) + 1
        if st and st.get("loud"):
            by.setdefault((a["source"], st["code"]), []).append(a)
        if a.get("levelConflict"):
            by.setdefault((a["source"], "conflicto"), []).append(a)
        if (a.get("severity") or {}).get("approx"):
            by.setdefault((a["source"], "aproximado"), []).append(a)
    return counts, by


def _log_conflict(log, src: str, bad: list[dict]) -> None:
    log.add("warning", src.removeprefix("news-"), "parse", "alert-level-conflict",
            f"{len(bad)} aviso(s) con un nivel distinto en el PDF del COEN y en la capa del SENAMHI: "
            + "; ".join(f"«{a['title'][:110]}»: PDF {a['severity']['label']}, capa {a['levelConflict']['label']}"
                        for a in bad[:4])
            + ". El mapa muestra el del PDF y la ficha avisa de la diferencia. Revisar cuál es el vigente "
              "(docs/niveles-de-aviso.md).")


def _log_approx(log, src: str, bad: list[dict]) -> None:
    log.add("warning", src.removeprefix("news-"), "parse", "alert-level-approx",
            f"{len(bad)} aviso(s) con el nivel leído por aproximación (una errata a una letra de la palabra de la "
            "escala): " + "; ".join(f"«{a['title'][:110]}»: «{a['severity']['approx']}» leído como "
                                    f"{a['severity']['label']}" for a in bad[:4])
            + ". El mapa lo muestra y la ficha dice que es una lectura aproximada. Confirmar en la respuesta archivada; "
              "si la fuente adoptó esa grafía, agregarla al vocabulario (enso/severity.py) con su prueba.")


_SPECIAL_LOGS = {"conflicto": _log_conflict, "aproximado": _log_approx}


def audit_levels(alerts_: list[dict], log, now: datetime) -> dict[str, int]:
    """Incidencias por los niveles que no se leyeron: ``alert-level-unread`` (la fuente asigna niveles y el lector
    no encontró este; un campo renombrado o un vocabulario nuevo), ``alert-level-norule`` (una fuente de peligros
    nueva sin regla en ``severity.level_status``), ``alert-level-conflict`` (el PDF del COEN y la capa del
    SENAMHI dan otro nivel al mismo aviso) y ``alert-level-approx`` (el nivel se leyó por aproximación). Devuelve cuántos avisos hay con cada razón (para el informe)."""
    counts, by = _classify_levels(alerts_, now)
    for (src, code), bad in sorted(by.items()):
        if code in _SPECIAL_LOGS:
            _SPECIAL_LOGS[code](log, src, bad)
            continue
        log.add("warning", src.removeprefix("news-"), "parse",
                "alert-level-norule" if code == "sin-regla" else "alert-level-unread",
                f"{len(bad)} aviso(s) de {src.removeprefix('news-')} sin nivel leído, de una fuente que sí asigna "
                f"niveles (o sin regla de niveles): {_level_lines(bad)}. En el mapa figuran «{bad[0]['levelStatus']['label']}»"
                ", no como sin peligro. Qué hacer: comparar el campo del nivel en la respuesta archivada con "
                "enso/severity.py (SCALES, _SEVERITY_BY_FEED, level_status) y seguir docs/niveles-de-aviso.md.")
    return counts


def audit_feed_levels(feed: dict, log, now: datetime) -> dict[str, int]:
    """``audit_levels`` sobre el grupo «alertas» de un ``feed.json`` armado por ``build``."""
    return audit_levels([i for g in feed.get("groups") or [] if g.get("id") == "alertas" for i in g["items"]], log, now)


#: Avisos de pronóstico vigentes o próximos sin nivel ni zonas, como parte del total, desde los que el mapa se ve gris.
GREY_SHARE = 0.5
GREY_MIN = 4


def _live_forecast(a: dict) -> bool:
    return a.get("kind") == "pronostico" and a.get("phaseAtPublication") in ("vigente", "proxima")


#: Sin nivel por diseño (la institución no los asigna: oleaje de la DHN, reportes): grises en el mapa, pero no una falla.
BY_DESIGN = ("sin-escala", "no-aplica")


def _uncoloured(a: dict) -> bool:
    return (not a.get("severity") and not (a.get("detail") or {}).get("zones")
            and (a.get("levelStatus") or {}).get("code") not in BY_DESIGN)


def grey_map(items: list[dict]) -> tuple[int, int, dict[str, int]]:
    """(sin color, total, sin color por razón) de los avisos de pronóstico vigentes o próximos al publicar: los que el
    mapa pinta. Sin color: sin nivel (``severity``) ni zonas por nivel (``detail.zones``), salvo los que no tienen
    escala por diseño (``BY_DESIGN``)."""
    live = [a for a in items if _live_forecast(a)]
    grey = [a for a in live if _uncoloured(a)]
    why: dict[str, int] = {}
    for a in grey:
        code = (a.get("levelStatus") or {}).get("code") or "sin-razon"
        why[code] = why.get(code, 0) + 1
    return len(grey), len(live), why


def audit_grey_map(feed: dict, log) -> None:
    """``alert-map-grey``: la mitad o más de los avisos de pronóstico vigentes o próximos (al menos ``GREY_MIN``) no
    tienen nivel ni zonas, así que el mapa de alertas se ve gris. Cada fuente ya avisa de lo suyo
    (``alert-source-down``, ``senamhi-avisos-unread``…); esta incidencia mira lo que ve quien abre el sitio: en
    diciembre de 2026 cuatro incidencias de fuentes abiertas a la vez dejaron el mapa gris dos días sin que ninguna lo
    dijera (docs/niveles-de-aviso.md)."""
    items = [i for g in feed.get("groups") or [] if g.get("id") == "alertas" for i in g.get("items") or []]
    n, total, why = grey_map(items)
    if total < GREY_MIN or n < GREY_SHARE * total:
        return
    reasons = ", ".join(f"{k} {v}" for k, v in sorted(why.items(), key=lambda x: -x[1]))
    log.add("warning", "alertas", "validate", "alert-map-grey",
            f"{n} de {total} avisos de pronóstico vigentes o próximos no tienen nivel ni zonas: el mapa de alertas se ve "
            f"gris. Razones: {reasons}. Revisar las incidencias abiertas de las fuentes de niveles (capas del SENAMHI en "
            "IDESEP y GEOSINPAD, tabla de avisos del SENAMHI, PDF del COEN) y docs/niveles-de-aviso.md.")


def _brief_places(codes: list[str], confidence: float, method: str) -> list[dict]:
    from .geo import gazetteer

    gz = gazetteer()
    return [{**{k: v for k, v in gz.label(c).items() if k in ("code", "level", "name", "department")},
             "confidence": confidence, "method": method} for c in codes if gz.valid(c)]


def _pdf_of(gz, row: dict, by_aviso: dict[tuple, dict]) -> Optional[dict]:
    """El boletín del COEN del mismo aviso, con los departamentos de su PDF. Para un aviso de la lista del SENAMHI valen si
    la mitad o más están en las regiones de su título (las regiones son aproximadas: el PDF del 432 trae Ica). Si no, el
    boletín habla de otro aviso, y el rojo de la costa dejaba de salir en la costa."""
    a = row.get("aviso") or {}
    src = by_aviso.get((a.get("year"), a.get("num"))) if a else None
    return src if src is not None and _within_title(gz, row, src) else None


def _within_title(gz, row: dict, src: dict) -> bool:
    from .senamhi_avisos import region_departments

    ours = region_departments(row["title"])[0]
    theirs = {str(p.get("code"))[:2] for p in src["geo"]["places"]}
    return row["source"] != DIRECT or not ours or 2 * len(theirs & {_dep_by_name(gz, n) for n in ours}) >= len(theirs)


def _share_places(rows: list[dict]) -> None:
    """Lugares de los avisos meteorológicos del SENAMHI que llegan sin ellos.

    1. El mismo aviso (año y número, de la tabla del SENAMHI) por otro canal: el mensaje de Telegram toma los
       departamentos expuestos que el COEN publica en el PDF de su boletín (``documentos``).
    2. Si ningún canal los trae, los departamentos de las regiones que nombra el aviso («costa norte y
       sierra», ``senamhi_avisos.REGIONS``), con confianza 0,6: el mapa los marca «≈» y la ficha dice de dónde
       salen. Sin región reconocible, el aviso sigue «sin departamento»."""
    from .geo import gazetteer
    from .senamhi_avisos import REGION_CONFIDENCE, region_departments

    gz = gazetteer()
    by_aviso: dict[tuple, dict] = {}
    for r in rows:
        a, g = r.get("aviso"), r.get("geo") or {}
        if a and g.get("places") and r.get("document"):
            by_aviso.setdefault((a.get("year"), a.get("num")), r)
    for r in rows:
        if r.get("kind") != "pronostico" or (r.get("geo") or {}).get("places"):
            continue
        a = r.get("aviso")
        src = _pdf_of(gz, r, by_aviso)
        if src is not None:
            r["geo"] = {**src["geo"], "via": {"url": src["url"], "document": src["document"],
                                              "basis": f"departamentos del boletín del COEN del aviso N° {a['num']}"}}
        elif r["source"] in ("news-senamhi-telegram", DIRECT) or r["source"].startswith("news-indeci-coen"):
            names, phrase = region_departments(f"{r['title']}. {r.get('text') or ''}")
            codes = [c for c in (_dep_by_name(gz, n) for n in names) if c]
            if not codes:
                continue
            r["geo"] = {"scope": "regional" if len(codes) <= 3 else "nacional", "confidence": REGION_CONFIDENCE,
                        "method": "region", "places": _brief_places(codes, REGION_CONFIDENCE, "region"),
                        "reviewed": False,
                        "via": {"basis": f"regiones que nombra el aviso («{phrase}»), no departamentos de la fuente"}}
        else:
            continue
        r["where"] = [p["name"] for p in r["geo"]["places"]][:3]


def places_from_zones(rows: list[dict], now: datetime) -> None:
    """Un aviso con sus zonas (``senamhi_idesep.apply``) nombra los departamentos de esas zonas, los de nivel más alto
    primero, en vez de los de las regiones de su título: el rojo 537 («costa centro y sur») salía con Áncash, Lima y
    Callao al lado, y lo rojo estaba en Arequipa, Moquegua y Tacna. En un aviso de la lista también valen más que los del
    boletín del COEN."""
    from .zonas import active_levels, by_unit

    for r in rows:
        g, ranks = r.get("geo") or {}, by_unit(active_levels(r, now), 2)
        keeps = g.get("places") and g.get("method") not in ("region", "zonas") and r.get("source") != DIRECT
        if not ranks or r.get("kind") != "pronostico" or keeps:
            continue
        codes = sorted(ranks, key=lambda c: (-ranks[c], c))
        r["geo"] = {"scope": "regional" if len(codes) <= 3 else "nacional", "confidence": 1.0, "method": "zonas",
                    "places": _brief_places(codes, 1.0, "zonas"), "reviewed": False,
                    "via": {"basis": "zonas del aviso en los mapas del SENAMHI, las de nivel más alto primero"}}
        r["where"] = [p["name"] for p in r["geo"]["places"]][:3]


def _dep_by_name(gz, name: str):
    hits = gz.find(name, "departamento")
    return hits[0] if len(hits) == 1 else None


def _source_row(f, st: dict, doubt: str) -> dict:
    """``doubt``: respondió, y aun así no se sabe si tiene otro aviso (``rios.sin_leer``)."""
    from .enlaces import home_page

    row = {"id": f.id, "name": f.name, "url": home_page(f), "ok": bool(st.get("ok")) and not doubt,
           "latest": st.get("latest"), "error": st.get("error") or doubt}
    if st.get("formatError"):
        row["formatError"] = True
    if st.get("channel"):  # respondió una copia (Perú, n8n), no la fuente: de cuándo es
        row.update({"channel": st["channel"], "copyAt": st.get("copyAt")})
    return row | _copy_note(st)


def _copy_note(st: dict) -> dict:
    """De quién es la copia que se leyó y de qué día es su aviso; y, si no sirvió ninguna, lo mismo de la que se descartó."""
    from . import respaldos

    late = [r for r in (st, *(st.get("altErrors") or [])) if r.get("copyRejected")]
    return respaldos.fila(max(late, key=lambda r: r.get("noticeDay") or "") if late else st)


def alert_sources(feed_status: Optional[list[dict]], unlisted: Optional[dict] = None, table=None,
                  now: Optional[datetime] = None) -> list[dict]:
    """Si cada fuente de alertas respondió en esta corrida. Sin avisos no quiere decir sin peligro:
    el sitio dice cuáles no respondieron, para que nadie lea su silencio como calma, y cuáles se leyeron
    de una copia de otro recolector (``channel``) y de cuándo es (``copyAt``). ``unlisted``: no ``None`` si la lista de
    avisos del SENAMHI (``table``) no se leyó entera."""
    from .news import FEED_BY_ID

    covers = [(f, st) for st in feed_status or [] if (f := FEED_BY_ID.get(st.get("id") or "")) and f.covers]
    out = [_source_row(f, st, rios.sin_leer(st, now) if now else "") for f, st in covers]
    return out + ([unread_list(table)] if unlisted is not None else [])


def unread_list(table) -> dict:
    """La fila de la lista de avisos del SENAMHI cuando no se leyó o llegó vacía o incompleta (``table``): sin ella faltan
    los avisos que nadie más difunde, y el sitio y el boletín lo dicen junto a las demás fuentes que no respondieron."""
    from .senamhi_idesep import PAGE

    how, why = ("", "no se leyó en esta corrida") if table is None else \
        (" (incompleta)", "no se pudieron leer todos sus avisos") if table.partial() else (" (vacía)", "llegó sin ningún aviso")
    return {"id": DIRECT, "name": f"SENAMHI · Lista de avisos meteorológicos{how}", "url": PAGE, "ok": False, "latest": None,
            "error": why}


def _http_get(url: str, headers: dict) -> tuple[int, bytes]:
    import httpx

    from .fetch import UA, ssl_context

    with httpx.Client(timeout=30, headers={"User-Agent": UA}, verify=ssl_context()) as c:
        r = c.get(url, headers=headers)
        return r.status_code, r.content


def api_table(log=None, now: Optional[datetime] = None, get=None):
    """La tabla de avisos desde la API de interoperabilidad del SENAMHI (``senamhi_api``), si hay clave. Si la hay
    y la API no responde o no se lee, ``senamhi-api-unread`` y la tabla sale de la copia del Perú."""
    from . import senamhi_api

    table, why = senamhi_api.load(get or _http_get, now=now)
    if why and log is not None:
        log.add("warning", "senamhi-api", "fetch", "senamhi-api-unread",
                f"No se pudo leer la API de avisos del SENAMHI ({senamhi_api.BASE}): {why}. El nivel de los avisos "
                "sale de la copia del Perú de su tabla, si la hay, y del GeoServer (IDESEP).")
    return table


def levels_table(relay, log=None, now: Optional[datetime] = None, get=None):
    """La tabla de avisos del SENAMHI que da su nivel a los avisos de Telegram y del COEN: de su API si hay clave
    (``api_table``), si no de la copia del Perú de su página (``senamhi_avisos``), y en ``log`` por qué falta o si
    es vieja: sin ella esos avisos quedan «sin nivel» y nadie lo notaría."""
    from .senamhi_api import from_relay

    api, why = api_table(log, now, get), ""
    if api is None:  # una respuesta en vivo sin avisos vale: es la verdad de hoy, no se cambia por una copia
        api, why = from_relay(relay)
        _warn_stale(api, relay, log, now)
    if api is not None:
        _partial_table(api, log)
        return api
    return _relay_table(relay, log, now, why)


def _relay_table(relay, log, now: Optional[datetime], service_why: str = ""):
    """La tabla de la copia del Perú de la página de avisos, con sus notas y avisos (``levels_table``).
    ``service_why``: por qué tampoco sirvió la copia del servicio de la aplicación (``senamhi_api.from_relay``)."""
    from .senamhi_avisos import STALE_HOURS, URL, load

    table, why = load(relay)
    if log is None or relay is None:
        return table
    fresh = getattr(relay, "age_hours", 0) <= STALE_HOURS  # si toda la copia es vieja, ya avisa «relay-stale»
    if why and fresh:
        # Desde el 17-12-2026 esa página es una aplicación sin filas en el HTML (#193): el nivel y las zonas de esos
        # avisos salen del GeoServer del SENAMHI (``zone_levels``), que avisa ``idesep-unread`` si no los puede leer.
        # Pero sin ella no se ven los avisos que ni Telegram ni el COEN difunden (``direct_avisos``): es una incidencia.
        log.add("warning", "senamhi-avisos", "parse", "senamhi-avisos-unread",
                f"No se pudo usar la tabla de avisos del SENAMHI ({URL}) de la copia del Perú: {why}. "
                f"Tampoco el servicio de la aplicación: {service_why or 'sin copia'}. El nivel de "
                "los avisos del SENAMHI que llegan por Telegram y por el COEN sale de su GeoServer (IDESEP). Los "
                "avisos que ninguno de los dos difunda no se ven en el sitio.")
    if fresh:
        _partial_table(table, log)
    _warn_stale(table, relay, log, now)
    return table


def _warn_stale(table, relay, log, now: Optional[datetime]) -> None:
    """La copia del Perú de la tabla (de la página o del servicio de la aplicación) es de más de 36 h aunque la copia
    del Perú en conjunto sea de esta noche: el recolector conserva 72 h lo último bueno (``senamhi-avisos-stale``)."""
    from .senamhi_avisos import STALE_HOURS

    if log is None or relay is None or table is None or getattr(relay, "age_hours", 0) > STALE_HOURS:
        return
    age = table.age_hours(now)
    if age is not None and age > STALE_HOURS:
        log.add("warning", "senamhi-avisos", "fetch", "senamhi-avisos-stale",
                f"La tabla de avisos del SENAMHI que da el nivel a los avisos es del {table.copy_at} (hace {age:.0f} h): "
                "esta noche el equipo del Perú no la pudo bajar y se usa la copia anterior. Los avisos emitidos "
                "después quedan sin nivel y una cancelación posterior no se ve.")


def _partial_table(table, log) -> None:
    """La tabla se leyó pero llegó vacía o le faltan filas (una etiqueta de nivel nueva, campos ilegibles): esos avisos
    quedarían «sin nivel», o sin verse, sin que la tabla entera fallara, así que se avisa aparte
    (``senamhi-avisos-partial``)."""
    from .senamhi_avisos import URL

    if table is not None and log is not None and not table.complete:
        missing = table.partial() or "todas (llegó sin ningún aviso)"
        log.add("warning", "senamhi-avisos", "parse", "senamhi-avisos-partial",
                f"La tabla de avisos del SENAMHI ({URL}) se leyó ({len(table)} avisos, forma «{table.shape.form}»), "
                f"pero de sus {table.shape.rows} filas faltan: {missing}. Esos avisos quedan «sin nivel» en el mapa y, si "
                "ni Telegram ni el COEN los difunden, solo se ven los que ya estaban en la publicación anterior. "
                "Qué hacer: comparar la escala de la página (AVMET_NIVELES o la columna «Nivel») con "
                "senamhi_avisos.LEVEL_NAME y NO_WARNING, y seguir docs/niveles-de-aviso.md.")


def levels_from(table) -> Optional[dict]:
    """Para el pie del mapa: de qué copia de la tabla del SENAMHI salen los niveles (``archive`` lo agrega la
    publicación, con la copia servida por el sitio)."""
    from .senamhi_api import origin
    from .senamhi_avisos import URL

    if table is None:
        return None
    url = (origin(table) or (URL,))[0]
    return {"source": "senamhi-avisos", "institution": "SENAMHI", "url": url, "copyAt": table.copy_at,
            "avisos": len(table)}


def build(official: dict, series: dict, weekly: Optional[dict], sources: dict, relay=None,
          news_items: Optional[list[dict]] = None, now: Optional[datetime] = None,
          feed_status: Optional[list[dict]] = None, avisos=None, unlisted: Optional[dict] = None) -> dict:
    """``sources``: id → {institution, docs, retrievedAt, channel, status}; ``news_items``: el histórico
    de noticias, del que salen las alertas de las fuentes oficiales de peligros; ``feed_status``: el
    estado de cada feed en esta corrida (``news/feeds.json``); ``avisos``: la tabla de avisos del SENAMHI
    (``levels_table``; sin ella, se lee de ``relay`` sin registrar nada); ``unlisted``: la publicación
    anterior, si la corrida buscó esa lista y no la pudo leer entera (``carried_avisos``, ``unread_list``)."""
    from .senamhi_avisos import from_relay

    table = avisos if avisos is not None else from_relay(relay)
    items: list[dict] = alerts(news_items or [], now, table, unlisted, feed_status) if now else []
    status = alert_sources(feed_status, unlisted, table, now)

    def src(sid: str) -> dict:
        return sources.get(sid) or {}

    e = official.get("enfen") or {}
    if e.get("number"):
        items.append({
            "group": "oficial", "id": "enfen", "source": "enfen-comunicados", "institution": "ENFEN", "kind": "comunicado",
            "title": f"Comunicado oficial N° {e['number']}: {e.get('status', '')}".strip(": "),
            "text": e.get("summary") or "", "date": e.get("issued"), "next": e.get("nextIssue"),
            "url": e.get("documentUrl") or e.get("url"), "stale": bool(e.get("stale")),
            "newerListed": e.get("newerListed"), "channel": e.get("channel"), "level": e.get("level"),
        })
    n = official.get("noaa") or {}
    if n.get("status"):
        items.append({
            "group": "oficial", "id": "noaa", "source": "cpc-ensodisc", "institution": "NOAA / CPC", "kind": "discusión diagnóstica",
            "title": f"ENSO Diagnostic Discussion: {n.get('statusEs') or n['status']}",
            "text": n.get("synopsis") or "", "date": n.get("issued"), "next": n.get("nextIssue"),
            "url": n.get("url"), "stale": bool(n.get("stale")), "channel": n.get("channel"), "level": n.get("level"),
        })

    for region, w in (weekly or {}).items():
        lt = w.get("latest") or {}
        if lt.get("date") is None:
            continue
        s = src("cpc-wksst")
        items.append({
            "group": "mar", "id": f"weekly-{region}", "source": "cpc-wksst", "institution": "NOAA / CPC", "kind": "semanal",
            "title": f"{WEEKLY_LABEL.get(region, region)} semanal (OISST)", "value": lt.get("anom"), "units": "degC",
            "period": lt["date"], "periodKind": "date", "date": lt["date"], "sst": lt.get("sst"),
            "url": s.get("docs"), "channel": s.get("channel"), "stale": False,
        })

    for group, keys in SERIES_GROUPS.items():
        for k in keys:
            meta = series.get(k)
            if not meta or not meta.get("latest"):
                continue
            lt = meta["latest"]
            s = src(meta["source"])
            prev = lt.get("previous") or {}
            items.append({
                "group": group, "id": k, "source": meta["source"], "institution": s.get("institution", ""),
                "kind": meta.get("frequency", ""),
                "title": meta["label"], "value": lt.get("value"), "units": meta.get("units"),
                "period": lt.get("period"), "periodKind": meta.get("periodKind"),
                "date": _period_date(lt.get("period") or ""), "change": prev.get("change"),
                "category": (lt.get("category") or {}).get("short"), "tone": (lt.get("category") or {}).get("tone"),
                "url": s.get("docs"), "channel": s.get("channel"), "stale": bool(lt.get("stale")),
                "retrievedAt": s.get("retrievedAt"),
            })

    if relay is not None:
        for group, ok in sorted(relay.summary.items()):
            if group.startswith("enfen"):
                continue
            items.append({
                "group": "peru", "id": f"relay-{group}", "institution": group.upper(), "kind": "copia diaria",
                "title": f"{group.upper()}: páginas descargadas desde el Perú", "text": f"{ok} respondieron.",
                "date": relay.collected_at[:10], "url": None, "channel": "relay-peru", "stale": relay.age_hours > 36,
            })

    order = {g: i for i, (g, _) in enumerate(GROUPS)}
    items.sort(key=lambda i: (order[i["group"]], -(int((i.get("date") or "0000-00-00").replace("-", "")[:8] or 0))))
    groups = [{"id": g, "label": label, "items": [i for i in items if i["group"] == g]}
              for g, label in GROUPS if any(i["group"] == g for i in items) or (g == "alertas" and status)]
    for g in groups:
        if g["id"] == "alertas":
            g["sources"] = status  # aunque no haya avisos: el grupo dice qué fuentes se consultaron
            if table is not None and any(i.get("aviso") for i in g["items"]):
                g["levelsFrom"] = levels_from(table)
    return {"groups": groups}
