"""docs/process/REVIEW_ROLES.md sigue siendo una política que se puede aplicar.

El documento reparte quién decide, quién veta y quién hace en cada puerta, y qué archivos llaman a qué rol. Si una
puerta queda con dos decisores, un veto sin alcance o una ruta que ya no existe, nadie lo nota al leerlo: aquí falla.
También se revisan los equipos rojos de decisiones (``docs/process/``) y que cada compensación que citan esté en
``docs/TRADEOFFS.md``. Cada regla tiene un ejemplo bueno y uno malo escritos a mano; el lector no usa código del proyecto.
"""
from __future__ import annotations

import hashlib
import os
import re
import subprocess
from functools import cache

import pytest
from conftest import ROOT

# Documentos de trabajo: corren en cada PR (ci.yml) y no frenan la publicación (observatory.yml).
pytestmark = pytest.mark.proceso

REPO = ROOT.parent
DOC = (REPO / "docs/process/REVIEW_ROLES.md").read_text(encoding="utf-8")
#: Las compensaciones hasta el 28-12-2026 y, desde ahí, las de cada ronda en su archivo.
LEDGER = "\n".join(p.read_text(encoding="utf-8") for p in [REPO / "docs/TRADEOFFS.md", *sorted((REPO / "docs/rondas").glob("*.md"))])
FIELDS = ["Mandate", "Activates on", "Input level", "Veto scope", "Escalation"]
LEVELS = set("DVASCP-")
AUTHOR = "DEV"
STANDING = {"OWN", "ARC", AUTHOR}  # los tres que existen siempre: no son especialistas
CORE_GATES = {"G0", "G0b", "G1", "G1b", "G3a", "G3b", "G5b", "G6", "G7", "G8", "G9", "G10"}
PROMPT = ("1.5", "cc4d6937f6b1")  # versión y huella del texto de la sección 8, sin contar espacios
ROLE_GATES = {"ADV": "G2", "UXA": "G4", "DSV": "G5"}  # la puerta que existe si existe el rol


# ------------------------------------------------------------------------------------------------ lectura del documento

def section(md: str, heading: str) -> str:
    m = re.search(rf"^## (?:\d+\. )?{heading}", md, re.M)
    if not m:
        return ""
    rest = md[m.start() + 1:]
    end = rest.find("\n## ")
    return rest if end < 0 else rest[:end]


def rows(text: str) -> list[list[str]]:
    lines = [x for x in text.splitlines() if x.startswith("|") and not re.fullmatch(r"\|[-| :]+\|", x)]
    return [[c.strip() for c in x.strip("|").split("|")] for x in lines]


def parse_roles(md: str) -> dict[str, dict[str, str]]:
    blocks = section(md, "Roles").split("\n### ")[1:]
    return {b.split()[0]: dict(re.findall(r"^- \*\*([^:*]+):\*\* (.+)$", b, re.M)) for b in blocks}


def parse_matrix(md: str) -> tuple[list[str], list[tuple[str, list[str]]]]:
    """La primera tabla de la sección: las siguientes explican la matriz."""
    head, _, body = section(md, "Gates").partition("| Gate |")
    if not body:
        return [], []
    table = rows(("| Gate |" + body).split("\n\n")[0])
    return table[0][1:], [(r[0], r[1:]) for r in table[1:]]


def trigger_rows(md: str) -> list[list[str]]:
    return rows(section(md, "Triggers"))[1:]


def trigger_paths(md: str) -> list[str]:
    return [p for r in trigger_rows(md) for p in re.findall(r"`([^`]+)`", r[0])]


# --------------------------------------------------------------------------------------------------------- las reglas

def _gate_problems(gate: str, cells: list[str], width: int) -> list[str]:
    out = [f"{gate}: bad level {c!r}" for c in cells if c not in LEVELS]
    if len(cells) != width:
        out.append(f"{gate}: {len(cells)} cells for {width} columns")
    if cells.count("D") != 1:
        out.append(f"{gate}: {cells.count('D')} deciders, need exactly 1")
    return out


def _cell_problems(gate: str, col: str, cell: str, roles: dict) -> list[str]:
    out = []
    scope = roles.get(col, {}).get("Veto scope", "none")
    if cell == "V" and scope.lower().startswith("none"):
        out.append(f"{gate}: {col} vetoes with no scope")
    if col == AUTHOR and cell in {"D", "V", "A"}:
        out.append(f"{gate}: the author holds {cell}")
    return out


def matrix_problems(md: str) -> list[str]:
    roles, (cols, gates) = parse_roles(md), parse_matrix(md)
    out = [f"column {c} has no role block" for c in cols if c not in roles]
    for gate, cells in gates:
        out += _gate_problems(gate, cells, len(cols))
        for col, cell in zip(cols, cells):
            out += _cell_problems(gate, col, cell, roles)
    return out


def role_problems(md: str) -> list[str]:
    return [f"{rid}: missing {f}" for rid, fields in parse_roles(md).items() for f in FIELDS if f not in fields]


def vague_scopes(md: str) -> list[str]:
    """Un veto se puede comprobar si su alcance trae cláusulas, (1), (2)… o (a), (b)…; «lo que sea inseguro» no lo es."""
    scopes = {r: f.get("Veto scope", "none") for r, f in parse_roles(md).items()}
    return [r for r, s in scopes.items() if not s.lower().startswith("none") and not re.search(r"\(1\).+\(2\)|\(a\).+\(b\)", s)]


@cache
def _files(pattern: str) -> frozenset[str]:
    return frozenset(str(p.relative_to(REPO)) for p in REPO.glob(pattern))


def roles_for(md: str, path: str) -> set[str]:
    """Los roles que llama un archivo: los de todas las filas cuyas rutas lo cubren."""
    hit = [r for r in trigger_rows(md) if any(path in _files(p) for p in re.findall(r"`([^`]+)`", r[0]))]
    return {w for r in hit for w in re.findall(r"\b[A-Z]{3}\b", r[1])}


def idle_specialists(md: str) -> list[str]:
    """Un especialista que solo opina pierde siempre: cada uno decide o veta en alguna puerta (salvo si está dormido)."""
    roles, (cols, gates) = parse_roles(md), parse_matrix(md)
    held = {c: {cells[i] for _, cells in gates if i < len(cells)} for i, c in enumerate(cols)}
    awake = [r for r, f in roles.items() if r not in STANDING and not f.get("Activates on", "").startswith("Dormant until")]
    return [r for r in awake if not held.get(r, set()) & {"D", "V"}]


def _held(md: str, role: str) -> set[tuple[str, str]]:
    """Las puertas donde un rol decide, veta, aprueba o vigila según la matriz: ``{("D", "G6"), …}``."""
    cols, gates = parse_matrix(md)
    return {(c, g.split()[0]) for g, cells in gates for col, c in zip(cols, cells) if col == role and c in set("DVAS")}


def _claimed(level: str) -> set[tuple[str, str]]:
    """Las que dice su línea «Input level»: «D at G6 and G9; V at G8; A at G1.»"""
    parts = [re.match(r"\s*([DVAS]) at (.+)", x) for x in level.split(";")]
    return {(m[1], g) for m in parts if m for g in re.findall(r"G\d+[ab]?", m[2])}


def level_problems(md: str) -> list[str]:
    return [f"{r}: block and matrix differ on {sorted(_claimed(f.get('Input level', '')) ^ _held(md, r))}"
            for r, f in parse_roles(md).items() if _claimed(f.get("Input level", "")) != _held(md, r)]


def missing_gates(md: str) -> set[str]:
    have = {gate.split()[0] for gate, _ in parse_matrix(md)[1]}
    return (CORE_GATES | {g for r, g in ROLE_GATES.items() if r in parse_roles(md)}) - have


def unknown_trigger_roles(md: str) -> set[str]:
    return {w for r in trigger_rows(md) for w in re.findall(r"\b[A-Z]{3}\b", r[1])} - set(parse_roles(md))


GOOD = """## 3. Roles
### AAA — One
- **Mandate:** m
- **Activates on:** a
- **Input level:** D at G1.
- **Veto scope:** none.
- **Escalation:** e
### BBB — Two
- **Mandate:** m
- **Activates on:** a
- **Input level:** V at G1.
- **Veto scope:** any claim without held-out data.
- **Escalation:** e
## 4. Gates and the decision matrix
| Gate | AAA | BBB |
|---|---|---|
| G1 x | D | V |

| Another | table |
|---|---|
| not | a gate |
## 5. Triggers
| Trigger | Roles |
|---|---|
| `no/such/file.zzz`, `python/pytest.ini` | BBB |
| any new thing | AAA |
## 6. Next
"""
ROW = "| G1 x | D | V |"


def test_fixture_good_has_no_problems():
    assert matrix_problems(GOOD) == [] and role_problems(GOOD) == []
    assert idle_specialists(GOOD) == [] and unknown_trigger_roles(GOOD) == set()


@pytest.mark.parametrize("old, new, problem", [
    (ROW, "| G1 x | D | D |", "2 deciders"),
    (ROW, "| G1 x | C | V |", "0 deciders"),
    (ROW, "| G1 x | V | D |", "AAA vetoes with no scope"),
    (ROW, "| G1 x | D | X |", "bad level 'X'"),
    (ROW, "| G1 x | D |", "1 cells for 2 columns"),
    ("| Gate | AAA | BBB |", "| Gate | AAA | ZZZ |", "ZZZ has no role block"),
])
def test_fixture_each_matrix_rule_is_caught(old, new, problem):
    assert problem in " ".join(matrix_problems(GOOD.replace(old, new)))


@pytest.mark.parametrize("level", ["D", "V", "A"])
def test_fixture_the_author_never_decides_vetoes_or_approves(level):
    author = GOOD.replace("BBB", AUTHOR).replace(ROW, f"| G1 x | C | {level} |")
    assert f"the author holds {level}" in " ".join(matrix_problems(author))
    assert "the author holds" not in " ".join(matrix_problems(author.replace(f"| C | {level} |", "| D | P |")))


@pytest.mark.parametrize("field", ["Mandate", "Activates on", "Input level", "Veto scope", "Escalation"])
def test_fixture_each_missing_field_is_caught(field):
    first = re.sub(rf"- \*\*{field}:\*\* .*\n", "", GOOD, count=1)
    assert role_problems(first) == [f"AAA: missing {field}"]


def test_fixture_a_specialist_that_only_advises_and_an_unknown_trigger_role_are_caught():
    assert idle_specialists(GOOD.replace(ROW, "| G1 x | D | C |")) == ["BBB"]
    dormant = GOOD.replace(ROW, "| G1 x | D | - |").replace("- **Activates on:** a", "- **Activates on:** Dormant until x")
    assert idle_specialists(dormant) == []
    assert unknown_trigger_roles(GOOD.replace("| BBB |\n| any", "| QQQ |\n| any")) == {"QQQ"}
    assert "G7" in missing_gates(GOOD)


def test_fixture_a_veto_scope_nobody_can_check_is_caught():
    assert vague_scopes(GOOD) == ["BBB"]
    assert vague_scopes(GOOD.replace("any claim without held-out data.", "(1) a claim without held-out data; (2) a leak.")) == []


def test_fixture_the_roles_a_file_calls_are_the_ones_of_every_row_that_covers_it():
    more = GOOD.replace("| any new thing", "| `python/*.ini`, `docs/**/*.md` | AAA |\n| any new thing")
    assert roles_for(more, "python/pytest.ini") == {"AAA", "BBB"}
    assert roles_for(more, "docs/process/REVIEW_ROLES.md") == {"AAA"}
    assert roles_for(more, "python/enso/severity.py") == set()


def test_fixture_a_role_block_that_disagrees_with_the_matrix_is_caught():
    assert level_problems(GOOD) == []
    assert level_problems(GOOD.replace("D at G1.", "D at G1 and G3a.")) == ["AAA: block and matrix differ on [('D', 'G3a')]"]
    assert level_problems(GOOD.replace("V at G1.", "V at G1; A at G2.")) == ["BBB: block and matrix differ on [('A', 'G2')]"]
    assert level_problems(GOOD.replace(ROW, "| G1 x | D | A |")) == ["BBB: block and matrix differ on [('A', 'G1'), ('V', 'G1')]"]


def test_fixture_trigger_paths_are_read_and_a_dead_one_is_seen():
    assert trigger_paths(GOOD) == ["no/such/file.zzz", "python/pytest.ini"]
    assert [p for p in trigger_paths(GOOD) if not list(REPO.glob(p))] == ["no/such/file.zzz"]


# ------------------------------------------------------------------------------------------------- el documento de verdad

def test_doc_matrix_and_roles():
    assert len(parse_matrix(DOC)[1]) >= 5, "gate matrix did not parse"
    assert STANDING <= set(parse_roles(DOC))
    assert matrix_problems(DOC) == []
    assert role_problems(DOC) == []
    assert idle_specialists(DOC) == []
    assert vague_scopes(DOC) == []


@pytest.mark.parametrize("path, needed", [
    ("python/enso/severity.py", {"DOM", "ADV", "QRE"}),
    ("python/enso/zonas.py", {"DOM", "ADV"}),
    ("python/enso/freshness.py", {"DOM", "ADV"}),
    ("python/enso/registry.py", {"DOM", "DSV"}),
    ("python/enso/fetch.py", {"SEC", "DOM"}),
    ("python/enso/reports.py", {"SEC", "PRL"}),
    ("python/tools/tablero_cuentas.py", {"SEC", "PRL"}),
    ("public/tablero/index.html", {"SEC", "PRL", "UXA"}),
    ("scripts/revision-ia/instrucciones.md", {"SEC", "ADV", "PRL"}),
    ("python/enso/tablero/ext_senamhi.py", {"DOM", "DSV"}),
    ("public/assets/js/tablero/reglas.js", {"DOM", "UXA"}),
    ("docs/tablero/contrato/interno.schema.json", {"SEC", "PRL"}),
    ("python/enso/observatory.py", {"DOM", "ARC"}),
    ("python/enso/geo_overrides.py", {"ADV", "PRL"}),
    ("public/assets/js/alertmap.js", {"DOM", "ADV", "UXA"}),
    ("collector/instalar.sh", {"SEC", "PRL"}),
    ("public/assets/js/boletin.js", {"PRL", "ADV"}),
    ("public/assets/js/lib/dom.js", {"SEC", "ADV"}),
    ("functions/api/boletin/[[path]].js", {"SEC", "PRL"}),
    ("public/admin/admin.js", {"QRE", "SEC", "PRL"}),
    (".github/workflows/observatory.yml", {"SEC", "QRE"}),
    ("scripts/review/verdict.mjs", {"SEC", "QRE", "ARC"}),
    ("AGENT.md", {"SEC", "QRE", "ARC"}),
    ("AGENTS.md", {"SEC", "QRE", "ARC"}),
    ("CLAUDE.md", {"SEC", "QRE", "ARC"}),
    ("docs/process/REVIEW_ROLES.md", {"SEC", "QRE", "ARC"}),
])
def test_doc_critical_files_call_the_roles_that_can_stop_them(path, needed):
    """Escrito a mano: borrar la fila de uno de estos archivos en la sección 5 no pasa sin que falle algo."""
    assert (REPO / path).is_file(), path
    assert needed <= roles_for(DOC, path), (path, roles_for(DOC, path))


NOT_ROUTED = re.compile(r"^(python/tests|docs)/|\.md$|^LICENSE$")


# Nada del git de quien corre la prueba: los equipos de GitHub no tienen identidad, y GIT_DIR apuntaría a otro repositorio.
GIT_ENV = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")} | {
    "GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_NOSYSTEM": "1", "GIT_AUTHOR_NAME": "x", "GIT_AUTHOR_EMAIL": "x@example.org",
    "GIT_COMMITTER_NAME": "x", "GIT_COMMITTER_EMAIL": "x@example.org"}


def _git(*args, cwd=REPO, ok=(0,)):
    done = subprocess.run(["git", *args], cwd=cwd, env=None if cwd == REPO else GIT_ENV, capture_output=True, text=True)
    assert done.returncode in ok, (args, done.returncode, done.stderr)
    return done.stdout


def test_doc_every_file_calls_someone_besides_quality():
    """Al unir el tablero, sus lectores quedaron sin rol de dominio ni de datos y nada falló. Una carpeta nueva falla aquí."""
    files = [f for f in _git("ls-files", "-z").split("\0") if f and not NOT_ROUTED.search(f)]
    assert len(files) > 400, files
    alone = [f for f in files if roles_for(DOC, f) <= {"QRE"}]
    assert alone == [], f"Agregue cada ruta a la fila que le toque en la sección 5 de docs/process/REVIEW_ROLES.md: {alone}"


@pytest.mark.parametrize("name", ["public/_worker.js", "public/_headers", "public/_redirects", "public/_routes.json", "wrangler.toml",
                                  "public/_worker.js/index.js"])
def test_doc_files_that_can_switch_off_the_server_code_call_security(name, tmp_path):
    """Hoy no existe ninguno. `_worker.js` apaga `functions/`, con sus permisos: la fila que lo cubra tiene que llamar a SEC."""
    (tmp_path / name).parent.mkdir(parents=True, exist_ok=True)
    (tmp_path / name).touch()  # el mismo «glob» que reparte los archivos de verdad: `match` lee «**» de otra manera
    called = {role for paths, roles in trigger_rows(DOC) if any(tmp_path / name in tmp_path.glob(p) for p in re.findall(r"`([^`]+)`", paths))
              for role in re.findall(r"\b[A-Z]{3}\b", roles)}
    assert called <= {"QRE"} or "SEC" in called, called


def test_doc_command_for_a_later_review_hides_nothing_of_the_pull_request(tmp_path):
    """La primera orden escondía una rama unida que no era `main` y los conflictos resueltos a mano. Se corre la del documento."""
    command = re.search(r"`git (log [^`]*<reviewed-sha>[^`]*)`", " ".join(section(DOC, "AI reviewers").split()))[1]

    def commit(name, text, *merge):
        if merge:
            _git("merge", "-q", "--no-commit", *merge, cwd=tmp_path, ok=(0, 1))  # 1: hay un conflicto, que se resuelve abajo
        (tmp_path / name).write_text(text + "\n", encoding="utf-8")
        _git("add", "-A", cwd=tmp_path)
        _git("commit", "-qm", text, cwd=tmp_path)

    _git("init", "-q", "-b", "main", cwd=tmp_path)
    commit("a", "base")
    _git("switch", "-qc", "pr", cwd=tmp_path)
    commit("a", "revisado")
    reviewed = _git("rev-parse", "HEAD", cwd=tmp_path).strip()
    _git("switch", "-qc", "lateral", cwd=tmp_path)
    commit("b", "de-otra-rama")
    _git("switch", "-q", "main", cwd=tmp_path)
    commit("a", "solo-de-main")
    commit("c", "tambien-de-main")
    _git("update-ref", "refs/remotes/origin/main", "main", cwd=tmp_path)
    _git("switch", "-q", "pr", cwd=tmp_path)
    commit("d", "propio", "--no-ff", "lateral")
    commit("a", "resuelto-a-mano", "main")

    shown = _git(*command.replace("<reviewed-sha>", reviewed).split(), cwd=tmp_path)
    added = {line[1:] for line in shown.splitlines() if re.match(r"\+[^+]", line)}
    assert added == {"de-otra-rama", "propio", "resuelto-a-mano"}


def test_only_the_process_documents_are_left_out_of_the_publication():
    """Corren en cada PR: los documentos de trabajo y las dos pruebas de cómo está escrito el código (``test_cortes.py`` y
    ``test_robots_gobierno.py``). La lista va a mano: la marca puesta en una prueba de datos la sacaría de la suite que corre
    sobre lo publicado."""
    marked = {p.name for p in (REPO / "python/tests").glob("**/*.py") if re.search(r'^[^#"\n]*mark\.proceso', p.read_text(encoding="utf-8"), re.M)}
    assert marked == {"test_agent_md.py", "test_cortes.py", "test_ensayo_union.py", "test_guia_equipos.py", "test_review_roles.py", "test_review_verdict.py", "test_robots_gobierno.py",
                      "test_rondas_registradas.py"}


@pytest.mark.parametrize("path, command", [
    ("workflows/ci.yml", 'run: python -m pytest -q -n auto --dist worksteal -m "not browser" --durations=30'),
    ("workflows/observatory.yml", 'run: python -m pytest -q -n auto --dist worksteal -m "nucleo and not browser"'),
    ("workflows/pruebas-del-sitio.yml", 'run: python -m pytest -q -n auto --dist worksteal -m "not browser and not proceso"'
                                        ' --junitxml=test-results/unitarias.xml'),
    ("scripts/registry-gate.sh", '(cd python && python -m tools.build_registry --check && python -m pytest -q -p no:cacheprovider'
                                 ' -n auto --dist worksteal -m "not browser and not proceso")'),
])
def test_the_command_that_runs_before_publishing_changes_only_on_purpose(path, command):
    """La línea entera, a mano. Leer solo una parte ya dejó pasar tres veces un `--ignore` o un `-k`: publicar sin probar."""
    lines = [line.strip() for line in (REPO / ".github" / path).read_text(encoding="utf-8").splitlines()]
    assert [line for line in lines if "not browser" in line and not line.startswith("#")] == [command]


def test_doc_input_levels_match_the_matrix():
    assert level_problems(DOC) == []


def test_doc_keeps_every_required_gate_once():
    ids = [gate.split()[0] for gate, _ in parse_matrix(DOC)[1]]
    assert missing_gates(DOC) == set()
    assert len(ids) == len(set(ids)), f"puertas repetidas: {ids}"


def test_doc_trigger_paths_exist():
    paths = trigger_paths(DOC)
    assert len(paths) >= 20, f"no trigger paths parsed: {paths}"
    dead = [p for p in paths if not next(iter(REPO.glob(p)), None)]
    assert dead == [], f"stale trigger paths: {dead}"
    assert unknown_trigger_roles(DOC) == set()


def test_doc_reviewer_prompt_carries_one_version():
    """El número de versión de la sección 8, el de la ficha, el que copia el revisor y el del comando son el mismo."""
    text = section(DOC, "Reusable reviewer prompt")
    stated = re.findall(r"\*\*Prompt version:\*\* (\d+\.\d+)", text)
    copied = [re.findall(p, text, re.M) for p in (r"^- prompt version: (\S+)$", r"^prompt-version: (\S+)$", r"--prompt-version (\S+)")]
    assert len(stated) == 1 and copied == [stated] * 3, (stated, copied)


def test_doc_reviewer_prompt_does_not_change_without_a_new_version():
    """Ya pasó: cambió una línea y dos pasadas quedaron registradas con el mismo número. Aquí la huella exacta es lo que hace falta:
    cualquier palabra cambia lo que hace quien revisa. Los espacios y el propio número no cuentan."""
    text = section(DOC, "Reusable reviewer prompt")
    prompt = re.search(r"^````text\n(.+?)^````$", text, re.M | re.S)[1]
    version = re.search(r"\*\*Prompt version:\*\* (\d+\.\d+)", text)[1]
    words = " ".join(prompt.replace(version, "").split())
    now = (version, hashlib.sha256(words.encode()).hexdigest()[:12])
    assert now[1] == PROMPT[1] or version != PROMPT[0], "cambió el texto de la sección 8 y sigue con el mismo número: suba «Prompt version»"
    assert now == PROMPT, f"si subió el número a propósito, anote aquí PROMPT = {now}"


# ------------------------------------------------------------------------------------- equipo rojo de cada decisión

_RESOLUTION = re.compile(r"\S.*(?:Fixed|Does not apply|Trade-off T\d+|Gap): \S")


def red_team_problems(md: str) -> list[str]:
    """Cada ``### D<n>`` de una sección «Decision red team» trae cinco puntos numerados, cada uno con su resolución."""
    out = []
    for block in section(md, "Decision red team").split("\n### ")[1:]:
        name = block.split()[0]
        items = re.findall(r"^\d+\. (.+)$", block, re.M)
        if len(items) < 5:
            out.append(f"{name}: {len(items)} items, need 5")
        out += [f"{name}.{i}: no resolution label" for i, item in enumerate(items, 1) if not _RESOLUTION.search(item)]
    return out


def ledger_ids(md: str) -> list[str]:
    return re.findall(r"^\| (T\d+) \|", md, re.M)


ITEMS = ["1. a. Fixed: test x.", "2. b. Does not apply: because y.", "3. c. Trade-off T7: we lose z.",
         "4. d. Gap: nobody measured it.", "5. e. Fixed: rule 2."]
RED = "## 10. Decision red team\n### D1 — Roster\n" + "\n".join(ITEMS) + "\n"


def test_fixture_decision_red_team_rules():
    assert red_team_problems(RED) == []
    assert red_team_problems(RED.replace("## 10. ", "## ").replace(ITEMS[4], "")) == ["D1: 4 items, need 5"]
    assert red_team_problems(RED.replace(ITEMS[4], "")) == ["D1: 4 items, need 5"]
    for bare in ("5. e. test", "5. e. Fixed", "5. e. Fixed:", "5. e. Trade-off: we lose z.", "5. Fixed: rule 2."):
        assert red_team_problems(RED.replace(ITEMS[4], bare)) == ["D1.5: no resolution label"], bare


def test_every_decision_red_team_in_docs_process_is_complete():
    docs = sorted((REPO / "docs/process").glob("*.md"))
    found = {p.name: section(p.read_text(encoding="utf-8"), "Decision red team").count("\n### D") for p in docs}
    assert found.get("REVIEW_ROLES.md", 0) >= 4, found
    assert [f"{p.name} {x}" for p in docs for x in red_team_problems(p.read_text(encoding="utf-8"))] == []


def test_every_trade_off_cited_is_in_the_ledger_once():
    ids = ledger_ids(LEDGER)
    assert ledger_ids("| T1 | x |\n|---|\n| T12 | y |\nT3") == ["T1", "T12"]
    assert len(ids) == len(set(ids)), f"números de compensación repetidos: {sorted(i for i in set(ids) if ids.count(i) > 1)}"
    cited = set(re.findall(r"\bT\d+\b", DOC))
    assert cited and cited <= set(ids), f"compensaciones citadas que no están en docs/TRADEOFFS.md ni en docs/rondas: {cited - set(ids)}"


def test_ningun_archivo_de_pruebas_esta_vacio():
    """Un archivo sin pruebas pasa: al unir dos ramas, las 39 de la página de alimentos quedaron en cero líneas y todo siguió en verde."""
    archivos = [*(REPO / "python/tests").glob("test_*.py"), *(REPO / "python/tests/js").glob("*.test.mjs")]
    assert len(archivos) > 100 and [p.name for p in archivos if not p.read_text(encoding="utf-8").strip()] == []
