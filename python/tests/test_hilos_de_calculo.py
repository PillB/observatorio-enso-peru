"""Con las pruebas en paralelo, cada proceso calcula con un solo hilo; con una sola a la vez, o si alguien pidió otra cosa, no se toca."""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import pytest

pytest.importorskip("numpy")  # el trabajo «non-browser» no la instala; con ella corre en «tablero-cadenas»

AQUI = Path(__file__).resolve().parent
#: Lo que cuenta es cuántos hilos abre de verdad quien multiplica, no lo que dice el entorno: si numpy se cargara antes, la variable llegaría tarde.
CUENTA = "import conftest, numpy as np, os; np.ones((900, 900)) @ np.ones((900, 900)); print(len(os.listdir('/proc/self/task')))"


@pytest.mark.skipif(not Path("/proc/self/task").exists() or (os.cpu_count() or 1) < 2, reason="los hilos se cuentan en /proc, con dos núcleos o más")
@pytest.mark.parametrize("entorno, uno_solo", [({"PYTEST_XDIST_WORKER": "gw0"}, True), ({}, False), ({"PYTEST_XDIST_WORKER": "gw0", "OPENBLAS_NUM_THREADS": "2"}, False)],
                         ids=["en paralelo", "sola", "si alguien pidió dos"])
def test_en_paralelo_cada_proceso_calcula_con_un_hilo(entorno, uno_solo):
    limpio = {k: v for k, v in os.environ.items() if k not in ("PYTEST_XDIST_WORKER", "OPENBLAS_NUM_THREADS")}
    r = subprocess.run([sys.executable, "-c", CUENTA], cwd=AQUI, env={**limpio, **entorno}, capture_output=True, text=True, timeout=60, check=True)
    assert (int(r.stdout) == 1) is uno_solo
