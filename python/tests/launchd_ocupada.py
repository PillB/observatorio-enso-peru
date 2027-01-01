"""En una Mac de verdad y con el procesador lleno: cuánto espera una tarea nuestra según cómo se la presente a launchd.

No lo junta ``pytest`` solo (el nombre no empieza con ``test_``): llena la máquina y haría lentas a las demás. Lo corre
``.github/workflows/tablero-tormentas-mac.yml``:

    python -m pytest -q -s tests/launchd_ocupada.py

Salió de lo del 29 de diciembre de 2026: con un video en marcha, dos vueltas de unos segundos seguían a los 49 minutos.
"""
from __future__ import annotations

import os
import plistlib
import subprocess
import sys
import time
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from tools import equipo  # noqa: E402

pytestmark = pytest.mark.skipif(sys.platform != "darwin", reason="launchd es de macOS")

POR_NUCLEO = 20  # la Mac tenía 155 procesos listos para 8 procesadores
ESPERA_S = 150
#: Un segundo de procesador y 4 MB al disco. Deja escrito cuánto tardó.
TRABAJO = """
import os, sys, time
empezo, uso = time.monotonic(), time.process_time()
while time.process_time() - uso < 1:
    pass
with open(sys.argv[1] + ".datos", "wb") as f:
    f.write(os.urandom(4_000_000)); f.flush(); os.fsync(f.fileno())
with open(sys.argv[1] + ".parte", "w") as f:
    f.write(str(time.monotonic() - empezo))
os.replace(sys.argv[1] + ".parte", sys.argv[1])
"""
DE_ANTES = {"ProcessType": "Background", "LowPriorityIO": True}


@pytest.fixture
def ocupada():
    """La máquina llena, con el procesador y no con el disco, como la deja un video."""
    llenan = [subprocess.Popen(["/usr/bin/yes"], stdout=subprocess.DEVNULL) for _ in range(POR_NUCLEO * (os.cpu_count() or 4))]
    time.sleep(5)
    yield
    for p in llenan:
        p.kill()
    for p in llenan:
        p.wait()


def _tarda(carpeta: Path, nombre: str, cambia: dict) -> float:
    """Segundos hasta que la tarea terminó, o infinito si no terminó."""
    etiqueta, sale = f"io.github.pillb.observatorio-enso.prueba-{nombre}", carpeta / nombre
    x = plistlib.loads(equipo.plist(etiqueta, [sys.executable, "-c", TRABAJO, str(sale)], 3600, carpeta, {}))
    for k in DE_ANTES:
        if cambia:
            x.pop(k, None)
    empezo = time.monotonic()
    equipo.programa_tarea(etiqueta, plistlib.dumps(x | cambia))
    try:
        while not sale.exists() and time.monotonic() - empezo < ESPERA_S:
            time.sleep(0.5)
        return time.monotonic() - empezo if sale.exists() else float("inf")
    finally:
        equipo.quita_tarea(etiqueta)


def test_con_la_maquina_llena_una_vuelta_no_se_queda_esperando(ocupada, tmp_path):
    formas = {"la-nuestra": {}, "de-antes": DE_ANTES, "comun": {"ProcessType": "Standard"}, "comun-disco-despacio": {"ProcessType": "Standard", "LowPriorityIO": True},
              "interactiva": {"ProcessType": "Interactive"}}
    tardan = {nombre: _tarda(tmp_path, nombre, cambia) for nombre, cambia in formas.items()}
    print("\n".join(["", f"{os.cpu_count()} procesadores, carga {os.getloadavg()[0]:.0f}", *(f"{n}: {s:.0f} s" for n, s in tardan.items())]))
    assert tardan["la-nuestra"] < ESPERA_S, "con la máquina llena una vuelta corta no llega a terminar"
    assert tardan["de-antes"] > 2 * tardan["la-nuestra"], "la máquina no estaba bastante llena: esta corrida no prueba nada"
