"""Dibuja el sitio publicado con el documento recién armado y guarda lo que se ve. La API con cuenta no se toca: se responde aquí con lo que armó este trabajo."""
import json, pathlib, re, sys, time
from datetime import datetime, timedelta, timezone

from playwright.sync_api import sync_playwright

T = pathlib.Path(sys.argv[1]); SITIO = "https://enso-peru.pages.dev"
EXT = json.loads((T / "externo.json").read_text()); PRO = T / "prospectiva.json"
PRO = json.loads(PRO.read_text()) if PRO.exists() else None
OUT = T / "vistas"; OUT.mkdir(exist_ok=True); TOTAL0 = time.time()
ERR, HECHO = [], []


def estado(route):
    ruta = route.request.url.split("/api/tablero/")[1].split("?")[0]
    ahora = datetime.now(timezone.utc)
    if ruta in ("publico", "tormentas", "radar", "salud"):
        return route.continue_()
    acceso = {"pantallas": ["amanecio", "viene", "detalle", "indicadores"], "interno": False}
    cuerpo = {"me": {"usuario": "captura", "veTablero": True, "expiresAt": (ahora + timedelta(hours=9)).strftime("%Y-%m-%dT%H:%M:%SZ")},
              "estado": {"externo": EXT, "interno": None, "hechos": None, "prospectiva": PRO, "acceso": acceso}}.get(ruta)
    if cuerpo is None:
        return route.fulfill(status=404, json={"error": "no"})
    route.fulfill(status=200, headers={"ETag": '"c"', "Date": ahora.strftime("%a, %d %b %Y %H:%M:%S GMT")}, json=cuerpo)


def guarda(page, nombre, sel, foto=False):
    try:
        h = page.evaluate("s => { const e = document.querySelector(s); return e ? {html: e.outerHTML, texto: e.innerText} : null }", sel)
        (OUT / f"{nombre}.json").write_text(json.dumps(h, ensure_ascii=False)); HECHO.append(nombre)
        if foto:
            page.screenshot(path=str(OUT / f"{nombre}.jpg"), type="jpeg", quality=55)
    except Exception as e:
        ERR.append([nombre, str(e)[:300]])


def intenta(nombre, f):
    try:
        f()
    except Exception as e:
        ERR.append([nombre, str(e)[:300]])


def toca(page, sel):
    page.locator(sel).first.click(timeout=4000); page.wait_for_timeout(250)


def abre(b, ruta, ancho=1366, alto=768, antes=""):
    ctx = b.new_context(viewport={"width": ancho, "height": alto}, locale="es-PE", timezone_id="America/Lima")
    if antes:
        ctx.add_init_script(antes)
    page = ctx.new_page(); page.on("pageerror", lambda e: ERR.append(["pagina", str(e)[:300]]))
    page.route("**/api/tablero/**", estado)
    page.goto(f"{SITIO}/tablero/{ruta}", wait_until="load"); page.wait_for_timeout(3500)
    return page


def cierra(page):
    page.evaluate("document.querySelector('#detalle')?.open && document.querySelector('#detalle').close()"); page.wait_for_timeout(80)


def ids(page, attr, dentro="#pantallas"):
    return page.evaluate("([a, d]) => [...new Set([...document.querySelectorAll(d + ' [data-' + a + ']')].filter(e => e.offsetParent !== null).map(e => e.getAttribute('data-' + a)))]", [attr, dentro])


def amanecio(b):
    page = abre(b, "#/")
    for p in ("temporada", "mes", "semana", "hoy"):
        intenta(p, lambda: toca(page, f"#pantallas [data-periodo='{p}']"))
        guarda(page, f"amanecio-{p}", "#pantallas", True)
        for k in ids(page, "lista"):
            if ":" in k: continue
            intenta(k, lambda: (page.evaluate("k => document.querySelector(`#pantallas [data-lista='${k}']`).click()", k), page.wait_for_timeout(120)))
            guarda(page, f"lista-{p}-{k}", "#detalle"); cierra(page)
        for k in ids(page, "tema"):
            intenta(k, lambda: (page.evaluate("k => document.querySelector(`#pantallas [data-tema='${k}']`).click()", k), page.wait_for_timeout(120)))
            guarda(page, f"tema-{p}-{k}", "#detalle"); cierra(page)
        for k in ids(page, "kpi"):
            intenta(k, lambda: (page.evaluate("k => document.querySelector(`#pantallas [data-kpi='${k}']`).click()", k), page.wait_for_timeout(200)))
            guarda(page, f"kpi-{p}-{k}", "#pantallas .tb-mapa-y"); cierra(page)
        intenta("coinciden", lambda: toca(page, "#pantallas [data-capa='coinciden']"))
        intenta("lugares", lambda: toca(page, "#pantallas [data-lugares]"))
        guarda(page, f"lugares-{p}", "#detalle"); cierra(page)
    # cada capa, por departamento y por lugar
    vistas = set(); cola = ids(page, "capa")
    while cola:
        c = cola.pop(0)
        if c in vistas: continue
        vistas.add(c)
        intenta(c, lambda: toca(page, f"#pantallas [data-capa='{c}']"))
        page.wait_for_timeout(500); guarda(page, f"capa-{c}", "#pantallas .tb-mapa-y", True)
        for extra in ("corte", "gente"):
            if page.locator(f"#pantallas [data-{extra}]").count():
                intenta(extra, lambda: toca(page, f"#pantallas [data-{extra}]")); page.wait_for_timeout(500)
                guarda(page, f"capa-{c}-{extra}", "#pantallas .tb-mapa-y")
                intenta(extra, lambda: toca(page, f"#pantallas [data-{extra}]"))
        cola += [x for x in ids(page, "capa") if x not in vistas]
    for d in ("20", "15", "04"):
        for c in ("coinciden", "grave", "lluvia", "quebradas"):
            intenta(c, lambda: toca(page, f"#pantallas [data-capa='{c}']"))
            intenta(d, lambda: page.evaluate("d => document.querySelector(`#pantallas path[data-depto='${d}']`).dispatchEvent(new MouseEvent('click', {bubbles: true}))", d)); page.wait_for_timeout(900)
            guarda(page, f"depto-{c}-{d}", "#pantallas .tb-mapa-y", c == "grave")
            intenta("pais", lambda: toca(page, "#pantallas [data-pais]"))
    for i in range(1, 26):
        d = f"{i:02d}"
        intenta(d, lambda: (page.evaluate("d => { const b = document.createElement('button'); b.dataset.lugar = d; b.id = 'x-cap'; document.querySelector('#pantallas').append(b); b.click(); b.remove(); }", d), page.wait_for_timeout(100)))
        guarda(page, f"lugar-{d}", "#detalle"); cierra(page)
    page.context.close()


def viene(b):
    page = abre(b, "#/viene"); guarda(page, "viene", "#pantallas", True)
    vistas, cola = set(), ids(page, "previsto")
    while cola:
        c = cola.pop(0)
        if c in vistas: continue
        vistas.add(c)
        intenta(c, lambda: page.evaluate("c => document.querySelector(`#pantallas [data-previsto='${c}']`).click()", c)); page.wait_for_timeout(250)
        guarda(page, f"viene-{c}", "#pantallas .tb-hoja:not([hidden])")
        for d in ids(page, "dia"):
            intenta(d, lambda: page.evaluate("d => document.querySelector(`#pantallas [data-dia='${d}']`).click()", d)); page.wait_for_timeout(200)
            guarda(page, f"viene-{c}-{d}", "#pantallas .tb-hoja:not([hidden])")
        cola += [x for x in ids(page, "previsto") if x not in vistas]
    for t in ids(page, "previstos"):
        intenta(t, lambda: page.evaluate("d => document.querySelector(`#pantallas [data-previstos='${d}']`).click()", t)); page.wait_for_timeout(150)
        guarda(page, f"vtema-{t}", "#detalle"); cierra(page)
    for a in ("tabla", "zonas", "verificacion", "fuentes"):
        if page.locator(f"#pantallas [data-{a}]").count():
            intenta(a, lambda: page.evaluate("a => document.querySelector(`#pantallas [data-${a}]`).click()", a)); page.wait_for_timeout(150)
            guarda(page, f"ventana-{a}", "#detalle"); cierra(page)
    for i in range(1, 26):
        d = f"{i:02d}"
        intenta(d, lambda: (page.evaluate("d => { const b = document.createElement('button'); b.dataset.depto = d; document.querySelector('#pantallas').append(b); b.click(); b.remove(); }", d), page.wait_for_timeout(100)))
        guarda(page, f"viene-depto-{d}", "#detalle"); cierra(page)
    page.context.close()


def detalle(b):
    page = abre(b, "#/detalle")
    for h in page.evaluate("[...document.querySelectorAll('#pantallas .tb-sub a')].map(a => a.getAttribute('href'))"):
        intenta(h, lambda: page.evaluate("h => { location.hash = h }", h)); page.wait_for_timeout(500)
        n = h.split("/")[-1]; guarda(page, f"detalle-{n}", "#pantallas .tb-hoja:not([hidden])", True)
        for a in ("agua", "transporte"):
            if n == a and page.locator(f"#pantallas [data-{a}='mapa']").count():
                intenta(a, lambda: toca(page, f"#pantallas [data-{a}='mapa']")); page.wait_for_timeout(2500)
                guarda(page, f"detalle-{n}-mapa", "#pantallas .tb-hoja:not([hidden])", True)
    intenta("ind", lambda: page.evaluate("location.hash = '#/indicadores'")); page.wait_for_timeout(2500)
    guarda(page, "indicadores", "#pantallas .tb-hoja:not([hidden])", True)
    for k in ids(page, "indicador"):
        intenta(k, lambda: page.evaluate("k => document.querySelector(`#pantallas [data-indicador='${k}']`).click()", k)); page.wait_for_timeout(100)
        guarda(page, "ind-" + re.sub(r"[^\w-]", "_", k), "#detalle"); cierra(page)
    page.context.close()


def sala(b):
    page = abre(b, "#/", 1920, 1080)
    for p in ("temporada", "hoy"):
        intenta(p, lambda: toca(page, f"#pantallas [data-periodo='{p}']"))
        intenta("sala", lambda: page.evaluate("document.querySelector('#pantallas [data-sala]').click()")); page.wait_for_timeout(1200)
        guarda(page, f"sala-1-{p}", "#pantallas", True)
        intenta("viene", lambda: page.evaluate("location.hash = '#/viene'")); page.wait_for_timeout(900)
        guarda(page, f"sala-2-{p}", "#pantallas", True)
        intenta("sala", lambda: page.evaluate("document.querySelector('#pantallas [data-sala]').click()")); page.wait_for_timeout(500)
        intenta("vuelve", lambda: page.evaluate("location.hash = '#/'")); page.wait_for_timeout(500)
    page.emulate_media(media="print"); page.evaluate("window.dispatchEvent(new Event('beforeprint'))"); page.wait_for_timeout(500)
    guarda(page, "papel", "#pantallas", True); page.context.close()


def publicas(b):
    page = abre(b, "#/publico")
    for h in page.evaluate("[...document.querySelectorAll('#publica nav a')].map(a => a.getAttribute('href'))"):
        if not h.startswith("#/publico/"): continue
        intenta(h, lambda: page.evaluate("h => { location.hash = h }", h)); page.wait_for_timeout(6000)
        n = h.split("/")[-1]; guarda(page, f"publico-{n}", "#publica", True)
        if page.locator("#publica [data-agua='mapa'], #publica [data-transporte='mapa']").count():
            intenta(n, lambda: toca(page, "#publica [data-agua='mapa'], #publica [data-transporte='mapa']")); page.wait_for_timeout(2500)
            guarda(page, f"publico-{n}-mapa", "#publica", True)
    page.context.close()


def sitio(b):
    ctx = b.new_context(viewport={"width": 1366, "height": 900}, locale="es-PE", timezone_id="America/Lima"); page = ctx.new_page()
    bajados = {}
    def baja(r):
        u = r.url.split("?")[0]
        if "/data/" in u and u.startswith(SITIO) and r.status == 200 and u not in bajados:
            try: bajados[u] = r.body()
            except Exception: pass
    page.on("response", baja)
    page.goto(f"{SITIO}/#/", wait_until="load"); page.wait_for_timeout(5000)
    rutas = page.evaluate("[...new Set([...document.querySelectorAll('a[href^=\"#/\"]')].map(a => a.getAttribute('href').split('?')[0]))]")
    for h in rutas[:30]:
        intenta(h, lambda: page.evaluate("h => { location.hash = h }", h)); page.wait_for_timeout(3500)
        guarda(page, "sitio-" + (re.sub(r"[^\w-]", "_", h.strip("#/")) or "inicio"), "body", True)
    for u, c in bajados.items():
        p = T / "sitio" / u.split(".dev/")[1]; p.parent.mkdir(parents=True, exist_ok=True); p.write_bytes(c)
    ctx.close()


with sync_playwright() as p:
    b = p.chromium.launch()
    for f in (amanecio, viene, detalle, sala, publicas, sitio):
        t = time.time(); intenta(f.__name__, lambda: f(b)); print(f.__name__, round(time.time() - t), "s", len(HECHO), "vistas", len(ERR), "fallas", flush=True)
    b.close()
(T / "vistas.json").write_text(json.dumps({"hecho": HECHO, "fallas": ERR}, ensure_ascii=False, indent=1))
