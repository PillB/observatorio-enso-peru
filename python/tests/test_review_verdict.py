"""El lector de resultados de revisión (``scripts/review/verdict.mjs``), con ``node --test``, dentro de la suite de pytest."""

import re
import subprocess

import pytest
from test_geo_console import JS, _need_node

# Prueba de una herramienta de trabajo: corre en cada PR (ci.yml) y no frena la publicación (observatory.yml).
pytestmark = pytest.mark.proceso


def test_reviewer_result_parser_with_node():
    r = subprocess.run([_need_node(), "--test", "--test-reporter=tap", str(JS / "review-verdict.test.mjs")],
                       capture_output=True, text=True, timeout=120)
    assert r.returncode == 0, r.stdout + r.stderr
    # Un «node --test» que no encuentra pruebas también sale con 0: se cuenta lo que corrió.
    ran = re.search(r"^# pass (\d+)$", r.stdout, re.M)
    assert ran and int(ran[1]) >= 14, r.stdout
