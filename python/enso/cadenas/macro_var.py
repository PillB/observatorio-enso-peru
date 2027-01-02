"""Un VAR bayesiano mensual del país con el índice de la costa como golpe de afuera. Cálculo puro, sin datos ni archivos.

Cada mes depende de los doce anteriores de todas las series, del mes del año y del índice de la costa. El índice tiene su propia ecuación y nada del Perú entra en ella.
La previa es la de Minnesota, con la suma de coeficientes de Doan, Litterman y Sims: sin datos que digan otra cosa, cada serie se queda donde estaba. Cuánto pesa se escoge por la
verosimilitud marginal (Giannone, Lenza y Primiceri, 2015), que con esta previa tiene fórmula exacta.
"""

from __future__ import annotations

from itertools import product
from typing import NamedTuple, Optional, Sequence

import numpy as np

REZAGOS = 12
#: Cuántos meses antes se mira el índice. Ya es un promedio de tres meses, así que no hace falta cada uno.
REZAGOS_INDICE = (0, 3, 6, 9, 12)
REZAGOS_PROPIOS = 6
ANIO = 12
#: Cuánto se deja mover a los coeficientes: los de las series, y los del índice por cada grado.
AJUSTES = tuple(product((0.05, 0.1, 0.2, 0.4), (0.02, 0.1, 0.5)))
SUMA = 1.0
LIBRE = 1e3


class Previa(NamedTuple):
    media: np.ndarray
    #: Precisión de cada coeficiente, por unidad de varianza de la ecuación.
    precision: np.ndarray
    escala: np.ndarray
    grados: int


class Ajuste(NamedTuple):
    coef: np.ndarray
    covarianza: np.ndarray
    verosimilitud: float


class Modelo(NamedTuple):
    coef: np.ndarray
    covarianza: np.ndarray
    #: La ecuación del índice: constante y sus meses anteriores. ``None``: un modelo que no lo conoce.
    indice: Optional[np.ndarray]


def sigmas(y: np.ndarray) -> np.ndarray:
    """Cuánto se mueve cada serie de un mes a otro, quitado lo usual de cada mes del año. Un mes vacío no cuenta."""
    d = np.diff(y, axis=0)
    fase = np.arange(len(d)) % ANIO
    for m in range(ANIO):
        d[fase == m] -= np.nanmean(d[fase == m], axis=0)
    return np.nanstd(d, axis=0)


def _fijas(mes: int) -> np.ndarray:
    """Constante y once meses del año."""
    x = np.zeros(ANIO)
    x[0] = 1
    if mes % ANIO:
        x[mes % ANIO] = 1
    return x


def _del_indice(indice: Optional[np.ndarray], t: int) -> np.ndarray:
    return np.zeros(0) if indice is None else indice[[t - k for k in REZAGOS_INDICE]]


def fila(y: np.ndarray, indice: Optional[np.ndarray], t: int, primer_mes: int) -> np.ndarray:
    """Lo que explica el mes ``t``: los rezagos, de más nuevo a más viejo, el mes del año y el índice."""
    return np.concatenate([y[t - REZAGOS:t][::-1].ravel(), _fijas(primer_mes + t), _del_indice(indice, t)])


def filas(y: np.ndarray, indice: Optional[np.ndarray], primer_mes: int) -> tuple[np.ndarray, np.ndarray]:
    """Solo los meses en que está todo: así se dejan fuera los de la pandemia, poniéndolos vacíos."""
    x = np.array([fila(y, indice, t, primer_mes) for t in range(REZAGOS, len(y))])
    sirve = np.isfinite(x).all(axis=1) & np.isfinite(y[REZAGOS:]).all(axis=1)
    return x[sirve], y[REZAGOS:][sirve]


def previa(s: np.ndarray, ajuste: tuple[float, float], con_indice: bool) -> Previa:
    n, (serie, grado) = len(s), ajuste
    de_rezago = [(k * s / serie) ** 2 for k in range(1, REZAGOS + 1)]
    del_indice = np.full(len(REZAGOS_INDICE) if con_indice else 0, grado ** -2)
    precision = np.concatenate([*de_rezago, np.full(ANIO, LIBRE ** -2), del_indice])
    media = np.zeros((len(precision), n))
    media[:n] = np.eye(n)
    return Previa(media, precision, np.diag(s ** 2), n + 2)


def _gamma_multi(a: float, n: int) -> float:
    from math import lgamma

    return sum(lgamma(a - j / 2) for j in range(n))


def _logdet(m: np.ndarray) -> float:
    return float(np.linalg.slogdet(m)[1])


def ajusta(x: np.ndarray, y: np.ndarray, p: Previa) -> Ajuste:
    """La posterior normal y Wishart inversa, y la verosimilitud marginal de los datos."""
    t, n = y.shape
    v = x.T @ x + np.diag(p.precision)
    previo = p.precision[:, None] * p.media
    coef = np.linalg.solve(v, previo + x.T @ y)
    s = p.escala + y.T @ y + p.media.T @ previo - coef.T @ v @ coef
    s = (s + s.T) / 2
    d = p.grados
    ver = (-n * t / 2 * np.log(np.pi) + _gamma_multi((t + d) / 2, n) - _gamma_multi(d / 2, n)
           + n / 2 * (float(np.log(p.precision).sum()) - _logdet(v)) + d / 2 * _logdet(p.escala) - (t + d) / 2 * _logdet(s))
    return Ajuste(coef, s / (t + d - n - 1), float(ver))


def _suma_coeficientes(y: np.ndarray, columnas: int) -> tuple[np.ndarray, np.ndarray]:
    """Filas inventadas que dicen: si una serie estuvo un año en un nivel, se queda en él."""
    nivel = np.diag(np.nanmean(y[:REZAGOS], axis=0) / SUMA)
    x = np.zeros((len(nivel), columnas))
    x[:, :len(nivel) * REZAGOS] = np.tile(nivel, REZAGOS)
    return x, nivel


def _ecuacion_indice(indice: np.ndarray) -> np.ndarray:
    k = REZAGOS_PROPIOS
    x = np.array([np.concatenate([[1.0], indice[t - k:t][::-1]]) for t in range(k, len(indice))])
    return np.linalg.lstsq(x, indice[k:], rcond=None)[0]


def aprende(y: np.ndarray, indice: Optional[np.ndarray], primer_mes: int, *, historia: Optional[np.ndarray] = None,
            ajustes: Sequence[tuple[float, float]] = AJUSTES) -> Modelo:
    """``y``: logaritmos, un mes por fila. ``historia``: el índice desde antes, para aprender cómo sigue; si falta, el mismo tramo."""
    x, yy = filas(y, indice, primer_mes)
    xs, ys = _suma_coeficientes(y, x.shape[1])
    s, con = sigmas(y), indice is not None
    unicos = ajustes if con else sorted({(a, 1.0) for a, _ in ajustes})

    def uno(a: tuple[float, float]) -> tuple[float, Ajuste]:
        p = previa(s, a, con)
        todo = ajusta(np.vstack([x, xs]), np.vstack([yy, ys]), p)
        return todo.verosimilitud - ajusta(xs, ys, p).verosimilitud, todo

    mejor = max((uno(a) for a in unicos), key=lambda r: r[0])[1]
    return Modelo(mejor.coef, mejor.covarianza, _ecuacion_indice(indice if historia is None else historia) if con else None)


def sigue_indice(ecuacion: np.ndarray, indice: np.ndarray, hasta: int) -> np.ndarray:
    """El índice conocido, y después lo que dice su ecuación."""
    sale = list(indice)
    while len(sale) < hasta:
        sale.append(float(ecuacion[0] + ecuacion[1:] @ np.array(sale[-REZAGOS_PROPIOS:])[::-1]))
    return np.array(sale)


def _completa(media: np.ndarray, sabido: np.ndarray, cov: np.ndarray) -> np.ndarray:
    """Un mes del que se conoce solo una parte, como los precios, que salen antes que el PBI: lo demás se corrige con lo que suele acompañarlo."""
    hay = np.isfinite(sabido)
    if not hay.any():
        return media
    sale = media + cov[:, hay] @ np.linalg.solve(cov[np.ix_(hay, hay)], sabido[hay] - media[hay])
    sale[hay] = sabido[hay]
    return sale


def pronostica(m: Modelo, y: np.ndarray, indice: Optional[np.ndarray], primer_mes: int, hasta: int) -> np.ndarray:
    """Los logaritmos de cada mes hasta la fila ``hasta``. ``y`` puede traer al final meses con una parte vacía. ``indice``: lo que se conoce, o también lo que se supone."""
    n = y.shape[1]
    completas = np.flatnonzero(np.isfinite(y).all(axis=1))
    ultimo = int(completas[-1])
    todo = np.vstack([y, np.full((max(0, hasta - len(y)), n), np.nan)])
    camino = None if m.indice is None else sigue_indice(m.indice, indice, hasta)
    for t in range(ultimo + 1, hasta):
        todo[t] = _completa(fila(todo, camino, t, primer_mes) @ m.coef, todo[t], m.covarianza)
    return todo


def responde(m: Modelo, grados: np.ndarray) -> np.ndarray:
    """Cuánto cambia cada logaritmo, mes por mes, si el índice está ``grados`` por encima de lo que iba a estar. Nada más cambia."""
    n, largo = m.coef.shape[1], len(grados)
    sale, antes = np.zeros((largo + REZAGOS, n)), np.concatenate([np.zeros(REZAGOS_INDICE[-1]), grados])
    del_indice, de_rezagos = m.coef[-len(REZAGOS_INDICE):], m.coef[:n * REZAGOS]
    for t in range(largo):
        r = t + REZAGOS
        sale[r] = sale[r - REZAGOS:r][::-1].ravel() @ de_rezagos + _del_indice(antes, t + REZAGOS_INDICE[-1]) @ del_indice
    return sale[REZAGOS:]
