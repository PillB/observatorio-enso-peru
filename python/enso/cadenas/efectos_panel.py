"""De las tablas de datos al panel que usa ``efectos_lp``: toneladas en % de lo normal y semanas muy lluviosas. Sin estimar nada.

**Lo normal** de un lugar en un mes es lo que manda en una semana de ese mes, en promedio, en los **otros** años. Pesar por lo normal hace que los efectos de
los lugares sumen el del total. Un mes en que el lugar casi no despacha no entra: ahí la lluvia no tiene nada que cortar.

**Semana muy lluviosa**: más que el percentil 95 de ese lugar en esos 31 días del año (1991-2020) y, además, más que la cantidad que hace daño. Lo que pasa del
75 sin llegar a eso es otra categoría: se descuenta y no se mide.
"""

from __future__ import annotations

from datetime import date
from typing import NamedTuple, Optional, Sequence

import numpy as np

from .pronostico_panel import Vista, lunes_de

#: Una semana es del mes y del año de su jueves.
JUEVES = 3
#: Un mes en que el lugar manda menos de esta parte de su promedio del año no es de temporada.
MES_CHICO = 0.10
REFERENCIA = (1991, 2020)
#: Días a cada lado: con el del medio son 31.
VENTANA = 15
MODERADA, ALTA = 75, 95
#: Con menos milímetros en la semana, en el desierto una llovizna saldría «muy lluviosa».
PISO_MM = 5.0


class Calendario(NamedTuple):
    mes: np.ndarray
    anio: np.ndarray
    #: De julio a junio; lleva el nombre del año en que termina.
    campania: np.ndarray
    dia_del_anio: np.ndarray


def calendario(primera: int, semanas: int) -> Calendario:
    jueves = [date.fromordinal(lunes_de(s).toordinal() + JUEVES) for s in range(primera, primera + semanas)]
    return Calendario(np.array([d.month for d in jueves]), np.array([d.year for d in jueves]), np.array([d.year + (d.month >= 7) for d in jueves]),
                      np.array([d.timetuple().tm_yday for d in jueves]))


def semanal(v: Vista, claves: Sequence[tuple[str, str]], primera: int, semanas: int) -> np.ndarray:
    """(semana, serie) desde la semana ``primera``. ``nan`` donde no hay dato."""
    sale = np.full((semanas, len(claves)), np.nan)
    desde = v.primera - primera
    for j, (serie, lugar) in enumerate(claves):
        valores = v.de(serie, lugar)
        a, b = max(desde, 0), min(desde + len(valores), semanas)
        sale[a:b, j] = valores[a - desde:b - desde]
    return sale


# --- Toneladas -------------------------------------------------------------------------------------------------------------

def normal(toneladas: np.ndarray, c: Calendario) -> np.ndarray:
    """(semana, lugar): lo que ese lugar manda por semana en ese mes, en los otros años. ``nan`` fuera de temporada."""
    sale = np.full(toneladas.shape, np.nan)
    for a, m in {*zip(c.anio.tolist(), c.mes.tolist())}:
        otros = toneladas[(c.mes == m) & (c.anio != a)]
        if np.isfinite(otros).any(0).all():
            sale[(c.mes == m) & (c.anio == a)] = np.nanmean(otros, axis=0)
    return np.where(sale >= MES_CHICO * np.nanmean(toneladas, axis=0), sale, np.nan)


def porcentaje(toneladas: np.ndarray, normales: np.ndarray) -> np.ndarray:
    return 100 * toneladas / normales


def fijos(c: Calendario, unidades: int, por_semana: bool = True) -> tuple[np.ndarray, ...]:
    """Semana, lugar por mes y lugar por campaña. Sin el de la semana, lo que golpea a todos a la vez queda dentro del efecto."""
    u = np.arange(unidades)[None]
    lugar_mes, lugar_campania = c.mes[:, None] * 1000 + u, c.campania[:, None] * 1000 + u
    semana = np.repeat(np.arange(len(c.mes))[:, None], unidades, 1)
    return (semana, lugar_mes, lugar_campania) if por_semana else (lugar_mes, lugar_campania)


# --- Lluvia ----------------------------------------------------------------------------------------------------------------

def percentiles(lluvia: np.ndarray, c: Calendario, cuales: Sequence[int] = (MODERADA, ALTA), dias: Optional[np.ndarray] = None) -> dict[int, np.ndarray]:
    """Para cada día del año de ``dias`` (si no se dan, el de cada semana) y cada lugar, el percentil de las semanas de 1991-2020 a 15 días o menos de esa fecha."""
    referencia, dias = (c.anio >= REFERENCIA[0]) & (c.anio <= REFERENCIA[1]), c.dia_del_anio if dias is None else dias
    sale = {q: np.empty((len(dias), lluvia.shape[1])) for q in cuales}
    for d in np.unique(dias):
        lejos = np.abs(c.dia_del_anio - d)
        cerca = np.minimum(lejos, 365 - lejos) <= VENTANA
        for q, valores in zip(cuales, np.nanpercentile(lluvia[referencia & cerca], cuales, axis=0)):
            sale[q][dias == d] = valores
    return sale


def categorias(lluvia: np.ndarray, dano: np.ndarray, c: Calendario) -> np.ndarray:
    """(semana, lugar, 2) en 0 y 1: muy lluviosa y que hace daño; más que lo usual sin llegar a eso. Una semana sin dato no es una semana seca."""
    if not (np.isfinite(lluvia).all() and np.isfinite(dano).all()):
        raise ValueError(f"faltan {np.count_nonzero(~np.isfinite(lluvia))} semanas de lluvia y {np.count_nonzero(~np.isfinite(dano))} cantidades de daño")
    p = percentiles(lluvia, c)
    alta = (lluvia > p[ALTA]) & (lluvia >= np.maximum(dano, PISO_MM))
    media = ~alta & (lluvia > p[MODERADA]) & (lluvia > 0)
    return np.stack([alta, media], axis=-1).astype(float)


# --- La exposición de un alimento ------------------------------------------------------------------------------------------

def partes(toneladas: np.ndarray, total: np.ndarray, c: Calendario) -> np.ndarray:
    """(semana, lugar): qué parte del alimento mandó ese lugar en ese mes en los años **anteriores**. El primer año lleva las suyas: sirve solo de rezago, y
    quien llama no mide nada en él."""
    sale = np.full(toneladas.shape, np.nan)
    for a, m in {*zip(c.anio.tolist(), c.mes.tolist())}:
        antes = (c.mes == m) & (c.anio < max(a, c.anio.min() + 1)) & np.isfinite(total)
        if antes.any():
            sale[(c.mes == m) & (c.anio == a)] = np.nansum(toneladas[antes], axis=0) / total[antes].sum()
    return sale


def exposicion(parte: np.ndarray, categoria: np.ndarray) -> np.ndarray:
    """(semana, categoría): de 0 a 1, cuánto de lo que se espera del alimento viene de lugares en esa categoría."""
    return np.einsum("su,suc->sc", parte, categoria)
