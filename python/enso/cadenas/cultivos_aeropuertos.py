"""Temperatura diaria de los aeropuertos del Perú: archivo de informes horarios de la Universidad Estatal de Iowa (su robots.txt lo permite).

https://mesonet.agron.iastate.edu/request/daily.phtml · pide un año por vez · grados Fahrenheit.
"""

from __future__ import annotations

import csv
import io
from collections import defaultdict
from datetime import date, timedelta
from typing import Iterable

import numpy as np

URL = ("https://mesonet.agron.iastate.edu/cgi-bin/request/daily.py?network=PE__ASOS&stations=_ALL"
       "&sts={0}-01-01&ets={0}-12-31&var=max_temp_f,min_temp_f&na=blank&format=csv")
COLUMNA = {"maxima": "max_temp_f", "minima": "min_temp_f"}
#: Una semana con menos días que estos no sale.
DIAS = 6
#: Estación: latitud, longitud.
ESTACIONES = {
    "SPCL": (-8.38, -74.57), "SPGM": (-9.29, -76.01), "SPHI": (-6.79, -79.83), "SPHO": (-13.15, -74.20), "SPHY": (-13.71, -73.35),
    "SPJC": (-12.02, -77.11), "SPJI": (-7.17, -76.73), "SPJJ": (-11.78, -75.47), "SPJL": (-15.47, -70.16), "SPJR": (-7.14, -78.49),
    "SPLO": (-17.69, -71.34), "SPME": (-3.55, -80.38), "SPMS": (-5.89, -76.12), "SPQT": (-3.78, -73.31), "SPQU": (-16.34, -71.58),
    "SPRU": (-8.08, -79.11), "SPSO": (-13.74, -76.22), "SPST": (-6.51, -76.37), "SPTN": (-18.05, -70.28), "SPTU": (-12.61, -69.23),
    "SPUR": (-5.21, -80.62), "SPYL": (-4.58, -81.25), "SPZO": (-13.54, -71.94),
}


def por_semana(archivos: Iterable[str], semanas: np.ndarray, cual: str) -> np.ndarray:
    """Grados Celsius: una fila por semana (su lunes) y una columna por estación, en el orden de ``ESTACIONES``."""
    fila, columna = {str(s): i for i, s in enumerate(semanas)}, {e: j for j, e in enumerate(ESTACIONES)}
    lecturas: dict[tuple[int, int], list[float]] = defaultdict(list)
    for texto in archivos:
        for r in csv.DictReader(io.StringIO(texto)):
            if r["station"] in columna and r[COLUMNA[cual]]:
                dia = date.fromisoformat(r["day"])
                i = fila.get(str(dia - timedelta(days=dia.weekday())))
                if i is not None:
                    lecturas[i, columna[r["station"]]].append((float(r[COLUMNA[cual]]) - 32) / 1.8)
    sale = np.full((len(semanas), len(ESTACIONES)), np.nan)
    for (i, j), v in lecturas.items():
        if len(v) >= DIAS:
            sale[i, j] = float(np.mean(v))
    return sale
