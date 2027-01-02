"""Recorta el Perú de los archivos zarr públicos de NASA POWER en AWS (CC BY 4.0): IMERG (lluvia), MERRA-2 y GEOS-IT (temperatura).

Trampas de la fuente:

- La API de POWER cierra ``/api/`` en su robots.txt. Los mismos datos están en este depósito, sin esa duda.
- ``imerg/temporal`` termina con la versión definitiva, unos tres meses y medio atrás. Los días recientes están en ``imerg/spatial``.
- Los valores van con un filtro de escala además de la compresión: sin deshacerlo salen números que parecen lluvia y no lo son.
- Un trozo que falta es un hueco, nunca un cero.
"""

from __future__ import annotations

import itertools
import json
from concurrent.futures import ThreadPoolExecutor
from typing import Any, Callable, NamedTuple, Optional

import numpy as np

DEPOSITO = "https://nasa-power.s3.us-west-2.amazonaws.com/"
SUR, NORTE, OESTE, ESTE = -18.6, 0.3, -81.6, -68.4
HILOS = 12
Trae = Callable[[str], Optional[bytes]]
"""Ruta dentro del depósito → bytes, o ``None`` si no existe."""


class Recorte(NamedTuple):
    lat: np.ndarray
    lon: np.ndarray
    dias: np.ndarray
    valores: np.ndarray


def de_la_red(ruta: str) -> Optional[bytes]:
    import httpx

    from enso.fetch import UA, ssl_context
    from enso.red_publica import only_public

    with only_public(httpx.Client(timeout=60, headers={"User-Agent": UA}, verify=ssl_context())) as cliente:
        r = cliente.get(DEPOSITO + ruta)
    if r.status_code == 404:
        return None
    r.raise_for_status()
    return r.content


def _descifra(crudo: bytes, meta: dict[str, Any]) -> np.ndarray:
    from numcodecs import get_codec

    x = get_codec(meta["compressor"]).decode(crudo) if meta["compressor"] else crudo
    for filtro in reversed(meta.get("filters") or []):
        x = get_codec(filtro).decode(x)
    return np.frombuffer(x, np.dtype(meta["dtype"])).reshape(meta["chunks"])


def _corte(trozo: int, largo: int, pedido: slice) -> tuple[slice, slice]:
    """Qué parte del trozo se usa y dónde va en lo pedido."""
    desde, hasta = max(trozo * largo, pedido.start), min((trozo + 1) * largo, pedido.stop)
    return slice(desde - trozo * largo, hasta - trozo * largo), slice(desde - pedido.start, hasta - pedido.start)


def arreglo(trae: Trae, ruta: str, meta: dict[str, Any], pedido: tuple[slice, ...]) -> np.ndarray:
    if meta["order"] != "C":
        raise ValueError(f"{ruta}: orden {meta['order']}, solo se lee C")
    sale = np.full([p.stop - p.start for p in pedido], np.nan, "float64")

    def uno(trozo: tuple[int, ...]) -> None:
        crudo = trae(f"{ruta}/" + ".".join(map(str, trozo)))
        if crudo is not None:
            cortes = [_corte(k, largo, p) for k, largo, p in zip(trozo, meta["chunks"], pedido)]
            sale[tuple(c[1] for c in cortes)] = _descifra(crudo, meta)[tuple(c[0] for c in cortes)]

    trozos = itertools.product(*(range(p.start // c, (p.stop - 1) // c + 1) for p, c in zip(pedido, meta["chunks"])))
    with ThreadPoolExecutor(HILOS) as hilos:
        list(hilos.map(uno, trozos))
    return sale


def _tramo(x: np.ndarray, desde: Any, hasta: Any) -> slice:
    """Los índices, seguidos, que caen entre los dos límites."""
    dentro = np.flatnonzero((x >= desde) & (x <= hasta))
    if not len(dentro):
        raise ValueError(f"nada entre {desde} y {hasta}")
    return slice(int(dentro[0]), int(dentro[-1]) + 1)


def _metas(trae: Trae, zarr: str, variable: str, unidad: Optional[str]) -> dict[str, Any]:
    if (crudo := trae(f"{zarr}/.zmetadata")) is None:
        raise FileNotFoundError(f"no existe {zarr}")
    metas = json.loads(crudo)["metadata"]
    if unidad and (dice := metas[f"{variable}/.zattrs"].get("units")) != unidad:
        raise ValueError(f"viene en {dice} y se esperaba {unidad}")
    return metas


def recorta(zarr: str, variable: str, desde: str, hasta: str, trae: Trae = de_la_red, unidad: Optional[str] = None) -> Recorte:
    """Los días que el archivo anuncia y no trae se quitan: su índice llega más lejos que sus datos."""
    metas = _metas(trae, zarr, variable, unidad)

    def eje(nombre: str) -> np.ndarray:
        meta = metas[f"{nombre}/.zarray"]
        return arreglo(trae, f"{zarr}/{nombre}", meta, (slice(0, meta["shape"][0]),))

    lat, lon = eje("lat"), eje("lon")
    origen = np.datetime64(metas["time/.zattrs"]["units"].split("since ")[1][:10])
    dias = origen + eje("time").astype("timedelta64[D]")
    t, i, j = _tramo(dias, np.datetime64(desde), np.datetime64(hasta)), _tramo(lat, SUR, NORTE), _tramo(lon, OESTE, ESTE)
    valores = arreglo(trae, f"{zarr}/{variable}", metas[f"{variable}/.zarray"], (t, i, j))
    hay = np.isfinite(valores).any(axis=(1, 2))
    return Recorte(lat[i], lon[j], dias[t][hay], valores[hay])
