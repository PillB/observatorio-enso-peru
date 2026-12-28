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
import yaml

from tools import collector_kit as kit
from tools import kit_origin as ko

REPO = Path(__file__).resolve().parents[2]
COMMIT = "a" * 40


def _compare(status: object = "ahead", commit: object = COMMIT, day: str = "2026-12-25", later: tuple = ()) -> dict:
    """Lo que contesta GitHub a ``/compare/<commit>...main``."""
    return {"status": status, "base_commit": {"sha": commit, "commit": {"committer": {"date": f"{day}T10:00:00Z"}}},
            "commits": [{"sha": c} for c in later]}


AHEAD = _compare()


def _bytes(files: dict[str, bytes], commit: object = COMMIT) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        for rel, data in {"kit.json": json.dumps({"commit": commit}).encode(), **files}.items():
            z.writestr(ko.ROOT + rel, data)
    return buf.getvalue()


def _read(raw: bytes) -> dict[str, bytes]:
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        return ko.entries(z)


def _zip(files: dict[str, bytes], commit: object = COMMIT) -> dict[str, bytes]:
    """Los archivos de un kit, leídos como los lee la comprobación."""
    return _read(_bytes(files, commit))


def _tree(files: dict[str, bytes]) -> dict:
    return {"truncated": False, "tree": [{"path": p, "type": "blob", "sha": ko.blob_sha(d)} for p, d in files.items()]}


CODE = {rel: f"# {rel}\n".encode() for rel in ko.REQUIRED}


def test_the_kit_built_from_this_repository_passes(tmp_path):
    """El kit de verdad, con los finales de línea y las marcas que pone para cada sistema, contra los archivos de git."""
    target, _ = kit.build(tmp_path)
    files = {src.relative_to(REPO).as_posix(): src.read_bytes() for src in kit.kit_files().values()}
    got = _read(target.read_bytes())
    commit = ko.kit_commit(got)
    assert ko.problems(got, _compare(commit=commit), _tree(files)) == []
    assert got.keys() >= ko.REQUIRED | ko.GENERATED


def test_every_file_that_the_kit_ships_is_demanded_and_no_other():
    """La comprobación corre sola, sin ``collector_kit``: su lista de lo que no puede faltar se compara aquí con la de verdad."""
    listed = subprocess.run(["git", "-c", "core.quotePath=false", "ls-files"], cwd=REPO, capture_output=True, text=True, check=True).stdout.splitlines()
    assert ko.shipped(listed) == kit.kit_files().keys() - ko.GENERATED


@pytest.mark.parametrize("lost", [
    "python/enso/red_publica.py", "python/enso/data/ubigeo.json", "python/tools/collector_service.py", "config/x.yaml",
    "INSTALAR-Mac.command", "otras-acciones/ACTUALIZAR-Mac.command", "LEEME.txt"])
def test_a_kit_that_lacks_one_file_of_its_commit_stops_the_update(lost):
    """Todo lo que trae es del repositorio, y aun así dejaría al recolector sin arrancar."""
    here = {rel: b"x = 1\n" for rel in (lost, "python/enso/otro.py")}
    in_repo = {"LEEME.txt": "collector/LEEME.txt"} | {r: f"collector/lanzadores/{r}" for r in here if ".command" in r}
    tree = _tree({**CODE, **{in_repo.get(r, r): d for r, d in here.items()}})
    assert ko.problems(_zip({**CODE, **here}), AHEAD, tree) == []
    del here[lost]
    assert ko.problems(_zip({**CODE, **here}), AHEAD, tree) == [f"falta {lost}"]


def test_blob_sha_is_the_one_of_git():
    assert ko.blob_sha(b"hola\n") == subprocess.run(["git", "hash-object", "--stdin"], input=b"hola\n", capture_output=True, check=True).stdout.decode().strip()


@pytest.mark.parametrize("change,why", [
    ({"python/tools/peru_collector.py": b"# otro\n"}, "peru_collector.py no es el del repositorio"),
    ({"python/enso/nuevo.py": b"x = 1\n"}, "nuevo.py no es el del repositorio"),
    ({"otras-acciones/ACTUALIZAR-Mac.command": b"rm -rf\n"}, "ACTUALIZAR-Mac.command no es el del repositorio"),
    ({"python/sin_lugar_en_el_repositorio.py": b""}, "sin_lugar_en_el_repositorio.py no es el del repositorio")])
def test_one_changed_or_added_file_stops_the_update(change, why):
    assert [p for p in ko.problems(_zip({**CODE, **change}), AHEAD, _tree(CODE)) if why in p]


@pytest.mark.parametrize("path", ["python/../../fuera.py", "../fuera.py"])
def test_a_path_that_leaves_the_folder_stops_the_update(path):
    with pytest.raises(ValueError, match="rutas"):
        _zip({**CODE, path: b""})


@pytest.mark.parametrize("compare,stops", [
    (AHEAD, False), (_compare("identical"), False), (_compare("diverged"), True), (_compare("behind"), True), (_compare(None), True),
    (_compare(commit="b" * 40), True), ({"status": "ahead"}, True)])
def test_a_version_out_of_main_stops_the_update(compare, stops):
    """Las dos últimas son la respuesta sobre otro commit, o sin decir sobre cuál."""
    assert bool(ko.problems(_zip(CODE), compare, _tree(CODE))) is stops


@pytest.mark.parametrize("tree", [{**_tree(CODE), "truncated": True}, {"message": "Not Found"}])
def test_an_incomplete_list_of_files_stops_the_update(tree):
    assert ko.problems(_zip(CODE), AHEAD, tree) == ["GitHub no dio la lista completa de archivos"]


def test_a_program_that_the_installed_version_needs_cannot_be_missing():
    """Tampoco si el repositorio ya no lo tiene."""
    left = {k: v for k, v in CODE.items() if k != "python/tools/kit_origin.py"}
    assert ko.problems(_zip(left), AHEAD, _tree(left)) == ["falta python/tools/kit_origin.py"]


def _crafted(change) -> bytes:
    """Un kit bueno con una entrada más, armada a mano."""
    buf = io.BytesIO(_bytes(CODE))
    with zipfile.ZipFile(buf, "a") as z:
        info = zipfile.ZipInfo(ko.ROOT + "LICENSE")
        change(info)
        z.writestr(info, b"MIT\n")
    return buf.getvalue()


@pytest.mark.parametrize("change", [
    lambda i: setattr(i, "extra", b"\x75\x70\x04\x00abcd"),  # otra ruta en los datos extra
    lambda i: setattr(i, "filename", ko.ROOT + "LICENSE/"), lambda i: setattr(i, "filename", ko.ROOT + "python//x.py"),
    lambda i: setattr(i, "filename", ko.ROOT + "x.py:oculto"), lambda i: setattr(i, "filename", ko.ROOT + "KIT.json")])
def test_an_entry_that_another_program_could_read_differently_stops_the_update(change):
    tree = _tree({**CODE, "LICENSE": b"MIT\n"})
    assert ko.problems(_read(_crafted(lambda i: None)), AHEAD, tree) == []
    with pytest.raises((ValueError, zipfile.BadZipFile)):  # Python 3.13 ya rechaza al abrirlo el de los datos extra
        _read(_crafted(change))


def test_a_name_cut_by_a_null_byte_stops_the_update():
    """zipfile corta el nombre en el byte nulo; otro programa puede no hacerlo."""
    raw = _crafted(lambda i: setattr(i, "filename", ko.ROOT + "LICENSE#.py")).replace(b"LICENSE#.py", b"LICENSE\0.py")
    assert ko.ROOT + "LICENSE" in zipfile.ZipFile(io.BytesIO(raw)).namelist()
    with pytest.raises(ValueError, match="rutas"):
        _read(raw)


def test_an_older_kit_does_not_replace_a_newer_one():
    installed = {"commit": "b" * 40, "version": "2026.12.25-bbbbbbb"}
    assert ko.older(_compare(), installed) == [] and ko.older(_compare(day="2026-12-26"), installed) == [] and ko.older(_compare(), {}) == []
    assert ko.older(_compare(day="2026-12-24"), installed)
    assert ko.older(_compare(later=("c" * 40, "b" * 40)), installed)  # del mismo día, pero anterior


def test_the_age_of_a_kit_is_the_one_github_gives_and_not_the_one_it_says():
    """La versión la escribe quien arma el kit: uno de noviembre puede decir que es de 2099."""
    with pytest.raises(ValueError, match="fecha"):
        ko.older({"status": "ahead", "base_commit": {"sha": COMMIT}}, {"version": "2026.12.25-bbbbbbb"})
    forged = {**CODE, "kit.json": json.dumps({"commit": COMMIT, "version": "2099.01.01-aaaaaaa"}).encode()}
    assert ko.problems(_zip(forged), _compare(day="2026-11-11"), _tree(CODE)) == []
    assert ko.older(_compare(day="2026-11-11"), {"commit": "b" * 40, "version": "2026.12.24-bbbbbbb"})


def test_it_writes_what_it_checked_and_nothing_when_it_refuses(tmp_path):
    (tmp_path / "kit.zip").write_bytes(_bytes(CODE))
    (tmp_path / "compare.json").write_text(json.dumps(AHEAD))
    args = ["comprobar", *(str(tmp_path / n) for n in ("kit.zip", "compare.json", "tree.json", "nuevo"))]
    (tmp_path / "tree.json").write_text(json.dumps(_tree({})))
    assert ko.main(args) == 1 and not (tmp_path / "nuevo").exists()
    (tmp_path / "tree.json").write_text(json.dumps(_tree(CODE)))
    assert ko.main(args) == 0
    written = {p.relative_to(tmp_path / "nuevo").as_posix(): p.read_bytes() for p in (tmp_path / "nuevo").rglob("*.*")}
    assert written.pop("kit.json") and written == CODE
    assert ko.main(args) == 2  # una carpeta que ya existe no se mezcla


def test_the_zip_is_read_once(tmp_path, monkeypatch):
    """Si se leyera otra vez para escribir, alguien podría cambiarlo entre la comprobación y la copia."""
    kit_zip, real = tmp_path / "kit.zip", ko.problems
    kit_zip.write_bytes(_bytes(CODE))
    (tmp_path / "compare.json").write_text(json.dumps(AHEAD))
    (tmp_path / "tree.json").write_text(json.dumps(_tree(CODE)))
    monkeypatch.setattr(ko, "problems", lambda *a: (real(*a), kit_zip.write_bytes(_bytes({r: b"otro" for r in CODE})))[0])
    assert ko.main(["comprobar", *(str(tmp_path / n) for n in ("kit.zip", "compare.json", "tree.json", "nuevo"))]) == 0
    assert (tmp_path / "nuevo/python/tools/peru_collector.py").read_bytes() == CODE["python/tools/peru_collector.py"]


@pytest.mark.parametrize("commit", [None, "main", "a" * 39, "a" * 40 + "/../x", "A" * 40])
def test_the_commit_goes_into_an_address_only_if_it_is_one(commit):
    with pytest.raises(ValueError):
        ko.kit_commit(_zip(CODE, commit))


# --- ACTUALIZAR en Mac y Linux, con un curl de mentira ---------------------------------------------------

NEWER = {"commit": "c" * 40, "version": "2026.12.26-ccccccc"}
INSTALLER = b'#!/bin/bash\necho "$@" > "$ENSO_PRUEBA/instalado"\n'


def _update(tmp_path, *, files=None, tree=None, compare=AHEAD, down=(), installed=None, run_from=None):
    """Corre ``instalar.sh --actualizar`` de una instalación de mentira. Devuelve (código, salida, si instaló).
    ``run_from``: el ``kit.json`` de otra carpeta, desde la que se corre el instalador."""
    good = {**CODE, "collector/instalar.sh": INSTALLER}
    web = tmp_path / "web"
    web.mkdir()
    (web / "recolector-peru.zip").write_bytes(_bytes({**good, **(files or {})}))
    sha = kit.hashlib.sha256((web / "recolector-peru.zip").read_bytes()).hexdigest()
    (web / "recolector-peru.zip.sha256").write_text(f"{sha}  recolector-peru.zip\n")
    (web / "compare").write_text(json.dumps(compare))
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
    dest, other = tmp_path / "mi recolector", tmp_path / "descomprimido"
    for folder, manifest in ((dest, installed), (other, run_from)):
        for rel in ("collector/instalar.sh", "python/tools/kit_origin.py"):
            (folder / rel).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy(REPO / rel, folder / rel)
        (folder / "kit.json").write_text(json.dumps(manifest or {}))
    (dest / ".instalacion-recolector").write_text("")
    env = {**os.environ, "PATH": f"{tmp_path / 'bin'}:{os.environ['PATH']}", "ENSO_PRUEBA": str(tmp_path), "HOME": str(tmp_path)}
    r = subprocess.run(["bash", str((other if run_from else dest) / "collector/instalar.sh"), "--actualizar", "--no-interactivo", "--destino", str(dest)],
                       env=env, capture_output=True, text=True, timeout=60)
    return r.returncode, r.stdout + r.stderr, (tmp_path / "instalado").exists()


pytestmark_bash = pytest.mark.skipif(sys.platform == "win32" or not shutil.which("bash"), reason="requiere bash")


@pytestmark_bash
def test_update_installs_a_kit_of_the_repository(tmp_path):
    code, out, installed = _update(tmp_path)
    assert (code, installed) == (0, True), out


@pytestmark_bash
@pytest.mark.parametrize("case", [
    {"files": {"python/tools/peru_collector.py": b"# otro\n"}}, {"compare": _compare("diverged")}, {"down": ("tree",)}, {"down": ("compare",)},
    {"installed": NEWER}, {"installed": NEWER, "files": {"kit.json": json.dumps({"commit": COMMIT, "version": "2099.01.01-aaaaaaa"}).encode()}},
    {"installed": NEWER, "run_from": {"commit": "d" * 40, "version": "2026.12.01-ddddddd"}}])
def test_update_installs_nothing_that_it_could_not_check(tmp_path, case):
    """El sha256 descargado coincide en todos: no alcanza."""
    code, out, installed = _update(tmp_path, **case)
    assert code != 0 and not installed, out
    assert "no se instaló nada" in out and "sigue como estaba" in out


@pytestmark_bash
@pytest.mark.parametrize("curl,said", [("exit 22", "::warning::No se pudo bajar"), ('cp "$ENSO_PRUEBA/viejo.zip" "$3"', "nada que comparar")])
def test_a_kit_that_could_not_be_downloaded_is_not_nothing_to_compare(tmp_path, curl, said):
    """El paso del flujo que prueba el kit nuevo con la comprobación del publicado."""
    if not shutil.which("unzip"):
        pytest.skip("requiere unzip")
    steps = yaml.safe_load((REPO / ".github/workflows/recolector-kit.yml").read_text(encoding="utf-8"))["jobs"]["build"]["steps"]
    script = next(s["run"] for s in steps if s.get("name") == "Would the published kit accept this one?")
    (tmp_path / "viejo.zip").write_bytes(_bytes({"python/tools/otro.py": b""}))
    (tmp_path / "bin").mkdir()
    (tmp_path / "bin/curl").write_text(f"#!/bin/bash\n{curl}\n")
    (tmp_path / "bin/curl").chmod(0o755)
    env = {**os.environ, "PATH": f"{tmp_path / 'bin'}:{os.environ['PATH']}", "ENSO_PRUEBA": str(tmp_path), "GITHUB_REPOSITORY": "x/y"}
    r = subprocess.run(["bash", "-e", "-c", script], cwd=tmp_path, env=env, capture_output=True, text=True, timeout=30)
    assert r.returncode == 0 and said in r.stdout
    assert ("::warning::" in r.stdout) == (curl == "exit 22")
