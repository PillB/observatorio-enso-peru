"""Combustible, luz y comida como un solo sistema: siete ecuaciones que se resuelven juntas, mes por mes, y dos VAR para comparar. Cálculo puro, sin datos ni archivos.

Cada ecuación parte de lo que dice la teoría (cuánto pasa del petróleo al grifo, cuánto responde la cosecha al precio) y se aparta solo si los datos insisten. Lo de afuera
(petróleo, granos, urea, dólar y mar) no responde al Perú. La cosecha y el precio de la comida se encuentran el mismo mes: la cosecha entra como la predice su propia ecuación
(mínimos cuadrados en dos etapas), para no confundir «hay poca y sube» con «sube y se manda más».

Las reglas del concurso, escritas antes de ver ninguna cifra, están en ``docs/tablero/cadenas/macro.md``.
"""

from __future__ import annotations

from typing import Callable, Mapping, NamedTuple, Optional, Sequence

import numpy as np

from . import macro_var as mv
from .macro_pronostico import arrastre

ANIO = 12
AFUERA = ("petroleo", "granos", "urea", "dolar")
ADENTRO = ("combustible", "luz", "gwh", "cosecha", "comida", "resto", "pbi")
NOMBRES = (*AFUERA, *ADENTRO)
MERCADOS = ("combustible", "luz", "comida")
#: Cuántos meses tarde se conoce cada serie el primer día del mes: 1 es el mes anterior.
TARDA = {"luz": 2, "gwh": 3, "cosecha": 3, "pbi": 3}
TARDA_MAR = 3
PRIMERO = 15
#: Cuántos meses de petróleo ya conocido le puede deber el grifo.
DEBE = 3


class Panel(NamedTuple):
    """``y``: logaritmos, un mes por fila y una columna por cada uno de ``NOMBRES``. ``mar``: las mismas filas.

    Una columna que nunca se mueve es una serie que ese país no tiene: no se aprende su ecuación, no entra al VECM y a las demás no les dice nada.
    """

    desde: int
    y: np.ndarray
    mar: np.ndarray

    def hasta(self, origen: int) -> "Panel":
        """Lo que se conocía el primer día del mes ``origen``."""
        largo = origen - self.desde
        y, mar = self.y[:largo].copy(), self.mar[:largo].copy()
        for k, n in TARDA.items():
            y[largo - n + 1:, NOMBRES.index(k)] = np.nan
        mar[largo - TARDA_MAR + 1:] = np.nan
        return Panel(self.desde, y, mar)


def tiene(y: np.ndarray, cual: str) -> bool:
    v = y[:, NOMBRES.index(cual)]
    return float(np.nanmax(v) - np.nanmin(v)) > 0


class Termino(NamedTuple):
    """Una parte de una ecuación: cuánto se parte de creer que pesa, y cuánto se deja mover. ``enlace``: viene de otro mercado de adentro."""

    valor: Callable[["Vista", int], float]
    media: float
    suelto: float
    enlace: bool = False


class Vista(NamedTuple):
    """Las series con la estación quitada del cambio de cada mes."""

    y: np.ndarray
    mar: np.ndarray

    def de(self, cual: str, t: int) -> float:
        return float(self.y[t, NOMBRES.index(cual)])

    def cambia(self, cual: str, t: int, meses: int = 1) -> float:
        return self.de(cual, t) - self.de(cual, t - meses)


def _cambio(cual: str, media: float, suelto: float, atras: int = 0, meses: int = 1, enlace: bool = False) -> Termino:
    return Termino(lambda v, t: v.cambia(cual, t - atras, meses), media, suelto, enlace)


def _nivel(de: str, media: float, suelto: float, enlace: bool = False, resta: Sequence[str] = ()) -> Termino:
    return Termino(lambda v, t: v.de(de, t - 1) - sum(v.de(r, t - 1) for r in resta), media, suelto, enlace)


def _mar(suelto: float) -> Termino:
    """El promedio de los tres a cinco meses de antes."""
    return Termino(lambda v, t: float(v.mar[t - 5:t - 2].mean()), 0.0, suelto)


def _en_soles(de: str, media: float, suelto: float, atras: int) -> Termino:
    return Termino(lambda v, t: v.cambia(de, t - atras) + v.cambia("dolar", t - atras), media, suelto)


def _nivel_soles(de: str, media: float, suelto: float) -> Termino:
    return Termino(lambda v, t: v.de(de, t - 1) + v.de("dolar", t - 1), media, suelto)


def _precio_que_vio(v: Vista, t: int) -> float:
    """La comida contra el resto, de 3 a 12 meses antes: lo que vio quien sembró."""
    return float(np.mean([v.de("comida", t - k) - v.de("resto", t - k) for k in range(3, 13)]))


#: En el orden en que se resuelven dentro de un mes.
ECUACIONES: Mapping[str, tuple[Termino, ...]] = {
    "pbi": (_cambio("pbi", 0.0, 0.3, 1), _nivel("pbi", -0.05, 0.05)),
    "combustible": (_en_soles("petroleo", 0.33, 0.15, 0), _en_soles("petroleo", 0.20, 0.10, 1), _en_soles("petroleo", 0.10, 0.10, 2), _en_soles("petroleo", 0.07, 0.10, 3),
                    _cambio("combustible", 0.0, 0.2, 1), _nivel("combustible", -0.05, 0.05), _nivel_soles("petroleo", 0.035, 0.05)),
    "luz": (_cambio("luz", 0.0, 0.2, 1), _cambio("dolar", 0.10, 0.10, 1, 3), _cambio("resto", 0.20, 0.20, 1, 3), _nivel("luz", -0.03, 0.03), _nivel("resto", 0.03, 0.03),
            _cambio("combustible", 0.03, 0.05, 1, 3, True), _cambio("gwh", 0.0, 0.05, 1, 12, True), _mar(0.003)),
    "gwh": (_cambio("gwh", -0.3, 0.2, 1), _cambio("pbi", 0.50, 0.20), _nivel("gwh", -0.10, 0.10), _nivel("pbi", 0.09, 0.10), _nivel("luz", -0.035, 0.03, True, ("resto",))),
    "cosecha": (_cambio("cosecha", -0.3, 0.2, 1), _nivel("cosecha", -0.20, 0.15), _cambio("urea", -0.006, 0.01, 3, 9), Termino(_precio_que_vio, 0.02, 0.02, True), _mar(0.01)),
    "comida": (_cambio("comida", 0.3, 0.2, 1), _cambio("resto", 0.20, 0.20, 1), _en_soles("granos", 0.03, 0.03, 0), _en_soles("granos", 0.03, 0.03, 1), _en_soles("granos", 0.03, 0.03, 2),
               _cambio("pbi", 0.05, 0.05), _nivel("comida", -0.05, 0.04), _nivel("resto", 0.04, 0.04), _nivel_soles("granos", 0.01, 0.01), _mar(0.003),
               _cambio("cosecha", -0.10, 0.10, 0, 1, True), _nivel("cosecha", -0.015, 0.015, True), _cambio("combustible", 0.05, 0.05, 0, 1, True),
               _cambio("combustible", 0.03, 0.05, 1, 1, True), _cambio("luz", 0.02, 0.03, 0, 1, True)),
    "resto": (_cambio("resto", 0.4, 0.2, 1), _cambio("dolar", 0.05, 0.05, 1, 3), _cambio("comida", 0.05, 0.05, 1, 1, True), _cambio("combustible", 0.03, 0.03, 0, 1, True),
              _cambio("luz", 0.02, 0.03, 0, 1, True)),
}


class Sistema(NamedTuple):
    #: Por ecuación: la constante, lo que crece cada mes y un peso por término.
    pesos: dict[str, np.ndarray]
    #: Por mes del año, lo que cambia cada serie de más o de menos. Suma cero.
    estacion: np.ndarray
    #: El mar: constante y sus seis meses anteriores.
    mar: np.ndarray
    enlazado: bool


# --- Aprender ------------------------------------------------------------------------------------------------------------------

def _estacion(y: np.ndarray) -> np.ndarray:
    d = np.diff(y, axis=0)
    fase = np.arange(1, len(y)) % ANIO
    s = np.array([np.nanmean(d[fase == k], axis=0) for k in range(ANIO)])
    s -= s.mean(axis=0)
    s[:, :len(AFUERA)] = 0
    return s


def _acumula(estacion: np.ndarray, largo: int) -> np.ndarray:
    """Lo que la estación ha sumado hasta cada mes. Da la vuelta cada año."""
    return np.cumsum(np.vstack([np.zeros(estacion.shape[1]), estacion[np.arange(1, largo) % ANIO]]), axis=0)


def _usados(nombre: str, enlazado: bool) -> list[Termino]:
    return [x for x in ECUACIONES[nombre] if enlazado or not x.enlace]


def _filas(v: Vista, nombre: str, enlazado: bool, meses: Sequence[int]) -> np.ndarray:
    return np.array([[1.0, t / 100, *(x.valor(v, t) for x in _usados(nombre, enlazado))] for t in meses])


def _hacia_la_teoria(x: np.ndarray, d: np.ndarray, usados: Sequence[Termino], ancho: float = 1.0) -> np.ndarray:
    """Regresión que parte de la teoría. ``ancho``: por cuánto se multiplica lo que se deja mover. El ancho del error sale de una primera vuelta."""
    media = np.array([0.0, 0.0, *(u.media for u in usados)])
    freno = np.array([0.0, 0.0, *((ancho * u.suelto) ** -2 for u in usados)])
    freno[1] = 1e-6
    b, var = media, float(np.var(d))
    for _ in range(5):
        b = np.linalg.solve(x.T @ x / var + np.diag(freno), x.T @ d / var + freno * media)
        var = float(np.mean((d - x @ b) ** 2))
    return b


def aprende(p: Panel, enlazado: bool = True, ancho: float = 1.0) -> Sistema:
    """Solo con los meses en que se conoce todo."""
    estacion = _estacion(p.y)
    limpio = p.y - _acumula(estacion, len(p.y))
    completo = int(np.flatnonzero(np.isfinite(p.y).all(axis=1) & np.isfinite(p.mar))[-1]) + 1
    meses, pesos = np.arange(PRIMERO, completo), {}
    visto = limpio.copy()
    for nombre in (k for k in ECUACIONES if tiene(p.y, k)):
        i, v = NOMBRES.index(nombre), Vista(visto if nombre == "comida" else limpio, p.mar)
        x, d = _filas(v, nombre, enlazado, meses), limpio[meses, i] - limpio[meses - 1, i]
        pesos[nombre] = _hacia_la_teoria(x, d, _usados(nombre, enlazado), ancho)
        if nombre == "cosecha":
            visto[meses, i] = limpio[meses - 1, i] + x @ pesos[nombre]
    return Sistema(_dos_etapas(pesos, limpio, visto, p.mar, meses, enlazado, ancho), estacion, mv._ecuacion_indice(p.mar[:completo]), enlazado)


def _dos_etapas(pesos: dict[str, np.ndarray], limpio: np.ndarray, visto: np.ndarray, mar: np.ndarray, meses: np.ndarray, enlazado: bool, ancho: float) -> dict[str, np.ndarray]:
    """La comida otra vez: el cambio de la cosecha de este mes, el que predijo su ecuación; todo lo demás, lo que pasó."""
    if not enlazado:
        return pesos
    usados, i, c = _usados("comida", True), NOMBRES.index("comida"), NOMBRES.index("cosecha")
    x = _filas(Vista(limpio, mar), "comida", True, meses)
    cual = next(k for k, u in enumerate(usados) if u.enlace)
    x[:, 2 + cual] = visto[meses, c] - limpio[meses - 1, c]
    return pesos | {"comida": _hacia_la_teoria(x, limpio[meses, i] - limpio[meses - 1, i], usados, ancho)}


# --- Pronosticar ---------------------------------------------------------------------------------------------------------------

def _sigue_mar(s: Sistema, mar: np.ndarray, hasta: int) -> np.ndarray:
    sale = [x for x in mar if np.isfinite(x)]
    while len(sale) <= hasta:
        sale.append(float(s.mar[0] + s.mar[1:] @ np.array(sale[-len(s.mar) + 1:])[::-1]))
    return np.array(sale)


def _afuera(p: Panel, hasta: int, sabiendo: Optional[Panel]) -> tuple[np.ndarray, Optional[np.ndarray]]:
    """Lo de afuera se queda donde estaba; ``sabiendo``: lo que de verdad pasó, solo para saber si el mecanismo está bien."""
    y = np.vstack([p.y, np.full((hasta + 1 - len(p.y), len(NOMBRES)), np.nan)])
    n = len(AFUERA)
    if sabiendo is not None:
        y[:, :n] = sabiendo.y[:hasta + 1, :n]
        return y, sabiendo.mar[:hasta + 1]
    y[len(p.y):, :n] = p.y[-1, :n]
    return y, None


def _un_mes(s: Sistema, limpio: np.ndarray, mar: np.ndarray, t: int, empuje: Mapping[str, float]) -> None:
    """Resuelve el mes ``t``, una ecuación tras otra. Lo que ya se conoce se respeta."""
    v = Vista(limpio, mar)
    for nombre in ECUACIONES:
        i = NOMBRES.index(nombre)
        if not np.isfinite(limpio[t, i]):
            cambio = float(_filas(v, nombre, s.enlazado, [t])[0] @ s.pesos[nombre]) if nombre in s.pesos else 0.0
            limpio[t, i] = limpio[t - 1, i] + cambio + empuje.get(nombre, 0.0)


def camino(s: Sistema, p: Panel, hasta: int, *, sabiendo: Optional[Panel] = None, corrige: bool = False) -> np.ndarray:
    """Los logaritmos hasta la fila ``hasta``. ``corrige``: lo que cada ecuación venía fallando se apaga como se apagó antes."""
    todo, mar = _afuera(p, hasta, sabiendo)
    mar = _sigue_mar(s, p.mar, hasta) if mar is None else mar
    suma = _acumula(s.estacion, hasta + 1)
    limpio = todo - suma
    completo = int(np.flatnonzero(np.isfinite(p.y).all(axis=1))[-1]) + 1
    falla = _falla(s, limpio, mar, completo) if corrige else {}
    for t in range(completo, hasta + 1):
        _un_mes(s, limpio, mar, t, {k: u * r ** (t - completo + 1) for k, (u, r) in falla.items()})
    return limpio + suma


def _falla(s: Sistema, limpio: np.ndarray, mar: np.ndarray, completo: int) -> dict[str, tuple[float, float]]:
    """Por ecuación: su promedio de error de los últimos tres meses, y cuánto se parece cada error al anterior."""
    v, meses, sale = Vista(limpio, mar), np.arange(PRIMERO, completo), {}
    for nombre in s.pesos:
        i = NOMBRES.index(nombre)
        e = limpio[meses, i] - limpio[meses - 1, i] - _filas(v, nombre, s.enlazado, meses) @ s.pesos[nombre]
        sale[nombre] = (float(e[-3:].mean()), float(np.clip(e[1:] @ e[:-1] / (e[:-1] @ e[:-1]), 0, 0.95)))
    return sale


# --- Los dos VAR ---------------------------------------------------------------------------------------------------------------

DEL_VAR = ("petroleo", "granos", "dolar", "combustible", "luz", "cosecha", "comida", "resto")
DEL_VECM = ("petroleo", "granos", "combustible", "luz", "comida", "resto")


def camino_bvar(p: Panel, hasta: int) -> np.ndarray:
    """El VAR bayesiano de ``macro_var``, con las series de los tres mercados."""
    i = [NOMBRES.index(k) for k in DEL_VAR]
    y = p.y[:, i]
    completo = int(np.flatnonzero(np.isfinite(y).all(axis=1))[-1]) + 1
    sale = np.full((hasta + 1, len(NOMBRES)), np.nan)
    sale[:, i] = mv.pronostica(mv.aprende(y[:completo], None, p.desde), y, None, p.desde, hasta + 1)
    return sale


def _vuelve_juntas(d: np.ndarray, antes: np.ndarray, corto: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Johansen: las combinaciones de niveles que mejor predicen el cambio, de mayor a menor, y el logaritmo de lo que deja cada una."""
    def sin(a: np.ndarray) -> np.ndarray:
        return a - corto @ np.linalg.lstsq(corto, a, rcond=None)[0]
    r0, r1 = sin(d), sin(antes)
    s00, s11, s01 = r0.T @ r0 / len(d), r1.T @ r1 / len(d), r0.T @ r1 / len(d)
    raiz = np.linalg.inv(np.linalg.cholesky(s11 + 1e-10 * np.trace(s11) * np.eye(len(s11))))
    valor, vector = np.linalg.eigh(raiz @ s01.T @ np.linalg.solve(s00, s01) @ raiz.T)
    orden = np.argsort(valor)[::-1]
    return raiz.T @ vector[:, orden], np.log(1 - np.clip(valor[orden], 0, 1 - 1e-9))


def camino_vecm(p: Panel, hasta: int, rezagos: int = 2, *, de: Sequence[str] = DEL_VECM, cuerdas: bool = True) -> np.ndarray:
    """Corrección de errores: cuántas combinaciones vuelven juntas lo escoge el criterio de Schwarz. Petróleo y granos van en soles.

    ``cuerdas=False``: ninguna. Con una sola serie en ``de`` queda su estación y sus dos últimos cambios, el gemelo más simple del VECM.
    """
    estas = [k for k in de if tiene(p.y, k)]
    i, dolar = [NOMBRES.index(k) for k in estas], p.y[:, [NOMBRES.index("dolar")]]
    y = p.y[:, i] + np.where(np.isin(estas, AFUERA), dolar, 0)
    completo = int(np.flatnonzero(np.isfinite(y).all(axis=1))[-1]) + 1
    meses = np.arange(rezagos + 1, completo)
    def corto(z: np.ndarray, t: int) -> np.ndarray:
        fase = np.eye(ANIO)[t % ANIO]
        return np.concatenate([*(z[t - k] - z[t - k - 1] for k in range(1, rezagos + 1)), fase])
    x, d, antes = np.array([corto(y, t) for t in meses]), y[meses] - y[meses - 1], y[meses - 1]
    vectores, deja = _vuelve_juntas(d, antes, x)
    n, k = len(meses), y.shape[1]
    rango = min(range(k + 1 if cuerdas else 1), key=lambda r: n * deja[:r].sum() + r * (2 * k - r) * np.log(n))
    beta = vectores[:, :rango]
    b = np.linalg.lstsq(np.column_stack([x, antes @ beta]), d, rcond=None)[0]
    todo = np.vstack([y[:completo], np.full((hasta + 1 - completo, k), np.nan)])
    for t in range(completo, hasta + 1):
        nuevo = todo[t - 1] + np.concatenate([corto(todo, t), todo[t - 1] @ beta]) @ b
        todo[t] = np.where(np.isfinite(y[t]), y[t], nuevo) if t < len(y) else nuevo
    sale = np.full((hasta + 1, len(NOMBRES)), np.nan)
    sale[:, i] = todo
    return sale


# --- Un origen -----------------------------------------------------------------------------------------------------------------

def en_un_anio(y: np.ndarray, cual: str, t: int) -> float:
    """Cuánto sube ese precio en los doce meses que terminan en ``t``, en %."""
    i = NOMBRES.index(cual)
    return 100 * float(np.exp(y[t, i] - y[t - ANIO, i]) - 1)


def autorregresion(y: np.ndarray, cual: str, destino: int) -> float:
    """Directa a esa distancia, sobre el cambio de un año, con 1 a 4 meses de atrás: la misma de ``macro_pronostico``."""
    i = NOMBRES.index(cual)
    u = int(np.flatnonzero(np.isfinite(y[:, i]))[-1])
    g, pasos = np.array([en_un_anio(y, cual, t) for t in range(ANIO + 2, u + 1)]), destino - u
    mejor = (float("inf"), float("nan"))
    for k in range(1, 5):
        x = np.array([[1.0, *g[t - k + 1:t + 1][::-1]] for t in range(3, len(g))])
        d, hoy = g[3 + pasos:], x[-1]
        x = x[:len(d)]
        b = np.linalg.lstsq(x, d, rcond=None)[0]
        mejor = min(mejor, (float(len(d) * np.log(np.mean((d - x @ b) ** 2)) + (k + 1) * np.log(len(d))), float(hoy @ b)))
    return mejor[1]


def grifo(p: Panel, destino: int) -> float:
    """El combustible con una sola ecuación: lo que le falta por seguir al petróleo en soles de ese mes y los tres de antes. Desde hoy el petróleo no se mueve.

    Cinco números por mínimos cuadrados. ``destino``: fila. La escribió la validación después de ver los resultados: es una regla a la que hay que ganarle, no un candidato.
    """
    y, petroleo = p.y[:, NOMBRES.index("combustible")], p.y[:, NOMBRES.index("petroleo")] + p.y[:, NOMBRES.index("dolar")]
    d, dx = np.diff(y), np.diff(petroleo)
    x = np.array([[1.0, *dx[t - DEBE:t + 1][::-1]] for t in range(DEBE, len(d))])
    b = np.linalg.lstsq(x, d[DEBE:], rcond=None)[0]
    dx = np.concatenate([dx, np.zeros(destino - len(y) + 1)])
    pasos = [b @ [1.0, *dx[t - DEBE:t + 1][::-1]] for t in range(len(d), len(dx))]
    return en_un_anio(np.concatenate([y, y[-1] + np.cumsum(pasos)])[:, None].repeat(len(NOMBRES), axis=1), "combustible", destino)


def regla(p: Panel, cual: str, destino: int) -> float:
    """La regla simple más fuerte de cada precio: ``grifo`` para el combustible, el arrastre para los demás. ``p``: lo conocido; ``destino``: fila."""
    if cual == "combustible":
        return grifo(p, destino)
    y = p.y[:, NOMBRES.index(cual)]
    return arrastre(y[:np.flatnonzero(np.isfinite(y))[-1] + 1], p.desde, p.desde + destino)


def centros(entero: Panel, origen: int, distancias: Sequence[int]) -> dict[tuple[str, str, int], float]:
    """Lo que dice cada modelo, conociendo solo lo de ese día. ``sistema-sabiendo`` conoce además lo de afuera que vino después: no es un pronóstico."""
    p = entero.hasta(origen)
    largo, hasta = len(p.y), len(p.y) + max(distancias)
    unido, suelto = aprende(p), aprende(p, False)
    caminos = {"sistema": camino(unido, p, hasta), "sueltas": camino(suelto, p, hasta), "sistema-ancho": camino(aprende(p, ancho=2.0), p, hasta), "corregido": camino(unido, p, hasta, corrige=True), "bvar": camino_bvar(p, hasta),
               "vecm": camino_vecm(p, hasta), "sistema-sabiendo": camino(unido, p, hasta, sabiendo=entero) if hasta < len(entero.y) else None}
    sale = {(n, m, h): en_un_anio(c, m, largo + h) for n, c in caminos.items() if c is not None for m in MERCADOS for h in distancias}
    for m in MERCADOS:
        g = np.array([en_un_anio(p.y, m, t) for t in range(ANIO, largo)])
        g = g[np.isfinite(g)]
        for h in distancias:
            sale["autorregresion", m, h] = autorregresion(p.y, m, largo + h)
            sale["mitad", m, h] = (sale["sistema", m, h] + sale["autorregresion", m, h]) / 2
            sale["promedio-de-cuatro", m, h] = float(np.mean([sale[k, m, h] for k in ("autorregresion", "sistema", "bvar", "vecm")]))
            sale["repite", m, h], sale["promedio", m, h] = float(g[-1]), float(g[-60:].mean())
    return sale
