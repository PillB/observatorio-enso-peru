"""El precio y el ingreso semanal de cada alimento en Lima, con una sola definición para todos: pronósticos, efectos y pantalla.

**Precio** (``precio-mayor.<alimento>``): la media de los días con precio, de lunes a sábado. La serie de cada día ya junta las variedades por
las toneladas del año anterior: el promedio simple de las variedades no sirve, porque en la papa pone en el mismo plato la amarilla, 6 % de las toneladas, y la blanca, 67 %.

**Ingreso** (``ingreso.<alimento>``): las toneladas de la semana. Si todavía no informaron todos los días, se completa con lo que esos días suelen pesar en
la semana, que no es parejo: el lunes entra 38 % de la cebolla y 6 % de la papa.

Una semana que no alcanza el mínimo no lleva número (``nan``). Nunca un cero.
"""

from __future__ import annotations

from typing import Callable, NamedTuple, Optional

import numpy as np

DIAS, DOMINGO = 7, 6
#: Días con precio para que la semana valga.
DIAS_PRECIO = 3
#: Qué parte de una semana normal tienen que pesar los días informados. Con menos, completar sería adivinar.
PARTE_INGRESO = 0.30
#: Semanas completas, las últimas, con que se mide cuánto pesa cada día.
REPARTO = 52

#: De (semana, día) a semana, ``nan`` donde no hubo dato. El segundo cubo es la misma historia con todos sus días: hace falta cuando el primero viene
#: recortado a propósito (``pronostico_panel.Vista.como_hoy``).
Junta = Callable[[np.ndarray, Optional[np.ndarray]], np.ndarray]


def media(cubo: np.ndarray, entero: Optional[np.ndarray] = None, minimo: int = 1) -> np.ndarray:
    """La media de los días con dato, si son ``minimo`` o más."""
    cuenta = np.isfinite(cubo).sum(-1)
    return np.divide(np.nansum(cubo, -1), cuenta, out=np.full(cuenta.shape, np.nan), where=cuenta >= minimo)


def precio(cubo: np.ndarray, entero: Optional[np.ndarray] = None) -> np.ndarray:
    """La media de lunes a sábado. El domingo la fuente casi siempre repite el sábado."""
    return media(cubo[..., :DOMINGO], minimo=DIAS_PRECIO)


def _reparto(cubo: np.ndarray) -> np.ndarray:
    """(semana, día): qué parte de la semana puso cada día en las ``REPARTO`` semanas completas anteriores. Solo mira hacia atrás."""
    pesan = np.full(cubo.shape, np.nan)
    completas: list[np.ndarray] = []
    for n, dias in enumerate(cubo):
        if completas:
            suma = np.sum(completas[-REPARTO:], axis=0)
            pesan[n] = suma / suma.sum() if suma.sum() else np.nan
        if np.isfinite(dias).all():
            completas.append(dias)
    return pesan


def ingreso(cubo: np.ndarray, entero: Optional[np.ndarray] = None) -> np.ndarray:
    """La suma de la semana; si faltan días, entre lo que suelen pesar los informados."""
    hay = np.isfinite(cubo)
    parte = np.where(hay.all(-1), 1.0, np.where(hay, _reparto(cubo if entero is None else entero), 0.0).sum(-1))
    with np.errstate(invalid="ignore"):
        alcanza = parte >= PARTE_INGRESO
    return np.divide(np.nansum(cubo, -1), parte, out=np.full(len(cubo), np.nan), where=alcanza)


class Regla(NamedTuple):
    """Cómo se junta una semana, cómo se dice y cuál es su último día con dato (lunes es 0). Sin ese día no terminó. Cero: no se sabe qué días trae."""

    junta: Junta
    por: str
    cierra: int = 0


REGLAS = {"precio-mayor": Regla(precio, "media de lunes a sábado", cierra=5),
          "precio-consumidor": Regla(media, "media de las visitas de lunes, miércoles y viernes", cierra=4),
          "ingreso": Regla(ingreso, "toneladas de la semana", cierra=6), "origen": Regla(ingreso, "toneladas de la semana", cierra=6)}
# Lo de EMMSA, de 2012 a 2018, se junta igual que lo del SIEA. Con la regla común, las toneladas de una semana salían siete veces más chicas.
REGLAS |= {f"emmsa-{suya}": REGLAS[de] for suya, de in (("precio", "precio-mayor"), ("ingreso", "ingreso"))}
_COMUN = Regla(media, "media de los días con dato")


def regla_de(serie: str) -> Regla:
    """La del grupo: lo que va antes del primer punto. Lo que no está arriba se promedia."""
    return REGLAS.get(serie.split(".")[0], _COMUN)
