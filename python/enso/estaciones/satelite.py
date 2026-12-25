"""Lluvia diaria del satélite CMORPH2 (NOAA/CPC) sobre el Perú, de 07:00 a 07:00.

Es el segundo testigo del control de pluviómetros. Combina microondas e infrarrojo y sale con unas 12 horas de retraso.
Se eligió frente a la tasa de lluvia del GOES-19 porque explica mejor la lluvia medida en el Perú y en Colombia, sobre
todo donde no hay otra estación a menos de 30 km, y pesa la octava parte (`docs/estaciones-y-rios.md`).

Son 48 archivos por día, uno cada media hora, en celdas de 0,25°. Aquí se recortan al Perú y se guarda la suma del día.
El milimetraje del satélite nunca se publica como lluvia de una estación.
"""

from __future__ import annotations

import io
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from pathlib import Path

import numpy as np

URL = ("https://ftp.cpc.ncep.noaa.gov/precip/CMORPH2/CMORPH2NRT/DATA/%Y/%Y%m/%Y%m%d/"
       "CMORPH2_0.25deg-30min_%Y%m%d%H%M.RT.nc")
PASO = 0.25


@dataclass(frozen=True)
class Caja:
    sur: float
    norte: float
    oeste: float
    este: float

    @property
    def forma(self) -> tuple[int, int]:
        return round((self.norte - self.sur) / PASO), round((self.este - self.oeste) / PASO)


PERU = Caja(-19.5, 1.0, -82.25, -67.75)
MEDIAS_HORAS = 48
MINIMO = 40              # con menos medias horas, el día va sin satélite
INICIO_UTC = 12          # las 07:00 de Lima
ESCALA = 0.01            # los archivos traen centésimas de mm/h


class SateliteError(Exception):
    """El archivo no tiene la forma esperada."""


def recorta(contenido: bytes, caja: Caja = PERU) -> np.ndarray:
    """Un archivo de media hora, en mm/h, recortado a la caja. Sur arriba. NaN donde el satélite no midió."""
    import h5py

    try:
        with h5py.File(io.BytesIO(contenido)) as h:
            lat, lon = h["lat"][:], h["lon"][:]
            crudo, escala = h["cmorph"], float(h["cmorph"].attrs["scale_factor"][0])
            lon = np.where(lon > 180, lon - 360, lon)
            f, c = (lat > caja.sur) & (lat < caja.norte), (lon > caja.oeste) & (lon < caja.este)
            z = crudo[0][np.ix_(f, c)].astype(float)
    except Exception as e:  # noqa: BLE001  un archivo dañado hace fallar a h5py de muchas formas, y ninguna es nuestra
        raise SateliteError(f"CMORPH2 con otra forma: {e!r}") from e
    if z.shape != caja.forma or abs(escala - ESCALA) > 1e-9:
        raise SateliteError(f"CMORPH2 con otra malla o escala: {z.shape}, {escala}")
    return np.where(z < 0, np.nan, z * escala)


def del_dia(dia: date, trae: Callable[[str], bytes | None], caja: Caja = PERU,
            hora_utc: int = INICIO_UTC) -> tuple[np.ndarray | None, int]:
    """Milímetros del día pluviométrico que empieza a las 07:00 de `dia`, y cuántas medias horas llegaron."""
    inicio = datetime(dia.year, dia.month, dia.day, hora_utc)
    urls = [(inicio + timedelta(minutes=30 * k)).strftime(URL) for k in range(MEDIAS_HORAS)]
    with ThreadPoolExecutor(6) as ex:
        partes = [recorta(b, caja) for b in ex.map(trae, urls) if b is not None]
    if len(partes) < MINIMO:
        return None, len(partes)
    pila = np.stack(partes)
    medidos = (~np.isnan(pila)).sum(0)
    media = np.nansum(pila, 0) / np.maximum(medidos, 1)
    return np.where(medidos >= MINIMO, media * 24, np.nan), len(partes)


def ruta(carpeta: Path, dia: date) -> Path:
    return carpeta / "satelite" / f"{dia.isoformat()}.npz"


def guarda(carpeta: Path, dia: date, mm: np.ndarray) -> None:
    """Décimas de milímetro en enteros; -1 es sin dato."""
    p = ruta(carpeta, dia)
    p.parent.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(p, mm=np.where(np.isnan(mm), -1, np.round(mm * 10)).astype("int16"))


def abre(carpeta: Path, dia: date) -> np.ndarray | None:
    p = ruta(carpeta, dia)
    if not p.exists():
        return None
    with np.load(p, allow_pickle=False) as z:
        crudo = z["mm"]
    if crudo.shape != PERU.forma:
        raise SateliteError(f"{p}: guardado con otra forma {crudo.shape}")
    return np.where(crudo < 0, np.nan, crudo / 10)


def dentro(lat: np.ndarray, lon: np.ndarray, caja: Caja = PERU) -> np.ndarray:
    """¿Cae en el recorte, con una celda de margen para la media de 3x3?"""
    return ((lat >= caja.sur + PASO) & (lat < caja.norte - PASO) & (lon >= caja.oeste + PASO) & (lon < caja.este - PASO))


def _celdas(lat: np.ndarray, lon: np.ndarray, caja: Caja) -> tuple[np.ndarray, np.ndarray]:
    f = np.floor((lat - caja.sur) / PASO).astype(int)
    c = np.floor((lon - caja.oeste) / PASO).astype(int)
    if not dentro(lat, lon, caja).all():
        raise ValueError("hay una estación fuera del recorte del satélite")
    return f, c


def rasgos(dias: list[np.ndarray | None], lat: np.ndarray, lon: np.ndarray, caja: Caja = PERU) -> dict[str, np.ndarray]:
    """`s1`: la celda de la estación; `s3`: la media de 3x3 celdas. NaN los días sin satélite."""
    f, c = _celdas(lat, lon, caja)
    s1, s3 = np.full((len(lat), len(dias)), np.nan), np.full((len(lat), len(dias)), np.nan)
    for j, z in enumerate(dias):
        if z is None:
            continue
        s1[:, j] = np.log1p(z[f, c])
        s3[:, j] = np.log1p(sum(z[f + a, c + b] for a in (-1, 0, 1) for b in (-1, 0, 1)) / 9)
    return {"s1": s1, "s3": s3}
