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


def test_la_primera_corrida_con_la_fuente_caida_no_deja_rama_ni_otra_falla(nueva, tmp_path):
    """Todavía no hay nada que subir. Falla si el paso de guardar sale en rojo: la vigilancia culparía al robot y no a la fuente."""
    c = nueva("a")
    assert c.paso("tablero-dengue.yml", "publicar", "Abrir el archivo de listas").returncode == 0
    assert c.paso("tablero-dengue.yml", "publicar", "Guardar la lectura y las listas", c.temp / "dengue").returncode == 0
    assert _git(tmp_path / "origen.git", "branch", "--list", "data-dengue") == ""


def python_de_mentira(tmp_path: Path, sale: int = 0, malo: str = "") -> str:
    """Un ``python`` que cierra el año, escribe la lectura de hoy en el archivo y los dos documentos, y sale con ``sale``; con 2 solo
    anota la lectura dudosa. El validador rechaza el documento ``malo``. Devuelve el PATH con el que se lo encuentra."""
    bin_ = tmp_path / "bin"
    bin_.mkdir()
    (bin_ / "python").write_text(f"""#!/bin/bash
case "$2" in
  tools.dengue_fuentes) mkdir -p "$5/casos"; echo cerrado > "$5/casos/2025.json"; echo medio > "$5/casos/2025.tmp"; exit 0;;
  enso.tablero.dengue) if [ {sale} = 2 ]; then echo duda > "$4/pendiente.json"; exit 2; fi
    mkdir -p "$4/emitidos" "$6"; echo hoy > "$4/emitidos/2026-51.json"; echo hoy > "$4/cortes.json"
    echo hoy > "$6/lista.json"; echo hoy > "$6/resumen.json"; exit {sale};;
esac
[ "$2" != "{malo}" ]
""")
    (bin_ / "python").chmod(0o755)
    return f"{bin_}:{os.environ['PATH']}"


@pytest.mark.parametrize("hay_rama", [True, False])
@pytest.mark.parametrize("sale, malo, de_hoy", [
    (0, "", dict.fromkeys(("cortes.json", "emitidos/2026-51.json", "publico/lista.json", "publico/resumen.json"), "hoy")),
    (0, "dengue", {}), (0, "dengue-resumen", {}), (1, "", {}), (2, "", {"pendiente.json": "duda"})])
def test_si_la_lista_no_cumple_su_contrato_no_queda_nada_de_esa_lectura(nueva, tmp_path, hay_rama, sale, malo, de_hoy):
    """Los cuatro pasos seguidos; con ``sale`` en 1 el programa se cae después de escribir en el archivo. Falla si se guarda una lectura
    que nadie vio, que mañana sería «el corte anterior», o se sella una lista que no se publicó; si solo se revisa uno de los dos
    documentos; si el año recién cerrado o la lectura que espera confirmación se deshacen; o si se pierde lo que ya estaba."""
    if hay_rama:
        nueva("antes").publica("2026-12-24", **{"cortes.json": "ayer"})
    c, camino, estado = nueva("hoy"), python_de_mentira(tmp_path, sale, malo), {}
    (c.repo / "python").mkdir()
    for paso, donde in (("Abrir el archivo de listas", c.repo), ("Cerrar el año anterior, si le falta algo", c.repo / "python"),
                        ("Leer la sala y armar las listas", c.repo / "python"), ("Guardar la lectura y las listas", c.temp / "dengue")):
        estado[paso] = c.paso("tablero-dengue.yml", "publicar", paso, donde, GITHUB_OUTPUT=str(tmp_path / "salida"), PATH=camino).returncode
    assert list(estado.values()) == [0, 0, sale or int(bool(malo)), 0]
    origen = tmp_path / "origen.git"
    guardado = {f: _git(origen, "show", f"data-dengue:{f}").strip() for f in _git(origen, "ls-tree", "-r", "--name-only", "data-dengue").split()}
    de_antes = {"cortes.json": "ayer", "publico/lista.json": "{}", "publico/resumen.json": '{"corte": "2026-12-24"}'} if hay_rama else {}
    assert guardado == {**de_antes, "casos/2025.json": "cerrado", **de_hoy}


@pytest.mark.parametrize("sale, malo, llega", [(0, "", True), (2, "", False), (1, "", False), (0, "dengue", False), (0, "dengue-resumen", False)])
def test_solo_reemplaza_la_lista_una_corrida_buena_que_cumple_el_contrato(nueva, tmp_path, sale, malo, llega):
    """Con un ``python`` de mentira que escribe dos documentos y sale con ``sale``, y un validador que rechaza el ``malo``. Falla
    si la corrida caída o el documento sin contrato reemplaza la lista de ayer, o si el código de salida no llega a la vigilancia."""
    c = nueva("a")
    (c.temp / "dengue/publico").mkdir(parents=True)
    (c.temp / "dengue/publico/lista.json").write_text("ayer")
    (c.repo / "python").mkdir()
    salida = tmp_path / "salida"
    r = c.paso("tablero-dengue.yml", "publicar", "Leer la sala y armar las listas", c.repo / "python", GITHUB_OUTPUT=str(salida),
               PATH=python_de_mentira(tmp_path, sale, malo))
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
    ("success", "failure", "2", ""), ("success", "failure", "1", "publicar"), ("success", "failure", "", "publicar"),
    ("success", "cancelled", "", "publicar"), ("cancelled", "skipped", "", "pruebas")])
def test_que_falla_llega_a_la_vigilancia(pruebas, publicar, rc, fallo):
    """La expresión del YAML, evaluada: con estos operadores GitHub y JavaScript hacen lo mismo. Falla si una subida que no pudo,
    una instalación rota, unas pruebas rojas o un trabajo que se pasó de su tiempo salen callados, si la caída del CDC se avisa como
    falla del robot o si cierra lo que se había avisado."""
    trabajo = yaml.safe_load((ROOT / ".github/workflows/tablero-dengue.yml").read_text(encoding="utf-8"))["jobs"]["vigilar"]
    assert trabajo["needs"] == ["pruebas", "publicar"] and trabajo["if"].startswith("always()") and trabajo["permissions"]["issues"] == "write"
    paso = trabajo["steps"][-1]
    assert "fallo: process.env.FALLO, bien: process.env.BIEN === 'true'" in paso["with"]["script"]
    needs = {"pruebas": {"result": pruebas}, "publicar": {"result": publicar, "outputs": {"rc": rc}}}

    def vale(cual: str) -> str:
        expresion = re.fullmatch(r"\$\{\{(.*)\}\}", paso["env"][cual])[1]
        return subprocess.run([_node(), "-p", f"const needs = {json.dumps(needs)}; {expresion}"], capture_output=True, text=True, check=True).stdout.strip("\n")
    assert (vale("FALLO"), vale("BIEN")) == (fallo, "true" if publicar == "success" else "false")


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
        c for f in [*archivos, *registro] for c in re.findall(r"::(den-[a-z-]+):", f.read_text(encoding="utf-8"))}


def test_cada_codigo_esta_explicado_y_la_vigilancia_no_espera_uno_que_no_existe():
    """Falla si un aviso nuevo sale sin explicación, o si la vigilancia nombra un código mal escrito y no avisa nunca."""
    codigos = _codigos_del_programa()
    filas = set(re.findall(r"^\| `(den-[a-z-]+)` \|", (ROOT / "docs/tablero/dengue.md").read_text(encoding="utf-8"), re.M))
    vigila = set(re.findall(r"'(den-[a-z-]+)'", (ROOT / ".github/scripts/dengue-vigila.cjs").read_text(encoding="utf-8")))
    assert len(codigos) >= 17 and codigos == filas
    assert vigila and vigila <= codigos
