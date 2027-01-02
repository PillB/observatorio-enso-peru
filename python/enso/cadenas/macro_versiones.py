"""La misma pregunta de ``macro_efecto`` hecha de otras maneras: sin cada El Niño, solo con el calor, con otros países al lado, mes por mes y con el VAR. Todas se publican y ninguna
se escoge después. Cálculo puro.

Además, la prueba que tiene que dar casi nada: el calor del año **que viene** no puede mover lo que se produce en este.
"""

from __future__ import annotations

from typing import Mapping, NamedTuple, Optional, Sequence

import numpy as np

from . import macro_efecto as e
from .macro_var import _ecuacion_indice, aprende, responde

#: Por debajo de esto el índice es normal o frío.
CALIDO = 0.5
#: Qué parte del efecto puede tener el calor del año que viene sin que se retire la cifra.
TERCIO = 1 / 3


class Dato(NamedTuple):
    """Una cifra de una versión: lo de ese año y lo que falta al terminar el segundo, con su rango y su p."""

    valor: np.ndarray
    rango: np.ndarray
    p: float
    filas: int


def calor(indice: np.ndarray) -> np.ndarray:
    """Solo lo que pasa de ``CALIDO``."""
    return np.maximum(indice - CALIDO, 0)


def de(pruebas: Mapping[str, e.Prueba]) -> dict[str, Dato]:
    return {k: Dato(p.medida.valor, p.rango, p.p, p.medida.filas) for k, p in pruebas.items()}


def con(columnas: Sequence[np.ndarray], largo: int) -> np.ndarray:
    """Las ondas lentas y algo más que se descuenta: su crecimiento en los mismos doce meses y en los doce de antes."""
    return np.column_stack([e.ondas(largo)] + [x for c in columnas for x in (c, e._atras(c, e.ANIO))])


def por_ventana(de_cada_anio: Mapping[int, float], primer_mes: int, largo: int) -> np.ndarray:
    """El crecimiento de un país que solo da años enteros, en doce meses que empiezan en cualquiera: se reparte entre los dos años que tocan."""
    def uno(m: int) -> float:
        anio, parte = divmod(m, 12)
        nada = float("nan")
        despues = de_cada_anio.get(anio + 1, nada) if parte else 0.0
        return ((12 - parte) * de_cada_anio.get(anio, nada) + parte * despues) / 12

    return np.array([uno(primer_mes + t) for t in range(largo)])


def anio_que_viene(y: np.ndarray, indice: np.ndarray) -> tuple[float, float]:
    """Puntos por grado del calor de los doce meses que **siguen**, puesto al lado del verdadero, y su error."""
    c = e.causas(indice)
    sigue = np.concatenate([c[e.ANIO:, 0], np.full(e.ANIO, np.nan)])
    x = np.column_stack([sigue, c, np.ones(len(c)), e.ondas(len(c))])
    filas = np.flatnonzero(np.isfinite(y) & np.isfinite(x).all(axis=1))
    b = np.linalg.lstsq(x[filas], y[filas], rcond=None)[0]
    return float(b[0]), float(np.sqrt(e.newey_west(x[filas], y[filas] - x[filas] @ b, filas)[0, 0]))


def sorpresa(indice: np.ndarray, historia: np.ndarray) -> np.ndarray:
    """Lo que el índice se apartó de lo que sus seis meses anteriores hacían esperar."""
    b, k = _ecuacion_indice(historia), 6
    sale = np.full(len(indice), np.nan)
    for t in range(k, len(indice)):
        sale[t] = indice[t] - b[0] - b[1:] @ indice[t - k:t][::-1]
    return sale


def _adelante(x: np.ndarray, h: int) -> np.ndarray:
    return np.concatenate([x[h:], np.full(h, np.nan)])


def mes_por_mes(y: np.ndarray, indice: np.ndarray, historia: np.ndarray) -> np.ndarray:
    """Proyecciones locales. Por cada grado sostenido un año, en %: lo que falta el primer año y lo que falta en el segundo.

    ``y``: el nivel de cada mes. Cada mes se compara con el mismo del último año antes de la sorpresa. Se junta lo perdido en doce meses y se divide entre los grados que esa sorpresa dejó
    en el primer año, para que se pueda poner al lado de la cuenta principal.
    """
    golpe, ondas = sorpresa(indice, historia), e.ondas(len(y))
    atras = np.column_stack([e._atras(indice, k) for k in (1, 2, 3)])
    x = np.column_stack([golpe, atras, e._atras(e.crece(y), e.ANIO), np.ones(len(y)), ondas])
    usual = np.exp(e._suma(np.log(y), e.ANIO) / e.ANIO)

    def cambia(z: np.ndarray, h: int) -> float:
        filas = np.isfinite(z) & np.isfinite(x).all(axis=1)
        return float(np.linalg.lstsq(x[filas], z[filas], rcond=None)[0][0])

    def falta(h: int) -> float:
        antes = e._atras(y, e.ANIO - h % e.ANIO) if h % e.ANIO else e._atras(y, e.ANIO)
        return cambia(100 * (_adelante(y, h) - antes) / e._atras(usual, e.ANIO), h)

    grados = np.mean([cambia(_adelante(indice, h), h) for h in range(e.ANIO)])
    return np.array([np.mean([falta(h) for h in range(a, a + e.ANIO)]) for a in (0, e.ANIO)]) / grados


def con_var(logaritmos: np.ndarray, indice: np.ndarray, historia: np.ndarray, primer_mes: int) -> np.ndarray:
    """(serie, 2): cuánto falta, en %, el año de un grado más y el siguiente, según el VAR bayesiano."""
    grados = np.concatenate([np.ones(e.ANIO), np.zeros(e.ANIO)])
    r = 100 * responde(aprende(logaritmos, indice, primer_mes, historia=historia), grados)
    return np.column_stack([r[:e.ANIO].mean(axis=0), r[e.ANIO:].mean(axis=0)])


def veredicto(d: Dato, viene: tuple[float, float], nivel: float = e.NIVEL) -> str:
    """La palabra que le toca: «se retira» si el año que viene da un tercio de la cifra mayor o más."""
    if d.p > nivel:
        return "no se ve"
    mayor = float(np.abs(d.valor[:e.DECIDEN]).max())
    return "se retira" if abs(viene[0]) >= TERCIO * mayor else "asociación"


def sin(resultados: Mapping[str, np.ndarray], desde: int, hasta: int) -> dict[str, np.ndarray]:
    return {k: e.sin_tramo(y, desde, hasta) for k, y in resultados.items()}


def version(resultados: Mapping[str, np.ndarray], indice: np.ndarray, falsos: Sequence[np.ndarray], otras: Optional[np.ndarray] = None) -> dict[str, Dato]:
    return de(e.familia(resultados, indice, falsos, otras))
