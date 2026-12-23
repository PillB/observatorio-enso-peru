"""Las secciones de RPP, después de que RPP retiró sus feeds (18 de diciembre de 2026).

Los 26 feeds ``https://rpp.pe/feed/peru/<región>`` (y ``/feed/lima/actualidad``) responden 404 con la página «Algo anda
mal» desde el 18 de diciembre (``fixtures/sources/rpp-404-20261222.html``); solo queda ``/rss``, el de portada. Cada
sección se lee ahora por la búsqueda de Google Noticias restringida a su ruta, como Radio Nacional y TV Perú.
``fixtures/sources/gnews-rpp-puno-20261222.xml`` es esa búsqueda para Puno el 22 de diciembre, el día del huaico de
la vía Interoceánica.
"""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from enso import news as N

FIX = Path(__file__).parent / "fixtures" / "sources"
RPP = [f for f in N.FEEDS if f.id.startswith("rpp-")]


def test_no_feed_points_to_the_removed_section_feeds():
    assert len(RPP) == 26
    assert not [f.id for f in N.FEEDS if "rpp.pe/feed/" in f.url]
    assert N.FEED_BY_ID["rpp"].url == "https://rpp.pe/rss"  # el de portada sigue y no se toca


def test_each_section_searches_its_own_path_in_the_last_30_days():
    for f in RPP:
        q = parse_qs(urlsplit(f.url).query)["q"][0]
        path = f.home.removeprefix("https://rpp.pe/")
        want = 'site:rpp.pe "Madre de Dios" when:30d' if f.id == "rpp-madre-de-dios" else f"site:rpp.pe/{path} when:30d"
        assert q == want, f.id
        assert f.stale_days >= 7  # una sección regional de RPP publica pocas notas por semana


def test_the_search_for_puno_gives_the_huaico_from_rpp():
    f = N.FEED_BY_ID["rpp-puno"]
    body = (FIX / "gnews-rpp-puno-20261222.xml").read_bytes()
    found, status, _ = N.collect(lambda url: (200, body, "application/rss+xml", ""),
                                 datetime(2026, 12, 22, 21, tzinfo=timezone.utc), feeds=[f])
    assert status[0]["ok"] and status[0]["items"] == 10
    titles = [i["title"] for i in found]
    assert "Puno: al menos 23 muertos y más de 100 heridos por huaico en vía Interoceánica" in titles
    # El « - RPP Noticias» que Google Noticias agrega al titular se quita; el medio queda aparte.
    assert all(not t.endswith("RPP Noticias") for t in titles)
    assert {i["outlet"] for i in found} == {"RPP Noticias"}


def test_madre_de_dios_searches_the_region_name_because_google_does_not_index_its_section():
    """23-12-2026: site:rpp.pe/peru/madre-de-dios daba 0 notas en 30 días (la última indexada, del 29-10) con RPP
    publicando en la sección; site:rpp.pe "Madre de Dios" daba 71."""
    q = parse_qs(urlsplit(N.FEED_BY_ID["rpp-madre-de-dios"].url).query)["q"][0]
    assert q == 'site:rpp.pe "Madre de Dios" when:30d'
    assert N.FEED_BY_ID["rpp-madre-de-dios"].department == "17"
