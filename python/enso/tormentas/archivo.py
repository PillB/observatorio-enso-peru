"""Lo que se pronosticó, guardado antes de saber qué pasó, en la computadora que calcula. Solo se agrega.

Un archivo ``pronosticos/AAAA/MM/DD/HHMM.npz`` por cálculo, con la hora de la imagen: la probabilidad publicada y
si ya llovía fuerte cerca, que es el pronóstico ingenuo contra el que se compara. Lo que ocurrió no se guarda: las imágenes
de la NOAA quedan en su archivo público. A los 21 días ya están contados en ``comprobacion.jsonl`` y se borran (``poda``):
sobran para volver a contar si aparece un error, y todo queda en unas decenas de MB.
"""

from __future__ import annotations

import contextlib
import io
import os
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Callable, Iterable

import numpy as np

from . import documento, malla
from .rasgos import VENTANAS

VERSION = 1
DIAS = 21


@dataclass(frozen=True)
class Pronostico:
    """``cruda[ventana, fila, columna]``: la probabilidad del modelo, como número de peldaño (``documento.codifica``).
    ``publicada[ventana, peldaño]``: a qué peldaño la llevó la corrección de ese momento; las dos juntas son lo publicado.
    ``ya``: si había lluvia fuerte a menos de 10 km al emitir. Se guarda la cruda porque de ella aprende ``recalibra.py``:
    si aprendiera de la ya corregida, corregiría dos veces."""

    imagen: datetime
    emitido: datetime
    version: str
    cruda: np.ndarray
    publicada: np.ndarray
    ya: np.ndarray


def ruta(carpeta: Path, imagen: datetime) -> Path:
    return carpeta / "pronosticos" / f"{imagen:%Y/%m/%d/%H%M}.npz"


def escribe(destino: Path, contenido: bytes) -> None:
    """De una vez (archivo temporal y cambio de nombre): un corte no deja un archivo a medias. ``fsync``, porque el cambio de nombre
    puede llegar al disco antes que el contenido, y entonces lo que queda es un archivo vacío con nombre de bueno."""
    destino.parent.mkdir(parents=True, exist_ok=True)
    temporal = destino.with_suffix(".tmp")
    with temporal.open("wb") as f:
        f.write(contenido)
        f.flush()
        os.fsync(f.fileno())
    os.replace(temporal, destino)


def guardar(carpeta: Path, x: Pronostico) -> Path:
    """No reemplaza un pronóstico ya guardado: cambiarlo después de saber qué pasó sería hacer trampa."""
    destino = ruta(carpeta, x.imagen)
    if destino.exists():
        return destino
    buf = io.BytesIO()
    np.savez_compressed(buf, version=VERSION, emitido=x.emitido.isoformat(), modelo=x.version, cruda=x.cruda,
                        publicada=x.publicada, ya=np.packbits(x.ya, axis=1))
    escribe(destino, buf.getvalue())
    return destino


def imagen_de(destino: Path) -> datetime:
    return datetime.strptime("".join(destino.with_suffix("").parts[-4:]), "%Y%m%d%H%M").replace(tzinfo=timezone.utc)


def _horas(rutas: Iterable[Path]) -> list[datetime]:
    """Las horas de esos archivos. Un nombre que no es una hora (las 24:30, un 30 de febrero) no detiene al servicio."""
    salen = []
    for r in rutas:
        with contextlib.suppress(ValueError):
            salen.append(imagen_de(r))
    return sorted(salen)


def abrir(destino: Path) -> Pronostico:
    imagen = imagen_de(destino)
    with np.load(destino, allow_pickle=False) as z:
        if int(z["version"]) != VERSION:
            raise ValueError(f"{destino}: versión {int(z['version'])}, se esperaba {VERSION}")
        cruda, publicada = z["cruda"], z["publicada"]
        ya = np.unpackbits(z["ya"], axis=1, count=cruda.shape[2]).astype(bool)
        _comprobar_tablas(cruda, publicada, ya)
        return Pronostico(imagen, datetime.fromisoformat(str(z["emitido"])), str(z["modelo"]), cruda, publicada, ya)


def _comprobar_tablas(cruda: np.ndarray, publicada: np.ndarray, ya: np.ndarray) -> None:
    """Sin esto, una tabla de otra forma o un peldaño que no existe se nota recién al contar, y detiene la cuenta de todo el día."""
    peldanos = len(documento.PELDANOS)
    muestra = documento.en_documento(malla.peru()).shape
    pedido = ((len(VENTANAS), *muestra), (len(VENTANAS), peldanos), muestra)
    if (cruda.shape, publicada.shape, ya.shape) != pedido or cruda.dtype != np.uint8 or publicada.dtype != np.uint8:
        raise ValueError(f"tablas de {cruda.shape}, {publicada.shape} y {ya.shape}, se esperaba {pedido}")
    if publicada.max() >= peldanos:
        raise ValueError(f"peldaño {publicada.max()}, el último es {peldanos - 1}")


def del_dia(carpeta: Path, dia: date) -> list[Path]:
    return sorted((carpeta / "pronosticos" / f"{dia:%Y/%m/%d}").glob("[0-2][0-9][0-5][0-9].npz"))


def abrir_dia(carpeta: Path, dia: date, avisa: Callable[[str], None]) -> list[Pronostico]:
    """Los pronósticos de un día que se pueden leer. Uno dañado o de otra versión se salta y se dice: no detiene a los demás."""
    salen = []
    for r in del_dia(carpeta, dia):
        try:
            salen.append(abrir(r))
        except Exception as e:  # noqa: BLE001 — un byte cambiado puede fallar de muchas maneras (zlib, zip, tokenize), y todas se dicen
            avisa(f"pronóstico guardado que no se pudo leer, no se cuenta: {r.name} del {dia}: {type(e).__name__}: {e}")
    return salen


def dias(carpeta: Path) -> list[date]:
    """Los días que tienen algún pronóstico guardado."""
    return sorted({h.date() for h in _horas((carpeta / "pronosticos").glob("*/*/*/[0-2][0-9][0-5][0-9].npz"))})


def poda(carpeta: Path, ahora: datetime) -> None:
    """Borra los pronósticos de hace más de ``DIAS`` días."""
    for dia in dias(carpeta):
        if ahora.date() - dia > timedelta(days=DIAS):
            for r in del_dia(carpeta, dia):
                r.unlink()
            with contextlib.suppress(OSError):  # algo que no puso este programa: la carpeta queda
                (carpeta / "pronosticos" / f"{dia:%Y/%m/%d}").rmdir()


def ultima_imagen(carpeta: Path, ahora: datetime) -> datetime | None:
    """La imagen del último pronóstico guardado, de ayer o de hoy. Sale del nombre: un archivo que no se puede abrir no impide
    calcular el siguiente."""
    for dia in (ahora.date(), ahora.date() - timedelta(days=1)):
        hay = _horas(del_dia(carpeta, dia))
        if hay:
            return hay[-1]
    return None
