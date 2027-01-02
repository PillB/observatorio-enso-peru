"""Cuánto crecen de menos la producción y de más la comida en un año con la costa más caliente. Cálculo puro, sin datos ni archivos.

El resultado es lo de doce meses contra los doce anteriores: la estación se cancela y los meses de veda, casi en cero, no estorban. La causa es el promedio del índice
de la costa en esos doce meses, en los doce anteriores y en los doce de más atrás. El coeficiente del primero son puntos de crecimiento por cada grado sostenido un año.
La suma de los dos primeros es lo que falta al terminar el segundo año: hay daños que llegan tarde. Se descuentan cuatro ondas lentas, porque los años buenos de 2003 a 2013
coincidieron con un mar sin calor y solos inventan un El Niño.

Hay una fila por mes y las filas se enciman, así que el error usual no decide. Decide la historia: el mismo cálculo con el índice corrido años enteros desde 1950. Cada
resultado se compara con el mayor de todos los resultados y las dos lecturas en cada corrida: mirar varias cosas no regala ningún hallazgo.
"""

from __future__ import annotations

from typing import Mapping, NamedTuple, Optional, Sequence

import numpy as np

ANIO = 12
REZAGOS = 3
#: Rezagos del error de Newey y West: lo que dos ventanas de 24 meses comparten.
ENCIMAN = 24
#: Corridas de menos años que estos casi repiten la historia verdadera.
CERCA = 2
MINIMO = 60
#: Qué se lee de los tres coeficientes: lo que falta ese año, lo que falta al terminar el segundo y lo que falta al tercero.
LECTURAS = np.array([(1, 0, 0), (1, 1, 0), (1, 1, 1)], float)
#: Las que deciden. La tercera va al lado: tiene poca fuerza.
DECIDEN = 2
#: Cuántas ondas lentas, de 62 a 15 años en los 31 de la muestra, y desde qué p se dice que algo se ve.
ONDAS, NIVEL = 4, 0.03
#: Cómo puede llegar la pérdida: se va al año siguiente, se queda, o llega recién al año siguiente y luego se va.
VUELVE, DURA, TARDE = (1, -1, 0), (1, 0, 0), (0, 1, -1)


def _suma(x: np.ndarray, n: int) -> np.ndarray:
    """Suma de ``x[t..t+n-1]``; ``nan`` si falta alguno o se acaba."""
    sale = np.full(len(x), np.nan)
    if len(x) >= n:
        sale[:len(x) - n + 1] = np.lib.stride_tricks.sliding_window_view(x, n).sum(axis=1)
    return sale


def _atras(x: np.ndarray, n: int) -> np.ndarray:
    return np.concatenate([np.full(n, np.nan), x[:-n]])


def crece(y: np.ndarray) -> np.ndarray:
    """Doce meses desde ``t`` contra los doce anteriores, en %."""
    s = _suma(y, ANIO)
    return 100 * (s / _atras(s, ANIO) - 1)


def sube(precio: np.ndarray) -> np.ndarray:
    """Cuánto subió el precio de ``t-1`` a ``t+11``, en %."""
    llega = np.concatenate([precio[ANIO - 1:], np.full(ANIO - 1, np.nan)])
    return 100 * (llega / _atras(precio, 1) - 1)


def causas(indice: np.ndarray, rezagos: int = REZAGOS) -> np.ndarray:
    """Promedio del índice en los doce meses desde ``t`` y en los doce de cada año anterior."""
    c = _suma(indice, ANIO) / ANIO
    return np.column_stack([c] + [_atras(c, ANIO * k) for k in range(1, rezagos)])


def sin_tramo(resultado: np.ndarray, desde: int, hasta: int) -> np.ndarray:
    """Borra las filas cuyos 24 meses, doce de antes y doce desde ``t``, tocan ese tramo de posiciones."""
    sale = resultado.copy()
    sale[max(0, desde - ANIO + 1):max(0, hasta + ANIO + 1)] = np.nan
    return sale


def newey_west(x: np.ndarray, resto: np.ndarray, filas: np.ndarray, enciman: int = ENCIMAN) -> np.ndarray:
    """Varianza de los coeficientes. ``filas``: la posición de cada una en el tiempo, para no juntar lo que un hueco separa."""
    puntaje = np.zeros((filas[-1] - filas[0] + 1, x.shape[1]))
    puntaje[filas - filas[0]] = x * resto[:, None]
    medio = puntaje.T @ puntaje
    for k in range(1, min(enciman, len(puntaje) - 1) + 1):
        g = puntaje[k:].T @ puntaje[:-k]
        medio += (1 - k / (enciman + 1)) * (g + g.T)
    pan = np.linalg.inv(x.T @ x)
    return pan @ medio @ pan


def ondas(largo: int, cuantas: int = ONDAS) -> np.ndarray:
    """Cosenos cada vez más rápidos, del tramo entero: lo que sube o baja en décadas."""
    t = (np.arange(largo) + 0.5) / largo
    return np.column_stack([np.cos(np.pi * k * t) for k in range(1, cuantas + 1)]) if cuantas else np.zeros((largo, 0))


class Medida(NamedTuple):
    """Una cifra por cada lectura, en puntos por grado."""

    valor: np.ndarray
    error: np.ndarray
    filas: int

    @property
    def mayor(self) -> float:
        """El |t| más grande de las lecturas que deciden."""
        return float(np.abs(self.valor / self.error)[:DECIDEN].max())


class Prueba(NamedTuple):
    medida: Medida
    p: float
    #: Cuántos errores hay que alejarse para que se vea, contando que se miran todos los resultados.
    critico: float

    @property
    def rango(self) -> np.ndarray:
        """Desde y hasta, de cada lectura."""
        ancho = self.critico * self.medida.error
        return np.column_stack([self.medida.valor - ancho, self.medida.valor + ancho])


def mide(resultado: np.ndarray, causa: np.ndarray, otras: np.ndarray) -> Medida:
    """``otras``: lo que se descuenta, una columna por cosa. La constante va aparte."""
    x = np.column_stack([causa, np.ones(len(causa)), otras])
    filas = np.flatnonzero(np.isfinite(resultado) & np.isfinite(x).all(axis=1))
    if len(filas) < MINIMO:
        raise ValueError(f"solo hay {len(filas)} meses con todo, y se piden {MINIMO}")
    xs, ys = x[filas], resultado[filas]
    b = np.linalg.solve(xs.T @ xs, xs.T @ ys)
    v = newey_west(xs, ys - xs @ b, filas)[:REZAGOS, :REZAGOS]
    return Medida(LECTURAS @ b[:REZAGOS], np.sqrt(np.einsum("ij,jk,ik->i", LECTURAS, v, LECTURAS)), len(filas))


def corridas(indice: np.ndarray, desde: int, largo: int, cerca: int = CERCA) -> list[np.ndarray]:
    """El índice de otros años, con su estación, en el lugar del verdadero. ``desde``: dónde empieza el tramo verdadero. La historia se cierra en círculo."""
    anios = len(indice) // ANIO
    entera = indice[len(indice) - anios * ANIO:]
    a = desde - (len(indice) - anios * ANIO)
    return [np.take(entera, np.arange(a, a + largo) + k * ANIO, mode="wrap") for k in range(cerca + 1, anios - cerca)]


def mayores(resultados: Mapping[str, np.ndarray], causas_falsas: Sequence[np.ndarray], otras: np.ndarray) -> np.ndarray:
    """En cada historia falsa, el |t| más grande de todos los resultados."""
    return np.array([max(mide(y, c, otras).mayor for y in resultados.values()) for c in causas_falsas])


def suerte(t: float, falsas: np.ndarray) -> float:
    """Con qué frecuencia el azar da algo así, contando la historia verdadera."""
    return (1 + int((falsas >= t).sum())) / (1 + len(falsas))


def critico(falsas: np.ndarray, nivel: float = NIVEL) -> float:
    """El menor t que ``suerte`` deja en ``nivel`` o menos."""
    caben = int(np.floor(nivel * (1 + len(falsas)) + 1e-9)) - 1
    return float(np.sort(falsas)[::-1][caben]) if caben >= 0 else float("inf")


def familia(resultados: Mapping[str, np.ndarray], indice: np.ndarray, falsos: Sequence[np.ndarray], otras: Optional[np.ndarray] = None) -> dict[str, Prueba]:
    """Todos los resultados, juzgados juntos. ``otras``: si no se dice, las ondas lentas."""
    menos = ondas(len(indice)) if otras is None else otras
    real, falsas = causas(indice), mayores(resultados, [causas(f) for f in falsos], menos)
    hechas = {k: mide(y, real, menos) for k, y in resultados.items()}
    return {k: Prueba(m, suerte(m.mayor, falsas), critico(falsas)) for k, m in hechas.items()}


# --- Qué se alcanzaría a ver ---------------------------------------------------------------------------------------------------

def potencia(resultados: Mapping[str, np.ndarray], cual: str, indice: np.ndarray, falsos: Sequence[np.ndarray], danios: Sequence[Sequence[float]], *,
             margen: int = 30, paso: int = 6) -> list[float]:
    """De cada 100 veces, en cuántas se vería en ``cual`` cada daño: cuánto le quita un grado de ese año, del anterior y del de más atrás.

    El índice es el verdadero, con sus El Niño. Los resultados verdaderos se corren todos juntos en el tiempo, en círculo, para que conserven sus vaivenes y pierdan su lazo con el
    mar; encima de uno se pone el daño. Se cuenta con la misma regla que juzga el resultado de verdad.
    """
    real, hechas, menos = causas(indice), [causas(f) for f in falsos], ondas(len(indice))
    vistos = []
    for k in range(margen, len(indice) - margen, paso):
        ruido = {n: np.roll(y, k) for n, y in resultados.items()}
        suyo = ruido.pop(cual)
        demas = mayores(ruido, hechas, menos) if ruido else np.zeros(len(hechas))
        vistos.append([_se_ve(suyo + real @ np.array(x, float), real, hechas, menos, demas) for x in danios])
    return (100 * np.mean(vistos, axis=0)).tolist()


def _se_ve(y: np.ndarray, real: np.ndarray, hechas: Sequence[np.ndarray], menos: np.ndarray, demas: np.ndarray) -> bool:
    falsas = np.maximum(demas, mayores({"y": y}, hechas, menos))
    return suerte(mide(y, real, menos).mayor, falsas) <= NIVEL
