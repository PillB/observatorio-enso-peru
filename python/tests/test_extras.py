"""Las pruebas se cargan también donde faltan las bibliotecas de un solo tema.

``ci.yml`` y el control del registro instalan solo ``requirements-dev.txt``: no traen numpy ni OpenCV. Un archivo de pruebas
que importe una de ellas sin ``pytest.importorskip`` no se salta: detiene la suite entera. En una computadora que las tiene
todas no se nota. Pasó el 28 de diciembre de 2026 con ``test_estaciones_lecturas.py``.
"""

from __future__ import annotations

import os
import re
import subprocess
import sys
from pathlib import Path

import pytest

PYTHON = Path(__file__).resolve().parents[1]
MODULO = {"opencv-python-headless": "cv2", "scikit-learn": "sklearn"}
SIEMPRE = {"requirements.txt", "requirements-dev.txt"}

#: Se niega a importarlas, como si no estuvieran. Un ``None`` en ``sys.modules`` no es lo mismo: scipy ve ahí el nombre y pide ``torch.Tensor``.
SIN = """import sys


class Falta:
    @staticmethod
    def find_spec(nombre, *_):
        if nombre.split(".")[0] in {}:
            raise ModuleNotFoundError(f"No module named '{{nombre}}'", name=nombre)


sys.meta_path.insert(0, Falta)
"""


def _paquetes(archivo: Path) -> set[str]:
    nombres = re.findall(r"^([A-Za-z][\w.-]*)", archivo.read_text(encoding="utf-8"), re.MULTILINE)
    return {MODULO.get(n.lower(), n.lower()) for n in nombres}


def _de_un_tema() -> set[str]:
    """Lo que piden los ``requirements-<tema>.txt`` y no instala el trabajo principal."""
    archivos = sorted(PYTHON.glob("requirements*.txt"))
    siempre = set().union(*(_paquetes(a) for a in archivos if a.name in SIEMPRE))
    return set().union(*(_paquetes(a) for a in archivos if a.name not in SIEMPRE)) - siempre


def _carga(carpeta: Path, faltan: set[str], *pruebas: Path) -> subprocess.CompletedProcess[str]:
    (carpeta / "sin_extras.py").write_text(SIN.format(sorted(faltan)), encoding="utf-8")
    return subprocess.run([sys.executable, "-m", "pytest", "-q", "--collect-only", "-p", "sin_extras", "-p", "no:cacheprovider", *map(str, pruebas)],
                          cwd=PYTHON, capture_output=True, text=True, encoding="utf-8", timeout=300,
                          env={**os.environ, "PYTHONPATH": str(carpeta), "PYTHONIOENCODING": "utf-8"})


def test_se_sabe_que_bibliotecas_son_de_un_solo_tema():
    faltan = _de_un_tema()
    assert {"numpy", "h5py", "cv2", "sklearn", "openpyxl"} <= faltan
    assert not faltan & {"pytest", "httpx", "yaml", "pyyaml", "jsonschema"}


def _se_queja(r: subprocess.CompletedProcess[str]) -> str:
    return "" if r.returncode == 0 else "\n".join(x for x in r.stdout.splitlines() if x.startswith(("ERROR", "E  "))) or r.stderr[-2000:]


def test_las_pruebas_se_cargan_sin_ninguna_biblioteca_de_un_tema(tmp_path):
    assert _se_queja(_carga(tmp_path, _de_un_tema(), PYTHON / "tests")) == ""


@pytest.mark.parametrize("falta", sorted(_de_un_tema()))
def test_las_pruebas_que_se_saltan_por_una_se_saltan_tambien_por_las_otras(tmp_path, falta):
    """Con numpy y sin OpenCV, el que solo avisa que necesita numpy también detiene la suite."""
    avisan = [p for p in sorted((PYTHON / "tests").glob("test_*.py")) if "importorskip(" in p.read_text(encoding="utf-8")]
    assert len(avisan) > 10
    assert _se_queja(_carga(tmp_path, {falta}, *avisan)) == ""


def test_un_archivo_que_no_avisa_que_le_falta_una_biblioteca_se_nota(tmp_path):
    (tmp_path / "test_mal.py").write_text("import numpy\n\n\ndef test_x():\n    assert numpy\n", encoding="utf-8")
    assert "test_mal.py" in _se_queja(_carga(tmp_path, {"numpy"}, tmp_path / "test_mal.py"))
