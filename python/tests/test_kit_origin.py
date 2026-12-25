"""ACTUALIZAR instala solo un kit que sea, archivo por archivo, el de un commit de la rama principal."""

from __future__ import annotations

import io
import json
import os
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

import pytest

from tools import collector_kit as kit
from tools import kit_origin as ko

REPO = Path(__file__).resolve().parents[2]
COMMIT = "a" * 40
AHEAD = {"status": "ahead"}


def _zip(files: dict[str, bytes], commit: object = COMMIT) -> zipfile.ZipFile:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        for rel, data in {"kit.json": json.dumps({"commit": commit}).encode(), **files}.items():
            z.writestr(ko.ROOT + rel, data)
    return zipfile.ZipFile(buf)


def _tree(files: dict[str, bytes]) -> dict:
    return {"truncated": False, "tree": [{"path": p, "type": "blob", "sha": ko.blob_sha(d)} for p, d in files.items()]}


CODE = {rel: f"# {rel}\n".encode() for rel in ko.REQUIRED}


def test_the_kit_built_from_this_repository_passes(tmp_path):
    """El kit de verdad, con los finales de línea y las marcas que pone para cada sistema, contra los archivos de git."""
    target, _ = kit.build(tmp_path)
    files = {src.relative_to(REPO).as_posix(): src.read_bytes() for src in kit.kit_files().values()}
    with zipfile.ZipFile(target) as z:
        assert ko.problems(z, AHEAD, _tree(files)) == []
        assert {n[len(ko.ROOT):] for n in z.namelist()} >= ko.REQUIRED | ko.GENERATED


def test_blob_sha_is_the_one_of_git():
    assert ko.blob_sha(b"hola\n") == subprocess.run(["git", "hash-object", "--stdin"], input=b"hola\n", capture_output=True, check=True).stdout.decode().strip()


@pytest.mark.parametrize("change,why", [
    ({"python/tools/peru_collector.py": b"# otro\n"}, "peru_collector.py no es el del repositorio"),
    ({"python/enso/nuevo.py": b"x = 1\n"}, "nuevo.py no es el del repositorio"),
    ({"otras-acciones/ACTUALIZAR-Mac.command": b"rm -rf\n"}, "ACTUALIZAR-Mac.command no es el del repositorio"),
    ({"python/../../fuera.py": b""}, None), ({"../fuera.py": b""}, None)])
def test_one_changed_or_added_file_stops_the_update(change, why):
    z = _zip({**CODE, **change})
    if why is None:
        with pytest.raises(ValueError, match="rutas"):
            ko.problems(z, AHEAD, _tree(CODE))
    else:
        assert any(why in p for p in ko.problems(z, AHEAD, _tree(CODE)))


def test_a_version_out_of_main_or_an_incomplete_answer_stops_the_update():
    z, tree = _zip(CODE), _tree(CODE)
    assert ko.problems(z, AHEAD, tree) == [] and ko.problems(z, {"status": "identical"}, tree) == []
    for status in ("diverged", "behind", None):
        assert ko.problems(z, {"status": status}, tree)
    assert ko.problems(z, AHEAD, {**tree, "truncated": True}) and ko.problems(z, AHEAD, {"message": "Not Found"})
    missing = {k: v for k, v in CODE.items() if k != "python/tools/kit_origin.py"}
    assert ko.problems(_zip(missing), AHEAD, tree) == ["falta python/tools/kit_origin.py"]


@pytest.mark.parametrize("commit", [None, "main", "a" * 39, "a" * 40 + "/../x", "A" * 40])
def test_the_commit_goes_into_an_address_only_if_it_is_one(commit):
    with pytest.raises(ValueError):
        ko.kit_commit(_zip(CODE, commit))


# --- ACTUALIZAR en Mac y Linux, con un curl de mentira ---------------------------------------------------

INSTALLER = b'#!/bin/bash\necho "$@" > "$ENSO_PRUEBA/instalado"\n'


def _update(tmp_path, *, files=None, tree=None, status="ahead", down=()):
    """Corre ``instalar.sh --actualizar`` de una instalación de mentira. Devuelve (código, salida, si instaló)."""
    good = {**CODE, "collector/instalar.sh": INSTALLER}
    web = tmp_path / "web"
    web.mkdir()
    (web / "recolector-peru.zip").write_bytes(_zip({**good, **(files or {})}).fp.getvalue())
    sha = kit.hashlib.sha256((web / "recolector-peru.zip").read_bytes()).hexdigest()
    (web / "recolector-peru.zip.sha256").write_text(f"{sha}  recolector-peru.zip\n")
    (web / "compare").write_text(json.dumps({"status": status}))
    (web / "tree").write_text(json.dumps(tree or _tree(good)))
    (tmp_path / "bin").mkdir()
    curl = tmp_path / "bin" / "curl"
    curl.write_text(f"""#!{sys.executable}
import shutil, sys
out, url = sys.argv[sys.argv.index("-o") + 1], sys.argv[-1]
name = "tree" if "/git/trees/{COMMIT}" in url else "compare" if "/compare/{COMMIT}...main" in url else url.rsplit("/", 1)[1]
sys.exit(22) if name in {list(down)!r} else shutil.copy({str(web)!r} + "/" + name, out)
""")
    curl.chmod(0o755)
    dest = tmp_path / "mi recolector"
    for rel in ("collector/instalar.sh", "python/tools/kit_origin.py"):
        (dest / rel).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(REPO / rel, dest / rel)
    (dest / "kit.json").write_text("{}")
    (dest / ".instalacion-recolector").write_text("")
    env = {**os.environ, "PATH": f"{tmp_path / 'bin'}:{os.environ['PATH']}", "ENSO_PRUEBA": str(tmp_path), "HOME": str(tmp_path)}
    r = subprocess.run(["bash", str(dest / "collector/instalar.sh"), "--actualizar", "--no-interactivo", "--destino", str(dest)],
                       env=env, capture_output=True, text=True, timeout=60)
    return r.returncode, r.stdout + r.stderr, (tmp_path / "instalado").exists()


pytestmark_bash = pytest.mark.skipif(sys.platform == "win32" or not shutil.which("bash"), reason="requiere bash")


@pytestmark_bash
def test_update_installs_a_kit_of_the_repository(tmp_path):
    code, out, installed = _update(tmp_path)
    assert (code, installed) == (0, True), out


@pytestmark_bash
@pytest.mark.parametrize("case", [
    {"files": {"python/tools/peru_collector.py": b"# otro\n"}}, {"status": "diverged"}, {"down": ("tree",)}, {"down": ("compare",)}])
def test_update_installs_nothing_that_it_could_not_check(tmp_path, case):
    """El sha256 descargado coincide en todos: no alcanza."""
    code, out, installed = _update(tmp_path, **case)
    assert code != 0 and not installed, out
    assert "no se instaló nada" in out and "sigue como estaba" in out
