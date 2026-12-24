"""Revisión automática de PR (.github/workflows/revision-ia.yml y scripts/revision-ia/, docs/revision-ia.md).

El flujo corre con ``pull_request_target``: tiene un secreto mientras lee texto que escribió otra persona. Estas pruebas
fijan las reglas que lo hacen seguro; quitar cualquiera de ellas en el YAML hace fallar una.
"""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[2]
JS = Path(__file__).parent / "js"
DIR = ROOT / "scripts" / "revision-ia"
FLUJO = ".github/workflows/revision-ia.yml"
TEXTO = (ROOT / FLUJO).read_text(encoding="utf-8")
WF = yaml.safe_load(TEXTO)
EVENTOS = WF[True]  # YAML 1.1 lee la clave `on` como verdadero
JOBS = WF["jobs"]


def test_modules_with_node():
    node = shutil.which("node")
    if not node:
        if os.environ.get("CI"):
            pytest.fail("la prueba de la revisión automática necesita Node")
        pytest.skip("requiere Node")
    r = subprocess.run([node, "--test", "--test-reporter=tap", str(JS / "revision-ia.test.mjs")], capture_output=True,
                       text=True, timeout=120)
    assert r.returncode == 0, r.stdout[-4000:] + r.stderr[-2000:]
    assert re.search(r"# fail 0", r.stdout) and not re.search(r"# skipped [1-9]", r.stdout), r.stdout[-2000:]


def test_only_the_listed_authors_are_reviewed_on_their_own():
    """Pablo pidió revisar los PR de Mirloct; los suyos (varios por día) y los de Dependabot no gastan una revisión."""
    assert set(EVENTOS) == {"pull_request_target", "workflow_dispatch"}
    assert {"opened", "synchronize", "ready_for_review"} <= set(EVENTOS["pull_request_target"]["types"])
    cond = " ".join(JOBS["revisar"]["if"].split())
    autores = json.loads(re.search(r"contains\(fromJSON\('(\[.*?\])'\), github\.event\.pull_request\.user\.login\)", cond)[1])
    assert autores == ["Mirloct"]
    assert cond.startswith("github.event_name == 'workflow_dispatch' || (contains(") and cond.endswith("!github.event.pull_request.draft)")


def test_nothing_from_the_pull_request_is_checked_out_or_pasted_into_a_script():
    for job in JOBS.values():
        for paso in job["steps"]:
            if "actions/checkout" in paso.get("uses", ""):
                assert not {"ref", "repository", "allow-unsafe-pr-checkout"} & set(paso["with"]), paso
                assert paso["with"]["persist-credentials"] is False
            codigo = paso.get("run", "") + str(paso.get("with", {}).get("script", ""))
            assert "${{" not in codigo, f"una expresión dentro de un script permite inyectar código: {paso['name']}"
    usados = set(re.findall(r"github\.event\.pull_request\.([\w.]+)", TEXTO))
    assert usados == {"number", "user.login", "draft"}, "del PR solo se usan datos que su autor no redacta"
    assert not re.search(r"actions/cache|npm (install|test)|pip install", TEXTO)


def test_the_job_with_the_secret_cannot_write_and_the_one_that_writes_has_no_secret():
    assert WF["permissions"] == {}
    revisar, publicar = JOBS["revisar"], JOBS["publicar"]
    assert revisar["permissions"] == {"contents": "read", "pull-requests": "read"}
    assert publicar["permissions"] == {"contents": "read", "pull-requests": "write"}
    assert revisar["environment"] == {"name": "revision-ia", "deployment": False}
    assert "environment" not in publicar and "secrets." not in str(publicar)


def test_only_the_claude_step_sees_the_token_and_it_sees_nothing_else():
    con_token = [p for p in JOBS["revisar"]["steps"] if "${{ secrets.CLAUDE_CODE_OAUTH_TOKEN }}" in str(p)]
    assert [set(p["env"]) for p in con_token] == [{"CLAUDE_CODE_OAUTH_TOKEN", "MODELO"}]
    assert "scripts/revision-ia/revisar.sh" in con_token[0]["run"]


def test_actions_and_claude_code_are_pinned():
    usos = re.findall(r"uses:\s*(\S+)", TEXTO)
    assert usos and all(re.search(r"@[0-9a-f]{40}$", u) for u in usos), usos
    pedido = json.loads((DIR / "package.json").read_text(encoding="utf-8"))["dependencies"]["@anthropic-ai/claude-code"]
    candado = json.loads((DIR / "package-lock.json").read_text(encoding="utf-8"))["packages"]
    assert re.fullmatch(r"\d+\.\d+\.\d+", pedido)
    assert candado["node_modules/@anthropic-ai/claude-code"]["version"] == pedido
    assert "npm ci --prefix scripts/revision-ia" in TEXTO


def _revisar(tmp_path: Path, cuerpo: str, **env: str) -> tuple[int, list[str]]:
    falso = tmp_path / "claude"
    falso.write_text(f"#!/usr/bin/env bash\nprintf '%s\\0' \"$@\" > '{tmp_path}/args'\n{cuerpo}\n", encoding="utf-8")
    falso.chmod(0o755)
    r = subprocess.run(["bash", str(DIR / "revisar.sh"), str(tmp_path / "salida"), str(tmp_path / "errores")],
                       env={"PATH": os.environ["PATH"], "CLAUDE_BIN": str(falso), **env}, timeout=30)
    args = tmp_path / "args"
    return r.returncode, args.read_text(encoding="utf-8").split("\0") if args.exists() else []


def _valor(args: list[str], opcion: str) -> str:
    return args[args.index(opcion) + 1]


@pytest.mark.skipif(os.name == "nt", reason="el revisor corre en Linux")
def test_claude_only_gets_tools_that_read(tmp_path):
    _, args = _revisar(tmp_path, "")
    opciones = {o: _valor(args, o) for o in ("--tools", "--disallowedTools", "--permission-mode", "--setting-sources")}
    assert opciones == {"--tools": "Read,Grep,Glob", "--disallowedTools": "mcp__*", "--permission-mode": "dontAsk",
                        "--setting-sources": ""}
    assert "--strict-mcp-config" in args
    assert not {"--allowedTools", "--add-dir", "--dangerously-skip-permissions"} & set(args)


@pytest.mark.skipif(os.name == "nt", reason="el revisor corre en Linux")
def test_answer_and_errors_go_to_separate_files_and_the_model_is_optional(tmp_path):
    codigo, args = _revisar(tmp_path, "echo '{}'; echo aviso >&2")
    assert codigo == 0 and "--model" not in args
    assert [(tmp_path / f).read_text() for f in ("salida", "errores")] == ["{}\n", "aviso\n"]
    assert json.loads(_valor(args, "--json-schema"))["required"] == ["resumen", "hallazgos", "sin_revisar"]
    assert _valor(_revisar(tmp_path, "", MODELO="uno")[1], "--model") == "uno"


@pytest.mark.skipif(os.name == "nt", reason="el revisor corre en Linux")
def test_a_failure_or_a_timeout_of_claude_is_not_a_success(tmp_path):
    assert _revisar(tmp_path, "exit 3")[0] == 3
    assert _revisar(tmp_path, "sleep 20", LIMITE="1s")[0] == 124


def test_setup_script_allows_exactly_this_workflow_and_its_events():
    """La política que abre pull_request_target es una lista de lo permitido: un evento de más o un comodín en la ruta
    abriría otros flujos; uno de menos dejaría la revisión sin correr."""
    guion = (DIR / "configurar.sh").read_text(encoding="utf-8")
    assert f"flujo={FLUJO}\n" in guion and '"include": ["$flujo"]' in guion
    permitidos = json.loads(re.search(r'"allowed_events": (\[.*?\])', guion)[1])
    assert set(permitidos) == set(EVENTOS)
    assert "environments/revision-ia" in guion and "--env revision-ia" in guion
    assert "protected_branches\": false, \"custom_branch_policies\": true" in guion and "-f name=main" in guion
