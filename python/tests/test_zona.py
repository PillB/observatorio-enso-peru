"""Mi zona: las funciones de la página (``node --test``), que la sección esté en la navegación y que lo que pide cada
nivel sea lo mismo que dice el Boletín. Lo que ve una persona está en test_mi_zona.py."""

import json
import re
import subprocess

import pytest

from enso.boletin import GUIDANCE
from test_geo_console import JS, _need_node
from test_geo_console import ROOT


@pytest.mark.parametrize("archivo", ["zona", "aviso-lugar", "lugares", "limites"])
def test_zona_page_functions_with_node(archivo):
    r = subprocess.run([_need_node(), "--test", str(JS / f"{archivo}.test.mjs")], capture_output=True, text=True, timeout=120)
    assert r.returncode == 0, r.stdout + r.stderr


def test_zona_is_a_route_in_the_navigation():
    app = (ROOT / "public/assets/js/app.js").read_text(encoding="utf-8")
    assert "VIEWS.zona" in app
    nav = (ROOT / "public/assets/js/sitio.js").read_text(encoding="utf-8")
    assert re.search(r"\['zona', 'Mi zona',", nav)


def _fuera_del_boletin(texto, pauta):
    """Las palabras de una pauta corta que la del Boletín no tiene. «y» une dos trozos: no agrega nada."""
    return [p for p in re.findall(r"\w+", texto) if p != "y" and not re.search(rf"\b{p}\b", pauta)]


def test_lo_que_pide_cada_nivel_es_lo_que_dice_el_boletin():
    """Mi zona lleva las pautas escritas en su módulo, porque el Boletín las trae en otro archivo que ella no baja. Si una
    cambia y la otra no, dos páginas del mismo sitio piden cosas distintas ante el mismo rojo."""
    code = f"import('{(ROOT / 'public/assets/js/lib/aviso-lugar.js').as_uri()}').then((m) => console.log(JSON.stringify(m.QUE_HACER)))"
    r = subprocess.run([_need_node(), "-e", code], capture_output=True, text=True, timeout=60)
    assert r.returncode == 0, r.stderr
    zona = json.loads(r.stdout)
    boletin = {str(g["rank"]): g["do"] for g in GUIDANCE if g["rank"] > 0}
    assert zona["agua"] == boletin
    # Para los demás peligros, solo una parte de la misma pauta: nada que el Boletín no diga.
    assert set(zona["otro"]) == set(boletin)
    assert {rank: _fuera_del_boletin(t, boletin[rank]) for rank, t in zona["otro"].items()} == dict.fromkeys(boletin, [])
