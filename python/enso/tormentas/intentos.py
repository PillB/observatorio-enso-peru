"""Lo que no salió y se va a intentar otra vez: cuántas veces van, cuándo fue la última y por qué falló.

Las veces cuentan solo si están separadas: 56 intentos en una tarde no son una semana esperando a la NOAA.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Collection

from ..tablero.pro_red import FuenteError

CADA = timedelta(hours=3)
_ESCRITA = "%Y-%m-%dT%H:%M:%SZ"


class Basta(Exception):
    """Por ahora no se pide nada más, y no es una falla de lo que se estaba leyendo: nadie lo puede tomar por una imagen mala ni por un modelo
    que no llegó. ``anota`` dice si a ese día le cuenta como un intento."""

    def anota(self, intentos: "Intentos", cual: str, ahora: datetime) -> None:
        """Sigue en la vuelta siguiente, sin más."""


def motivo(e: Exception) -> str:
    """Lo que nadie previó dice además qué clase de falla fue."""
    return str(e) if isinstance(e, FuenteError) else f"{type(e).__name__}: {e}"


def _anotado(x: object) -> bool:
    try:
        datetime.strptime(x["ultimo"], _ESCRITA)
        return isinstance(x["van"], int) and isinstance(x["motivo"], str)
    except (TypeError, KeyError, ValueError):
        return False


class Intentos:
    def __init__(self, estado: object = None):
        self._son = {k: x for k, x in estado.items() if _anotado(x)} if isinstance(estado, dict) else {}

    def deja(self) -> dict:
        """Lo que se guarda en el estado."""
        return {k: {**x} for k, x in self._son.items()}

    def van(self, cual: str) -> int:
        return self._son[cual]["van"] if cual in self._son else 0

    def toca(self, cual: str, ahora: datetime) -> bool:
        """Con un último intento en el futuro el reloj estaba adelantado: se prueba."""
        if cual not in self._son:
            return True
        ultimo = datetime.strptime(self._son[cual]["ultimo"], _ESCRITA).replace(tzinfo=timezone.utc)
        return not timedelta(0) <= ahora - ultimo < CADA

    def fallo(self, cual: str, ahora: datetime, por: str) -> None:
        self._son[cual] = {"van": self.van(cual) + 1, "ultimo": f"{ahora:{_ESCRITA}}", "motivo": por}

    def espera(self, cual: str, ahora: datetime, por: str) -> None:
        """Se vuelve a mirar más tarde sin que cuente como un intento."""
        self._son[cual] = {"van": self.van(cual), "ultimo": f"{ahora:{_ESCRITA}}", "motivo": por}

    def salio(self, cual: str) -> None:
        self._son.pop(cual, None)

    def olvida(self, menos: Collection[str]) -> None:
        self._son = {k: x for k, x in self._son.items() if k in menos}
