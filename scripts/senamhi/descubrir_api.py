#!/usr/bin/env python3
"""Busca la API que llena la tabla de avisos del SENAMHI (app Angular desde el 17-12-2026).

Correr en la Mac del recolector (la página solo responde desde el Perú):
    python3 descubrir_api.py
Solo lee páginas públicas del SENAMHI. Deja el resultado en ~/Desktop/senamhi-api.json.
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
            return r.status, r.headers.get("content-type", ""), r.read(n)
    except urllib.error.HTTPError as e:
        return e.code, e.headers.get("content-type", ""), e.read(2000)
    except Exception as e:  # noqa: BLE001 - es un diagnóstico
        return None, type(e).__name__, str(e).encode()


def scripts(base, html):
    return {urljoin(base, s) for s in re.findall(r'<script[^>]+src="([^"]+\.js)"', html)}


def chunks(base, js):
    return {urljoin(base, c) for c in re.findall(r'["\'`(]\.?/?((?:chunk|main|polyfills)-[A-Z0-9]+\.js)', js)}


URL_RE = re.compile(r'https?://[A-Za-z0-9.\-]+(?::\d+)?(?:/[^"\'`\s<>\\)]*)?')
PATH_RE = re.compile(r'["\'`](/(?:api|rest|services|ws|v\d)[A-Za-z0-9_/\-.{}$?=&]*)["\'`]')


def main():
    out = {"pages": {}, "js": {}, "urls": [], "paths": [], "probes": {}}
    todo, seen = [], set()
    for p in PAGES:
        st, ct, body = get(p)
        html = body.decode("utf-8", "replace")
        out["pages"][p] = {"status": st, "type": ct, "bytes": len(body), "ng": re.findall(r'ng-version="([^"]+)"', html)}
        todo += sorted(scripts(p, html))
    while todo and len(seen) < 80:
        u = todo.pop(0)
        if u in seen:
            continue
        seen.add(u)
        st, ct, body = get(u)
        js = body.decode("utf-8", "replace")
        out["js"][u] = {"status": st, "bytes": len(body)}
        todo += sorted(chunks(u, js) - seen)
        for m in URL_RE.findall(js):
            if not re.search(r"w3\.org|angular\.io|angular\.dev|github\.com|googleapis|gstatic|mozilla|schema\.org", m):
                out["urls"].append(m)
        out["paths"] += PATH_RE.findall(js)
        for k in re.findall(r'(?:apiUrl|baseUrl|urlApi|API_URL|apiBase|endpoint)\s*[:=]\s*["\'`]([^"\'`]+)', js):
            out["urls"].append(k)
    out["urls"] = sorted(set(out["urls"]))
    out["paths"] = sorted(set(out["paths"]))
    cand = [u for u in out["urls"] if re.search(r"api|aviso|rest|servic|json|ws", u, re.I) and "{" not in u][:40]
    for u in cand:
        st, ct, body = get(u, 300_000)
        out["probes"][u] = {"status": st, "type": ct, "bytes": len(body), "head": body[:400].decode("utf-8", "replace")}
    dest = Path.home() / "Desktop" / "senamhi-api.json"
    dest.write_text(json.dumps(out, ensure_ascii=False, indent=1))
    print(f"Páginas: {[(p, v['status'], v['bytes']) for p, v in out['pages'].items()]}")
    print(f"JS leídos: {len(out['js'])} · URL encontradas: {len(out['urls'])} · rutas /api: {len(out['paths'])}")
    for u, r in out["probes"].items():
        print(f"  {r['status']} {r['type'][:30]:30} {r['bytes']:>8}  {u}")
    print(f"Listo: {dest}")


if __name__ == "__main__":
    sys.exit(main())
