"""La publicación del kit cuando GitHub no tiene equipos macOS (``tools/kit_gate.py``).

La fijación es la corrida real del 23-12-2026 (main, 5b39db33): Windows y Linux pasaron, los dos trabajos de macOS
quedaron cancelados sin equipo y el kit no se publicó."""

from __future__ import annotations

import json

import pytest

from conftest import FIX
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
