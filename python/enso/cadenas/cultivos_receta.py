"""Lo que ``cultivos_diario`` necesita de la historia, en archivos chicos que van con el código: los pesos, lo usual y las semanas ya leídas.

La estimación de cada distrito es lineal en los aeropuertos y en las celdas del modelo, y una provincia es un promedio de distritos. Sumar los pesos una sola vez da
lo mismo que estimar los 1 891 distritos cada tres horas. Se vuelve a hacer una vez al año, cuando el SENAMHI alarga el PISCOt: ``python -m enso.cadenas.cultivos aprende``.
"""

from __future__ import annotations

from collections import defaultdict
from typing import Iterable, Mapping, Sequence

import numpy as np

from enso.cadenas import cultivos_aeropuertos as aero
from enso.cadenas.calor import VALLES
from enso.cadenas.cultivos_limites import Regla, campos_de
from enso.cadenas.cultivos_rejilla import Distrito, celda, por_provincia
from enso.cadenas.cultivos_temperatura import Aprendido

#: Un peso menor mueve menos de una centésima de grado.
MINIMO = 5e-4
#: La malla de MERRA-2 y de GEOS-IT en el depósito de la NASA.
LAT, LON = np.arange(-90, 90.1, 0.5), np.arange(-180, 180, 0.625)
Series = Mapping[str, set[str]]
"""serie → provincias."""


def _sufijo(campos: Sequence[str], lugar: str, con_serie: Mapping[str, set[str]]) -> str:
    if lugar in con_serie.get(campos[0], ()):
        return f"-{campos[0]}"
    if "campo" not in campos:
        raise ValueError(f"{lugar}: tiene muy pocas hectáreas de {campos[0]} para decir su temperatura")
    return ""


def series(variable: str, sufijo: str) -> list[str]:
    """La media no se guarda: es la mitad de la máxima más la mínima."""
    return [f"temperatura.{cual}.estimada{sufijo}" for cual in (("maxima", "minima") if variable == "media" else (variable,))]


def de_las_reglas(rs: Iterable[Regla], con_serie: Mapping[str, set[str]]) -> dict[str, set[str]]:
    """Qué temperaturas mira la tabla de límites y el nodo del calor. ``con_serie``: alimento → provincias con bastante de él; las demás usan toda la tierra de cultivo."""
    pide: dict[str, set[str]] = defaultdict(set)
    pide["temperatura.minima.estimada-papa"] |= set(VALLES)
    for r in rs:
        if r.se_calcula:
            for lugar in r.lugares:
                for serie in series(r.variable, _sufijo(campos_de(r, lugar), lugar, con_serie)):
                    pide[serie].add(lugar)
    return dict(pide)


def pesos(distritos: Sequence[Distrito], hectareas: Mapping[str, float]) -> dict[str, np.ndarray]:
    """provincia → cuánto pesa en ella cada distrito. Es ``por_provincia`` mirado al revés: así no hay dos formas de pesar."""
    return por_provincia(np.eye(len(distritos)), list(distritos), hectareas, iguales=True)


def _junta(nombres: Iterable[str], pesos: Iterable[float]) -> dict[str, float]:
    suma: dict[str, float] = defaultdict(float)
    for nombre, p in zip(nombres, pesos):
        suma[nombre] += float(p)
    return {k: round(v, 4) for k, v in sorted(suma.items()) if abs(v) >= MINIMO}


def lluvia(lat: np.ndarray, lon: np.ndarray, vale: np.ndarray, distritos: Sequence[Distrito], w: np.ndarray) -> dict[str, float]:
    """Celda → peso. ``w``: los pesos de una provincia. Un distrito sin una celda con dato cerca es un error, no un cero."""
    suyos = [(d, p) for d, p in zip(distritos, w, strict=True) if p]
    sitios = [celda(lat, lon, vale, d) for d, _ in suyos]
    if None in sitios:
        raise ValueError(f"{suyos[sitios.index(None)][0].ubigeo}: no hay una celda con dato cerca")
    return _junta((f"{lat[i]:.3f},{lon[j]:.3f}" for i, j in sitios), (p for _, p in suyos))


def _malla(d: Distrito) -> str:
    return f"{LAT[np.abs(LAT - d.lat).argmin()]:.3f},{LON[np.abs(LON - d.lon).argmin()]:.3f}"


def temperatura(a: Aprendido, distritos: Sequence[Distrito], w: np.ndarray) -> dict:
    """La curva lleva lo normal del SENAMHI y lo que separa a los dos modelos de la NASA: lo que entra después es la celda del modelo tal como viene."""
    k = np.flatnonzero(w)
    del_modelo = w[k] * a.pesos[-1, k]
    curva = a.distritos[:, k] @ w[k] + (a.cosido - a.modelo)[:, k] @ del_modelo
    de_aeropuertos = a.pesos[:-1, k] * w[k]
    estaciones = list(aero.ESTACIONES)
    if not np.isfinite(curva).all():
        raise ValueError(f"{distritos[k[0]].ubigeo[:4]}: un distrito con hectáreas y sin temperatura del SENAMHI")
    return {"curva": [round(float(x), 4) for x in curva], "aeropuertos": _junta((estaciones[e] for e in a.cerca[:, k].ravel()), de_aeropuertos.ravel()),
            "celdas": _junta((_malla(distritos[q]) for q in k), del_modelo)}


def curvas(a: Aprendido) -> dict[str, list[float]]:
    """Lo normal de cada aeropuerto, para saber cuánto se aparta."""
    return {e: [round(float(x), 4) for x in a.aeropuertos[:, k]] for k, e in enumerate(aero.ESTACIONES)}
