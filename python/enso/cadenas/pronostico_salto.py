"""Cuánto saltó ya el precio en los últimos días. El freno mira cuatro semanas, y un salto de tres días se le pasa.

Con más de dos movimientos usuales, el rango de 80 % contuvo 61 de cada 100 en el mercado mayorista (2020 a 2023) y 63 en el puesto (2022 y 2023). Ese alimento sale sin
pronóstico. La regla que se ensancha con el salto (``pronostico_rango_salto.py``) llega hasta cinco. El sello guarda igual lo que se pronosticó, con su ``salto``, para saber después cómo le fue. Cuentas y motivo: ``docs/tablero/cadenas/pronostico.md``, «Cuando el precio
saltó en los últimos días».
"""

from __future__ import annotations

import math

import numpy as np

from .pronostico_banco import SALTO
from .pronostico_bases import historia_de, movimiento
from .pronostico_panel import Vista

#: Cuántas veces lo usual de una semana a la otra.
DEMASIADO = 2.0
#: Lo mismo para la regla que mira el salto. Más allá hay muy pocos casos con que probarla.
DEMASIADO_TAMBIEN = 5.0
MOTIVO = "su precio saltó en los últimos días {} veces lo que suele moverse en una semana, y después de un salto así el rango acierta menos de lo que dice"


def salto(vista: Vista, serie: str, lugar: str) -> float:
    """Entre el último día con precio y la media de la última semana anterior a ese día, en veces lo que ese precio suele moverse de una semana a la otra. Sin medio año de historia, ``nan``."""
    h = historia_de(vista, serie, lugar)
    usual, ahora = movimiento(h.dia), int(np.flatnonzero(np.isfinite(h.dia))[-1])
    antes = np.flatnonzero(np.isfinite(usual[:ahora]) & np.isfinite(h.y[:ahora]))
    return float(abs(h.dia[ahora] - h.y[antes[-1]]) / usual[antes[-1]]) if len(antes) else float("nan")


def limite(modelo: str) -> float:
    """Hasta cuánto puede haber saltado el precio para que esa regla lleve rango."""
    return DEMASIADO_TAMBIEN if modelo.endswith(SALTO) else DEMASIADO


def redondo(cuanto: float) -> dict[str, float]:
    """Con dos decimales, y sin que el redondeo lo pase al otro lado de un límite: 2,004 no es 2. Lo que no se sabe no va."""
    corto = round(cuanto, 2)
    pasa = any(corto <= x < cuanto for x in (DEMASIADO, DEMASIADO_TAMBIEN))
    return {} if math.isnan(cuanto) else {"salto": math.ceil(100 * cuanto) / 100 if pasa else corto}


def motivo(cuanto: float, modelo: str) -> str:
    """Por qué no lleva rango con esa regla, o vacío. Si no se sabe cuánto saltó, no se calla por esto: le falta historia, y eso lo dice otra regla."""
    return MOTIVO.format(f"{cuanto:.1f}".replace(".", ",")) if cuanto > limite(modelo) else ""
