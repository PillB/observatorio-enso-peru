"""Qué se dice de cada pluviómetro, y con qué prueba.

El control duda de un cero, nunca acusa a un aparato ni a quien lo opera: una racha de ceros también sale de un reporte
que se carga tarde, de una estación de río sin pluviómetro o de un valle que de verdad quedó seco. Por eso los estados
dicen qué se vio, y cada uno lleva los días y las vecinas que lo sostienen para que cualquiera lo revise.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from typing import Any

import numpy as np

from .archivo import Aparato
from .modelo import MOJADO_MM, P_MINIMA

#: Suma de sorpresas para dejar una estación en observación y para dar el cero por muy dudoso. Salen de inyectar fallas en
#: 14 meses de pluviómetros sanos: docs/estaciones-y-rios.md, «Los cortes».
S_OBSERVACION = 8.0
S_DUDOSO = 14.0
GEMELA_KM = 1.0          # dos aparatos en el mismo sitio
#: Días en que la gemela midió lluvia y este marcó cero, sin lluvia propia después. Solo suben a dudoso a uno que ya está en
#: observación: en diciembre de 2026, con la gemela en 1 mm o más, un aparato del Perú marcó cero el 18 % de las veces.
GEMELA_DIAS = 2
GEMELA_MM = 1.0
DIAS_RECIENTES = 15
DIAS_SIN_DATOS = 5       # sin un solo dato en los últimos cinco días, y sin racha dudosa que contar
VECINAS = 3
VECINA_KM = 60.0

DUDOSO, OBSERVACION, MIDE, SIN_PRUEBA, SIN_DATOS = (
    "cero_dudoso", "en_observacion", "mide_lluvia", "sin_prueba", "sin_datos")


@dataclass(frozen=True)
class Caso:
    """Lo que se sabe de un aparato al cierre del último día."""

    estado: str
    s: float
    ultima_lluvia: date | None
    ultimo_dato: date | None
    dias_claros: list[int]    # columnas con cero propio y p >= P_MINIMA desde la última lluvia propia
    dias_gemela: list[int]    # columnas con cero propio y la gemela mojada desde la última lluvia propia


def _ultima(columnas: np.ndarray) -> int:
    i = np.flatnonzero(columnas)
    return int(i[-1]) if len(i) else -1


def _estado(s: float, gemela: int, moja: int, dato: int, dias: int) -> str:
    """El orden importa: una racha dudosa se sigue diciendo si el aparato dejó de mandar datos hace pocos días."""
    if dato < max(dias - DIAS_RECIENTES, 0):
        return SIN_DATOS
    if s >= S_DUDOSO or (s >= S_OBSERVACION and gemela >= GEMELA_DIAS):
        return DUDOSO
    if s >= S_OBSERVACION:
        return OBSERVACION
    if dato < dias - DIAS_SIN_DATOS:
        return SIN_DATOS
    return MIDE if moja >= max(dias - DIAS_RECIENTES, 0) else SIN_PRUEBA


def juzga(mm: np.ndarray, p: np.ndarray, s: np.ndarray, dist: np.ndarray, fechas: list[date]) -> list[Caso]:
    """Un caso por fila de `mm`. `p` es la probabilidad de lluvia y `s` la suma de sorpresas del modelo."""
    n, dias = mm.shape
    d = dist.copy()
    np.fill_diagonal(d, np.inf)
    casos = []
    for i in range(n):
        hay = ~np.isnan(mm[i])
        moja, dato = _ultima(hay & (np.nan_to_num(mm[i]) >= MOJADO_MM)), _ultima(hay)
        tramo = hay & (np.arange(dias) > moja)
        gemelas = mm[d[i] < GEMELA_KM]
        # Un día sin probabilidad es uno en que toda la red contradijo al satélite: tampoco vale contra el otro aparato.
        con_gemela = tramo & ~np.isnan(p[i]) & (np.nan_to_num(gemelas).max(0) >= GEMELA_MM if len(gemelas) else False)
        claros = tramo & (np.nan_to_num(p[i]) >= P_MINIMA)
        casos.append(Caso(_estado(float(s[i, -1]), int(con_gemela.sum()), moja, dato, dias), float(s[i, -1]),
                          fechas[moja] if moja >= 0 else None, fechas[dato] if dato >= 0 else None,
                          np.flatnonzero(claros).tolist(), np.flatnonzero(con_gemela).tolist()))
    return casos


def _cerca(i: int, j: int, mm: np.ndarray, dist: np.ndarray, ap: list[Aparato]) -> list[dict[str, Any]]:
    """Las vecinas más próximas que reportaron ese día."""
    orden = [k for k in np.argsort(dist[i]) if k != i and dist[i, k] <= VECINA_KM and not np.isnan(mm[k, j])]
    return [{"nombre": ap[k].nombre, "codigo": ap[k].codigo, "km": round(float(dist[i, k]), 1), "mm": float(mm[k, j])}
            for k in orden[:VECINAS]]


def evidencia(i: int, caso: Caso, mm: np.ndarray, p: np.ndarray, dist: np.ndarray, ap: list[Aparato],
              fechas: list[date]) -> list[dict[str, Any]]:
    """Los días que pesan contra el cero, con lo que midieron las vecinas."""
    return [{"dia": fechas[j].isoformat(), "probabilidad": round(float(p[i, j]), 2), "vecinas": _cerca(i, j, mm, dist, ap)}
            for j in sorted(set(caso.dias_claros) | set(caso.dias_gemela))]


def _fecha(d: date) -> str:
    return f"{d.day} {('ene', 'feb', 'mar', 'abr', 'may', 'jun', 'jul', 'ago', 'set', 'oct', 'nov', 'dic')[d.month - 1]}"


def _n(x: float) -> str:
    return f"{x:.1f}".replace(".", ",")


def _ejemplo(pruebas: list[dict[str, Any]]) -> str:
    """El dato más claro para quien lee: el otro aparato del mismo sitio si lo hay; si no, la vecina que más midió."""
    todas = [dict(v, dia=q["dia"]) for q in pruebas for v in q["vecinas"] if v["mm"] >= GEMELA_MM]
    if not todas:
        return ""
    gemelas = [v for v in todas if v["km"] < GEMELA_KM]
    v = max(gemelas or todas, key=lambda v: v["mm"])
    quien = "el otro aparato del mismo sitio" if gemelas else f"{v['nombre']}, a {_n(v['km'])} km,"
    return f" El {_fecha(date.fromisoformat(v['dia']))}, {quien} midió {_n(v['mm'])} mm."


def _racha(caso: Caso, pruebas: list[dict[str, Any]], inicio: date) -> str:
    desde = (f"No registra lluvia desde el {_fecha(caso.ultima_lluvia)}." if caso.ultima_lluvia
             else f"No ha registrado lluvia desde el {_fecha(inicio)}, cuando empezó este control.")
    return f"{desde} {_cuantos(caso)}{_ejemplo(pruebas)}"


def _cuantos(caso: Caso) -> str:
    if len(caso.dias_gemela) >= GEMELA_DIAS:
        return f"En {_dias(len(caso.dias_gemela))} de ese tiempo, el otro aparato del mismo sitio sí midió lluvia."
    return f"En ese tiempo hubo {_dias(len(caso.dias_claros))} en que lo más probable era que lloviera."


def _dias(n: int) -> str:
    return "un día" if n == 1 else f"{n} días"


def _sin_prueba(claros: int) -> str:
    if not claros:
        return "Marca cero, y cerca tampoco llovió lo bastante para saber si mide bien."
    return (f"Marca cero. Hubo {_dias(claros)} en que lo más probable era que lloviera: todavía no bastan para saber si "
            f"mide bien.")


def explica(caso: Caso, pruebas: list[dict[str, Any]], inicio: date) -> str:
    """Una a tres frases para la pantalla. `inicio` es el primer día del archivo. Cada número sale de `pruebas`."""
    if caso.estado == SIN_DATOS:
        return f"Sin datos suyos desde el {_fecha(caso.ultimo_dato)}." if caso.ultimo_dato else "Sin datos recientes."
    if caso.estado == MIDE:
        assert caso.ultima_lluvia is not None
        return f"Registró lluvia por última vez el {_fecha(caso.ultima_lluvia)}."
    if caso.estado == SIN_PRUEBA:
        return _sin_prueba(len(caso.dias_claros))
    return _racha(caso, pruebas, inicio)
