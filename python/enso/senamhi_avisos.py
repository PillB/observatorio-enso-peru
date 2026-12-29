"""Tabla de avisos meteorológicos del SENAMHI: número, fechas y nivel de cada aviso.

Los avisos meteorológicos llegan al sitio por el canal de Telegram del SENAMHI y por el COEN del INDECI,
sin su nivel. La tabla de ``?p=aviso-meteorologico`` lo tiene (columna «Nivel»: AMARILLO, NARANJA o
ROJO), con la emisión, el inicio y el fin de cada aviso. La página ha servido la tabla de dos formas y se
leen las dos:

* hasta el 28 de noviembre de 2026, filas ``<tr>`` ya escritas en el HTML, con el nivel en
  ``<span class="dos|tres|cuatro">`` (avisos desde 2021, 1,3 MB);
* desde el 29 de noviembre de 2026, un ``<tbody>`` vacío que DataTables llena en el navegador con
  ``var AVMET_FILAS = [[estado, id, año, título, número, emisión, inicio, fin, horas, nivel], …]``, y la
  escala en ``var AVMET_NIVELES = {"2": {"etiqueta": "AMARILLO"}, …}`` (avisos desde 2025, 182 kB). El
  nivel se toma de esa escala de la propia página, no de una tabla de números escrita aquí. La página solo responde desde el Perú: el recolector la guarda cada noche en la rama
``data-peru`` y aquí se lee de esa copia (``from_relay``). Un aviso emitido después de la última copia
queda sin nivel hasta la copia siguiente; nunca se le pone uno que la tabla no tenga.

Cada aviso se identifica de dos maneras:

* ``id``: el número interno del enlace de la tabla (``b=29296``), el mismo que cita el mensaje de
  Telegram (``observatorio.senamhi.gob.pe/…/avisos-meteorologicos/29296``, que ``hazardparse``
  resume como «aviso meteorológico 29296»).
* ``num`` y el año: el «Nro.» del aviso (429), que vuelve a 1 cada año y es el que cita el COEN.

Un mensaje de Telegram sin enlace se reconoce solo si una única fila tiene las mismas fechas de inicio
y fin y todas las palabras de su título.

Que falte la tabla no se calla (``load`` dice por qué y ``sourcefeed.levels_table`` lo registra), y la
copia usada se publica en el archivo del sitio: cada nivel enlaza el aviso en el sitio del SENAMHI y esa
copia, porque la página solo responde desde el Perú.
"""

from __future__ import annotations

import html
import json
import re
import unicodedata
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from typing import Optional

from .severity import last_color

URL = "https://www.senamhi.gob.pe/?p=aviso-meteorologico"
#: Una tabla más vieja que esto se avisa: los avisos emitidos después quedan sin nivel y una cancelación
#: posterior no se ve (la copia del Perú es diaria; el recolector conserva hasta 72 h la última buena).
STALE_HOURS = 36
LIMA = timezone(timedelta(hours=-5))
#: Clase del nivel en la tabla → color (``severity.SCALES["senamhi-colores"]``).
LEVEL_CLASS = {"dos": "amarillo", "tres": "naranja", "cuatro": "rojo"}
LEVEL_NAME = {"AMARILLO": "amarillo", "NARANJA": "naranja", "ROJO": "rojo"}
DETAIL = "https://www.senamhi.gob.pe/?p=aviso-meteorologico-vigente&a={year}&b={id}&c=00&d=SENA"
#: Página de un aviso que ya no está vigente (la forma de 2026-11-29 la enlaza así; la de antes, siempre «vigente»).
PAST = "https://www.senamhi.gob.pe/?p=aviso-meteorologico-detalle&a={year}&b={id}&c=00&d=SENA"
#: Etiquetas de la escala de la página que significan «sin aviso»: se omiten sin avisar. Cualquier otra que no
#: esté en ``LEVEL_NAME`` es vocabulario nuevo y se avisa (``Table.unknown``).
NO_WARNING = {"NIVEL 1", "VERDE"}

_ROW_RE = re.compile(r"<tr>(.*?)</tr>", re.S)
_TD_RE = re.compile(r"<td[^>]*>(.*?)</td>", re.S)
_LINK_RE = re.compile(r"[?&]a=(\d{4})&(?:amp;)?b=(\d+)")
_SPAN_RE = re.compile(r'<span class="(\w+)"[^>]*>\s*([A-Za-zÁÉÍÓÚáéíóú]+)')
_TG_ID_RE = re.compile(r"aviso meteorol[óo]gico (\d{3,})", re.I)
_COEN_NUM_RE = re.compile(r"^Aviso meteorol[óo]gico N° (\d+) del SENAMHI", re.I)
_STOP = {"en", "la", "el", "de", "del", "los", "las", "y", "a", "al", "e", "o"}


@dataclass(frozen=True)
class Aviso:
    id: int
    year: int
    num: int
    title: str
    issued: date
    start: date
    end: date
    level: str  # amarillo, naranja o rojo
    cancelled: bool = False
    #: ``False`` si la página dice que ya no está vigente ni emitido (solo la forma con ``AVMET_FILAS`` lo dice).
    current: Optional[bool] = None
    #: Emisión, inicio y fin con su hora (en Lima), si la fuente la da (el servicio de avisos sí; la página, solo el día).
    issued_at: Optional[datetime] = None
    start_at: Optional[datetime] = None
    end_at: Optional[datetime] = None
    #: Su página, si la fuente es la aplicación nueva del SENAMHI (la que enlaza su canal de Telegram).
    page: str = ""

    @property
    def timed(self) -> bool:
        """La fuente dice a qué hora empieza o termina: su vigencia es más exacta que la del texto que lo difunde."""
        return bool(self.start_at or self.end_at)

    @property
    def issued_iso(self) -> str:
        """La emisión como instante ISO: con su hora o, si la fuente solo da el día, el comienzo de ese día en Lima."""
        when = self.issued_at or datetime(self.issued.year, self.issued.month, self.issued.day, tzinfo=LIMA)
        return when.astimezone(timezone.utc).isoformat(timespec="seconds")

    @property
    def headline(self) -> str:
        """Su titular, con la forma que usa el COEN al difundirlo (la que ``news.hazards`` sabe leer)."""
        subject = self.title.lower() if self.title.isupper() else self.title[:1].lower() + self.title[1:]
        return f"Aviso meteorológico N° {self.num} del SENAMHI: {subject}"

    def repeated_by(self, title: str, valid: Optional[dict]) -> bool:
        return repeats(self.headline, (self.start, self.end), title, valid, self.level)

    @property
    def url(self) -> str:
        return self.page or (PAST if self.current is False else DETAIL).format(year=self.year, id=self.id)


def _text(cell: str) -> str:
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", cell))).strip()


def _day(s: str) -> Optional[date]:
    try:
        return date.fromisoformat(s.strip()[:10])
    except ValueError:
        return None


def _fold(s: str) -> str:
    s = "".join(c for c in unicodedata.normalize("NFKD", s) if not unicodedata.combining(c))
    return re.sub(r"[^a-z0-9]+", " ", s.lower())


_ROWS_VAR_RE = re.compile(r"\bvar\s+AVMET_FILAS\s*=\s*")
_LEVELS_VAR_RE = re.compile(r"\bvar\s+AVMET_NIVELES\s*=\s*")
_JSON = json.JSONDecoder()
_CANCELLED_RE = re.compile(r"\(\s*AVISO CANCELADO\s*\)", re.I)


@dataclass
class Shape:
    """Lo que se pudo reconocer de la página, para decir por qué no hay filas o por qué faltan algunas."""
    form: str = "html"  # «html» (filas <tr>) o «script» (AVMET_FILAS)
    rows: int = 0  # filas que la página trae
    unknown: dict = None  # etiqueta de nivel que no está en la escala conocida → filas con ella
    bad: int = 0  # filas con otra forma (campos, fechas o número ilegibles)
    problem: str = ""  # por qué no se pudo leer ninguna fila

    def __post_init__(self):
        self.unknown = self.unknown or {}


def _script_levels(text: str, shape: Shape) -> Optional[dict]:
    m = _LEVELS_VAR_RE.search(text)
    if not m:
        shape.problem = "la página trae AVMET_FILAS pero no AVMET_NIVELES, la escala de sus niveles"
        return None
    try:
        raw = _JSON.raw_decode(text, m.end())[0]
        return {str(k): str(v.get("etiqueta", "")).strip().upper() for k, v in raw.items()}
    except (ValueError, AttributeError) as exc:
        shape.problem = f"AVMET_NIVELES no es la escala esperada ({type(exc).__name__}): {text[m.end():m.end() + 80]}"
        return None


def _script_shape_ok(f) -> bool:
    """``[estado, id, año, título, número, …, nivel]``: id en cifras, año y número enteros, título en texto."""
    return (isinstance(f, list) and len(f) >= 10 and str(f[1]).isdigit() and isinstance(f[2], int)
            and isinstance(f[4], int) and isinstance(f[3], str))


def _level_or_note(key: str, label: str, shape: Shape, known: Optional[str] = None) -> Optional[str]:
    """El color de una etiqueta de la escala de la página; si no la conoce y no es «sin aviso», la anota en
    ``shape.unknown`` (bajo ``key``) para que la incidencia la nombre."""
    level = known or LEVEL_NAME.get(label)
    if level is None and label not in NO_WARNING:
        shape.unknown[key] = shape.unknown.get(key, 0) + 1
    return level


def _script_row(f, labels: dict, shape: Shape) -> Optional[Aviso]:
    """Una fila ``[estado, id, año, título, número, emisión, inicio, fin, horas, nivel]`` de ``AVMET_FILAS``."""
    if not _script_shape_ok(f):
        shape.bad += 1
        return None
    label = labels.get(str(f[9]), "")
    level = _level_or_note(label or f"código {f[9]!r} sin etiqueta", label, shape)
    if level is None:
        return None
    issued, start, end = _day(str(f[5])), _day(str(f[6])), _day(str(f[7]))
    if not (issued and start and end):
        shape.bad += 1
        return None
    title = re.sub(r"\s+", " ", f[3]).strip()
    return Aviso(id=int(f[1]), year=f[2], num=f[4], title=title, issued=issued, start=start, end=end, level=level,
                 cancelled=bool(_CANCELLED_RE.search(title)), current=bool(f[0]))


def _script_rows(text: str, shape: Shape) -> Optional[list[Aviso]]:
    """Las filas de ``AVMET_FILAS`` (forma del 29 de noviembre de 2026), o ``None`` si la página no la usa."""
    m = _ROWS_VAR_RE.search(text)
    if not m:
        return None
    shape.form = "script"
    try:
        # Un literal JSON desde el «[»: no depende de cómo termine la línea (minificado, «];» en un título).
        rows = _JSON.raw_decode(text, m.end())[0]
    except ValueError as exc:
        shape.problem = f"AVMET_FILAS no es una lista JSON ({exc.msg} en la posición {exc.pos})"
        return []
    if not isinstance(rows, list):
        shape.problem = f"AVMET_FILAS no es una lista JSON (es {type(rows).__name__})"
        return []
    shape.rows = len(rows)
    labels = _script_levels(text, shape)
    if labels is None:
        return []
    return [a for a in (_script_row(f, labels, shape) for f in rows) if a is not None]


def describe(body: str | bytes) -> Shape:
    """La forma de la página (``parse`` la llena): qué se reconoció y qué no, para el mensaje de la incidencia."""
    shape = Shape()
    parse(body, shape)
    if not shape.problem and shape.rows == 0:
        text = body.decode("utf-8", errors="replace") if isinstance(body, bytes) else body
        script = re.search(r"\bvar\s+(\w+)\s*=\s*\[\s*\[", text)
        shape.problem = (f"la tabla llega vacía y los datos vienen en otra variable de script ({script.group(1)})"
                         if script else
                         f"no hay filas <tr> de 7 columnas ni AVMET_FILAS ({len(text.encode('utf-8')) // 1024} kB, "
                         f"{text.count('<tr')} <tr>)")
    return shape


def parse(body: str | bytes, shape: Optional[Shape] = None) -> list[Aviso]:
    """Las filas de la tabla con nivel y fechas legibles; las demás se omiten (``shape`` cuenta cuáles y por qué)."""
    text = body.decode("utf-8", errors="replace") if isinstance(body, bytes) else body
    shape = shape if shape is not None else Shape()
    script = _script_rows(text, shape)
    if script is not None:
        return script
    rows = [_html_row(tds, shape) for tds in (_TD_RE.findall(r) for r in _ROW_RE.findall(text)) if len(tds) == 7]
    return [a for a in rows if a is not None]


def _html_ids(tds: list[str]):
    """El enlace del aviso (año e id) y su número, de las dos primeras columnas."""
    return _LINK_RE.search(tds[0]) or _LINK_RE.search(tds[1]), re.match(r"\s*(\d+)", _text(tds[1]))


def _html_row(tds: list[str], shape: Shape) -> Optional[Aviso]:
    """Una fila ``<tr>`` de 7 columnas (forma de la página hasta el 28 de noviembre de 2026)."""
    shape.rows += 1
    link, num = _html_ids(tds)
    span = _SPAN_RE.search(tds[6])
    label = span.group(2).upper() if span else _text(tds[6]).upper()
    level = _level_or_note(label, label or "NIVEL 1", shape, LEVEL_CLASS.get(span.group(1)) if span else None)
    if level is None:
        return None
    issued, start, end = _day(_text(tds[2])), _day(_text(tds[3])), _day(_text(tds[4]))
    if not (link and num and issued and start and end):
        shape.bad += 1
        return None
    title = _text(tds[0])
    return Aviso(id=int(link.group(2)), year=int(link.group(1)), num=int(num.group(1)), title=title,
                 issued=issued, start=start, end=end, level=level, cancelled=bool(_CANCELLED_RE.search(title)))


class Table:
    """Los avisos de la tabla, por ``id`` y por año y número."""

    def __init__(self, avisos: list[Aviso], copy_at: Optional[str] = None, body: bytes = b"",
                 shape: Optional[Shape] = None):
        self.avisos = avisos
        #: Qué filas de la página no se pudieron leer y por qué (``partial`` lo resume para la incidencia).
        self.shape = shape or Shape(rows=len(avisos))
        #: Cuándo bajó la página el recolector del Perú, y la página tal cual (para el archivo del sitio).
        self.copy_at = copy_at
        self.body = body
        self.by_id = {a.id: a for a in avisos}
        self.by_num: dict[tuple[int, int], list[Aviso]] = {}
        for a in avisos:
            self.by_num.setdefault((a.year, a.num), []).append(a)

    def __len__(self) -> int:
        return len(self.avisos)

    def partial(self) -> str:
        """Por qué faltan filas de la tabla («» si se leyeron todas las que tienen un nivel de aviso)."""
        sh = self.shape
        parts = [f"{n} con el nivel «{k}», que no está en la escala conocida (AMARILLO, NARANJA, ROJO)"
                 for k, n in sorted(sh.unknown.items())]
        if sh.bad:
            parts.append(f"{sh.bad} con campos, número o fechas ilegibles")
        return "; ".join(parts)

    @property
    def complete(self) -> bool:
        """Trae avisos y se leyeron todos. Vacía o con filas ilegibles, que falte un aviso no dice que terminó."""
        return bool(self.avisos) and not self.partial()

    def age_hours(self, now: Optional[datetime] = None) -> Optional[float]:
        when = _when(self.copy_at)
        return None if when is None else ((now or datetime.now(timezone.utc)) - when).total_seconds() / 3600

    def in_force(self, level: str, day: date, text: str) -> bool:
        """Hay un aviso de ese nivel que rige ese día, por el peligro y en la región que el texto nombra: sale en el sitio por
        su cuenta."""
        return any(a.level == level and a.start <= day <= a.end and not a.cancelled and a.current is not False
                   and _rain(a.title) == _rain(text) and _same_subject(a.headline, text) for a in self.avisos)

    def find(self, feed_id: str, title: str, summary: str, published: Optional[str],
             valid: Optional[dict] = None) -> Optional[Aviso]:
        """El aviso de la tabla que repite una entrada del canal de Telegram o del COEN (``repeats``), o ``None``."""
        a = self._cited(feed_id, title, summary, published, valid)
        return a if a is not None and a.repeated_by(title, valid) else None

    def is_other(self, feed_id: str, title: str, published: Optional[str], valid: Optional[dict]) -> bool:
        """Un boletín del COEN con el número de un aviso de la tabla y que habla de otro peligro o de otro lugar. Con otros
        días o con un color más alto es el mismo aviso, que la lista aún no trae al día."""
        a = self._cited(feed_id, title, "", published, valid) if coen_number(title) else None
        return a is not None and not _same_subject(a.headline, title)

    def _cited(self, feed_id: str, title: str, summary: str, published: Optional[str],
               valid: Optional[dict]) -> Optional[Aviso]:
        if feed_id == "senamhi-telegram":
            return self._of_telegram(title, summary, valid)
        if feed_id in ("indeci-coen", "indeci-coen-boletines"):
            num, when = coen_number(title), _when(published)
            if num is None or when is None:
                return None
            # El número vuelve a 1 cada año: el aviso con ese número emitido hasta 15 días antes del reporte.
            near = [a for y in (when.year, when.year - 1) for a in self.by_num.get((y, num), [])
                    if timedelta(days=-2) <= when.date() - a.issued <= timedelta(days=15)]
            return near[0] if len(near) == 1 else None
        return None

    def _of_telegram(self, title: str, summary: str, valid: Optional[dict]) -> Optional[Aviso]:
        """El aviso que enlaza el mensaje, si es el que describe; si no enlaza ninguno o enlaza otro, el de sus días y
        palabras. Un enlace a un aviso que no está en la tabla no se reemplaza por otro."""
        page = page_id(f"{title} {summary}")
        linked = self.by_id.get(page) if page is not None else None
        if page is not None and (linked is None or linked.repeated_by(title, valid)):
            return linked
        if title.startswith("Aviso del SENAMHI") and valid and not valid.get("source"):
            return self._by_dates_and_words(title, valid)
        return None

    def _by_dates_and_words(self, title: str, valid: dict) -> Optional[Aviso]:
        days, text, hits = days_of(valid), f" {_fold(title)}", []
        for av in self.avisos:
            if (av.start, av.end) != days:
                continue
            words = [w for w in _fold(re.sub(r"\(.*?\)", " ", av.title)).split() if w not in _STOP]
            # «incremento» e «incrementará», «nevada» y «nevadas»: basta el comienzo de cada palabra.
            if words and all(f" {w[:6]}" in text for w in words):
                hits.append(av)
        return hits[0] if len(hits) == 1 else None


def page_id(text: str) -> Optional[int]:
    """El identificador del aviso que enlaza un mensaje de Telegram («…(aviso meteorológico 29480)»)."""
    m = _TG_ID_RE.search(text or "")
    return int(m.group(1)) if m else None


def coen_number(title: str) -> Optional[int]:
    """El número del aviso que difunde un boletín del COEN («Aviso meteorológico N° 522 del SENAMHI: …»)."""
    m = _COEN_NUM_RE.match(title or "")
    return int(m.group(1)) if m else None


def repeats(headline: str, days: Optional[tuple[date, date]], title: str, valid: Optional[dict], level: str = "") -> bool:
    """Un mensaje (``title``, ``valid``) repite un aviso (``headline``, ``days``, ``level``) si todo lo que dice cabe en él: su
    peligro, sus regiones y departamentos, sus días y su nivel, o no los nombra. Si dice algo más (otra región, un comienzo
    anterior, un fin más tardío aunque lo escriba de otra forma, «aviso rojo» de uno que en la lista es amarillo), es una
    entrada aparte, aunque traiga el número del aviso o enlace su página: así se lee. El 5-11-2026 el canal del SENAMHI
    enlazó la página del aviso 456 (costa y sierra, del 6 al 8, rojo) en el mensaje del 457 (selva, del 8 al 9). De los 141
    mensajes del histórico que citan un aviso de las listas guardadas (25-12-2026) caben 140; el otro habla de la selva y
    enlaza un aviso de la costa y la sierra."""
    # Solo el titular: el resto del texto trae la fecha de emisión, otros avisos, consejos y los departamentos del PDF.
    return (_same_subject(headline, title) and _days_fit(days, valid) and _dates_fit(days, title)
            and not _says_higher(level, title))


def _rain(text: str) -> bool:
    """El texto habla de lluvia. ``news.hazards`` pide «intensas» o «fuertes», y «se registran lluvias» no le dice nada."""
    return bool(re.search("precipitaci|lluvi", _fold(text)))


def _same_subject(headline: str, title: str) -> bool:
    return _same_hazard(headline, title) and _places_fit(headline, title) and _departments_fit(headline, title)


def _same_hazard(headline: str, title: str) -> bool:
    """El titular nombra un peligro del aviso, o alguno de los dos no nombra ninguno conocido («Aviso meteorológico N° 440
    del SENAMHI», a secas)."""
    from .news import hazards

    ours, theirs = ({h for h in hazards(t) if h not in ("enso", "emergencia")} for t in (headline, title))
    return not ours or not theirs or bool(ours & theirs)


def _places_fit(headline: str, title: str) -> bool:
    """Cada región del titular es del aviso, con la misma parte. Una región sin parte («la costa») cabe si el aviso tiene alguna
    de ella: el canal dice «la costa» del aviso de la «costa centro y sur»."""
    ours = regions_named(headline)
    zones = {zone for zone, _ in ours}
    return not ours or all(zone in zones if part is None else (zone, part) in ours for zone, part in _regions_said(title))


def _days_fit(days: Optional[tuple[date, date]], valid: Optional[dict]) -> bool:
    theirs = days_of(valid)
    return theirs is None or (days is not None and days[0] <= theirs[0] and theirs[1] <= days[1])


def _departments_fit(headline: str, title: str) -> bool:
    """Cada departamento que nombra el titular está en las regiones del aviso, o el aviso también lo nombra."""
    regions = regions_named(headline)
    ours = _departments_in(headline) | {d for r in regions for d in (*REGIONS[r], *EDGES.get(r, ()))}
    return not ours or _departments_in(title) <= ours


def _departments_in(text: str) -> set[str]:
    words = f" {_fold(text).strip()} "
    return {name for names in REGIONS.values() for name in names if f" {_fold(name)} " in words}


_MONTH_NAMES = "enero febrero marzo abril mayo junio julio agosto septiembre octubre noviembre diciembre".split()
_MONTHS = {k: n for n, m in enumerate(_MONTH_NAMES, 1) for k in (m, m[:3])} | {"setiembre": 9, "set": 9}
_WEEKDAY = r"(?:lunes |martes |miercoles |jueves |viernes |sabado |domingo )?"
_DAY = r"\d{1,2}(?:o|ro)?"
#: «26 de diciembre», «30 dic», «24 y 26 de diciembre», «del 26 al domingo 28 de diciembre», sobre el texto plegado.
_DATE_RE = re.compile(rf"\b((?:{_DAY} (?:y|e|al|a|hasta el) {_WEEKDAY}){{0,3}}{_DAY}) (?:de )?({'|'.join(sorted(_MONTHS, key=len, reverse=True))})\b")
_SLASH_RE = re.compile(r"\b(\d{1,2})/(\d{1,2})(?:/\d{2,4})?\b")
_BARE_RE = re.compile(rf"\bhasta el {_WEEKDAY}(\d{{1,2}})\b")
_ISSUED_RE = re.compile(rf"\bemitid[oa] (?:el )?{_WEEKDAY}{_DAY} de [a-z]+")
_ISSUED_SLASH_RE = re.compile(r"\bemitid[oa] (?:el )?\d{1,2}/\d{1,2}(?:/\d{2,4})?", re.I)


def _dates_fit(days: Optional[tuple[date, date]], title: str) -> bool:
    """Cada fecha escrita en el titular («hasta el 31 de diciembre», «el miércoles 30 de diciembre», «31/12») es un día del
    aviso. ``valid`` solo trae la forma «del 26 al 28 de diciembre»."""
    text = _ISSUED_RE.sub(" ", _fold(title).replace("primero de", "1 de"))
    ours = _calendar(*days) if days else set()
    return _dates_said(text, _ISSUED_SLASH_RE.sub(" ", title)) <= ours and {int(d) for d in _BARE_RE.findall(text)} <= {d for d, _ in ours}


def _dates_said(text: str, raw: str) -> set[tuple[int, int]]:
    """(día, mes) de cada fecha de un texto plegado y, con la forma «31/12», del original."""
    said = {(int(d), _MONTHS[m]) for ds, m in _DATE_RE.findall(text) for d in re.findall(r"\d+", ds)}
    return said | {(int(d), int(m)) for d, m in _SLASH_RE.findall(raw) if 0 < int(m) <= 12}


def _calendar(first: date, last: date) -> set[tuple[int, int]]:
    """(día, mes) de cada día del aviso; ninguno dura más de un mes."""
    each = (first + timedelta(days=k) for k in range(min((last - first).days, 31) + 1))
    return {(d.day, d.month) for d in each}


_COLOR_RE = re.compile(r"(?<!mar )\b(amarill[oa]|naranja|roj[oa])s?\b")
_COLOR_RANK = {"am": 1, "na": 2, "ro": 3}


def _says_higher(level: str, title: str) -> bool:
    """El titular dice un color más alto que el de la lista: la lista es una copia de hace horas, y pudo subir. De «baja de
    rojo a naranja» cuenta el segundo."""
    said = [_COLOR_RANK[c[:2]] for c in _COLOR_RE.findall(last_color(_fold(title)))]
    return bool(said) and max(said) > _COLOR_RANK.get(_fold(level)[:2], 3)


def whole_valid(row: dict) -> Optional[dict]:
    """La vigencia que dio el SENAMHI, con los días que después cerró (``avisos_cerrados``): la que traen los mensajes que repiten
    el aviso, y la de todos sus mapas."""
    return (row.get("original") or row).get("valid")


def days_of(valid: Optional[dict]) -> Optional[tuple[date, date]]:
    """Primer y último día de una vigencia, en Lima; ``None`` si no los dice."""
    start, end = _when((valid or {}).get("from")), _when((valid or {}).get("until"))
    return (start.astimezone(LIMA).date(), end.astimezone(LIMA).date()) if start and end else None


def _when(s: Optional[str]) -> Optional[datetime]:
    if not s:
        return None
    try:
        d = datetime.fromisoformat(s.replace("Z", "+00:00"))
    except ValueError:
        return None
    return d if d.tzinfo else d.replace(tzinfo=timezone.utc)


def load(relay) -> tuple[Optional[Table], str]:
    """La tabla de la última copia del recolector del Perú y, si no hay tabla que usar, por qué («» sin copia
    del Perú: de eso ya avisa ``observatory.load_relay``)."""
    if relay is None:
        return None, ""
    try:
        r = relay.get(URL)
    except Exception as exc:  # noqa: BLE001 — sin tabla, los avisos quedan con lo que diga su texto
        return None, f"no se pudo leer la copia ({type(exc).__name__}: {exc})"[:200]
    if r is None:
        return None, "la copia del Perú no la trae (no respondió, pidió verificación o tiene más de 7 días)"
    shape = Shape()
    try:
        avisos = parse(r.body, shape)
    except Exception as exc:  # noqa: BLE001
        return None, f"no se pudo leer la página ({type(exc).__name__}: {exc})"[:200]
    if not avisos:
        detail = shape.problem or describe(r.body).problem or (
            f"{shape.rows} filas ({shape.form}) y ninguna con nivel y fechas legibles: {Table([], shape=shape).partial()}")
        return None, ("la página no trae filas de avisos legibles: puede haber cambiado de formato o haber "
                      f"respondido una página de mantenimiento ({detail})")
    return Table(avisos, getattr(r, "archived_at", None), r.body, shape), ""


def from_relay(relay) -> Optional[Table]:
    """La tabla de la última copia del recolector del Perú, o ``None`` si no hay copia legible."""
    return load(relay)[0]


# ---------------------------------------------------------------------------
# Regiones que nombran los avisos («costa norte y sierra», «selva centro y sur»)
# ---------------------------------------------------------------------------
#: Departamentos de cada región en que el SENAMHI divide sus avisos. Es una aproximación: el aviso no dice en
#: qué departamentos de la región, y un departamento andino está en la costa, la sierra y a veces la selva.
#: Solo se usa si no hay nada mejor (el PDF del COEN con los departamentos expuestos, ``documentos``), y el
#: mapa lo marca «≈» (confianza ``REGION_CONFIDENCE``). Validado con los departamentos expuestos de los avisos
#: 432, 435 y 440 de 2026 (``tests/test_documentos.py``).
REGIONS = {
    ("costa", "norte"): ("Tumbes", "Piura", "Lambayeque", "La Libertad"),
    ("costa", "centro"): ("Áncash", "Lima", "Callao", "Ica"),
    ("costa", "sur"): ("Arequipa", "Moquegua", "Tacna"),
    ("sierra", "norte"): ("Piura", "Lambayeque", "Cajamarca", "La Libertad", "Amazonas"),
    ("sierra", "centro"): ("Áncash", "Huánuco", "Pasco", "Junín", "Lima", "Huancavelica"),
    ("sierra", "sur"): ("Ayacucho", "Apurímac", "Cusco", "Arequipa", "Moquegua", "Tacna", "Puno"),
    ("selva", "norte"): ("Amazonas", "Loreto", "San Martín", "Cajamarca"),
    ("selva", "centro"): ("Huánuco", "Pasco", "Junín", "Ucayali"),
    ("selva", "sur"): ("Cusco", "Madre de Dios", "Puno"),
}
#: Departamentos del borde de una región, que ``REGIONS`` no trae y que el PDF de un aviso real nombró: Ica (432, «sierra»),
#: San Martín (435, «sierra») y Ayacucho (439, «selva centro y sur»); e Ica en la «costa sur» y Ayacucho en la «sierra
#: centro», que son sus vecinas. Solo sirven para no tomar por otro aviso al mensaje que los nombra.
EDGES = {("costa", "sur"): ("Ica",), ("sierra", "norte"): ("San Martín",), ("sierra", "centro"): ("Ica", "Ayacucho"),
         ("selva", "sur"): ("Ayacucho",)}
REGION_CONFIDENCE = 0.6
_ZONE = {"costa": "costa", "litoral": "costa", "sierra": "sierra", "andes": "sierra", "altoandina": "sierra",
         "altoandinas": "sierra", "selva": "selva", "amazonia": "selva", "amazonica": "selva"}
_PART = {"norte": "norte", "centro": "centro", "sur": "sur", "nororiental": "norte", "central": "centro"}
_GLUE = {"y", "e", "la", "el", "los", "las", "del", "de", "zonas", "zona", ","}


def regions_named(text: str) -> list[tuple[str, str]]:
    """Las regiones que nombra el texto de un aviso. «costa y sierra norte y centro» → costa y sierra, norte y
    centro; «costa norte y sierra» → costa norte y toda la sierra."""
    out: list[tuple[str, str]] = []
    for zone, said in _regions_said(text):
        out += [(zone, p) for p in ([said] if said else ["norte", "centro", "sur"]) if (zone, p) not in out]
    return out


def _regions_said(text: str) -> list[tuple[str, Optional[str]]]:
    """(región, parte) de cada una que nombra el texto, o (región, ``None``) si no dice qué parte."""
    words = re.findall(r"[a-z]+|,", _fold(text).replace(",", " , "))
    out: list[tuple[str, Optional[str]]] = []
    pending: list[str] = []
    parts: list[str] = []

    def close():
        for z in pending:
            out.extend((z, p) for p in parts or [None])

    run = False
    for w in words:
        if w in _ZONE:
            if parts:  # «costa norte y sierra»: la costa ya tiene sus partes
                close()
                pending, parts = [], []
            pending.append(_ZONE[w])
            run = True
        elif w in _PART and run:
            parts.append(_PART[w])
        elif w in _GLUE and run:
            continue
        elif run:
            close()
            pending, parts, run = [], [], False
    close()
    return out


def region_departments(text: str) -> tuple[list[str], str]:
    """Nombres de los departamentos de las regiones que nombra el texto, y la frase que las nombra."""
    regions = regions_named(text)
    names = list(dict.fromkeys(d for r in regions for d in REGIONS.get(r, ())))
    m = re.search(r"\b(?:en (?:la|el|los|las) )?(?:costa|sierra|selva|litoral|zonas altoandinas|andes)\b[^.;:()]{0,60}", text, re.I)
    return names, (m.group(0).strip() if m else "")
