"""Las reglas simples que cualquier modelo tiene que superar. Solo miran la propia serie.

* **ultimo**: la semana que viene será como la última. Su rango sale de cuánto cambió antes la serie en ese mismo número de semanas.
* **ultimo-dia**: como el último **día** con precio. Una media semanal llega tarde: si el precio subió el jueves, la semana apenas lo dice. Es el rival justo
  de cualquier modelo que mire precios diarios (Working, 1960; Ellwanger y Snudden, 2023, con el petróleo). En un ingreso, igual que **ultimo**.
* **reciente**: igual que **ultimo-dia**, con un rango que sigue lo que cada alimento se mueve ahora. Mide cada error anterior en veces lo que ese alimento se
  movía entonces, junta los de todos y los estira a lo que se mueve hoy (simulación histórica filtrada; Barone-Adesi y otros, 1999).
* **ultimo-dia-agitado**: el mismo centro, con el rango más ancho si las últimas semanas vienen movidas y más angosto si vienen quietas. Un precio que salta
  una semana suele saltar la siguiente (Engle, 1982): un solo ancho para todo se queda corto justo cuando más importa.
* **estacional**: lo último, más lo que cambió el año pasado en esas mismas semanas.
* **epoca**: igual, con el cambio medio de todos los años anteriores, suavizado con las semanas de al lado.
* **suaviza**: nivel y tendencia que se van apagando (suavizado exponencial amortiguado; Gardner y McKenzie, 1985).

Todas trabajan en logaritmo: un precio no baja de cero y un cambio de 10 % pesa igual en la papa que en el limón. Las versiones de biblioteca de ETS y
ARIMA van aparte (``pronostico_clasicos.py``), porque piden más que numpy.
"""

from __future__ import annotations

from functools import partial
from typing import Callable, NamedTuple, Sequence

import numpy as np

from .pronostico_notas import NIVELES
from .pronostico_panel import DatosNoSirven, Vista

ANIO = 52
#: Con menos cambios anteriores que estos, sus cuantiles de 5 % y 95 % los pondría un solo caso.
MINIMO = 40


class Pregunta(NamedTuple):
    """Qué se pronostica: las series, cuántas semanas adelante y qué cuantiles."""

    objetivos: tuple[tuple[str, str], ...]
    horizontes: tuple[int, ...] = (1, 2, 3, 4)
    niveles: tuple[float, ...] = NIVELES


#: Recibe lo que se sabía y la pregunta; devuelve (objetivos, horizontes, cuantiles) en la unidad de la serie.
Modelo = Callable[[Vista, Pregunta], np.ndarray]


class Historia(NamedTuple):
    """Una serie por semana, en logaritmo."""

    #: Cada semana entera: lo que se quiere acertar.
    y: np.ndarray
    #: Cada semana con los días que hoy se conocen de la última: desde donde se pronostica.
    vista: np.ndarray
    #: El último día con dato de esa semana.
    dia: np.ndarray


#: De una historia y un salto en semanas, lo que se espera ``salto`` semanas después de cada semana de la historia, también de la última.
Punto = Callable[[Historia, int], np.ndarray]


def en_log(historia: np.ndarray, cero_es_falta: bool = False) -> np.ndarray:
    """Un cero no tiene logaritmo. En un precio es un error de la fuente. En las toneladas es una semana sin ese alimento: se salta, y el pronóstico parte de la
    anterior. Lo que se paga: si dejó de llegar de verdad, el modelo lo ve como un hueco."""
    if (historia < 0).any() or (not cero_es_falta and (historia == 0).any()):
        raise DatosNoSirven(f"hay un valor de {np.nanmin(historia)}: un precio tiene que ser mayor que cero, y un ingreso no puede ser negativo")
    return np.log(np.where(historia == 0, np.nan, historia))


def ultimo_dato(y: np.ndarray) -> int:
    """La posición de la última semana con dato. Si la fuente se atrasó, el salto hasta el futuro es más largo, y se dice así."""
    con = np.flatnonzero(np.isfinite(y))
    if not len(con):
        raise DatosNoSirven("la serie no tiene ninguna semana con dato")
    return int(con[-1])


def _ultimo_dia(cubo: np.ndarray) -> np.ndarray:
    hay = np.isfinite(cubo)
    cual = cubo.shape[1] - 1 - hay[:, ::-1].argmax(1)
    return np.where(hay.any(1), cubo[np.arange(len(cubo)), cual], np.nan)


def historia_de(vista: Vista, serie: str, lugar: str) -> Historia:
    es_precio = serie.startswith("precio")
    y, como_hoy = (en_log(x, cero_es_falta=not es_precio) for x in (vista.de(serie, lugar), vista.como_hoy(serie, lugar)))
    return Historia(y, como_hoy, np.log(_ultimo_dia(vista.dias_como_hoy(serie, lugar))) if es_precio else como_hoy)


#: Cuánto pesa una semana frente a la que le sigue (la memoria ronda las diez semanas), y cuántos cambios hacen falta para decir si viene movida.
MEMORIA, CAMBIOS = 0.9, 4


def agitacion(y: np.ndarray) -> np.ndarray:
    """Cuánto se viene moviendo la serie en cada semana: la media de sus cambios, sin signo, que olvida de a poco. Solo mira hacia atrás."""
    sale, suma, peso, vistos = np.full(len(y), np.nan), 0.0, 0.0, 0
    for k, cambio in enumerate(np.abs(np.diff(y, prepend=np.nan))):
        suma, peso = suma * MEMORIA, peso * MEMORIA
        if np.isfinite(cambio):
            suma, peso, vistos = suma + cambio, peso + 1, vistos + 1
        if vistos >= CAMBIOS:
            sale[k] = suma / peso
    return np.maximum(sale, 1e-4)


def pareja(y: np.ndarray) -> np.ndarray:
    """El mismo ancho para todas las semanas."""
    return np.ones(len(y))


def _con_errores(h: Historia, salto: int, espera: np.ndarray, niveles: Sequence[float], centrado: bool, medida: Callable = pareja) -> np.ndarray:
    """Los cuantiles alrededor de lo esperado, con los errores que la misma regla tuvo antes, cada uno en la ``medida`` de su semana."""
    fin, vale = ultimo_dato(h.vista), medida(h.vista)
    e = (h.y[salto:] - espera[:-salto]) / vale[:-salto]
    e = e[np.isfinite(e)]
    if len(e) < MINIMO:
        raise DatosNoSirven(f"solo {len(e)} pruebas anteriores a {salto} semanas; hacen falta {MINIMO} para dar un rango")
    if not np.isfinite(espera[fin]):
        raise DatosNoSirven("falta el dato de la misma época del año anterior")
    return espera[fin] + vale[fin] * np.quantile(np.concatenate([e, -e]) if centrado else e, niveles)


def _regla(punto: Punto, centrado: bool, vista: Vista, p: Pregunta, medida: Callable = pareja) -> np.ndarray:
    salen = []
    for objetivo in p.objetivos:
        h = historia_de(vista, *objetivo)
        atraso = len(h.vista) - 1 - ultimo_dato(h.vista)
        salen.append([_con_errores(h, k + atraso, punto(h, k + atraso), p.niveles, centrado, medida) for k in p.horizontes])
    return np.exp(np.array(salen))


#: Semanas en que lo que se movió un alimento pierde la mitad de su peso.
VIDA_MEDIA = 13


def movimiento(dia: np.ndarray) -> np.ndarray:
    """Cuánto se mueve la serie de una semana a la otra, pesando más lo reciente y contando esta. Con menos de medio año de historia, ``nan``."""
    d = np.abs(np.diff(dia, prepend=np.nan))
    hay, peso = np.isfinite(d), 0.5 ** (1 / VIDA_MEDIA)
    suma = cuenta = 0.0
    sale = np.full(len(d), np.nan)
    for n, (x, sirve) in enumerate(zip(np.where(hay, d, 0.0), hay)):
        suma, cuenta = suma * peso + x, cuenta * peso + sirve
        if hay[:n + 1].sum() >= ANIO // 2:
            sale[n] = suma / cuenta
    return np.where(sale > 0, sale, np.nan)


def _reciente(vista: Vista, p: Pregunta) -> np.ndarray:
    historias = [historia_de(vista, *o) for o in p.objetivos]
    mueve = [movimiento(h.dia) for h in historias]
    fin = [ultimo_dato(m) for m in mueve]
    salen = np.empty((len(historias), len(p.horizontes), len(p.niveles)))
    for i, k in np.ndindex(salen.shape[:2]):
        salto = p.horizontes[k] + len(mueve[i]) - 1 - fin[i]
        z = np.concatenate([(h.y[salto:] - h.dia[:-salto]) / m[:-salto] for h, m in zip(historias, mueve)])
        z = z[np.isfinite(z)]
        if len(z) < MINIMO:
            raise DatosNoSirven(f"solo {len(z)} pruebas anteriores a {salto} semanas; hacen falta {MINIMO} para dar un rango")
        salen[i, k] = historias[i].dia[fin[i]] + mueve[i][fin[i]] * np.quantile(np.concatenate([z, -z]), p.niveles)
    return np.exp(salen)


def _ultimo(h: Historia, salto: int) -> np.ndarray:
    return h.vista


def _dia(h: Historia, salto: int) -> np.ndarray:
    return h.dia


def _corre(y: np.ndarray, semanas: int) -> np.ndarray:
    """La serie de hace ``semanas``, alineada con la de hoy."""
    return np.concatenate([np.full(min(semanas, len(y)), np.nan), y[:max(0, len(y) - semanas)]])


def _un_anio_antes(h: Historia, salto: int) -> np.ndarray:
    """Lo último, más lo que cambió en esas mismas semanas del año anterior."""
    return h.vista + _corre(h.y, ANIO - salto) - _corre(h.y, ANIO)


def _suave(y: np.ndarray) -> np.ndarray:
    """La media de cada semana con sus dos vecinas ya conocidas en ese momento del año pasado."""
    lados = np.array([np.roll(y, -1), y, np.roll(y, 1)])
    lados[0, -1] = lados[2, 0] = np.nan
    cuenta = np.isfinite(lados).sum(0)
    return np.divide(np.nansum(lados, 0), cuenta, out=np.full(len(y), np.nan), where=cuenta > 0)


def _de_la_epoca(h: Historia, salto: int) -> np.ndarray:
    """Lo último, más el cambio medio de esas semanas en los años anteriores. ``ANIO - salto`` es 48 o más: la vecina de adelante ya era pasado."""
    s, cambios = _suave(h.y), []
    for anios in range(1, max(2, len(h.y) // ANIO + 1)):
        cambios.append(_corre(s, anios * ANIO - salto) - _corre(s, anios * ANIO))
    c = np.array(cambios)
    cuenta = np.isfinite(c).sum(0)
    return h.vista + np.divide(np.nansum(c, 0), cuenta, out=np.full(len(h.y), np.nan), where=cuenta > 0)


# --- Suavizado exponencial amortiguado -------------------------------------------------------------------------------------

_ALFAS, _BETAS, _FI = (0.2, 0.4, 0.6, 0.8, 1.0), (0.0, 0.1, 0.3), 0.9


def _estados(y: np.ndarray, alfa: float, beta: float) -> tuple[np.ndarray, np.ndarray]:
    """Nivel y tendencia al terminar cada semana. Una semana sin dato sigue la tendencia, sin corregirla."""
    nivel, tendencia = np.empty(len(y)), np.empty(len(y))
    n, t = y[np.flatnonzero(np.isfinite(y))[0]], 0.0
    for k, dato in enumerate(y):
        espera = n + _FI * t
        falla = dato - espera if np.isfinite(dato) else 0.0
        n, t = espera + alfa * falla, _FI * t + alfa * beta * falla
        nivel[k], tendencia[k] = n, t
    return nivel, tendencia


def _apagada(h: Historia, salto: int) -> np.ndarray:
    peso = sum(_FI ** k for k in range(1, salto + 1))

    def espera(alfa: float, beta: float) -> np.ndarray:
        nivel, tendencia = _estados(h.y, alfa, beta)
        return nivel + peso * tendencia

    return min((espera(a, b) for a in _ALFAS for b in _BETAS), key=lambda x: float(np.nanmean(np.abs(h.y[salto:] - x[:-salto]))))


BASES: dict[str, Modelo] = {
    "ultimo": partial(_regla, _ultimo, True),
    "ultimo-dia": partial(_regla, _dia, True),
    "reciente": _reciente,
    "ultimo-dia-agitado": partial(_regla, _dia, True, medida=agitacion),
    "estacional": partial(_regla, _un_anio_antes, False),
    "epoca": partial(_regla, _de_la_epoca, False),
    "suaviza": partial(_regla, _apagada, False),
}
