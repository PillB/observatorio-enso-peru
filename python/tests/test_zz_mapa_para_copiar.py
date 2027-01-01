"""De paso: rehace el mapa del Tablero con su herramienta y lo deja entre los resultados, para copiarlo a docs/. Se retira en el siguiente cambio."""
import shutil

import pytest
from conftest import ROOT
from tools import tablero_mapa


@pytest.mark.browser
def test_rehace_el_mapa_y_lo_deja_para_copiar():
    assert tablero_mapa.main(["--capturas"]) in (0, None)
    destino = ROOT / "test-results/mapa"
    destino.mkdir(parents=True, exist_ok=True)
    shutil.copy(tablero_mapa.MAPA, destino / "mapa-tablero.html")
