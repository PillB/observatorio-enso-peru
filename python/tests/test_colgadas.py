"""El vigía de pruebas colgadas (colgadas.py), en una suite de mentira con una que espera para siempre, como lo hace Playwright: en un greenlet."""

import os
import re
import subprocess
import sys
import threading
import time
from pathlib import Path

import colgadas

SUITE = '''
import time
import weakref
import greenlet
import pytest

def espera_a_la_pagina():
    greenlet.getcurrent().parent.switch()

@pytest.mark.parametrize("n", range(6))
def test_sana(n):
    time.sleep(0.05)

class Algo: pass
rota = weakref.proxy(Algo())  # ya no apunta a nada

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
    r = _corre(tmp_path, "-n", "2", "--dist", "worksteal")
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


def test_el_reloj_que_suena_cuando_la_prueba_ya_termino_no_hace_nada(monkeypatch):
    """Si no, terminaba el proceso con la prueba siguiente adentro, y fallaba una sana."""
    hechos = []
    monkeypatch.setattr(colgadas, "_escribe", lambda *a: hechos.append("escribe"))
    monkeypatch.setattr(colgadas.os, "_exit", lambda n: hechos.append(n))
    monkeypatch.setenv("PYTEST_XDIST_WORKER", "gw0")
    reloj = colgadas.Reloj("x")
    reloj.para()
    reloj.suena("x", threading.get_ident())
    assert hechos == []


def test_la_prueba_que_termina_mientras_suena_no_deja_pasar_a_la_siguiente(monkeypatch):
    hechos, empezo = [], threading.Event()
    monkeypatch.setattr(colgadas, "_escribe", lambda *a: (empezo.set(), time.sleep(0.3)))
    monkeypatch.setattr(colgadas.os, "_exit", lambda n: hechos.append("termina"))
    monkeypatch.setenv("PYTEST_XDIST_WORKER", "gw0")
    reloj = colgadas.Reloj("x")
    threading.Thread(target=reloj.suena, args=("x", threading.get_ident())).start()
    assert empezo.wait(5)
    reloj.para()
    hechos.append("la siguiente")
    assert hechos == ["termina", "la siguiente"]


def test_si_no_se_puede_escribir_igual_termina(monkeypatch):
    def falla(*_):
        raise OSError("sin salida")

    hechos = []
    monkeypatch.setattr(colgadas, "_escribe", falla)
    monkeypatch.setattr(colgadas.os, "_exit", lambda n: hechos.append(n))
    monkeypatch.setenv("PYTEST_XDIST_WORKER", "gw0")
    reloj = colgadas.Reloj("x")
    try:
        reloj.suena("x", threading.get_ident())
    except OSError:
        pass
    reloj.para()
    assert hechos == [70]


def test_desde_la_raiz_del_repositorio_tambien_se_juntan():
    env = {k: v for k, v in os.environ.items() if not k.startswith("PYTEST_")}
    r = subprocess.run([sys.executable, "-m", "pytest", "--collect-only", "-q", "-p", "no:cacheprovider", "--ignore-glob=*/test_[!c]*"], cwd=Path(__file__).parents[2], env=env, capture_output=True, text=True, timeout=110)
    assert "non-top-level conftest" not in r.stdout + r.stderr and " tests collected" in r.stdout, r.stdout[-2000:] + r.stderr[-2000:]
