"""La pestaña «Tablero» del sitio: muestra los datos de ``data/tablero`` y no puede tumbar las demás."""
from __future__ import annotations

import csv
import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest
from test_browser import browser, go, page, site  # noqa: F401
from tools import tablero_fen as T

JS = Path(__file__).parent / "js"
SITIO = T.PUBLICO.parents[1] / "js"


def test_las_funciones_de_la_pestana_con_node():
    node = shutil.which("node")
    if not node:
        pytest.skip("node no está instalado")
    r = subprocess.run([node, "--test", str(JS / "tablero.test.mjs")], capture_output=True, text=True, timeout=120)
    assert r.returncode == 0 and "# fail 0" in r.stdout, r.stdout[-3000:] + r.stderr[-1000:]


def test_ninguna_otra_pestana_depende_del_tablero():
    """Se pide al abrirla: un error de sintaxis o de carga en tablero.js no llega al arranque del sitio."""
    for p in SITIO.rglob("*.js"):
        assert not re.search(r"^\s*(import|export)\b.*tablero\.js", p.read_text(encoding="utf-8"), re.M), p.name


def test_cada_dimension_esta_en_un_solo_tema():
    codigo = (SITIO / "tablero.js").read_text(encoding="utf-8")
    dims = re.findall(r"'([a-z]+)'", " ".join(re.findall(r"dims: \[(.*?)\]", codigo)))
    assert sorted(dims) == sorted(d["id"] for d in json.loads(T.OUT.read_text(encoding="utf-8"))["dimensiones"])


@pytest.mark.browser
def test_el_panorama_lleva_al_detalle_de_un_tema(site, page):  # noqa: F811
    from playwright.sync_api import expect

    base, _ = site
    go(page, base, "tablero")
    expect(page.locator("[data-ind]")).to_have_count(16)  # 13 indicadores y 3 sin dato
    expect(page.locator("#tb-root .notice")).to_contain_text("foto del 24 de diciembre de 2026")
    page.locator(".tb-nav").get_by_role("link", name="Agua").click()
    expect(page.locator("[data-ind]")).to_have_count(3)
    expect(page.locator('[data-ind="agua-cortes"] .metric-value')).to_have_text("15")
    # Piura tiene cortes que el registro no muestra: «sin dato», con su motivo, nunca 0.
    expect(page.locator("#tb-mapa tr", has_text="Piura")).to_contain_text("sin dato")
    expect(page.locator("#tb-mapa")).to_contain_text("hay un corte reportado que el registro no muestra abierto")
    page.locator("#tb-ind").select_option("agua-cortes-reportados")
    expect(page.locator("#tb-mapa tr", has_text="Piura").locator("td")).to_have_text("3")
    assert not page.errors, page.errors


@pytest.mark.browser
def test_las_tablas_se_buscan_y_se_pasan_de_pagina(site, page):  # noqa: F811
    from playwright.sync_api import expect

    base, root = site
    go(page, base, "tablero?tema=agua")
    with (root / "assets/tablero/fen-2026-12-24/tablas/cortes_sunass.csv").open(encoding="utf-8", newline="") as f:
        filas = list(csv.DictReader(f))
    piura = [f for f in filas if "piura" in " ".join(f.values()).lower()]
    expect(page.locator("#tb-n")).to_have_text("Página 1 de 73, 1084 filas")  # 1084 / 15 = 72,3
    page.locator("#tb-sig").click()
    expect(page.locator("#tb-filas tbody tr").first).to_contain_text(filas[15]["codigo"])
    page.locator("#tb-q").fill("PIÚRA")
    expect(page.locator("#tb-n")).to_contain_text(f"{len(piura)} filas")
    page.locator("#tb-q").fill("no existe")
    expect(page.locator("#tb-n")).to_have_text("Ninguna fila coincide con la búsqueda.")


@pytest.mark.browser
@pytest.mark.parametrize("roto", ["**/js/tablero.js", "**/externo-provisional.json"])
def test_si_el_tablero_falla_las_demas_pestanas_siguen(site, page, roto):  # noqa: F811
    from playwright.sync_api import expect

    base, _ = site
    page.route(roto, lambda r: r.fulfill(status=500, body="roto"))
    go(page, base, "")
    expect(page.locator('[data-tour-id="official-status"]')).to_be_visible()
    go(page, base, "tablero")
    expect(page.locator("#tb-root")).to_contain_text("Las demás pestañas funcionan con normalidad")
    go(page, base, "boletin")
    expect(page.locator('[data-tour-id="boletin-map"]')).to_be_visible()


@pytest.mark.browser
def test_salir_antes_de_que_cargue_no_pinta_nada_ni_da_error(site, page):  # noqa: F811
    from playwright.sync_api import expect

    base, _ = site
    pendientes = []
    page.route("**/externo-provisional.json", pendientes.append)
    page.goto(f"{base}#/tablero")
    expect(page.locator("#tb-root .skeleton")).to_be_attached()
    page.wait_for_timeout(300)
    go(page, base, "datos")
    assert len(pendientes) == 1
    pendientes[0].continue_()
    page.wait_for_timeout(500)
    expect(page.locator("main h1")).not_to_contain_text("tema por tema")
    expect(page.locator("#tb-root")).to_have_count(0)
    assert not page.errors, page.errors
