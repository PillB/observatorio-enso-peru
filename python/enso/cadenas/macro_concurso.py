"""Modelos más nuevos contra la autorregresión, con los datos y las distancias de ``macro_pronostico``: lo que se puede calcular solo con numpy, y el juicio de todos juntos.

Los que piden otras librerías (bosque, TabPFN y Chronos) están en ``tools/cadenas_macro_concurso.py`` y usan las mismas filas de ``tabla``.
La regla, escrita antes de ver ninguna cifra, está en ``docs/tablero/cadenas/macro.md``.
"""

from __future__ import annotations

from itertools import product
from typing import Mapping, NamedTuple, Optional, Sequence

import numpy as np

from . import macro_pronostico as pr
from .macro_var import ajusta, Previa

ANIO, FACTORES = 12, 4
AJUSTES = (0.02, 0.05, 0.1, 0.2, 0.4)
REZAGOS = 12
CRESTAS = tuple(10.0 ** k for k in range(-1, 5))
#: Cuánto pesa lo nuevo en el vaivén de una serie.
OLVIDO = 0.94
PRODUCCION = ("campo", "pesca", "industria")
#: Bloques para juzgar, el 97,5 % de la t con cinco grados, y 2 de las 64 combinaciones.
BLOQUES, T_95, CORTE = 6, 2.571, 2 / 64
#: Dónde empiezan el segundo y el tercer tramo de los años en que se escoge.
TRAMOS = (pr.mes(2009, 1), pr.mes(2013, 1))


class Saber(NamedTuple):
    """Lo que se conoce en un origen. ``g``: crecimiento de un año, una columna por serie. ``factores``: de la misma fila."""

    mundo: pr.Mundo
    g: np.ndarray
    factores: np.ndarray


# --- El panel y sus factores ---------------------------------------------------------------------------------------------------

def trata(valor: np.ndarray, trato: str) -> np.ndarray:
    """``vol``: crecimiento de un año, en %; ``ya``: ya lo es; ``tasa``: cambio de un año."""
    if trato == "ya":
        return valor.copy()
    antes = np.full(valor.shape, np.nan)
    antes[ANIO:] = valor[:-ANIO]
    if trato == "tasa":
        return valor - antes
    if trato == "vol":
        return 100 * (valor / np.where(antes > 0, antes, np.nan) - 1)
    raise ValueError(f"trato desconocido: «{trato}»")


def factores(panel: np.ndarray, cuantos: int = FACTORES) -> np.ndarray:
    """Los componentes principales de las series que están completas desde el segundo año, cada una con media 0 y desvío 1."""
    tramo = panel[ANIO:]
    z = tramo[:, np.isfinite(tramo).all(axis=0)]
    z = (z - z.mean(axis=0)) / np.where(z.std(axis=0) > 0, z.std(axis=0), 1)
    u, s, _ = np.linalg.svd(np.clip(z, -4, 4), full_matrices=False)
    return np.vstack([np.full((ANIO, cuantos), np.nan), (u * s)[:, :cuantos] / np.sqrt(z.shape[1])])


def sabe(mundo: pr.Mundo, panel: np.ndarray, origen: int) -> Saber:
    """``panel``: ya tratado, una fila por mes desde ``mundo.desde``. Se conoce con el mismo retraso que la producción."""
    m = mundo.hasta(origen)
    g = np.array([[pr.resultado(m.y, s, t) if t >= ANIO + 2 else np.nan for s in range(len(pr.SERIES))] for t in range(len(m.y))])
    return Saber(m, g, factores(panel[:len(m.y) - pr.TARDA["produccion"] + 1]))


# --- Una fila por origen: lo que se sabía, y lo que pasó -----------------------------------------------------------------------

def _fila(s: Saber, serie: int, p: int, con_mar: bool) -> np.ndarray:
    """Lo conocido el primer día del mes ``p``."""
    prod, prec, mar = (p - pr.TARDA[k] for k in ("produccion", "precios", "indice"))
    u = prec if serie in pr.PRECIOS else prod
    x = s.mundo.indice[s.mundo.desde - s.mundo.indice_desde:]
    del_mar = [*x[[mar, mar - 3, mar - 6]], x[mar - ANIO + 1:mar + 1].mean()] if con_mar else []
    return np.concatenate([s.g[[u, u - 1, u - 2, u - 3], serie], s.g[prod, :4], s.g[prec, 4:], s.factores[prod], del_mar])


def tabla(s: Saber, serie: int, distancia: int, con_mar: bool = True) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Filas y resultados de los orígenes ya terminados, y la fila de hoy."""
    hoy, primero = len(s.g), 2 * ANIO + 6
    x = np.array([_fila(s, serie, p, con_mar) for p in range(primero, hoy + 1)])
    y = np.array([s.g[p + distancia, serie] if p + distancia < hoy else np.nan for p in range(primero, hoy)])
    sirve = np.isfinite(y) & np.isfinite(x[:-1]).all(axis=1)
    return x[:-1][sirve], y[sirve], x[-1]


def _cresta(x: np.ndarray, y: np.ndarray, hoy: np.ndarray, fuerza: float) -> np.ndarray:
    m, d = x.mean(axis=0), np.where(x.std(axis=0) > 0, x.std(axis=0), 1)
    z = (x - m) / d
    b = np.linalg.solve(z.T @ z + fuerza * np.eye(z.shape[1]), z.T @ (y - y.mean()))
    return y.mean() + (hoy - m) / d @ b


def cresta(x: np.ndarray, y: np.ndarray, hoy: np.ndarray, tramos: int = 5) -> float:
    """Cuánto se encoge sale de esconder cinco tramos seguidos, uno por uno."""
    corte = np.array_split(np.arange(len(y)), tramos)
    def falla(fuerza: float) -> float:
        return float(sum(((y[c] - _cresta(np.delete(x, c, 0), np.delete(y, c), x[c], fuerza)) ** 2).sum() for c in corte))
    return float(_cresta(x, y, hoy, min(CRESTAS, key=falla)))


def con_factores(s: Saber, serie: int, distancia: int) -> float:
    """De 1 a 4 meses de atrás, los escoge el criterio de Schwarz, y siempre los cuatro factores."""
    x, y, hoy = tabla(s, serie, distancia, False)
    mejor = (float("inf"), float("nan"))
    for p in range(1, 5):
        usa = [*range(p), *range(x.shape[1] - FACTORES, x.shape[1])]
        b, *_ = np.linalg.lstsq(np.column_stack([np.ones(len(y)), x[:, usa]]), y, rcond=None)
        resto = y - b[0] - x[:, usa] @ b[1:]
        mejor = min(mejor, (float(len(y) * np.log(np.mean(resto ** 2)) + len(b) * np.log(len(y))), float(b[0] + hoy[usa] @ b[1:])))
    return mejor[1]


# --- VAR que vuelve a su promedio ----------------------------------------------------------------------------------------------

def _aprende_estable(d: np.ndarray) -> np.ndarray:
    n, s = d.shape[1], d.std(axis=0)
    x = np.array([d[t - REZAGOS:t][::-1].ravel() for t in range(REZAGOS, len(d))])
    def uno(a: float):
        p = Previa(np.zeros((n * REZAGOS, n)), np.concatenate([(k * s / a) ** 2 for k in range(1, REZAGOS + 1)]), np.diag(s ** 2), n + 2)
        return ajusta(x, d[REZAGOS:], p)
    return max((uno(a) for a in AJUSTES), key=lambda r: r.verosimilitud).coef


def camino_estable(m: pr.Mundo, hasta: int) -> np.ndarray:
    """Los logaritmos hasta la fila ``hasta``: el cambio de cada mes, sin su promedio de ese mes del año, sigue a los doce anteriores."""
    completo = int(np.flatnonzero(np.isfinite(m.y).all(axis=1))[-1]) + 1
    d = np.diff(m.y[:completo], axis=0)
    promedio = np.array([d[k::ANIO].mean(axis=0) for k in range(ANIO)])
    d -= promedio[np.arange(len(d)) % ANIO]
    coef, y, r = _aprende_estable(d), m.y[:completo].copy(), list(d)
    for t in range(completo, hasta + 1):
        fase = promedio[(t - 1) % ANIO]
        nuevo = y[-1] + fase + np.array(r[-REZAGOS:])[::-1].ravel() @ coef
        if t < len(m.y):
            nuevo = np.where(np.isfinite(m.y[t]), m.y[t], nuevo)
        r.append(nuevo - y[-1] - fase)
        y = np.vstack([y, nuevo])
    return y


# --- PBI por sectores ----------------------------------------------------------------------------------------------------------

def por_sectores(m: pr.Mundo, pesos: Mapping[str, float], destino: int) -> float:
    """``pesos``: lo que cada uno valía de cada 100 soles del PBI de 2007, cuando todos los índices valen 100.

    Cuánto pesa cada uno en esos tres meses del año sale del último año en que ya se conocen.
    """
    y, nivel = m.y.copy(), np.exp(m.y)
    suyos = [pr.SERIES.index(k) for k in PRODUCCION]
    y[:, 0] = np.log(nivel[:, 0] - sum(pesos[k] * nivel[:, i] for k, i in zip(PRODUCCION, suyos)))
    partes = pr.Mundo(m.desde, y, m.indice, m.indice_desde)
    antes = np.array([destino - ANIO - k for k in range(3)])
    antes = antes if antes[0] <= pr._ultimo(m.y, 0) else antes - ANIO
    suma = sum(w * np.exp(y[antes, i]).sum() * (1 + pr.autorregresion(partes, i, destino) / 100) for w, i in [(1.0, 0), *((pesos[k], i) for k, i in zip(PRODUCCION, suyos))])
    return float(100 * (suma / nivel[antes, 0].sum() - 1))


def vaiven(s: Saber, serie: int) -> float:
    """Cuánto se ha movido de un mes a otro, con más peso en lo último."""
    c = np.diff(s.g[np.isfinite(s.g[:, serie]), serie]) ** 2
    w = OLVIDO ** np.arange(len(c))[::-1]
    return float(np.sqrt((w * c).sum() / w.sum()))


def centros(s: Saber, pesos: Mapping[str, float], series: Sequence[int]) -> dict[tuple[str, int, int], float]:
    origen, sale = len(s.g), {}
    camino = camino_estable(s.mundo, origen + max(pr.DISTANCIAS) + 1)
    for i in series:
        for h in pr.DISTANCIAS:
            sale["estable", i, h] = pr.resultado(camino, i, origen + h)
            sale["factores", i, h] = con_factores(s, i, h)
            sale["cresta", i, h] = cresta(*tabla(s, i, h))
            sale["cresta-sin-mar", i, h] = cresta(*tabla(s, i, h, False))
            sale["sectores", i, h] = por_sectores(s.mundo, pesos, origen + h) if i == 0 else pr.autorregresion(s.mundo, i, origen + h)
    return sale


# --- Rangos y juicio -----------------------------------------------------------------------------------------------------------

def rango_que_cambia(centro: float, errores: Sequence[tuple[float, float]], hoy: float) -> Optional[np.ndarray]:
    """``errores``: cada uno con el vaivén de su día. Se estiran al de hoy."""
    return pr.rango(centro, [x * hoy / v for x, v in errores])


def media(notas: Sequence[pr.Nota], modelos: Sequence[str], nombre: str = "media") -> list[pr.Nota]:
    """El promedio de los cuantiles, solo donde están todos."""
    juntas: dict[tuple, list[pr.Nota]] = {}
    for n in notas:
        if n.modelo in modelos:
            juntas.setdefault((n.origen, n.serie, n.distancia), []).append(n)
    return [x[0]._replace(modelo=nombre, cuantiles=np.mean([n.cuantiles for n in x], axis=0)) for x in juntas.values() if len(x) == len(modelos)]


def _perdida(n: pr.Nota) -> float:
    return n.perdida


def _error_del_medio(n: pr.Nota) -> float:
    return abs(n.real - float(n.cuantiles[3]))


def _con_todo(casos: Mapping[tuple[str, int, int, int], float], modelos: Sequence[str], celdas: Sequence[tuple[int, int]]) -> list[int]:
    return sorted(o for o in {k[3] for k in casos} if all((m, *c, o) in casos for m, c in product(modelos, celdas)))


def por_origen(notas: Sequence[pr.Nota], rival: str, series: Sequence[int], *, solo_el_medio: bool = False) -> tuple[list[int], dict[str, np.ndarray]]:
    """De cada modelo, una cifra por origen: su pérdida sobre la usual del rival en esa pregunta y distancia, en promedio. Solo orígenes con todo.

    ``solo_el_medio``: el error del cuantil de en medio, que no mejora con solo abrir el rango.
    """
    cuanto = _error_del_medio if solo_el_medio else _perdida
    casos = {(n.modelo, n.serie, n.distancia, n.origen): cuanto(n) for n in notas if n.serie in series}
    celdas, modelos = list(product(series, pr.DISTANCIAS)), sorted({k[0] for k in casos})
    origenes = _con_todo(casos, modelos, celdas)
    todas = {m: np.array([[casos[m, *c, o] for c in celdas] for o in origenes]) for m in modelos}
    usual = todas[rival].mean(axis=0)
    return origenes, {m: (v / usual).mean(axis=1) for m, v in todas.items()}


class Juicio(NamedTuple):
    gana: float
    #: De 95 %, para él solo.
    rango: tuple[float, float]
    #: Contando que se miran todos.
    p: float
    sin_su_mejor_anio: float
    por_tramo: tuple[float, ...]


def _t(b: np.ndarray) -> np.ndarray:
    """``b``: los bloques van en la penúltima dimensión."""
    k, desvio = b.shape[-2], b.std(axis=-2, ddof=1)
    return b.mean(axis=-2) / np.where(desvio > 0, desvio, np.inf) * np.sqrt(k)


def contra_los_signos(b: np.ndarray) -> np.ndarray:
    """``b``: un bloque por fila y un modelo por columna, cuánto gana. De cada modelo, en cuántas combinaciones de signos la mayor t de todos llega a la suya."""
    signos = np.array(list(product((1.0, -1.0), repeat=len(b))))
    mayor = _t(signos[:, :, None] * b).max(axis=1)
    return (mayor[:, None] >= _t(b) - 1e-9).mean(axis=0)


def juzga(origenes: Sequence[int], perdidas: Mapping[str, np.ndarray], rival: str, candidatos: Sequence[str], *, bloques: int = BLOQUES) -> dict[str, Juicio]:
    """Todo en % de la pérdida del rival. Seis bloques seguidos de unos dos años: si nadie ganara, el signo de cada uno podría ser el otro.

    ``p``: en cuántas de las 64 combinaciones de signos la mayor t de todos llega a la suya. Con sorteos de bloques de un año, la prueba de antes, nueve modelos iguales al rival
    daban un ganador falso de 24 a 35 veces de 100, porque los pronósticos a doce meses se enciman; así, de 8 a 11 con un corte de 5.
    """
    o = np.array(origenes)
    d = 100 * np.column_stack([perdidas[rival] - perdidas[k] for k in candidatos])
    b = np.array([x.mean(axis=0) for x in np.array_split(d, bloques)])
    ps = contra_los_signos(b)
    error = b.std(axis=0, ddof=1) / np.sqrt(bloques)
    tramos, anios = np.searchsorted(TRAMOS, o, side="right"), o // ANIO

    def uno(j: int) -> Juicio:
        v, medio = d[:, j], float(b[:, j].mean())
        return Juicio(float(v.mean()), (medio - T_95 * float(error[j]), medio + T_95 * float(error[j])), float(ps[j]),
                      min(float(v[anios != a].mean()) for a in np.unique(anios)), tuple(float(v[tramos == t].mean()) for t in np.unique(tramos)))
    return {k: uno(j) for j, k in enumerate(candidatos)}


def pasa(j: Juicio, dentro80: float) -> bool:
    return j.p <= CORTE and j.gana >= 5 and sum(x > 0 for x in j.por_tramo) >= 2 and j.sin_su_mejor_anio > 0 and 70 <= dentro80 <= 90


def contra_el_arrastre(notas: Sequence[pr.Nota], series: Sequence[int], grupos: Sequence[Sequence[str]]) -> dict[str, tuple[float, float]]:
    """Cuánto gana cada uno a la regla que ya conoce los meses pasados, y su p. Se agregó después de ver los resultados: no decide."""
    o, p = por_origen(notas, "arrastre", series)
    return {k: (round(j.gana, 1), round(j.p, 3)) for g in grupos for k, j in juzga(o, p, "arrastre", g).items()}
