"""Árboles de decisión sumados, guardados como arreglos: predecir no necesita la biblioteca con que se ajustaron.

Cada fila de ``nodos`` es un nudo: qué rasgo mira, contra qué umbral, a qué fila sigue si es menor o igual (o si falta el
dato y ``falta_izquierda``) y a cuál si es mayor. En una hoja, ``rasgo`` es -1 y ``valor`` es lo que suma al logito.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

TIPO = np.dtype([("rasgo", "i2"), ("umbral", "f4"), ("izquierda", "i4"), ("derecha", "i4"), ("falta_izquierda", "?"), ("valor", "f4")])


@dataclass(frozen=True)
class Bosque:
    """``raices`` dice en qué fila empieza cada árbol; ``base`` es el logito antes de sumar ninguno."""

    base: float
    raices: np.ndarray
    nodos: np.ndarray

    def comprobar(self, rasgos: int) -> None:
        """Que cada nudo mire un rasgo que existe y siga a una fila posterior: así ningún recorrido puede dar vueltas."""
        n, fila = self.nodos, np.arange(len(self.nodos))
        rama = n["rasgo"] >= 0
        sigue = (n["izquierda"][rama] > fila[rama]) & (n["derecha"][rama] > fila[rama])
        cabe = np.maximum(n["izquierda"], n["derecha"])[rama] < len(n)
        if not (sigue.all() and cabe.all() and (n["rasgo"] < rasgos).all() and np.isfinite(n["valor"]).all()):
            raise ValueError("modelo: hay un árbol mal formado")

    def logito(self, x: np.ndarray) -> np.ndarray:
        """``x``: una fila por celda y una columna por rasgo; NaN es dato ausente."""
        suma = np.full(len(x), self.base, np.float64)
        filas = np.arange(len(x))
        for raiz in self.raices:
            suma += self._hoja(x, filas, int(raiz))
        return suma

    def _hoja(self, x: np.ndarray, filas: np.ndarray, raiz: int) -> np.ndarray:
        n, donde = self.nodos, np.full(len(x), raiz, np.int32)
        activas = filas if n["rasgo"][raiz] >= 0 else filas[:0]
        while activas.size:
            aqui = donde[activas]
            v = x[activas, n["rasgo"][aqui]]
            a_la_izquierda = np.where(np.isnan(v), n["falta_izquierda"][aqui], v <= n["umbral"][aqui])
            donde[activas] = np.where(a_la_izquierda, n["izquierda"][aqui], n["derecha"][aqui])
            activas = activas[n["rasgo"][donde[activas]] >= 0]
        return n["valor"][donde]


def de_sklearn(ajustado) -> Bosque:
    """Pasa un ``HistGradientBoostingClassifier`` de dos clases a arreglos. Solo lo usa el ajuste."""
    raices, partes, inicio = [], [], 0
    for (arbol,) in ajustado._predictors:
        n = arbol.nodes
        t = np.zeros(len(n), TIPO)
        hoja = n["is_leaf"].astype(bool)
        t["rasgo"] = np.where(hoja, -1, n["feature_idx"].astype(np.int32))
        # El umbral de sklearn es doble. Al guardarlo en simple se redondea hacia abajo, para que «<=» decida igual.
        umbral = n["num_threshold"].astype(np.float32)
        t["umbral"] = np.where(umbral > n["num_threshold"], np.nextafter(umbral, np.float32(-np.inf)), umbral)
        t["izquierda"], t["derecha"] = n["left"].astype(np.int64) + inicio, n["right"].astype(np.int64) + inicio
        t["falta_izquierda"], t["valor"] = n["missing_go_to_left"].astype(bool), n["value"]
        raices.append(inicio)
        partes.append(t)
        inicio += len(n)
    return Bosque(float(np.ravel(ajustado._baseline_prediction)[0]), np.array(raices, np.int32), np.concatenate(partes))
