"""Dos direcciones por cada aviso: la página que abre una persona y la respuesta de datos que leyó el observatorio.

El SENAMHI publica varios avisos (lluvias de 24 horas, ríos, quebradas, incendios) como capas de datos. La dirección que
se lee es la prueba de dónde salió cada aviso, y se guarda. Pero quien la abre en su teléfono ve un archivo de datos, no
el aviso. Hasta el 25-12-2026 era la única dirección de cada aviso, y «aviso hidrológico N° 1956 (nivel rojo)» llevaba
ahí desde Noticias, Mi zona, el Boletín y el correo.

En ``feed.json``, ``news/clusters.json`` y ``boletin.json``, ``url`` es siempre una página para personas. Si el aviso no
tiene una propia, ``url`` es la de su institución (``urlOf`` = «institucion») y ``dataUrl``, la respuesta que se leyó.
"""

from __future__ import annotations

import re
from urllib.parse import urlsplit

#: Lo que delata una consulta de datos en la dirección: un servicio WFS, una capa de ArcGIS, un formato de máquina.
_QUERY_RE = re.compile(r"[?&](?:service=wfs|outputformat=|f(?:ormat)?=(?:p?json|geojson|csv)\b)|/rest/services/", re.I)
_FILE_RE = re.compile(r"\.(?:geo)?json$|\.csv$", re.I)
#: «El aviso no tiene página propia: esta es la de su institución».
INSTITUTION = "institucion"


def is_data(url: str) -> bool:
    """Si la dirección responde un archivo o una consulta de datos, y no una página. Una que no se puede partir
    («http://[abc/x», en el RSS de un medio) no lo es: detenía el armado de todas las noticias."""
    try:
        path = urlsplit(url or "").path
    except ValueError:
        return False
    return bool(_QUERY_RE.search(url or "") or _FILE_RE.search(path))


def home_page(feed) -> str:
    """La página para personas de una fuente (``news.Feed``): la suya (``home``), la misma que se lee si es una página, o
    la portada de su servidor."""
    from .news import ADAPTER_EXT

    if feed.home:
        return feed.home
    if ADAPTER_EXT.get(feed.adapter) == "html":
        return feed.url
    return _front(feed.url)


def _front(url: str) -> str:
    u = urlsplit(url)
    return f"{u.scheme}://{u.netloc}/"


def addresses(link: str, feed) -> dict:
    """``url`` (página para personas) de una entrada y, si lo que se leyó son datos, ``urlOf`` y ``dataUrl``. ``feed``
    None: la fuente ya no está en el catálogo, y la página es la portada del servidor de la entrada."""
    if not is_data(link):
        return {"url": link}
    return {"url": home_page(feed) if feed else _front(link), "urlOf": INSTITUTION, "dataUrl": link}


def of_item(item: dict) -> dict:
    """Las direcciones de una entrada ya publicada de ``feed.json``. Una entrada anterior a ``dataUrl`` solo trae la de
    datos: se le busca la página de su fuente."""
    from .news import FEED_BY_ID

    got = {k: item[k] for k in ("url", "urlOf", "dataUrl") if item.get(k)}
    if "dataUrl" in got or not is_data(got.get("url") or ""):
        return got
    return addresses(got["url"], FEED_BY_ID.get(str(item.get("source") or "").removeprefix("news-")))


def own_page_first(events: list[dict]) -> dict | None:
    """Entre varios avisos, el que tiene una página propia; si ninguno la tiene, el primero con dirección."""
    with_url = [e for e in events if e.get("url")]
    return next((e for e in with_url if e.get("urlOf") != INSTITUTION), with_url[0] if with_url else None)
