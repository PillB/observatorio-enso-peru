"""Las ramas de datos se bajan con plazo y con más de un intento (scripts/ci/trae-rama.sh).

El 28 de diciembre de 2026 una bajada de data-peru se quedó esperando y tuvo parada la publicación 28 minutos.
"""
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts/ci/trae-rama.sh"
PASOS = {"Fetch the Peru relay copies": ("data-peru", "relay"), "Fetch the n8n relay copies": ("data-n8n", "n8n"),
         "Fetch the manually uploaded documents": ("data-manual", "manual")}

pytestmark = pytest.mark.skipif(sys.platform != "linux", reason="los pasos se ejecutan con bash y timeout, como en Actions")

#: Un git que se cuelga en los primeros ``CUELGA`` pedidos a la red de la orden ``ORDEN`` y después es el de siempre.
GIT_LENTO = """#!/bin/bash
if [ "$1" = "$ORDEN" ]; then
  echo x >> "$CUENTA"
  if [ "$(wc -l < "$CUENTA")" -le "$CUELGA" ]; then exec sleep 60; fi
fi
exec "$GIT" "$@"
"""


@pytest.fixture
def corre(tmp_path):
    """Ejecuta un paso de observatory.yml, tal como está escrito, en una copia recién bajada de ``main``."""
    git = shutil.which("git")

    def g(donde, *args):
        subprocess.run([git, "-c", "user.name=p", "-c", "user.email=p@example.org", *args], cwd=donde, check=True, capture_output=True)

    origen, repo, bin_ = tmp_path / "origen", tmp_path / "repo", tmp_path / "bin"
    (origen / "scripts/ci").mkdir(parents=True)
    shutil.copy(SCRIPT, origen / "scripts/ci")
    g(origen, "init", "-q", "-b", "main")
    g(origen, "add", "-A")
    g(origen, "commit", "-qm", "main")
    bin_.mkdir()
    (bin_ / "git").write_text(GIT_LENTO)
    (bin_ / "git").chmod(0o755)

    def paso(nombre, *, existe=True, orden="fetch", cuelga=0, falla=False):
        rama, carpeta = PASOS.get(nombre, ("data-dengue", "dengue"))
        if existe:
            g(origen, "checkout", "-q", "--orphan", rama)
            (origen / "heartbeat.json").write_text("{}")
            g(origen, "add", "-A")
            g(origen, "commit", "-qm", "datos")
            g(origen, "checkout", "-q", "main")
        g(tmp_path, "clone", "-q", "--depth=1", "--branch=main", f"file://{origen}", str(repo))
        pasos = yaml.safe_load((ROOT / ".github/workflows/observatory.yml").read_text(encoding="utf-8"))["jobs"]["build"]["steps"]
        r = subprocess.run(
            ["bash", "-e", "-c", next(p["run"] for p in pasos if p.get("name") == nombre)], cwd=repo, capture_output=True, text=True,
            timeout=40, env={**os.environ, "PATH": f"{bin_}:{os.environ['PATH']}", "GIT": git, "ORDEN": orden, "CUELGA": str(cuelga),
                             "CUENTA": str(tmp_path / "cuenta"), "RUNNER_TEMP": str(tmp_path), "GITHUB_OUTPUT": str(tmp_path / "salida"), "GITHUB_REPOSITORY": "o/r",
                             "TRAE_RAMA_PLAZO": "1", "TRAE_RAMA_PAUSA": "0"})
        assert (r.returncode != 0) is falla, r.stderr
        salida = tmp_path / "salida"
        return (tmp_path / carpeta / "heartbeat.json").exists(), salida.read_text() if salida.exists() else "", r.stdout

    return paso


@pytest.mark.parametrize("orden", ["fetch", "ls-remote"])
@pytest.mark.parametrize("nombre", PASOS)
def test_una_bajada_que_se_cuelga_se_corta_y_se_repite(corre, nombre, orden):
    llego, salida, _ = corre(nombre, orden=orden, cuelga=2)
    assert llego and "absent" not in salida


def test_si_nunca_responde_la_publicacion_sigue_y_lo_dice(corre):
    llego, salida, dicho = corre("Fetch the Peru relay copies", cuelga=9)
    assert not llego and "dir=" in salida and "::warning::No se pudo consultar o bajar la rama data-peru" in dicho


@pytest.mark.parametrize("cuelga, ausente", [(0, True), (9, False)], ids=["no existe", "no responde"])
def test_no_poder_preguntar_por_los_documentos_no_es_que_nadie_subio_nada(corre, cuelga, ausente):
    _, salida, _ = corre("Fetch the manually uploaded documents", existe=False, orden="ls-remote", cuelga=cuelga)
    assert ("absent=true" in salida) is ausente


def test_dengue_que_nunca_responde_no_copia_nada_y_lo_dice(corre, tmp_path):
    """Falla si el paso sigue esperando, o si toma por listas lo que otra rama dejó en FETCH_HEAD."""
    _, _, dicho = corre("Fetch the dengue lists", cuelga=9, falla=True)
    assert "::warning::den-sin-copia" in dicho and not (tmp_path / "repo/public/tablero/dengue").exists()


def test_el_historico_cortado_a_la_mitad_no_deja_medio_archivo(corre, tmp_path):
    """Falla si la descarga se corta sin borrar lo que alcanzó a llegar: el pipeline lo leería como la copia entera."""
    (tmp_path / "bin/gh").write_text("#!/bin/bash\nprintf medio\nexec sleep 60\n")
    (tmp_path / "bin/gh").chmod(0o755)
    _, salida, dicho = corre("News history backup")
    assert "::warning::No se pudo bajar la copia del histórico" in dicho and "absent" not in salida
    assert list((tmp_path / "history").iterdir()) == []
