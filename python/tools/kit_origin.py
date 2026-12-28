"""¿El kit descargado es el del repositorio? Lo comprueba la instalación que ya está en el equipo, antes de instalar el nuevo.

El sha256 que acompaña al .zip se descarga del mismo lugar que el .zip: solo dice que llegó entero. Aquí cada archivo se compara
con el que tiene git en la rama principal: el kit nombra su commit (``kit.json``), ese commit tiene que estar en ``main`` y el
contenido de cada archivo tiene que ser el de ese commit.

  python kit_origin.py commit recolector-peru.zip                      → escribe el commit
  python kit_origin.py comprobar recolector-peru.zip compare.json tree.json [carpeta]

Los dos JSON los baja el instalador (``/compare/<commit>...main`` y ``/git/trees/<commit>?recursive=1`` de la API de GitHub) con la
herramienta de su sistema. Con ``carpeta``, escribe ahí los archivos que comprobó: otro programa podría leer del mismo .zip algo
distinto. Tampoco acepta un kit más viejo que el instalado. Solo usa la biblioteca estándar: corre también sin el entorno.
"""

from __future__ import annotations

import hashlib
import json
import re
import sys
import zipfile
from pathlib import Path

ROOT = "recolector-peru/"
BOM = b"\xef\xbb\xbf"
#: Lo que arma ``collector_kit.build`` y no está así en el repositorio: datos, no programas.
GENERATED = {"kit.json", "registry/sources.json"}
REQUIRED = {"collector/instalar.sh", "collector/instalar.ps1", "python/requirements.txt", "python/tools/peru_collector.py",
            "python/tools/kit_origin.py"}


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


def same_content(data: bytes, sha: str) -> bool:
    """El kit cambia los finales de línea y la marca inicial según el sistema (``collector_kit.normalized``); nada más."""
    bare = data[len(BOM):] if data.startswith(BOM) else data
    unix = (data.replace(b"\r\n", b"\n"), bare.replace(b"\r\n", b"\n"))
    return sha in {blob_sha(d) for d in (data, bare, *unix, *(u.replace(b"\n", b"\r\n") for u in unix))}


def kit_commit(z: zipfile.ZipFile) -> str:
    commit = str(json.loads(z.read(f"{ROOT}kit.json")).get("commit") or "")
    if not re.fullmatch(r"[0-9a-f]{40}", commit):
        raise ValueError("el kit no dice de qué commit salió")
    return commit


def _odd(info: zipfile.ZipInfo) -> bool:
    """Una entrada como no las escribe ``collector_kit``. El nombre original y los datos extra pueden decirle otra ruta a
    otro programa que abra el mismo .zip."""
    name = info.filename
    return (info.orig_filename != name or bool(info.extra) or not name.startswith(ROOT) or name.endswith("/")
            or any(c in name for c in "\\:") or bool({"", ".", ".."} & set(name.split("/"))))


def _entries(z: zipfile.ZipFile) -> dict[str, bytes]:
    infos = z.infolist()
    odd = [i.filename for i in infos if _odd(i)]
    if odd or len({i.filename.lower() for i in infos}) != len(infos):
        raise ValueError(f"el kit trae rutas que no corresponden: {odd[:3] or 'repetidas'}")
    return {i.filename[len(ROOT):]: z.read(i) for i in infos}


def _of_the_repo(rel: str, data: bytes, known: dict[str, str]) -> bool:
    return any(p in known and same_content(data, known[p]) for p in repo_paths(rel))


def problems(z: zipfile.ZipFile, compare: dict, tree: dict) -> list[str]:
    """Por qué no se puede instalar; vacío si todo es del repositorio."""
    if compare.get("status") not in ("ahead", "identical"):
        return ["su versión no está en la rama principal del repositorio"]
    if tree.get("truncated") or not isinstance(tree.get("tree"), list):
        return ["GitHub no dio la lista completa de archivos"]
    known = {e.get("path"): e.get("sha") for e in tree["tree"] if e.get("type") == "blob"}
    files = _entries(z)
    strange = sorted(rel for rel in files.keys() - GENERATED if not _of_the_repo(rel, files[rel], known))
    return [f"falta {rel}" for rel in sorted(REQUIRED - files.keys())] + [f"{rel} no es el del repositorio" for rel in strange]


def _day(manifest: dict) -> str:
    """El día de la versión (``2026.12.25-abc1234``), o nada."""
    found = re.match(r"\d{4}\.\d\d\.\d\d(?=-)", str(manifest.get("version") or ""))
    return found.group() if found else ""


def older(new: dict, installed: dict, compare: dict) -> list[str]:
    """Un kit viejo también es del repositorio: volver a uno traería de vuelta lo que ya se corrigió. ``compare`` trae los
    commits de la rama principal posteriores al del kit nuevo (hasta 250); para uno más viejo está el día."""
    later = {c.get("sha") for c in compare.get("commits") or []}
    if installed.get("commit") in later or _day(new) < _day(installed):
        return ["es más viejo que el instalado"]
    return []


def installed_manifest() -> dict:
    """El ``kit.json`` de la instalación donde está este programa; vacío fuera de una."""
    try:
        found = json.loads((Path(__file__).resolve().parents[2] / "kit.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return found if isinstance(found, dict) else {}


def write(z: zipfile.ZipFile, folder: Path) -> None:
    """Los archivos comprobados, en una carpeta nueva."""
    folder.mkdir(parents=True)
    for rel, data in _entries(z).items():
        target = folder / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)


def main(argv: list[str]) -> int:
    try:
        with zipfile.ZipFile(argv[1]) as z:
            commit = kit_commit(z)
            if argv[0] == "commit":
                print(commit)
                return 0
            compare, tree = (json.load(open(p, encoding="utf-8-sig")) for p in argv[2:4])
            bad = problems(z, compare, tree) or older(json.loads(z.read(f"{ROOT}kit.json")), installed_manifest(), compare)
            if not bad and len(argv) > 4:
                write(z, Path(argv[4]))
    except (OSError, ValueError, KeyError, IndexError, AttributeError, TypeError, zipfile.BadZipFile) as exc:
        print(f"No se pudo comprobar el origen del kit: {exc}", file=sys.stderr)
        return 2
    for why in bad[:10]:
        print(f"- {why}", file=sys.stderr)
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
