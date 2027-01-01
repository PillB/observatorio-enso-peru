"""Configuración común de pruebas.

Las pruebas usan respuestas reales capturadas de cada fuente
(``tests/fixtures/sources``, incluidas copias históricas del Internet
Archive en ``history/``). No hay datos inventados.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

#: Con las pruebas en paralelo, cada proceso abre además un hilo de cálculo por núcleo y se estorban: 149 segundos en lugar de 4 en una prueba de la lluvia.
#: Va antes de todo lo demás porque numpy lo lee una sola vez, al cargarse.
if "PYTEST_XDIST_WORKER" in os.environ:
    os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")

import pytest  # noqa: E402

import colgadas  # noqa: E402
import partes  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from enso import disco, rios  # noqa: E402

#: Volver a pedir una capa vacía (``news._ask_again``) espera un minuto; en las pruebas, nada. Aquí y no en una ``fixture``: un
#: archivo que lee las capas al importarse esperaba ese minuto en cada proceso de ``pytest``.
rios.VACIA_PAUSA_S = 0

#: En una Mac, guardar pide vaciar el disco entero (``disco.al_disco``). Las pruebas guardan unas 63.000 veces y ninguna corta la luz: aquí
#: alcanza con ``fsync``. Que se pide lo revisa ``test_radar_archivo.py``, y ``tablero-tormentas-mac.yml`` lo usa con el programa instalado.
disco.fcntl = None

FIX = ROOT / "tests" / "fixtures" / "sources"
HIST = FIX / "history"


@pytest.fixture(autouse=True)
def _no_live_console(monkeypatch):
    """En Actions, el paso que resuelve la dirección pública deja GEO_OVERRIDES_URL en el entorno de los pasos
    siguientes, también el de las pruebas: ninguna prueba debe pedirle nada a la consola de producción. Con un
    GITHUB_TOKEN en el equipo, dos pruebas del kit del Perú leían la copia publicada y fallaban según lo que trajera."""
    monkeypatch.delenv("GEO_OVERRIDES_URL", raising=False)
    monkeypatch.delenv("GITHUB_TOKEN", raising=False)


@pytest.fixture
def no_public_peru(monkeypatch):
    """Sin la excepción de las entidades públicas del Perú (``reach.PUBLIC_PERU_SUFFIXES``): para las pruebas de
    robots.txt según la RFC 9309 que usan servidores .gob.pe de ejemplo."""
    monkeypatch.setattr("enso.reach.PUBLIC_PERU_SUFFIXES", ())


@pytest.fixture(autouse=True)
def sin_token_de_github(monkeypatch):
    """Con el token de quien corre las pruebas, el código le pregunta al repositorio de verdad: dos pruebas del recolector
    fallaban así (25-12-2026), porque el boletín de ejemplo ya estaba publicado. La que lo necesita pone uno ficticio."""
    monkeypatch.delenv("GITHUB_TOKEN", raising=False)


def pytest_addoption(parser):
    parser.addoption("--site-dir", default=None, help="Carpeta del sitio construido (public/) para pruebas de navegador")
    parser.addoption("--parte", default=None, type=partes.lee, help="k/n: solo la parte k de n; entre las n corren todas, cada una una vez")


def pytest_collection_modifyitems(config, items):
    if parte := config.getoption("--parte"):
        suyas = [i for i in items if partes.de(i.nodeid, parte[1]) == parte[0]]
        config.hook.pytest_deselected(items=[i for i in items if partes.de(i.nodeid, parte[1]) != parte[0]])
        items[:] = suyas


def pytest_make_parametrize_id(val, argname):
    """Una prueba con un archivo se llama por su argumento («body0») y no por el contenido. Un ZIP lleva la hora en que se
    hizo: dos procesos que leían las pruebas en segundos distintos veían nombres distintos y pytest-xdist no corría ninguna."""
    return argname if isinstance(val, bytes) and len(val) > 40 else None


def pytest_configure(config):
    config.pluginmanager.register(colgadas)  # y no ``pytest_plugins``: desde la raíz del repositorio, pytest no lo admite aquí
    config.addinivalue_line("markers", "browser: recorridos de usuario en Chromium (requieren --site-dir)")
    config.addinivalue_line("markers", "proceso: documentos de trabajo del repositorio y cómo está escrito el código; corren en ci.yml y no frenan la publicación")
    config.addinivalue_line("markers", "nucleo: decide si una edición se publica (test_nucleo.py); lo demás no frena los avisos nuevos")


def history(prefix: str) -> list[Path]:
    return sorted(p for p in HIST.glob(f"{prefix}-[0-9]*") if p.stat().st_size > 0)


def read(p: Path) -> str:
    b = p.read_bytes()
    for enc in ("utf-8", "latin-1"):
        try:
            return b.decode(enc)
        except UnicodeDecodeError:
            continue
    return b.decode("utf-8", "replace")


@pytest.fixture(scope="session")
def fix() -> Path:
    return FIX


# --- Navegador (pruebas marcadas «browser») -------------------------------------------------
# Una sola instancia de Playwright por sesión: la API síncrona no admite dos a la vez.

@pytest.fixture(scope="session")
def playwright():
    sync_api = pytest.importorskip("playwright.sync_api")
    with sync_api.sync_playwright() as p:
        yield p


@pytest.fixture(scope="session")
def browser(playwright):
    import os

    exe = os.environ.get("PW_CHROMIUM")
    b = playwright.chromium.launch(executable_path=exe) if exe else playwright.chromium.launch()
    yield b
    b.close()


# Letras anchas: Chromium con DejaVu Sans como única letra del sistema (RCA de la corrida 47033467026). Con
# ``system-ui`` al frente de la pila de letras, el sitio se ve con la letra que tenga cada máquina: en el runner de
# Ubuntu era DejaVu Sans, más ancha que la de la imagen de Playwright, y el PR #153 pasó en una y falló en la otra.

DEJAVU = "DejaVuSans.ttf"


def _carpeta_dejavu():
    import shutil
    import subprocess

    if shutil.which("fc-match"):
        r = subprocess.run(["fc-match", "-f", "%{file}", "DejaVu Sans"], capture_output=True, text=True, check=False)
        if r.stdout.endswith(DEJAVU):
            return Path(r.stdout).parent
    for d in ("/usr/share/fonts/truetype/dejavu", "/usr/share/fonts/dejavu", "/usr/share/fonts/TTF"):
        if (Path(d) / DEJAVU).exists():
            return Path(d)
    return None


@pytest.fixture(scope="session")
def browser_letras_anchas(playwright, tmp_path_factory):
    """Chromium que solo ve DejaVu Sans. Falla (no se omite) si la letra no está: sin ella, esta prueba no
    probaría nada y la corrida diaria volvería a ser la primera en ver una letra ancha."""
    import os

    carpeta = _carpeta_dejavu()
    if carpeta is None:
        pytest.fail("No está DejaVu Sans (fonts-dejavu-core): las pruebas de letras anchas no pueden correr. "
                    "En CI la instala scripts/ci/browser-checks.sh; en otra máquina: apt-get install fonts-dejavu-core.")
    tmp = tmp_path_factory.mktemp("letras")
    conf = tmp / "fonts.conf"
    # Con las reglas del sistema: sin ellas Chromium redondea el ancho de cada letra y un alto cambia hasta 31 px frente a GitHub.
    conf.write_text(f'<?xml version="1.0"?>\n<!DOCTYPE fontconfig SYSTEM "fonts.dtd">\n<fontconfig>'
                    f'<include ignore_missing="yes">/etc/fonts/conf.d</include>'
                    f"<dir>{carpeta}</dir><cachedir>{tmp / 'cache'}</cachedir></fontconfig>\n", encoding="utf-8")
    env = {**os.environ, "FONTCONFIG_FILE": str(conf)}
    exe = os.environ.get("PW_CHROMIUM")
    b = playwright.chromium.launch(executable_path=exe, env=env) if exe else playwright.chromium.launch(env=env)
    yield b
    b.close()



@pytest.fixture
def sin_copia_de_diciembre(monkeypatch):
    """Para una memoria con semanas inventadas: que no las complete la copia de las de verdad (``ext_fin_de_anio``)."""
    from enso.tablero import ext_fin_de_anio

    monkeypatch.setattr(ext_fin_de_anio, "copia", dict)
