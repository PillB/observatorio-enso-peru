"""Copias archivadas servidas por el sitio: extensiones seguras y páginas escapadas."""

from datetime import date
from types import SimpleNamespace

import pytest

from enso import archive


def test_third_party_markup_is_stored_as_text():
    assert archive.kind(b"%PDF-1.7 ...") == "pdf"
    assert archive.kind(b"<html><script>alert(1)</script></html>") == "txt"
    assert archive.kind(b'<?xml version="1.0"?><rss/>') == "txt"
    assert archive.kind(b'{"a": 1}', "application/json") == "json"
    assert archive.kind(b"{not json", "application/json") == "txt"
    assert archive.kind(b"a,b\n1,2\n", url="https://x/y.csv") == "csv"
    assert archive.kind(b"<html>", "text/csv") == "txt"
    assert archive.source_path("cpc-oni", b"1950 1 -1.5").endswith(".txt")


def test_carry_accepts_only_archive_paths(tmp_path):
    w = archive.Writer(tmp_path)
    got = {}
    fetch = lambda rel: got.setdefault(rel, b"%PDF-1.4 old")
    assert archive.carry(w, "../../etc/passwd", fetch) is None
    assert archive.carry(w, "archive/sources/x/../../../a.pdf", fetch) is None
    assert archive.carry(w, "https://evil.example/a.pdf", fetch) is None
    assert not got
    rel = "archive/sources/enfen-comunicados/0123456789ab.pdf"
    assert archive.carry(w, rel, fetch) == rel
    assert (tmp_path / rel).read_bytes() == b"%PDF-1.4 old"
    assert w.files[rel]["carried"] is True


@pytest.mark.nucleo
def test_news_day_page_escapes_feed_text(tmp_path):
    w = archive.Writer(tmp_path)
    feeds = {"f1": SimpleNamespace(url="https://medio.pe/feed", name="Medio <b>")}
    items = [{"id": "abc123", "first_seen": "2026-10-20T10:00:00+00:00", "published": "2026-10-20T09:00:00+00:00",
              "feed": "f1", "outlet": "Medio", "title": "Lluvias <script>alert(1)</script>",
              "summary": "Huaico & \"desborde\"", "link": "https://medio.pe/nota?x=1&y=2"},
             {"id": "old", "first_seen": "2025-01-01T00:00:00+00:00", "feed": "f1", "title": "Vieja",
              "link": "https://medio.pe/vieja"}]
    pages = archive.write_news_days(w, items, feeds, {"f1": "archive/feeds/f1.txt"}, {"abc123"}, date(2026, 10, 21))
    assert pages == ["archive/news/2026-10-20.html"]
    text = (tmp_path / pages[0]).read_text(encoding="utf-8")
    assert "<script>" not in text and "&lt;script&gt;" in text
    assert 'id="abc123"' in text
    assert 'href="https://medio.pe/nota?x=1&amp;y=2"' in text
    assert 'href="../feeds/f1.txt"' in text
    assert "Content-Security-Policy" in text
    assert archive.news_page(items[0]) == "archive/news/2026-10-20.html#abc123"


def test_news_day_older_than_the_window_is_kept_when_an_item_in_it_was_published_inside(tmp_path):
    """El mapa de alertas elige los avisos por su fecha de publicación (7 días) y enlaza la página del día en que se
    vieron por primera vez. Un aviso visto el 1 de octubre y publicado (revisado) el 18 de diciembre está en el mapa
    del 21 de diciembre: su página tiene que existir aunque tenga 81 días (la ventana es de 60)."""
    from datetime import date

    from enso.archive import NEWS_DAYS, Writer, news_page, write_news_days

    assert NEWS_DAYS == 60
    old_revised = {"id": "a1", "title": "Aviso revisado", "first_seen": "2026-10-01T10:00:00Z",
                   "published": "2026-12-18T10:00:00Z", "link": "https://x/a1"}
    old_only = {"id": "b2", "title": "Nota vieja", "first_seen": "2026-09-30T10:00:00Z",
                "published": "2026-09-30T09:00:00Z", "link": "https://x/b2"}
    # Borde: el 22 de octubre está justo dentro (21 dic − 60 días = 22 oct); el 21 de octubre, justo fuera.
    edge_in = {"id": "c3", "title": "En el borde", "first_seen": "2026-10-22T00:00:00Z", "link": "https://x/c3"}
    edge_out = {"id": "d4", "title": "Fuera del borde", "first_seen": "2026-10-21T23:59:59Z", "link": "https://x/d4"}
    w = Writer(tmp_path)
    written = write_news_days(w, [old_revised, old_only, edge_in, edge_out], {}, {}, set(), date(2026, 12, 21))
    assert written == ["archive/news/2026-10-01.html", "archive/news/2026-10-22.html"]
    assert news_page(old_revised).split("#")[0] in written
    assert 'id="a1"' in (tmp_path / "archive/news/2026-10-01.html").read_text(encoding="utf-8")
