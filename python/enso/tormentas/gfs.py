"""El ambiente según el modelo GFS de la NOAA (0,25°, abierto en ``s3://noaa-gfs-bdp-pds``): humedad, inestabilidad y lluvia.

El satélite dice dónde llueve; el modelo, si el aire de alrededor puede sostener otra tormenta dentro de 2 a 4 horas. Se
piden por ``Range`` solo los campos que se usan (unos 5 MB por corrida de los 540 MB del archivo). El viento se
probó y no mejoró nada: hacia dónde va la lluvia se mide mejor en las propias imágenes (docs/tormentas.md).

Se usan las horas 6, 12 y 18 de la corrida más nueva que ya cumplió ``DEMORA``: a la hora 6 todavía no ha terminado de
publicarse la siguiente. Una más vieja que ``MAXIMO`` no se usa (``ambiente.py`` elige cuál).
"""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Callable, Optional

import cv2
import numpy as np

from ..tablero.pro_red import FuenteError
from . import malla

BASE = "https://noaa-gfs-bdp-pds.s3.amazonaws.com"
#: Con más de 13 horas y media, la mitad de la última ventana cae después de la hora 18, la última que se baja.
DEMORA, MAXIMO = timedelta(hours=5), timedelta(hours=13, minutes=30)
HORAS = (6, 12, 18)
#: Nombre propio: campo y nivel en el índice, si es promedio, y los límites físicos que se aceptan.
CAMPOS = {
    "cape": ("CAPE:surface", False, (0, 9000)), "agua": ("PWAT:entire atmosphere", False, (0, 90)),
    "humedad": ("RH:700 mb", False, (0, 100.01)), "lluvia": ("PRATE:surface", True, (0, 0.1)),
}
#: Lo que cada mensaje dice de sí mismo, con los números de la OMM: campo (disciplina, categoría, número), superficie, nivel y si es promedio.
#: Leído de los archivos de la NOAA el 30 de diciembre de 2026.
IDENTIDAD = {"cape": (0, 7, 6, 1, 0, "instant"), "agua": (0, 1, 3, 200, 0, "instant"), "humedad": (0, 1, 1, 100, 700, "instant"),
             "lluvia": (0, 1, 7, 1, 0, "avg")}
GRILLA, NORTE, OESTE, FILAS, COLUMNAS = 0.25, 3.0, -86.0, 97, 85

TraeRango = Callable[[str, Optional[tuple[int, int]]], bytes]


@dataclass(frozen=True)
class Ambiente:
    """``campos[nombre][hora, fila, columna]`` en la grilla del modelo, para las horas ``HORAS`` de la corrida."""

    corrida: datetime
    campos: dict[str, np.ndarray]
    copia: Optional[str] = None  # de qué servidor se bajó (``ambiente.py``)

    def en(self, desde: datetime, hasta: datetime) -> dict[str, np.ndarray]:
        """Los campos en la malla del cálculo a la mitad de la ventana, interpolados entre las horas guardadas."""
        momento = desde + (hasta - desde) / 2
        lugar = float(np.interp((momento - self.corrida) / timedelta(hours=1), HORAS, range(len(HORAS))))
        k = min(int(lugar), len(HORAS) - 2)
        w = lugar - k
        return {n: a_malla(v[k] * (1 - w) + v[k + 1] * w) for n, v in self.campos.items()}


def a_malla(campo: np.ndarray) -> np.ndarray:
    columnas = ((malla.longitudes() - OESTE) / GRILLA).astype(np.float32)
    filas = ((NORTE - malla.latitudes()) / GRILLA).astype(np.float32)
    return cv2.remap(campo.astype(np.float32), *np.meshgrid(columnas, filas), cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)


def direccion(corrida: datetime, hora: int) -> str:
    return f"{BASE}/gfs.{corrida:%Y%m%d}/{corrida:%H}/atmos/gfs.t{corrida:%H}z.pgrb2.0p25.f{hora:03d}"


def tramo(indice: str, nombre: str) -> tuple[int, int]:
    """Dónde empieza y cuánto mide un campo, según el índice ``.idx`` del archivo."""
    busca, promedio, _ = CAMPOS[nombre]
    lineas = indice.splitlines()
    for linea, sigue in zip(lineas, lineas[1:]):
        if f":{busca}" in linea and (" ave " in linea) == promedio:
            inicio = int(linea.split(":")[1])
            return inicio, int(sigue.split(":")[1]) - inicio
    raise FuenteError(f"GFS: el índice no trae «{busca}» ({len(lineas)} líneas)")


def entero(contenido: bytes, de: str) -> bytes:
    """El mensaje, si está de punta a punta: empieza en «GRIB», mide lo que él mismo dice y termina en «7777». ``eccodes`` abre sin quejarse uno al que
    le falta la segunda mitad."""
    dice = int.from_bytes(contenido[8:16], "big")
    if (contenido[:4], dice, contenido[-4:]) != (b"GRIB", len(contenido), b"7777"):
        raise FuenteError(f"{de}: mensaje incompleto o dañado: {len(contenido)} bytes, dice {dice}, empieza {contenido[:4]!r} y termina {contenido[-4:]!r}")
    return contenido


def leer(contenido: bytes, nombre: str, corrida: datetime, hora: int) -> np.ndarray:
    """Un campo recortado al Perú con margen. Comprueba corrida, grilla, que sea ese campo a esa hora, y los límites físicos: la copia de otro
    servidor puede traer un mensaje entero y bien hecho que no es el que se pidió."""
    import eccodes as ec

    g = ec.codes_new_from_message(entero(contenido, f"GFS, {nombre}"))
    try:
        dicho = tuple(ec.codes_get(g, k) for k in ("dataDate", "dataTime", "Ni", "Nj", "latitudeOfFirstGridPointInDegrees",
                                                   "longitudeOfFirstGridPointInDegrees", "jScansPositively"))
        pedido = (int(f"{corrida:%Y%m%d}"), corrida.hour * 100, 1440, 721, 90.0, 0.0, 0)
        if dicho != pedido:
            raise FuenteError(f"GFS, {nombre}: corrida o grilla distinta: llegó {dicho}, se esperaba {pedido}")
        es = (*(ec.codes_get(g, k, int) for k in ("discipline", "parameterCategory", "parameterNumber", "typeOfFirstFixedSurface", "level")),
              ec.codes_get(g, "stepType"), ec.codes_get(g, "startStep", int), ec.codes_get(g, "endStep", int))
        pide = (*IDENTIDAD[nombre], hora - 6 if IDENTIDAD[nombre][-1] == "avg" else hora, hora)
        if es != pide:
            raise FuenteError(f"GFS, {nombre}: campo u hora distinta: llegó {es}, se esperaba {pide}")
        valores = ec.codes_get_values(g).reshape(721, 1440)
    finally:
        ec.codes_release(g)
    f, c = round((90 - NORTE) / GRILLA), round((360 + OESTE) / GRILLA)
    corte = valores[f:f + FILAS, c:c + COLUMNAS].astype(np.float32)
    minimo, maximo = CAMPOS[nombre][2]
    if corte.min() < minimo or corte.max() > maximo:
        raise FuenteError(f"GFS, {nombre}: de {corte.min():.3g} a {corte.max():.3g}, fuera de {minimo} a {maximo}")
    return corte


def bajar(corrida: datetime, trae: TraeRango, hilos: int = 6) -> Ambiente:
    """La corrida completa o ninguna: con un campo de otra hora el ajuste no vale."""
    indices = {h: trae(direccion(corrida, h) + ".idx", None).decode("ascii", "replace") for h in HORAS}

    def uno(pedido: tuple[str, int]) -> np.ndarray:
        nombre, hora = pedido
        return leer(trae(direccion(corrida, hora), tramo(indices[hora], nombre)), nombre, corrida, hora)

    with ThreadPoolExecutor(hilos) as grupo:
        salen = list(grupo.map(uno, [(n, h) for n in CAMPOS for h in HORAS]))
    return Ambiente(corrida, {n: np.stack(salen[len(HORAS) * i:len(HORAS) * (i + 1)]) for i, n in enumerate(CAMPOS)})
