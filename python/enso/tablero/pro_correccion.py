"""La probabilidad de más de 20 mm, corregida con lo que midieron los pluviómetros.

El ECMWF habla del promedio de una celda de unos 28 km; quien lee, de un punto. Del 13 al 27 de diciembre de 2026, cuando el
modelo dijo 60 % o más de pasar de 20 mm, pasó 31 de cada 100 veces: acertaba menos que decir siempre la frecuencia media.

La curva es ``logit(q) = a + b·√p``, la misma para los 14 días. Sale de ``tools.ajusta_lluvia`` con los pluviómetros del SENAMHI
y se probó, sin tocarla, con 81 días de Colombia que nunca vio (``docs/tablero/prueba-lluvia.json``). Los umbrales de 50 y 100 mm
van como los da el modelo: ninguna corrección mejoró de forma demostrable, y bajarlos sin prueba callaría avisos.

**Freno.** En cada corrida se compara la curva con el modelo en los días que ella no vio. Si con 10 días o más ya no gana, se
deja de usar, se dice en el registro y en la ficha del modelo, y sale el número del modelo.
"""

from __future__ import annotations

import json
import math
from datetime import date
from functools import lru_cache
from pathlib import Path
from typing import Iterable, NamedTuple, Optional

from .pro_red import FuenteError

RUTA = Path(__file__).resolve().parent / "datos" / "pro_correccion.json"
#: El único umbral que se corrige, en mm.
UMBRAL = 20
#: Con menos días que la curva no vio, una racha de lluvias decidiría sola.
MINIMO_DIAS = 10


class Curva(NamedTuple):
    a: float
    b: float
    hasta: date  # último día medido con que se ajustó: lo de antes no sirve para comprobarla

    def corrige(self, p: float) -> float:
        return 1 / (1 + math.exp(-(self.a + self.b * math.sqrt(p))))


def lee(ruta: Path = RUTA) -> Curva:
    """La curva guardada. Una que no sube con la probabilidad o que pasa de lo que dice el modelo seguro es un archivo dañado."""
    d = json.loads(ruta.read_text(encoding="utf-8"))
    c = Curva(float(d["a"]), float(d["b"]), date.fromisoformat(d["ajuste"]["hasta"]))
    if d["umbral"] != UMBRAL or not (math.isfinite(c.a) and 0 < c.b < 20) or c.corrige(0) > 0.05:
        raise FuenteError(f"{ruta.name}: umbral {d['umbral']}, a={c.a}, b={c.b}; se esperaba el de {UMBRAL} mm, b entre 0 y 20, y menos de "
                          f"5 % cuando ningún pronóstico pasa. Rehágalo con «python -m tools.ajusta_lluvia»")
    return c


@lru_cache(maxsize=1)
def vigente() -> Curva:
    return lee()


def dicho(umbral: int, p: float, p50: float, curva: Optional[Curva]) -> float:
    """Lo que se publica. Pasar de 50 mm es también pasar de 20: el corregido nunca queda por debajo del de 50."""
    if curva is None or umbral != UMBRAL:
        return p
    return round(max(curva.corrige(p), p50), 2)


class Prueba(NamedTuple):
    dias: int
    corregido: float  # puntaje de Brier; menos es mejor
    modelo: float

    @property
    def frena(self) -> bool:
        return self.dias >= MINIMO_DIAS and self.corregido >= self.modelo

    def texto(self) -> str:
        cifras = f"puntaje {self.corregido:.4f} corregido y {self.modelo:.4f} sin corregir, en {self.dias} días"
        return cifras.replace(".", ",")


def prueba(ternas: Iterable[tuple[date, float, float, bool]]) -> Prueba:
    """``(día, corregido, modelo, pasó)``. Cada día pesa igual: 400 pluviómetros de una tormenta son un caso, no 400."""
    por_dia: dict[date, list[tuple[float, float]]] = {}
    for dia, q, p, paso in ternas:
        por_dia.setdefault(dia, []).append(((q - paso) ** 2, (p - paso) ** 2))
    n = len(por_dia)
    if not n:
        return Prueba(0, 0.0, 0.0)
    medias = [[sum(x[k] for x in l) / len(l) for k in (0, 1)] for l in por_dia.values()]
    return Prueba(n, sum(m[0] for m in medias) / n, sum(m[1] for m in medias) / n)
