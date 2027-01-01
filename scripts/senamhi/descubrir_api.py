#!/usr/bin/env python3
"""Busca la API que llena la tabla de avisos del SENAMHI (app Angular desde el 17-12-2026).

Correr en la Mac del recolector (la página solo responde desde el Perú):
    python3 descubrir_api.py
Solo lee páginas públicas del SENAMHI. Deja el resultado en ~/Desktop/senamhi-api.json y, en
~/Desktop/senamhi-api-respuestas/, las respuestas de las rutas de avisos y el JavaScript leído (js.zip).
"""
import json, re, ssl, sys, time, urllib.request, zipfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.parse import urljoin

PAGES = ["https://www.senamhi.gob.pe/?p=aviso-meteorologico",
         "https://observatorio.senamhi.gob.pe/gestion-riesgo-desastres/avisos-meteorologicos"]
# El de python/enso/nombre.py, escrito aquí porque este archivo se baja solo.
UA = {"User-Agent": "proyecto-datos-abiertos/1.0 (programa automatico)",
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
#: La app tenía unos 350 archivos el 24-12-2026: con un tope de 250 quedó fuera el de los avisos.
MAX_JS = 1200
# El cliente de la app arma `${apiUrl}/${ruta}`: las rutas van sin barra inicial (meteorology/uv/stations/current).
CALL_RE = re.compile(r'\.(?:get|prefetch)\(\s*([`"\'])((?:[a-z]|\$\{)[^`"\']*)\1')
# Base guardada en una variable o campo de la clase: base=`risks/weather-warnings` … get(`${this.base}/active`).
BASE_RE = re.compile(r'\b([A-Za-z_$][\w$]*)=([`"\'])([a-z][a-z0-9-]*(?:/[a-z0-9-]+)+)\2')
WARN_RE = re.compile(r"warn|aviso|alert|risk|advisor", re.I)
VAR_RE = re.compile(r"\$\{[^}]*\}")
KINDS = ("weather", "meteorological", "active", "current")
PATH_RE = re.compile(r'["\'`](/(?:api|rest|services|ws|v\d)[A-Za-z0-9_/\-.{}$?=&]*)["\'`]')


SKIP_RE = re.compile(r"w3\.org|angular\.io|angular\.dev|github\.com|googleapis|gstatic|mozilla|schema\.org")
KEY_RE = re.compile(r'(?:apiUrl|baseUrl|urlApi|API_URL|apiBase|endpoint)\s*[:=]\s*["\'`]([^"\'`]+)')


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
    bases = {m.group(1): m.group(3) for m in BASE_RE.finditer(js)}
    for m in CALL_RE.finditer(js):
        path = re.sub(r"^\$\{(?:this\.)?([\w$]+)\}", lambda v: bases.get(v.group(1), v.group(0)), m.group(2))
        if "/" in path and not path.startswith("${"):
            out["calls"].setdefault(path, js[max(0, m.start() - 300):m.end() + 300])
    for m in API_RE.finditer(js):
        out["api"].setdefault(m.group(1), js[max(0, m.start() - 200):m.end() + 200])


def read_js(out, todo, archive):
    seen, todo = set(), set(todo)
    with ThreadPoolExecutor(6) as pool:
        while todo and len(seen) < MAX_JS:
            batch = sorted(todo)[:MAX_JS - len(seen)]
            seen |= set(batch)
            todo = set()
            for u, (st, _, body, _) in zip(batch, pool.map(get, batch)):
                js = body.decode("utf-8", "replace")
                out["js"][u] = {"status": st, "bytes": len(body)}
                archive.writestr(u.rsplit("/", 1)[-1], body)
                todo |= chunks(u, js) - seen
                scan_js(out, u, js)


def candidates(paths):
    """Las rutas de avisos, con cada variable reemplazada por los valores probables; nunca un detalle por id."""
    found = []
    for p in sorted(p.split("?")[0] for p in paths if WARN_RE.search(p)):
        found += [p] if "${" not in p else [VAR_RE.sub(k, p) for k in KINDS]
    return list(dict.fromkeys(found))[:60]


def first_ids(body):
    """Hasta dos ``id`` de la lista que trae la respuesta (``data`` o una lista dentro de ``data``)."""
    try:
        data = json.loads(body).get("data")
    except (ValueError, AttributeError):
        return []
    lists = [data] + (list(data.values()) if isinstance(data, dict) else [])
    rows = next((v for v in lists if isinstance(v, list) and v and isinstance(v[0], dict)), [])
    return [str(row["id"]) for row in rows[:2] if row.get("id") is not None]


def ask(out, folder, url, name):
    st, ct, body, _ = get(url, 3_000_000)
    out["probes"][url] = {"status": st, "type": ct, "bytes": len(body), "head": body[:400].decode("utf-8", "replace")}
    if st == 200 and "json" in ct:
        (folder / (re.sub(r"[^A-Za-z0-9._-]+", "__", name) + ".json")).write_bytes(body)
    time.sleep(0.3)
    return body if st == 200 else b""


def probe_api(out, folder, api="https://servicios.senamhi.gob.pe/api"):
    """Las rutas de avisos y, con los ``id`` de cada lista, el detalle de sus primeros avisos."""
    for path in candidates(out["calls"]):
        body = ask(out, folder, f"{api}/{path}", path)
        details = [p for p in out["calls"] if re.fullmatch(re.escape(path) + r"/\$\{[^}]*\}", p)]
        for i in first_ids(body) if details else []:
            ask(out, folder, f"{api}/{path}/{i}", f"{path}/{i}")


def main():
    out = {"pages": {}, "js": {}, "urls": [], "paths": [], "api": {}, "calls": {}, "probes": {}}
    folder = Path.home() / "Desktop" / "senamhi-api-respuestas"
    folder.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(folder / "js.zip", "w", zipfile.ZIP_DEFLATED) as archive:
        read_js(out, read_pages(out), archive)
    out["urls"], out["paths"] = sorted(set(out["urls"])), sorted(set(out["paths"]))
    probe_api(out, folder)
    dest = Path.home() / "Desktop" / "senamhi-api.json"
    dest.write_text(json.dumps(out, ensure_ascii=False, indent=1))
    print(f"Páginas: {[(p, v['status'], v['bytes']) for p, v in out['pages'].items()]}")
    missing = [u for u, v in out["js"].items() if v["status"] != 200]
    print(f"Archivos que no respondieron: {len(missing)}")
    print(f"JS leídos: {len(out['js'])} · URL encontradas: {len(out['urls'])} · rutas de la API: {len(out['calls'])}")
    for u, r in out["probes"].items():
        print(f"  {r['status']} {r['type'][:30]:30} {r['bytes']:>8}  {u}")
    print(f"Listo: {dest}")


if __name__ == "__main__":
    sys.exit(main())
