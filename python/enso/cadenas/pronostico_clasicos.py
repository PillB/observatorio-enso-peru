"""ETS y ARIMA, elegidos y ajustados de nuevo cada lunes, serie por serie.

Son los rivales que pide el protocolo. Usan ``statsforecast``, la biblioteca de referencia de estos métodos (Hyndman y Khandakar, 2008): escribirlos a mano
sería comparar contra una copia propia, quizá peor. Solo los necesita quien compara modelos; lo que se publique no depende de este archivo salvo que gane.
"""

from __future__ import annotations

from functools import lru_cache, partial

import numpy as np

from .pronostico_bases import BASES, Modelo, Pregunta, historia_de, ultimo_dato
from .pronostico_panel import DatosNoSirven, Vista


def sin_huecos(y: np.ndarray) -> np.ndarray:
    """Hasta el último dato, con los huecos de en medio en línea recta entre sus lados. Un cuarto de huecos o más no se rellena."""
    y = y[np.flatnonzero(np.isfinite(y))[0]:ultimo_dato(y) + 1]
    falta = np.isnan(y)
    if falta.mean() > 0.25:
        raise DatosNoSirven(f"faltan {int(falta.sum())} de {len(y)} semanas: rellenarlas sería inventar la serie")
    k = np.arange(len(y))
    return np.interp(k, k[~falta], y[~falta])


@lru_cache(maxsize=None)
def _automatico(cual: str):
    from statsforecast.models import AutoARIMA, AutoETS

    return AutoETS(season_length=1, model="ZZN") if cual == "ets" else AutoARIMA(season_length=1)


def _cuantiles(r: dict, h: int, niveles) -> list[float]:
    """De los rangos simétricos de la biblioteca a cuantiles: el de 80 % da el 10 y el 90."""
    def uno(t: float) -> float:
        ancho = round(abs(2 * t - 1) * 100)
        return float(r["mean"][h] if ancho == 0 else r[f"{'lo' if t < 0.5 else 'hi'}-{ancho}"][h])
    return [uno(t) for t in niveles]


def _de_biblioteca(cual: str, vista: Vista, p: Pregunta) -> np.ndarray:
    anchos = sorted({round(abs(2 * t - 1) * 100) for t in p.niveles} - {0})
    salen = []
    for objetivo in p.objetivos:
        y = historia_de(vista, *objetivo).y
        atraso = len(y) - 1 - ultimo_dato(y)
        r = _automatico(cual).forecast(sin_huecos(y), h=max(p.horizontes) + atraso, level=anchos)
        salen.append([_cuantiles(r, h + atraso - 1, p.niveles) for h in p.horizontes])
    return np.exp(np.sort(np.array(salen), axis=-1))


CLASICOS: dict[str, Modelo] = {"ets": partial(_de_biblioteca, "ets"), "arima": partial(_de_biblioteca, "arima")}
#: Los del protocolo. Su promedio sale de lo que ya respondieron (``pronostico_banco.promedia``).
CUATRO = {"ultimo": BASES["ultimo"], "estacional": BASES["estacional"], **CLASICOS}
