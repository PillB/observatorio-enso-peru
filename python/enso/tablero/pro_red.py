"""Pedir a las fuentes de la prospectiva: reintenta lo pasajero, no insiste ante una negativa y dice qué falló."""

from __future__ import annotations

import time
from typing import Callable, Optional

import httpx

from ..fetch import UA

INTENTOS = 3


class FuenteError(RuntimeError):
    """No se pudo leer una fuente: dice cuál, qué se esperaba y qué llegó. `estado`: el código HTTP, si contestó."""

    def __init__(self, texto: str, estado: Optional[int] = None) -> None:
        super().__init__(texto)
        self.estado = estado


def pide(cliente: httpx.Client, direccion: str, rango: Optional[tuple[int, int]] = None,
          espera: Callable[[float], None] = time.sleep) -> bytes:
    """GET con reintentos ante fallas pasajeras. Un rango exige 206 y el largo exacto: 200 sería el archivo entero."""
    cabeceras = {"Range": f"bytes={rango[0]}-{rango[0] + rango[1] - 1}"} if rango else {}
    fallo, estado = "", None
    for intento in range(INTENTOS):
        if intento:
            espera(2.0 ** intento)
        try:
            r = cliente.get(direccion, headers=cabeceras)
        except httpx.TransportError as e:
            fallo, estado = repr(e), None
            continue
        if r.status_code == (206 if rango else 200) and (rango is None or len(r.content) == rango[1]):
            return r.content
        fallo, estado = f"HTTP {r.status_code}, {len(r.content)} bytes", r.status_code
        if estado in (401, 403, 404):
            break  # una negativa no se insiste
    raise FuenteError(f"{direccion} {cabeceras.get('Range', '')}: {fallo}", estado)


def cliente_http() -> httpx.Client:
    return httpx.Client(timeout=60, headers={"User-Agent": UA}, follow_redirects=False)
