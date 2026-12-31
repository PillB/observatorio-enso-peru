"""Las pruebas se llaman igual en todos los procesos: si no, pytest-xdist se detiene («Different tests were collected»)."""
import os
import subprocess
import sys

from conftest import ROOT


def _lee(zona: str) -> subprocess.Popen:
    """Otra zona horaria es otra hora dentro de cada ZIP, sin esperar a que pase el tiempo."""
    return subprocess.Popen([sys.executable, "-m", "pytest", "--collect-only", "-q", "-p", "no:cacheprovider", "tests/test_cenepred_escenario.py", "tests/test_sinadef.py"],
                            cwd=ROOT, env=dict(os.environ, TZ=zona), stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)


def test_un_archivo_hecho_a_otra_hora_no_cambia_el_nombre_de_la_prueba():
    una, otra = _lee("UTC"), _lee("Asia/Tokyo")
    una, otra = ([x for x in p.communicate(timeout=60)[0].splitlines() if "::" in x] for p in (una, otra))
    assert len(una) > 40, una
    assert una == otra
