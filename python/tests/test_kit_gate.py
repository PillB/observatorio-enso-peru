"""La publicación del kit cuando GitHub no tiene equipos macOS (``tools/kit_gate.py``).

La fijación es la corrida real del 23-12-2026 (main, 5b39db33): Windows y Linux pasaron, los dos trabajos de macOS
quedaron cancelados sin equipo y el kit no se publicó."""

from __future__ import annotations

import json
import os
import re
import shutil
import stat
import subprocess
import sys

import pytest
import yaml

from conftest import FIX, ROOT
from tools import kit_gate

REAL = json.loads((FIX.parent / "ci" / "recolector-kit-sin-macos-20261223.json").read_text(encoding="utf-8"))["jobs"]


def _with(name: str, **change) -> list[dict]:
    return [{**j, **change} if j["name"] == name else j for j in REAL]


def test_the_23_dec_run_publishes_and_names_what_went_untested():
    ok, blocking, untested = kit_gate.decide(REAL)
    assert ok and blocking == []
    assert sorted(untested) == ["install (macos-latest)", "unit (macos-latest)"]


@pytest.mark.parametrize("change", [
    {"conclusion": "failure", "runner_name": "GitHub Actions 7", "steps": [{"name": "x", "conclusion": "failure"}]},
    # Cancelado ya corriendo (plazo vencido): probó a medias, frena.
    {"conclusion": "cancelled", "runner_name": "GitHub Actions 7", "steps": [{"name": "x", "conclusion": "cancelled"}]},
    {"conclusion": "timed_out", "runner_name": "", "steps": []},
])
def test_a_job_that_ran_and_did_not_pass_blocks(change):
    ok, blocking, _ = kit_gate.decide(_with("install (windows-latest)", **change))
    assert not ok and blocking == ["install (windows-latest)"]


def test_nothing_tested_at_all_blocks():
    jobs = [{**j, "conclusion": "cancelled", "runner_name": "", "steps": []} if j["name"] != "build" else j for j in REAL]
    ok, blocking, untested = kit_gate.decide(jobs)
    assert not ok and blocking == ["ninguna prueba corrió"] and len(untested) == 5


def test_build_and_release_are_not_judged_here():
    ok, _, _ = kit_gate.decide(_with("release", conclusion="cancelled", runner_name="", steps=[]))
    assert ok


def test_cli_prints_the_untested_list_for_the_release_notes(tmp_path, capsys):
    p = tmp_path / "jobs.json"
    p.write_text(json.dumps({"jobs": _with("unit (windows-latest)", conclusion="failure", runner_name="r",
                                           steps=[{"name": "t"}])}), encoding="utf-8")
    assert kit_gate.main(str(p)) == 1
    assert "unit (windows-latest)" in capsys.readouterr().err
    p.write_text(json.dumps({"jobs": REAL}), encoding="utf-8")
    assert kit_gate.main(str(p)) == 0
    assert capsys.readouterr().out.strip() == "untested=install (macos-latest), unit (macos-latest)"


def test_rerunning_only_the_release_keeps_the_tests_of_the_earlier_attempt(tmp_path):
    passed = [{**j, "conclusion": "success", "runner_name": "r", "steps": [{"name": "t"}]} for j in REAL]
    rerun = [{"name": "release", "conclusion": None, "runner_name": "r", "steps": []}]
    first, second = tmp_path / "jobs-1.json", tmp_path / "jobs-2.json"
    first.write_text(json.dumps({"jobs": passed}), encoding="utf-8")
    second.write_text(json.dumps({"jobs": rerun}), encoding="utf-8")
    assert kit_gate.main(str(second)) == 1  # solo el intento actual: no ve pruebas
    assert kit_gate.main(str(first), str(second)) == 0


def test_a_later_attempt_overrides_the_earlier_result_of_the_same_job():
    failed = _with("unit (windows-latest)", conclusion="failure", runner_name="r", steps=[{"name": "t"}])
    fixed = [{"name": "unit (windows-latest)", "conclusion": "success", "runner_name": "r", "steps": [{"name": "t"}]}]
    assert kit_gate.decide(kit_gate.latest_jobs([failed, fixed]))[0]
    assert not kit_gate.decide(kit_gate.latest_jobs([fixed, failed]))[0]


# ---------------------------------------------------------------------------
# El paso del workflow, corrido como lo corre Actions
# ---------------------------------------------------------------------------
WORKFLOWS = ROOT.parent / ".github" / "workflows"


def _shell(step: dict) -> list[str]:
    """La orden con que Actions corre un ``run`` en Linux: solo ``shell: bash`` escrito activa pipefail."""
    return ["bash", "--noprofile", "--norc", "-eo", "pipefail"] if step.get("shell") == "bash" else ["bash", "-e"]


def _run_gate_step(tmp_path, jobs: list[dict]) -> tuple[int, str]:
    if not shutil.which("bash") or sys.platform == "win32":
        pytest.skip("requiere bash")
    wf = yaml.safe_load((WORKFLOWS / "recolector-kit.yml").read_text(encoding="utf-8"))
    (step,) = [s for s in wf["jobs"]["release"]["steps"] if s.get("id") == "gate"]
    (tmp_path / "jobs.json").write_text(json.dumps({"jobs": jobs}), encoding="utf-8")
    gh = tmp_path / "gh"
    gh.write_text(f'#!/bin/sh\ncat "{tmp_path}/jobs.json"\n', encoding="utf-8")
    gh.chmod(gh.stat().st_mode | stat.S_IEXEC)
    out = tmp_path / "out"
    out.write_text("", encoding="utf-8")
    script = re.sub(r"\$\{\{ *github\.run_attempt *\}\}", "1", step["run"])
    script = re.sub(r"\$\{\{[^}]*\}\}", "x", script)
    env = {**os.environ, "PATH": f"{tmp_path}{os.pathsep}{os.environ['PATH']}", "GITHUB_OUTPUT": str(out),
           "RUNNER_TEMP": str(tmp_path)}
    r = subprocess.run([*_shell(step), "-c", script], cwd=ROOT.parent, env=env, capture_output=True, text=True, timeout=60)
    return r.returncode, out.read_text(encoding="utf-8")


def test_the_release_step_stops_when_a_test_failed(tmp_path):
    # 24-12-2026: «kit_gate.py | tee» sin pipefail devolvía el código de tee y el kit se publicaba igual.
    failed = _with("unit (windows-latest)", conclusion="failure", runner_name="r", steps=[{"name": "t"}])
    assert _run_gate_step(tmp_path, failed)[0] != 0


def test_the_release_step_passes_the_untested_systems_to_the_notes(tmp_path):
    assert _run_gate_step(tmp_path, REAL) == (0, "untested=install (macos-latest), unit (macos-latest)\n")


def _steps():
    for path in sorted(WORKFLOWS.glob("*.yml")):
        for job in yaml.safe_load(path.read_text(encoding="utf-8"))["jobs"].values():
            for step in job.get("steps") or []:
                yield path.name, step


def test_no_workflow_step_hides_a_failure_behind_tee():
    hidden = [f"{name}: {s.get('name')}" for name, s in _steps() if re.search(r"\|\s*tee\b", s.get("run") or "")
              and s.get("shell") != "bash" and "pipefail" not in s["run"] and "PIPESTATUS" not in s["run"]]
    assert hidden == []


def _kit_jobs() -> dict:
    return yaml.safe_load((WORKFLOWS / "recolector-kit.yml").read_text(encoding="utf-8"))["jobs"]


def _systems(job: dict) -> list[str]:
    return job.get("strategy", {}).get("matrix", {}).get("os", [])


def test_only_one_job_per_run_asks_for_a_mac():
    """GitHub da pocos equipos macOS: con dos trabajos por corrida, 35 quedaron sin equipo en dos semanas."""
    assert [name for name, job in _kit_jobs().items() if "macos-latest" in _systems(job)] == ["install"]


def test_the_mac_job_also_runs_the_collector_tests():
    """Van después de instalar (setup-python cambia el Python que ve el instalador) y corren aunque la instalación
    falle, con la misma orden que en Windows."""
    jobs = _kit_jobs()
    steps = jobs["install"]["steps"]
    names = [s.get("name", s.get("uses")) for s in steps]
    install, tests = names.index("Install, verify, fire the task and uninstall (macOS)"), names.index("Collector tests on macOS")
    assert [n.split("@")[0] for n in names[install + 1:tests]] == ["actions/checkout", "actions/setup-python"]
    assert {s["if"] for s in steps[install + 1:tests + 1]} == {"${{ !cancelled() && runner.os == 'macOS' }}"}
    assert jobs["unit"]["steps"][-1]["run"] in steps[tests]["run"]
