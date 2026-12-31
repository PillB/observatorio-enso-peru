"""AGENT.md, CLAUDE.md y AGENTS.md siguen describiendo el repositorio que existe.

AGENT.md manda correr comandos y leer archivos concretos; si uno se renombra o se borra, las instrucciones quedan
apuntando a nada sin que falle nada. Esta prueba lee AGENT.md con expresiones propias (no con código del proyecto) y
comprueba contra el árbol de archivos: cada ruta entre comillas invertidas existe, cada ``python -m tools.X`` es un
módulo de ``python/tools``, cada ``tests/…py`` existe, y CLAUDE.md y AGENTS.md remiten a AGENT.md con su ruta.
"""
from __future__ import annotations

import re

import pytest
from conftest import ROOT

# Documentos de trabajo: corren en cada PR (ci.yml) y no frenan la publicación (observatory.yml).
pytestmark = pytest.mark.proceso

REPO = ROOT.parent
AGENT = (REPO / "AGENT.md").read_text(encoding="utf-8")

# Rutas de archivos del repositorio citadas entre comillas invertidas (con extensión o terminadas en «/»).
# ``enso/…`` y ``tools/…`` son relativas a ``python/``, como en la documentación del proyecto.
_PATH_RE = re.compile(r"`((?:python|docs|config|scripts|n8n|public|functions|collector|registry|\.github|enso|tools)/[\w./*-]+)`")


def _resolve(rel: str) -> bool:
    base = ROOT if rel.startswith(("enso/", "tools/")) else REPO
    if "*" in rel:
        return any(base.glob(rel))
    return (base / rel).exists()


def test_every_path_agent_md_cites_exists():
    paths = sorted(set(_PATH_RE.findall(AGENT)))
    assert len(paths) >= 15, paths  # si la expresión deja de encontrar rutas, la prueba no probaría nada
    missing = [p for p in paths if not _resolve(p)]
    assert not missing, f"AGENT.md cita rutas que no existen: {missing}"


def test_every_module_and_test_agent_md_runs_exists():
    modules = sorted(set(re.findall(r"python -m (tools\.\w+)", AGENT)))
    tests = sorted(set(re.findall(r"\b(tests/test_\w+\.py)\b", AGENT)))
    assert {"tools.complexity", "tools.drift_sim", "tools.architecture"} <= set(modules), modules
    missing = [m for m in modules if not (ROOT / (m.replace(".", "/") + ".py")).exists()]
    missing += [t for t in tests if not (ROOT / t).exists()]
    assert not missing, f"AGENT.md manda correr algo que no existe: {missing}"


@pytest.mark.parametrize("nombre", ["CLAUDE.md", "AGENTS.md"])
def test_the_entry_files_point_to_agent_md_with_its_path(nombre):
    texto = (REPO / nombre).read_text(encoding="utf-8")
    assert "`/AGENT.md`" in texto, f"{nombre} no dice la ruta de AGENT.md"
    assert re.search(r"\]\(AGENT\.md\)", texto), f"{nombre}: falta el enlace relativo a AGENT.md"


def test_agent_md_states_the_rules_it_is_required_to_state():
    """Lo que el dueño pidió que AGENT.md diga; cada frase es la regla, no un adorno."""
    for must in ("why that expert would reject", "State every trade-off", "Tautological tests",
                 "Mutation proof", "5 ways it could be wrong", "chore(lint)", "10 or less", "Pre-execution", "fail verbose",
                 "Reconsider the approach after 3 failed rounds", "Focus subsequent reviews on newly modified code",
                 "Flag similar bugs together", "Never take out what the owner asked for", "This repository and its site are public",
                 "R0 to R8 in `docs/ROUNDS.md`", "the open pull requests", "Find the root cause", "Ask Mirloct where their work goes", "The author never reviews its own change",
                 "one session per request", "if it moved, test every finding again", "Never push to their branch", "The owner approves the text", "Rehearse the open branches together", "Run the untouched", "Track a new file before", "moves the clock", "call the same checker", "Say in the pull request which one must go in first", "A veto counts only inside the role's written scope",
                 "`robots.txt` does not decide on Peruvian government servers", "tests/test_robots_gobierno.py",
                 "Raising the ceiling", "absorbed trade-off is a review failure", "Definition of done"):
        assert must.lower() in AGENT.lower(), must
