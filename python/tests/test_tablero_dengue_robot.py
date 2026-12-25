"""El flujo diario del dengue: los pasos de git se ejecutan tal como están en el YAML, contra un repositorio de prueba."""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[2]
CODIGOS = r'"(den-[a-z-]+)"'


def _pasos(flujo: str, trabajo: str) -> dict[str, dict]:
    doc = yaml.safe_load((ROOT / ".github/workflows" / flujo).read_text(encoding="utf-8"))
    return {p.get("name", p.get("uses", "")): p for p in doc["jobs"][trabajo]["steps"]}


def _git(donde: Path, *args: str) -> str:
    return subprocess.run(["git", *args], cwd=donde, check=True, capture_output=True, text=True).stdout


class Corrida:
    """Una copia recién bajada de ``main``, con su propia carpeta temporal, como en cada corrida de Actions."""

    def __init__(self, base: Path, nombre: str):
        self.repo, self.temp = base / nombre / "repo", base / nombre / "temp"
        self.temp.mkdir(parents=True)
        subprocess.run(["git", "clone", "-q", "--depth=1", "--branch=main", f"file://{base / 'origen.git'}", str(self.repo)], check=True)

    def paso(self, flujo: str, trabajo: str, nombre: str, donde: Path | None = None) -> subprocess.CompletedProcess:
        # GitHub usa «bash -e» cuando el paso no dice otra cosa.
        return subprocess.run(["bash", "-e", "-c", _pasos(flujo, trabajo)[nombre]["run"]], cwd=donde or self.repo, capture_output=True, text=True,
                              env={**os.environ, "RUNNER_TEMP": str(self.temp)})

    def publica(self, corte: str, **mas: str) -> None:
        """Abre el archivo, escribe lo que escribiría la corrida y lo guarda."""
        abre = self.paso("tablero-dengue.yml", "publicar", "Abrir el archivo de listas")
        assert abre.returncode == 0, abre.stderr
        for ruta, texto in {"publico/lista.json": "{}", "publico/resumen.json": json.dumps({"corte": corte}), **mas}.items():
            (self.temp / "dengue" / ruta).parent.mkdir(parents=True, exist_ok=True)
            (self.temp / "dengue" / ruta).write_text(texto)
        guarda = self.paso("tablero-dengue.yml", "publicar", "Guardar la lectura y las listas", self.temp / "dengue")
        assert guarda.returncode == 0, guarda.stderr

    def recoge(self) -> tuple[int, dict[str, str]]:
        r = self.paso("observatory.yml", "build", "Fetch the dengue lists")
        return r.returncode, {p.name: p.read_text() for p in sorted((self.repo / "public/tablero/dengue").glob("*"))}


@pytest.fixture
def nueva(tmp_path, monkeypatch):
    """``nueva("a")`` es una corrida sobre un origen que solo tiene ``main``."""
    if os.name == "nt":
        pytest.skip("los pasos se ejecutan con bash")
    for quien in ("AUTHOR", "COMMITTER"):
        monkeypatch.setenv(f"GIT_{quien}_NAME", "prueba")
        monkeypatch.setenv(f"GIT_{quien}_EMAIL", "prueba@example.org")
    semilla = tmp_path / "semilla"
    semilla.mkdir()
    _git(semilla, "init", "-q", "-b", "main")
    (semilla / "codigo.json").write_text("{}")
    _git(semilla, "add", "-A")
    _git(semilla, "commit", "-qm", "main")
    _git(tmp_path, "clone", "-q", "--bare", str(semilla), "origen.git")
    return lambda nombre: Corrida(tmp_path, nombre)


def test_la_primera_corrida_crea_la_rama_y_la_segunda_sigue_sobre_ella(nueva, tmp_path):
    """Falla si la rama nace con el código de ``main`` o si la segunda corrida empieza de cero y pierde lo sellado."""
    nueva("a").publica("2026-12-24", **{"emitidos/2026-50.json": "[1]"})
    nueva("b").publica("2026-12-28", **{"emitidos/2026-51.json": "[2]"})
    origen = tmp_path / "origen.git"
    assert _git(origen, "ls-tree", "-r", "--name-only", "data-dengue").split() == [
        "emitidos/2026-50.json", "emitidos/2026-51.json", "publico/lista.json", "publico/resumen.json"]
    assert _git(origen, "log", "--format=%s", "data-dengue").splitlines() == ["data(dengue): corte del 2026-12-28", "data(dengue): corte del 2026-12-24"]


def test_el_sitio_recoge_los_dos_documentos_o_ninguno(nueva):
    """Falla si un documento dañado llega al sitio, o si uno solo de los dos se publica."""
    assert nueva("sin").recoge() == (0, {})
    nueva("a").publica("2026-12-24")
    assert nueva("bien").recoge() == (0, {"lista.json": "{}", "resumen.json": '{"corte": "2026-12-24"}'})
    nueva("b").publica("2026-12-28", **{"publico/lista.json": '{"alto": ['})
    codigo, copiados = nueva("mal").recoge()
    assert codigo != 0 and copiados == {}
    assert _pasos("observatory.yml", "build")["Fetch the dengue lists"]["continue-on-error"] is True


def test_la_vigilancia_corre_aunque_la_lectura_falle_y_mira_lo_que_se_escribio():
    pasos = _pasos("tablero-dengue.yml", "publicar")
    nombres = list(pasos)
    vigila = pasos["Avisar si la lista está vieja o acierta menos que el mapa de casos"]
    assert nombres.index("Guardar la lectura y las listas") < len(nombres) - 1 and vigila["if"] == "always()"
    salida = re.search(r'--salida "\$RUNNER_TEMP(\S+)"', pasos["Leer la sala y armar las listas"]["run"])[1]
    assert f"RUNNER_TEMP}}{salida}/resumen.json" in vigila["with"]["script"]


def test_vigilancia_con_node():
    node = shutil.which("node")
    if not node:
        if os.environ.get("CI"):
            pytest.fail("la prueba de la vigilancia necesita Node")
        pytest.skip("requiere Node")
    r = subprocess.run([node, "--test", "--test-reporter=tap", str(Path(__file__).parent / "js/dengue-vigila.test.mjs")],
                       capture_output=True, text=True, timeout=60)
    assert r.returncode == 0, r.stdout[-4000:]
    assert "# fail 0" in r.stdout


def _codigos_del_programa() -> set[str]:
    archivos = [*(ROOT / "python/enso/tablero").glob("den_*.py"), ROOT / "python/enso/tablero/dengue.py"]
    return {c for f in archivos for c in re.findall(CODIGOS, f.read_text(encoding="utf-8"))}


def test_cada_codigo_esta_explicado_y_la_vigilancia_no_espera_uno_que_no_existe():
    """Falla si un aviso nuevo sale sin explicación, o si la vigilancia nombra un código mal escrito y no avisa nunca."""
    codigos = _codigos_del_programa()
    filas = set(re.findall(r"^\| `(den-[a-z-]+)` \|", (ROOT / "docs/tablero/dengue.md").read_text(encoding="utf-8"), re.M))
    vigila = set(re.findall(r"'(den-[a-z-]+)'", (ROOT / ".github/scripts/dengue-vigila.cjs").read_text(encoding="utf-8")))
    assert len(codigos) >= 11 and codigos == filas
    assert vigila and vigila <= codigos
