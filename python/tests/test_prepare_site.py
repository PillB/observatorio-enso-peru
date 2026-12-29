"""El sitio preparado para otro servidor no remite al repositorio."""

import shutil
from pathlib import Path

import pytest

from tools.prepare_site import REPO_HOST, prepare

PUBLIC = Path(__file__).resolve().parents[2] / "public"


@pytest.fixture
def site(tmp_path):
    d = tmp_path / "site"
    shutil.copytree(PUBLIC, d, ignore=shutil.ignore_patterns("data"))
    return d


@pytest.mark.nucleo
def test_rewrites_address_and_hides_repo(site):
    prepare(site, "https://observatorio-enso.pages.dev", hide_repo=True, cloudflare=True)
    for f in site.rglob("*"):
        if f.is_file() and f.suffix in {".html", ".js", ".txt", ".xml", ".webmanifest"}:
            text = f.read_text(encoding="utf-8")
            assert "pillb.github.io" not in text, f
            assert REPO_HOST not in text, f
    index = (site / "index.html").read_text(encoding="utf-8")
    assert '<link rel="canonical" href="https://observatorio-enso.pages.dev/">' in index
    assert 'content="https://observatorio-enso.pages.dev/og-image.png"' in index
    assert 'id="admin-link" href="admin/"' in index  # en Cloudflare la consola sí funciona y se enlaza
    assert 'href="/assets/css/app.css"' in (site / "404.html").read_text(encoding="utf-8")
    assert "Sitemap: https://observatorio-enso.pages.dev/sitemap.xml" in (site / "robots.txt").read_text()
    headers = (site / "_headers").read_text()
    assert "Access-Control-Allow-Origin: *" in headers
    # Las copias de páginas de terceros nunca ejecutan nada en el dominio del sitio.
    archive = headers.split("\n/data/archive/*\n")[1].split("\n\n")[0]
    assert "Content-Security-Policy: sandbox; default-src 'none'" in archive


@pytest.mark.parametrize("folder", ["/data/archive/*", "/data/news/*"])
def test_search_engines_do_not_keep_the_news_after_a_note_is_withdrawn(site, folder):
    """Las notas nombran a personas: un buscador no debe seguir mostrándolas después de retirarlas de aquí."""
    prepare(site, "https://enso-peru.pages.dev", hide_repo=True, cloudflare=True)
    rules = {b.split("\n")[0]: b for b in (site / "_headers").read_text().split("\n\n")}
    assert "X-Robots-Tag: noindex" in rules[folder]


@pytest.mark.nucleo
@pytest.mark.parametrize("carpeta", ["/admin/*", "/tablero/*"])
def test_private_pages_are_not_indexed_cached_or_framed(site, carpeta):
    prepare(site, "https://observatorio-enso.pages.dev", hide_repo=True, cloudflare=True)
    reglas = (site / "_headers").read_text().split(f"\n{carpeta}\n")[1].split("\n\n")[0]
    faltan = [r for r in ("noindex", "no-store", "default-src 'self'", "frame-ancestors 'none'") if r not in reglas]
    assert faltan == []


def test_subpath_and_repo_kept_by_default(site):
    prepare(site, "https://example.org/enso/", hide_repo=False, cloudflare=False)
    assert 'href="/enso/assets/css/app.css"' in (site / "404.html").read_text(encoding="utf-8")
    index = (site / "index.html").read_text(encoding="utf-8")
    assert REPO_HOST in index
    # Sin Cloudflare no hay consola: el botón «Ingresar» no se publica.
    assert "admin/" not in index and "admin-link" not in index
    assert not (site / "_headers").exists()


def test_rejects_plain_http(site):
    with pytest.raises(ValueError):
        prepare(site, "http://example.org/", hide_repo=True, cloudflare=False)


@pytest.mark.nucleo
def test_code_leak_fails(site):
    (site / "assets" / "extra.js").write_text("// https://github.com/PillB/observatorio-enso-peru", encoding="utf-8")
    with pytest.raises(RuntimeError, match="extra.js"):
        prepare(site, "https://observatorio-enso.pages.dev/", hide_repo=True, cloudflare=False)
