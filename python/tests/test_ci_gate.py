"""ci.yml y n8n.yml: un push con PR abierto no repite las pruebas que ya corre el pull_request del mismo commit.

El paso «gate» se ejecuta tal cual (con ``bash -e``, como en Actions) contra un ``gh`` falso en el PATH."""

from __future__ import annotations

import ast
import os
import shutil
import stat
import subprocess
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[2]
WF = yaml.safe_load((ROOT / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8"))
N8N = yaml.safe_load((ROOT / ".github" / "workflows" / "n8n.yml").read_text(encoding="utf-8"))


def _gate(tmp_path: Path, gh_body: str) -> dict[str, str]:
    if not shutil.which("bash"):
        pytest.skip("requiere bash")
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    gh = bin_dir / "gh"
    gh.write_text(f"#!/bin/sh\n{gh_body}\n", encoding="utf-8")
    gh.chmod(gh.stat().st_mode | stat.S_IEXEC)
    out = tmp_path / "out"
    out.write_text("", encoding="utf-8")
    step = WF["jobs"]["gate"]["steps"][0]
    env = {**os.environ, "PATH": f"{bin_dir}{os.pathsep}{os.environ['PATH']}", "GITHUB_OUTPUT": str(out),
           "REPO": "o/r", "OWNER": "o", "BRANCH": "claude/x", "GH_TOKEN": "x"}
    r = subprocess.run(["bash", "-e", "-c", step["run"]], env=env, capture_output=True, text=True, timeout=30)
    assert r.returncode == 0, r.stderr
    return dict(line.split("=", 1) for line in out.read_text(encoding="utf-8").split())


def test_a_push_with_an_open_pull_request_skips_its_duplicate_run(tmp_path):
    assert _gate(tmp_path, 'echo "$@" | grep -q "head=o:claude/x" && echo 1 || echo 0') == {"skip": "true"}


def test_a_push_without_a_pull_request_still_runs(tmp_path):
    assert _gate(tmp_path, "echo 0") == {"skip": "false"}


def test_a_failed_lookup_runs_the_tests_anyway(tmp_path):
    assert _gate(tmp_path, "echo boom >&2; exit 1") == {"skip": "false"}


def test_only_push_runs_are_gated_and_every_suite_waits_for_the_gate():
    jobs = WF["jobs"]
    assert jobs["gate"]["if"] == "github.event_name == 'push'"
    assert jobs["gate"]["permissions"] == {"pull-requests": "read"}
    assert set(jobs) == {"gate", "lint", "non_browser", "browser", "test"}
    for name in ("lint", "non_browser", "browser"):
        job = jobs[name]
        assert job.get("needs") == "gate", name
        assert job.get("if") == "${{ !cancelled() && needs.gate.outputs.skip != 'true' }}", name
    assert jobs["browser"]["strategy"] == {"fail-fast": False, "matrix": {"suite": ["journeys", "accessibility"]}}


def test_the_n8n_flow_is_gated_like_ci_and_its_later_jobs_survive_a_skipped_gate():
    """n8n.yml corría dos veces por commit con PR abierto. Fuera de un push «gate» se omite, y Actions omite también a
    los nietos de un trabajo omitido salvo que lleven su propia condición: sin ella, en un PR no correría n8n."""
    jobs = N8N["jobs"]
    assert jobs["gate"] == WF["jobs"]["gate"]
    assert jobs["pruebas"]["needs"] == "gate"
    assert jobs["pruebas"]["if"] == "${{ !cancelled() && needs.gate.outputs.skip != 'true' }}"
    later = {"n8n-real": "pruebas", "alcance": "pruebas", "alcance-informe": "alcance"}
    assert set(jobs) == {"gate", "pruebas", *later}
    for name, need in later.items():
        assert jobs[name]["needs"] == need, name
        assert jobs[name]["if"] == f"${{{{ !cancelled() && needs.{need}.result == 'success' }}}}", name


def test_aggregate_check_requires_every_suite_and_is_distinct_from_push():
    """«!cancelled()»: con «always()», una corrida reemplazada por otro commit dejaba «test» en rojo (81 de 97 fallos
    de ese check entre el 11 y el 24-12-2026). Cancelado sigue sin contar como aprobado."""
    job = WF["jobs"]["test"]
    assert set(job["needs"]) == {"gate", "lint", "non_browser", "browser"}
    assert job["if"] == "${{ !cancelled() && (github.event_name != 'push' || needs.gate.outputs.skip != 'true') }}"
    assert job["name"] == "${{ github.event_name == 'push' && 'test (push)' || 'test' }}"
    assert job["steps"][0]["env"] == {
        "EVENT": "${{ github.event_name }}", "GATE": "${{ needs.gate.result }}",
        "LINT": "${{ needs.lint.result }}", "NON_BROWSER": "${{ needs.non_browser.result }}",
        "BROWSER": "${{ needs.browser.result }}",
    }


def _aggregate(event: str, gate: str, overrides: dict[str, str]):
    if not shutil.which("bash"):
        pytest.skip("requiere bash")
    env = {**os.environ, "EVENT": event, "GATE": gate, "LINT": "success",
           "NON_BROWSER": "success", "BROWSER": "success", **overrides}
    script = WF["jobs"]["test"]["steps"][0]["run"]
    return subprocess.run(["bash", "-e", "-c", script], env=env, capture_output=True, text=True, timeout=30)


@pytest.mark.parametrize("event,gate", [("pull_request", "skipped"), ("workflow_dispatch", "skipped"), ("push", "success")])
def test_aggregate_succeeds_only_after_all_suites_pass(event, gate):
    result = _aggregate(event, gate, {})
    assert result.returncode == 0, result.stdout + result.stderr


@pytest.mark.parametrize("event,gate", [("pull_request", "skipped"), ("workflow_dispatch", "skipped"), ("push", "success")])
@pytest.mark.parametrize("suite", ["LINT", "NON_BROWSER", "BROWSER"])
@pytest.mark.parametrize("state", ["failure", "cancelled", "skipped", ""])
def test_aggregate_fails_closed_when_any_suite_is_incomplete(event, gate, suite, state):
    result = _aggregate(event, gate, {suite: state})
    assert result.returncode != 0
    assert "CI incomplete" in result.stdout


@pytest.mark.parametrize("gate", ["failure", "cancelled", "skipped", ""])
def test_aggregate_fails_closed_when_push_gate_is_incomplete(gate):
    result = _aggregate("push", gate, {})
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
