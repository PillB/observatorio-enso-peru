"""¿Se publica el kit del recolector? Lee los trabajos de cada intento de la corrida de ``recolector-kit`` (JSON de
``GET /repos/{owner}/{repo}/actions/runs/{id}/attempts/{n}/jobs``, uno por intento, del primero al actual) y decide.

Desde el 22-12-2026 los trabajos en macOS de GitHub quedan cancelados sin que ningún equipo los tome («The job was
not acquired by Runner of type hosted even after multiple attempts»: falta de equipos macOS arm64 en GitHub), y con
``needs`` el kit no se publicaba: el del 21-12 seguía siendo el último aunque main había cambiado el recolector. Un
trabajo que ningún equipo tomó no probó nada ni falló nada: no frena la publicación, pero se anota en las notas del
kit qué sistemas no se probaron. Uno que corrió y falló, o se canceló ya corriendo (plazo), sí la frena.
"""

from __future__ import annotations

import json
import sys

TEST_JOBS = ("unit", "install")


def _is_test_job(name: str) -> bool:
    return name.split(" (", 1)[0] in TEST_JOBS


def never_ran(job: dict) -> bool:
    """Cancelado sin equipo y sin pasos: nadie lo tomó."""
    return job.get("conclusion") == "cancelled" and not job.get("runner_name") and not job.get("steps")


def decide(jobs: list[dict]) -> tuple[bool, list[str], list[str]]:
    """(publicar, trabajos que frenan, trabajos sin equipo)."""
    blocking, untested = [], []
    for job in jobs:
        name = str(job.get("name") or "")
        if not _is_test_job(name) or job.get("conclusion") in ("success", "skipped"):
            continue
        (untested if never_ran(job) else blocking).append(name)
    if not any(_is_test_job(str(j.get("name") or "")) and j.get("conclusion") == "success" for j in jobs):
        blocking.append("ninguna prueba corrió")
    return not blocking, blocking, untested


def latest_jobs(attempts: list[list[dict]]) -> list[dict]:
    """El último resultado de cada trabajo entre los intentos de la corrida, del primero al actual. Al volver a correr
    solo ``release`` (por ejemplo, tras un fallo al subir el kit), el intento nuevo no trae las pruebas: GitHub
    conserva las del intento anterior, y esas son las que cuentan."""
    by_name: dict[str, dict] = {}
    for jobs in attempts:
        for job in jobs:
            by_name[str(job.get("name") or "")] = job
    return list(by_name.values())


def main(*paths: str) -> int:
    attempts = []
    for path in paths:
        with open(path, encoding="utf-8") as fh:
            attempts.append(json.load(fh).get("jobs") or [])
    ok, blocking, untested = decide(latest_jobs(attempts))
    if untested:
        print("untested=" + ", ".join(sorted(untested)))
    if not ok:
        print("No se publica el kit: " + ", ".join(blocking), file=sys.stderr)
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main(*sys.argv[1:]))
