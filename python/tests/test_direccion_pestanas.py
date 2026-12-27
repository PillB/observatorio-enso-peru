"""La dirección de una pestaña solo la reescribe esa pestaña (E26, docs/rca-carrera-direccion-memoria.md).

Las corridas de publicación del 11 y del 14 de diciembre de 2026 fallaron porque Memoria, al terminar de montarse
tarde, escribió «#/memoria…» con ``history.replaceState`` cuando la dirección ya era la de Mi zona: el enrutador pintó
Memoria otra vez y el sitio no se publicó. Toda reescritura de la dirección con una pestaña fija pasa por
``routeOwner`` (lib/dom.js), que no escribe si la dirección ya no es la que la vista vio o escribió.
"""

import re
import subprocess

from test_geo_console import JS, ROOT, _need_node

SITE_JS = ROOT / "public" / "assets" / "js"
# Las únicas que pueden llamar a replaceState directamente: el propio ayudante, y sitio.js, que conserva la pestaña
# que esté en la dirección (quita parámetros de vista previa, no escribe una pestaña fija). Y el anfitrión de las
# subpestañas del tablero, que escribe solo si la dirección sigue siendo la que abrió: ``anota`` separa las partes con
# «/», y ``routeOwner`` escribe filtros con «?». Lo prueba tablero-publico.test.mjs y, en el navegador,
# test_anotar_despues_de_irse_no_devuelve_a_la_persona.
ALLOWED = {"lib/dom.js", "sitio.js", "tablero/publico.js"}


def test_route_helpers_with_node():
    r = subprocess.run([_need_node(), "--test", str(JS / "dom-route.test.mjs")], capture_output=True, text=True, timeout=120)
    assert r.returncode == 0, r.stdout + r.stderr


def test_no_view_rewrites_the_address_with_a_fixed_route():
    """Una llamada nueva a ``history.replaceState``/``pushState`` en una vista reabre la carrera: debe usar
    ``routeOwner``. Si la llamada de verdad conserva la pestaña actual, agréguela a ALLOWED con la razón."""
    found = []
    for f in sorted(SITE_JS.rglob("*.js")):
        rel = f.relative_to(SITE_JS).as_posix()
        if rel in ALLOWED:
            continue
        for n, line in enumerate(f.read_text(encoding="utf-8").splitlines(), 1):
            if re.search(r"\b(replaceState|pushState)\s*\(", line):
                found.append(f"{rel}:{n}: {line.strip()[:120]}")
    assert not found, "Reescriben la dirección sin routeOwner (lib/dom.js), ver E26:\n" + "\n".join(found)


def test_sitio_keeps_whatever_route_is_in_the_address():
    """Lo que justifica que sitio.js esté en ALLOWED: sus replaceState arman la dirección con la pestaña que ya está."""
    lines = [ln for ln in (SITE_JS / "sitio.js").read_text(encoding="utf-8").splitlines() if "replaceState(" in ln]
    assert lines, "sitio.js ya no llama a replaceState: quítelo de ALLOWED"
    assert all("${path}" in ln and "#/" not in ln for ln in lines), lines


def test_el_anfitrion_del_tablero_mira_de_quien_es_la_direccion_antes_de_escribirla():
    """Lo que justifica que tablero/publico.js esté en ALLOWED: una sola escritura, y antes se va si la dirección es otra."""
    texto = (SITE_JS / "tablero" / "publico.js").read_text(encoding="utf-8")
    assert texto.count("replaceState(") == 1
    assert re.search(r"direccion\.hash !== abierta\) return;\s*historia\.replaceState\(", texto)
