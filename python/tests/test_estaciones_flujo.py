"""El flujo diario de estaciones (.github/workflows/estaciones.yml) y su vigilancia.

Los pasos que abren y guardan la rama se corren de verdad, contra un repositorio de mentira en el disco.
"""

from __future__ import annotations

import ast
import fnmatch
import json
import os
import re
import shutil
import subprocess
from pathlib import Path

import pytest
import yaml

PY = Path(__file__).resolve().parents[1]
ROOT = PY.parent


def _flujo(nombre: str = "estaciones.yml") -> dict:
    return yaml.safe_load((ROOT / ".github/workflows" / nombre).read_text(encoding="utf-8"))


def _pasos(trabajo: str) -> list[dict]:
    return _flujo()["jobs"][trabajo]["steps"]


def _paso(nombre: str) -> dict:
    return next(p for p in _pasos("revisar") if p.get("name") == nombre)


def test_vigilancia_con_node():
    node = shutil.which("node")
    if not node:
        if os.environ.get("CI"):
            pytest.fail("la prueba de la vigilancia necesita Node")
        pytest.skip("requiere Node")
    r = subprocess.run([node, "--test", "--test-reporter=tap", str(Path(__file__).parent / "js/estaciones-vigila.test.mjs")],
                       capture_output=True, text=True, timeout=60)
    assert r.returncode == 0, r.stdout[-4000:]
    assert "# fail 0" in r.stdout


def test_una_prueba_rota_no_cuesta_un_dia_de_lluvia_y_las_dos_cosas_avisan():
    trabajos = _flujo()["jobs"]
    assert "needs" not in trabajos["revisar"]
    avisar = trabajos["avisar"]
    assert set(avisar["needs"]) == set(trabajos) - {"avisar"}
    assert "always()" in avisar["if"] and "refs/heads/main" in avisar["if"]
    assert avisar["permissions"] == {"contents": "read", "issues": "write"}
    guion = avisar["steps"][-1]
    assert {k: guion["env"][k] for k in ("PRUEBAS", "REVISAR")} == {
        "PRUEBAS": "${{ needs.pruebas.result }}", "REVISAR": "${{ needs.revisar.result }}"}


def test_el_vigilante_de_cada_seis_horas_mira_la_rama_y_no_cierra_nada():
    p = next(p for p in _flujo("watchdog.yml")["jobs"]["check"]["steps"] if "estaciones-vigila" in json.dumps(p))
    assert p["if"] == "always()" and "env" not in p          # sin REVISAR no sabe si la última corrida falló


def test_la_llave_de_escritura_solo_existe_al_guardar():
    assert _flujo()["permissions"] == {"contents": "read"}
    pasos = [p for t in _flujo()["jobs"].values() for p in t["steps"]]
    copias = [p["with"]["persist-credentials"] for p in pasos if "actions/checkout" in p.get("uses", "")]
    assert copias == [False] * 3
    assert [p.get("name") for p in pasos if re.search(r"github\.token|secrets\.", json.dumps(p))] == ["Guardar el archivo"]


def test_las_capas_crudas_se_guardan_noventa_dias_aunque_la_revision_falle():
    corre = _paso("Pluviómetros")["run"]
    carpeta = re.search(r'--crudo "\$RUNNER_TEMP/(\w+)"', corre).group(1)
    sube = next(p for p in _pasos("revisar") if p.get("uses", "").startswith("actions/upload-artifact"))
    assert sube["with"]["path"] == "${{ runner.temp }}/" + carpeta and sube["with"]["retention-days"] == 90
    assert "!cancelled()" in sube["if"]


def _de_un_from(archivo: Path, n: ast.ImportFrom) -> set[str]:
    paquete = ".".join(archivo.relative_to(PY).with_suffix("").parts[:-n.level]) if n.level else ""
    base = ".".join(x for x in (paquete, n.module) if x)
    return {base} | {f"{base}.{a.name}" for a in n.names}


def _importa(archivo: Path) -> set[str]:
    """Los módulos del repositorio que un archivo nombra en sus `import`, también los de dentro de una función."""
    lee = {ast.Import: lambda n: {a.name for a in n.names}, ast.ImportFrom: lambda n: _de_un_from(archivo, n)}
    nodos = [n for n in ast.walk(ast.parse(archivo.read_text(encoding="utf-8"))) if type(n) in lee]
    nombres = set().union(*(lee[type(n)](n) for n in nodos))
    rutas = {f"{x.replace('.', '/')}.py" for x in nombres} | {f"tests/{x}.py" for x in nombres}
    return {f"python/{r}" for r in rutas if (PY / r).is_file()}


def _cubierto(ruta: str) -> bool:
    filtro = _flujo()[True]["pull_request"]["paths"]
    return any(fnmatch.fnmatch(ruta, p.replace("**", "*")) for p in filtro)


def _documentos(archivo: Path) -> set[str]:
    """Los documentos y esquemas de estaciones que un archivo cita por su ruta."""
    return {f"docs/{m}" for m in re.findall(r"docs/(estaciones[\w/-]*\.(?:md|json))", archivo.read_text(encoding="utf-8"))}


def test_el_filtro_del_flujo_cubre_lo_que_el_control_y_sus_pruebas_usan():
    """Un cambio en cualquiera de estos archivos puede romper la corrida: debe correr estas pruebas."""
    propios = [*(PY / "enso/estaciones").glob("*.py"), *(PY / "tests").glob("*estaciones*.py"), PY / "tests/test_rios_desborde.py"]
    usados = set().union(*map(_importa, propios))
    assert {"python/enso/tablero/pro_red.py", "python/tools/backtest_rios.py", "python/tests/estaciones_base.py"} <= usados
    documentos = set().union(*map(_documentos, propios))
    assert "docs/estaciones-y-rios.md" in documentos
    suyos = {p.relative_to(PY.parent).as_posix() for p in propios}
    assert [u for u in sorted(usados | documentos | suyos) if not _cubierto(u)] == []


def test_el_flujo_corre_todas_las_pruebas_de_estaciones_y_rios():
    orden = next(p["run"] for p in _flujo()["jobs"]["pruebas"]["steps"] if "pytest" in p.get("run", ""))
    corre = {a.name for patron in re.findall(r"tests/\S+\.py", orden) for a in PY.glob(patron)}
    assert corre == {a.name for a in (PY / "tests").glob("test_*.py") if "from enso.estaciones" in a.read_text(encoding="utf-8")
                     or "estaciones.yml" in a.read_text(encoding="utf-8")}


# --- La rama data-estaciones, de verdad -----------------------------------------------------------------------------------

def _git(donde: Path, *orden: str) -> str:
    return subprocess.run(["git", "-c", "init.defaultBranch=main", "-c", "user.name=p", "-c", "user.email=p@p.test", *orden],
                          cwd=donde, check=True, capture_output=True, text=True).stdout.strip()


@pytest.fixture
def remoto(tmp_path):
    """Un remoto con una sola rama, como estará el repositorio la primera noche."""
    origen, semilla = tmp_path / "origen.git", tmp_path / "semilla"
    _git(tmp_path, "init", "-q", "--bare", str(origen))
    _git(tmp_path, "init", "-q", str(semilla))
    (semilla / "README.md").write_text("código", encoding="utf-8")
    _git(semilla, "add", "-A")
    _git(semilla, "commit", "-qm", "inicio")
    _git(semilla, "push", "-q", str(origen), "HEAD:main")
    return origen


def _corre_paso(nombre: str, copia: Path, temporal: Path, donde: Path) -> subprocess.CompletedProcess:
    entorno = {**os.environ, "RUNNER_TEMP": str(temporal), "TOKEN": "llave", "GIT_CONFIG_GLOBAL": "/dev/null"}
    orden = re.sub(r"sleep \$\(.*?\)\)", "sleep 0", _paso(nombre)["run"])
    return subprocess.run(["bash", "-e", "-c", orden], cwd=donde, env=entorno, capture_output=True, text=True, timeout=60)


def _noche(remoto: Path, base: Path, archivo: str) -> subprocess.CompletedProcess:
    """Una corrida: copia limpia del código, abre la rama, deja un archivo y guarda."""
    base.mkdir()
    copia = base / "copia"
    _git(base, "clone", "-q", "--depth=1", f"file://{remoto}", str(copia))
    abre = _corre_paso("Abrir el archivo", copia, base, copia)
    assert abre.returncode == 0, abre.stderr
    (base / "estaciones" / archivo).write_text(archivo, encoding="utf-8")
    return _corre_paso("Guardar el archivo", copia, base, base / "estaciones")


def test_la_primera_noche_crea_la_rama_sin_el_codigo_y_la_segunda_agrega(remoto, tmp_path):
    assert _noche(remoto, tmp_path / "n1", "uno").returncode == 0
    assert _noche(remoto, tmp_path / "n2", "dos").returncode == 0
    assert _git(remoto, "ls-tree", "--name-only", "data-estaciones").split() == ["dos", "uno"]
    assert _git(remoto, "rev-list", "--count", "data-estaciones") == "2"
    assert _git(remoto, "log", "-1", "--format=%an", "main") == "p"          # el código no se toca


def test_si_no_se_puede_subir_la_corrida_falla_y_lo_dice(remoto, tmp_path):
    gancho = remoto / "hooks" / "pre-receive"
    gancho.write_text("#!/bin/sh\nexit 1\n", encoding="utf-8")
    gancho.chmod(0o755)
    r = _noche(remoto, tmp_path / "n1", "uno")
    assert r.returncode == 1 and "::error::No se pudo subir a data-estaciones" in r.stdout
    assert "llave" not in r.stdout + r.stderr
