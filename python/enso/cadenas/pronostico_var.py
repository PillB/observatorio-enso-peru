"""Vector autorregresivo bayesiano (Minnesota): los cinco alimentos juntos, cada uno con el pasado de todos.

Es el clásico para series que se empujan entre sí. Con pocas semanas se aprendería el ruido, así que parte de «cada serie sigue donde está» y se aparta solo si
los datos insisten (Litterman, 1986). Cuánto insistir lo decide la propia historia: el encogimiento general con más verosimilitud marginal
(Giannone, Lenza y Primiceri, 2015). Las series de este modelo son un solo punto por semana, el último día conocido, y no una media.
"""

from __future__ import annotations

from functools import partial
from typing import NamedTuple, Sequence

import numpy as np

from .pronostico_bases import Modelo, Pregunta, historia_de, ultimo_dato
from .pronostico_panel import DatosNoSirven, Vista
from .pronostico_rasgos import OTRA, Causa, con_causas

REZAGOS = 4
ENCOGE = (0.02, 0.05, 0.1, 0.2, 0.4)
SORTEOS = 2000


def _log_gamma(n: int, x: float) -> float:
    from math import lgamma

    return sum(lgamma(x - k / 2) for k in range(n))


class _Ajuste(NamedTuple):
    pesos: np.ndarray  # (regresor, serie)
    raiz: np.ndarray  # de la covarianza de los regresores
    escala: np.ndarray  # de la covarianza de los errores
    grados: int
    verosimilitud: float


def _previas(y: np.ndarray, encoge: float) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Lo que se cree antes de ver los datos: cada serie, un paseo al azar; los rezagos lejanos y las otras series, casi nada."""
    n = y.shape[1]
    s2 = np.array([np.var(np.diff(y[:, k]), ddof=1) for k in range(n)])
    precision = np.concatenate([(lag ** 2) * s2 / encoge ** 2 for lag in range(1, REZAGOS + 1)] + [[1e-6]])
    centro = np.vstack([np.eye(n), np.zeros((n * (REZAGOS - 1) + 1, n))])
    return centro, precision, s2


def _ajusta(y: np.ndarray, encoge: float) -> _Ajuste:
    """Posterior conjugada (normal con Wishart inversa) y su verosimilitud marginal, en forma cerrada."""
    t, n = y.shape[0] - REZAGOS, y.shape[1]
    x = np.column_stack([*(y[REZAGOS - lag:-lag] for lag in range(1, REZAGOS + 1)), np.ones(t)])
    centro, precision, s2 = _previas(y, encoge)
    v = x.T @ x + np.diag(precision)
    pesos = np.linalg.solve(v, x.T @ y[REZAGOS:] + precision[:, None] * centro)
    e, d = y[REZAGOS:] - x @ pesos, pesos - centro
    antes, despues = n + 2, n + 2 + t
    escala = np.diag(s2) + e.T @ e + d.T @ (precision[:, None] * d)
    logdet = np.linalg.slogdet
    ver = (0.5 * n * (np.log(precision).sum() - logdet(v)[1]) + 0.5 * antes * np.log(s2).sum() - 0.5 * despues * logdet(escala)[1]
           + _log_gamma(n, despues / 2) - _log_gamma(n, antes / 2))
    return _Ajuste(pesos, np.linalg.cholesky(np.linalg.inv(v)), escala, despues, float(ver))


def _simula(y: np.ndarray, a: _Ajuste, pasos: int, azar: np.random.Generator) -> np.ndarray:
    """(sorteo, paso, serie): cada sorteo con sus propios pesos y su propia covarianza, para que el rango incluya que no los conocemos."""
    n, salen = y.shape[1], np.empty((SORTEOS, pasos, y.shape[1]))
    raiz_inversa = np.linalg.cholesky(np.linalg.inv(a.escala))
    for s in range(SORTEOS):
        g = raiz_inversa @ azar.normal(size=(n, a.grados))
        raiz = np.linalg.cholesky(np.linalg.inv(g @ g.T))
        pesos = a.pesos + a.raiz @ azar.normal(size=a.pesos.shape) @ raiz.T
        pasado = y[-REZAGOS:][::-1].copy()
        for k in range(pasos):
            nuevo = np.append(pasado.ravel(), 1.0) @ pesos + raiz @ azar.normal(size=n)
            salen[s, k], pasado = nuevo, np.vstack([nuevo, pasado[:-1]])
    return salen


def _rellena(y: np.ndarray, nombre: str) -> np.ndarray:
    """En línea recta entre lados; al final, el último dato. Más de un cuarto de huecos no se rellena."""
    hay = np.isfinite(y)
    if hay.mean() < 0.75:
        raise DatosNoSirven(f"«{nombre}» tiene solo {int(hay.sum())} de {len(y)} semanas")
    k = np.arange(len(y))
    return np.interp(k, k[hay], y[hay])


def _punto(vista: Vista, objetivo: tuple[str, str], sigue: bool) -> np.ndarray:
    """Un punto por semana. Con ``sigue``, las toneladas de las semanas ya terminadas van enteras: recortadas a los días que hoy se conocen, casi la mitad de las
    del limón no alcanza el mínimo y no queda historia."""
    h = historia_de(vista, *objetivo)
    return h.y if sigue and objetivo[0].startswith("ingreso") else h.dia


def _series(vista: Vista, p: Pregunta, juego: str, causas: Sequence[Causa], sigue: bool) -> np.ndarray:
    pares = list(p.objetivos)
    if juego != "P":
        pares += [(f"{OTRA[s.split('.')[0]]}.{s.split('.')[1]}", lugar) for s, lugar in p.objetivos]
    columnas = [_rellena(_punto(vista, o, sigue), o[0]) for o in pares]
    if juego == "PIC":
        con_causas(vista, p, causas)
        de_cada_uno = [s.split(".")[1] for s, _ in p.objetivos]
        columnas += [_rellena(vista.de(c.serie, lugar), f"{c.serie} de {lugar}") for c in causas for lugar in (de_cada_uno if c.por_alimento else [c.lugar])]
    return np.column_stack(columnas)


def _var(juego: str, causas: Sequence[Causa], vista: Vista, p: Pregunta, sigue: bool = False) -> np.ndarray:
    y = _series(vista, p, juego, causas, sigue)
    atraso = max(len(y) - 1 - ultimo_dato(historia_de(vista, *o).vista) for o in p.objetivos)
    if atraso > int(sigue):
        raise DatosNoSirven(f"el último dato es de hace {atraso + 1} semanas: este modelo parte de la semana que acaba de terminar")
    centro, ancho = y.mean(0), y.std(0)
    y = (y - centro) / ancho
    a = max((_ajusta(y, e) for e in ENCOGE), key=lambda r: r.verosimilitud)
    caminos = _simula(y, a, max(p.horizontes), np.random.default_rng(vista.origen.toordinal()))[:, :, :len(p.objetivos)]
    q = np.quantile(caminos * ancho[:len(p.objetivos)] + centro[:len(p.objetivos)], p.niveles, axis=0)
    return np.exp(np.moveaxis(q[:, [h - 1 for h in p.horizontes]], (0, 1, 2), (2, 1, 0)))


def var(juego: str = "P", causas: Sequence[Causa] = (), sigue: bool = False) -> Modelo:
    """``sigue``: si de la última semana se sabe muy poco, parte de la anterior en vez de callar. El del puesto calla: así se examinó y se firmó."""
    return partial(_var, juego, tuple(causas), sigue=sigue)
