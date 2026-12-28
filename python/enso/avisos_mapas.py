"""Avisos meteorológicos del SENAMHI que ya tienen mapas y que la lista copiada anoche todavía no trae.

La lista de avisos del SENAMHI solo responde desde el Perú, y el recolector la copia una vez cada noche. Un aviso emitido a la
mañana siguiente no se veía hasta la noche, salvo que Telegram o el COEN lo difundieran: de los nueve avisos del 25 de
diciembre de 2026, siete no los había repetido nadie. Los mapas de cada aviso están en el GeoServer del SENAMHI
(``senamhi_idesep``), que sí responde desde fuera del Perú. Aquí se le pregunta por los números que siguen al último conocido.

Los mapas traen el número, el nivel, las zonas, los días y la fecha de emisión, pero no el título: la entrada dice el fenómeno
de su código (``FEN``) y de dónde salió. Cuando la lista lo trae, su entrada reemplaza a esta (el mismo año y número).
"""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Callable, Iterable, Iterator, Optional

from .senamhi_avisos import LIMA, Aviso, Table, whole_valid
from .senamhi_idesep import ACTIVE, MAX_MAPS, PAGE, Reader, aviso_number, same_days

Key = tuple[int, int]
#: Código del fenómeno de los mapas → cómo nombrarlo y su peligro. El 5 es la temperatura, y no dice si sube o baja.
FEN = {"1": ("precipitaciones", ["lluvias"]), "2": ("lluvia", ["lluvias"]), "3": ("llovizna", []),
       "5": ("cambio de temperatura", []), "10": ("viento", ["viento"])}
UNKNOWN: tuple[str, list[str]] = ("aviso sin título todavía", [])
COLORS = {1: "amarillo", 2: "naranja", 3: "rojo"}
#: Cuántos números seguidos sin mapas bastan para dejar de preguntar: el SENAMHI salta alguno.
GAP = 3
#: Tope de números nuevos por corrida (en una noche salieron cuatro).
MAX_NEW = 20
#: Sin la lista, o con filas ilegibles, cuántos números antes del último se miran también: puede faltar uno intermedio.
BACK = 8
#: En enero, un número mayor que este es del año anterior: el SENAMHI emite unos 45 por mes y vuelve a 1 cada año.
JANUARY_MAX = 100
TEXT = ("Leído de los mapas de avisos del SENAMHI. Su lista de avisos, que se copia cada noche, aún no lo trae: el título "
        "completo sale cuando llegue.")


def add(items: list[dict], reader: Reader, borrowed: dict[str, int], table: Optional[Table], now: datetime,
        before: Callable[[], Optional[dict]]) -> list[dict]:
    """``items`` (los avisos ya reunidos) con los vigentes o por empezar que tienen mapas y nadie más trae. ``borrowed``: el
    número que se halló a los mensajes de Telegram. ``before``: la publicación anterior, que solo se pide si unos mapas no se
    pudieron leer: el aviso que ya estaba se conserva, porque un servidor que falla no dice que terminó."""
    from .sourcefeed import fold_copies

    mine = _mine(items)  # los que conservó una corrida sin la lista: se leen de nuevo
    rest = [r for r in items if not r.get("fromMaps")]
    known, last = _numbering(rest, reader, borrowed, table, now)
    whole = table is not None and table.complete
    rows = _read_all([*_scan(known, last, reader, whole, now), *mine], known, reader, now)
    if None in rows.values():
        mine = {**_published(before(), table, now), **mine}
        rows |= _read_all([k for k in mine if k not in rows], known, reader, now)
    new = list(filter(None, (_kept(k, mine, reader, now) if r is None else r for k, r in rows.items())))
    rest = fold_copies(new, rest)
    _places_of_copies(new, items)
    return [*new, *rest]


def _mine(rows: Iterable[dict]) -> dict[Key, dict]:
    return {_key(r): r for r in rows if r.get("fromMaps")}


def _numbering(rest: list[dict], reader: Reader, borrowed: dict[str, int], table: Optional[Table], now: datetime) -> tuple[set[Key], Key]:
    """Los avisos que ya se ven, y el último número que se sabe que existe (0 si ninguno): el de la lista o, sin ella, el mayor
    que alguien nombra."""
    listed = {(a.year, a.num) for a in (table.avisos if table is not None else [])}
    known = listed | set(filter(None, (_shown(a, borrowed, reader) for a in rest)))
    cited = set(filter(None, (_cited(a, borrowed, now) for a in rest)))
    return known, max(listed or known | cited, default=(now.astimezone(LIMA).year, 0))


def _read_all(keys: Iterable[Key], known: set[Key], reader: Reader, now: datetime) -> dict[Key, Optional[dict]]:
    return {k: _read(k, reader, now) for k in dict.fromkeys(keys) if k not in known}


def _kept(key: Key, mine: dict[Key, dict], reader: Reader, now: datetime) -> Optional[dict]:
    """El aviso cuyos mapas no se pudieron leer enteros. Si solo faltó un dibujo, vale el nivel y los días de hoy: con las
    zonas de la publicación anterior si nada cambió o, si cambió, en los departamentos que ella decía."""
    old, row = mine.get(key), _read(key, reader, now, zones=False)
    if not old or not row:
        return row if row is not None else old
    drawn = ["detail", "original"] if _unchanged(old, row) else []
    return {**row, **{f: old[f] for f in ("geo", "where", *drawn) if old.get(f)}}


def _unchanged(old: dict, row: dict) -> bool:
    """El mismo nivel y los mismos días, sin contar los que el SENAMHI cerró después."""
    days = whole_valid(old) or {}
    return (old.get("severity") or {}).get("rank") == row["severity"]["rank"] and all(days.get(k) == row["valid"][k] for k in ("from", "until"))


def _places_of_copies(new: list[dict], items: list[dict]) -> None:
    """Un aviso sin zonas toma los departamentos del boletín que lo repite: sin lugar no lo ve quien está ahí."""
    told = {i["id"]: i["geo"] for i in items if _has_places(i)}
    for r in new:
        geo = next((told[c["id"]] for c in r.get("copies", []) if c["id"] in told), None)
        if geo and not r.get("detail") and not _has_places(r):
            r["geo"], r["where"] = geo, [p["name"] for p in geo["places"]][:3]


def _has_places(row: dict) -> bool:
    return bool((row.get("geo") or {}).get("places"))


def _key(row: dict) -> Key:
    return row["aviso"]["year"], row["aviso"]["num"]


def _shown(a: dict, borrowed: dict[str, int], reader: Reader) -> Optional[Key]:
    """El año y el número del aviso que es la entrada, si no terminó y es de la lista o toma el nivel y las zonas de sus mapas.
    Un boletín sin días, o con otros, no los toma: no alcanza para mostrar el aviso."""
    from .sourcefeed import DIRECT

    if a.get("source") == DIRECT:
        return _key(a)
    num = _num(a, borrowed)
    # Las zonas solo las toma un pronóstico vigente o por empezar (``senamhi_idesep._apply_one``).
    hit = reader.locate(num, a) if num and (a.get("detail") or {}).get("zones") else None
    return (hit[0], num) if hit and same_days(hit[1], a["valid"]) else None


def _num(a: dict, borrowed: dict[str, int]) -> int:
    return aviso_number(a) or borrowed.get(a.get("id") or "") or 0


def _cited(a: dict, borrowed: dict[str, int], now: datetime) -> Optional[Key]:
    """El número que alguien nombra, aunque no alcance para mostrar el aviso: dice por dónde va la numeración."""
    num = _num(a, borrowed)
    return ((a.get("aviso") or {}).get("year") or _year_of(num, now), num) if num else None


def _year_of(num: int, now: datetime) -> int:
    today = now.astimezone(LIMA)
    return today.year - (today.month == 1 and num > JANUARY_MAX)


def _scan(known: set[Key], anchor: Key, reader: Reader, whole: bool, now: datetime) -> Iterator[Key]:
    """Los avisos con mapas, o con mapas ilegibles, que ni la lista ni los mensajes traen, después de ``anchor``."""
    this_year, (year, last) = now.astimezone(LIMA).year, anchor
    if last:  # sin ningún número conocido no se sabe por dónde empezar
        yield from _run(year, last + 1 if whole else max(1, last - BACK), known, reader, last)
    if last and year < this_year:
        yield from _run(this_year, 1, known, reader, 0)


def _run(year: int, first: int, known: set[Key], reader: Reader, last: int) -> Iterator[Key]:
    """Los números desde ``first`` que tienen mapas, hasta ``GAP`` seguidos sin ellos después del ``last``."""
    missing, last = 0, max([last, *(n for y, n in known if y == year)])
    for num in range(first, first + MAX_NEW):
        if (year, num) in known:
            continue
        maps = reader.maps_for(num, year)[0]
        if maps or reader.failed(num, year):
            yield year, num
        missing = 0 if maps or num < last else missing + 1
        if missing >= GAP:
            return


def _read(key: Key, reader: Reader, now: datetime, zones: bool = True) -> Optional[dict]:
    """La entrada del aviso según sus mapas, ``{}`` si no hay un aviso que publicar o ``None`` si no se pudieron leer (con
    ``zones``, tampoco el dibujo de un día)."""
    year, num = key
    maps = reader.maps_for(num, year)[0]
    if reader.failed(num, year):
        return None
    a = _aviso(num, year, maps)
    row = _row(a, maps[0]["fen"], now) if a else {}
    if not row or row["phaseAtPublication"] not in ACTIVE:
        return {}  # se mira antes que el dibujo, que es lo que más pesa: de los que ya terminaron no se pide
    drawn = not zones or all(reader.zones_for(num, year, m["k"]) is not None for m in maps if any(m["ranks"]))
    return row if drawn else None


def _span(maps: list[dict], year: int) -> Optional[tuple[datetime, datetime]]:
    """El inicio del primer mapa y el fin del último, o ``None`` si faltan o no pueden ser los de un aviso de ese año."""
    starts, ends = [m["from"] for m in maps if m["from"]], [m["until"] for m in maps if m["until"]]
    if not starts or not ends:
        return None
    start, end = min(starts), max(ends)
    ok = start.year in (year, year + 1) and timedelta(0) < end - start <= timedelta(days=MAX_MAPS + 1)
    return (start.astimezone(LIMA), end.astimezone(LIMA)) if ok else None


def _aviso(num: int, year: int, maps: list[dict]) -> Optional[Aviso]:
    """El aviso que describen sus mapas, o ``None`` si no dan zonas de aviso o no dicen bien sus días."""
    top, span = max((r for m in maps for r in m["ranks"]), default=0), _span(maps, year)
    if top not in COLORS or span is None:
        return None
    (start, end), said = span, maps[0]["issued"]
    issued = said if said and timedelta(0) <= start.date() - said <= timedelta(days=15) else start.date() - timedelta(days=1)
    return Aviso(id=num, year=year, num=num, title=FEN.get(maps[0]["fen"], UNKNOWN)[0], issued=issued, start=start.date(),
                 end=end.date(), level=COLORS[top], start_at=start, end_at=end, page=PAGE)


def _row(a: Aviso, fen: str, now: datetime) -> dict:
    from .sourcefeed import _direct_row

    row = _direct_row(a, now, Table([]))
    row.pop("channel", None)
    where = f"los mapas del aviso N° {a.num}-{a.year} en el GeoServer del SENAMHI (IDESEP)"
    row["severity"]["basis"], row["valid"]["basis"] = f"nivel más alto de {where}", f"inicio y fin de {where}"
    return {**row, "text": TEXT, "hazards": FEN.get(fen, UNKNOWN)[1], "fromMaps": True}


def _published(before: Optional[dict], table: Optional[Table], now: datetime) -> dict[Key, dict]:
    """Los que la publicación anterior tomó de los mapas, siguen vigentes y la lista no trae."""
    from .sourcefeed import carried_avisos

    return _mine(carried_avisos(before if isinstance(before, dict) else {}, now, table))
