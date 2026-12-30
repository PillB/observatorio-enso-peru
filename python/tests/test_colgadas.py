"""El vigía de pruebas colgadas (colgadas.py), en una suite de mentira con una que espera para siempre, como lo hace Playwright: en un greenlet."""

import os
import re
import subprocess
import sys
from pathlib import Path

SUITE = '''
import time
import greenlet
import pytest

def espera_a_la_pagina():
    greenlet.getcurrent().parent.switch()

@pytest.mark.parametrize("n", range(6))
def test_sana(n):
    time.sleep(0.05)

def test_colgada():
    en_espera = greenlet.greenlet(espera_a_la_pagina)
    en_espera.switch()  # queda esperando, y el ciclo de eventos no vuelve
    time.sleep(8)

@pytest.mark.parametrize("n", range(6))
def test_sana_despues(n):
    time.sleep(0.05)
'''


def _corre(tmp_path, *args, limite="2"):
    (tmp_path / "test_mentira.py").write_text(SUITE, encoding="utf-8")
    env = {k: v for k, v in os.environ.items() if not k.startswith("PYTEST_")} | {"ENSO_LIMITE_PRUEBA": limite, "PYTHONPATH": str(Path(__file__).parent)}
    return subprocess.run([sys.executable, "-m", "pytest", "-p", "colgadas", "-p", "no:cacheprovider", *args, "test_mentira.py"], cwd=tmp_path, env=env, capture_output=True, text=True, timeout=50)


def test_la_colgada_falla_con_su_nombre_y_las_demas_terminan(tmp_path):
    r = _corre(tmp_path, "-n", "2")
    assert r.returncode == 1, r.stdout + r.stderr
    assert "1 failed, 12 passed" in r.stdout
    assert re.search(r"FAILED test_mentira\.py::test_colgada", r.stdout)


def test_dice_en_que_linea_esperaba_dentro_del_greenlet(tmp_path):
    r = _corre(tmp_path, "-n", "2")
    dicho = r.stderr[r.stderr.index("COLGADA: test_mentira.py::test_colgada"):]
    assert "in espera_a_la_pagina" in dicho, dicho  # el greenlet que espera
    assert "in test_colgada" in dicho, dicho  # y el que corre


def test_sin_xdist_lo_escribe_y_no_corta_la_corrida(tmp_path):
    r = _corre(tmp_path)
    assert r.returncode == 0 and "13 passed" in r.stdout, r.stdout + r.stderr
    assert "COLGADA: test_mentira.py::test_colgada" in r.stderr


def test_una_prueba_que_termina_a_tiempo_no_dispara_nada(tmp_path):
    r = _corre(tmp_path, "-n", "2", "-k", "sana")
    assert r.returncode == 0 and "12 passed" in r.stdout and "COLGADA" not in r.stderr, r.stdout + r.stderr
