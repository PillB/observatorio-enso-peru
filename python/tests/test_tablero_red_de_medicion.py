"""La revisión de pluviómetros y ríos llega al sitio: lo que copia observatory.yml de la rama data-estaciones."""
import importlib.util
import os
import subprocess
import sys
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[2]
MUESTRAS = ROOT / "python/tests/fixtures/estaciones"
DOCS = ("pluviometros", "desbordes")


@pytest.mark.parametrize("nombre", DOCS)
def test_la_muestra_que_lee_la_pantalla_cumple_el_esquema(nombre):
    """Falla si el esquema cambia y la muestra de tablero-indicadores.test.mjs queda con la forma vieja."""
    spec = importlib.util.spec_from_file_location("validar_estaciones", ROOT / "docs/estaciones/validar.py")
    validar = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(validar)
    assert validar.errores(nombre, validar.lee(MUESTRAS / f"sitio-{nombre}.json")) == []


def _git(donde, *args):
    subprocess.run(["git", "-c", "user.name=p", "-c", "user.email=p@example.org", *args], cwd=donde, check=True, capture_output=True)


@pytest.fixture
def copia(tmp_path):
    """Corre el paso tal como está escrito, con la rama hecha de ``docs`` (None: no hay rama)."""
    if sys.platform != "linux":
        pytest.skip("el paso se ejecuta con bash, como en Actions")
    origen, repo = tmp_path / "origen", tmp_path / "repo"
    (origen / "scripts/ci").mkdir(parents=True)
    (origen / "scripts/ci/trae-rama.sh").write_bytes((ROOT / "scripts/ci/trae-rama.sh").read_bytes())
    (origen / "scripts/ci/trae-rama.sh").chmod(0o755)
    _git(origen, "init", "-q", "-b", "main")
    _git(origen, "add", "-A")
    _git(origen, "commit", "-qm", "main")

    def corre(docs):
        if docs is not None:
            _git(origen, "checkout", "-q", "--orphan", "data-estaciones")
            for nombre, texto in docs.items():
                (origen / f"{nombre}.json").write_text(texto)
            _git(origen, "add", "-A")
            _git(origen, "commit", "-qm", "datos")
            _git(origen, "checkout", "-q", "main")
        _git(tmp_path, "clone", "-q", "--depth=1", "--branch=main", f"file://{origen}", str(repo))
        pasos = yaml.safe_load((ROOT / ".github/workflows/observatory.yml").read_text(encoding="utf-8"))["jobs"]["build"]["steps"]
        paso = next(p for p in pasos if p.get("name") == "Fetch the station checks")
        r = subprocess.run(["bash", "-e", "-c", paso["run"]], cwd=repo, capture_output=True, text=True, timeout=60,
                           env={**os.environ, "RUNNER_TEMP": str(tmp_path), "TRAE_RAMA_PAUSA": "0"})
        assert r.returncode == 0, r.stderr
        return {p.stem for p in (repo / "public/tablero/estaciones").glob("*")}, r.stdout

    return corre


@pytest.mark.parametrize("docs, llegan, dice", [
    (dict.fromkeys(DOCS, "{}"), set(DOCS), ""),
    ({"pluviometros": '{"a": [', "desbordes": "{}"}, {"desbordes"}, "::warning::pluviometros.json"),
    ({"desbordes": "{}"}, {"desbordes"}, "::warning::pluviometros.json"),
    (None, set(), "::notice::"),
], ids=["los dos", "uno dañado", "falta uno", "sin rama"])
def test_cada_documento_llega_al_sitio_por_su_lado(copia, docs, llegan, dice):
    """Falla si uno dañado se publica, si se lleva al otro o si no queda dicho en la corrida."""
    llegaron, dicho = copia(docs)
    assert llegaron == llegan and dice in dicho
