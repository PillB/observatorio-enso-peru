"""Qué modelos del tiempo se consultan, cuál es la corrida que toca y dónde queda guardada mientras sirve.

Cada corrida dura 6 horas y el cálculo se repite cada 15 minutos: se baja una vez y el recorte (unos 100 KB) queda en la
rama de datos. Así no se pide 30 veces lo mismo a la fuente y una caída de una hora no se nota.
"""

from __future__ import annotations

import contextlib
import io
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Callable, Optional

import numpy as np

from .. import disco
from . import ecmwf, gfs
from .intentos import Basta, motivo

CADA = timedelta(hours=6)
#: Corridas de cada modelo que se conservan.
CONSERVA = 3


@dataclass(frozen=True)
class Fuente:
    """``demora``: cuánto después de su hora ya está publicada. ``maximo``: con más edad no alcanza hasta la última ventana."""

    texto: str
    demora: timedelta
    maximo: timedelta
    bajar: Callable[[datetime, gfs.TraeRango], object]
    clase: type

    def corrida_para(self, emision: datetime) -> datetime:
        """La corrida más nueva que ya estaba publicada a la hora de emitir."""
        t = (emision - self.demora).astimezone(timezone.utc)
        return t.replace(hour=t.hour - t.hour % 6, minute=0, second=0, microsecond=0)


FUENTES = {
    "gfs": Fuente("NOAA, GFS 0,25°", gfs.DEMORA, gfs.MAXIMO, gfs.bajar, gfs.Ambiente),
    "ec": Fuente("ECMWF, IFS 0,25°", ecmwf.DEMORA, ecmwf.MAXIMO, ecmwf.bajar, ecmwf.Ambiente),
}

Trae = Callable[[str, datetime], object]


def abrir(ruta: Path, nombre: str, corrida: datetime):
    with np.load(ruta, allow_pickle=False) as z:
        return FUENTES[nombre].clase(corrida, {k: z[k] for k in z.files})


def guardado(carpeta: Path, red: gfs.TraeRango) -> Trae:
    """Trae una corrida: del disco si ya se bajó; si no, de la red, y la guarda y borra las más viejas de ese modelo."""
    def trae(nombre: str, corrida: datetime):
        destino = carpeta / "ambiente" / nombre / f"{corrida:%Y%m%d%H}.npz"
        with contextlib.suppress(Exception):  # no está, o quedó dañado (zlib, zip, numpy: cada daño falla distinto): se baja otra vez
            return abrir(destino, nombre, corrida)
        a = FUENTES[nombre].bajar(corrida, red)
        buf = io.BytesIO()
        np.savez_compressed(buf, **a.campos)
        disco.escribe(destino, buf.getvalue())
        for vieja in sorted(destino.parent.glob("*.npz"))[:-CONSERVA]:
            vieja.unlink()
        return a
    return trae


def reciente(nombre: str, emision: datetime, trae: Trae, avisa: Callable[[str], None]) -> Optional[object]:
    """La corrida que toca o, si no se puede leer, la anterior. ``None`` si ninguna sirve; siempre se dice por qué."""
    fuente = FUENTES[nombre]
    corrida = fuente.corrida_para(emision)
    while emision - corrida <= fuente.maximo:
        try:
            return trae(nombre, corrida)
        except Basta:
            raise
        except Exception as e:  # noqa: BLE001 — un índice que llega como página o un GRIB cortado fallan cada uno a su modo
            avisa(f"{fuente.texto}, corrida {corrida:%d/%m %HZ}, no sirve: {motivo(e)}")
        corrida -= CADA
    return None


def recientes(emision: datetime, trae: Trae, avisa: Callable[[str], None]) -> dict[str, object]:
    """Los modelos que llegaron. El cálculo tiene un ajuste para cada combinación, también para ninguno."""
    hay = {nombre: reciente(nombre, emision, trae, avisa) for nombre in FUENTES}
    return {nombre: a for nombre, a in hay.items() if a is not None}
