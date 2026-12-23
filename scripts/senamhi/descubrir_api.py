#!/usr/bin/env python3
"""Busca la API que llena la tabla de avisos del SENAMHI (app Angular desde el 17-12-2026).

Correr en la Mac del recolector (la página solo responde desde el Perú):
    python3 descubrir_api.py
Solo lee páginas públicas del SENAMHI. Deja el resultado en ~/Desktop/senamhi-api.json y las respuestas JSON de la
API que no necesitan parámetros en ~/Desktop/senamhi-api-respuestas/.
"""
import json, re, ssl, sys, urllib.request
from pathlib import Path
from urllib.parse import urljoin

PAGES = ["https://www.senamhi.gob.pe/?p=aviso-meteorologico",
         "https://observatorio.senamhi.gob.pe/gestion-riesgo-desastres/avisos-meteorologicos"]
UA = {"User-Agent": "Mozilla/5.0 (observatorio-enso; lectura de avisos publicos)",
      "Accept": "application/json, text/plain, */*"}
CTX = ssl.create_default_context()


def get(url, n=4_000_000):
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=30, context=CTX) as r:
            return r.status, r.headers.get("content-type", ""), r.read(n), r.geturl()
    except urllib.error.HTTPError as e:
        return e.code, e.headers.get("content-type", ""), e.read(2000), url
    except Exception as e:  # noqa: BLE001 - es un diagnóstico
        return None, type(e).__name__, str(e).encode(), url


def scripts(page, html):
    """Los ``src`` se resuelven contra el ``<base href>`` del documento (Angular usa ``/``), no contra la página."""
    m = re.search(r'<base[^>]+href="([^"]*)"', html)
    base = urljoin(page, m.group(1)) if m else page
    return {urljoin(base, s) for s in re.findall(r'<script[^>]+src="([^"]+\.js)"', html)}


def chunks(base, js):
    return {urljoin(base, c) for c in re.findall(r'["\'`(]\.?/?((?:chunk|main|polyfills)-[A-Za-z0-9_-]+\.js)', js)}


URL_RE = re.compile(r'https?://[A-Za-z0-9.\-]+(?::\d+)?(?:/[^"\'`\s<>\\)]*)?')
API_RE = re.compile(r"(?:apiUrl\}|\$\{[^}]{1,60}\})(/(?:[^`]*(?:warn|aviso|alert|management))[^`]{0,200})`", re.I)
PATH_RE = re.compile(r'["\'`](/(?:api|rest|services|ws|v\d)[A-Za-z0-9_/\-.{}$?=&]*)["\'`]')


SKIP_RE = re.compile(r"w3\.org|angular\.io|angular\.dev|github\.com|googleapis|gstatic|mozilla|schema\.org")
KEY_RE = re.compile(r'(?:apiUrl|baseUrl|urlApi|API_URL|apiBase|endpoint)\s*[:=]\s*["\'`]([^"\'`]+)')
CAND_RE = re.compile(r"api|aviso|rest|servic|json|ws", re.I)


def read_pages(out):
    todo = []
    for p in PAGES:
        st, ct, body, final = get(p)
        html = body.decode("utf-8", "replace")
        out["pages"][p] = {"status": st, "type": ct, "bytes": len(body), "final": final,
                           "ng": re.findall(r'ng-version="([^"]+)"', html)}
        todo += sorted(scripts(final, html))
    return todo


def scan_js(out, url, js):
    out["urls"] += [m for m in URL_RE.findall(js) if not SKIP_RE.search(m)] + KEY_RE.findall(js)
    out["paths"] += PATH_RE.findall(js)
    for m in API_RE.finditer(js):
        out["api"].setdefault(m.group(1), js[max(0, m.start() - 200):m.end() + 200])


def read_js(out, todo):
    seen = set()
    while todo and len(seen) < 250:
        u = todo.pop(0)
        if u in seen:
            continue
        seen.add(u)
        st, _, body, _ = get(u)
        js = body.decode("utf-8", "replace")
        out["js"][u] = {"status": st, "bytes": len(body)}
        todo += sorted(chunks(u, js) - seen)
        scan_js(out, u, js)


def probe_api(out, api="https://servicios.senamhi.gob.pe/api"):
    """Cada ruta de la API sin parámetros (``${…}``): su respuesta entera, para las pruebas del lector."""
    folder = Path.home() / "Desktop" / "senamhi-api-respuestas"
    folder.mkdir(exist_ok=True)
    for path in sorted(p.split("?")[0] for p in out["api"] if "${" not in p)[:60]:
        st, ct, body, _ = get(api + path, 3_000_000)
        out["probes"][api + path] = {"status": st, "type": ct, "bytes": len(body), "head": body[:400].decode("utf-8", "replace")}
        if st == 200 and "json" in ct:
            (folder / (path.strip("/").replace("/", "__") + ".json")).write_bytes(body)


def probe(out):
    for u in [u for u in out["urls"] if CAND_RE.search(u) and "{" not in u][:40]:
        st, ct, body, _ = get(u, 300_000)
        out["probes"][u] = {"status": st, "type": ct, "bytes": len(body), "head": body[:400].decode("utf-8", "replace")}


def main():
    out = {"pages": {}, "js": {}, "urls": [], "paths": [], "api": {}, "probes": {}}
    read_js(out, read_pages(out))
    out["urls"], out["paths"] = sorted(set(out["urls"])), sorted(set(out["paths"]))
    probe(out)
    probe_api(out)
    dest = Path.home() / "Desktop" / "senamhi-api.json"
    dest.write_text(json.dumps(out, ensure_ascii=False, indent=1))
    print(f"Páginas: {[(p, v['status'], v['bytes']) for p, v in out['pages'].items()]}")
    print(f"JS leídos: {len(out['js'])} · URL encontradas: {len(out['urls'])} · rutas de la API: {len(out['api'])}")
    for u, r in out["probes"].items():
        print(f"  {r['status']} {r['type'][:30]:30} {r['bytes']:>8}  {u}")
    print(f"Listo: {dest}")


if __name__ == "__main__":
    sys.exit(main())
