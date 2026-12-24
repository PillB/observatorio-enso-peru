"""¿Acertó el pronóstico de lluvia? Compara lo que dijo cada corrida guardada con lo que midió cada pluviómetro.

La probabilidad del ECMWF es la de una celda de unos 28 km y un pluviómetro mide un punto: una tormenta puede mojar la celda
y no la estación. Por eso el puntaje mide a la vez el error del modelo y esa diferencia de tamaño, y se dice junto a él.

El puntaje de Brier es el promedio de (probabilidad − lo que pasó)²: 0 es perfecto. Solo dice algo comparado con el de
la climatología, que aquí es haber dicho siempre la frecuencia con que ocurrió en esos mismos casos. Esa referencia conoce
el resultado, así que es más difícil de ganar que una climatología de años anteriores: no favorece al modelo.
"""

from __future__ import annotations

from collections import defaultdict
from datetime import date
from typing import Iterable, NamedTuple, Optional

from .pro_ecmwf import LIMA, Corrida
from .pro_lluvia import MOSTRADOS, celda, tramo

#: Con menos casos, una frecuencia observada no distingue un 20 % de un 40 % (error típico de 9 puntos con 30).
MINIMO = 30
TRAMOS = ("1-3", "4-7", "8-14")
MAXIMO = 14


class Medida(NamedTuple):
    estacion: str
    lat: float
    lon: float
    dia: date
    mm: Optional[float]


class Caso(NamedTuple):
    evento: str
    tramo: str
    dia: date
    p: float
    paso: bool


def casos(corridas: Iterable[Corrida], medidas: Iterable[Medida]) -> list[Caso]:
    """Un caso por corrida, umbral, estación y día. Sin medición no hay caso: un hueco no quiere decir que no llovió."""
    por_dia = defaultdict(list)
    for m in medidas:
        if m.mm is not None:
            por_dia[m.dia].append((*celda(m.lat, m.lon), m.mm))
    return [Caso(f"lluvia24h>{u}mm", tramo(h), dia, c.valor(dia, u, f, k), mm > u)
            for c in corridas for dia, h in _dias(c) for f, k, mm in por_dia.get(dia, ()) for u in MOSTRADOS]


def _dias(c: Corrida) -> list[tuple[date, int]]:
    """Los días que la corrida pronosticó y a cuántos días estaban: el de la propia corrida ya había empezado."""
    salida = c.corrida.astimezone(LIMA).date()
    return [(d, (d - salida).days) for d in c.dias if 1 <= (d - salida).days <= MAXIMO]


def brier(pares: list[tuple[float, bool]]) -> Optional[float]:
    return sum((p - o) ** 2 for p, o in pares) / len(pares) if pares else None


def climatologia(pares: list[tuple[float, bool]]) -> Optional[float]:
    """El puntaje de decir siempre la frecuencia con que ocurrió."""
    if not pares:
        return None
    frecuencia = sum(o for _, o in pares) / len(pares)
    return frecuencia * (1 - frecuencia)


def resumen(todos: list[Caso]) -> list[dict]:
    """La sección ``verificacion`` del contrato: una fila por evento y tramo. Con menos de 30 casos no da puntaje."""
    grupos = defaultdict(list)
    for c in todos:
        grupos[c.evento, c.tramo].append(c)
    return [_fila(evento, t, grupos[evento, t]) for evento, t in sorted(grupos, key=lambda x: (x[0], TRAMOS.index(x[1])))]


def _fila(evento: str, t: str, suyos: list[Caso]) -> dict:
    pares, dias = [(c.p, c.paso) for c in suyos], [c.dia for c in suyos]
    alcanza = len(pares) >= MINIMO
    return {"evento": evento, "tramo": t, "casos": len(pares), "brier": round(brier(pares), 4) if alcanza else None,
            "brierClimatologia": round(climatologia(pares), 4) if alcanza else None,
            "desde": min(dias).isoformat(), "hasta": max(dias).isoformat()}


def confiabilidad(pares: list[tuple[float, bool]], ancho: float = 0.1) -> list[dict]:
    """Por cada banda de probabilidad: qué se dijo en promedio y cuántas veces pasó. Una banda con menos de 30 casos
    no dice su frecuencia: queda en ``None``, sin comprobar."""
    bandas = defaultdict(list)
    ultima = round(1 / ancho) - 1
    for p, o in pares:
        bandas[min(int(p / ancho + 1e-9), ultima)].append((p, o))
    return [{"desde": round(b * ancho, 2), "casos": len(l), "dicho": sum(p for p, _ in l) / len(l),
             "ocurrio": sum(o for _, o in l) / len(l) if len(l) >= MINIMO else None} for b, l in sorted(bandas.items())]
