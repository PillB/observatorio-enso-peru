"""Cuánto de lo que llega a Lima sale de los lugares de una regla que pueden perder algo, en los meses en que se cosecharía: en las últimas temporadas enteras, una por una.

Dice de dónde viene, no cuánto faltará: una parte que se pierde en la chacra puede llegar de otro lado. Una provincia que siembra abajo y arriba cuenta entera: el mercado no dice de qué altura es.
Y no nombra todas: de la región Arequipa casi todo sale a nombre de la provincia de Arequipa, y de Islay, nada. Esas van en ``sinNombrar``: un cero diría que de ahí no llega.
La que no pierde nada en ninguno de los casos tampoco entra en la suma, y va en ``sinPerder``: lo suyo llega igual.
``lima`` junta las dos cosas: lo que cada lugar perdería en su chacra, por lo que ese lugar mandó a Lima en esos meses. Es cuánto de lo que entra dejaría de salir de ahí, si nada lo reemplaza.
"""

from __future__ import annotations

import gzip
from collections import defaultdict
from datetime import date, timedelta
from pathlib import Path
from typing import Iterable, Mapping, Optional, Sequence

from .cultivos_siembras import siguiente

ORIGEN = "siea-origen.csv.gz"
TEMPORADAS = 4
PorMes = Mapping[str, Mapping[str, float]]
"""lugar → mes → toneladas. De dos números, un departamento; de cuatro, una provincia."""


def lee(carpeta: Path, alimento: str) -> PorMes:
    """El archivo trae ochocientas mil filas: se mira el principio de cada una antes de partirla."""
    suya, sale = f"origen.{alimento},", defaultdict(lambda: defaultdict(float))
    with gzip.open(carpeta / ORIGEN, "rt", encoding="utf-8") as f:
        for fila in f:
            if fila.startswith(suya):
                _, lugar, fecha, valor, *_ = fila.split(",")
                sale[lugar][fecha[:7]] += float(valor)
    return {lugar: dict(m) for lugar, m in sale.items()}


def temporadas(cosechas: Iterable[str], corte: date) -> list[list[str]]:
    """``corte``: el último día con dato. Los mismos meses de las cosechas que vienen, en las últimas temporadas que ya terminaron, de la más vieja a la última."""
    meses, este = sorted(set(cosechas)), f"{corte + timedelta(days=1):%Y-%m}"
    if not meses:
        return []
    ultima = next(n for n in (1, 2) if siguiente(meses[-1], -12 * n) < este)
    return [[siguiente(m, -12 * (ultima + k)) for m in meses] for k in reversed(range(TEMPORADAS))]


def _parte(t: PorMes, lugares: Sequence[str], meses: Sequence[str]) -> float:
    def pesa(cuales: Iterable[str]) -> float:
        return sum(t.get(x, {}).get(m, 0.0) for x in cuales for m in meses)
    return round(100 * pesa(lugares) / pesa(x for x in t if len(x) == 2), 1)


def _pueden_perder(cosechas: Iterable[Mapping]) -> set[str]:
    return {c["lugar"] for c in cosechas if any(caso["mas"] for caso in c["da"])}


def _reparte(t: PorMes, lugares: Iterable[str], pierden: set[str]) -> tuple[list[str], ...]:
    """Los que suman, los que no pierden nada y los que el mercado no nombra."""
    salen: tuple[list[str], ...] = [], [], []
    for x in lugares:
        salen[(x not in pierden) if any(t.get(x, {}).values()) else 2].append(x)
    return salen


def _lugar(t: PorMes, lugar: str, nombre: str, cuales: Iterable[Sequence[str]]) -> dict:
    return {"lugar": lugar, "nombre": nombre, "pct": [_parte(t, [lugar], m) for m in cuales]}


def _faltaria(t: PorMes, cosechas: Sequence[Mapping], caso: int, temporada: Sequence[str]) -> tuple[float, float]:
    """De cada 100 kg que entraron a Lima en esa temporada: lo menos y lo más que habría faltado, con la pérdida de ese caso en cada lugar y mes."""
    mes = {m[5:]: m for m in temporada}
    todo = sum(t[x].get(m, 0.0) for x in t if len(x) == 2 for m in temporada)
    menos, mas = (sum(t.get(c["lugar"], {}).get(mes[c["cosecha"][5:]], 0.0) * -c["da"][caso][k] for c in cosechas) / todo for k in ("menos", "mas"))
    return menos, mas


def _en_lima(t: PorMes, cosechas: Sequence[Mapping], suman: Sequence[str], cuales: Sequence[Sequence[str]]) -> dict:
    """Por caso, entre cuántos kg y cuántos, de la temporada en que habría faltado menos a la que más. ``None``: en ese caso ninguno de esos lugares pierde."""
    def entre(caso: int) -> Optional[list[int]]:
        if not any(c["da"][caso]["mas"] for c in cosechas if c["lugar"] in suman):
            return None
        faltan = [_faltaria(t, cosechas, caso, m) for m in cuales]
        return [round(min(a for a, _ in faltan)), round(max(b for _, b in faltan))]
    return {"meses": sorted({c["cosecha"] for c in cosechas}), "da": [entre(k) for k in range(len(cosechas[0]["da"]))]}


def _con_todos(t: PorMes, cuales: Iterable[Sequence[str]]) -> bool:
    return set().union(*cuales) <= set().union(*(por_mes for lugar, por_mes in t.items() if len(lugar) == 2))


def arma(t: PorMes, cosechas: Sequence[Mapping], corte: date) -> Optional[dict]:
    """``None`` si no viene ninguna cosecha que pueda perder algo, o si el mercado no tiene todas esas temporadas."""
    cuales, pierden = temporadas((c["cosecha"] for c in cosechas), corte), _pueden_perder(cosechas)
    if not (pierden and _con_todos(t, cuales)):
        return None
    nombres = {c["lugar"]: c["nombre"] for c in cosechas}
    suman, quietos, callados = _reparte(t, nombres, pierden)
    return {"temporadas": cuales, "pct": [_parte(t, suman, m) for m in cuales], "lugares": [_lugar(t, x, nombres[x], cuales) for x in suman],
            "sinPerder": [*map(nombres.get, quietos)], "sinNombrar": [*map(nombres.get, callados)], "lima": _en_lima(t, cosechas, suman, cuales)}
