"""Cuánto crecerá el PBI y el campo, y cuánto subirá la comida, a 3, 6 y 12 meses: reglas simples contra un VAR bayesiano, con el índice de la costa y sin él.

Desde el primer día de un mes se conocen los precios del mes anterior, y la producción y el índice de tres meses antes. Todos los modelos conocen lo mismo y llevan el mismo tipo de
rango: su propio pronóstico más los errores que ya se le conocían ese día. Las cifras son las de hoy, corregidas después; las de aquel día no existen.

Este archivo no abre el examen: pedir un origen desde ``EXAMEN`` es un error, salvo que se diga que es la validación.
"""

from __future__ import annotations

from typing import Callable, Mapping, NamedTuple, Optional, Sequence

import numpy as np

from .macro_datos import mes
from .macro_var import Modelo, aprende, pronostica

SERIES = ("pbi", "campo", "pesca", "industria", "alimentos", "todo")
PRECIOS = (4, 5)
TARDA = {"produccion": 3, "precios": 1, "indice": 3}
DISTANCIAS = (3, 6, 12)
CUANTILES = (0.05, 0.10, 0.25, 0.50, 0.75, 0.90, 0.95)
ANIO = 12
#: Antes de esto solo se juntan errores con que hacer el rango.
CALIENTA, ELEGIR, EXAMEN = mes(2000, 1), mes(2005, 1), mes(2017, 1)
MINIMO_ERRORES = 24
ENCIERRO = (mes(2020, 3), mes(2021, 12))


class Mundo(NamedTuple):
    """``y``: logaritmos, un mes por fila y una columna por cada una de ``SERIES``. ``indice``: el ICEN desde ``indice_desde``."""

    desde: int
    y: np.ndarray
    indice: np.ndarray
    indice_desde: int

    def hasta(self, origen: int) -> "Mundo":
        """Lo que se conocía el primer día de ese mes."""
        y = self.y[:origen - self.desde].copy()
        y[len(y) - TARDA["produccion"] + 1:, :PRECIOS[0]] = np.nan
        return Mundo(self.desde, y, self.indice[:origen - TARDA["indice"] + 1 - self.indice_desde], self.indice_desde)


def resultado(y: np.ndarray, serie: int, t: int) -> float:
    """En %. Precios: el mes ``t`` contra el mismo de un año antes. Producción: los tres meses que terminan en ``t`` contra los mismos de un año antes."""
    if t >= len(y):
        return float("nan")
    meses = [t] if serie in PRECIOS else [t - 2, t - 1, t]
    return 100 * float(np.exp(y[meses, serie]).sum() / np.exp(y[[m - ANIO for m in meses], serie]).sum() - 1)


def _ultimo(y: np.ndarray, serie: int) -> int:
    return int(np.flatnonzero(np.isfinite(y[:, serie]))[-1])


def _crecimientos(y: np.ndarray, serie: int, cuantos: int) -> np.ndarray:
    u = _ultimo(y, serie)
    return np.array([resultado(y, serie, t) for t in range(max(ANIO + 2, u - cuantos + 1), u + 1)])


def repite(m: Mundo, serie: int, _: int) -> float:
    return float(_crecimientos(m.y, serie, 1)[-1])


def promedio(m: Mundo, serie: int, _: int) -> float:
    """El de los últimos cinco años."""
    return float(np.nanmean(_crecimientos(m.y, serie, 60)))


def autorregresion(m: Mundo, serie: int, destino: int) -> float:
    """Directo a esa distancia, con 1 a 4 meses de atrás; los escoge el criterio de Schwarz."""
    g, pasos = _crecimientos(m.y, serie, len(m.y)), destino - _ultimo(m.y, serie)
    mejor = (float("inf"), float("nan"))
    for p in range(1, 5):
        x = np.array([np.concatenate([[1.0], g[t - p + 1:t + 1][::-1]]) for t in range(3, len(g))])
        y = np.concatenate([g[3 + pasos:], np.full(pasos, np.nan)])
        sirve = np.isfinite(x).all(axis=1) & np.isfinite(y)
        b = np.linalg.lstsq(x[sirve], y[sirve], rcond=None)[0]
        n = int(sirve.sum())
        nota = n * np.log(np.mean((y[sirve] - x[sirve] @ b) ** 2)) + (p + 1) * np.log(n)
        mejor = min(mejor, (float(nota), float(x[-1] @ b)))
    return mejor[1]


REGLAS: Mapping[str, Callable[[Mundo, int, int], float]] = {"repite": repite, "promedio": promedio, "autorregresion": autorregresion}


def arrastre(y: np.ndarray, desde: int, destino: int, *, toda: bool = False) -> float:
    """Lo que ya pasó, más lo que falta: cada mes, lo de ese mes del año en los últimos cinco, y el desvío del último mes, que se apaga.

    ``y``: logaritmos hasta lo último conocido; ``desde``: el mes de su primera fila; ``destino``: el mes que se pronostica. Da el cambio de un año, en %.
    ``toda``: la forma del año sale de toda la historia y solo su altura de los últimos cinco: cinco casos por mes son pocos.
    """
    cambios, u = np.diff(y), desde + len(y) - 1
    cual = (desde + 1 + np.arange(len(cambios))) % 12
    usa = len(cambios) if toda else 60
    estacion = np.array([cambios[-usa:][cual[-usa:] == k].mean() for k in range(12)])
    estacion += cambios[-60:].mean() - estacion.mean() if toda else 0.0
    e = (cambios - estacion[cual])[-120:]
    se_apaga = float(np.clip(e[1:] @ e[:-1] / max(float(e[:-1] @ e[:-1]), 1e-12), 0, 0.9))
    faltan = np.arange(u + 1, destino + 1)
    futuro = np.concatenate([y, y[-1] + np.cumsum(estacion[faltan % 12] + e[-1] * se_apaga ** (faltan - u))])
    return 100 * float(np.exp(futuro[destino - desde] - futuro[destino - desde - 12]) - 1)


def _tapa(y: np.ndarray, desde: int) -> np.ndarray:
    """Sin los meses de la pandemia, para aprender."""
    sale = y.copy()
    sale[max(0, ENCIERRO[0] - desde):max(0, ENCIERRO[1] - desde + 1)] = np.nan
    return sale


def camino_var(m: Mundo, hasta: int, con_indice: bool) -> np.ndarray:
    """Los logaritmos hasta la fila ``hasta``, conocidos o pronosticados."""
    tramo = m.indice[m.desde - m.indice_desde:] if con_indice else None
    completo = m.y[:_ultimo(m.y, 0) + 1]
    modelo: Modelo = aprende(_tapa(completo, m.desde), tramo, m.desde, historia=m.indice if con_indice else None)
    return pronostica(modelo, m.y, tramo, m.desde, hasta)


def _centros(m: Mundo, distancias: Sequence[int], series: Sequence[int]) -> dict[tuple[str, int, int], float]:
    origen = len(m.y)
    sale = {(n, s, h): f(m, s, origen + h) for n, f in REGLAS.items() for s in series for h in distancias}
    for nombre, con in (("var", False), ("var-nino", True)):
        camino = camino_var(m, origen + max(distancias) + 1, con)
        sale |= {(nombre, s, h): resultado(camino, s, origen + h) for s in series for h in distancias}
    return sale


def centros(mundo: Mundo, origenes: Sequence[int], series: Sequence[int] = range(5), *, validacion: bool = False) -> dict[int, dict[tuple[str, int, int], float]]:
    """El pronóstico de cada modelo en cada origen, sin rango."""
    if max(origenes) >= EXAMEN and not validacion:
        raise PermissionError("los orígenes desde enero de 2017 son del examen, y lo corre la validación")
    return {o: _centros(mundo.hasta(o), DISTANCIAS, series) for o in origenes}


def perdida(real: float, cuantiles: np.ndarray) -> float:
    q, e = np.array(CUANTILES), real - cuantiles
    return float(np.mean(np.maximum(q * e, (q - 1) * e)))


def rango(centro: float, errores: Sequence[float]) -> Optional[np.ndarray]:
    return None if len(errores) < MINIMO_ERRORES else centro + np.quantile(np.array(errores), CUANTILES)


class Nota(NamedTuple):
    origen: int
    modelo: str
    serie: int
    distancia: int
    real: float
    cuantiles: np.ndarray

    @property
    def perdida(self) -> float:
        return perdida(self.real, self.cuantiles)


def _errores(mundo: Mundo, hechos: Mapping[int, Mapping[tuple[str, int, int], float]], clave: tuple[str, int, int], origen: int) -> list[float]:
    """Los de ese modelo que ya se conocían el día del origen."""
    _, s, h = clave
    tarda = TARDA["precios"] if s in PRECIOS else TARDA["produccion"]
    todos = [resultado(mundo.y, s, x + h - mundo.desde) - hechos[x][clave] for x in hechos if x + h + tarda <= origen]
    return [x for x in todos if np.isfinite(x)]


def notas(mundo: Mundo, hechos: Mapping[int, Mapping[tuple[str, int, int], float]], desde: int) -> list[Nota]:
    """Cada pronóstico desde ``desde``, con el rango de los errores que ese modelo ya se conocía."""
    sale = []
    for o, clave in ((o, k) for o in sorted(hechos) if o >= desde for k in hechos[o]):
        real = resultado(mundo.y, clave[1], o + clave[2] - mundo.desde)
        q = rango(hechos[o][clave], _errores(mundo, hechos, clave, o))
        if q is not None and np.isfinite(real):
            sale.append(Nota(o, *clave, real, q))
    return sale


def compara(sale: Sequence[Nota], serie: int, modelo: str, rival: str, *, bloque: int = 12, veces: int = 2000, semilla: int = 1) -> tuple[float, float, float]:
    """Cuánto menos pierde ``modelo`` que ``rival``, en %, con su intervalo de 95 %: una cifra por origen y bloques de un año de orígenes."""
    def por_origen(quien: str) -> dict[int, float]:
        de = {}
        for n in sale:
            if n.modelo == quien and n.serie == serie:
                de.setdefault(n.origen, []).append(n.perdida)
        return {o: float(np.mean(x)) for o, x in de.items()}

    a, b = por_origen(modelo), por_origen(rival)
    juntos = sorted(a.keys() & b.keys())
    pa, pb = np.array([a[o] for o in juntos]), np.array([b[o] for o in juntos])
    azar, n = np.random.default_rng(semilla), len(juntos)
    inicio = azar.integers(0, n, (veces, -(-n // bloque)))
    i = ((inicio[:, :, None] + np.arange(bloque)) % n).reshape(veces, -1)[:, :n]
    falsas = 100 * (1 - pa[i].mean(axis=1) / pb[i].mean(axis=1))
    return 100 * float(1 - pa.mean() / pb.mean()), *(float(x) for x in np.quantile(falsas, (0.025, 0.975)))
