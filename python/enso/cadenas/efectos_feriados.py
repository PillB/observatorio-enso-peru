"""E11: cuánto menos llega a Lima la semana de un feriado. La pregunta y sus reglas son de Métodos: ``docs/tablero/cadenas/efectos-feriados.md``.

Cada feriado se compara con las semanas **libres** más cercanas, antes y después: sin feriado, y sin feriado en las de al lado. Lo que la gente adelanta o repone no entra en la vara,
y la emergencia, el crecimiento y la temporada, que cambian despacio, se descuentan solos.

Manda el sorteo: feriados falsos puestos en semanas libres. Remuestrear los casos da un rango angosto, porque varios feriados comparten vara.
"""

from __future__ import annotations

from datetime import date, timedelta
from typing import Iterator, Mapping, NamedTuple, Optional, Sequence

import numpy as np

from .efectos import Rango
from .efectos_panel import Calendario, normal, porcentaje
from .pronostico_panel import lunes_de, semana_de

#: (mes, día) → (clase, desde qué año es feriado en todo el país). Los de siempre llevan 0; los otros, el año de su ley: 31381, 31530, 31822 y 31788.
FIJOS = {(1, 1): ("fin de año", 0), (5, 1): ("1 de mayo", 0), (6, 29): ("29 de junio", 0), (7, 28): ("Fiestas Patrias", 0), (7, 29): ("Fiestas Patrias", 0),
         (8, 30): ("30 de agosto", 0), (10, 8): ("8 de octubre", 0), (11, 1): ("1 de noviembre", 0), (12, 8): ("8 de diciembre", 0), (12, 25): ("fin de año", 0),
         (12, 9): ("9 de diciembre", 2022), (8, 6): ("6 de agosto", 2022), (7, 23): ("23 de julio", 2023), (6, 7): ("7 de junio", 2024)}
SANTA = "Semana Santa"
DOMINGO = 6
CUARENTENA = date(2020, 3, 16), date(2020, 6, 30)
#: La vara: cuántas semanas libres de cada lado, y a cuántas de distancia como mucho.
POR_LADO, LEJOS = 2, 6
#: Cuántos feriados falsos se ponen: los que de verdad quedan separados. Cerca de la mitad se queda sin vara, y por eso el rango del sorteo sale más ancho de lo justo.
FALSOS = 32


# --- Las fechas ------------------------------------------------------------------------------------------------------------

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


def feriados(anio: int) -> dict[date, str]:
    """Fecha → clase. Sin los «días no laborables», que obligan solo al Estado."""
    santo = pascua(anio)
    return {**{santo - timedelta(days=n): SANTA for n in (3, 2)}, **{date(anio, *d): clase for d, (clase, desde) in FIJOS.items() if anio >= desde}}


def todavia_no(anio: int) -> dict[date, str]:
    """Las fechas que después serían feriado: ese año fueron un día cualquiera."""
    return {date(anio, *d): clase for d, (clase, desde) in FIJOS.items() if anio < desde}


class Semanas(NamedTuple):
    """Una posición por semana de la muestra."""

    #: La clase de su primer feriado de lunes a sábado, o vacío.
    clase: list[str]
    dias: np.ndarray
    #: Sin feriado esa semana, la anterior ni la siguiente, y fuera de la cuarentena.
    libre: np.ndarray
    cuarentena: np.ndarray
    #: «antes» de ser feriado, o feriado en «domingo»: la misma época sin un día de mercado perdido.
    control: list[str]


def semanas(primera: int, cuantas: int) -> Semanas:
    """Mira también la semana de antes y la de después de la muestra: si traen feriado, la del borde no es libre."""
    anios = range(lunes_de(primera - 1).year, lunes_de(primera + cuantas + 1).year + 1)
    clase, dias, control = [""] * (cuantas + 2), np.zeros(cuantas + 2), [""] * (cuantas + 2)

    def en(fechas: Mapping[date, str], domingos: bool) -> Iterator[tuple[int, str]]:
        return ((semana_de(d) - primera + 1, c) for d, c in sorted(fechas.items()) if (d.weekday() == DOMINGO) == domingos and 0 <= semana_de(d) - primera + 1 < cuantas + 2)
    for a in anios:
        for s, c in en(feriados(a), False):
            clase[s], dias[s] = clase[s] or c, dias[s] + 1
    for a in anios:
        for que, fechas, domingos in (("antes", todavia_no(a), False), ("domingo", feriados(a), True)):
            for s, _ in en(fechas, domingos):
                control[s] = control[s] or ("" if clase[s] else que)
    jueves = [lunes_de(primera + s) + timedelta(days=3) for s in range(cuantas)]
    cuarentena, hay = np.array([CUARENTENA[0] <= d <= CUARENTENA[1] for d in jueves]), dias > 0
    return Semanas(clase[1:-1], dias[1:-1], ~(hay[:-2] | hay[1:-1] | hay[2:]) & ~cuarentena, cuarentena, control[1:-1])


# --- La cuenta -------------------------------------------------------------------------------------------------------------

Vara = tuple[list[int], list[int]]


def vara(s: int, libre: np.ndarray) -> Optional[Vara]:
    """Las semanas libres más cercanas de cada lado. Si falta un lado, no hay con qué comparar."""
    antes = [v for v in range(s - 1, max(s - LEJOS, 0) - 1, -1) if libre[v]][:POR_LADO]
    despues = [v for v in range(s + 1, min(s + LEJOS, len(libre) - 1) + 1) if libre[v]][:POR_LADO]
    return (antes, despues) if antes and despues else None


def con_vara(cuales: Sequence[int], libre: np.ndarray) -> dict[int, Vara]:
    return {s: v for s in cuales if (v := vara(s, libre)) is not None}


def cambios(llega: np.ndarray, varas: Mapping[int, Vara], corre: int = 0) -> np.ndarray:
    """(caso, alimento): en % de su vara. ``corre``: la semana de antes (−1) o la de después (1), contra la misma vara."""
    return np.array([100 * llega[s + corre] / ((llega[a].mean(0) + llega[b].mean(0)) / 2) - 100 if 0 <= s + corre < len(llega) else np.full(llega.shape[1], np.nan)
                     for s, (a, b) in varas.items()])


def cifra(de_cada: np.ndarray) -> float:
    """Cada alimento pesa lo mismo, y después cada feriado."""
    return float(np.nanmean(de_cada.mean(1)))


def antes_contra_despues(llega: np.ndarray, varas: Mapping[int, Vara]) -> float:
    """Cuánto más traen las libres de antes que las de después. Si no es casi cero, la vara está torcida."""
    return cifra(np.array([100 * llega[a].mean(0) / llega[b].mean(0) - 100 for a, b in varas.values()]))


def contra_el_mes(llega: np.ndarray, x: Semanas, c: Calendario, cuales: Sequence[int]) -> float:
    """El otro camino: contra lo normal de ese mes en los otros años, sacado de semanas sin feriado ni cuarentena."""
    fuera = (x.dias > 0) | x.cuarentena
    return float(np.nanmean(porcentaje(llega, normal(np.where(fuera[:, None], np.nan, llega), c))[list(cuales)]) - 100)


# --- El sorteo -------------------------------------------------------------------------------------------------------------

def calendario_falso(libre: np.ndarray, rng: np.random.Generator, cuantos: int = FALSOS) -> dict[int, Vara]:
    """Feriados falsos en semanas libres, a 3 semanas o más uno de otro. Ellos y sus vecinas dejan de ser libres, como pasa con los verdaderos."""
    puede, quedan, puestos = libre.copy(), libre.copy(), []
    for s in rng.permutation(np.flatnonzero(libre)):
        if puede[s] and len(puestos) < cuantos:
            puestos.append(int(s))
            puede[max(s - 2, 0):s + 3] = False
            quedan[max(s - 1, 0):s + 2] = False
    return con_vara(puestos, quedan)


def sorteo(llega: np.ndarray, libre: np.ndarray, semilla: int, veces: int) -> np.ndarray:
    """La cifra con cada calendario falso: lo que sale cuando no hay nada."""
    rng = np.random.default_rng(semilla)
    return np.array([cifra(cambios(llega, calendario_falso(libre, rng))) for _ in range(veces)])


def remuestreo(de_cada: np.ndarray, semilla: int, veces: int = 2000) -> np.ndarray:
    casos = de_cada.mean(1)
    return np.random.default_rng(semilla).choice(casos, (veces, len(casos))).mean(1)


def rango(valor: float, falsos: np.ndarray, otra_vez: np.ndarray) -> Rango:
    """El más ancho de los dos, a cada nivel."""
    def lado(nivel: float) -> float:
        bajo, alto = np.quantile(otra_vez, [(1 - nivel) / 2, (1 + nivel) / 2])
        return float(max(np.quantile(np.abs(falsos - falsos.mean()), nivel), valor - bajo, alto - valor))
    return Rango(valor, valor - lado(0.80), valor + lado(0.80), valor - lado(0.95), valor + lado(0.95))


def p_valor(valor: float, falsos: np.ndarray) -> float:
    centro = falsos.mean()
    return float((1 + (np.abs(falsos - centro) >= abs(valor - centro)).sum()) / (1 + len(falsos)))
