"""De paso: rehace el mapa del Tablero con su herramienta y lo deja entre los resultados, para copiarlo a docs/. Se retira en el siguiente cambio."""
import os
import shutil
import subprocess
import sys

import pytest
from conftest import ROOT
from tools import tablero_mapa


@pytest.mark.browser
def test_rehace_el_mapa_y_lo_deja_para_copiar():
    """Aparte, en su propio proceso: aquí ya hay un Playwright andando."""
    # El repositorio lo bajó otro usuario del mismo equipo: sin esto, git no dice de qué commit es el mapa.
    entorno = {**os.environ, "GIT_CONFIG_COUNT": "1", "GIT_CONFIG_KEY_0": "safe.directory", "GIT_CONFIG_VALUE_0": str(ROOT.parent)}
    r = subprocess.run([sys.executable, "-m", "tools.tablero_mapa", "--capturas"], cwd=ROOT, env=entorno, capture_output=True, text=True, timeout=600, check=False)
    assert r.returncode == 0, r.stdout[-3000:] + r.stderr[-3000:]
    destino = ROOT / "test-results/mapa"
    destino.mkdir(parents=True, exist_ok=True)
    shutil.copy(tablero_mapa.MAPA, destino / "mapa-tablero.html")
