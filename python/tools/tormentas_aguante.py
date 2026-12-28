#!/usr/bin/env python3
"""Maltrata al programa de las tormentas en la computadora donde va a vivir, y dice si aguanta (docs/tormentas.md, «Si se apaga, se duerme o se corta»).

    <python de la instalación> tormentas_aguante.py [--congela SEGUNDOS]

Usa la NOAA de verdad y una carpeta de paso: no toca lo instalado ni envía nada al tablero. Baja unos 170 MB y tarda unos 10 minutos; con
``--congela 960`` prueba además despertar después de un cuarto de hora. Termina en 1 si algo no aguantó.

Las pruebas de siempre (``tests/test_tormentas_apagada.py``) matan el programa en cada paso, con una red de mentira. Esto es lo que ellas no
ven: este sistema, este disco y esta red."""

from __future__ import annotations

import argparse
import os
import shutil
import signal
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from typing import Callable, Optional

PYTHON = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PYTHON))

from enso import disco  # noqa: E402
from tools import equipo  # noqa: E402

PROGRAMA = Path(__file__).with_name("tormentas_equipo.py")
NADIE = "http://127.0.0.1:9"  # ahí no contesta nadie: ni el tablero ni, puesto como proxy, internet
CORTES = 8
SIN_ESTADO = "no dejó estado"


def _empieza(raiz: Path, **entorno: str) -> subprocess.Popen:
    return subprocess.Popen([sys.executable, str(PROGRAMA)], env={**os.environ, "ENSO_TORMENTAS": str(raiz), "ENSO_SITIO": NADIE, **entorno},
                            stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True)


def _vuelta(raiz: Path, **entorno: str) -> tuple[float, str]:
    """Una vuelta entera: cuánto tardó y lo que escribió por el error estándar, que tiene que ser nada."""
    empezo = time.monotonic()
    _, dijo = _empieza(raiz, **entorno).communicate(timeout=900)
    return time.monotonic() - empezo, dijo


def _fallas(raiz: Path) -> list[str]:
    """Las que no son por no haber tablero."""
    return [f for f in equipo.lee_estado(raiz).get("fallas", [SIN_ESTADO]) if not f.startswith("no se pudo enviar")]


def _sano(raiz: Path) -> list[str]:
    """Qué quedó mal en la carpeta. Vacía: todo se puede leer, con su huella, y no hay nada a medias."""
    from enso.tormentas import archivo
    datos, dichos = raiz / "datos", []
    pronosticos = [x for d in archivo.dias(datos) for x in archivo.abrir_dia(datos, d, dichos.append)]
    a_medias = [p.name for p in datos.rglob(f"*{disco.APARTE}")]
    return dichos + _fallas(raiz) + [f"quedó a medias: {n}" for n in a_medias] + ([] if pronosticos else ["no hay ningún pronóstico guardado"])


# --- las pruebas: cada una recibe su carpeta y lo que tarda una vuelta, y devuelve lo que salió mal ---------------------

def cortes(raiz: Path, tarda: float) -> list[str]:
    """Matarla sin aviso en ocho momentos, y una vuelta normal al final."""
    for n in range(CORTES):
        p = _empieza(raiz)
        time.sleep(tarda * (n + 0.5) / CORTES)
        p.kill()
        p.communicate()
    _, dijo = _vuelta(raiz)
    return _sano(raiz) + dijo.splitlines()


def sin_internet(raiz: Path, _tarda: float) -> list[str]:
    _, sin = _vuelta(raiz, HTTPS_PROXY=NADIE, https_proxy=NADIE, NO_PROXY="", no_proxy="")
    avisa = [f for f in _fallas(raiz) if f != SIN_ESTADO]
    _, con = _vuelta(raiz)
    return ([] if avisa else ["sin internet no dijo nada"]) + _sano(raiz) + sin.splitlines() + con.splitlines()


def dos_a_la_vez(raiz: Path, tarda: float) -> list[str]:
    primera = _empieza(raiz)
    time.sleep(tarda / 2)
    segunda, dijo = _vuelta(raiz)
    sigue = primera.poll() is None
    dijo += primera.communicate(timeout=900)[1]
    return ([] if sigue and segunda < tarda else [f"la segunda tardó {segunda:.0f} s: ¿esperó o calculó?"]) + _sano(raiz) + dijo.splitlines()


def congelada(segundos: float) -> Callable[[Path, float], list[str]]:
    """Detenerla a la mitad y seguir después: es lo que hace macOS al dormirse, salvo que aquí el reloj del procesador no se detiene."""
    def hace(raiz: Path, tarda: float) -> list[str]:
        p = _empieza(raiz)
        time.sleep(tarda / 2)
        os.kill(p.pid, signal.SIGSTOP)
        time.sleep(segundos)
        os.kill(p.pid, signal.SIGCONT)
        dijo = p.communicate(timeout=900)[1]
        return _sano(raiz) + dijo.splitlines()
    return hace


def main(argv: Optional[list[str]] = None) -> int:
    p = argparse.ArgumentParser(description="Prueba en esta computadora que el programa de las tormentas aguante cortes.")
    p.add_argument("--congela", type=float, default=60, metavar="SEGUNDOS")
    congela, mal = p.parse_args(argv).congela, 0
    base = Path(tempfile.mkdtemp(prefix="aguante-"))
    try:
        _vuelta(base / "primera")  # la primera carga las bibliotecas y tarda de más
        shutil.rmtree(base / "primera")
        tarda, dijo = _vuelta(base / "normal")
        print(f"una vuelta desde cero: {tarda:.0f} s", flush=True)
        for nombre, prueba in (("normal", lambda raiz, _: _sano(raiz) + dijo.splitlines()), ("matada en 8 momentos", cortes),
                               ("sin internet", sin_internet), ("dos a la vez", dos_a_la_vez), (f"congelada {congela:.0f} s", congelada(congela))):
            salio = prueba(base / nombre, tarda)
            mal += bool(salio)
            print(f"{'MAL  ' if salio else 'bien '} {nombre}{': ' if salio else ''}{'; '.join(salio)}", flush=True)
    finally:
        shutil.rmtree(base, ignore_errors=True)
    return 1 if mal else 0


if __name__ == "__main__":
    sys.exit(main())
