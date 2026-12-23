"""El repositorio no versiona restos de una fusión con conflictos.

El 23-12-2026 la fusión del PR 208 dejó ``python/enso/observatory.py.orig`` (600 kB, una copia vieja del módulo) en
``main``: nadie lo importa, pero cualquiera que busque en el código encuentra dos versiones de cada función, y el
medidor de complejidad o un ``grep`` pueden leer la equivocada.
"""

from __future__ import annotations

import re
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
LEFTOVER = re.compile(r"\.(orig|rej)$|\.(BACKUP|BASE|LOCAL|REMOTE)\.\d*\.?[^/]*$")


def _tracked() -> list[str]:
    if not shutil.which("git") or not (ROOT / ".git").exists():
        pytest.skip("sin git: no hay archivos versionados que revisar")
    out = subprocess.run(["git", "ls-files"], cwd=ROOT, capture_output=True, text=True, check=True).stdout
    return out.splitlines()


def test_no_merge_leftovers_are_tracked():
    bad = [p for p in _tracked() if LEFTOVER.search(p)]
    assert not bad, f"restos de una fusión con conflictos en el repositorio (borrarlos con git rm): {bad}"


@pytest.mark.parametrize("name, leftover", [
    ("python/enso/observatory.py.orig", True), ("a/b.rej", True), ("x/app_BACKUP_123.js", False),
    ("x/app.BACKUP.4242.js", True), ("x/app.LOCAL.77.py", True), ("docs/origen.md", False),
    ("python/enso/original.py", False), ("public/assets/rejilla.svg", False),
])
def test_leftover_pattern(name, leftover):
    assert bool(LEFTOVER.search(name)) is leftover


def test_gitignore_keeps_them_out():
    ignore = (ROOT / ".gitignore").read_text(encoding="utf-8").split()
    assert {"*.orig", "*.rej"} <= set(ignore)
