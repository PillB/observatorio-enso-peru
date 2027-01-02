"""Desde cuándo un departamento se queda sin pronóstico de lo básico porque su precio oficial se repite.

Donde el SIEA repite el precio semana tras semana, «sin cambio» acierta porque nadie midió, y a quien lo lee le dice que no pasa nada. Qué ciudad repite lo dice ``precio_quieto.py``,
la misma regla para todo el proyecto. Aquí solo se pasa de ciudades a departamento. Motivo, cuentas y lo que se probó antes: ``docs/tablero/cadenas/pronostico-canasta.md``,
«Cuando el precio oficial no se actualiza».
"""

from __future__ import annotations

import numpy as np

from . import precio_quieto
from . import pronostico_canasta as canasta
from .origenes import nombres
from .pronostico_panel import Vista

#: Lo que cuesta un departamento es la media de sus ciudades: con la mitad sin actualizar, esa media ya no dice cuánto se paga.
PARTE = 0.5
#: Como empieza el motivo. La pantalla lo reconoce por esto (``reglas-canasta.js`` y la lista de «Comer lo básico»): si cambia, avise a quien diseña.
SE_REPITE = "su precio se repite"


def _frescos(vista: Vista, departamento: str) -> np.ndarray:
    """(semana, ciudad, alimento), en logaritmo, como lo pide ``precio_quieto``: los frescos de las últimas 52 semanas terminadas."""
    return np.log(canasta._por_ciudad(vista, departamento, canasta.FRESCOS, canasta._semanal)[:, :, -precio_quieto.VENTANA:]).transpose(2, 0, 1)


def _dice(ciudad: str, parte: float) -> str:
    capital = nombres()[ciudad]["capital"]
    return f"{100 * parte:.0f} de cada 100 veces en {capital}" if np.isfinite(parte) else f"casi no hay precios de {capital}"


def motivo(vista: Vista, departamento: str) -> str:
    """Por qué se queda sin pronóstico, o vacío."""
    precio, ciudades = _frescos(vista, departamento), canasta._ciudades(vista.claves, departamento)
    quietas = precio_quieto.quietas(precio)
    if quietas.mean() < PARTE:
        return ""
    suyas = sorted(((c, parte) for c, parte, quieta in zip(ciudades, precio_quieto.repite(precio), quietas) if quieta), key=lambda x: bool(np.isnan(x[1])))
    return f"{SE_REPITE} de una semana a la otra: {', y '.join(_dice(*x) for x in suyas)}"
