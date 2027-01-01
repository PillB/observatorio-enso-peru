"""Una cuenta larga que varias pruebas leen, hecha una sola vez entre los procesos de pytest-xdist.

Cada proceso arma lo suyo: una cuenta de 95 segundos que leen siete pruebas se repetía en los cuatro (31-12-2026). Aquí el que la necesita toma
un pedazo que nadie tomó, lo deja escrito y sigue con otro; al final lee los de los demás. Nadie espera de brazos cruzados mientras quede trabajo.
"""

from __future__ import annotations

import os
import pickle
import time
from pathlib import Path
from typing import Callable, Iterable

#: Si quien tomó un pedazo murió, se hace de nuevo aquí: tarda más, y nunca deja una prueba sin su cuenta.
ESPERA_S = 240


def _escribe(donde: Path, valor) -> None:
    """Entero o nada: quien lo lee no ve uno a medias."""
    borrador = donde.with_suffix(f".{os.getpid()}")
    borrador.write_bytes(pickle.dumps(valor))
    borrador.replace(donde)


def _lo_tomo(marca: Path) -> bool:
    try:
        marca.touch(exist_ok=False)
    except FileExistsError:
        return False
    return True


def _de_otro(listo: Path, hace: Callable, pedazo: str, espera: float):
    hasta = time.monotonic() + espera
    while not listo.exists():
        if time.monotonic() > hasta:
            return hace(pedazo)
        time.sleep(0.1)
    return pickle.loads(listo.read_bytes())


def reparte(carpeta: Path, pedazos: Iterable[str], hace: Callable, espera: float = ESPERA_S) -> list:
    """``[hace(p) for p in pedazos]``, en ese orden, con los demás procesos que piden lo mismo en ``carpeta``."""
    carpeta.mkdir(parents=True, exist_ok=True)
    pedazos = list(pedazos)
    listos = {p: carpeta / f"{n}.listo" for n, p in enumerate(pedazos)}
    for p in pedazos:
        if _lo_tomo(listos[p].with_suffix(".tomado")):
            _escribe(listos[p], hace(p))
    return [_de_otro(listos[p], hace, p, espera) for p in pedazos]


def carpeta_comun(tmp_path_factory, nombre: str) -> Path:
    """La misma para todos los procesos de esta corrida, y nueva en cada corrida."""
    base = tmp_path_factory.getbasetemp()
    return (base.parent if os.environ.get("PYTEST_XDIST_WORKER") else base) / nombre
