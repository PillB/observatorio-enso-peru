"""La prueba de azar: ¿qué efecto saldría si la lluvia hubiera sido la de otros años?

Se cambia la lluvia de cada campaña (julio a junio) por la de otra campaña entera desde 1981, con su mapa y su orden, y se vuelve a estimar. Así se respeta que
llueva junto en provincias vecinas y varias semanas seguidas. Lo que se compara es el efecto entre su error, para que un año extremo no estire el rango.

De ahí sale también **el efecto más chico que se podría ver**, sin mirar el verdadero: si es mayor que lo creíble, se escribe «no se puede saber» y no se estima.
"""

from __future__ import annotations

from types import MappingProxyType
from typing import Iterator, Mapping, NamedTuple, Sequence

import numpy as np

from .efectos_lp import Panel, Tramo, columnas_causa, columnas_resultado, junta, parte, por_semana, resultado_de, resumenes

SEMANAS_CAMPANIA = 52
NIVEL, PODER = 0.05, 0.80


class Azar(NamedTuple):
    """Una fila por sorteo y una columna por medida."""

    medidas: tuple[str, ...]
    valor: np.ndarray
    error: np.ndarray

    def t(self, medida: str) -> np.ndarray:
        j = self.medidas.index(medida)
        return self.valor[:, j] / self.error[:, j]


# --- La lluvia de otras campañas -------------------------------------------------------------------------------------------

def _inicios(campania: np.ndarray) -> dict[int, tuple[int, int]]:
    """De cada campaña, en qué fila empieza y cuántas semanas tiene."""
    cuales, desde, cuantas = np.unique(campania, return_index=True, return_counts=True)
    return {int(c): (int(d), int(n)) for c, d, n in zip(cuales, desde, cuantas)}


def donantes(campania: np.ndarray) -> list[int]:
    """Las campañas enteras."""
    return [c for c, (_, n) in _inicios(campania).items() if n >= SEMANAS_CAMPANIA]


def reparto(campania: np.ndarray, desde: int, hasta: int, rng: np.random.Generator) -> np.ndarray:
    """Qué semana de la historia va en cada semana de la muestra ``[desde, hasta)``. Ninguna campaña queda en su propio lugar: sería mirar la verdadera."""
    ini = _inicios(campania)
    lugares = np.unique(campania[desde:hasta])
    pone = donantes(campania)
    while True:
        sale = rng.choice(pone, len(lugares), replace=False)
        if (sale != lugares).all():
            break
    de = dict(zip(lugares.tolist(), sale.tolist()))
    filas = np.empty(hasta - desde, dtype=int)
    for n, s in enumerate(range(desde, hasta)):
        propia, otra = int(campania[s]), de[int(campania[s])]
        largo = ini[propia][1]
        # Una campaña cortada al empezar la historia se cuenta desde el final, para que diciembre caiga en diciembre.
        va = s - ini[propia][0] + (SEMANAS_CAMPANIA - largo if largo < SEMANAS_CAMPANIA and ini[propia][0] == 0 else 0)
        filas[n] = ini[otra][0] + min(va, ini[otra][1] - 1)
    return filas


# --- Repetir la cuenta -----------------------------------------------------------------------------------------------------

class Listo(NamedTuple):
    """Lo que no cambia entre sorteos: las filas, el resultado sin efectos fijos y sus rezagos."""

    p: Panel
    ts: Mapping[int, Tramo]
    y: Mapping[int, np.ndarray]
    rezagos: Mapping[int, np.ndarray]


def prepara(p: Panel, ts: Mapping[int, Tramo], rezagos: Sequence[int] = ()) -> Listo:
    y = {h: resultado_de(p, t) for h, t in ts.items()}
    return Listo(p, ts, y, {h: columnas_resultado(p.resultado, t, rezagos) for h, t in ts.items()})


def con_causa(a: Listo, causa: np.ndarray, mas: Mapping[str, Mapping[int, float]] = MappingProxyType({})) -> dict[str, tuple[float, float]]:
    """Todas las medidas, con otra causa puesta en el mismo panel. ``mas``: otras cifras, cada una con su nombre, sus distancias y sus pesos."""
    partes = {h: parte(t, a.y[h], np.hstack([columnas_causa(causa, t, a.p.aislada), a.rezagos[h]]), a.p.grupo, len(causa)) for h, t in a.ts.items()}
    return {**{str(h): tuple(m) for h, m in por_semana(partes).items()}, **{n: tuple(m) for n, m in resumenes(partes, a.p.desde).items()},
            **{n: tuple(junta(partes, w)) for n, w in mas.items()}}


def sortea(a: Listo, causas: Iterator[np.ndarray], mas: Mapping[str, Mapping[int, float]] = MappingProxyType({})) -> Azar:
    filas = [con_causa(a, c, mas) for c in causas]
    medidas = tuple(filas[0])
    todo = np.array([[f[m] for m in medidas] for f in filas])
    return Azar(medidas, todo[:, :, 0], todo[:, :, 1])


# --- Lo que se lee de los sorteos ------------------------------------------------------------------------------------------

def vara(z: Azar, medida: str, nivel: float = NIVEL) -> float:
    """Cuántos errores tiene que medir el efecto para que el azar llegue ahí solo ``nivel`` de las veces."""
    return float(np.quantile(np.abs(z.t(medida)), 1 - nivel, method="higher"))


def p_valor(z: Azar, medida: str, t: float) -> float:
    return float((1 + (np.abs(z.t(medida)) >= abs(t)).sum()) / (1 + len(z.valor)))


def detectable(z: Azar, medida: str, signo: int = -1, nivel: float = NIVEL, poder: float = PODER) -> float:
    """El efecto más chico, en la dirección ``signo``, que pasaría la vara en ``poder`` de las veces.

    Es exacto: sumar un efecto de tamaño D mueve cada sorteo en D y no toca su error."""
    j = z.medidas.index(medida)
    return float(np.quantile(vara(z, medida, nivel) * z.error[:, j] - signo * z.valor[:, j], poder, method="higher"))
