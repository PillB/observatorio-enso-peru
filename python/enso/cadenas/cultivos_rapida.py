"""Baja la lluvia del satélite de todos los años en la versión rápida, que es la que se lee a diario, y deja ``imerg.npz``: lo que pide ``cultivos``.

    python -m enso.cadenas.cultivos_rapida CARPETA      # cuando cambie la versión del satélite, o para rehacer la historia. Unos 50 minutos la primera vez

Comparar la lluvia de hoy con la de antes pide que las dos salgan de la misma versión. La NASA guarda en AWS la definitiva hasta el 30 de setiembre de 2025 y la rápida desde
el día siguiente, en el mismo archivo y sin decirlo. SERVIR (NASA y USAID) entrega la rápida de todos los años, rehecha con la versión 07 desde junio de 2000.

Cada medio año queda en ``CARPETA/rapida/``: lo ya bajado no se pide otra vez, salvo el que está en curso. Trampas de la fuente:

- No hay nada antes del 8 de junio de 2000, y faltan 41 días: mayo de 2024, del 1 al 7 de junio de 2014 y tres sueltos. Un día que falta se toma del archivo de la NASA, que de
  casi todos tiene la definitiva, y se dice cuáles fueron.
- El pedido se hace, se espera y se recoge: son tres direcciones, y un pedido que falla contesta ``-1`` con un 200.
- Los bordes de la rejilla no caen justo en los del Perú: se toma la celda por su centro.

Necesita ``h5py`` (``requirements-estaciones.txt``). La ronda de cada tres horas no pasa por aquí.
"""

from __future__ import annotations

import io
import json
import sys
import time
import zipfile
from datetime import date, timedelta
from pathlib import Path
from typing import Callable, Iterator

import numpy as np

from enso.cadenas import cultivos_nasa as nasa

SERVIR = "https://climateserv.servirglobal.net/api/"
#: NASA-IMERG-V07-Late 1 Day, en su lista de conjuntos. 7 es «NetCDF».
CONJUNTO, NETCDF = 226, 7
PRIMERO, DIA = date(2000, 6, 8), timedelta(days=1)
#: Con esta diferencia o menos, en mm, una celda dice lo mismo en las dos fuentes. SERVIR guarda una décima; la NASA, dos.
IGUAL = 0.06
#: De cada 100 celdas de un día reciente, las que tienen que decir lo mismo que la NASA. En 2026 fueron todas; en los años que la NASA tiene en definitiva, de 35 a 80.
COINCIDEN = 0.98
ZARR, CAMPO = "imerg/spatial/power_imerg_daily_spatial_utc.zarr", "IMERG_PRECTOT"
Pide = Callable[..., bytes]


def medios_anios(hasta: date) -> Iterator[tuple[date, date]]:
    for anio in range(PRIMERO.year, hasta.year + 1):
        for desde, fin in ((date(anio, 1, 1), date(anio, 6, 30)), (date(anio, 7, 1), date(anio, 12, 31))):
            if fin >= PRIMERO and desde <= hasta:
                yield max(desde, PRIMERO), min(fin, hasta)


def _peru() -> str:
    s, n, o, e = nasa.SUR, nasa.NORTE, nasa.OESTE, nasa.ESTE
    return json.dumps({"type": "Polygon", "coordinates": [[[o, s], [e, s], [e, n], [o, n], [o, s]]]})


def baja(pide: Pide, desde: date, hasta: date, espera: Callable[[float], None] = time.sleep, veces: int = 150) -> bytes:
    """El NetCDF de esos días para todo el Perú."""
    pedido, = json.loads(pide("submitDataRequest/", datatype=CONJUNTO, begintime=f"{desde:%m/%d/%Y}", endtime=f"{hasta:%m/%d/%Y}", intervaltype=0, operationtype=NETCDF,
                              dateType_Category="default", isZip_CurrentDataType="false", geometry=_peru()))
    for _ in range(veces):
        avance, = json.loads(pide("getDataRequestProgress/", id=pedido))
        if avance == -1:
            raise RuntimeError(f"SERVIR no pudo armar del {desde} al {hasta}")
        if avance == 100:
            with zipfile.ZipFile(io.BytesIO(pide("getFileForJobID/", id=pedido))) as z:
                return z.read(next(n for n in z.namelist() if n.endswith(".nc")))
        espera(4)
    raise TimeoutError(f"SERVIR no terminó de armar del {desde} al {hasta}")


def lee(crudo: bytes, lat: np.ndarray, lon: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Días y milímetros en la rejilla pedida."""
    import h5py

    with h5py.File(io.BytesIO(crudo)) as h:
        if (unidad := h["precipitation_amount"].attrs["units"]) not in (b"mm", "mm"):
            raise ValueError(f"viene en {unidad!r} y se esperaba mm")
        i, j = (_cerca(h[eje][:], pedido) for eje, pedido in (("latitude", lat), ("longitude", lon)))
        dias, x = h["time"][:].astype("datetime64[s]").astype("datetime64[D]"), h["precipitation_amount"][:][:, i][:, :, j]
    return dias, np.where(x < 0, np.nan, x).astype("float32")


def _cerca(hay: np.ndarray, pedido: np.ndarray) -> np.ndarray:
    donde = np.abs(hay[None, :] - pedido[:, None]).argmin(1)
    if (lejos := np.abs(hay[donde] - pedido).max()) > 0.02:
        raise ValueError(f"la rejilla cambió: la celda más cercana está a {lejos:.2f} grados")
    return donde


def seguidos(dias: np.ndarray, x: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Todos los días, del primero al último. El que no vino queda sin dato: nunca en cero."""
    if len(np.unique(dias)) != len(dias):
        raise ValueError("un día vino dos veces")
    todos = np.arange(dias.min(), dias.max() + np.timedelta64(1, "D"))
    sale = np.full((len(todos), *x.shape[1:]), np.nan, "float32")
    sale[(dias - todos[0]).astype(int)] = x
    return todos, sale


def rellena(dias: np.ndarray, x: np.ndarray, de_la_nasa: Callable[[str], np.ndarray]) -> list[str]:
    """Pone en ``x`` los días enteros que no vinieron. Dice cuáles."""
    faltan = np.flatnonzero(np.isnan(x).all((1, 2)))
    for k in faltan:
        x[k] = de_la_nasa(str(dias[k]))
    return [str(d) for d in dias[faltan]]


def misma_version(x: np.ndarray, de_la_nasa: np.ndarray) -> float:
    """Qué parte de las celdas dice lo mismo. Lanza ``ValueError`` si son menos de ``COINCIDEN``: lo bajado no es de la versión que se lee a diario."""
    parte = float((np.abs(x - de_la_nasa) <= IGUAL).mean())
    if parte < COINCIDEN:
        raise ValueError(f"solo el {100 * parte:.0f} % de las celdas coincide con lo que la NASA entrega hoy: no es la misma versión")
    return parte


def rejilla() -> tuple[np.ndarray, np.ndarray]:
    """Los centros de las celdas de la NASA sobre el Perú."""
    lat, lon = np.arange(-89.95, 90, 0.1), np.arange(-179.95, 180, 0.1)
    return lat[(lat >= nasa.SUR) & (lat <= nasa.NORTE)], lon[(lon >= nasa.OESTE) & (lon <= nasa.ESTE)]


def junta(carpeta: Path, pide: Pide, hasta: date) -> tuple[np.ndarray, np.ndarray]:
    guarda = carpeta / "rapida"
    guarda.mkdir(parents=True, exist_ok=True)
    partes = []
    for desde, fin in medios_anios(hasta):
        ruta = guarda / f"{desde:%Y%m%d}-{fin:%Y%m%d}.nc"
        if not ruta.exists():
            ruta.write_bytes(baja(pide, desde, fin))
            print(f"{ruta.name}: {ruta.stat().st_size / 1e6:.0f} MB", flush=True)
        partes.append(lee(ruta.read_bytes(), *rejilla()))
    return seguidos(*(np.concatenate(x) for x in zip(*partes)))


def _del_dia(dia: str) -> np.ndarray:
    return nasa.recorta(ZARR, CAMPO, dia, dia, unidad="mm/day").valores[0]


def main(argv: list[str]) -> int:
    if len(argv) != 1:
        print(__doc__, file=sys.stderr)
        return 2
    import httpx

    from enso.fetch import UA
    from enso.red_publica import only_public

    carpeta = Path(argv[0])
    with only_public(httpx.Client(timeout=180, headers={"User-Agent": UA}, follow_redirects=True)) as cliente:
        def pide(que: str, **opciones) -> bytes:
            r = cliente.get(SERVIR + que, params=opciones)
            r.raise_for_status()
            return r.content
        dias, x = junta(carpeta, pide, date.today() - 3 * DIA)
    parte, puestos = misma_version(x[-1], _del_dia(str(dias[-1]))), rellena(dias, x, _del_dia)
    lat, lon = rejilla()
    np.savez_compressed(carpeta / "imerg.npz", lat=lat, lon=lon, dias=dias, valores=x)
    print(f"imerg.npz: del {dias[0]} al {dias[-1]}. El último día coincide con la NASA en {100 * parte:.1f} % de las celdas. Tomados de la NASA: {', '.join(puestos) or 'ninguno'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
