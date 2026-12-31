"""Cada módulo del Tablero carga aunque sea el primero que se pide: los trabajos de GitHub entran por módulos distintos."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
#: En otro proceso: aquí ya hay módulos cargados, y con ellos una importación en círculo no se nota.
CADA_UNO = """
import importlib, sys
from pathlib import Path
malos = []
modulos = sorted(p.stem for p in Path("enso/tablero").glob("*.py") if p.stem not in ("__init__", "__main__"))
for nombre in modulos:
    for m in [m for m in sys.modules if m.split(".")[0] == "enso"]:
        del sys.modules[m]
    try:
        importlib.import_module(f"enso.tablero.{nombre}")
    except ImportError as exc:
        malos.append(f"{nombre}: {exc}")
print(len(modulos), *malos, sep="\\n")
"""


def test_cada_modulo_carga_aunque_sea_el_primero():
    corrida = subprocess.run([sys.executable, "-c", CADA_UNO], cwd=RAIZ, capture_output=True, text=True, timeout=300)
    assert corrida.returncode == 0, corrida.stderr[-2000:]
    cuantos, *malos = corrida.stdout.splitlines()
    assert int(cuantos) > 50 and malos == [], "Estos módulos se importan en círculo:\n" + "\n".join(malos)
