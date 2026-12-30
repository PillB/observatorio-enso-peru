"""La página de umbrales de los expertos abre con las cifras del Tablero (``docs/tablero/auditoria/umbrales/``), con ``node --test``."""

import re
import subprocess

import pytest
from test_geo_console import JS, _need_node

pytestmark = pytest.mark.proceso


def test_la_pagina_de_umbrales_se_compara_con_la_cifra_del_tablero():
    r = subprocess.run([_need_node(), "--test", "--test-reporter=tap", str(JS / "tablero-umbrales.test.mjs")],
                       capture_output=True, text=True, timeout=120)
    assert r.returncode == 0, r.stdout + r.stderr
    ran = re.search(r"^# pass (\d+)$", r.stdout, re.M)
    assert ran and int(ran[1]) >= 3, r.stdout
