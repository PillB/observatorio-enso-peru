"""TEMPORAL: solo en la rama claude/tmp-pie-reportes. ¿Por qué una vez no salió «¿Salir sin guardar?» al recargar?"""
import json
import subprocess
import sys
import time

import pytest
import test_tablero_carga as T
from test_browser import browser, expect  # noqa: F401
from test_tablero_carga import base, cuentas, sitio  # noqa: F401
from test_tmp_pie import anota

pytestmark = pytest.mark.browser
ESPIA = """(() => { const t0 = performance.now(), W = window, pone = W.addEventListener, quita = W.removeEventListener, por = new Map();
  const di = (que) => { const l = JSON.parse(sessionStorage.espia || '[]'); l.push([que, Math.round(performance.now()), navigator.userActivation.hasBeenActive]); sessionStorage.espia = JSON.stringify(l); };
  di('carga');
  W.addEventListener = function (t, f, o) { if (t !== 'beforeunload') return pone.call(this, t, f, o);
    if (!por.has(f)) por.set(f, (ev) => { di('llamado'); return f(ev); }); di('pone'); return pone.call(this, t, por.get(f), o); };
  W.removeEventListener = function (t, f, o) { if (t !== 'beforeunload') return quita.call(this, t, f, o); di('quita'); return quita.call(this, t, por.get(f) || f, o); };
  const foto = () => { const f = document.querySelector('#t-vista form'); return JSON.stringify({ form: !!f, nota: f?.querySelector('[id*=nota]')?.value, h1: document.querySelector('#t-vista h1')?.textContent, inerte: document.querySelector('#t-vista')?.inert, cuadro: !!document.querySelector('dialog[open]'), hash: location.hash, est: history.state, n: history.length }); };
  pone.call(W, 'pagehide', () => di('pagehide:' + foto()));
  const F = W.fetch; W.fetch = (...a) => { const u = String(a[0]?.url || a[0]).split('/').pop(); di('pide:' + u); return F(...a).then((r) => { di('llega:' + u); return r; }); };
  const HB = history.back.bind(history), HP = history.pushState.bind(history);
  history.back = () => { di('back()'); HB(); }; history.pushState = (...a) => { di('push'); HP(...a); };
  pone.call(document, 'click', (e) => di('clic:' + e.target.textContent.slice(0, 25)), true);
  pone.call(document, 'input', (e) => di('input'), true);
  pone.call(W, 'popstate', () => di('popstate:' + JSON.stringify(history.state)));
})();"""


def una(browser, base, modo):  # noqa: F811
    ctx = browser.new_context(viewport={"width": 1280, "height": 844}, locale="es-PE")
    ctx.add_init_script(ESPIA)
    page = ctx.new_page()
    page.set_default_timeout(8000)
    dicho = []
    page.on("console", lambda m: dicho.append(m.text))
    page.goto(base)
    T.entra(page, "canales1")

    def escribe(texto):
        page.locator("[data-id='continuidad:DEMO-01']").get_by_role("button", name="Llenar").click()
        page.get_by_label("Nota").fill(texto)

    escribe("Sin luz desde temprano")
    page.get_by_role("button", name="Entorno de la sede").click()
    page.get_by_role("heading", name="Tiene cambios sin guardar. ¿Salir igual?").wait_for()
    page.keyboard.press("Escape")
    expect(page.get_by_label("Nota")).to_have_value("Sin luz desde temprano")
    page.go_back()
    page.get_by_role("button", name="Seguir aquí").click()
    expect(page.get_by_label("Nota")).to_have_value("Sin luz desde temprano")
    page.go_back()
    page.get_by_role("button", name="Salir sin guardar").click()
    page.get_by_role("button", name="Llenar las 3 que faltan").wait_for()
    assert page.url.endswith("/admin/tablero.html#continuidad")
    if modo == "ya-habia-escrito":  # el aviso ya estaba puesto antes de la última letra
        escribe("otr")
        expect(page.get_by_label("Nota")).to_have_value("otr")
        page.keyboard.insert_text("a")
    else:
        escribe("otra")
    if modo == "ve-el-valor":
        expect(page.get_by_label("Nota")).to_have_value("otra")
    if modo == "50-ms":  # sin hablar con la página: solo pasa el tiempo
        time.sleep(0.05)
    avisos = []
    page.on("dialog", lambda d: (avisos.append(d.type), d.accept()))
    page.reload()
    page.get_by_role("button", name="Llenar las 3 que faltan").wait_for()
    espia = page.evaluate("() => JSON.parse(sessionStorage.espia)")
    ctx.close()
    return {"avisos": avisos, "espia": espia, "consola": dicho}


@pytest.mark.parametrize("vuelta", range(3))
@pytest.mark.parametrize("modo", ["enseguida", "ve-el-valor", "50-ms", "ya-habia-escrito"])
def test_mide_aviso(browser, base, modo, vuelta, request):  # noqa: F811
    paginas = []

    def abre(usuario):
        ctx = browser.new_context(locale="es-PE")
        p = ctx.new_page()
        paginas.append(ctx)
        p.goto(base)
        T.entra(p, usuario)
        return p

    T.con_sedes(abre)
    for c in paginas:
        c.close()
    carga = vuelta * 2
    quema = [subprocess.Popen([sys.executable, "-c", "while True: pass"]) for _ in range(carga)]
    r, fin = [], time.time() + 170
    try:
        while time.time() < fin:
            try:
                r.append(una(browser, base, modo))
            except Exception as e:
                r.append({"avisos": [str(e)[:300]]})
    finally:
        for q in quema:
            q.kill()
    mal = [x for x in r if x["avisos"] != ["beforeunload"]]
    anota(f"AVISO {request.node.callspec.id}: {len(mal)} de {len(r)} sin aviso")
    for x in (mal[:4] or r[:1]):
        anota("  AVISO " + json.dumps(x, ensure_ascii=False))
