"""ci.yml y n8n.yml: cuándo corren, qué exige el check «test» y qué no pueden usar las pruebas de navegador."""

from __future__ import annotations

import ast
import os
import re
import shutil
import subprocess
from fnmatch import fnmatch
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[2]
WF = yaml.safe_load((ROOT / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8"))
N8N = yaml.safe_load((ROOT / ".github" / "workflows" / "n8n.yml").read_text(encoding="utf-8"))


SUITES = {"lint": "LINT", "non_browser": "NON_BROWSER", "browser": "BROWSER"}


@pytest.mark.parametrize("wf,events", [(WF, {"pull_request", "workflow_dispatch"}), (N8N, {"pull_request", "workflow_dispatch", "schedule"})])
def test_the_heavy_flows_do_not_run_on_a_push(wf, events):
    """El 25-12-2026 la publicación de un aviso rojo esperó en la cola de GitHub detrás de las corridas de las ramas:
    los push usaban 800 de 2.800 minutos de máquina, y 34 de 63 corridas sin PR se repetían al abrirlo."""
    assert set(wf[True]) == events  # YAML 1.1 lee la clave «on» como True
    assert wf["concurrency"]["cancel-in-progress"] is True


def _corre_en_ramas(wf) -> bool:
    """Si el flujo corre en un push a una rama que no es main."""
    push = wf[True].get("push") or {}
    return any(b != "main" for b in push.get("branches") or [])


def _condiciones(wf) -> set:
    """Las condiciones de los trabajos que no dependen de otro (el que depende, con «needs», se salta con él)."""
    return {j.get("if") for j in wf["jobs"].values() if "needs" not in j}


def test_a_probe_runs_on_a_push_only_when_asked():
    """El 28-12-2026, tres ramas que unieron main pusieron 18 sondeos en la cola de GitHub, delante de la prueba que
    destrababa la publicación."""
    flujos = {p.stem: yaml.safe_load(p.read_text(encoding="utf-8")) for p in (ROOT / ".github" / "workflows").glob("*.yml")}
    sondeos = {n: _condiciones(wf) for n, wf in flujos.items() if _corre_en_ramas(wf)}
    assert set(sondeos) == {"capture-fixtures", "device-screens", "memoria-cosecha", "probe-feeds", "probe-sources", "scrape-ladder"}
    nunca = "github.event_name != 'push'"
    pedido = f"{nunca} || contains(github.event.head_commit.message, '[medir]')"
    assert set().union(*sondeos.values()) <= {nunca, pedido}, sondeos


def test_every_suite_runs_on_every_pull_request_without_conditions():
    jobs = WF["jobs"]
    assert set(jobs) == {*SUITES, "test"}
    assert WF[True]["pull_request"] is None  # sin filtro de rutas ni de tipos: un check requerido que no corre bloquea
    for name in SUITES:
        assert "if" not in jobs[name] and "needs" not in jobs[name], name


def test_the_browser_job_runs_every_browser_test_on_one_machine():
    """Todas, recorridos y accesibilidad: el 28-12-2026 cada equipo esperaba 25 minutos en la cola, y el de accesibilidad
    trabajaba 2."""
    job = WF["jobs"]["browser"]
    (run,) = [s["run"] for s in job["steps"] if "browser-checks.sh" in s.get("run", "")]
    assert "strategy" not in job and " -m browser " in run
    assert not re.search(r"--ignore|--deselect|\s-k\s|tests/", run)


def _corre_en_pr(wf) -> bool:
    return "pull_request" in wf[True]


def test_a_new_commit_cancels_the_older_run_of_its_pull_request():
    """Una corrida programada no comparte grupo con otra: lo que guarda en su rama de datos no se corta."""
    flujos = {p.stem: yaml.safe_load(p.read_text(encoding="utf-8")) for p in (ROOT / ".github" / "workflows").glob("*.yml")}
    sin_cancelar = {n for n, wf in flujos.items() if _corre_en_pr(wf) and (wf.get("concurrency") or {}).get("cancel-in-progress") is not True}
    assert sin_cancelar == set()
    for n in ("tablero-prospectiva", "tablero-dengue"):
        assert flujos[n]["concurrency"]["group"] == f"{n}-${{{{ github.head_ref || github.run_id }}}}"


def test_the_aggregate_check_keeps_its_name_and_reads_every_suite():
    """«!cancelled()»: con «always()», una corrida reemplazada por otro commit dejaba «test» en rojo (81 de 97 fallos
    de ese check entre el 11 y el 24-12-2026). Cancelado sigue sin contar como aprobado."""
    job = WF["jobs"]["test"]
    assert "name" not in job  # el check requerido en main se llama como el trabajo
    assert set(job["needs"]) == set(SUITES)
    assert job["if"] == "${{ !cancelled() }}"
    assert job["steps"][0]["env"] == {var: f"${{{{ needs.{name}.result }}}}" for name, var in SUITES.items()}


def _aggregate(overrides: dict[str, str]):
    if not shutil.which("bash"):
        pytest.skip("requiere bash")
    env = {**os.environ, **dict.fromkeys(SUITES.values(), "success"), **overrides}
    script = WF["jobs"]["test"]["steps"][0]["run"]
    return subprocess.run(["bash", "-e", "-c", script], env=env, capture_output=True, text=True, timeout=30)


def test_aggregate_succeeds_only_after_all_suites_pass():
    result = _aggregate({})
    assert result.returncode == 0, result.stdout + result.stderr


@pytest.mark.parametrize("suite", sorted(SUITES.values()))
@pytest.mark.parametrize("state", ["failure", "cancelled", "skipped", ""])
def test_aggregate_fails_closed_when_any_suite_is_incomplete(suite, state):
    result = _aggregate({suite: state})
    assert result.returncode != 0
    assert "CI incomplete" in result.stdout


def _esperas_con_eval(texto: str) -> list[int]:
    return [n.lineno for n in ast.walk(ast.parse(texto)) if isinstance(n, ast.Attribute) and n.attr == "wait_for_function"]


def test_no_browser_test_waits_with_eval():
    """``wait_for_function`` reintenta con eval, que la CSP del sitio prohíbe: pasa si la primera mirada ya se cumple y
    falla en una máquina lenta. El 25-12-2026 frenó una publicación. En su lugar, ``expect(...)`` o un selector."""
    assert _esperas_con_eval("x = 1\npage.wait_for_function('a')") == [2]
    malas = {p.name: v for p in sorted(Path(__file__).parent.glob("*.py")) if (v := _esperas_con_eval(p.read_text(encoding="utf-8")))}
    assert malas == {}


FLUJOS = sorted((ROOT / ".github" / "workflows").glob("*.yml"))
#: Lo que traen los requirements de tormentas, prospectiva y dengue. La suite del sitio corre sin ellas.
OPCIONALES = {"numpy", "scipy", "cv2", "h5py", "eccodes", "sklearn"}


def _importa_opcional(texto: str) -> bool:
    """Al cargar el archivo, no dentro de una función."""
    return any(OPCIONALES & {(x.name if isinstance(n, ast.Import) else n.module or "").split(".")[0] for x in n.names}
               for n in ast.parse(texto).body if isinstance(n, (ast.Import, ast.ImportFrom)))


def _con_opcionales(carpeta: Path, cuales: str) -> list[str]:
    return [p.relative_to(ROOT).as_posix() for p in sorted(carpeta.rglob(cuales)) if _importa_opcional(p.read_text(encoding="utf-8"))]


def test_no_test_file_needs_an_optional_library_to_load():
    """Un ``import numpy`` suelto en dos pruebas del radar cortó la suite entera en GitHub, y en una computadora que sí lo
    tiene no se nota. Va con ``pytest.importorskip``."""
    assert [_importa_opcional(t) for t in ("import numpy as np", "from scipy.stats import norm", "import json", "def f():\n    import cv2")] == [True, True, False, False]
    assert _con_opcionales(Path(__file__).resolve().parent, "test_*.py") == []


def _rutas_de_un_pr(flujo: str) -> list[str]:
    de_un_pr = (yaml.safe_load(flujo).get(True) or {}).get("pull_request")
    return de_un_pr.get("paths", []) if isinstance(de_un_pr, dict) else []


def test_code_that_needs_an_optional_library_starts_a_workflow_that_tests_it():
    """La suite del sitio salta esas pruebas: si ningún flujo se enciende con ese archivo, un cambio entra sin probarse."""
    flujos = [p.read_text(encoding="utf-8") for p in FLUJOS]
    rutas = [r for t in flujos if re.search(r"requirements-(tablero|tormentas|dengue)", t) for r in _rutas_de_un_pr(t)]
    usan = _con_opcionales(ROOT / "python/enso", "*.py")
    assert usan and [u for u in usan if not any(fnmatch(u, r) for r in rutas)] == []


def test_every_action_is_pinned_to_a_commit():
    """Una etiqueta como «v7» puede pasar a apuntar a otro código. El commit no cambia; la versión va al lado, y Dependabot
    actualiza las dos."""
    malas = [f"{p.name}: {m}" for p in FLUJOS for m in re.findall(r"uses:\s*(\S+(?:[ \t]+#.*)?)", p.read_text(encoding="utf-8"))
             if not m.startswith("./") and not re.fullmatch(r"[\w./-]+@[0-9a-f]{40}[ \t]+# v\d+\.\d+\.\d+", m)]
    assert malas == []


def test_only_a_job_that_writes_gets_permission_to_write():
    """El permiso se da al trabajo que lo usa, con todos los flujos en solo lectura (o nada) al empezar."""
    for p in FLUJOS:
        top = yaml.safe_load(p.read_text(encoding="utf-8")).get("permissions")
        assert isinstance(top, dict) and set(top.values()) <= {"read", "none"}, f"{p.name}: {top}"


def test_what_a_workflow_installs_has_a_version():
    """Un paquete suelto en una línea de pip lleva su versión; los demás salen de python/requirements*.txt, que sí
    aceptan rangos."""
    sueltos = []
    for p in FLUJOS:
        for line in re.findall(r"pip install ([^\n]+)", p.read_text(encoding="utf-8")):
            # Fuera, «-r archivo» y lo que un comando saca de esos archivos («"$(grep …)"»).
            words = [w for w in re.sub(r'-r\s+\S+|"\$\(.*?\)"', "", line).split() if not w.startswith("-")]
            sueltos += [f"{p.name}: {w}" for w in words if not re.fullmatch(r"[A-Za-z][\w-]*(\[[\w,]+\])?==[\w.]+", w)]
    assert sueltos == []
