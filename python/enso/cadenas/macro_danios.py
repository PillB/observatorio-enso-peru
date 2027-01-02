"""Cuánto costó lo que rompió cada El Niño, contra el PBI de su año y en soles de hoy. Aritmética: no dice que todo lo causó El Niño. Sin datos ni archivos."""

from __future__ import annotations

from typing import Mapping, NamedTuple


class Anio(NamedTuple):
    """PBI en millones de soles de ese año y de 2007, y soles por dólar."""

    nominal: float
    real: float
    cambio: float

    @property
    def precios(self) -> float:
        """Cuánto valen los precios de ese año contra los de 2007: el deflactor del PBI."""
        return self.nominal / self.real


class Pesa(NamedTuple):
    soles: float
    del_pbi: float
    de_hoy: float


def en_soles(monto: float, moneda: str, a: Anio) -> float:
    """``moneda``: ``S/``, ``US$`` al cambio de ese año, o ``US$ a 2.80`` si la fuente dice con cuál pasó sus soles a dólares."""
    if moneda == "S/":
        return monto
    if moneda == "US$":
        return monto * a.cambio
    if moneda.startswith("US$ a "):
        return monto * float(moneda.removeprefix("US$ a "))
    raise ValueError(f"no conozco la moneda «{moneda}»")


def pesa(monto: float, moneda: str, anio: int, anios: Mapping[int, Anio], hoy: int) -> Pesa:
    s = en_soles(monto, moneda, anios[anio])
    return Pesa(s, 100 * s / anios[anio].nominal, s * anios[hoy].precios / anios[anio].precios)
