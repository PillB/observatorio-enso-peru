"""¿El kit descargado es el del repositorio? Lo comprueba la instalación que ya está en el equipo, antes de instalar el nuevo.

El sha256 que acompaña al .zip se descarga del mismo lugar que el .zip: solo dice que llegó entero. Aquí cada archivo se compara
con el que tiene git en la rama principal: el kit nombra su commit (``kit.json``), ese commit tiene que estar en ``main`` y el
contenido de cada archivo tiene que ser el de ese commit. Tampoco puede faltar ninguno de los que van en el kit, ni ser más
viejo que el instalado. ``registry/sources.json`` y ``kit.json`` se arman al publicar: son datos y no se comparan, salvo la
versión y la fecha de ``kit.json``, que tienen que ser las que GitHub da de ese commit.

  python kit_origin.py commit recolector-peru.zip                      → escribe el commit
  python kit_origin.py comprobar recolector-peru.zip compare.json tree.json [carpeta nueva [carpeta instalada]]

Los dos JSON los baja el instalador (``/compare/<commit>...main`` y ``/git/trees/<commit>?recursive=1`` de la API de GitHub) con la
herramienta de su sistema. Con ``carpeta nueva``, escribe ahí los archivos que comprobó: otro programa podría leer del mismo .zip
algo distinto. Lo ya escrito pasa después la comprobación que trae él mismo: la instalada no conoce un programa que se agregó al
kit después de ella, y no diría que falta. Solo usa la biblioteca estándar: corre también sin el entorno.
"""

from __future__ import annotations

import hashlib
import json
import re
import subprocess
import sys
import zipfile
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = "recolector-peru/"
BOM = b"\xef\xbb\xbf"
CRLF, WITH_BOM = {".cmd", ".ps1"}, {".ps1", ".txt"}
LF = {".sh", ".command", ".py", ".md", ".txt", ".yaml", ".yml", ".service", ".timer", ""}
#: Lo que arma ``collector_kit.build`` y no está así en el repositorio: datos, no programas.
GENERATED = {"kit.json", "registry/sources.json"}
REQUIRED = {"collector/instalar.sh", "collector/instalar.ps1", "python/requirements.txt", "python/tools/peru_collector.py",
            "python/tools/kit_origin.py"}
DATE = re.compile(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ")
#: La dirección del sitio va en una cabecera de cada pedido: con una letra que no es ASCII, el recolector no pide nada.
CONTACT = re.compile(r"https://[!-~]{1,200}")
#: Los archivos del repositorio que van al kit, como los elige ``collector_kit.kit_files`` (``test_kit_origin.py`` las compara).
SHIPPED = re.compile(r"python/enso/.+|python/requirements\.txt|config/.+\.yaml|config/glp-noche\.json|docs/servidor-peru\.md|LICENSE"
                     r"|collector/lanzadores/.+|collector/(?!\.gitignore$|\.env$)[^/]+"
                     r"|python/tools/(?:__init__|peru_collector|probe_sources|kit_origin|senamhi_clave"
                     r"|collector_(?:service|schedule|check|noche)|combustibles_(?:noche|precios))\.py")


def blob_sha(data: bytes) -> str:
    """El nombre que git le da a un contenido."""
    return hashlib.sha1(b"blob %d\0" % len(data) + data).hexdigest()  # noqa: S324 — es el de git


def repo_paths(rel: str) -> list[str]:
    """Dónde está en el repositorio un archivo del kit (``collector_kit.kit_files``)."""
    if rel == "LEEME.txt":
        return ["collector/LEEME.txt"]
    top = rel.split("/", 1)[0]
    if top in ("python", "config", "collector", "docs") or rel == "LICENSE":
        return [rel]
    return [f"collector/lanzadores/{rel}"]


def shipped(paths) -> set[str]:
    """De los archivos del repositorio, dónde quedan en el kit los que van en él."""
    here = (p.removeprefix("collector/lanzadores/") for p in paths if SHIPPED.fullmatch(p))
    return {"LEEME.txt" if p == "collector/LEEME.txt" else p for p in here}


def shipped_form(data: bytes, rel: str) -> bytes:
    """Un archivo del repositorio como va en el kit: los finales de línea de su sistema y, donde hace falta para los acentos
    (PowerShell 5.1 y el Bloc de notas antiguo), la marca inicial."""
    suffix = Path(rel).suffix.lower()
    if suffix in CRLF | LF:
        data = data.replace(b"\r\n", b"\n")
    if suffix in CRLF:
        data = data.replace(b"\n", b"\r\n")
    return BOM + data if suffix in WITH_BOM and not data.startswith(BOM) else data


def same_content(data: bytes, rel: str, sha: str) -> bool:
    """¿Es el archivo de git en la forma en que va en el kit? Con otros finales de línea, un programa no arranca."""
    bare = data.removeprefix(BOM)
    unix = [d.replace(b"\r\n", b"\n") for d in (data, bare)]
    in_git = [data, bare, *unix, *(u.replace(b"\n", b"\r\n") for u in unix)]
    return any(blob_sha(d) == sha and shipped_form(d, rel) == data for d in in_git)


def manifest_of(files: dict[str, bytes]) -> dict:
    return json.loads(files["kit.json"])


def kit_commit(files: dict[str, bytes]) -> str:
    commit = str(manifest_of(files).get("commit") or "")
    if not re.fullmatch(r"[0-9a-f]{40}", commit):
        raise ValueError("el kit no dice de qué commit salió")
    return commit


def _odd(info: zipfile.ZipInfo) -> bool:
    """Una entrada como no las escribe ``collector_kit``. El nombre original y los datos extra pueden decirle otra ruta a
    otro programa que abra el mismo .zip."""
    name = info.filename
    return (info.orig_filename != name or bool(info.extra) or not name.startswith(ROOT) or name.endswith("/")
            or any(c in name for c in "\\:") or bool({"", ".", ".."} & set(name.split("/"))))


def entries(z: zipfile.ZipFile) -> dict[str, bytes]:
    """Los archivos del kit. Se leen una sola vez: lo que se comprueba es lo mismo que después se escribe."""
    infos = z.infolist()
    odd = [i.filename for i in infos if _odd(i)]
    if odd or len({i.filename.lower() for i in infos}) != len(infos):
        raise ValueError(f"el kit trae rutas que no corresponden: {odd[:3] or 'repetidas'}")
    return {i.filename[len(ROOT):]: z.read(i) for i in infos}


def _of_the_repo(rel: str, data: bytes, known: dict[str, str]) -> bool:
    return any(p in known and same_content(data, rel, known[p]) for p in repo_paths(rel))


def _in_main(commit: str, compare: dict) -> bool:
    """¿La respuesta es sobre ese commit, y está en la rama principal?"""
    return compare.get("status") in ("ahead", "identical") and (compare.get("base_commit") or {}).get("sha") == commit


def problems(files: dict[str, bytes], compare: dict, tree: dict) -> list[str]:
    """Por qué no se puede instalar; vacío si todo es del repositorio y no falta nada."""
    if not _in_main(kit_commit(files), compare):
        return ["su versión no está en la rama principal del repositorio"]
    if tree.get("truncated") or not isinstance(tree.get("tree"), list):
        return ["GitHub no dio la lista completa de archivos"]
    known = {e.get("path"): e.get("sha") for e in tree["tree"] if e.get("type") == "blob"}
    lost = (REQUIRED | GENERATED | shipped(known)) - files.keys()
    strange = sorted(rel for rel in files.keys() - GENERATED if not _of_the_repo(rel, files[rel], known))
    return [f"falta {rel}" for rel in sorted(lost)] + [f"{rel} no es el del repositorio" for rel in strange]


def commit_date(compare: dict) -> str:
    """La fecha del commit del kit nuevo, que da GitHub: «2026-12-25T10:00:00Z». La escribe el equipo de quien hizo el commit: con
    una por venir, los kits siguientes parecerían más viejos."""
    commit = (compare.get("base_commit") or {}).get("commit") or {}
    date = str((commit.get("committer") or {}).get("date"))
    if not DATE.fullmatch(date):
        raise ValueError("GitHub no dio la fecha de su versión")
    if date > (datetime.now(timezone.utc) + timedelta(days=1)).strftime("%Y-%m-%dT%H:%M:%SZ"):
        raise ValueError(f"su versión es de una fecha que no ha llegado ({date}), o el reloj de este equipo está atrasado")
    return date


def misdated(manifest: dict, date: str) -> list[str]:
    """La versión y la fecha quedan escritas en la instalación, y contra ellas se mira la edad del kit siguiente: con una falsa
    de 2099, ninguno bueno volvería a instalarse."""
    version = f"{date[:10].replace('-', '.')}-{str(manifest.get('commit'))[:7]}"
    if (manifest.get("version"), manifest.get("commit_date")) == (version, date):
        return []
    return ["su versión o su fecha no son las de su commit"]


def no_contact(manifest: dict) -> list[str]:
    """``contact_url`` es lo otro de ``kit.json`` que el recolector usa."""
    said = manifest.get("contact_url")
    return [] if not said or CONTACT.fullmatch(str(said)) else ["la dirección del sitio que trae no se puede usar"]


def older(date: str, installed: dict) -> list[str]:
    """Un kit viejo también es del repositorio: volver a uno traería de vuelta lo que ya se corrigió."""
    had = str(installed.get("commit_date"))
    if not DATE.fullmatch(had):
        print("AVISO: la instalación no dice de qué fecha es: no se sabe si este kit es más viejo.", file=sys.stderr)
        return []
    return ["es más viejo que el instalado"] if date < had else []


def installed_manifest(folder: Path) -> dict:
    """El ``kit.json`` de la instalación; vacío si no hay."""
    try:
        found = json.loads((folder / "kit.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return found if isinstance(found, dict) else {}


def write(files: dict[str, bytes], folder: Path) -> None:
    """Los archivos comprobados, en una carpeta nueva."""
    folder.mkdir(parents=True)
    for rel, data in files.items():
        target = folder / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)


def own_check(folder: Path, argv: list[str]) -> list[str]:
    """El kit nuevo, ya comprobado y escrito, contra su propia lista de lo que no puede faltar. ``argv``: el .zip y los dos JSON."""
    r = subprocess.run([sys.executable, "-I", str(folder / "python/tools/kit_origin.py"), "comprobar", *argv], check=False)
    return ["no pasa la comprobación que trae"] if r.returncode else []


def check(files: dict[str, bytes], argv: list[str]) -> list[str]:
    """``argv``: compare.json, tree.json, la carpeta nueva y la instalada."""
    compare, tree = (json.loads(Path(p).read_text(encoding="utf-8-sig")) for p in argv[:2])
    installed = Path(argv[3]) if len(argv) > 3 else Path(__file__).resolve().parents[2]
    bad = problems(files, compare, tree)
    if not bad:
        date = commit_date(compare)
        bad = misdated(manifest_of(files), date) + no_contact(manifest_of(files)) or older(date, installed_manifest(installed))
    if not bad and len(argv) > 2:
        write(files, Path(argv[2]))
    return bad


def main(argv: list[str]) -> int:
    try:
        with zipfile.ZipFile(argv[1]) as z:
            files = entries(z)
        if argv[0] == "commit":
            print(kit_commit(files))
            return 0
        bad = check(files, argv[2:]) or (own_check(Path(argv[4]), argv[1:4]) if len(argv) > 4 else [])
    except (OSError, ValueError, KeyError, IndexError, AttributeError, TypeError, zipfile.BadZipFile) as exc:
        print(f"No se pudo comprobar el origen del kit: {exc}", file=sys.stderr)
        return 2
    for why in bad[:10]:
        print(f"- {why}", file=sys.stderr)
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
