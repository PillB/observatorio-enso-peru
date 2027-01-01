"""De paso: rehace el mapa del Tablero con su herramienta y lo deja entre los resultados, para copiarlo a docs/. Se retira en el siguiente cambio."""
import shutil
import subprocess
import sys

import pytest
from conftest import ROOT
from tools import tablero_mapa


@pytest.mark.browser
def test_rehace_el_mapa_y_lo_deja_para_copiar():
    """Aparte, en su propio proceso: aquí ya hay un Playwright andando."""
    r = subprocess.run([sys.executable, "-m", "tools.tablero_mapa", "--capturas"], cwd=ROOT, capture_output=True, text=True, timeout=600, check=False)
    assert r.returncode == 0, r.stdout[-3000:] + r.stderr[-3000:]
    destino = ROOT / "test-results/mapa"
    destino.mkdir(parents=True, exist_ok=True)
    shutil.copy(tablero_mapa.MAPA, destino / "mapa-tablero.html")
