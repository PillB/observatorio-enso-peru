"""Cuánto de lo que llega a Lima sale de los lugares de una regla que pueden perder algo, en los meses en que se cosecharía: en las últimas temporadas enteras, una por una.

Dice de dónde viene, no cuánto faltará: una parte que se pierde en la chacra puede llegar de otro lado. Una provincia que siembra abajo y arriba cuenta entera: el mercado no dice de qué altura es.
Y no nombra todas: de la región Arequipa casi todo sale a nombre de la provincia de Arequipa, y de Islay, nada. Esas van en ``sinNombrar``: un cero diría que de ahí no llega.
La que no pierde nada en ninguno de los casos tampoco entra en la suma, y va en ``sinPerder``: lo suyo llega igual.
``lima`` junta las dos cosas: lo que cada lugar perdería en su chacra, por lo que ese lugar mandó a Lima en esos meses. Es lo que esos lugares dejarían de mandar, no lo que faltaría en Lima: en 2026 mandaron
40 % menos y las demás regiones, 29 % más. Eso lo cuenta ``paso``, con las toneladas de la última temporada.
"""

from __future__ import annotations

import gzip
from collections import defaultdict
from datetime import date, timedelta
from itertools import count, takewhile
from pathlib import Path
from statistics import fmean
from typing import Callable, Collection, Iterable, Mapping, Optional, Sequence

from .cultivos_siembras import siguiente

ORIGEN = "siea-origen.csv.gz"
MES = "enero febrero marzo abril mayo junio julio agosto setiembre octubre noviembre diciembre".split()
TEMPORADAS = 4
#: Con menos temporadas que estas no hay «otros años».
OTRAS = 3
#: Hasta cuánto, en %, a Lima entró «lo de siempre», y desde cuánto menos se nombra un mes.
DE_SIEMPRE, SE_NOMBRA = 5, 10
PorMes = Mapping[str, Mapping[str, float]]
"""lugar → mes → toneladas. De dos números, un departamento; de cuatro, una provincia."""
PorDia = Mapping[str, Mapping[str, float]]
"""Lo mismo, por día."""
Meses = Sequence[tuple[float, float]]
"""Por mes, lo que mandaron esos lugares y lo que entró a Lima."""


def por_dia(carpeta: Path, alimento: str) -> PorDia:
    """El archivo trae ochocientas mil filas: se mira el principio de cada una antes de partirla."""
    suya, sale = f"origen.{alimento},", defaultdict(lambda: defaultdict(float))
    with gzip.open(carpeta / ORIGEN, "rt", encoding="utf-8") as f:
        for fila in f:
            if fila.startswith(suya):
                _, lugar, fecha, valor, *_ = fila.split(",")
                sale[lugar][fecha] += float(valor)
    return {lugar: dict(m) for lugar, m in sale.items()}


def por_mes(t: PorDia) -> PorMes:
    sale: dict[str, dict[str, float]] = {}
    for lugar, dias in t.items():
        suyo = sale[lugar] = defaultdict(float)
        for dia, v in dias.items():
            suyo[dia[:7]] += v
    return {lugar: dict(m) for lugar, m in sale.items()}


def lee(carpeta: Path, alimento: str) -> PorMes:
    return por_mes(por_dia(carpeta, alimento))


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


# --- Lo que pasó --------------------------------------------------------------------------------------------------------------

def _otras(temporada: Sequence[str], primer_dia: str, calurosos: Collection[int]) -> list[list[str]]:
    """Los mismos meses de cada año anterior con dato entero, sin los calurosos, del más viejo al último."""
    atras = ([siguiente(m, -12 * k) for m in temporada] for k in count(1))
    hay = takewhile(lambda t: f"{t[0]}-01" >= primer_dia, atras)
    return [t for t in hay if int(t[0][:4]) not in calurosos][::-1]


def _sumas(t: PorDia, lugares: Sequence[str], temporada: Sequence[str], dia: str) -> Meses:
    """Por mes: lo de esos lugares y lo de toda la región. Del último mes, hasta ese día, también en los otros años."""
    def suma(cuales: Iterable[str], mes: str) -> float:
        hasta = f"{mes}-{dia if mes == temporada[-1] else 31}"
        return sum(v for x in cuales for d, v in t.get(x, {}).items() if d[:7] == mes and d <= hasta)
    return [(suma(lugares, m), suma((x for x in t if len(x) == 2), m)) for m in temporada]


def _dice(v: int) -> str:
    return "lo mismo" if v == 0 else f"{abs(v)} % {'más' if v > 0 else 'menos'}"


def _nombrados(meses: Sequence[str], por_mes: Sequence[int]) -> str:
    bajos = [(MES[int(m[5:]) - 1], -v) for m, v in zip(meses, por_mes) if v <= -SE_NOMBRA]
    if not bajos:
        return ""
    cuales, cuanto = (" y ".join(map(str, x)) for x in zip(*bajos))
    return f", menos en {cuales}, cuando entró {cuanto} % menos"


def frase(alimento: str, x: Mapping) -> str:
    """La firmó quien valida, con las cifras de 2026."""
    primero, ultimo = x["meses"][0], x["meses"][-1]
    cuando = f"De {MES[int(primero[5:]) - 1]} a {MES[int(ultimo[5:]) - 1]} de {ultimo[:4]}" if primero != ultimo else f"En {MES[int(ultimo[5:]) - 1]} de {ultimo[:4]}"
    entro = f"lo de siempre{_nombrados(x['meses'], x['porMes'])}" if abs(x["todo"]) <= DE_SIEMPRE else _dice(x["todo"])
    return f"{cuando} esos valles mandaron {_dice(x['estos'])} {alimento} que en otros años, y las demás regiones, {_dice(x['demas'])}: a Lima entró {entro}."


def _cuentas(este: Meses, otros: Sequence[Meses]) -> dict:
    """En %, contra el promedio de los otros años."""
    def contra(de: Callable[[Meses], float]) -> int:
        return round(100 * (de(este) / fmean(map(de, otros)) - 1))

    def suyo(x: Meses) -> float:
        return sum(a for a, _ in x)

    def todo(x: Meses) -> float:
        return sum(b for _, b in x)
    return {"estos": contra(suyo), "demas": contra(lambda x: todo(x) - suyo(x)), "todo": contra(todo), "porMes": [contra(lambda x, i=i: x[i][1]) for i in range(len(este))]}


def paso(t: PorDia, alimento: str, lugares: Sequence[str], temporada: Sequence[str], calurosos: Collection[int]) -> Optional[dict]:
    """La última temporada que terminó, contra los mismos días de los otros años: cuánto más o menos mandaron esos lugares y los demás, y cuánto entró a Lima."""
    dias = set().union(*t.values())
    hasta, otras = max(d for d in dias if d[:7] <= temporada[-1]), _otras(temporada, min(dias), calurosos)
    if len(otras) < OTRAS:
        return None
    este, *demas = (_sumas(t, lugares, x, hasta[8:]) for x in (temporada, *otras))
    sale = {"meses": list(temporada), "hasta": hasta, "contra": [int(x[0][:4]) for x in otras], **_cuentas(este, demas)}
    return {**sale, "frase": frase(alimento, sale)}
