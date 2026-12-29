"""Accesibilidad automática con axe-core y estabilidad visual (CLS) sobre el sitio construido.

El requisito P0 del propietario (``docs/requisitos-del-propietario.md`` §10) es «WCAG 2.2 AA; ninguna violación
crítica o seria de axe». La dependencia (``axe-playwright-python``, que trae axe-core) estaba en
``requirements-dev.txt`` desde octubre, pero ninguna prueba la usaba: el 1 de diciembre de 2026 una pasada encontró 7
reglas en falta en las 13 vistas, dos críticas (un botón sin nombre en el celular, ``aria-pressed`` en pestañas) y
cinco serias (contraste, nombre que no contiene el texto visible, tablas que se desplazan sin foco, enlaces dentro de
un ``role="img"``). Esta prueba las mantiene en cero.

Qué se exige: toda violación de las reglas WCAG 2.0/2.1/2.2 A y AA de axe, de cualquier impacto, y las de «buenas
prácticas» de impacto crítico o serio, más ``heading-order``. Cada vista en claro y oscuro, en un celular (390 px) y
en escritorio (1280 px), con cada versión de las vistas que sortea el sitio (ab.js) fijada a mano, para que la prueba
no dependa del sorteo.

La prueba de CLS (Cumulative Layout Shift, web.dev/articles/cls: «bueno» ≤ 0,1) carga cada vista con 4× de CPU y
600 ms de latencia de red (Chrome DevTools Protocol, solo Chromium): así el menú y el botón del recorrido llegan
tarde, como en un celular lento, que es cuando empujaban la página (0,40 a 0,64 antes del arreglo).

Se corre con las demás de navegador: ``pytest -m browser --site-dir=../public``.
"""

from __future__ import annotations

import functools
import http.server
import importlib.util
import json
import re
import threading
from pathlib import Path

import pytest

pytestmark = pytest.mark.browser

pw = pytest.importorskip("playwright.sync_api")

ROUTES = ["", "costero", "pacifico", "oceano", "mapa", "historia", "memoria", "noticias", "datos", "metodologia",
          "asistente", "boletin", "zona"]
# Las que cambian del todo al elegir un lugar: vacías pasaban, y con Piura la tabla de meses tenía un contraste de 4,3:1.
WITH_PLACE = ["zona?area=20", "memoria?area=20&vista=resumen"]
TAGS = ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa", "best-practice"]
WCAG = {"wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa"}

# La primera versión de cada experimento de ab.js es la de base; las demás se prueban en su propia pestaña.
BASE = {"enso-mapa-version": "A", "enso-vista-memoria": "resumen", "enso-vista-boletin": "mapa",
        "enso-vista-noticias": "resumen", "enso-version-sitio": "A"}
VARIANTS = [("noticias", "enso-mapa-version", v) for v in ("B", "C", "D")] + \
           [("memoria", "enso-vista-memoria", v) for v in ("cuencas", "puntos", "riesgo")] + \
           [("boletin", "enso-vista-boletin", v) for v in ("mosaico", "ficha")] + \
           [("noticias", "enso-vista-noticias", v) for v in ("cuencas", "distritos")] + \
           [(r, "enso-version-sitio", "B") for r in ROUTES]


def _axe_source() -> str:
    spec = importlib.util.find_spec("axe_playwright_python")
    if spec is None or spec.origin is None:
        pytest.fail("Falta axe-playwright-python (requirements-dev.txt): sin él no se mide la accesibilidad")
    return (Path(spec.origin).parent / "axe.min.js").read_text(encoding="utf-8")


@pytest.fixture(scope="module")
def site(request):
    d = request.config.getoption("--site-dir")
    if not d:
        pytest.skip("requiere --site-dir")
    root = Path(d).resolve()
    if not (root / "data" / "dashboard.json").exists():
        pytest.fail(f"{root}/data/dashboard.json no existe: genere la publicación antes")

    class Quiet(http.server.SimpleHTTPRequestHandler):
        def log_message(self, *a, **k):
            pass

    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Quiet, directory=str(root)))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{srv.server_address[1]}/"
    srv.shutdown()


def _pin(pins: dict[str, str]) -> str:
    """Script de inicio que fija la versión de cada experimento (mismo formato que ab.js guarda)."""
    body = json.dumps({k: {"v": v, "chosen": True, "at": "2000-01-01"} for k, v in pins.items()})
    return (f"(() => {{ const p = {body}; for (const [k, v] of Object.entries(p)) localStorage.setItem(k, JSON.stringify(v)); "
            "window.__ready = false; document.addEventListener('view:ready', () => { window.__ready = true; }); "
            "window.__lastMut = performance.now(); addEventListener('DOMContentLoaded', () => new MutationObserver(() => "
            "{ window.__lastMut = performance.now(); }).observe(document.body, {childList: true, subtree: true, attributes: true})); })();")


def _wait_ready(page, timeout_ms: int) -> None:
    """Espera el evento «view:ready» de la vista. Sin ``wait_for_function``: la CSP del sitio (sin 'unsafe-eval') le
    impide a Playwright evaluar su condición dentro de la página."""
    for _ in range(timeout_ms // 100):
        if page.evaluate("window.__ready === true"):
            return
        page.wait_for_timeout(100)
    pytest.fail(f"{page.url}: la vista no avisó «view:ready» en {timeout_ms / 1000:.0f} s")


def _load(page, base: str, route: str) -> None:
    page.goto(f"{base}#/{route}")
    _wait_ready(page, 30000)
    page.wait_for_load_state("networkidle")
    _wait_settled(page)


def _wait_settled(page, quiet_ms: int = 500, max_ms: int = 8000) -> None:
    """Espera a que la página deje de cambiar (500 ms sin mutaciones del DOM, hasta 8 s). Algunas secciones llegan
    después de «view:ready» (la validación de la memoria, que se calcula aparte) y el repaso de la vista (sitio.js
    compact: guías, tablas que se desplazan) corre 80 ms después de ellas: medir antes es medir una página a medio
    pintar. Una página que nunca se aquieta se mide igual a los 8 s."""
    for _ in range(max_ms // 100):
        if page.evaluate(f"performance.now() - window.__lastMut > {quiet_ms}"):
            return
        page.wait_for_timeout(100)


# Única excepción, y solo de «target-size» (WCAG 2.5.8): en la versión B, una sección plegada termina en un botón
# «Ver todo» que cubre a propósito la franja que se desvanece; un enlace a medias bajo esa franja queda «sin espacio»
# para axe, pero tocarlo despliega la sección (es el botón el que recibe el toque) y con el teclado la sección se
# despliega al recibir el foco (sitio.js foldSections). Fuera de una sección plegada, la regla se exige entera.
FOLDED_TARGETS = ("const dropFolded = (r) => { for (const v of r.violations) if (v.id === 'target-size') "
                  "v.nodes = v.nodes.filter((n) => !document.querySelector(n.target[0])?.closest('.foldable.folded')); "
                  "return r; }; ")


def _violations(page, axe: str) -> list[dict]:
    page.evaluate(axe)
    res = page.evaluate("(tags) => { " + FOLDED_TARGETS + "return axe.run(document, {runOnly: {type: 'tag', values: tags}, "
                        "resultTypes: ['violations']}).then(dropFolded); }", TAGS)
    keep = []
    for v in res["violations"]:
        if not v["nodes"]:
            continue
        wcag = bool(WCAG & set(v["tags"]))
        if wcag or v["impact"] in ("critical", "serious") or v["id"] == "heading-order":
            keep.append(v)
    return keep


def _assert_axe(page, where: str, vs: list[dict]) -> None:
    """Los contextos se crean a mano; pytest-playwright no captura sus artefactos automáticamente."""
    if vs:
        target = Path(__file__).resolve().parents[1] / "test-results" / re.sub(r"[^\w.-]+", "_", where)
        target.mkdir(parents=True, exist_ok=True)
        (target / "axe.json").write_text(json.dumps(vs, ensure_ascii=False, indent=2), encoding="utf-8")
        try:
            page.screenshot(path=str(target / "page.png"), full_page=True, timeout=5000)
        except pw.Error as exc:
            print(f"No se pudo capturar {page.url}: {exc}")
        pytest.fail(_report(where, vs))


def _report(where: str, vs: list[dict]) -> str:
    """Qué falla, dónde, con un extracto y cómo se arregla (AGENT.md §7)."""
    out = [f"{where}: {len(vs)} reglas de axe-core en falta (WCAG 2.2 AA, requisito P0 del propietario):"]
    for v in vs:
        out.append(f"  - {v['id']} ({v['impact']}): {v['help']} · {v['helpUrl']}")
        for n in v["nodes"][:4]:
            out.append(f"      {n['target']} → {n['html'][:160]!r}")
            out.append(f"      {n['failureSummary'].splitlines()[-1].strip()[:200]}")
        if len(v["nodes"]) > 4:
            out.append(f"      … y {len(v['nodes']) - 4} elementos más")
    return "\n".join(out)


CASES = [(r, scheme, w, BASE) for r in ROUTES + WITH_PLACE for scheme in ("light", "dark") for w in (390, 1280)] + \
        [(r, scheme, w, {**BASE, key: v}) for (r, key, v) in VARIANTS for (scheme, w) in (("light", 390), ("dark", 1280))]


def _case_id(c) -> str:
    r, scheme, w, pins = c
    extra = ",".join(f"{k.removeprefix('enso-')}={v}" for k, v in pins.items() if BASE.get(k) != v)
    return f"{r or 'inicio'}-{scheme}-{w}{'-' + extra if extra else ''}"


@pytest.mark.parametrize("case", CASES, ids=[_case_id(c) for c in CASES])
def test_axe_sin_violaciones(browser, site, case):
    route, scheme, width, pins = case
    ctx = browser.new_context(viewport={"width": width, "height": 900}, color_scheme=scheme, locale="es-PE",
                              reduced_motion="reduce")
    ctx.add_init_script(_pin(pins))
    try:
        page = ctx.new_page()
        _load(page, site, route)
        vs = _violations(page, _axe_source())
        _assert_axe(page, _case_id(case), vs)
    finally:
        ctx.close()


@pytest.mark.parametrize("route", ["", "mapa", "noticias", "boletin"])
def test_cls_en_celular_lento(browser, site, route):
    """El contenido que llega tarde (menú, botón del recorrido, datos de la vista) no empuja la página: CLS ≤ 0,1."""
    ctx = browser.new_context(viewport={"width": 390, "height": 844}, is_mobile=True, locale="es-PE")
    ctx.add_init_script(_pin(BASE) + "window.__cls = 0; window.__shifts = []; new PerformanceObserver((l) => { for (const e of "
                        "l.getEntries()) if (!e.hadRecentInput) { window.__cls += e.value; window.__shifts.push([Math.round(e.startTime), "
                        "+e.value.toFixed(3), (e.sources || []).map((s) => s.node ? s.node.nodeName + '.' + (s.node.className?.baseVal ?? s.node.className) : '?')]); } })"
                        ".observe({type: 'layout-shift', buffered: true});")
    try:
        page = ctx.new_page()
        cdp = ctx.new_cdp_session(page)
        cdp.send("Network.enable")
        cdp.send("Emulation.setCPUThrottlingRate", {"rate": 4})
        cdp.send("Network.emulateNetworkConditions", {"offline": False, "latency": 600, "downloadThroughput": -1,
                                                      "uploadThroughput": -1})
        page.goto(f"{site}#/{route}")
        _wait_ready(page, 60000)
        page.wait_for_load_state("networkidle", timeout=60000)
        page.wait_for_timeout(500)
        cls, shifts = page.evaluate("[window.__cls, window.__shifts]")
        assert cls <= 0.1, (f"#/{route}: CLS {cls:.3f} > 0,1 (umbral «bueno» de web.dev). Desplazamientos "
                            f"[ms, valor, elementos movidos]: {shifts}. Reserve el alto de lo que llega tarde o "
                            "insértelo con la cabecera (evento view:painted).")
    finally:
        ctx.close()


# --- Con avisos -----------------------------------------------------------------------------------------------------
# La publicación del sitio de prueba no tiene avisos vigentes (todo verde), así que las 98 pasadas de arriba no veían
# los cuadros rojos, los «sin nivel», los «próx.» ni las filas de la línea de tiempo del mapa: el 7 de diciembre la
# corrida que publica los encontró con los datos del día (corrida 47892078804, 9 fallas) y detuvo la publicación.
# Aquí se sirve el boletín y el canal de avisos de la fixture del 10 de noviembre, corridos en el tiempo para que
# caigan alrededor de ahora, con un departamento rojo y uno amarillo que solo se esperan (próximos).

BOL_FIX = Path(__file__).parent / "fixtures" / "boletin"
ISO = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}(:\d{2}(\.\d+)?)?(Z|[+-]\d{2}:\d{2})$")


def _shift(o, delta):
    """Corre ``delta`` cada fecha y hora ISO del documento (con zona: las que la fixture escribe así)."""
    from datetime import datetime

    if isinstance(o, dict):
        return {k: _shift(v, delta) for k, v in o.items()}
    if isinstance(o, list):
        return [_shift(v, delta) for v in o]
    if isinstance(o, str) and ISO.match(o):
        return (datetime.fromisoformat(o.replace("Z", "+00:00")) + delta).isoformat()
    return o


def _vence_uno_por_nivel(segs, hora):
    """Un departamento de cada nivel ya vencido: la edición es del corte y la página se abre después."""
    for rank in (3, 2, 1, 0):
        seg = next((s for s in segs if s["rank"] == rank and s["now"]), None)
        assert seg or rank == 0, f"la fixture no trae un departamento de nivel {rank}"
        if seg:
            seg.update(until=hora, ended=hora, rankLater=0, coming=None)


def _con_avisos(root: Path) -> tuple[str, str]:
    from datetime import datetime, timedelta, timezone

    from enso import boletin as B

    rd = lambda n: json.loads((BOL_FIX / n).read_text(encoding="utf-8"))  # noqa: E731
    cut = datetime(2026, 11, 10, 15, 31, 50, tzinfo=timezone.utc)
    off = rd("oficial-2026-11-10.json")
    feed = rd("feed-alertas-2026-11-10.json")
    delta = datetime.now(timezone.utc) - cut
    doc = _shift(B.build(feed, off["official"], rd("escenario-distritos-2026-11-10.json"), cut, None, off["freshness"]), delta)
    soon = (datetime.now(timezone.utc) + timedelta(days=1)).isoformat()
    for rank in (3, 1):  # un rojo y un amarillo que solo se esperan: los cuadros «próx.» y el rayado
        seg = next(s for s in doc["segments"] if s["rank"] == rank and s["now"])
        seg.update(now=False, since=soon)
    _vence_uno_por_nivel(doc["segments"], (datetime.now(timezone.utc) - timedelta(hours=3)).isoformat())
    site_feed = json.loads((root / "data" / "feed.json").read_text(encoding="utf-8"))
    alertas = _shift(next(g for g in feed["groups"] if g["id"] == "alertas"), delta)
    site_feed["groups"] = [alertas if g["id"] == "alertas" else g for g in site_feed["groups"]]
    pub = json.loads((root / "data" / "dashboard.json").read_text(encoding="utf-8"))["publicationId"]
    doc["publicationId"] = site_feed["publicationId"] = pub
    return json.dumps(doc, ensure_ascii=False), json.dumps(site_feed, ensure_ascii=False)


@pytest.fixture(scope="module")
def avisos(site, request):
    return _con_avisos(Path(request.config.getoption("--site-dir")).resolve())


AVISO_CASES = [("boletin", "enso-vista-boletin", v, scheme, w) for v in ("mapa", "mosaico", "ficha")
               for scheme in ("light", "dark") for w in (390, 1280)] + \
              [("noticias", "enso-mapa-version", v, scheme, w) for v in ("A", "B", "C", "D")
               for scheme in ("light", "dark") for w in (390, 1280)]


@pytest.mark.parametrize("case", AVISO_CASES, ids=[f"{r}-{v}-{s}-{w}" for (r, _, v, s, w) in AVISO_CASES])
def test_axe_con_avisos(browser, site, avisos, case):
    """Las mismas reglas con avisos rojos, naranjas, amarillos, sin nivel y próximos, como un día de alerta."""
    route, key, v, scheme, width = case
    bol, feed = avisos
    ctx = browser.new_context(viewport={"width": width, "height": 900}, color_scheme=scheme, locale="es-PE",
                              reduced_motion="reduce")
    ctx.add_init_script(_pin({**BASE, key: v}))
    ctx.route("**/data/boletin.json*", lambda r: r.fulfill(status=200, content_type="application/json", body=bol))
    ctx.route("**/data/feed.json*", lambda r: r.fulfill(status=200, content_type="application/json", body=feed))
    try:
        page = ctx.new_page()
        _load(page, site, route)
        n = page.evaluate("document.querySelectorAll('.bol-tile.d-r3, .bol-dep.d-r3, .tl-row, .amap-shape, .amap-svg .d-r3, .amap-svg .s-r3, .rank-row').length")
        assert n, f"{route} {key}={v}: no se pintó ningún aviso; la prueba no estaría midiendo nada"
        vs = _violations(page, _axe_source())
        _assert_axe(page, f"{route}-{key}={v}-{scheme}-{width} con avisos", vs)
    finally:
        ctx.close()


@pytest.mark.parametrize("theme", ["light", "dark"])
def test_matrix_contrast_all_levels(browser, theme):
    """Fuerza cada combinación de color de matriz C, incluso si el feed no contiene ese nivel."""
    css = Path(__file__).resolve().parents[2] / "public" / "assets" / "css" / "app.css"
    ctx = browser.new_context(color_scheme=theme)
    try:
        page = ctx.new_page()
        cells = "".join(
            f'<button class="cell c-{level}{selected}" style="--a:{alpha}">10</button>'
            for level, alpha in (("r1", .75), ("r2", .9), ("r3", .9), ("r0", .45), ("un", .45))
            for selected in ("", " on")
        )
        page.set_content(f'<html data-theme="{theme}"><body>{cells}</body></html>')
        page.add_style_tag(path=str(css))
        ratios = page.evaluate("""() => {
          const canvas = document.createElement('canvas');
          canvas.width = canvas.height = 1;
          const ctx = canvas.getContext('2d', {willReadFrequently: true});
          const lum = (color) => {
            ctx.fillStyle = color;
            ctx.fillRect(0, 0, 1, 1);
            return [...ctx.getImageData(0, 0, 1, 1).data].slice(0, 3)
              .map(x => x / 255).map(x => x <= .04045 ? x / 12.92 : ((x + .055) / 1.055) ** 2.4)
              .reduce((sum, x, i) => sum + x * [.2126, .7152, .0722][i], 0);
          };
          return [...document.querySelectorAll('.cell')].map(el => {
            const s = getComputedStyle(el);
            const a = lum(s.color), b = lum(s.backgroundColor);
            return {cell: el.className, ratio: (Math.max(a, b) + .05) / (Math.min(a, b) + .05)};
          });
        }""")
        assert len(ratios) == 10
        assert all(item["ratio"] >= 4.5 for item in ratios), f"{theme}: {ratios}"
    finally:
        ctx.close()
