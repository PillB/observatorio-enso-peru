"""La sonda semanal con la rama principal protegida (``.github/workflows/probe-sources.yml``).

El paso «Commit» corre de verdad contra un «origin» cuyo hook responde como GitHub a un push a una rama protegida."""

from __future__ import annotations

import os
import re
import shutil
import subprocess
from pathlib import Path

import pytest
import yaml
from test_channels import _log, _probe_commit, _ran, _show

from enso import observatory as obs

ROOT = obs.REPO
MEDIDO = "Update source reachability and registry"
SOLO_ROBOTS = "Robots.txt restrictions from the source probe (the full registry fails the tests)"
GH006 = "error: GH006: Protected branch update failed for refs/heads/main.\nerror: Changes must be made through a pull request."
GH013 = "error: GH013: Repository rule violations found for refs/heads/main.\n- Changes must be made through a pull request."
# Lo que haría tools.registry_restrict: el registro de main con solo las restricciones, y el informe.
RESTRINGE = ("sed 's/\"generated_at\": \"[^\"]*\"/\"generated_at\": \"2026-10-26T09:50:00+00:00\"/' \"$1\""
             " > registry/sources.json && echo '- `https://a.example/feed`: robots.txt no permite la ruta' > \"$3\"")


def _sonda(tmp_path: Path, rechaza: str, veces: int = 99, previa: bool = False, **env):
    """El paso «Commit» con un origin que rechaza ``veces`` pushes a main con el mensaje ``rechaza`` (``pushes`` anota
    cada intento). ``previa``: ya hay en bot/registry-pr/main algo que no desciende de main, como lo de otra semana."""
    tmp_path.mkdir(exist_ok=True)

    def main_cambia(seed: Path):
        with (seed / "n8n" / "nodes" / "fuentes.js").open("a", encoding="utf-8") as f:
            f.write("// cambio en main\n")
        origin = tmp_path / "origin.git"
        if previa:
            for a in (["checkout", "-q", "--orphan", "vieja"], ["commit", "-q", "-m", "otra semana"],
                      ["push", "-q", str(origin), "vieja:bot/registry-pr/main"], ["checkout", "-q", "main"]):
                subprocess.run(["git", *a], cwd=seed, check=True, capture_output=True)
        hook = origin / "hooks" / "update"
        hook.parent.mkdir(exist_ok=True)
        hook.write_text('#!/bin/sh\n[ -n "$RECHAZA" ] && [ "$1" = refs/heads/main ] || exit 0\n'
                        f'echo push >> "{tmp_path}/pushes"\n'
                        f'[ "$(wc -l < "{tmp_path}/pushes")" -le "$VECES" ] || exit 0\n'
                        'echo "$RECHAZA" >&2\nexit 1\n', encoding="utf-8")
        hook.chmod(0o755)

    r, origin, _ = _probe_commit(tmp_path, main_cambia, env={
        "RECHAZA": rechaza, "VECES": str(veces), "GITHUB_SERVER_URL": "https://github.com",
        "GITHUB_REPOSITORY": "o/r", **env})
    salida = tmp_path / "runner" / "output"
    informe = tmp_path / "runner" / "registry-restricted.md"
    return (r, origin, salida.read_text(encoding="utf-8") if salida.exists() else "",
            informe.read_text(encoding="utf-8") if informe.exists() else "")


def _pushes(tmp_path: Path) -> int:
    return len((tmp_path / "pushes").read_text(encoding="utf-8").split())


@pytest.mark.parametrize("rechazo", [GH006, GH013], ids=["protección clásica", "reglas"])
def test_con_main_protegida_la_medicion_queda_lista_para_un_pr(tmp_path, rechazo):
    r, origin, salida, informe = _sonda(tmp_path, rechazo, previa=True, RESTRICT_DO=RESTRINGE)
    assert r.returncode == 0, r.stdout[-2000:] + r.stderr[-2000:]
    assert salida.splitlines() == ["pr=bot/registry-pr/main"]
    # La medición entera, sobre el main de ahora, en lugar de la de otra semana.
    assert _log(origin, "bot/registry-pr/main")[:3] == [MEDIDO, "cambio en main", "inicio"]
    assert "2026-10-26T09:40:00" in _show(origin, "bot/registry-pr/main", "registry/sources.json")
    assert _log(origin)[0] == "cambio en main"
    # Sin reintentos: cada uno repetiría las pruebas del registro.
    assert _pushes(tmp_path) == 1 and _ran(tmp_path) == ["gate", "restrict"]
    assert "robots.txt no permite la ruta" in informe


def test_un_push_que_choca_con_otro_se_reintenta_y_llega_a_main(tmp_path):
    r, origin, salida, _ = _sonda(tmp_path, "error: cannot lock ref 'refs/heads/main'", veces=1)
    assert r.returncode == 0, r.stdout[-2000:] + r.stderr[-2000:]
    assert _pushes(tmp_path) == 2 and _log(origin)[0] == MEDIDO
    assert salida == "" and _log(origin, "bot/registry-pr/main") == [""]


def test_un_rechazo_con_otro_mensaje_tampoco_pierde_la_medicion(tmp_path):
    """Si GitHub cambia el texto, se reintenta como siempre y al final queda la rama, no una corrida roja sin nada."""
    r, origin, salida, _ = _sonda(tmp_path, "error: push declined")
    assert r.returncode == 0, r.stdout[-2000:] + r.stderr[-2000:]
    assert _pushes(tmp_path) == 3 and salida.splitlines() == ["pr=bot/registry-pr/main"]
    assert _log(origin, "bot/registry-pr/main")[0] == MEDIDO


def test_si_tampoco_se_puede_escribir_la_rama_la_corrida_falla(tmp_path):
    hook_cerrado = "error: GH006"
    (tmp_path / "bin2").mkdir()
    git = shutil.which("git")
    (tmp_path / "bin2" / "git").write_text(
        f'#!/bin/sh\ncase "$*" in *bot/registry-pr*) exit 1 ;; esac\nexec {git} "$@"\n', encoding="utf-8")
    (tmp_path / "bin2" / "git").chmod(0o755)
    ruta = f"{tmp_path / 'bin2'}{os.pathsep}{os.environ['PATH']}"
    r, _, salida, _ = _sonda(tmp_path / "pasa", hook_cerrado, PATH=ruta)
    assert r.returncode == 1 and salida == ""
    r, _, salida, informe = _sonda(tmp_path / "no-pasa", hook_cerrado, PATH=ruta, GATE="failure", RESTRICT_DO=RESTRINGE)
    assert r.returncode == 1 and "pr=" not in salida
    assert "hay que hacerlo a mano" in informe and "abrir el PR" not in informe


def test_con_las_pruebas_en_rojo_el_pr_lleva_solo_las_restricciones(tmp_path):
    r, origin, salida, informe = _sonda(tmp_path, GH006, GATE="failure", RESTRICT_DO=RESTRINGE)
    assert r.returncode == 1
    assert salida.splitlines() == ["gate=failure", "pr=bot/registry-pr/main"]
    assert _log(origin, "bot/registry-pr/main")[:2] == [SOLO_ROBOTS, "cambio en main"]
    assert "2026-10-26T09:50:00" in _show(origin, "bot/registry-pr/main", "registry/sources.json")
    assert "2026-10-26T09:40:00" in _show(origin, "bot/registry/main", "registry/sources.json")
    assert _log(origin)[0] == "cambio en main"
    assert "robots.txt no permite la ruta" in informe
    assert "(https://github.com/o/r/compare/main...bot/registry-pr/main?quick_pull=1)" in informe
    assert "Se escribieron en la rama principal" not in informe


def test_el_flujo_pide_el_pr_sin_permisos_nuevos():
    """El permiso para abrir PR también deja aprobarlos: con él, la aprobación que pide la protección no protegería."""
    wf = yaml.safe_load((ROOT / ".github/workflows/probe-sources.yml").read_text(encoding="utf-8"))
    assert wf["permissions"] == {"contents": "write", "issues": "write"}
    assert "permissions" not in wf["jobs"]["probe"]
    pasos = wf["jobs"]["probe"]["steps"]
    pide = next(p for p in pasos if "registry-pr.cjs" in str(p.get("with")))
    assert pasos.index(pide) > next(i for i, p in enumerate(pasos) if p.get("id") == "commit")
    assert pide["if"].startswith("success() && github.ref_name ==")
    assert pide["env"] == {"PR_BRANCH": "${{ steps.commit.outputs.pr }}"}


def test_el_issue_del_pr_con_node():
    node = shutil.which("node")
    if not node:
        if os.environ.get("CI"):
            pytest.fail("la prueba del issue del registro necesita Node")
        pytest.skip("requiere Node")
    r = subprocess.run([node, "--test", "--test-reporter=tap", str(Path(__file__).parent / "js/registry-pr.test.mjs")],
                       capture_output=True, text=True, timeout=60)
    assert r.returncode == 0, r.stdout[-4000:]
    assert re.search(r"^# pass [1-9]", r.stdout, re.M) and "# fail 0" in r.stdout
