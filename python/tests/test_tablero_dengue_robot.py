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
CODIGOS = r"""["'](den-[a-z-]+)["']"""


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

    def paso(self, flujo: str, trabajo: str, nombre: str, donde: Path | None = None, **entorno: str) -> subprocess.CompletedProcess:
        # GitHub usa «bash -e» cuando el paso no dice otra cosa.
        return subprocess.run(["bash", "-e", "-c", _pasos(flujo, trabajo)[nombre]["run"]], cwd=donde or self.repo, capture_output=True, text=True,
                              env={**os.environ, "RUNNER_TEMP": str(self.temp), **entorno})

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
    dichos = _git(origen, "log", "--format=%s", "data-dengue").splitlines()
    assert len(dichos) == 2 and all(re.fullmatch(r"data\(dengue\): lectura del \d{4}-\d\d-\d\d", d) for d in dichos)


def test_lo_que_queda_a_medias_no_se_guarda_y_sin_cambios_no_hay_otra_version(nueva, tmp_path):
    """Falla si un ``.tmp`` de una corrida cortada llega a la rama, o si cada corrida sin novedades le agrega una versión."""
    nueva("a").publica("2026-12-24", **{"pendiente.json": "{}", "casos/2026.tmp": "{", "casos/2026.json": "{}"})
    nueva("b").publica("2026-12-24")
    origen = tmp_path / "origen.git"
    assert "casos/2026.tmp" not in _git(origen, "ls-tree", "-r", "--name-only", "data-dengue") and "pendiente.json" in _git(origen, "ls-tree", "-r", "--name-only", "data-dengue")
    assert len(_git(origen, "log", "--format=%s", "data-dengue").splitlines()) == 1


@pytest.mark.parametrize("sale, cumple, llega", [(0, 0, True), (2, 0, False), (1, 0, False), (0, 1, False)])
def test_solo_reemplaza_la_lista_una_corrida_buena_que_cumple_el_contrato(nueva, tmp_path, sale, cumple, llega):
    """Con un ``python`` de mentira que escribe dos documentos y sale con ``sale``, y un validador que sale con ``cumple``. Falla
    si la corrida caída o el documento sin contrato reemplaza la lista de ayer, o si el código de salida no llega a la vigilancia."""
    c = nueva("a")
    (c.temp / "dengue/publico").mkdir(parents=True)
    (c.temp / "dengue/publico/lista.json").write_text("ayer")
    (c.repo / "python").mkdir()
    bin_, salida = tmp_path / "bin", tmp_path / "salida"
    bin_.mkdir()
    (bin_ / "python").write_text(f"""#!/bin/bash
if [ "$1" = -m ]; then mkdir -p "$6"; echo hoy > "$6/lista.json"; echo hoy > "$6/resumen.json"; exit {sale}; fi
exit {cumple}
""")
    (bin_ / "python").chmod(0o755)
    r = c.paso("tablero-dengue.yml", "publicar", "Leer la sala y armar las listas", c.repo / "python", GITHUB_OUTPUT=str(salida),
               PATH=f"{bin_}:{os.environ['PATH']}")
    assert (r.returncode == 0) == llega and salida.read_text() == f"rc={sale}\n"
    assert (c.temp / "dengue/publico/lista.json").read_text().strip() == ("hoy" if llega else "ayer")


def test_el_sitio_recoge_los_dos_documentos_o_ninguno(nueva):
    """Falla si un documento dañado llega al sitio, o si uno solo de los dos se publica."""
    assert nueva("sin").recoge() == (0, {})
    nueva("a").publica("2026-12-24")
    assert nueva("bien").recoge() == (0, {"lista.json": "{}", "resumen.json": '{"corte": "2026-12-24"}'})
    nueva("b").publica("2026-12-28", **{"publico/lista.json": '{"alto": ['})
    codigo, copiados = nueva("mal").recoge()
    assert codigo != 0 and copiados == {}
    assert _pasos("observatory.yml", "build")["Fetch the dengue lists"]["continue-on-error"] is True


def test_lo_leido_se_guarda_aunque_no_haya_lista():
    """El año cerrado y la lectura dudosa que espera confirmación nacen en corridas que fallan. Falla si se pierden, o si se
    guarda algo sin haber abierto bien la rama."""
    pasos = _pasos("tablero-dengue.yml", "publicar")
    nombres = list(pasos)
    orden = ["Abrir el archivo de listas", "Cerrar el año anterior, si le falta algo", "Leer la sala y armar las listas", "Guardar la lectura y las listas"]
    assert [n for n in nombres if n in orden] == orden and pasos[orden[1]]["continue-on-error"] is True
    assert pasos[orden[3]]["if"] == "${{ !cancelled() && steps.abrir.outcome == 'success' }}"
    for n in orden[1:3]:
        assert '"$RUNNER_TEMP/dengue"' in pasos[n]["run"]


def _node() -> str:
    node = shutil.which("node")
    if not node:
        if os.environ.get("CI"):
            pytest.fail("la prueba de la vigilancia necesita Node")
        pytest.skip("requiere Node")
    return node


@pytest.mark.parametrize("pruebas, publicar, rc, fallo", [
    ("success", "success", "0", ""), ("failure", "skipped", "", "pruebas"), ("success", "failure", "0", "publicar"),
    ("success", "failure", "2", ""), ("success", "failure", "1", "publicar"), ("success", "failure", "", "publicar")])
def test_que_falla_llega_a_la_vigilancia(pruebas, publicar, rc, fallo):
    """La expresión del YAML, evaluada: con estos operadores GitHub y JavaScript hacen lo mismo. Falla si una subida que no pudo,
    una instalación rota o unas pruebas rojas pasan calladas, o si la caída del CDC se avisa como falla del robot."""
    trabajo = yaml.safe_load((ROOT / ".github/workflows/tablero-dengue.yml").read_text(encoding="utf-8"))["jobs"]["vigilar"]
    assert trabajo["needs"] == ["pruebas", "publicar"] and trabajo["if"].startswith("always()") and trabajo["permissions"]["issues"] == "write"
    paso = trabajo["steps"][-1]
    assert "fallo: process.env.FALLO" in paso["with"]["script"]
    expresion = re.fullmatch(r"\$\{\{(.*)\}\}", paso["env"]["FALLO"])[1]
    needs = {"pruebas": {"result": pruebas}, "publicar": {"result": publicar, "outputs": {"rc": rc}}}
    r = subprocess.run([_node(), "-p", f"const needs = {json.dumps(needs)}; {expresion}"], capture_output=True, text=True, check=True)
    assert r.stdout.strip("\n") == fallo


def test_vigilancia_con_node():
    r = subprocess.run([_node(), "--test", "--test-reporter=tap", str(Path(__file__).parent / "js/dengue-vigila.test.mjs")],
                       capture_output=True, text=True, timeout=60)
    assert r.returncode == 0, r.stdout[-4000:]
    assert "# fail 0" in r.stdout


def _codigos_del_programa() -> set[str]:
    """Los de los avisos y los que solo salen en el registro de una corrida."""
    archivos = [*(ROOT / "python/enso/tablero").glob("den_*.py"), ROOT / "python/enso/tablero/dengue.py"]
    registro = [ROOT / "python/tools/dengue_fuentes.py", ROOT / ".github/workflows/observatory.yml"]
    return {c for f in archivos for c in re.findall(CODIGOS, f.read_text(encoding="utf-8"))} | {
        c for f in registro for c in re.findall(r"::(den-[a-z-]+):", f.read_text(encoding="utf-8"))}


def test_cada_codigo_esta_explicado_y_la_vigilancia_no_espera_uno_que_no_existe():
    """Falla si un aviso nuevo sale sin explicación, o si la vigilancia nombra un código mal escrito y no avisa nunca."""
    codigos = _codigos_del_programa()
    filas = set(re.findall(r"^\| `(den-[a-z-]+)` \|", (ROOT / "docs/tablero/dengue.md").read_text(encoding="utf-8"), re.M))
    vigila = set(re.findall(r"'(den-[a-z-]+)'", (ROOT / ".github/scripts/dengue-vigila.cjs").read_text(encoding="utf-8")))
    assert len(codigos) >= 17 and codigos == filas
    assert vigila and vigila <= codigos
