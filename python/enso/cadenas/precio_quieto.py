"""Ciudades donde el SIEA repite semanas enteras el mismo precio: ahí, «no cambió» puede ser «nadie lo volvió a preguntar».

En enero de 2023, con el sur bloqueado, el precio oficial de Cusco repitió el de diciembre hasta el día 20 mientras las familias ya pagaban bastante más (Enaho).
Por qué y con qué pruebas: ``docs/tablero/cadenas/efectos-resultados.md``, «Cuando el precio oficial no se mueve».

Se mira solo en los frescos de ``efectos_ciudad.ALIMENTOS``, que en el país cambian todas las semanas. La leche, los fideos o el aceite repiten su precio en casi todas las ciudades, y eso no dice nada.

Uso, desde ``python/``: ``python -m enso.cadenas.precio_quieto DATOS`` dice cuánto repite cada ciudad en las últimas 52 semanas.
"""

from __future__ import annotations

import sys
from datetime import date
from pathlib import Path
from typing import Sequence

import numpy as np

#: Desde esta parte de las semanas con el mismo precio de la anterior, la ciudad no sirve para ver un cambio de pocas semanas. De 2019 a 2025 nadie queda entre 0,50 y 0,62.
QUIETA = 0.6
#: Con cuántas semanas se decide hoy, y cuántas parejas de semanas con precio hacen falta para decir algo. En 2026 a Cusco y Abancay les faltan: informaron ocho y siete semanas.
VENTANA, PAREJAS = 52, 100
#: Dos promedios de los mismos precios no salen iguales hasta el último decimal.
IGUAL = 1e-9


def repite(precio: np.ndarray) -> np.ndarray:
    """Por ciudad, qué parte de las semanas trae el mismo precio que la anterior. ``precio``: (semana, ciudad, alimento), en logaritmo. Un hueco no es una repetición. En blanco si hay pocas parejas."""
    paso = np.abs(np.diff(precio, axis=0))
    parejas, iguales = np.isfinite(paso).sum((0, 2)), (paso < IGUAL).sum((0, 2))
    return np.where(parejas >= PAREJAS, iguales / np.maximum(parejas, 1), np.nan)


def quietas(precio: np.ndarray) -> np.ndarray:
    """Las que repiten demasiado, y las que informan tan poco que no se sabe: ninguna sirve."""
    return ~(repite(precio) < QUIETA)


def main(argv: Sequence[str]) -> int:
    from .efectos_ciudad import CIUDADES, precios
    from .origenes import nombres
    from .pronostico_panel import semana_de

    if len(argv) != 1:
        print(__doc__)
        return 2
    de, capital = precios(Path(argv[0]), semana_de(date.today()) - VENTANA, VENTANA), nombres()
    for c, parte, quieta in sorted(zip(CIUDADES, repite(de), quietas(de)), key=lambda x: -x[1]):
        print(f"{capital[c]['capital']:20s}{100 * parte:4.0f} %{'  repite demasiado' if quieta else ''}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
