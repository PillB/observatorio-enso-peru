"""El robots.txt de una entidad pública del Perú no decide si se le pide algo. Regla del propietario.

Se deshizo más de una vez sin querer: alguien escribía otro programa con su propia revisión. Por eso aquí hay dos cosas:

1. Quién lee robots.txt es una lista cerrada. Un archivo nuevo que lo nombre en su código hace fallar la prueba, y quien lo
   escribió lee la regla antes de sumarlo.
2. Cada lugar que pide algo se prueba con un sitio .gob.pe que lo prohíbe todo: el pedido sale. Con un sitio que no es del
   Estado, no sale: así se ve que la prueba mira lo que dice mirar.

No es lo mismo que una verificación antirobots (un CAPTCHA) o un 403: eso nunca se evade (`AGENT.md`, sección 5).
"""

from __future__ import annotations

import ast
import json
import re
import shutil
import subprocess
from pathlib import Path

import httpx
import pytest

from enso import fetch, reach, registry

RAIZ = Path(__file__).resolve().parents[2]
REGLA = ("El robots.txt de un sitio .gob.pe o .mil.pe no decide si se pide (AGENT.md, sección 8). Si este archivo necesita leer un "
         "robots.txt, que pregunte a enso.reach.Robots.allowed, que ya cumple la regla, y súmelo a la lista con su prueba.")
GOB, AJENO = "https://www.senamhi.gob.pe/avisos", "https://ejemplo.org/avisos"

#: Los únicos que construyen la dirección de un robots.txt, o interpretan sus reglas.
LEEN = {"python/enso/reach.py", "n8n/lib/robots.js", "n8n/nodes/fuentes.js", "python/tools/scrape_candidates.json"}
#: Los que además lo nombran en su código, y todos preguntan a los de arriba.
NOMBRAN = LEEN | set("""
.github/scripts/registry-pr.cjs .github/workflows/probe-sources.yml n8n/build.mjs n8n/lib/relay.js n8n/nodes/informe.js
n8n/nodes/segunda.js n8n/nodes/analizar.js public/assets/js/app.js public/assets/js/fuentes.js public/assets/js/alertmap.js public/arquitectura.html
functions/_lib/boletin-subs.js python/tools/barrido.py python/tools/cosecha_historico.py python/tools/prepare_site.py
""".split())


def _archivos() -> list[str]:
    # En el contenedor de las pruebas del navegador la carpeta es de otra cuenta, y git se niega si no se le dice que vale.
    pedido = ["git", "-c", f"safe.directory={RAIZ}", "ls-files", "-co", "--exclude-standard"]
    salida = subprocess.run(pedido, cwd=RAIZ, capture_output=True, text=True, check=True).stdout
    fuera = re.compile(r"(^|/)(tests?|fixtures|dist|node_modules|vendor|lib/d3)/|^data/|^docs/|^public/data/|\.min\.js$")
    tipos = (".py", ".js", ".mjs", ".cjs", ".ts", ".sh", ".ps1", ".cmd", ".command", ".yml", ".yaml", ".html")
    return [f for f in salida.splitlines() if f.endswith(tipos) and not fuera.search(f) and (RAIZ / f).is_file()]


def _codigo(archivo: str) -> str:
    """El texto sin comentarios ni documentación: hablar de robots.txt no es leerlo."""
    texto = (RAIZ / archivo).read_text(encoding="utf-8", errors="replace")
    if archivo.endswith(".py"):
        arbol = ast.parse(texto)
        for n in ast.walk(arbol):
            if isinstance(n, ast.Expr) and isinstance(n.value, ast.Constant) and isinstance(n.value.value, str):
                n.value.value = ""
        return ast.unparse(arbol)
    if archivo.endswith((".js", ".mjs", ".cjs", ".ts")):
        texto = re.sub(r"/\*.*?\*/", "", texto, flags=re.S)
        return re.sub(r"(^|\s)//.*", "", texto)
    return re.sub(r"(?m)(^|\s)#.*$|^\s*(::|rem\b).*$|<!--.*?-->", "", texto)


#: Otras cosas con ese nombre: la cabecera y la etiqueta que piden no indexar una página, los CAPTCHA, y pedirle a `Fetcher` que use la regla.
OTRA_COSA = re.compile(r"X-Robots-Tag|name=\"robots\"|antirobots|robots=True", re.I)
CODIGO = {f: OTRA_COSA.sub("", _codigo(f)) for f in _archivos()}
PY = {f: c for f, c in CODIGO.items() if f.endswith(".py")}
#: Las distintas formas de armar esa dirección o de leer sus reglas sin preguntar a nadie.
LEE = re.compile(r"/robots\.txt|/robots['\"]\s*[+,]|robotparser|RobotRules\(|robotRules\(|\breppy\b|\bprotego\b", re.I)
#: Los programas en Python que preguntan por robots.txt. Todos usan `enso.reach.Robots`.
PREGUNTAN = {f"python/{f}.py" for f in """
enso/fetch enso/observatory enso/registry enso/reach enso/catalogo enso/archive tools/build_aguas tools/build_capas_mapa
tools/build_escenario_distritos tools/build_historico tools/build_limites tools/build_lugares tools/build_registry tools/build_ubigeo
tools/capture_sources tools/collector_check tools/godas_d20_climatology tools/peru_collector tools/probe_feeds tools/probe_sources
tools/registry_restrict tools/scrape_ladder
""".split()}


def test_la_revision_mira_todo_el_repositorio():
    assert len(CODIGO) > 250 and LEEN - {"python/tools/scrape_candidates.json"} <= set(CODIGO)


def test_nadie_mas_lee_un_robots_txt():
    assert {f for f, c in CODIGO.items() if LEE.search(c)} <= LEEN, REGLA


def test_quien_lo_nombra_en_su_codigo_esta_en_la_lista():
    """También atrapa un programa suelto, como el que se mandó a pegar en una terminal en diciembre de 2026."""
    nombran = {f for f, c in CODIGO.items() if re.search("robots", c, re.I)}
    assert nombran - NOMBRAN - PREGUNTAN == set(), REGLA


@pytest.mark.parametrize("nuevo", [
    "rp = urllib.robotparser.RobotFileParser(base + '/robots.txt')", "httpx.get(f'{base}/robots.txt')", "ok = client.get(base + '/robots' + '.txt')",
    "fetch(`${base}/robots.txt`)", "curl -s https://www.gob.pe/robots.txt | grep Disallow"])
def test_las_formas_de_leerlo_que_se_atrapan(nuevo):
    assert LEE.search(nuevo) and re.search("robots", nuevo)


def test_todos_preguntan_al_mismo():
    """Una clase propia, o usar `overridden` para negar, sería la regla de antes con otro nombre."""
    for f in PREGUNTAN - {"python/enso/reach.py"}:
        assert not re.search(r"class \w*robot|\.overridden\(|\._entry\(|RobotRules", PY[f], re.I), f"{f}: {REGLA}"
        if re.search(r"\bRobots\(", PY[f]):
            assert re.search(r"from (?:enso|\.)?\.?reach import [^\n]*\bRobots\b|reach\.Robots\(", PY[f]), f"{f}: {REGLA}"


def _sitio(pedidos: list[str], estado: int = 200) -> httpx.Client:
    """Un servidor que lo prohíbe todo en su robots.txt, o que no lo responde, y contesta lo demás."""
    def responde(req: httpx.Request) -> httpx.Response:
        if req.url.path == "/robots.txt":
            return httpx.Response(estado, text="User-agent: *\nDisallow: /\n", headers={"content-type": "text/plain"})
        pedidos.append(str(req.url))
        if req.url.path == "/mudanza":
            return httpx.Response(302, headers={"location": str(req.url.params["a"])})
        return httpx.Response(200, text="contenido " * 100)
    return httpx.Client(transport=httpx.MockTransport(responde))


@pytest.fixture(autouse=True)
def _sin_pausas(monkeypatch):
    monkeypatch.setattr("enso.reach.time.sleep", lambda s: None)


@pytest.mark.parametrize("estado, ajeno", [(200, False), (503, None)])
def test_se_pide_aunque_lo_prohiba_o_no_responda(estado, ajeno):
    robots = reach.Robots(_sitio([], estado))
    assert [robots.allowed(u) for u in (GOB, "https://www.dhn.mil.pe/x", AJENO)] == [True, True, ajeno]


def test_una_redireccion_a_un_sitio_del_estado_se_sigue():
    pedidos: list[str] = []
    cliente = _sitio(pedidos)
    robots = reach.Robots(cliente)
    for destino, salto in ((GOB, None), (AJENO, AJENO)):
        assert reach.get_checked(cliente, f"https://www.gob.pe/mudanza?a={destino}", robots)[1] == salto
    assert GOB in pedidos and AJENO not in pedidos


def test_el_lector_del_sitio_pide_a_uno_del_estado_y_no_al_otro(monkeypatch):
    pedidos: list[str] = []
    lector = fetch.Fetcher(retries=1, polite_delay=0, allow_archive=False, robots=True)
    lector.client = _sitio(pedidos)
    lector.robots = reach.Robots(lector.client)
    assert lector.get([GOB], archive=False).body.startswith(b"contenido")
    with pytest.raises(fetch.FetchError):
        lector.get([AJENO], archive=False)
    assert pedidos == [GOB]


@pytest.mark.skipif(shutil.which("node") is None, reason="necesita Node")
def test_n8n_pide_a_uno_del_estado_y_no_al_otro():
    """`robotsFetch` decide en n8n lo que nadie pudo leer al medir. El último caso es una verificación: no se evade."""
    guion = f"""
      const {{ robotsFetch }} = require('./lib/robots.js');
      const v = (veredicto, reto) => [{GOB!r}, {AJENO!r}].map((u) => robotsFetch(veredicto, u, reto));
      console.log(JSON.stringify([v('disallowed', false), v('unreachable', false), v('unreachable', true)]));"""
    dicho = subprocess.run(["node", "-e", guion], cwd=RAIZ / "n8n", capture_output=True, text=True)
    assert json.loads(dicho.stdout or "null") == [[True, False], [True, False], [False, False]], dicho.stderr


def test_el_registro_no_guarda_como_prohibido_un_sitio_del_estado():
    medido = {"class": "robots", "at": "2026-12-25T01:00:00+00:00", "vantage": "github-actions", "robots": "disallowed"}
    dicho = [registry.robots_verdict(u, {u: {"actions": {"github-actions": medido}}}) for u in (GOB, AJENO)]
    assert dicho == ["allowed", "disallowed"]
