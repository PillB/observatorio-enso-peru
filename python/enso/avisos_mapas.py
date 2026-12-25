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
from typing import Iterator, Optional

from .senamhi_avisos import LIMA, Aviso, Table
from .senamhi_idesep import ACTIVE, PAGE, Reader, aviso_number

#: Código del fenómeno de los mapas → cómo nombrarlo. El 5 es la temperatura, y no dice si sube o baja.
FEN = {"1": "precipitaciones", "2": "lluvia", "3": "llovizna", "5": "cambio de temperatura", "10": "viento"}
COLORS = {1: "amarillo", 2: "naranja", 3: "rojo"}
#: Cuántos números seguidos sin mapas bastan para dejar de preguntar: el SENAMHI salta alguno.
GAP = 3
#: Tope de números nuevos por corrida (en una noche salieron cuatro).
MAX_NEW = 20
#: Sin la lista, o con filas ilegibles, cuántos números antes del último se miran también: puede faltar uno intermedio.
BACK = 8
TEXT = ("Leído de los mapas de avisos del SENAMHI. Su lista de avisos, que se copia cada noche, aún no lo trae: el título "
        "completo sale cuando llegue.")


def add(items: list[dict], reader: Reader, borrowed: dict[str, int], table: Optional[Table], now: datetime) -> list[dict]:
    """Las entradas de los avisos vigentes o por empezar que tienen mapas y que nadie trae todavía (``items``: los avisos ya
    reunidos; ``borrowed``: el número que se halló a los mensajes de Telegram)."""
    known = {n for a in items if (n := _shown(a, borrowed))}
    found = (_from_maps(num, year, reader) for year, num in _unlisted(known, reader, table, now))
    rows = [_row(a, now) for a in found if a is not None]
    return [r for r in rows if r["phaseAtPublication"] in ACTIVE]


def _shown(a: dict, borrowed: dict[str, int]) -> Optional[int]:
    """El número del aviso que es la entrada, si el aviso no terminó según ella."""
    ok = a.get("kind") == "pronostico" and a.get("phaseAtPublication") in ACTIVE
    return (aviso_number(a) or borrowed.get(a.get("id") or "")) if ok else None


def _unlisted(known: set[int], reader: Reader, table: Optional[Table], now: datetime) -> Iterator[tuple[int, int]]:
    """(año, número) de cada aviso con mapas que ni la lista ni ``known`` traen."""
    this_year = now.astimezone(LIMA).year
    listed = {(a.year, a.num) for a in (table.avisos if table is not None else [])}
    year, last = max(listed, default=(this_year, max(known, default=0)))
    if not last:
        return  # sin ningún número conocido no se sabe por dónde empezar
    whole = table is not None and table.complete
    yield from _run(year, last + 1 if whole else max(1, last - BACK), known | {n for y, n in listed if y == year}, reader)
    if year < this_year:  # el número vuelve a 1 cada año
        yield from _run(this_year, 1, known, reader)


def _run(year: int, first: int, known: set[int], reader: Reader) -> Iterator[tuple[int, int]]:
    """Los números desde ``first`` que tienen mapas, hasta ``GAP`` seguidos sin ellos después del último conocido."""
    missing, last = 0, max(known, default=0)
    for num in range(first, first + MAX_NEW):
        if num in known:
            continue
        maps = reader.maps_for(num, year)[0]
        missing = 0 if maps or num < last else missing + 1
        if maps:
            yield year, num
        if missing >= GAP:
            return


def _span(maps: list[dict]) -> Optional[tuple[datetime, datetime]]:
    """El inicio del primer mapa y el fin del último, o ``None`` si no los dicen."""
    starts, ends = [m["from"] for m in maps if m["from"]], [m["until"] for m in maps if m["until"]]
    return (min(starts), max(ends)) if starts and ends else None


def _from_maps(num: int, year: int, reader: Reader) -> Optional[Aviso]:
    """El aviso que describen sus mapas, o ``None`` si no dan zonas de aviso o les falta el inicio o el fin."""
    maps = reader.maps_for(num, year)[0]
    top, span = max((r for m in maps for r in m["ranks"]), default=0), _span(maps)
    if top not in COLORS or span is None:
        return None
    start, end = (d.astimezone(LIMA) for d in span)
    return Aviso(id=num, year=year, num=num, title=FEN.get(maps[0]["fen"], "aviso sin título todavía"),
                 issued=maps[0]["issued"] or start.date() - timedelta(days=1), start=start.date(), end=end.date(),
                 level=COLORS[top], start_at=start, end_at=end, page=PAGE)


def _row(a: Aviso, now: datetime) -> dict:
    from .sourcefeed import _direct_row

    row = _direct_row(a, now, Table([]))
    row.pop("channel", None)
    where = f"los mapas del aviso N° {a.num}-{a.year} en el GeoServer del SENAMHI (IDESEP)"
    row["severity"]["basis"], row["valid"]["basis"] = f"nivel más alto de {where}", f"inicio y fin de {where}"
    return {**row, "text": TEXT, "fromMaps": True}


def carried(before: Optional[dict], items: list[dict], borrowed: dict[str, int], table: Optional[Table], now: datetime) -> list[dict]:
    """Los que la publicación anterior tomó de los mapas y siguen vigentes, si esta vez el GeoServer no respondió: un aviso rojo
    no desaparece porque un servidor falle una hora."""
    from .sourcefeed import carried_avisos

    known = {n for a in items if (n := _shown(a, borrowed))}
    return [r for r in carried_avisos(before, now, table) if r.get("fromMaps") and r["aviso"]["num"] not in known]
