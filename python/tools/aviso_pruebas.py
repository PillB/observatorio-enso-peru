"""Abre, actualiza o cierra el issue de las pruebas que fallan después de publicar.

``observatory.yml`` publica con la revisión corta (``tests/test_nucleo.py``); la suite entera corre después, sobre el
sitio que ya salió (``pruebas-del-sitio.yml``, desde ``despues-de-publicar.yml``), y este módulo cuenta lo que encontró:

* si algo falla y no hay un issue abierto, lo abre con la lista de las pruebas;
* si ya lo hay, actualiza su texto, y lo comenta solo si la lista cambió;
* si todo pasa, lo cierra.

Uso (en GitHub Actions):
    GITHUB_TOKEN=... GITHUB_REPOSITORY=owner/repo \\
    python -m tools.aviso_pruebas --resultados DIR --paso failure --corrida URL --revision URL --numero N
"""

from __future__ import annotations

import argparse
import hashlib
import os
import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

import httpx

from tools.sync_issues import LABEL, GitHub

FP = "<!-- enso-fp:pruebas-tras-publicar -->"
LISTA_RE = re.compile(r"<!-- enso-pruebas:([0-9a-f]+) -->")
TITULO = "[pruebas] El sitio se actualizó, pero hay pruebas que fallan"
MUESTRA = 40
#: Los informes que deja pruebas-del-sitio.yml. Si falta uno, esa suite no terminó: lo que falló en las otras no es todo.
PARTES = 3
INFORMES = {"unitarias.xml": "las pruebas unitarias",
            **{f"navegador-{n}.xml": f"las pruebas de navegador, parte {n} de {PARTES}" for n in range(1, PARTES + 1)}}
SIN_LISTA = "(no terminaron {cuales}: su lista falta; vea el registro de la corrida)"
#: El nombre de una prueba viene del trabajo que corre código de terceros. Con un acento grave o un salto de línea saldría del
#: recuadro de código del issue y podría traer una mención, un enlace o la marca de otro issue.
FUERA_RE = re.compile(r"[`<>\s\x00-\x1f]+")
LARGO = 200


def _nombre(caso) -> str:
    return FUERA_RE.sub(" ", f"{caso.get('classname', '').rsplit('.', 1)[-1]}::{caso.get('name')}")[:LARGO]


def _malas(informe: Path) -> set[str] | None:
    """Las pruebas que fallaron o no pudieron correr, según un informe JUnit de pytest; ``None`` si falta o está cortado."""
    try:
        casos = ET.parse(informe).iter("testcase")
        return {_nombre(c) for c in casos if c.find("failure") is not None or c.find("error") is not None}
    except (OSError, ET.ParseError):
        return None


def fallas(carpeta: Path, paso: str) -> list[str]:
    """«archivo::prueba» de cada falla y, si el trabajo falló sin dejar un informe, qué suite no terminó."""
    por_informe = {nombre: _malas(carpeta / nombre) for nombre in INFORMES}
    malas = sorted(set().union(*filter(None, por_informe.values())))
    sin_terminar = [INFORMES[n] for n, m in por_informe.items() if m is None]
    if paso == "failure" and (sin_terminar or not malas):
        malas.append(SIN_LISTA.format(cuales=" ni ".join(sin_terminar) or "todas las pruebas"))
    return malas


def _huella(malas: list[str]) -> str:
    return hashlib.sha256("\n".join(malas).encode("utf-8")).hexdigest()[:16]


def _en_lista(malas: list[str]) -> str:
    mas = f"\n- y {len(malas) - MUESTRA} más" if len(malas) > MUESTRA else ""
    return "\n".join(f"- `{m}`" for m in malas[:MUESTRA]) + mas


def cuerpo(malas: list[str], corrida: str, revision: str) -> str:
    n = f"{len(malas)} {'prueba falla' if len(malas) == 1 else 'pruebas fallan'}"
    return (f"> El sitio está al día (publicado por {corrida}) y su revisión corta pasó, pero {n} sobre el sitio publicado.\n\n"
            f"{_en_lista(malas)}\n\n"
            f"- Revisión: {revision}\n"
            "- Qué hacer: docs/operaciones.md, «Una prueba falla después de publicar». Los avisos nuevos siguen saliendo mientras tanto.\n\n"
            "Este issue se abre, se actualiza y se cierra solo.\n"
            f"{FP}\n<!-- enso-pruebas:{_huella(malas)} -->")


def _comentario(antes: str, malas: list[str], revision: str) -> str | None:
    previa = LISTA_RE.search(antes)
    if previa and previa[1] == _huella(malas):
        return None
    return f"Cambió la lista de pruebas que fallan ({revision}):\n\n{_en_lista(malas)}"


def llega_tarde(gh, numero: int) -> bool:
    """Si ya terminó la suite de una publicación más nueva: ella cuenta cómo está el sitio ahora. Este trabajo puede esperar una
    máquina mientras tanto, y escribir después abriría una falla ya corregida o cerraría una nueva. Si no se puede saber, se
    escribe: es peor callar una falla."""
    try:
        nuevas = [r["id"] for r in gh.req("GET", "/actions/workflows/despues-de-publicar.yml/runs", params={"per_page": 30})["workflow_runs"]
                  if r["run_number"] > numero]
        # «aviso» empieza solo cuando la suite terminó; si esa corrida no publicó u otra la reemplazó, se omite.
        return any(j["name"] == "aviso" and j["conclusion"] != "skipped"
                   for n in nuevas for j in gh.req("GET", f"/actions/runs/{n}/jobs")["jobs"])
    except httpx.HTTPError:
        return False


def avisa(gh, malas: list[str], corrida: str, revision: str) -> str:
    """Deja el issue como corresponde y dice qué hizo."""
    abierto = next((i for i in gh.open_issues() if FP in (i.get("body") or "")), None)
    if not malas:
        if not abierto:
            return "nada"
        n = abierto["number"]
        gh.req("POST", f"/issues/{n}/comments", json={"body": f"Todas las pruebas volvieron a pasar ({revision}). Se cierra solo."})
        gh.req("PATCH", f"/issues/{n}", json={"state": "closed", "state_reason": "completed"})
        return "cerrado"
    if not abierto:
        gh.req("POST", "/issues", json={"title": TITULO, "body": cuerpo(malas, corrida, revision), "labels": [LABEL]})
        return "abierto"
    n, comentario = abierto["number"], _comentario(abierto["body"], malas, revision)
    gh.req("PATCH", f"/issues/{n}", json={"body": cuerpo(malas, corrida, revision)})
    if comentario:
        gh.req("POST", f"/issues/{n}/comments", json={"body": comentario})
    return "actualizado"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--resultados", required=True, type=Path, help="carpeta con los informes JUnit")
    ap.add_argument("--paso", required=True, choices=["success", "failure"], help="cómo terminó el trabajo de las pruebas")
    ap.add_argument("--corrida", required=True, help="dirección de la corrida que publicó")
    ap.add_argument("--revision", required=True, help="dirección de la corrida que probó")
    ap.add_argument("--numero", type=int, help="número de la corrida que probó: si una más nueva ya terminó, no se escribe")
    args = ap.parse_args(argv)
    token, repo = os.environ.get("GITHUB_TOKEN"), os.environ.get("GITHUB_REPOSITORY")
    if not token or not repo:
        print("GITHUB_TOKEN y GITHUB_REPOSITORY son necesarios", file=sys.stderr)
        return 2
    malas = fallas(args.resultados, args.paso)
    gh = GitHub(repo, token)
    if args.numero is not None and llega_tarde(gh, args.numero):
        print("tarde: la suite de una publicación más nueva ya terminó, y ella lo cuenta")
        return 0
    gh.ensure_label()
    print(f"{avisa(gh, malas, args.corrida, args.revision)}: {len(malas)} con falla")
    return 0


if __name__ == "__main__":
    sys.exit(main())
