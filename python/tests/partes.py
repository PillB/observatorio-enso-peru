"""Reparte las pruebas entre varios equipos: cada una cae en una sola parte, según su nombre.

Por el nombre y no por una lista de tiempos: una prueba nueva entra sola, y no hay nada que mantener ni que se quede atrás. Con 2587 pruebas
las partes salen parejas: 21, 21 y 20 minutos con los tiempos del 30-12-2026.
"""

from __future__ import annotations

import argparse
import re
from zlib import crc32


def lee(texto: str) -> tuple[int, int]:
    """«2/3» → (2, 3). Una parte que no existe es un error: no correría ninguna prueba y se vería verde."""
    m = re.fullmatch(r"(\d+)/(\d+)", texto)
    if not m or not 1 <= int(m[1]) <= int(m[2]):
        raise argparse.ArgumentTypeError(f"«{texto}» no es una parte: se espera k/n, con k de 1 a n")
    return int(m[1]), int(m[2])


def de(nombre: str, n: int) -> int:
    """La parte, de 1 a ``n``, de la prueba con ese nombre: la misma en cualquier equipo (``hash`` cambia en cada proceso)."""
    return crc32(nombre.encode("utf-8")) % n + 1
