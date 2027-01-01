"""Comprueba los enlaces «fuente en vivo» y «documentación» que el sitio muestra junto a cada fuente.

Un enlace roto no rompe ningún dato, así que nadie lo veía: la página de documentación de PSL para Niño 1+2
(``/data/timeseries/month/DS/NINO12/``) respondía HTTP 200 con «Page Not Found» (el identificador correcto distingue
mayúsculas: ``Nino12``) y estuvo así semanas; la portada de ``feeds.bbci.co.uk`` responde 404. Esta herramienta pide
cada enlace del registro (``home``), de las fuentes oficiales (``Source.docs``) y de la lista de desvíos del mapa
(``assets/capas/desvios.json``: sin la página que lo dijo, nadie puede comprobar una ruta), y lo clasifica:

* ``ok``: respondió con contenido;
* ``roto``: 404/410, u otro 4xx que no es un bloqueo;
* ``soft-404``: HTTP 200 con una página de «no encontrada» en su ``<title>`` o su primer ``<h1>`` (español e inglés),
  o una página de documentación que no nombra el archivo que documenta (``MENTIONS``: la de PSL se arma en el
  navegador, así que su «Page Not Found» no está en el HTML; la lista de índices sí nombra ``nina1.anom.data``);
* ``404-general``: 404 también en la portada del servidor: así rechaza a la red de GitHub ``news.un.org``, cuyas
  páginas abren bien desde otras redes (24-12-2026). No se sabe si el enlace sirve;
* ``bloqueo`` (verificación antirobots, ``enso.reach.classify``), ``5xx`` y ``sin-respuesta``: no se sabe si el
  enlace sirve; se informan aparte y no hacen fallar (las páginas del Estado peruano no responden fuera del Perú).

Uso::

    python -m tools.check_links [--only url ...] [--json salida.json]

Sale con 0 si ningún enlace está roto, 1 si hay alguno ``roto`` o ``soft-404`` (los lista, con qué fuente lo usa y
qué se vio) y 2 si no se pudo comprobar nada. Corre cada semana en ``probe-sources.yml``.
"""

from __future__ import annotations

import argparse
import html
import json
import re
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import httpx

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from enso.fetch import UA, ssl_context  # noqa: E402
from enso.reach import classify  # noqa: E402

#: Frases de una página «no encontrada» en el título o el primer encabezado (minúsculas, sin tildes).
NOT_FOUND_RE = re.compile(r"page not found|not found|\b404\b|pagina no encontrada|no se encuentra disponible|"
                          r"no existe|algo anda mal|error 404|no encontrad[oa]", re.I)
#: La página que solo dice que su contenido se mudó, con HTTP 200 (el ONI del CPC, visto el 28-12-2026).
MOVED_RE = re.compile(r"\b(?:this page has moved|esta pagina se (?:mudo|traslado|ha movido))\b", re.I)
_TITLE_RE = re.compile(r"<title[^>]*>(.*?)</title>", re.I | re.S)
_H1_RE = re.compile(r"<h1[^>]*>(.*?)</h1>", re.I | re.S)
_TAG_RE = re.compile(r"<[^>]+>")

#: Páginas de documentación que se arman en el navegador: su HTML debe nombrar el archivo que documentan.
MENTIONS = {
    "https://psl.noaa.gov/data/climateindices/list/#Nina12": "/data/correlation/nina1.anom.data",
    "https://psl.noaa.gov/data/climateindices/list/#Nina34": "/data/correlation/nina34.anom.data",
}
#: Clases de ``classify`` que no dicen si el enlace sirve.
UNKNOWN = {"challenge": "bloqueo", "http-5xx": "5xx", "timeout": "sin-respuesta", "connect": "sin-respuesta",
           "dns": "sin-respuesta", "tls": "sin-respuesta", "http-403": "bloqueo"}
#: El servidor respondió, pero no a esta red o a este programa: el portal de datos del Estado contesta 418 fuera del Perú y abre bien en un
#: navegador (30-12-2026). No dice nada del enlace.
RECHAZO = (401, 403, 418, 429, 451)


#: Los desvíos y las rutas alternas del mapa, con la página donde se leyó cada uno (docs/tablero/desvios.md).
DESVIOS = Path(__file__).resolve().parents[2] / "public" / "assets" / "capas" / "desvios.json"
_DE_DESVIOS = "desvios:"


def de_desvios(doc: dict) -> dict[str, list[str]]:
    """``{url: ["desvios:<fuente>"]}`` de una lista de desvíos, con el mapa oficial al que manda."""
    out: dict[str, list[str]] = {doc["mapaOficial"]: [f"{_DE_DESVIOS}mapaOficial"]}
    for clave, fuente in doc["fuentes"].items():
        out.setdefault(fuente["url"], []).append(_DE_DESVIOS + clave)
    return out


def links() -> dict[str, list[str]]:
    """``{url: [fuentes que lo muestran]}``: el ``home`` de cada entrada del registro, el ``docs`` de cada fuente
    oficial y las páginas donde se leyó cada desvío del mapa."""
    from enso import registry
    from enso.observatory import SOURCES

    out: dict[str, list[str]] = {}
    for e in registry.build(reach={})["sources"]:
        if e.get("home"):
            out.setdefault(e["home"], []).append(e["id"])
    for s in SOURCES:
        if s.docs:
            out.setdefault(s.docs, []).append(s.id)
    for url, quienes in de_desvios(json.loads(DESVIOS.read_text(encoding="utf-8"))).items():
        out.setdefault(url, []).extend(quienes)
    return out


def _plain(s: str) -> str:
    import unicodedata

    s = html.unescape(_TAG_RE.sub(" ", s))
    return "".join(c for c in unicodedata.normalize("NFD", s) if unicodedata.category(c) != "Mn").strip()


def soft_404(body: str) -> str:
    """El título o el primer ``<h1>`` de una página «no encontrada», o ``""``."""
    for rx in (_TITLE_RE, _H1_RE):
        m = rx.search(body[:200_000])
        if m and NOT_FOUND_RE.search(_plain(m.group(1))):
            return _plain(m.group(1))[:120]
    return ""


def judge(url: str, status, body: bytes, error: str = "", headers=None) -> tuple[str, str]:
    """(veredicto, detalle) de una respuesta: ``ok``, ``roto``, ``soft-404`` o una de ``UNKNOWN``."""
    cls = classify(status, body, error, headers)
    if cls == "http-4xx" and status in (404, 410):
        return "roto", f"HTTP {status}"
    if status in RECHAZO:
        return "bloqueo", f"HTTP {status}: el servidor rechaza a esta red o a este programa"
    if cls in UNKNOWN:
        return UNKNOWN[cls], error[:120] or f"HTTP {status}"
    return _content(url, status, body) if cls == "ok" else ("roto", f"HTTP {status} ({cls})")


def _content(url: str, status, body: bytes) -> tuple[str, str]:
    """Una respuesta 200 que por dentro dice que la página no está."""
    text = body.decode("utf-8", "replace")
    seen = soft_404(text)
    if seen:
        return "soft-404", f"HTTP {status} con la página «{seen}»"
    if MOVED_RE.search(_plain(text)):
        return "soft-404", f"HTTP {status} con una página que solo dice que se mudó"
    need = MENTIONS.get(url)
    if need and need not in text:
        return "soft-404", f"la página no nombra {need}, el archivo que documenta"
    return "ok", f"HTTP {status}"


def _home_is_404(url: str, client: httpx.Client) -> bool:
    """La portada del servidor también responde 404 (y el enlace no es la portada)."""
    home = httpx.URL(url).join("/")
    if home == httpx.URL(url):
        return False
    try:
        return client.get(home).status_code == 404
    except httpx.HTTPError:
        return False


def check(url: str, client: httpx.Client) -> tuple[str, str]:
    try:
        r = client.get(url)
    except httpx.HTTPError as exc:
        return judge(url, None, b"", f"{type(exc).__name__}: {exc}")
    verdict = judge(url, r.status_code, r.content, headers=r.headers)
    if r.status_code == 404 and _home_is_404(url, client):
        return "404-general", "HTTP 404, igual que la portada del servidor: puede ser un rechazo a esta red"
    return verdict


def run(urls: dict[str, list[str]], workers: int = 8) -> dict[str, dict]:
    client = httpx.Client(timeout=30, follow_redirects=True, headers={"User-Agent": UA}, verify=ssl_context())
    with client, ThreadPoolExecutor(workers) as pool:
        verdicts = dict(zip(urls, pool.map(lambda u: check(u, client), urls)))
    return {u: {"verdict": v, "detail": d, "sources": urls[u]} for u, (v, d) in verdicts.items()}


def _arreglo(sources: list[str]) -> str:
    """Dónde se corrige un enlace roto, según quién lo muestra."""
    if all(s.startswith(_DE_DESVIOS) for s in sources):
        return ("Buscar otra fuente de esa ruta y cambiarla en public/assets/capas/desvios.json; si no hay, "
                "pasar la ruta a «duda».")
    return "Corregir el «docs» de la fuente (enso/observatory.py) o el «home» del feed (enso/news.py)."


def report(res: dict[str, dict]) -> int:
    bad = {u: r for u, r in res.items() if r["verdict"] in ("roto", "soft-404")}
    unknown = {u: r for u, r in res.items() if r["verdict"] not in ("ok", "roto", "soft-404")}
    for u, r in sorted(bad.items()):
        print(f"ROTO  {u}: {r['verdict']}, {r['detail']}. Lo muestran: {', '.join(r['sources'][:5])}. "
              + _arreglo(r["sources"]))
    for u, r in sorted(unknown.items()):
        print(f"NO SE SABE  {u}: {r['verdict']}, {r['detail']}")
    ok = len(res) - len(bad) - len(unknown)
    print(f"{ok} enlaces bien, {len(bad)} rotos, {len(unknown)} sin comprobar (bloqueo, 5xx o sin respuesta).")
    if not ok and not bad:
        return 2  # nada respondió: no se pudo comprobar, no es «todo bien»
    return 1 if bad else 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--only", nargs="*", help="comprobar solo estos URL")
    ap.add_argument("--json", type=Path, help="guardar el resultado en este archivo")
    args = ap.parse_args(argv)
    urls = links()
    if args.only:
        urls = {u: urls.get(u, ["(a mano)"]) for u in args.only}
    res = run(urls)
    if args.json:
        args.json.write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    return report(res)


if __name__ == "__main__":
    sys.exit(main())
