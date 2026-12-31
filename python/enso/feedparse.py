"""Lector tolerante de feeds: RSS 2.0/0.9x, RSS 1.0 (RDF), Atom y JSON Feed.

Los medios regionales publican feeds con defectos frecuentes: BOM o avisos
de PHP antes del XML, codificación declarada distinta de la real, entidades
HTML (``&nbsp;``) que el XML no define, ``&`` sin escapar, caracteres de
control, feeds cortados a la mitad, enlaces relativos, fechas en castellano
o sin zona horaria. ``parse`` repara lo que se puede reparar sin adivinar,
anota cada reparación en ``repairs`` y devuelve las entradas en un formato
único (título, enlace absoluto, fecha UTC, resumen, medio, categorías).

Lo que no se repara: un documento que declara entidades XML (riesgo de
expansión), una página HTML en lugar de un feed y un feed sin entradas
legibles. Esos casos levantan ``FeedError``.
"""

from __future__ import annotations

import codecs
import html
import json
import re
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from html.entities import html5
from typing import Optional
from urllib.parse import urljoin
from xml.etree import ElementTree as ET

from .textnorm import MORE, fit_text

MAX_FEED_BYTES = 5_000_000
#: Largo de un resumen publicado (600 de texto, y lo que ocupa decir que sigue: de él salen los peligros y los lugares), y el
#: de uno que otro lector vuelve a leer antes de recortarlo (``hazardparse.parse_coen``).
SUMMARY_MAX, SUMMARY_FULL = 601 + len(MORE), 4000
LIMA = timezone(timedelta(hours=-5))  # el Perú no usa horario de verano

ATOM = "{http://www.w3.org/2005/Atom}"
TAG_RE = re.compile(r"<[^>]+>")


class FeedError(ValueError):
    pass


@dataclass
class Parsed:
    format: str
    items: list[dict]
    repairs: list[str] = field(default_factory=list)
    title: str = ""
    link: str = ""
    #: Entradas que el lector reconoce por su forma (un reporte del COEN) pero no pudo leer: se publican con el
    #: titular limpio y el estado del feed lo dice (``unreadTitles``, incidencia ``feed-titles-unread``).
    unread: list[str] = field(default_factory=list)
    #: Las fechas de todo lo que traía el feed, también lo que el lector descarta (COEN: accidentes, simulacros): dicen
    #: qué tramo cubre la respuesta, aunque ninguna de sus entradas interese.
    dates: list[str] = field(default_factory=list)


#: Coletillas que WordPress y otros gestores agregan al final del resumen.
_BOILER_RE = re.compile(
    r"\s*(?:La entrada .{1,300}? se public[oó] primero en .{1,150}?|The post .{1,300}? appeared first on .{1,150}?|"
    r"\[(?:…|\.\.\.)\]|(?:Leer|Lee|Ver) m[aá]s\W*|Seguir leyendo\W*|Continue reading\W*|Read more\W*)\.?\s*$", re.S | re.I)


def clean_text(text: Optional[str], limit: int = 600) -> str:
    """El texto sin etiquetas ni espacios de más, cortado en ``limit``: para un campo, un titular o un texto que se vuelve a
    leer. El que lee una persona sale de ``clean_summary``, que dice si no entró completo."""
    text = html.unescape(TAG_RE.sub(" ", html.unescape(text or "")))
    return re.sub(r"\s+", " ", text).strip()[:limit]


def _boiler(m: re.Match) -> str:
    """Una coletilla se quita; «[…]» dice que el feed trae el texto recortado y queda como «…»."""
    if not m.start() or "[" not in m.group(0)[:2]:
        return ""
    return " …" if m.string[m.start() - 1] in ".!?" else "…"


def clean_summary(text: Optional[str], limit: int = SUMMARY_MAX, tail: str = "") -> str:
    """Resumen que lee una persona: sin etiquetas ni coletillas («La entrada … se publicó primero en …», «Leer más») y, si no
    entra en ``limit``, recortado por una oración o una palabra entera y con «… (sigue en la fuente)» (``textnorm.fit_text``)."""
    text = clean_text(text, SUMMARY_FULL)
    for _ in range(3):
        text, n = _BOILER_RE.subn(_boiler, text)
        if not n:
            break
    return fit_text(text, limit, tail)


# --- Fechas --------------------------------------------------------------------

_ES_MONTHS = {
    "enero": "Jan", "ene": "Jan", "febrero": "Feb", "feb": "Feb", "marzo": "Mar", "mar": "Mar",
    "abril": "Apr", "abr": "Apr", "mayo": "May", "may": "May", "junio": "Jun", "jun": "Jun",
    "julio": "Jul", "jul": "Jul", "agosto": "Aug", "ago": "Aug", "septiembre": "Sep", "setiembre": "Sep",
    "sep": "Sep", "set": "Sep", "sept": "Sep", "octubre": "Oct", "oct": "Oct", "noviembre": "Nov",
    "nov": "Nov", "diciembre": "Dec", "dic": "Dec",
}
_MONTH_NUM = {m: i for i, m in enumerate(
    ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"], 1)}
_TZ_ABBR = {"PET": "-0500", "COT": "-0500", "ECT": "-0500", "BOT": "-0400", "CLT": "-0400", "CLST": "-0300",
            "ART": "-0300", "BRT": "-0300", "UYT": "-0300", "VET": "-0400", "CST": "-0600", "MST": "-0700",
            "UTC": "+0000", "Z": "+0000"}
_DOW_RE = re.compile(r"^\s*[A-Za-zéáÉÁ]{2,10}\.?,\s*")
_ES_LONG_RE = re.compile(
    r"(\d{1,2})\s+de\s+([a-záé]+)\s+(?:de|del)\s+(\d{4})(?:[^\d]{1,12}(\d{1,2}):(\d{2})(?::(\d{2}))?\s*([ap]\.?\s?m\.?)?)?", re.I)


_AMPM_RE = re.compile(r"\b(\d{1,2}):(\d{2})(?::(\d{2}))?\s*([AaPp])\.?\s?[Mm]\.?(?=\s|$)")
_DATE_ONLY_RE = re.compile(
    r"^(?:(\d{1,2})\s+(?:de\s+)?([A-Za-zé]{3,10})\.?,?\s+(?:de\s+|del\s+)?(\d{4})|"
    r"([A-Za-zé]{3,10})\.?\s+(\d{1,2}),?\s+(\d{4}))$", re.I)


def _hour12(hh: int, ampm: str) -> int:
    if ampm.lower().startswith("p") and hh < 12:
        return hh + 12
    if ampm.lower().startswith("a") and hh == 12:
        return 0
    return hh


def _plausible(d: datetime, now: datetime) -> Optional[datetime]:
    """Entre 1995 y dos días después de ``now`` (un feed no publica noticias del futuro)."""
    return d if datetime(1995, 1, 1, tzinfo=timezone.utc) <= d <= now + timedelta(days=2) else None


def parse_date(text: Optional[str], default_tz: timezone = timezone.utc,
               now: Optional[datetime] = None) -> Optional[str]:
    """Fecha ISO en UTC desde RFC 822, ISO 8601, castellano o época Unix; None si no se entiende."""
    if not text:
        return None
    now = now or datetime.now(timezone.utc)
    raw = re.sub(r"\s+", " ", text.strip())
    try:
        return _parse_date(raw, default_tz, now)
    except (OverflowError, ValueError, OSError):
        return None  # fechas fuera del rango de datetime (9999-12-31, 0001-01-01…)


def _parse_date(raw: str, default_tz: timezone, now: datetime) -> Optional[str]:
    d: Optional[datetime] = None
    if re.fullmatch(r"\d{9,10}", raw):
        d = datetime.fromtimestamp(int(raw), timezone.utc)
    if d is None:
        m = _ES_LONG_RE.search(raw)
        if m:
            mon = _MONTH_NUM.get(_ES_MONTHS.get(m.group(2).lower(), ""), 0)
            if mon:
                hh, mm, ss = int(m.group(4) or 0), int(m.group(5) or 0), int(m.group(6) or 0)
                if m.group(7):
                    hh = _hour12(hh, m.group(7))
                try:
                    d = datetime(int(m.group(3)), mon, int(m.group(1)), hh, mm, ss, tzinfo=default_tz)
                except ValueError:
                    d = None
    if d is None:
        s = _DOW_RE.sub("", raw)
        s = re.sub(r"\b([A-Za-zé]{3,10})\b\.?", lambda m: _ES_MONTHS.get(m.group(1).lower(), m.group(0)), s)
        s = _AMPM_RE.sub(lambda m: f"{_hour12(int(m.group(1)), m.group(4)):02d}:{m.group(2)}:{m.group(3) or '00'}", s)
        s = re.sub(r"\b(GMT|UTC)\s?([+-])(\d{1,2})(?::?(\d{2}))?$",
                   lambda m: f"{m.group(2)}{int(m.group(3)):02d}{m.group(4) or '00'}", s)
        s = re.sub(r"([+-]\d{2}):(\d{2})$", r"\1\2", s) if re.search(r"[A-Za-z]{3} \d{4} \d", s) else s
        s = re.sub(r"\b([A-Z]{1,4})$", lambda m: _TZ_ABBR.get(m.group(1), m.group(1)), s)
        try:
            d = parsedate_to_datetime(s)
        except (TypeError, ValueError, IndexError):
            d = None
        if d is not None and d.tzinfo is None:
            # «-0000» y «GMT» son UTC explícito (RFC 2822); sin zona, la hora es la local del medio.
            d = d.replace(tzinfo=timezone.utc if re.search(r"[+-]\d{4}$|GMT$", s) else default_tz)
        if d is None:
            m = _DATE_ONLY_RE.match(s.strip())
            if m:
                day, mon, year = (m.group(1), m.group(2), m.group(3)) if m.group(1) else (m.group(5), m.group(4), m.group(6))
                num = _MONTH_NUM.get(_ES_MONTHS.get(mon.lower(), mon[:3].title()), 0)
                if num:
                    d = datetime(int(year), num, int(day), tzinfo=default_tz)
    if d is None:
        iso = raw.replace("/", "-").replace("Z", "+00:00")
        iso = re.sub(r"^(\d{4}-\d{2}-\d{2}) (\d)", r"\1T\2", iso)
        iso = re.sub(r"([+-]\d{2})(\d{2})$", r"\1:\2", iso)
        try:
            d = datetime.fromisoformat(iso)
        except ValueError:
            return None
    if d.tzinfo is None:
        d = d.replace(tzinfo=default_tz)
    d = _plausible(d.astimezone(timezone.utc), now)
    return d.isoformat(timespec="seconds") if d else None


# --- Reparaciones del texto ----------------------------------------------------

_XML_ENT = {"amp", "lt", "gt", "quot", "apos"}
_CTRL_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f￾￿]")
_ENT_RE = re.compile(r"&([A-Za-z][A-Za-z0-9]{1,31});")
_BARE_AMP_RE = re.compile(r"&(?!#\d{1,7};|#x[0-9A-Fa-f]{1,6};|[A-Za-z][A-Za-z0-9]{1,31};)")
_ROOT_RE = re.compile(r"<(\?xml\b|rss\b|feed\b|rdf:RDF\b|RDF\b)")
_DECL_RE = re.compile(r"^\s*<\?xml[^>]*\?>", re.I)
_ENC_RE = re.compile(rb"<\?xml[^>]*encoding=[\"']([A-Za-z0-9._-]+)[\"']", re.I)
#: Codificaciones que en la práctica son Windows-1252 (los medios declaran ISO-8859-1 y usan comillas curvas).
_LATIN = {"iso-8859-1", "iso8859-1", "iso_8859-1", "latin-1", "latin1", "l1", "windows-1252", "cp1252", "us-ascii", "ascii"}


def _cp1252_bytes(err: UnicodeDecodeError) -> tuple[str, int]:
    return err.object[err.start:err.end].decode("cp1252", errors="replace"), err.end


codecs.register_error("enso-cp1252", _cp1252_bytes)


def _decode(body: bytes, repairs: list[str]) -> str:
    """Texto del feed. Se prueba primero UTF-8 (lo que usan casi todos, declaren lo que declaren)."""
    if body.startswith((b"\xff\xfe", b"\xfe\xff")):
        return body.decode("utf-16", errors="replace")
    if body.startswith(b"\xef\xbb\xbf"):
        body = body[3:]
    m = _ENC_RE.search(body[:400])
    declared = (m.group(1).decode().lower() if m else "utf-8")
    try:
        text = body.decode("utf-8")
    except UnicodeDecodeError:
        return _decode_not_utf8(body, declared, repairs)
    if declared not in ("utf-8", "utf8") and not text.isascii():
        repairs.append(f"codificación: declarada {declared}, leída como UTF-8")
    return text


def _decode_not_utf8(body: bytes, declared: str, repairs: list[str]) -> str:
    """Texto de un feed que no es UTF-8 válido, según la codificación declarada."""
    if declared in ("utf-8", "utf8"):
        if mostly_cp1252(body):
            repairs.append(f"codificación: declarada {declared}, leída como windows-1252")
            return body.decode("cp1252", errors="replace")
        # UTF-8 con algunos bytes sueltos de Windows-1252: solo esos bytes se leen como windows-1252.
        repairs.append(f"codificación: declarada {declared}, bytes sueltos leídos como windows-1252")
        return body.decode("utf-8", errors="enso-cp1252")
    try:
        return body.decode("cp1252" if declared in _LATIN else declared)
    except (UnicodeDecodeError, LookupError):
        repairs.append(f"codificación: declarada {declared}, leída como windows-1252")
        return body.decode("cp1252", errors="replace")


def text_of(body: bytes) -> str:
    """Texto de una página o archivo sin declaración de codificación fiable (los lectores de HTML de peligros, gob.pe).

    Como el algoritmo de decodificación de WHATWG: la marca de orden de bytes manda (UTF-8 o UTF-16); si no hay, UTF-8
    y los bytes que no lo son se leen como windows-1252 (un servidor que pasa a Latin-1 no deja «�» en los títulos:
    ``tools/drift_sim.py``, mutación ``latin1``)."""
    if body.startswith((b"\xff\xfe", b"\xfe\xff")):
        return body.decode("utf-16", errors="replace")
    if body.startswith(b"\xef\xbb\xbf"):
        body = body[3:]
    try:
        return body.decode("utf-8")
    except UnicodeDecodeError:
        pass
    return body.decode("cp1252", errors="replace") if mostly_cp1252(body) else body.decode("utf-8", errors="enso-cp1252")


_UTF8_SEQ_RE = re.compile(rb"[\xc2-\xdf][\x80-\xbf]|[\xe0-\xef][\x80-\xbf]{2}|[\xf0-\xf4][\x80-\xbf]{3}")


def mostly_cp1252(body: bytes) -> bool:
    """El documento está en windows-1252 (con alguna coincidencia que parece UTF-8), no en UTF-8 con bytes sueltos.

    Leer como windows-1252 solo los bytes que no son UTF-8 sirve para un feed UTF-8 con un par de bytes de Windows
    pegados; en un documento todo en windows-1252 un par como «Ú–» (DA 96) es UTF-8 válido y se leía «ږ»
    (``tools/drift_sim.py``, mutación ``latin1``, Tumbes de Miércoles). Si las secuencias UTF-8 válidas de más de
    un byte son menos de una por cada diez bytes que no lo son, el documento entero es windows-1252."""
    high = sum(1 for b in body if b >= 0x80)
    valid = sum(len(m.group(0)) for m in _UTF8_SEQ_RE.finditer(body))
    invalid = high - valid
    return invalid > 0 and valid // 2 <= invalid // 10


_HTML_ADAPTERS = ("gobpe", "dhn", "dhn-avisos", "cenvul", "telegram")


def truncated(body: bytes, adapter: str = "feed") -> str:
    """Por qué la respuesta parece cortada (el XML o el HTML no cierran, la última fila del CSV está incompleta), o "".

    El lector tolerante rescata las entradas de un XML roto (``_salvage``) y los de HTML leen las tarjetas que haya: con
    una copia cortada (un recolector, un límite de tamaño) publicaban la mitad de las entradas sin ningún aviso
    (``tools/drift_sim.py``, mutación ``truncate``). Las entradas rescatadas son reales y se usan; el feed queda
    «ilegible» para ``persistent`` (y escala si se repite). Ninguna de las 503 copias reales de ``tests/fixtures`` lo
    cumple."""
    low = body[-20000:].lower()
    head = body[:5000].lower()
    if adapter in ("feed", "indeci-coen"):
        return _xml_unclosed(head, low)
    if adapter in _HTML_ADAPTERS:
        return _html_unclosed(head, low)
    if adapter == "firms" and body.strip():
        return _csv_unfinished(body)
    if adapter == "arcgis":
        return _layer_short(body)
    if adapter == "ptwc-text":
        return "" if re.search(rb"^\$\$\s*$", body, re.M) else "el mensaje no trae su línea final («$$»)"
    return ""


def _layer_short(body: bytes) -> str:
    """Una capa del GeoServer que trae menos filas que el total que da (``totalFeatures``), o una de ArcGIS que dice que tenía más
    (``exceededTransferLimit``, con ``f=geojson`` dentro de ``properties``). A las que faltan no se las puede dar por terminadas
    (``rios``)."""
    data = json.loads(body)
    if any(isinstance(d, dict) and d.get("exceededTransferLimit") is True for d in (data, data.get("properties"))):
        return f"la capa tenía más filas de las {len(data['features'])} que llegaron"
    rows, total = len(data["features"]), data.get("totalFeatures")
    return f"la capa dice tener {total} filas y llegaron {rows}" if isinstance(total, int) and total > rows else ""


#: La raíz de cada formato y su cierre, como elementos enteros: «<feed» también es el comienzo de ``<feedburner:info>``
#: (un RSS de FeedBurner que cierra bien con ``</rss>`` quedaba «cortado») y «</feed» el de ``</feedburner:origLink>``
#: (un Atom de FeedBurner cortado pasaba por cerrado).
_XML_ROOTS = tuple((re.compile(rb"<" + n + rb"[\s>]"), re.compile(rb"</" + n + rb"\s*>"), n.decode())
                   for n in (b"rss", b"feed", b"rdf:rdf"))


def _xml_unclosed(head: bytes, low: bytes) -> str:
    """Por qué un feed XML parece cortado (abre la raíz y no la cierra), o ""."""
    for open_, close, name in _XML_ROOTS:
        if open_.search(head) and not close.search(low):
            return f"el documento no cierra (</{name}>): llegó cortado"
    return ""


def _html_unclosed(head: bytes, low: bytes) -> str:
    """Por qué una página HTML parece cortada (abre ``<html`` y no lo cierra), o ""."""
    if b"<html" in head and b"</html" not in low:
        return "la página no cierra (</html>): llegó cortada"
    return ""


def _csv_unfinished(body: bytes) -> str:
    """Por qué un CSV parece cortado (la última fila tiene menos columnas y no acaba en salto de línea), o ""."""
    text = text_of(body)
    lines = text.rstrip("\r\n").split("\n")
    if len(lines) > 1 and not text.endswith("\n") and lines[-1].count(",") < lines[0].count(","):
        return "la última fila del CSV está incompleta: llegó cortado"
    return ""


def _named_entity(m: re.Match) -> str:
    name = m.group(1)
    if name in _XML_ENT:
        return m.group(0)
    ch = html5.get(name + ";")
    return "".join(f"&#{ord(c)};" for c in ch) if ch else f"&amp;{name};"


_CDATA_RE = re.compile(r"(<!\[CDATA\[.*?\]\]>)", re.S)


def _outside_cdata(text: str, fn) -> str:
    """Aplica ``fn`` solo fuera de las secciones CDATA (dentro, todo es texto literal)."""
    return "".join(part if part.startswith("<![CDATA[") else fn(part) for part in _CDATA_RE.split(text))


_ROOT_NAME_RE = re.compile(r"\s*(?:<!--.*?-->\s*|<!DOCTYPE[^>]*>\s*|<\?[^>]*\?>\s*)*<([A-Za-z_][\w:.-]*)", re.S)
_NUMREF_RE = re.compile(r"&#(x[0-9A-Fa-f]{1,6}|\d{1,7});")


def _legal_ref(m: re.Match) -> str:
    """Quita las referencias numéricas a caracteres que el XML prohíbe (``&#11;``, ``&#x1F;``)."""
    v = m.group(1)
    try:
        n = int(v[1:], 16) if v[0] in "xX" else int(v)
    except ValueError:
        return ""
    ok = n in (9, 10, 13) or 0x20 <= n <= 0xD7FF or 0xE000 <= n <= 0xFFFD or 0x10000 <= n <= 0x10FFFF
    return m.group(0) if ok else ""


def _repair_text(text: str, repairs: list[str]) -> str:
    m = _ROOT_RE.search(text)
    if m and text[: m.start()].strip():
        repairs.append("texto antes del XML")
    if m:
        text = text[m.start():]
    text = _DECL_RE.sub("", text, count=1).lstrip()
    root = _ROOT_NAME_RE.match(text)
    if root:
        close = f"</{root.group(1)}>"
        i = text.rfind(close)
        if i != -1:
            if text[i + len(close):].strip():
                repairs.append("texto después del XML")
            text = text[: i + len(close)]
    if _CTRL_RE.search(text):
        repairs.append("caracteres de control")
        text = _CTRL_RE.sub("", text)
    fixed = _outside_cdata(text, lambda t: _NUMREF_RE.sub(_legal_ref, t))
    if fixed != text:
        if "caracteres de control" not in repairs:
            repairs.append("caracteres de control")
        text = fixed
    fixed = _outside_cdata(text, lambda t: _ENT_RE.sub(_named_entity, t))
    if fixed != text:
        repairs.append("entidades HTML")
        text = fixed
    fixed = _outside_cdata(text, lambda t: _BARE_AMP_RE.sub("&amp;", t))
    if fixed != text:
        repairs.append("& sin escapar")
        text = fixed
    return text


_BLOCK_RE = re.compile(r"<(item|entry)\b[^>]*>.*?</\1\s*>", re.S)
_NS_RE = re.compile(r"\sxmlns(?::[A-Za-z0-9_-]+)?=(\"[^\"]*\"|'[^']*')")
_COMMON_NS = {
    "content": "http://purl.org/rss/1.0/modules/content/", "dc": "http://purl.org/dc/elements/1.1/",
    "media": "http://search.yahoo.com/mrss/", "atom": "http://www.w3.org/2005/Atom",
    "feedburner": "http://rssnamespace.org/feedburner/ext/1.0", "a10": "http://www.w3.org/2005/Atom",
}


def _salvage(text: str, repairs: list[str]) -> ET.Element:
    """Lee las entradas una por una cuando el documento completo no es XML válido."""
    first = re.search(r"<(?![?!])[^>]*>", text)
    opening = first.group(0) if first else ""
    # Solo los prefijos declarados en la raíz; el espacio por omisión no hace falta (se lee el nombre local).
    declared = "".join(m.group(0) for m in _NS_RE.finditer(opening) if m.group(0).lstrip().startswith("xmlns:"))
    extra = "".join(f' xmlns:{p}="{u}"' for p, u in _COMMON_NS.items() if f"xmlns:{p}=" not in declared)
    # Las secciones CDATA se tapan (con el mismo largo) para que un «<item>» literal dentro no corte las entradas.
    masked = _CDATA_RE.sub(lambda c: " " * len(c.group(0)), text)
    spans = [(m.start(), m.end()) for m in _BLOCK_RE.finditer(masked)]
    found = [text[a:b] for a, b in spans]
    if not found:
        raise FeedError("XML inválido y sin entradas recuperables")
    is_atom = opening.startswith("<feed")
    is_rdf = opening.startswith(("<rdf:RDF", "<RDF"))
    head = text[: spans[0][0]]
    title = re.search(r"<title\b[^>]*>(.*?)</title>", head, re.S)
    if is_atom:
        root = ET.Element(f"{ATOM}feed")
        parent = root
        link = re.search(r"<link\b(?=[^>]*rel=[\"']alternate)[^>]*href=[\"']([^\"']+)", head) or \
            re.search(r"<link\b[^>]*href=[\"']([^\"']+)", head)
        if link:
            ET.SubElement(root, f"{ATOM}link", rel="alternate", href=html.unescape(link.group(1)))
        if title:
            ET.SubElement(root, f"{ATOM}title").text = clean_text(title.group(1), 200)
    else:
        root = ET.Element("{http://www.w3.org/1999/02/22-rdf-syntax-ns#}RDF" if is_rdf else "rss")
        chan = ET.SubElement(root, "channel")
        parent = root if is_rdf else chan
        link = re.search(r"<link>\s*(?:<!\[CDATA\[)?\s*([^<\]\s]+)", head)
        if link:
            ET.SubElement(chan, "link").text = html.unescape(link.group(1))
        if title:
            ET.SubElement(chan, "title").text = clean_text(title.group(1), 200)
    default = ' xmlns="http://www.w3.org/2005/Atom"' if is_atom else ' xmlns="http://purl.org/rss/1.0/"' if is_rdf else ""
    ok = 0
    for block in found:
        try:
            parent.append(ET.fromstring(f"<x{default}{declared}{extra}>{block}</x>")[0])
            ok += 1
        except ET.ParseError:
            continue
    if not ok:
        raise FeedError("XML inválido y sin entradas recuperables")
    repairs.append(f"documento inválido: {ok} de {len(found)} entradas recuperadas una por una")
    return root


# --- Extracción ----------------------------------------------------------------

def _local(tag: str) -> str:
    return tag.rsplit("}", 1)[-1] if isinstance(tag, str) else ""


def _children(e: ET.Element, *names: str) -> list[ET.Element]:
    return [c for c in e if _local(c.tag) in names]


def _text(e: Optional[ET.Element]) -> str:
    return "".join(e.itertext()) if e is not None else ""


def _first(e: ET.Element, *names: str) -> str:
    for n in names:
        for c in _children(e, n):
            t = _text(c).strip()
            if t:
                return t
    return ""


def _abs(link: str, base: str) -> str:
    link = (link or "").strip()
    if not link:
        return ""
    if link.startswith("//"):
        return "https:" + link
    return urljoin(base, link) if base and not link.startswith(("http://", "https://")) else link


def _rss_item(e: ET.Element, base: str, tz: timezone, now: datetime, summary_max: int = SUMMARY_MAX) -> dict:
    link = _first(e, "origLink")
    if not link:
        link = _first(e, "link")
    if not link:
        link = next((c.get("href", "") for c in _children(e, "link") if c.get("href")), "")
    if not link:
        for g in _children(e, "guid"):
            t = _text(g).strip()
            if g.get("isPermaLink", "true") != "false" and t.startswith(("http://", "https://")):
                link = t
    item = {
        "title": clean_text(_first(e, "title"), 300),
        "link": _abs(link, base),
        "published": parse_date(_first(e, "pubDate", "date", "published", "issued", "updated", "modified"), tz, now),
        "summary": clean_summary(_first(e, "description", "summary", "encoded", "content")
                                 or next((_text(c) for c in e.iter() if _local(c.tag) == "description"), ""), summary_max),
        "categories": [clean_text(_text(c), 80) for c in _children(e, "category", "subject") if _text(c).strip()][:12],
    }
    src = _children(e, "source")
    if src and _text(src[0]).strip():
        outlet = clean_text(_text(src[0]), 120)
        # Google Noticias a veces pone la URL del medio en lugar de su nombre.
        m = re.match(r"^https?://(?:www\.)?([^/\s]+)/?$", outlet)
        item["outlet"] = m.group(1) if m else outlet
    if src and src[0].get("url", "").startswith(("http://", "https://")):
        item["outletUrl"] = src[0].get("url")
    return item


def _atom_link(e: ET.Element) -> str:
    """Enlace de una entrada Atom: el ``alternate``, si no el primero con ``href``, si no el ``id``."""
    links = _children(e, "link")
    link = next((l.get("href") for l in links if l.get("rel", "alternate") == "alternate" and l.get("href")), None)
    return link or next((l.get("href") for l in links if l.get("href")), "") or _first(e, "id")


def _atom_entry(e: ET.Element, base: str, tz: timezone, now: datetime, summary_max: int = SUMMARY_MAX) -> dict:
    item = {
        "title": clean_text(_first(e, "title"), 300),
        "link": _abs(_atom_link(e), base),
        "published": parse_date(_first(e, "published", "issued", "updated", "modified"), tz, now),
        "summary": clean_summary(_first(e, "summary", "content", "description"), summary_max),
        "categories": [clean_text(c.get("term") or c.get("label") or _text(c), 80) for c in _children(e, "category")][:12],
    }
    # El medio original (RFC 4287 §4.2.11, ``atom:source``), como ``<source>`` en RSS: sin él, un agregador que pasara
    # a Atom perdía el medio de cada nota y con él el filtro de medios de otro país (``tools/drift_sim.py``,
    # mutación ``rss-to-atom``).
    src = _children(e, "source")
    if src:
        item.update(_atom_source(src[0]))
    return item


def _atom_source(src: ET.Element) -> dict:
    """``outlet`` y ``outletUrl`` de un ``atom:source`` (RFC 4287 §4.2.11)."""
    out = {}
    outlet = clean_text(_first(src, "title"), 120)
    if outlet:
        m = re.match(r"^https?://(?:www\.)?([^/\s]+)/?$", outlet)  # como en RSS: a veces es la URL del medio
        out["outlet"] = m.group(1) if m else outlet
    href = next((l.get("href", "") for l in _children(src, "link") if l.get("href")), "")
    if href.startswith(("http://", "https://")):
        out["outletUrl"] = href
    return out


def _json_feed(body: bytes, base: str, tz: timezone, now: datetime, summary_max: int = SUMMARY_MAX) -> Parsed:
    try:
        data = json.loads(body.decode("utf-8-sig"))
    except (UnicodeDecodeError, ValueError, RecursionError) as exc:
        raise FeedError(f"JSON inválido: {exc}") from exc
    if not isinstance(data, dict) or not isinstance(data.get("items"), list):
        raise FeedError("JSON sin lista de entradas")
    items = []
    for it in data["items"]:
        if not isinstance(it, dict):
            continue
        tags = it.get("tags") if isinstance(it.get("tags"), list) else []
        items.append({
            "title": clean_text(str(it.get("title") or ""), 300),
            "link": _abs(str(it.get("url") or it.get("external_url") or ""), base),
            "published": parse_date(str(it.get("date_published") or it.get("date_modified") or ""), tz, now),
            "summary": clean_summary(str(it.get("summary") or it.get("content_text") or it.get("content_html") or ""), summary_max),
            "categories": [clean_text(str(t), 80) for t in tags if isinstance(t, (str, int, float)) and t][:12],
        })
    return Parsed("jsonfeed", items, title=clean_text(str(data.get("title") or ""), 200),
                  link=str(data.get("home_page_url") or ""))


# --- Listados HTML de gob.pe ----------------------------------------------------
# Las entidades del Estado (INDECI, SENAMHI, ANA, gobiernos regionales…) publican
# sus notas en https://www.gob.pe/institucion/<entidad>/noticias, sin RSS. Cada
# nota es una tarjeta con <h3><a href>, una descripción y <time datetime> en hora
# de Lima. El adaptador la convierte al mismo formato que las entradas de un feed.

_GOBPE_CARD_RE = re.compile(
    r'<h3\b[^>]*>\s*<a\b[^>]*href="(?P<href>/institucion/[^"]+/noticias/\d+[^"]*)"[^>]*>(?P<title>.*?)</a>'
    r'(?P<rest>.*?)<time\b[^>]*datetime="(?P<dt>[^"]+)"', re.S)
_GOBPE_DESC_RE = re.compile(r'id="[^"]*-description"[^>]*>(.*?)</div>\s*</div>', re.S)


def parse_gobpe(body: bytes, base_url: str = "https://www.gob.pe/", now: Optional[datetime] = None) -> Parsed:
    now = now or datetime.now(timezone.utc)
    text = text_of(body)
    if "gob.pe" not in text[:5000] and "gob.pe" not in base_url:
        raise FeedError("no es una página de gob.pe")
    items = _gobpe_items(text, now)
    if not items:
        raise FeedError("la página de gob.pe no tiene notas con el formato esperado")
    _check_gobpe_institution(items, base_url)
    p = _finish(Parsed("gobpe-html", items))
    p.items.sort(key=lambda i: i["published"] or "", reverse=True)
    return p


def _gobpe_items(text: str, now: datetime) -> list[dict]:
    """Entradas de las tarjetas de noticias de un listado de gob.pe."""
    items = []
    for m in _GOBPE_CARD_RE.finditer(text):
        desc = _GOBPE_DESC_RE.search(m.group("rest"))
        items.append({"title": clean_text(m.group("title"), 300), "link": urljoin("https://www.gob.pe/", m.group("href")),
                      "published": parse_date(m.group("dt").split(".")[0], LIMA, now),
                      "summary": clean_summary(desc.group(1) if desc else ""), "categories": []})
    return items


def _check_gobpe_institution(items: list[dict], base_url: str) -> None:
    """Rechaza un listado sin ninguna nota de la institución de ``base_url`` (gob.pe redirigió a otra página)."""
    inst = re.search(r"/institucion/([\w-]+)/", base_url)
    if inst and not any(f"/institucion/{inst.group(1)}/" in i["link"] for i in items):
        # gob.pe redirigió a otra página con notas (otra institución, la portada): tiene la forma de un listado y se
        # leía como si fuera el de la institución (``tools/drift_sim.py``, mutación ``homepage``). El listado de una
        # institución trae a veces notas de otras (la PCM y la Presidencia), pero nunca ninguna suya.
        others = sorted({m.group(1) for i in items if (m := re.search(r"/institucion/([\w-]+)/", i["link"]))})
        raise FeedError(f"el listado no tiene ninguna nota de «{inst.group(1)}» (son de {', '.join(others[:5]) or 'otro sitio'}): "
                        "¿gob.pe redirigió a otra página?")


_ENTITY_DECL_RE = re.compile(r"<!ENTITY", re.I)


def parse(body: bytes, base_url: str = "", default_tz: timezone = timezone.utc,
          now: Optional[datetime] = None, adapter: str = "feed", max_bytes: int = MAX_FEED_BYTES,
          summary_max: int = SUMMARY_MAX) -> Parsed:
    """Lee un feed en cualquiera de los formatos admitidos, reparando lo reparable.

    ``adapter="gobpe"`` lee en cambio un listado de noticias de gob.pe, y los de
    ``hazardparse.ADAPTERS`` (más ``geojson``) las fuentes de peligros sin RSS. ``max_bytes`` acota esas fuentes
    (una capa de polígonos de todo el Perú pesa más que un feed). ``summary_max``: ``SUMMARY_FULL`` si quien llama
    vuelve a leer los resúmenes."""
    now = now or datetime.now(timezone.utc)
    if adapter == "gobpe":
        return parse_gobpe(body, base_url, now)
    if adapter != "feed":
        from . import hazardparse  # sismos, tsunamis, volcanes y avisos sin RSS

        if len(body) > max_bytes:
            raise FeedError("respuesta demasiado grande")
        return hazardparse.parse(body, base_url, adapter)
    if len(body) > MAX_FEED_BYTES:
        raise FeedError("feed demasiado grande")
    if not body.strip():
        raise FeedError("respuesta vacía")
    if body.lstrip(b"\xef\xbb\xbf \t\r\n")[:1] in (b"{", b"["):
        p = _json_feed(body, base_url, default_tz, now, summary_max)
        return _finish(p)
    repairs: list[str] = []
    text = _decode(body, repairs)
    if _ENTITY_DECL_RE.search(text):
        raise FeedError("el feed declara entidades XML; se rechaza")
    head = text[:3000].lower()
    if not _ROOT_RE.search(text[:20000]) and ("<html" in head or "<!doctype html" in head):
        raise FeedError("la respuesta es una página HTML, no un feed")
    try:
        root = ET.fromstring(_DECL_RE.sub("", text, count=1).lstrip().encode("utf-8"))
    except ET.ParseError as exc:
        error = str(exc)[:80]
        text = _repair_text(text, repairs)
        try:
            root = ET.fromstring(text.encode("utf-8"))
        except ET.ParseError:
            repairs.append(f"XML inválido ({error})")
            root = _salvage(text, repairs)
    tag = _local(root.tag)
    if tag == "feed":
        title, base = _first(root, "title"), next((l.get("href", "") for l in _children(root, "link")
                                                    if l.get("rel", "alternate") == "alternate"), "")
        base = _abs(base, base_url) or base_url
        items = [_atom_entry(e, base, default_tz, now, summary_max) for e in _children(root, "entry")]
        fmt = "atom"
    elif tag in ("rss", "RDF"):
        chan = (_children(root, "channel") or [root])[0]
        title = _first(chan, "title")
        base = _abs(_first(chan, "link"), base_url) or base_url
        items = [_rss_item(e, base, default_tz, now, summary_max) for e in root.iter() if _local(e.tag) == "item"]
        fmt = "rss1" if tag == "RDF" else f"rss{root.get('version', '2.0')}"
    else:
        raise FeedError(f"raíz XML inesperada: {root.tag[:60]}")
    return _finish(Parsed(fmt, items, repairs, clean_text(title, 200), base))


def _finish(p: Parsed) -> Parsed:
    seen, out = set(), []
    for i in p.items:
        if not i["title"] or not i["link"].startswith(("http://", "https://")) or i["link"] in seen:
            continue
        seen.add(i["link"])
        out.append(i)
    if p.items and not out:
        p.repairs.append("ninguna entrada con título y enlace válido")
    p.items = out
    return p
