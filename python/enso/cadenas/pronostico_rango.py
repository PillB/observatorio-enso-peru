"""El ancho de los rangos, que se corrige solo cada lunes con sus últimos aciertos y fallas.

Las reglas simples prometen 80 % y en 2022 y 2023 cumplieron 73. Estirar el rango con todos los errores anteriores por igual no lo arregló, porque el tamaño de
los movimientos cambia con los años. Aquí el ancho se persigue (Gibbs y Candès, 2021): si el último lunes resuelto falló de más, el rango se ensancha un poco;
si falló de menos, se angosta.

* Cada modelo y cada horizonte por su lado, con todos los alimentos juntos. Empieza en 1, el rango tal como salió del modelo.
* ``PASO`` es cuánto cambia el logaritmo del ancho cuando fallan todos en vez de los 20 de cada 100 que se prometen. Con 0,10, un rango corto tarda unos cinco
  meses en corregir la mitad: más rápido, el ancho bailaría con cada sorpresa.
* Un acierto cuenta cuando la semana que se quiso pronosticar ya se conocía entera. El de cuatro semanas llega cuatro semanas después.
* La mediana no cambia: esto no hace al pronóstico más certero, solo más honesto.
"""

from __future__ import annotations

from datetime import date
from typing import Sequence

import numpy as np

from .pronostico_banco import CORRIGE, Corrida, lo_que_paso
from .pronostico_bases import Pregunta
from .pronostico_notas import dentro, media
from .pronostico_panel import Tabla, semana_de

PASO = 0.10
#: Cuánto puede moverse un alimento, en veces la mitad de su rango de 80 % a una semana, antes de que no demos pronóstico (protocolo de la validación, v10).
#: Por encima, ese rango contuvo 66 de cada 100 entre 2022 y 2026; por debajo, 80.
FRENO, CAMBIOS = 1.6, 4
#: El rango que se persigue: el que lleva la pantalla.
PARTE = 0.80


def lo_que_se_mueve(c: Corrida, modelo: int = 0) -> tuple[np.ndarray, np.ndarray]:
    """Por objetivo, en el último lunes: cuánto cambió cada semana el centro del pronóstico en las cuatro últimas, en %, y cuántas veces es eso la mitad del rango."""
    if len(c.origenes) <= CAMBIOS:
        raise ValueError(f"para saber cuánto se mueve hacen falta {CAMBIOS + 1} lunes seguidos, y hay {len(c.origenes)}")
    q, niveles = np.log(c.cuantiles[modelo, -CAMBIOS - 1:, :, 0]), list(c.pregunta.niveles)
    cambio = np.abs(np.diff(q[..., niveles.index(0.5)], axis=0)).mean(0)
    medio_rango = (q[-1, :, niveles.index(0.9)] - q[-1, :, niveles.index(0.1)]) / 2
    return 100 * np.expm1(cambio), cambio / medio_rango


def _conocido(tabla: Tabla, origen: date, fechas: Sequence[date], p: Pregunta) -> np.ndarray:
    """(lunes, objetivo, horizonte): lo que pasó, si ese ``origen`` ya se sabía entero. La semana que acaba de terminar todavía viene a medias."""
    y = lo_que_paso(tabla.vista(origen), fechas, p)
    termina = np.array([semana_de(f) for f in fechas])[:, None, None] + np.array(p.horizontes) - 1
    return np.where(termina <= semana_de(origen) - 2, y, np.nan)


def que_corrige(c: Corrida, tabla: Tabla) -> Corrida:
    """La misma corrida, con el ancho de cada modelo corregido lunes a lunes. Los lunes tienen que venir en orden."""
    p, medio, sale = c.pregunta, list(c.pregunta.niveles).index(0.5), c.cuantiles.copy()
    ancho = np.zeros((len(c.modelos), len(p.horizontes)))  # en logaritmo
    contado = np.zeros((len(c.origenes), *c.cuantiles.shape[2:4]), bool)
    for o, origen in enumerate(c.origenes):
        if o:
            y = np.full(contado.shape, np.nan)
            y[:o] = _conocido(tabla, origen, c.origenes[:o], p)
            nuevo = np.isfinite(y) & ~contado
            fuera = 1 - dentro(sale, np.where(nuevo, y, np.nan), PARTE, p.niveles)
            paso = PASO * (media(fuera, 2) - (1 - PARTE))  # (modelo, lunes, horizonte): un paso por cada lunes que se resolvió
            ancho += np.nansum(paso, axis=1)
            contado |= nuevo
        centro = c.cuantiles[:, o, :, :, medio:medio + 1]
        sale[:, o] = centro * (c.cuantiles[:, o] / centro) ** np.exp(ancho)[:, None, :, None]
    return c._replace(modelos=[m + CORRIGE for m in c.modelos], cuantiles=sale, fallas=[f._replace(modelo=f.modelo + CORRIGE) for f in c.fallas])
