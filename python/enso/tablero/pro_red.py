"""Pedir a las fuentes de la prospectiva: reintenta lo pasajero, no insiste ante una negativa y dice qué falló."""

from __future__ import annotations

import time
from typing import Callable, Optional

import httpx

from ..fetch import UA

INTENTOS = 3


class FuenteError(RuntimeError):
    """No se pudo leer una fuente: dice cuál, qué se esperaba y qué llegó. `estado`: el código HTTP, si contestó. `pausa`: los segundos que
    pidió esperar, si los dijo."""

    def __init__(self, texto: str, estado: Optional[int] = None, pausa: Optional[int] = None) -> None:
        super().__init__(texto)
        self.estado, self.pausa = estado, pausa


def _pausa(r: httpx.Response) -> Optional[int]:
    """``Retry-After`` en segundos. Con una fecha, o sin él, no se sabe."""
    dicho = r.headers.get("Retry-After", "")
    return int(dicho) if dicho.isdecimal() else None


def _se_deja(estado: int, pausa: Optional[int], obedece: bool, tocaba: float) -> bool:
    """Una negativa no se insiste. A quien pide esperar más de lo que tocaba, si se le obedece, tampoco."""
    return estado in (401, 403, 404) or (obedece and (pausa or 0) > tocaba)


def _opciones(rango: Optional[tuple[int, int]], tope: Optional[float]) -> dict:
    """Lo que se le agrega al GET. Sin ``tope``, el del cliente: decir ``None`` sería esperar sin fin."""
    cabeceras = {"Range": f"bytes={rango[0]}-{rango[0] + rango[1] - 1}"} if rango else {}
    return {"headers": cabeceras} | ({"timeout": tope} if tope else {})


def pide(cliente: httpx.Client, direccion: str, rango: Optional[tuple[int, int]] = None,
          espera: Callable[[float], None] = time.sleep, obedece: bool = False, tope: Optional[float] = None) -> bytes:
    """GET con reintentos ante fallas pasajeras. Un rango exige 206 y el largo exacto: 200 sería el archivo entero. ``obedece``: si el servidor
    pide una pausa más larga que la que tocaba, no insiste antes y la deja dicha en la falla. ``tope``: los segundos sin que llegue nada con que se corta un pedido, si no son los del cliente."""
    opciones = _opciones(rango, tope)
    fallo, estado, pausa = "", None, None
    for intento in range(INTENTOS):
        if intento:
            espera(2.0 ** intento)
        try:
            r = cliente.get(direccion, **opciones)
        except httpx.TransportError as e:
            fallo, estado, pausa = repr(e), None, None
            continue
        if r.status_code == (206 if rango else 200) and (rango is None or len(r.content) == rango[1]):
            return r.content
        fallo, estado, pausa = f"HTTP {r.status_code}, {len(r.content)} bytes", r.status_code, _pausa(r)
        if _se_deja(estado, pausa, obedece, 2.0 ** (intento + 1)):
            break
    raise FuenteError(f"{direccion} {opciones['headers'].get('Range', '')}: {fallo}", estado, pausa)


def cliente_http() -> httpx.Client:
    return httpx.Client(timeout=60, headers={"User-Agent": UA}, follow_redirects=False)
