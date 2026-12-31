"""La búsqueda de gob.pe como datos (RSS), para las fuentes del tablero que publican ahí sus notas y sus normas."""

from __future__ import annotations

import html
import re
from datetime import datetime
from email.utils import parsedate_to_datetime
from urllib.parse import urlencode

from .ext_base import UTC, Contexto, FuenteCaida

BASE = "https://www.gob.pe"
_ITEM = re.compile(r"<item>(.*?)</item>", re.S)
#: gob.pe no existía antes. Una fecha rota puede leerse como de otro siglo («22 Dec … -0500» da el año 1500), y la nota parecería vieja en vez de ilegible.
_DESDE = datetime(2017, 1, 1, tzinfo=UTC)


def busqueda(contenido: str, institucion: str, termino: str) -> str:
    """La dirección de la búsqueda, de lo más nuevo a lo más viejo. Sin ``sheet``: robots.txt no la permite."""
    return f"{BASE}/busquedas.rss?" + urlencode({"contenido[]": contenido, "institucion[]": institucion, "term": termino,
                                                 "sort_by": "recent"})


def _limpio(crudo: str) -> str:
    """El texto de un campo: el RSS trae HTML escapado, a veces dos veces."""
    return " ".join(html.unescape(re.sub(r"<[^>]+>", " ", html.unescape(crudo))).split())


def _campo(item: str, nombre: str) -> str:
    m = re.search(rf"<{nombre}>(.*?)</{nombre}>", item, re.S)
    return _limpio(m[1]) if m else ""


def _hora(item: str) -> datetime | None:
    try:
        hora = parsedate_to_datetime(_campo(item, "pubDate")).astimezone(UTC)
    except (TypeError, ValueError, IndexError):
        return None  # las secciones del sitio también salen en la búsqueda, sin fecha
    return hora if hora >= _DESDE else None


def _completas(publicaciones: list[dict]) -> None:
    if not publicaciones:
        raise FuenteCaida("la búsqueda de gob.pe no trajo ninguna publicación de esa institución")
    for campo in ("titulo", "texto"):
        if not any(p[campo] for p in publicaciones):
            raise FuenteCaida(f"las publicaciones de gob.pe llegaron todas sin su {campo}")


def entradas(ctx: Contexto, clave: str, url: str, institucion: str) -> list[dict]:
    """Las entradas con fecha de esa institución: ``titulo``, ``texto``, ``enlace`` y ``hora``. Que no quede ninguna quiere
    decir que la búsqueda cambió: las tres que se usan devuelven siempre meses de historia. Que ninguna traiga título, o texto, también:
    sin el texto de sus normas, el MINEM parecería no tener ninguna emergencia."""
    cuerpo = ctx.pedir(clave, url).decode("utf-8", errors="replace")
    if "<rss" not in cuerpo[:500] or not cuerpo.rstrip().endswith("</rss>"):
        raise FuenteCaida("la búsqueda de gob.pe no devolvió su lista entera")
    out = {}
    for item in _ITEM.findall(cuerpo):
        hora, enlace = _hora(item), _campo(item, "link")
        if hora and enlace.startswith(f"{BASE}/institucion/{institucion}/"):
            out[enlace] = {"titulo": _campo(item, "title"), "texto": _campo(item, "description"), "enlace": enlace, "hora": hora}
    _completas(list(out.values()))
    return sorted(out.values(), key=lambda e: e["hora"], reverse=True)


def identificador(enlace: str) -> str:
    """El número con que gob.pe identifica una publicación."""
    m = re.search(r"/(\d+)(?:-|$)", enlace)
    if not m:
        raise FuenteCaida(f"una publicación de gob.pe llegó sin su número: {enlace[-60:]}")
    return m[1]
