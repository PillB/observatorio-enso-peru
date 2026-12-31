"""TEMPORAL: solo en la rama claude/tmp-pie-reportes. Por qué el enlace del pie no sale una de cada tantas veces."""
import json

import pytest
import test_reportes_consola as R
from test_browser import browser, expect  # noqa: F401
from test_reportes_consola import base, persona  # noqa: F401

pytestmark = pytest.mark.browser

LISTA = "document.addEventListener('view:ready', () => { window.lista = performance.now(); document.documentElement.dataset.lista = '1'; });"
LENTAS = """(() => { const f = window.fetch; window.fetch = async (u, o) => {
  const s = String(u?.url || u); if (/\\/(%s)/.test(s)) await new Promise((ok) => setTimeout(ok, %d)); return f(u, o); }; })();"""
MIDE = """() => { const p = document.querySelector('.site-footer').getBoundingClientRect();
  return { y: Math.round(scrollY), alto: innerHeight, pie: Math.round(p.top), pagina: document.documentElement.scrollHeight,
           lista: window.lista ?? null, ahora: Math.round(performance.now()), titulo: document.querySelector('#main h1').textContent,
           enlace: !document.querySelector('#rep-pie').hidden }; }"""


def anota(linea):
    from pathlib import Path
    d = Path("test-results")
    d.mkdir(exist_ok=True)
    with (d / "medidas.txt").open("a") as f:
        f.write(linea + "\n")


def corre(persona, base, archivos, ms, freno, nuevo):  # noqa: F811
    v = persona(base)
    v.add_init_script(LISTA + (LENTAS % (archivos, ms) if ms else ""))
    if freno > 1:
        v.context.new_cdp_session(v).send("Emulation.setCPUThrottlingRate", {"rate": freno})
    R.en_el_sitio(v, base, busca="")
    if nuevo:
        expect(v.locator("html[data-lista]")).to_have_count(1)
    R.baja_al_pie(v)
    antes = v.evaluate(MIDE)
    expect(v.locator("html[data-lista]")).to_have_count(1)
    v.wait_for_timeout(1500)
    fin = v.evaluate(MIDE)
    pidio = any(u.endswith("/api/qa/estado") for u in v.pedidos)
    vuelve = None
    if not fin["enlace"]:
        v.locator(".site-footer").scroll_into_view_if_needed()
        v.wait_for_timeout(1500)
        vuelve = v.evaluate(MIDE)["enlace"]
    v.context.close()
    return {"antes": antes, "fin": fin, "pidio": pidio, "sale_al_volver": vuelve}


@pytest.mark.parametrize("nuevo", [False, True], ids=["como-esta", "esperando-la-vista"])
@pytest.mark.parametrize("archivos,ms,freno,veces", [("x", 0, 1, 25), ("x", 0, 6, 12), ("feed.json", 600, 1, 5), ("dashboard.json", 400, 1, 5),
                                                    ("news.clusters.json", 600, 1, 5)], ids=["normal", "cpu-6x", "feed-tarde", "dashboard-tarde", "clusters-tarde"])
def test_mide(base, persona, archivos, ms, freno, veces, nuevo, request):  # noqa: F811
    r = [corre(persona, base, archivos, ms, freno, nuevo) for _ in range(veces)]
    mal = [x for x in r if not x["fin"]["enlace"]]
    antes = sum(x["antes"]["lista"] is None for x in r)
    anota(f"MIDE {request.node.callspec.id}: {len(mal)} de {veces} sin enlace; bajó antes de que terminara la vista en {antes}")
    for x in (mal or r)[:2]:
        anota("  MIDE " + json.dumps(x, ensure_ascii=False))
