"""ACTUALIZAR instala solo un kit que sea, archivo por archivo, el de un commit de la rama principal."""

from __future__ import annotations

import io
import json
import os
import re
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


DATE = "2026-12-25T10:00:00Z"


def _compare(status: object = "ahead", commit: object = COMMIT, date: str = DATE) -> dict:
    """Lo que contesta GitHub a ``/compare/<commit>...main``."""
    return {"status": status, "base_commit": {"sha": commit, "commit": {"committer": {"date": date}}}}


AHEAD = _compare()


def _manifest(commit: object = COMMIT, date: str = DATE, **other) -> dict:
    """El ``kit.json`` que arma ``collector_kit.build``."""
    return {"commit": commit, "version": f"{date[:10].replace('-', '.')}-{str(commit)[:7]}", "commit_date": date, **other}


def _bytes(files: dict[str, bytes], commit: object = COMMIT) -> bytes:
    buf = io.BytesIO()
    made = {"kit.json": json.dumps(_manifest(commit)).encode(), "registry/sources.json": b"{}"}
    with zipfile.ZipFile(buf, "w") as z:
        for rel, data in {**made, **files}.items():
            z.writestr(ko.ROOT + rel, IN_KIT[rel] if data == CODE.get(rel) else data)
    return buf.getvalue()


def _read(raw: bytes) -> dict[str, bytes]:
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        return ko.entries(z)


def _zip(files: dict[str, bytes], commit: object = COMMIT) -> dict[str, bytes]:
    """Los archivos de un kit, leídos como los lee la comprobación."""
    return _read(_bytes(files, commit))


def _tree(files: dict[str, bytes]) -> dict:
    return {"truncated": False, "tree": [{"path": p, "type": "blob", "sha": ko.blob_sha(d)} for p, d in files.items()]}


#: Los programas que no pueden faltar, como están en git y como van en el kit.
CODE = {rel: f"# {rel}\n".encode() for rel in ko.REQUIRED}
IN_KIT = {**CODE, "collector/instalar.ps1": ko.BOM + b"# collector/instalar.ps1\r\n", "python/requirements.txt": ko.BOM + b"# python/requirements.txt\n"}


def test_the_kit_built_from_this_repository_passes(tmp_path):
    """El kit de verdad, con los finales de línea y las marcas que pone para cada sistema, contra los archivos de git."""
    target, _ = kit.build(tmp_path)
    files = {src.relative_to(REPO).as_posix(): src.read_bytes() for src in kit.kit_files().values()}
    got = _read(target.read_bytes())
    commit = ko.kit_commit(got)
    assert ko.problems(got, _compare(commit=commit), _tree(files)) == []
    when = subprocess.run(["git", "log", "-1", "--date=format-local:%Y-%m-%dT%H:%M:%SZ", "--format=%cd"], cwd=REPO,
                          env={**os.environ, "TZ": "UTC"}, capture_output=True, text=True, check=True).stdout.strip()
    said = ko.manifest_of(got)
    assert ko.misdated({**said, "version": said["version"].removesuffix("-modificado")}, when) == []


def test_every_file_that_the_kit_ships_is_demanded_and_no_other():
    """La comprobación corre sola, sin ``collector_kit``: su lista de lo que no puede faltar se compara aquí con la de verdad."""
    listed = subprocess.run(["git", "-c", "core.quotePath=false", "ls-files"], cwd=REPO, capture_output=True, text=True, check=True).stdout.splitlines()
    assert ko.shipped(listed) == kit.kit_files().keys() - ko.GENERATED


@pytest.mark.parametrize("lost", [
    "python/enso/red_publica.py", "python/enso/data/ubigeo.json", "python/tools/collector_service.py", "config/x.yaml",
    "INSTALAR-Mac.command", "otras-acciones/ACTUALIZAR-Mac.command", "LEEME.txt"])
def test_a_kit_that_lacks_one_file_of_its_commit_stops_the_update(lost):
    """Todo lo que trae es del repositorio, y aun así dejaría al recolector sin arrancar."""
    here = {rel: (ko.BOM if rel.endswith(".txt") else b"") + b"x = 1\n" for rel in (lost, "python/enso/otro.py")}
    in_repo = {"LEEME.txt": "collector/LEEME.txt"} | {r: f"collector/lanzadores/{r}" for r in here if ".command" in r}
    tree = _tree({**CODE, **{in_repo.get(r, r): b"x = 1\n" for r in here}})
    assert ko.problems(_zip({**CODE, **here}), AHEAD, tree) == []
    del here[lost]
    assert ko.problems(_zip({**CODE, **here}), AHEAD, tree) == [f"falta {lost}"]


@pytest.mark.parametrize("rel", ["kit.json", "registry/sources.json"])
def test_the_files_that_are_made_when_publishing_cannot_be_missing_either(rel):
    files = {k: v for k, v in _zip(CODE).items() if k != rel}
    if rel == "kit.json":
        with pytest.raises(KeyError):  # el instalador lo cuenta como que no se pudo comprobar
            ko.problems(files, AHEAD, _tree(CODE))
    else:
        assert ko.problems(files, AHEAD, _tree(CODE)) == [f"falta {rel}"]


@pytest.mark.parametrize("rel,in_git,good", [
    ("collector/instalar.sh", b"a\nb\n", b"a\nb\n"), ("python/tools/x.py", b"a\r\nb\n", b"a\nb\n"),
    ("VERIFICAR-Mac.command", b"a\nb\n", b"a\nb\n"), ("INSTALAR-Windows.cmd", b"a\nb\n", b"a\r\nb\r\n"),
    ("collector/instalar.ps1", b"a\nb\n", ko.BOM + b"a\r\nb\r\n"), ("LEEME.txt", b"a\nb\n", ko.BOM + b"a\nb\n"),
    ("collector/instalar.ps1", ko.BOM + b"a\nb\n", ko.BOM + b"a\r\nb\r\n"),  # git ya lo guarda con la marca
    ("python/enso/data/x.csv", b"a\r\nb\n", b"a\r\nb\n")])
def test_only_the_line_endings_of_each_system_are_accepted(rel, in_git, good):
    """Un retorno de carro de más en ``instalar.sh`` corta la dirección del kit siguiente, o el programa no arranca."""
    if rel != "python/tools/x.py":  # git no guarda así un .py: si lo guardara, el kit lo arregla y no coincide
        assert ko.shipped_form(in_git, rel) == good and ko.same_content(good, rel, ko.blob_sha(in_git))
    one_more = good.replace(b"a", b"a\r", 1) if rel.endswith((".cmd", ".ps1")) else good.replace(b"a\n", b"a\r\n", 1)
    for other in {one_more, good.replace(b"\r\n", b"\n"), good.removeprefix(ko.BOM), ko.BOM + good, ko.BOM * 2 + good} - {good}:
        assert not ko.same_content(other, rel, ko.blob_sha(in_git))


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
    lambda i: setattr(i, "extra", b"UT\x05\x00\x01\x00\x00\x00\x00"),  # unos datos extra que Python sí acepta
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
    """También si salió el mismo día."""
    installed = _manifest("b" * 40)
    assert ko.older(DATE, installed) == [] and ko.older("2026-12-25T10:00:01Z", installed) == []
    assert ko.older("2026-12-25T09:59:59Z", installed) and ko.older("2025-12-31T23:00:00Z", installed)


@pytest.mark.parametrize("installed", [{}, {"commit_date": "x"}, {"version": "2099.01.01-aaaaaaa"}])
def test_an_installation_without_a_date_is_updated_and_says_so(installed, capsys):
    assert ko.older(DATE, installed) == [] and "no dice de qué fecha es" in capsys.readouterr().err


@pytest.mark.parametrize("lie", [{"version": "2099.01.01-aaaaaaa"}, {"version": "2026.12.25-bbbbbbb"}, {"version": "x"}, {"version": None},
                                 {"commit_date": "2099-01-01T00:00:00Z"}, {"commit_date": "2026-12-25T10:00:01Z"}, {"commit_date": None}])
def test_the_date_that_a_kit_says_is_the_one_github_gives(lie):
    """Queda escrita en la instalación. Con una de 2099 en un kit que trae programas buenos, ACTUALIZAR rechazaría para siempre los
    siguientes; con una sin sentido, aceptaría uno viejo."""
    assert ko.misdated(_manifest(), DATE) == [] and ko.misdated({**_manifest(), **lie}, DATE)


@pytest.mark.parametrize("url,good", [
    (None, True), ("", True), ("https://enso-peru.pages.dev/", True), ("https://ñ.pe", False), ("https://x.pe/\r\nX: 1", False),
    ("http://x.pe", False), ("https://x .pe", False), (["https://x.pe"], False), ("https://" + "x" * 201, False)])
def test_the_address_of_the_site_that_a_kit_brings_can_go_in_a_header(url, good):
    """El recolector la manda en cada pedido: con una «ñ» no puede crear el cliente y no recolecta nada."""
    assert (ko.no_contact(_manifest(contact_url=url)) == []) is good


@pytest.mark.parametrize("compare", [{"status": "ahead", "base_commit": {"sha": COMMIT}}, _compare(date="ayer"), {},
                                     _compare(date="2026-12-25T10:00:00.5Z"), _compare(date=""),
                                     _compare(date="2099-01-01T00:00:00Z")])
def test_without_the_date_of_github_nothing_is_installed(compare):
    with pytest.raises(ValueError, match="fecha"):
        ko.commit_date(compare)


def test_a_computer_whose_clock_is_behind_is_told():
    with pytest.raises(ValueError, match="el reloj de este equipo está atrasado"):
        ko.commit_date(_compare(date="2099-01-01T00:00:00Z"))


def test_it_writes_what_it_checked_and_nothing_when_it_refuses(tmp_path):
    (tmp_path / "kit.zip").write_bytes(_bytes(CODE))
    (tmp_path / "compare.json").write_text(json.dumps(AHEAD))
    args = ["comprobar", *(str(tmp_path / n) for n in ("kit.zip", "compare.json", "tree.json", "nuevo"))]
    (tmp_path / "tree.json").write_text(json.dumps(_tree({})))
    assert ko.main(args) == 1 and not (tmp_path / "nuevo").exists()
    (tmp_path / "tree.json").write_text(json.dumps(_tree(CODE)))
    assert ko.main(args) == 0
    written = {p.relative_to(tmp_path / "nuevo").as_posix(): p.read_bytes() for p in (tmp_path / "nuevo").rglob("*.*")}
    assert written.pop("kit.json") and written.pop("registry/sources.json") and written == IN_KIT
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

KO = "python/tools/kit_origin.py"
NEWER = _manifest("c" * 40, "2026-12-25T10:30:00Z")
#: La comprobación de un kit posterior, que exige un programa que la instalada no conoce.
DEMANDS = (REPO / KO).read_bytes().replace(b'REQUIRED = {', b'REQUIRED = {"python/tools/collector_nuevo.py", ', 1)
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
    {"installed": NEWER}, {"files": {"kit.json": json.dumps(_manifest(version="2099.01.01-aaaaaaa")).encode()}},
    {"files": {"collector/instalar.sh": INSTALLER.replace(b"\n", b"\r\n")}},
    {"installed": NEWER, "run_from": _manifest("d" * 40, "2026-12-01T10:00:00Z")},
    {"files": {"kit.json": json.dumps(_manifest(contact_url="https://ñ.pe")).encode()}},
    {"files": {KO: DEMANDS}, "tree": _tree({**CODE, "collector/instalar.sh": INSTALLER, KO: DEMANDS})}])
def test_update_installs_nothing_that_it_could_not_check(tmp_path, case):
    """El sha256 descargado coincide en todos: no alcanza."""
    code, out, installed = _update(tmp_path, **case)
    assert code != 0 and not installed, out
    assert "no se instaló nada" in out and "sigue como estaba" in out


@pytestmark_bash
def test_the_token_is_not_in_the_list_of_processes(tmp_path):
    """Con el repositorio privado, el token va por la entrada de curl: sus argumentos los ve cualquier programa del equipo."""
    script = (REPO / "collector/instalar.sh").read_text(encoding="utf-8")
    calls = [line for line in script.splitlines() if "curl" in line and "token" in line and not line.lstrip().startswith("#")]
    assert len(calls) == 3 and all('auth_header "$token" | curl -fsSL -H @-' in line for line in calls)
    assert script.count("Authorization") == 1 and "auth_header() { printf " in script  # printf es de bash: no abre un proceso


#: Lo que git tiene en el commit del kit publicado: la comprobación de verdad, que además dice que corrió.
RUNS = {KO: (REPO / KO).read_bytes().replace(b"import sys\n", b"import sys\nprint('CORRE')\n", 1)}


def _published_step(tmp_path, published, compare: dict, rules: bytes, new: dict | None = None, before: str = "sin-comprobacion") -> subprocess.CompletedProcess:
    """El paso del flujo que prueba el kit nuevo con la comprobación del publicado, con un curl y un gh de mentira. ``rules``: la
    comprobación de este commit; ``new``: lo que el kit nuevo trae de más; ``before``: el commit de main anterior a este."""
    steps = yaml.safe_load((REPO / ".github/workflows/recolector-kit.yml").read_text(encoding="utf-8"))["jobs"]["build"]["steps"]
    script = next(s["run"] for s in steps if s.get("name") == "Would the published kit accept this one?")
    web, commands, good = tmp_path / "web/bueno", tmp_path / "bin", {**CODE, **RUNS}
    web.mkdir(parents=True), commands.mkdir(), (tmp_path / "python/tools").mkdir(parents=True)
    (tmp_path / KO).write_bytes(rules)
    for name, data in {"kit.zip": _bytes(published or {}), "recolector-peru.zip": _bytes({**good, **(new or {})}), "compare.json": json.dumps(AHEAD).encode(),
                       "tree.json": json.dumps(_tree(good)).encode(), "said.json": json.dumps(compare).encode(), "git.py": RUNS[KO]}.items():
        (web / name).write_bytes(data)
    says = {"curl": f'cp "{web}/kit.zip" "$3"' if published else "exit 22", "python": f'exec "{sys.executable}" "$@"',
            "gh": f'case "${{@: -1}}" in "repos/x/y/compare/{COMMIT}...main") cat "{web}/said.json";; '
                  f'"repos/x/y/git/trees/{COMMIT}?recursive=1") cat "{web}/tree.json";; '
                  f'"repos/x/y/contents/{KO}?ref={COMMIT}"|"repos/x/y/contents/{KO}?ref=con-comprobacion"|"repos/x/y/contents/{KO}?ref=main") '
                  f'cat "{web}/git.py";; *"?ref="|*"?ref=sin-comprobacion") echo "gh: Not Found (HTTP 404)" >&2; exit 1;; '
                  '*) echo "gh: HTTP 502" >&2; exit 1;; esac'}
    for name, what in says.items():
        (commands / name).write_text(f"#!/bin/bash\n{what}\n")
        (commands / name).chmod(0o755)
    env = {**os.environ, "PATH": f"{commands}:{os.environ['PATH']}", "GITHUB_REPOSITORY": "x/y", "GITHUB_OUTPUT": str(tmp_path / "output"), "BEFORE": before}
    (tmp_path / "output").write_text("")
    return subprocess.run(["bash", "-e", "-c", script], cwd=tmp_path, env=env, capture_output=True, text=True, timeout=30)


def _notices(r: subprocess.CompletedProcess) -> list[str]:
    """Los avisos que la corrida deja en GitHub, hasta la primera coma o el primer signo de dos puntos."""
    return [re.split(r"[:,] ", line)[0] for line in r.stdout.splitlines() if line.startswith("::")]


OLD = "::warning::El kit publicado no trae la comprobación"
BAD = "::error::No se pudo comprobar que el kit publicado sea el de un commit de main. Si GitHub respondió"


@pytestmark_bash
@pytest.mark.skipif(not shutil.which("unzip") or not shutil.which("jq"), reason="requiere unzip y jq")
@pytest.mark.parametrize("published,compare,said,runs", [
    (None, AHEAD, ["::warning::No se pudo bajar el kit publicado"], False), ({"python/tools/otro.py": b""}, AHEAD, [OLD], False),
    ({**CODE, **RUNS}, AHEAD, [], True), ({**CODE, **RUNS, "python/enso/de_mas.py": b""}, AHEAD, [BAD], True),
    ({**CODE, KO: b"print('OTRO')\n"}, AHEAD, [BAD], True), ({**CODE, **RUNS}, _compare("diverged"), [BAD], False),
    ({**CODE, **RUNS}, _compare(commit="b" * 40), [BAD], False)])
def test_the_published_kit_is_checked_and_its_program_never_runs(tmp_path, published, compare, said, runs):
    """Quien cambiara el .zip publicado correría su programa en la CI: corre el que git tiene en ese commit, y solo si está en main.
    Las reglas de este commit pueden pedir más, y no por eso el publicado es falso. La corrida sigue: publica el bueno encima."""
    r = _published_step(tmp_path, published, compare, DEMANDS)
    assert (r.returncode, _notices(r)) == (0, said), r.stdout + r.stderr
    assert ("CORRE" in r.stdout, "OTRO" in r.stdout) == (runs, False)
    assert (tmp_path / "output").read_text() == ("alterado=si\n" if said == [BAD] else "")


@pytestmark_bash
@pytest.mark.skipif(not shutil.which("unzip") or not shutil.which("jq"), reason="requiere unzip y jq")
@pytest.mark.parametrize("before,said", [("sin-comprobacion", [OLD]), ("con-comprobacion", [BAD]), ("sin-respuesta", [BAD]), ("", [BAD])])
def test_taking_the_check_out_of_the_kit_does_not_avoid_the_alarm(tmp_path, before, said):
    """Un kit sin la comprobación es de antes de que existiera solo mientras main no la tenga, y eso lo dice un «no existe» de
    GitHub: otra falla no. En una corrida a mano no hay commit anterior y se pregunta por main."""
    r = _published_step(tmp_path, {"python/tools/otro.py": b""}, AHEAD, DEMANDS, before=before)
    assert (r.returncode, _notices(r)) == (0, said), r.stdout + r.stderr
    assert (tmp_path / "output").read_text() == ("alterado=si\n" if said == [BAD] else "")


def _kit_run() -> tuple[dict, dict, dict]:
    """Los trabajos del flujo, el paso que comprueba el kit publicado y el que sigue."""
    jobs = yaml.safe_load((REPO / ".github/workflows/recolector-kit.yml").read_text(encoding="utf-8"))["jobs"]
    build = jobs["build"]["steps"]
    at = [s.get("name") for s in build].index("Would the published kit accept this one?")
    return jobs, build[at], build[at + 1]


def test_a_published_kit_that_did_not_pass_is_kept():
    """El kit bueno se publica encima del alterado: sin la copia se perdería la prueba. Si no se puede guardar, se publica igual."""
    _, check, keep = _kit_run()
    assert keep["if"] == f"steps.{check['id']}.outputs.alterado == 'si'" and keep["uses"].startswith("actions/upload-artifact@")
    assert keep["with"]["path"] == "publicado/kit.zip" and keep["continue-on-error"] is True
    # En un PR, «before» es el commit anterior de la rama, que puede ser la que agrega la comprobación.
    assert check["env"]["BEFORE"] == "${{ github.event.pull_request.base.sha || github.event.before }}"


def test_someone_hears_of_a_published_kit_that_did_not_pass():
    """La corrida termina en rojo, y solo después de publicar el bueno."""
    jobs, check, _ = _kit_run()
    *_, publish, last = jobs["release"]["steps"]
    assert jobs["build"]["outputs"] == {"alterado": f"${{{{ steps.{check['id']}.outputs.alterado }}}}"}
    assert last["if"] == "needs.build.outputs.alterado == 'si'" and last["run"].rstrip().endswith("exit 1")
    assert "gh release upload" in publish["run"]


@pytestmark_bash
@pytest.mark.skipif(not shutil.which("unzip") or not shutil.which("jq"), reason="requiere unzip y jq")
def test_the_run_says_when_the_published_kit_would_not_accept_the_new_one(tmp_path):
    r = _published_step(tmp_path, {**CODE, **RUNS}, AHEAD, DEMANDS, new={"registry/armado_al_publicar.json": b"{}"})
    assert (r.returncode, _notices(r)) == (0, ["::warning::El kit publicado no aceptaría este"]), r.stdout + r.stderr
