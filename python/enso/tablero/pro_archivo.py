"""Archivo de corridas del ECMWF recortadas al Perú: sin él, ningún pronóstico se podría comprobar después.

Un archivo ``AAAAMMDDHH.npz`` por corrida, con todas las probabilidades de los siete umbrales para cada día pluviométrico
en todo el recuadro del Perú, no solo lo que mostró la pantalla: así se puede rehacer cualquier pronóstico, también
para una ciudad que hoy no se muestra. Se guardan 180 días.

    python -m enso.tablero.pro_archivo --dir CARPETA            # baja las corridas en línea que falten
    python -m enso.tablero.pro_archivo --dir CARPETA --lista    # qué hay guardado

Salidas: 0 la corrida más nueva publicada está guardada; 1 no se pudo guardar ninguna corrida reciente; 2 mal uso.
"""

from __future__ import annotations

import argparse
import io
import os
import sys
import time
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Callable, Optional

from .pro_ecmwf import CAJA, PASO, UMBRALES, Corrida, bajar, candidatas
from .pro_red import FuenteError, cliente_http

DIAS_GUARDADOS = 180
VERSION = 1


def ruta(carpeta: Path, corrida: datetime) -> Path:
    return carpeta / f"{corrida:%Y%m%d%H}.npz"


def corridas(carpeta: Path) -> list[datetime]:
    """Las corridas guardadas, de la más vieja a la más nueva."""
    return sorted(datetime.strptime(p.stem, "%Y%m%d%H").replace(tzinfo=timezone.utc)
                  for p in carpeta.glob("[0-9]*.npz") if len(p.stem) == 10 and p.stem.isdigit())


def guardar(carpeta: Path, c: Corrida) -> Path:
    """Escribe la corrida de una vez (archivo temporal y cambio de nombre): un corte no deja un archivo a medias."""
    import numpy as np

    carpeta.mkdir(parents=True, exist_ok=True)
    buf = io.BytesIO()
    np.savez_compressed(buf, version=VERSION, p=c.p, dias=np.array([d.isoformat() for d in c.dias]),
                        umbrales=np.array(UMBRALES), caja=np.array(CAJA), paso=PASO)
    destino = ruta(carpeta, c.corrida)
    temporal = destino.with_suffix(".tmp")
    temporal.write_bytes(buf.getvalue())
    os.replace(temporal, destino)
    return destino


def abrir(carpeta: Path, corrida: datetime) -> Corrida:
    """Lee una corrida guardada. ``allow_pickle`` queda apagado: el archivo son solo números y fechas."""
    import numpy as np

    with np.load(ruta(carpeta, corrida), allow_pickle=False) as z:
        forma = (int(z["version"]), tuple(z["umbrales"].tolist()), tuple(z["caja"].tolist()), float(z["paso"]))
        if forma != (VERSION, UMBRALES, CAJA, PASO):
            raise FuenteError(f"{ruta(carpeta, corrida)}: guardado con otra forma {forma}")
        return Corrida(corrida, [date.fromisoformat(d) for d in z["dias"].tolist()], z["p"])


def podar(carpeta: Path, ahora: datetime) -> list[datetime]:
    """Borra lo que pasó de 180 días y devuelve qué borró."""
    viejas = [c for c in corridas(carpeta) if ahora - c > timedelta(days=DIAS_GUARDADOS)]
    for c in viejas:
        ruta(carpeta, c).unlink()
    return viejas


def completar(carpeta: Path, ahora: datetime, trae: Callable[[datetime], Corrida],
              di: Callable[[str], None] = print) -> list[datetime]:
    """Baja las corridas en línea que falten. Una que falla no impide guardar las demás."""
    guardadas, tengo = [], set(corridas(carpeta))
    for corrida in candidatas(ahora):
        if corrida in tengo:
            continue
        t0 = time.monotonic()
        try:
            c = trae(corrida)
        except FuenteError as e:
            di(f"{corrida:%Y-%m-%d %HZ}: {e}")
            continue
        destino = guardar(carpeta, c)
        guardadas.append(corrida)
        di(f"{corrida:%Y-%m-%d %HZ}: {len(c.dias)} días, bajó {c.bytes_bajados / 1e6:.1f} MB en "
           f"{time.monotonic() - t0:.0f} s, guardó {destino.stat().st_size / 1e3:.0f} KB")
    return guardadas


def main(argv: Optional[list[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--dir", type=Path, required=True)
    ap.add_argument("--lista", action="store_true")
    a = ap.parse_args(argv)
    ahora = datetime.now(timezone.utc)
    if not a.lista:
        with cliente_http() as cliente:
            completar(a.dir, ahora, lambda c: bajar(c, cliente))
        for c in podar(a.dir, ahora):
            print(f"{c:%Y-%m-%d %HZ}: borrada, pasó de {DIAS_GUARDADOS} días")
    hay = corridas(a.dir)
    print(f"{len(hay)} corridas guardadas" + (f", de {hay[0]:%Y-%m-%d %HZ} a {hay[-1]:%Y-%m-%d %HZ}" if hay else ""))
    return 0 if hay and ahora - hay[-1] < timedelta(hours=36) else 1


if __name__ == "__main__":
    sys.exit(main())
