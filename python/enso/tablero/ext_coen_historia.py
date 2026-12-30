"""Qué reportes del COEN hubo esta temporada en ``data-peru``, aunque la rama de hoy ya no los tenga.

Uso:
    python -m enso.tablero.ext_coen_historia --memoria LENTO.json [--repo DIRECCIÓN]

El recolector del Perú deja en la rama los reportes de los últimos días y quita los demás, pero ninguna versión de la rama se borra. Aquí se
juntan los índices de todas, desde el último reporte del Congreso (``ext_coen_noviembre``). ``ext_coen`` pide de ahí los que no recuerda: sin
esto, si el robot pierde su memoria, el total de fallecidos baja y nada lo dice.

De git se baja solo la lista de versiones y sus índices, no los PDF.

Salidas: 0, la lista está al día; 1, algo no se pudo leer (queda lo que ya se sabía, más lo que sí se leyó).
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

from . import ext_coen_noviembre as noviembre
from .ext_base import FuenteCaida
from .ext_coen import HISTORIA, _publicados
from .externo import _memoria, escribe

REPO, RAMA = "https://github.com/PillB/observatorio-enso-peru", "data-peru"
#: Por orden de git. Medido el 30 de diciembre: 0,4 s la lista de once versiones y 0,3 s cada índice.
ORDEN_S = 120


def _git(*orden: str) -> bytes:
    """Sin preguntar nunca por una clave: la rama es pública, y una pregunta dejaría la corrida esperando."""
    return subprocess.run(["git", *orden], capture_output=True, check=True, timeout=ORDEN_S,
                          env={**os.environ, "GIT_TERMINAL_PROMPT": "0"}).stdout


def _versiones(repo: str, copia: str) -> list[str]:
    """Las versiones de la rama, de la más nueva a la más vieja."""
    _git("clone", "-q", "--bare", "--filter=blob:none", f"--shallow-since={noviembre.datos()['hasta']}T00:00:00Z", "--single-branch", "--branch", RAMA, repo, copia)
    return _git("-C", copia, "log", "--format=%H").decode().split()


def _de_una(copia: str, version: str) -> dict[str, str]:
    """Dirección del PDF → ``versión/archivo``."""
    return {u: f"{version}/{archivo}" for u, archivo in _publicados(json.loads(_git("-C", copia, "show", f"{version}:index.json"))).items()}


def junta(repo: str) -> tuple[dict[str, str], list[str]]:
    """(los reportes de todas las versiones, cada uno de la más nueva que lo tuvo; las versiones cuyo índice no se entendió)."""
    todos: dict[str, str] = {}
    malas = []
    with tempfile.TemporaryDirectory() as carpeta:
        copia = str(Path(carpeta) / "rama.git")
        for version in _versiones(repo, copia):
            try:
                todos = {**_de_una(copia, version), **todos}
            except (subprocess.SubprocessError, ValueError, FuenteCaida, KeyError, TypeError, AttributeError) as exc:
                malas.append(f"{version[:8]} ({type(exc).__name__})")
    return todos, malas


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--memoria", type=Path, required=True)
    ap.add_argument("--repo", default=REPO)
    a = ap.parse_args(argv)
    memoria = _memoria(a.memoria)
    try:
        todos, malas = junta(a.repo)
    except (subprocess.SubprocessError, OSError) as exc:
        print(f"reportes del COEN: no se pudo leer la historia de {RAMA} ({type(exc).__name__})", file=sys.stderr)
        return 1
    if todos:  # una lista vacía diría que no falta nada
        escribe(a.memoria, {**memoria, HISTORIA: {**memoria.get(HISTORIA, {}), **todos}})
    print(f"reportes del COEN: {len(todos)} de lluvias y huaicos en la historia de {RAMA}")
    if malas:
        print(f"reportes del COEN: no se entendió el índice de {len(malas)} versiones: {', '.join(malas[:5])}", file=sys.stderr)
    return 1 if malas or not todos else 0


if __name__ == "__main__":
    sys.exit(main())
