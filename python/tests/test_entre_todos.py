"""``entre_todos.reparte``: la misma cuenta, hecha una vez entre varios procesos."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import entre_todos

PROCESO = """
import sys, time
from pathlib import Path
sys.path.insert(0, sys.argv[1])
import entre_todos
def hace(p):
    with open(sys.argv[3], "a") as f: f.write(p + "\\n")
    time.sleep(0.05)
    return p.upper()
print("".join(entre_todos.reparte(Path(sys.argv[2]), "abcdefghij", hace)))
"""


def test_tres_procesos_leen_lo_mismo_y_cada_pedazo_se_hace_una_vez(tmp_path):
    hechos = tmp_path / "hechos.txt"
    orden = [sys.executable, "-c", PROCESO, str(Path(__file__).parent), str(tmp_path / "comun"), str(hechos)]
    procesos = [subprocess.Popen(orden, stdout=subprocess.PIPE, text=True) for _ in range(3)]
    assert [p.communicate(timeout=60)[0].strip() for p in procesos] == ["ABCDEFGHIJ"] * 3
    assert sorted(hechos.read_text(encoding="utf-8").split()) == list("abcdefghij")


def test_si_quien_lo_tomo_murio_se_hace_de_nuevo(tmp_path):
    (tmp_path / "1.tomado").touch()
    assert entre_todos.reparte(tmp_path, ["a", "b"], str.upper, espera=0.3) == ["A", "B"]
