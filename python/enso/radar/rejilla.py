"""Las celdas de cada radar: cuadrados de 4 por 4 puntos de su imagen, de 2 km en Piura e Ica y de medio kilómetro en Lima.

La imagen es un mapa con los grados del mismo largo en las dos direcciones y el radar en un punto conocido. Los dos números se
midieron sobre los rótulos el 25 de diciembre de 2026, a ojo y con error de un punto o dos (1 km); ``tools/radar_malla.py`` los comprueba
contra el satélite."""
from __future__ import annotations

import base64
import json
import zlib
from functools import lru_cache
from pathlib import Path
from typing import NamedTuple, Optional

import numpy as np

KM_GRADO = 111.2
LADO = 4  # puntos de la imagen por celda
PANEL = (168, 1248)  # filas de la imagen que son mapa
TAPADO = Path(__file__).with_name("tapado.json")


class Sitio(NamedTuple):
    lat: float
    lon: float
    columna: int  # del mapa, contando desde la izquierda de la imagen
    fila: int  # de la imagen entera, con su título
    por_grado: float
    km: tuple[int, int]  # entre qué distancias se usa: encima del radar no ve, y lejos el haz pasa por arriba de la lluvia


SITIOS = {"PIU": Sitio(-5.1671, -80.6892, 564, 679, 214, (10, 200)), "ICA": Sitio(-14.0490, -75.7514, 579, 679, 214, (10, 200)),
          "LIM": Sitio(-11.9639, -76.5425, 572, 688, 890, (3, 60))}


class Rejilla(NamedTuple):
    """``cerca``: a cuántos km de un lugar cuenta la lluvia. ``zonas``: los dos alrededores que se promedian. ``mancha``: desde
    cuántos mm/h y cuántos km² una mancha se sigue con su nombre. ``minimo``: cuántos km² seguidos tiene que tener un eco para ser lluvia."""

    clave: str
    nombre: str
    ciudad: tuple[str, float, float]
    norte: float
    oeste: float
    paso: float
    filas: int
    columnas: int
    cerca: float
    zonas: tuple[float, float]
    mancha: tuple[float, float]
    minimo: float

    @property
    def km(self) -> float:
        return self.paso * KM_GRADO

    def celdas_de(self, km2: float) -> int:
        return max(1, round(km2 / self.km**2))

    def celda(self, lat: float, lon: float) -> Optional[tuple[int, int]]:
        f, c = int(np.floor((self.norte - lat) / self.paso)), int(np.floor((lon - self.oeste) / self.paso))
        return (f, c) if 0 <= f < self.filas and 0 <= c < self.columnas else None

    def punto(self, f: float, c: float) -> tuple[float, float]:
        """Latitud y longitud del centro de una celda."""
        return self.norte - self.paso * (f + 0.5), self.oeste + self.paso * (c + 0.5)


#: Una celda de Piura o de Ica. En Lima la celda es dieciséis veces más chica, y sin esto un punto suelto de medio kilómetro contaba como lluvia: del 25 al 29
#: de diciembre de 2026 su radar marcó algo cerca del centro en 57 de cada 100 medias horas, y el satélite, en ninguna.
MINIMO_KM2 = 4.0


def _rejilla(clave: str, nombre: str, ciudad: tuple[str, float, float], ancho: int, cerca: float, zonas: tuple[float, float],
             mancha: tuple[float, float]) -> Rejilla:
    s = SITIOS[clave]
    return Rejilla(clave, nombre, ciudad, s.lat + (s.fila - PANEL[0]) / s.por_grado, s.lon - s.columna / s.por_grado, LADO / s.por_grado,
                   (PANEL[1] - PANEL[0]) // LADO, ancho // LADO, cerca, zonas, mancha, MINIMO_KM2)


#: En Lima 5 mm/h casi no se ve: ahí se sigue lo que llega a 1 mm/h, y las distancias son las de un radar tres veces más corto.
REJILLAS = {"PIU": _rejilla("PIU", "Piura", ("Piura", -5.1945, -80.6328), 1072, 10, (25, 50), (5, 40)),
            "ICA": _rejilla("ICA", "Ica", ("Ica", -14.0678, -75.7286), 1101, 10, (25, 50), (5, 40)),
            "LIM": _rejilla("LIM", "Lima", ("Lima", -12.0464, -77.0428), 1092, 5, (10, 20), (1, 5))}


@lru_cache(maxsize=None)
def lejania(clave: str) -> np.ndarray:
    """Kilómetros del radar a cada celda."""
    r, s = REJILLAS[clave], SITIOS[clave]
    lat, lon = r.punto(np.arange(r.filas), np.arange(r.columnas))
    return KM_GRADO * np.hypot((lat - s.lat)[:, None], ((lon - s.lon) * np.cos(np.radians(s.lat)))[None, :])


@lru_cache(maxsize=None)
def tapado(clave: str) -> np.ndarray:
    """Las celdas que quedan detrás de un cerro. Las calcula ``tools/radar_tapado.py`` con el relieve."""
    r, bits = REJILLAS[clave], zlib.decompress(base64.b64decode(json.loads(TAPADO.read_text(encoding="utf-8"))[clave]))
    return np.unpackbits(np.frombuffer(bits, np.uint8), count=r.filas * r.columnas).reshape(r.filas, r.columnas).astype(bool)


def en_rango(clave: str) -> np.ndarray:
    return lejania(clave) <= SITIOS[clave].km[1]


@lru_cache(maxsize=None)
def alcanza(clave: str) -> np.ndarray:
    """Las celdas donde «no llueve» quiere decir algo: a distancia del radar y sin un cerro delante. El círculo de encima del radar, que no ve,
    cuenta como cubierto: se rellena con lo de alrededor."""
    return en_rango(clave) & ~tapado(clave)


def en_celdas(clave: str, lluvia: np.ndarray, fijos: Optional[np.ndarray] = None) -> np.ndarray:
    """De mm/h por punto del mapa a mm/h por celda; NaN donde el radar no se usa. ``fijos``: los puntos que son cerros y no lluvia: la
    celda se promedia con los demás, y si es toda de cerros no se sabe."""
    r, km = REJILLAS[clave], lejania(clave)
    bloques = lluvia[:r.filas * LADO, :r.columnas * LADO].reshape(r.filas, LADO, r.columnas, LADO)
    usa = np.ones(bloques.shape, bool) if fijos is None else ~fijos[:r.filas * LADO, :r.columnas * LADO].reshape(bloques.shape)
    puntos = usa.sum((1, 3))
    media = (bloques * usa).sum((1, 3)) / np.maximum(puntos, 1)
    dentro = (km >= SITIOS[clave].km[0]) & (km <= SITIOS[clave].km[1]) & (puntos > 0)
    return np.where(dentro, media, np.nan).astype(np.float32)
