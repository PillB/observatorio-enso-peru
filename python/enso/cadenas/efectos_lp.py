"""Cuánto mueve una causa a un resultado, semana por semana: proyecciones locales de panel. Cálculo puro, sin datos ni archivos.

Para cada distancia ``h``, de 6 semanas antes a 12 después, se compara el resultado de la semana ``s + h`` entre lugares con y sin la causa en la semana
``s``. Se descuentan lo que comparten todos esa semana, la estación de cada lugar y su campaña (efectos fijos), la causa de las 10 semanas anteriores y la
de las intermedias: así sale el efecto de **una** semana aislada.

Los rezagos del resultado no van en la versión principal: en temporadas cortas tuercen el acumulado. La que los lleva usa las semanas −7 a −10; con las de −1
a −4, las previas darían cero por construcción y su prueba no podría fallar.

El diseño y lo que hay que creer: ``docs/tablero/cadenas/efectos.md``.
"""

from __future__ import annotations

from typing import Mapping, NamedTuple, Optional, Sequence, TypeVar

import numpy as np

K = TypeVar("K")

ANTES, DESPUES = 6, 12
REZAGOS_CAUSA = 10
#: Solo para la versión que se publica al lado.
REZAGOS_RESULTADO = (7, 8, 9, 10)
#: Por debajo de esta parte del valor propio mayor, una combinación de efectos fijos repite a otra.
REPETIDO = 1e-9
HORIZONTES = tuple(range(-ANTES, DESPUES + 1))
PREVIAS = tuple(range(-ANTES, 0))


class Panel(NamedTuple):
    """Semanas por unidades. La causa tiene que existir en todas las semanas; el resultado es ``nan`` donde no hay dato o no es temporada."""

    resultado: np.ndarray
    #: (semana, unidad, categoría). La categoría 0 es la que se mide; las demás solo se descuentan.
    causa: np.ndarray
    peso: np.ndarray
    #: Códigos enteros (semana, unidad) de cada efecto fijo.
    fijos: tuple[np.ndarray, ...]
    #: A qué departamento, u otro grupo con golpes comunes, pertenece cada unidad; o cada (semana, unidad), si los golpes se cuentan por campaña.
    grupo: np.ndarray
    #: Si se pone −1, el resultado es el cambio desde la semana anterior a la causa. Para lo que dura, como un precio; las semanas −6 a −2 siguen
    #: sirviendo de prueba. ``None``: el nivel, para lo que vuelve solo a lo normal, como las toneladas.
    desde: Optional[int] = None
    #: Si se descuentan las semanas que siguen a la causa. No, cuando lo que sigue reacciona a lo que ya pasó, como el precio al por mayor de mañana.
    aislada: bool = True


class Base(NamedTuple):
    """Una base ortonormal de los efectos fijos, por bloques: filas que no comparten ninguno con las de otro bloque, como las de dos alimentos."""

    filas: tuple[np.ndarray, ...]
    bloques: tuple[np.ndarray, ...]

    @property
    def columnas(self) -> int:
        return sum(q.shape[1] for q in self.bloques)

    def por(self, x: np.ndarray) -> list[np.ndarray]:
        return [q.T @ x[f] for f, q in zip(self.filas, self.bloques)]


class Tramo(NamedTuple):
    """Las filas de una distancia: en qué semana cae la causa y qué unidad es, y lo que no depende de la causa ni del resultado."""

    h: int
    semana: np.ndarray
    unidad: np.ndarray
    raiz: np.ndarray
    base: Base


class Parte(NamedTuple):
    """El efecto a una distancia y cuánto aportó cada semana y cada grupo a su error."""

    h: int
    valor: float
    #: (semana, grupo)
    aporte: np.ndarray
    filas: int


class Medida(NamedTuple):
    valor: float
    error: float

    @property
    def t(self) -> float:
        return self.valor / self.error if self.error > 0 else 0.0


# --- Efectos fijos ---------------------------------------------------------------------------------------------------------

def _bloques(codigos: Sequence[np.ndarray]) -> np.ndarray:
    """A qué bloque pertenece cada fila: dos filas van juntas si comparten un efecto fijo, aunque sea a través de otras."""
    de = np.arange(len(codigos[0]))
    while True:
        antes = de
        for k in codigos:
            menor = np.full(k.max() + 1, len(de))
            np.minimum.at(menor, k, de)
            de = menor[k]
        if (de == antes).all():
            return de


def _ortonormal(codigos: Sequence[np.ndarray], raiz: np.ndarray) -> np.ndarray:
    dums = []
    for c in codigos:
        _, k = np.unique(c, return_inverse=True)
        d = np.zeros((len(k), k.max() + 1))
        d[np.arange(len(k)), k] = raiz
        dums.append(d)
    todo = np.hstack(dums)
    valores, vectores = np.linalg.eigh(todo.T @ todo)
    sirve = valores > REPETIDO * valores[-1]
    return todo @ (vectores[:, sirve] / np.sqrt(valores[sirve]))


def base_de(codigos: Sequence[np.ndarray], raiz: np.ndarray) -> Base:
    """La base de los efectos fijos, ya pesada: quitar su parte a una columna es restarle su proyección."""
    densos = [np.unique(c, return_inverse=True)[1] for c in codigos]
    de = _bloques(densos)
    filas = tuple(np.flatnonzero(de == b) for b in np.unique(de))
    return Base(filas, tuple(_ortonormal([k[f] for k in densos], raiz[f]) for f in filas))


def limpia(base: Base, columnas: np.ndarray) -> np.ndarray:
    sale = columnas.copy()
    for f, q, c in zip(base.filas, base.bloques, base.por(columnas)):
        sale[f] -= q @ c
    return sale


# --- Las filas de una distancia --------------------------------------------------------------------------------------------

def _cambio(p: Panel, semanas: np.ndarray, h: int) -> np.ndarray:
    """(semana, unidad): el resultado a distancia ``h``, o su cambio desde ``p.desde``."""
    llega = p.resultado[semanas + h]
    return llega if p.desde is None else llega - p.resultado[semanas + p.desde]


def resultado_de(p: Panel, t: Tramo) -> np.ndarray:
    """La columna que se explica, pesada y sin efectos fijos."""
    return limpia(t.base, _cambio(p, np.arange(t.semana.min(), t.semana.max() + 1), t.h)[t.semana - t.semana.min(), t.unidad] * t.raiz)


def tramo(p: Panel, h: int) -> Tramo:
    """Vale la fila si el resultado existe en ``s + h`` y hay causa para sus rezagos y sus semanas intermedias."""
    total = len(p.resultado)
    semanas = np.arange(REZAGOS_CAUSA, total - max(h, 0))
    vale = np.isfinite(_cambio(p, semanas, h)) & (p.peso[semanas + h] > 0)
    fila, unidad = np.nonzero(vale)
    semana = semanas[fila]
    raiz = np.sqrt(p.peso[semana + h, unidad])
    return Tramo(h, semana, unidad, raiz, base_de([f[semana + h, unidad] for f in p.fijos], raiz))


def tramos(p: Panel, horizontes: Sequence[int] = HORIZONTES) -> dict[int, Tramo]:
    return {h: tramo(p, h) for h in horizontes}


def columnas_causa(causa: np.ndarray, t: Tramo, aislada: bool = True) -> np.ndarray:
    """La categoría que se mide va primero; después, las otras de esa semana, los rezagos y, si se pide una semana ``aislada``, las intermedias."""
    ks = [0, *range(-REZAGOS_CAUSA, 0), *range(1, max(t.h, 0) + 1 if aislada else 1)]
    return np.concatenate([causa[t.semana + k, t.unidad] for k in ks], axis=1) * t.raiz[:, None]


def columnas_resultado(resultado: np.ndarray, t: Tramo, rezagos: Sequence[int] = ()) -> np.ndarray:
    """Los rezagos del resultado. Donde no hay dato van 0 y una marca: botar la fila dejaría sin inicio a cada temporada."""
    if not rezagos:
        return np.empty((len(t.semana), 0))
    lados = np.stack([np.where(t.semana >= k, resultado[t.semana - k, t.unidad], np.nan) for k in rezagos], axis=1)
    falta = ~np.isfinite(lados)
    centro = np.nanmean(lados) if not falta.all() else 0.0
    return np.hstack([np.where(falta, 0.0, lados - centro), falta.astype(float)]) * t.raiz[:, None]


# --- El efecto -------------------------------------------------------------------------------------------------------------

def _inversa(m: np.ndarray) -> np.ndarray:
    return np.linalg.pinv(m, rcond=1e-10, hermitian=True)


def parte(t: Tramo, y: np.ndarray, x: np.ndarray, grupo: np.ndarray, semanas: int, combina: Optional[np.ndarray] = None) -> Parte:
    """El efecto es el de la primera columna de ``x``, o la suma de las columnas que diga ``combina``. ``y`` ya viene sin efectos fijos; a ``x`` se le quitan
    aquí, sin armar la matriz limpia: en la prueba de azar esto se repite miles de veces."""
    combina = np.eye(1, x.shape[1])[0] if combina is None else combina
    en_base = t.base.por(x)
    inversa = _inversa(x.T @ x - sum(b.T @ b for b in en_base))
    coef = inversa @ (x.T @ y)

    def limpia_por(c: np.ndarray) -> np.ndarray:
        sale = x @ c
        for f, q, b in zip(t.base.filas, t.base.bloques, en_base):
            sale[f] -= q @ (b @ c)
        return sale

    resto = y - limpia_por(coef)
    libres = len(y) - t.base.columnas - x.shape[1]
    suma = limpia_por(inversa @ combina) * resto * np.sqrt((len(y) - 1) / max(libres, 1))
    aporte = np.zeros((semanas, grupo.max() + 1))
    np.add.at(aporte, (t.semana, grupo[t.unidad] if grupo.ndim == 1 else grupo[t.semana, t.unidad]), suma)
    return Parte(t.h, float(coef @ combina), aporte, len(y))


def respuesta(p: Panel, ts: Optional[Mapping[int, Tramo]] = None, rezagos: Sequence[int] = ()) -> dict[int, Parte]:
    """El efecto a cada distancia. Una causa que nunca ocurre es un error: la cuenta daría un cero exacto, y un cero exacto pasa por hallazgo."""
    if not p.causa[:, :, 0].any():
        raise ValueError("la causa no ocurre ninguna vez en este panel: revise de dónde salió")
    salen = {}
    for h, t in (ts or tramos(p)).items():
        y = resultado_de(p, t)
        x = np.hstack([columnas_causa(p.causa, t, p.aislada), columnas_resultado(p.resultado, t, rezagos)])
        salen[h] = parte(t, y, x, p.grupo, len(p.resultado))
    return salen


def de_una_vez(p: Panel, medidas: Mapping[K, Mapping[int, float]]) -> dict[K, Medida]:
    """Las mismas medidas por otro camino: una sola regresión con la causa de esta semana y de las 12 anteriores. Con ``desde`` explica el cambio de una semana
    a otra y suma los coeficientes. Solo mide hacia adelante."""
    cambio = p if p.desde is None else p._replace(resultado=np.diff(p.resultado, axis=0, prepend=np.nan), desde=None)
    t = tramo(cambio, 0)
    dentro = t.semana >= DESPUES
    t = Tramo(0, t.semana[dentro], t.unidad[dentro], t.raiz[dentro], base_de([f[t.semana, t.unidad][dentro] for f in p.fijos], t.raiz[dentro]))
    x = np.concatenate([p.causa[t.semana - k, t.unidad] for k in range(DESPUES + 1)], axis=1) * t.raiz[:, None]
    y, primera = resultado_de(cambio, t), np.eye(1, p.causa.shape[2])[0]

    def una(pesos: Mapping[int, float]) -> Medida:
        por_rezago = [pesos.get(k, 0.0) if p.desde is None else sum(w for h, w in pesos.items() if h >= k) for k in range(DESPUES + 1)]
        return junta({0: parte(t, y, x, p.grupo, len(p.resultado), np.kron(por_rezago, primera))}, {0: 1.0})
    return {k: una(w) for k, w in medidas.items()}


def _varianza(aporte: np.ndarray) -> float:
    """La mayor de tres: por semana, por grupo y por los dos a la vez. La de dos lados puede salir más chica que cada una por separado."""
    def de(sumas: np.ndarray) -> float:
        usados = int((sumas != 0).sum())
        return float((sumas ** 2).sum()) * usados / max(usados - 1, 1)
    semana, grupo, celda = de(aporte.sum(1)), de(aporte.sum(0)), de(aporte.ravel())
    return max(semana, grupo, semana + grupo - celda)


def junta(partes: Mapping[int, Parte], pesos: Mapping[int, float]) -> Medida:
    """Una combinación de distancias, con su error: las distancias comparten semanas y no son independientes."""
    aporte = sum(w * partes[h].aporte for h, w in pesos.items())
    return Medida(float(sum(w * partes[h].valor for h, w in pesos.items())), float(np.sqrt(_varianza(aporte))))


def por_semana(partes: Mapping[int, Parte]) -> dict[int, Medida]:
    return {h: junta(partes, {h: 1.0}) for h in partes}


def resumenes(partes: Mapping[int, Parte], desde: Optional[int] = None) -> dict[str, Medida]:
    """Lo que se decidió mirar antes de estimar. Si el resultado es un cambio desde la semana ``desde``, esa es cero por definición y no cuenta como previa."""
    previas = [h for h in PREVIAS if h != desde]
    que = {"semanas-0-1": {0: 0.5, 1: 0.5}, "acumulado-0-8": {h: 1.0 for h in range(9)}, "previas": {h: 1 / len(previas) for h in previas}}
    return {n: junta(partes, w) for n, w in que.items() if all(h in partes for h in w)}


def episodios(hay: np.ndarray, hueco: int = 4) -> list[tuple[int, int]]:
    """Primera y última semana de cada episodio. Uno termina después de ``hueco`` semanas seguidas sin la causa."""
    salen: list[tuple[int, int]] = []
    for s in np.flatnonzero(hay):
        if salen and s - salen[-1][1] <= hueco:
            salen[-1] = (salen[-1][0], int(s))
        else:
            salen.append((int(s), int(s)))
    return salen
