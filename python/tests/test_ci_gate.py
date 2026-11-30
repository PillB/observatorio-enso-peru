"""ci.yml: un push con PR abierto no repite las pruebas que ya corre el pull_request del mismo commit.

El paso «gate» se ejecuta tal cual (con ``bash -e``, como en Actions) contra un ``gh`` falso en el PATH."""

from __future__ import annotations

import os
import shutil
import stat
import subprocess
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[2]
WF = yaml.safe_load((ROOT / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8"))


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


def test_only_push_runs_are_gated_and_every_job_waits_for_the_gate():
    jobs = WF["jobs"]
    assert jobs["gate"]["if"] == "github.event_name == 'push'"
    assert jobs["gate"]["permissions"] == {"pull-requests": "read"}
    for name, job in jobs.items():
        if name == "gate":
            continue
        # Sin !cancelled() un gate saltado (pull_request) saltaría también las pruebas.
        assert job.get("needs") == "gate", name
        assert job.get("if") == "${{ !cancelled() && needs.gate.outputs.skip != 'true' }}", name
