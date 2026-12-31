"""El ambiente según el modelo europeo (ECMWF IFS, 0,25°, datos abiertos): lluvia, inestabilidad y agua en la columna.

Es la segunda opinión para las ventanas lejanas. A 3 horas o más ya no manda la tormenta que se ve sino si la noche da para
otra, y ahí dos modelos que se equivocan por separado dicen más que uno: en noviembre y diciembre de 2026, con él se anunciaron
con 3 horas 66 y no 56 de cada 100 lluvias fuertes en todo el país, y 82 y no 61 en la costa, con casi las mismas
falsas alarmas (docs/tormentas.md).

Se lee la copia oficial en Google Cloud (``gs://ecmwf-open-data``), que llega a la vez que la del ECMWF; la de Amazon
contesta «espere» (503) a más de la mitad de los pedidos y por eso es la segunda (``ambiente.py``). Una corrida se publica entre 6 h 30 min y 7 h 35 min después de su hora. Por
``Range``, unos 3 MB. Licencia CC-BY-4.0 (https://www.ecmwf.int/en/forecasts/datasets/open-data).
"""

from __future__ import annotations

import json
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Optional

import numpy as np

from ..tablero.pro_red import FuenteError
from . import gfs

BASE = "https://storage.googleapis.com/ecmwf-open-data"
DEMORA = timedelta(hours=8)
#: Con más edad, la última ventana (6 h 30 min después de la imagen) quedaría pasada la última hora que se baja.
MAXIMO = timedelta(hours=20)
#: Campo, nombre en el índice, horas que se bajan, límites físicos y unidad. ``tp`` es lluvia acumulada desde la corrida.
CAMPOS = {
    "tp": ("tp", (6, 9, 12, 15, 18, 21, 24, 27), (-1e-6, 2), "m"),
    "cape": ("mucape", (12, 18), (0, 12000), "J kg**-1"),
    "agua": ("tcwv", (12, 18), (0, 90), "kg m**-2"),
}


@dataclass(frozen=True)
class Ambiente:
    """``campos[nombre][hora, fila, columna]`` en el mismo recorte que el GFS; cada campo, en sus horas de ``CAMPOS``."""

    corrida: datetime
    campos: dict[str, np.ndarray]
    copia: Optional[str] = None  # de qué servidor se bajó (``ambiente.py``)

    def _a_la_hora(self, nombre: str, momento: datetime) -> np.ndarray:
        horas, v = CAMPOS[nombre][1], self.campos[nombre]
        lugar = float(np.interp((momento - self.corrida) / timedelta(hours=1), horas, range(len(horas))))
        k = min(int(lugar), len(horas) - 2)
        return v[k] * (1 - (lugar - k)) + v[k + 1] * (lugar - k)

    def en(self, desde: datetime, hasta: datetime) -> dict[str, np.ndarray]:
        """En la malla del cálculo: la lluvia media de la ventana en mm/h, y lo demás a la mitad de ella."""
        medio = desde + (hasta - desde) / 2
        acumula = self._a_la_hora("tp", hasta) - self._a_la_hora("tp", desde)
        return {"lluvia": gfs.a_malla(1000 * acumula / ((hasta - desde) / timedelta(hours=1))),
                "cape": gfs.a_malla(self._a_la_hora("cape", medio)), "agua": gfs.a_malla(self._a_la_hora("agua", medio))}


def direccion(corrida: datetime, hora: int, serie: str = "oper") -> str:
    return f"{BASE}/{corrida:%Y%m%d}/{corrida:%H}z/ifs/0p25/{serie}/{corrida:%Y%m%d%H}0000-{hora}h-{serie}-fc"


def tramo(indice: str, nombre: str, corrida: datetime) -> tuple[int, int]:
    """Dónde empieza y cuánto mide un campo, según el ``.index`` (una línea JSON por mensaje)."""
    filas = [json.loads(x) for x in indice.splitlines() if x.strip()]
    hay = [x for x in filas if x["param"] == CAMPOS[nombre][0] and x["levtype"] == "sfc"]
    if not hay:
        raise FuenteError(f"ECMWF: el índice no trae «{CAMPOS[nombre][0]}» ({len(filas)} mensajes)")
    if hay[0]["date"] + hay[0]["time"] != f"{corrida:%Y%m%d%H%M}":
        raise FuenteError(f"ECMWF: el índice es de la corrida {hay[0]['date']} {hay[0]['time']} y se pidió {corrida:%Y%m%d %H%M}")
    return int(hay[0]["_offset"]), int(hay[0]["_length"])


def leer(contenido: bytes, nombre: str, corrida: datetime, hora: int) -> np.ndarray:
    """Un campo en el recorte del GFS. La grilla es la misma, pero empieza en 180° y no en 0°: se comprueba."""
    import eccodes as ec

    g = ec.codes_new_from_message(gfs.entero(contenido, f"ECMWF, {nombre}"))
    try:
        dicho = tuple(ec.codes_get(g, k) for k in ("shortName", "dataDate", "dataTime", "endStep", "Ni", "Nj", "latitudeOfFirstGridPointInDegrees",
                                                   "longitudeOfFirstGridPointInDegrees", "jScansPositively", "units"))
        pedido = (CAMPOS[nombre][0], int(f"{corrida:%Y%m%d}"), corrida.hour * 100, hora, 1440, 721, 90.0, 180.0, 0, CAMPOS[nombre][3])
        if dicho != pedido:
            raise FuenteError(f"ECMWF, {nombre}: campo, corrida, grilla o unidad distinta: llegó {dicho}, se esperaba {pedido}")
        valores = ec.codes_get_values(g).reshape(721, 1440)
    finally:
        ec.codes_release(g)
    f, c = round((90 - gfs.NORTE) / gfs.GRILLA), round((180 + gfs.OESTE) / gfs.GRILLA)
    corte = valores[f:f + gfs.FILAS, c:c + gfs.COLUMNAS].astype(np.float32)
    minimo, maximo = CAMPOS[nombre][2]
    if corte.min() < minimo or corte.max() > maximo:
        raise FuenteError(f"ECMWF, {nombre}: de {corte.min():.3g} a {corte.max():.3g}, fuera de {minimo} a {maximo}")
    return corte


def bajar(corrida: datetime, trae: gfs.TraeRango, serie: str = "oper", hilos: int = 6) -> Ambiente:
    """La corrida completa o ninguna. ``serie``: hasta 2025, las de 06 y 18 UTC se llamaban ``scda``."""
    pedidos = [(n, h) for n, (_, horas, *_) in CAMPOS.items() for h in horas]

    def indice(hora: int) -> str:
        return trae(direccion(corrida, hora, serie) + ".index", None).decode("utf-8", "replace")

    with ThreadPoolExecutor(hilos) as grupo:
        horas = sorted({h for _, h in pedidos})
        indices = dict(zip(horas, grupo.map(indice, horas)))
        salen = dict(zip(pedidos, grupo.map(lambda p: leer(trae(direccion(corrida, p[1], serie) + ".grib2", tramo(indices[p[1]], p[0], corrida)),
                                                           p[0], corrida, p[1]), pedidos)))
    return Ambiente(corrida, {n: np.stack([salen[n, h] for h in horas]) for n, (_, horas, *_) in CAMPOS.items()})
