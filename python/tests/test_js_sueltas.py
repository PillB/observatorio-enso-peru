"""Las pruebas de JavaScript que ningún archivo de pytest lanza. Cuatro estaban escritas y no corrían en ningún lado (28-12-2026): pasaban
en el equipo de quien las escribió y no habrían detenido nada. Una nueva corre aquí sola, sin anotarla."""
import re
import subprocess

import pytest

from test_geo_console import JS, _need_node

LANZADAS = {m for f in JS.parent.glob("test_*.py") for m in re.findall(r'([\w-]+\.test\.mjs)"', f.read_text(encoding="utf-8"))}
SUELTAS = sorted(p.name for p in JS.glob("*.test.mjs") if p.name not in LANZADAS and not p.name.startswith("tablero_"))  # test_tablero_consola.py


@pytest.mark.parametrize("archivo", SUELTAS)
def test_con_node(archivo):
    r = subprocess.run([_need_node(), "--test", str(JS / archivo)], capture_output=True, text=True, timeout=300)
    assert r.returncode == 0 and re.search(r"# pass [1-9]", r.stdout) and "# fail 0" in r.stdout, r.stdout[-6000:] + r.stderr[-2000:]
