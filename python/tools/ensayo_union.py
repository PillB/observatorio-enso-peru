"""Ensaya la unión de varias ramas en el orden dado, sin tocar ninguna, y dice qué choca y qué números ``T<n>`` se repiten.

Cada PR prueba su rama contra ``main``, y nadie prueba las ramas entre sí: el 31 de diciembre de 2026 había 26 abiertas y tres
pares usaban los mismos números de compensación. ``tests/test_review_roles.py`` lo nota cuando la segunda ya se unió.

Uso (desde python/):
    git fetch origin '+refs/pull/*/head:refs/remotes/pr/*'        # las PR abiertas, como pr/<n>
    python -m tools.ensayo_union origin/main pr/508 pr/522 ...    # en el orden en que entrarían

Una rama que choca no se une y el ensayo sigue con las demás, para que un choque no invente otros. Solo se comparan los números que
cada rama agrega en ``docs/rondas/`` y ``docs/TRADEOFFS.md``. No corre ninguna prueba: que dos ramas se unan no dice que
funcionen juntas. Sale con 0 si no halló nada, con 1 si algo choca o se repite y con 2 si no pudo medir.
"""
from __future__ import annotations

import argparse
import re
import subprocess
import sys
from collections import defaultdict
from itertools import permutations
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
LIBROS = ("docs/rondas", "docs/TRADEOFFS.md")
_FILA = re.compile(r"^\+\| *(T\d+) *\|", re.M)
_AUTOR = ("-c", "user.name=ensayo", "-c", "user.email=ensayo@localhost", "-c", "commit.gpgsign=false")


class NoSeMide(Exception):
    """git no pudo responder; el mensaje dice qué orden falló y por qué."""


def git(raiz: Path, *orden: str, vale: tuple[int, ...] = (0,)) -> tuple[int, str]:
    r = subprocess.run(["git", "-C", str(raiz), *orden], capture_output=True, text=True, encoding="utf-8", errors="replace")
    if r.returncode not in vale:
        raise NoSeMide(f"git {' '.join(orden)} salió con {r.returncode}: {(r.stderr or r.stdout).strip()}")
    return r.returncode, r.stdout


def commit_de(raiz: Path, rama: str) -> str:
    return git(raiz, "rev-parse", "--verify", "--end-of-options", f"{rama}^{{commit}}")[1].strip()


def une(raiz: Path, encima: str, rama: str) -> tuple[str | None, list[str]]:
    """(árbol, []) si se unen; (None, archivos que chocan) si no. ``-z`` deja los nombres con tildes como son."""
    codigo, salida = git(raiz, "merge-tree", "--write-tree", "--name-only", "--no-messages", "-z", encima, rama, vale=(0, 1))
    arbol, *archivos = [x for x in salida.split("\0") if x]
    return (None, sorted(set(archivos))) if codigo else (arbol, [])


def ensaya(raiz: Path, base: str, ramas: list[str]) -> dict[str, list[str]]:
    """{rama: archivos que chocan}, en orden. Lo que se une queda en commits sueltos que git borra solo."""
    encima, choques = commit_de(raiz, base), {}
    for rama in ramas:
        suyo = commit_de(raiz, rama)
        arbol, choques[rama] = une(raiz, encima, suyo)
        if arbol:
            encima = git(raiz, *_AUTOR, "commit-tree", arbol, "-p", encima, "-p", suyo, "-m", f"ensayo: {rama}")[1].strip()
    return choques


def numeros_de(raiz: Path, base: str, rama: str) -> set[str]:
    """Los ``T<n>`` que la rama agrega desde que salió de la base: los que ya estaban en la base no son suyos."""
    return set(_FILA.findall(git(raiz, "diff", "--no-ext-diff", "--no-color", f"{commit_de(raiz, base)}...{commit_de(raiz, rama)}", "--", *LIBROS)[1]))


def montadas(raiz: Path, ramas: list[str]) -> set[tuple[str, str]]:
    """(a, b) si la rama b contiene a la rama a."""
    commits = {r: commit_de(raiz, r) for r in ramas}
    return {(a, b) for a, b in permutations(ramas, 2) if git(raiz, "merge-base", "--is-ancestor", commits[a], commits[b], vale=(0, 1))[0] == 0}


def sin_montadas(suyas: list[str], dentro: set[tuple[str, str]]) -> list[str]:
    return [r for r in suyas if not any((otra, r) in dentro for otra in suyas)]


def repetidos(raiz: Path, base: str, ramas: list[str]) -> dict[str, list[str]]:
    """{número: ramas que lo agregan}, solo si son dos o más. Una rama que contiene a otra trae los números de la otra: no es un choque."""
    duenos, dentro = defaultdict(list), montadas(raiz, ramas)
    for rama in ramas:
        for t in numeros_de(raiz, base, rama):
            duenos[t].append(rama)
    propios = {t: sin_montadas(duenos[t], dentro) for t in sorted(duenos, key=lambda t: int(t[1:]))}
    return {t: rs for t, rs in propios.items() if len(rs) > 1}


def informe(choques: dict[str, list[str]], iguales: dict[str, list[str]]) -> str:
    lineas = [f"CHOCA  {r}: {', '.join(a)}" if a else f"une    {r}" for r, a in choques.items()]
    lineas += [f"REPITE {t}: {', '.join(rs)}. Renumere el de la que entre después" for t, rs in iguales.items()]
    malas = sum(map(bool, choques.values()))
    return "\n".join([*lineas, f"{len(choques)} ramas, {malas} chocan, {len(iguales)} números repetidos. No se corrió ninguna prueba."])


def main(argv: list[str] | None = None, raiz: Path = RAIZ) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("base")
    p.add_argument("ramas", nargs="+")
    a = p.parse_args(argv)
    try:
        choques, iguales = ensaya(raiz, a.base, a.ramas), repetidos(raiz, a.base, a.ramas)
    except NoSeMide as e:
        print(f"No se pudo medir: {e}", file=sys.stderr)
        return 2
    print(informe(choques, iguales))
    return 1 if iguales or any(choques.values()) else 0


if __name__ == "__main__":
    sys.exit(main())
