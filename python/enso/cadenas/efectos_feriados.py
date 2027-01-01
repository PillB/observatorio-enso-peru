"""E11: cuánto menos llega a Lima la semana de un feriado, y cuánto de eso entra la semana antes o la siguiente.

Un feriado es igual para todos los alimentos: no hay con quién comparar en la misma semana. Se compara con las otras semanas de ese mes y de esa campaña, y por eso la prueba
de azar no puede usar el calendario de otra campaña, que cae casi en las mismas fechas: corre el de cada campaña un número distinto de semanas.

Lo que no alcanza a separar: algo que pase todos los años en esa misma semana y no sea el feriado. Para eso están las fechas que todavía no eran feriado y las que caen en domingo.
"""

from __future__ import annotations

from datetime import date, timedelta
from pathlib import Path
from typing import Mapping, NamedTuple, Sequence

import numpy as np

from .efectos_azar import Azar
from .efectos_enlaces import Muestra, muestra
from .efectos_lluvia import ALIMENTOS, toneladas
from .efectos_lp import Medida, Panel, Tramo, junta, parte, resultado_de, tramo
from .efectos_panel import Calendario, fijos, normal, porcentaje
from .pronostico_panel import lunes_de, semana_de

#: (mes, día) → desde qué año es feriado en todo el país. Los de siempre llevan 0. Las leyes 31381, 31530, 31788 y 31822 agregaron los cuatro últimos.
FIJOS = {(1, 1): 0, (5, 1): 0, (6, 29): 0, (7, 28): 0, (7, 29): 0, (8, 30): 0, (10, 8): 0, (11, 1): 0, (12, 8): 0, (12, 25): 0,
         (12, 9): 2022, (8, 6): 2022, (7, 23): 2023, (6, 7): 2024}
DOMINGO = 6
#: Semanas alrededor que se estiman a la vez. Si antes y después entra de más, compararse con ellas agranda la caída; y antes de Año Nuevo está Navidad.
CERCA = (0, -2, -1, 1, 2)


def pascua(anio: int) -> date:
    """El domingo de Pascua (Meeus, Jones y Butcher)."""
    a, (b, c) = anio % 19, divmod(anio, 100)
    d, e = divmod(b, 4)
    g = (8 * b + 13) // 25
    h = (19 * a + b - d - g + 15) % 30
    i, k = divmod(c, 4)
    x = (32 + 2 * e + 2 * i - h - k) % 7
    m = (a + 11 * h + 22 * x) // 451
    mes, dia = divmod(h + x - 7 * m + 114, 31)
    return date(anio, mes, dia + 1)


def feriados(anio: int) -> tuple[date, ...]:
    santo = pascua(anio)
    return tuple(sorted([santo - timedelta(days=3), santo - timedelta(days=2), *(date(anio, *d) for d, desde in FIJOS.items() if anio >= desde)]))


def todavia_no(anio: int) -> tuple[date, ...]:
    """Las fechas que después serían feriado: ese año fueron un día cualquiera."""
    return tuple(sorted(date(anio, *d) for d, desde in FIJOS.items() if anio < desde))


class Dias(NamedTuple):
    """Cuáles fechas se marcan en cada semana, de lunes a sábado. El domingo casi no llega nada con o sin feriado: va aparte."""

    feriado: np.ndarray
    domingo: np.ndarray
    no_todavia: np.ndarray


def marca(fechas: Sequence[date], primera: int, semanas: int) -> np.ndarray:
    sale = np.zeros(semanas)
    for d in fechas:
        if 0 <= semana_de(d) - primera < semanas:
            sale[semana_de(d) - primera] = 1
    return sale


def dias(primera: int, semanas: int) -> Dias:
    anios = range(lunes_de(primera).year, lunes_de(primera + semanas).year + 1)
    todos, antes = [d for a in anios for d in feriados(a)], [d for a in anios for d in todavia_no(a)]
    en_semana = marca([d for d in todos if d.weekday() != DOMINGO], primera, semanas)

    def solos(fechas: Sequence[date]) -> np.ndarray:
        """Si en esa semana hay además un feriado de verdad, no sirve de comparación."""
        return marca(fechas, primera, semanas) * (1 - en_semana)
    return Dias(en_semana, solos([d for d in todos if d.weekday() == DOMINGO]), solos([d for d in antes if d.weekday() != DOMINGO]))


# --- La cuenta -------------------------------------------------------------------------------------------------------------

#: Lo que se mide: la semana del feriado, lo de cada semana de al lado, y cuánto falta al juntar la de antes, la del feriado y la siguiente.
ESA, NETO = "0", "tres-semanas"
PESOS: dict[str, Mapping[int, float]] = {**{str(k): {k: 1.0} for k in CERCA}, NETO: {-1: 1.0, 0: 1.0, 1: 1.0}}


class Cuenta(NamedTuple):
    """Lo que no cambia si se cambian las fechas."""

    p: Panel
    t: Tramo
    y: np.ndarray


def panel(llega: np.ndarray, en_semana: np.ndarray, c: Calendario) -> Panel:
    """(semana, alimento), en % de lo normal de ese mes en los otros años. **Lo normal sale de semanas sin feriado**: si no, el feriado se compararía en parte consigo mismo."""
    n = llega.shape[1]
    normales = normal(np.where(en_semana[:, None] > 0, np.nan, llega), c)
    return Panel(porcentaje(llega, normales), np.zeros((len(llega), n, 1)), np.ones(llega.shape), fijos(c, n, False), np.arange(n))


def prepara(p: Panel) -> Cuenta:
    t = tramo(p, 0)
    return Cuenta(p, t, resultado_de(p, t))


def _cerca(marcas: np.ndarray, t: Tramo) -> np.ndarray:
    """Una columna por semana de ``CERCA``. ``marcas`` trae dos semanas más a cada lado: la última de la muestra también tiene un feriado por delante."""
    return np.stack([marcas[t.semana + 2 - k] for k in CERCA], axis=1)


def efectos(c: Cuenta, marcas: np.ndarray, descuenta: Sequence[np.ndarray] = ()) -> dict[str, Medida]:
    """Cuánto cambia lo que llega, ``k`` semanas después de una semana marcada. ``descuenta``: otras fechas que se tienen en cuenta y no se miden."""
    x = np.hstack([_cerca(m, c.t) for m in (marcas, *descuenta)]) * c.t.raiz[:, None]
    salen = {}
    for nombre, pesos in PESOS.items():
        combina = np.zeros(x.shape[1])
        combina[[CERCA.index(k) for k in pesos]] = list(pesos.values())
        salen[nombre] = junta({0: parte(c.t, c.y, x, c.p.grupo, len(c.p.resultado), combina)}, {0: 1.0})
    return salen


def corrido(marcas: np.ndarray, campania: np.ndarray, rng: np.random.Generator) -> np.ndarray:
    """Las mismas semanas marcadas, cada campaña corrida por su cuenta: guarda cuántas hay y cuáles van seguidas."""
    sale = np.empty_like(marcas)
    for a in np.unique(campania):
        suyas = np.flatnonzero(campania == a)
        sale[suyas] = np.roll(marcas[suyas], rng.integers(1, max(len(suyas), 2)))
    return sale


def al_azar(c: Cuenta, marcas: np.ndarray, campania: np.ndarray, semilla: int, veces: int) -> Azar:
    rng = np.random.default_rng(semilla)
    salen = [efectos(c, corrido(marcas, campania, rng)) for _ in range(veces)]
    return Azar(tuple(PESOS), np.array([[m[k].valor for k in PESOS] for m in salen]), np.array([[m[k].error for k in PESOS] for m in salen]))


# --- Una fecha conocida, para la pantalla ----------------------------------------------------------------------------------

#: A cuántas semanas de la fecha se busca con qué compararla.
ALREDEDOR = 4


def contra_sus_vecinas(llega: np.ndarray, en_semana: np.ndarray, primera: int, fechas: Sequence[date]) -> np.ndarray:
    """(fecha, alimento): la semana de cada feriado, en % de las semanas **sin feriado** a 4 o menos de distancia. Describe; no dice por qué."""
    salen = []
    for d in fechas:
        s = semana_de(d) - primera
        vecinas = [v for v in range(max(s - ALREDEDOR, 0), min(s + ALREDEDOR + 1, len(llega))) if not en_semana[v]]
        salen.append(100 * llega[s] / np.nanmean(llega[vecinas], axis=0))
    return np.array(salen)
