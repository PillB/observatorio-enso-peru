"""La sonda semanal con la rama principal protegida (``.github/workflows/probe-sources.yml``).

El paso «Commit» corre de verdad contra un «origin» cuyo hook responde como GitHub a un push a una rama protegida."""

from __future__ import annotations

import json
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

    r, origin, _ = _probe_commit(tmp_path, main_cambia, env={"RECHAZA": rechaza, "VECES": str(veces), **env})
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
    """Si GitHub cambia el texto, se reintenta como siempre y al final queda la rama, no una corrida roja sin nada;
    tampoco si falla la lista de lo que restringe robots.txt, que lo dice."""
    r, origin, salida, _ = _sonda(tmp_path, "error: push declined", RESTRICT_DO="exit 1")
    assert r.returncode == 0, r.stdout[-2000:] + r.stderr[-2000:]
    assert "::warning::No se pudo listar" in r.stdout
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
    assert "hay que hacerlo a mano" in informe


def test_con_las_pruebas_en_rojo_el_pr_lleva_solo_las_restricciones(tmp_path):
    r, origin, salida, informe = _sonda(tmp_path, GH006, GATE="failure", RESTRICT_DO=RESTRINGE)
    assert r.returncode == 1
    assert salida.splitlines() == ["gate=failure", "pr=bot/registry-pr/main"]
    assert _log(origin, "bot/registry-pr/main")[:2] == [SOLO_ROBOTS, "cambio en main"]
    assert "2026-10-26T09:50:00" in _show(origin, "bot/registry-pr/main", "registry/sources.json")
    assert "2026-10-26T09:40:00" in _show(origin, "bot/registry/main", "registry/sources.json")
    assert _log(origin)[0] == "cambio en main"
    assert "robots.txt no permite la ruta" in informe
    assert "Se escribieron" not in informe and "No se pudieron escribir" not in informe


def test_el_flujo_pide_el_pr_sin_permisos_nuevos():
    """El permiso para abrir PR también deja aprobarlos: con él, la aprobación que pide la protección no protegería."""
    wf = yaml.safe_load((ROOT / ".github/workflows/probe-sources.yml").read_text(encoding="utf-8"))
    assert wf["permissions"] == {"contents": "read"}
    assert wf["jobs"]["probe"]["permissions"] == {"contents": "write", "issues": "write"}
    pasos = wf["jobs"]["probe"]["steps"]
    pide = _paso("Ask for the pull request when main did not take the push")
    assert pasos.index(pide) > next(i for i, p in enumerate(pasos) if p.get("id") == "commit")
    # También con las pruebas en rojo, si la rama lleva las restricciones: ese paso «Commit» termina mal.
    assert pide["if"] == ("always() && (steps.commit.outcome == 'success' || steps.commit.outputs.pr != '') && "
                          "github.ref_name == (github.event.repository.default_branch || 'main')")
    assert pide["env"] == {"PR_BRANCH": "${{ steps.commit.outputs.pr }}", "GATE": "${{ steps.commit.outputs.gate }}"}


# Corre el script de un paso de actions/github-script tal como está en el flujo, con un `github` de mentira que
# devuelve los issues abiertos con ``marcas`` y anota lo que se escribe.
ARNES = """
const { script, marcas } = JSON.parse(require('fs').readFileSync(0, 'utf8'));
const textos = [];
const anota = async (p) => { if (p.body) textos.push(p.body); return { data: { number: 50 } }; };
const issues = { create: anota, createComment: anota, update: anota,
  listForRepo: async () => ({ data: marcas.map((m, i) => ({ number: i + 1, body: `<!-- enso-fp:${m} -->` })) }) };
const context = { repo: { owner: 'o', repo: 'r' }, ref: 'refs/heads/main', serverUrl: 'https://github.com', runId: 9 };
const AsyncFunction = (async () => {}).constructor;
new AsyncFunction('github', 'context', 'core', 'require', script)({ rest: { issues } }, context, { warning() {} },
  (m) => require(m.startsWith('./') ? process.cwd() + m.slice(1) : m))
  .then(() => console.log(JSON.stringify(textos)), (e) => { console.error(e); process.exit(1); });
"""


def _paso(nombre: str) -> dict:
    wf = yaml.safe_load((ROOT / ".github/workflows/probe-sources.yml").read_text(encoding="utf-8"))
    return next(p for p in wf["jobs"]["probe"]["steps"] if p.get("name") == nombre)


def _corre_script(tmp_path: Path, nombre: str, marcas=(), lista: str = "", **env) -> list[str]:
    if lista:
        (tmp_path / "registry-restricted.md").write_text(lista, encoding="utf-8")
    r = subprocess.run([_node(), "-e", ARNES], cwd=ROOT, capture_output=True, text=True, timeout=60,
                       input=json.dumps({"script": _paso(nombre)["with"]["script"], "marcas": list(marcas)}),
                       env={**os.environ, "RUNNER_TEMP": str(tmp_path), "PR_BRANCH": "", "GATE": "", **env})
    assert r.returncode == 0, r.stderr[-3000:]
    return json.loads(r.stdout)


RAMA_PR = {"PR_BRANCH": "bot/registry-pr/main"}


def test_el_issue_de_las_pruebas_dice_donde_quedaron_las_restricciones(tmp_path):
    """O están en main o esperan el PR: el issue nunca dice las dos cosas."""
    paso = "Open an issue when the new registry fails the tests"
    [en_main] = _corre_script(tmp_path, paso, lista="- a.example")
    [en_pr] = _corre_script(tmp_path, paso, lista="- a.example", **RAMA_PR)
    [otra_vez] = _corre_script(tmp_path, paso, ["registry-gate"], "- a.example", **RAMA_PR)
    dicen = [("salvo lo que la medición restringe" in t, "esperan el PR" in t) for t in (en_main, en_pr, otra_vez)]
    assert dicen == [(True, False), (False, True), (False, True)]


def test_los_pasos_que_cierran_y_piden_usan_la_rama_del_pr(tmp_path):
    cierra, pide = ("Close the registry issue after a registry that passes",
                    "Ask for the pull request when main did not take the push")
    assert "está en la rama principal" in _corre_script(tmp_path, cierra, ["registry-gate"])[0]
    assert "espera un PR desde `bot/registry-pr/main`" in _corre_script(tmp_path, cierra, ["registry-gate"], **RAMA_PR)[0]
    assert _corre_script(tmp_path, pide) == []
    assert "que pasa las pruebas" in _corre_script(tmp_path, pide, **RAMA_PR)[-1]
    assert "lleva solo lo que" in _corre_script(tmp_path, pide, GATE="failure", **RAMA_PR)[-1]


def _node() -> str:
    node = shutil.which("node")
    if not node:
        if os.environ.get("CI"):
            pytest.fail("la prueba del issue del registro necesita Node")
        pytest.skip("requiere Node")
    return node


def test_el_issue_del_pr_con_node():
    r = subprocess.run([_node(), "--test", "--test-reporter=tap", str(Path(__file__).parent / "js/registry-pr.test.mjs")],
                       capture_output=True, text=True, timeout=60)
    assert r.returncode == 0, r.stdout[-4000:]
    assert re.search(r"^# pass [1-9]", r.stdout, re.M) and "# fail 0" in r.stdout
