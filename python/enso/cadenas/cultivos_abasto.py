"""Cuánto de lo que llega a Lima sale de los lugares de una regla que pueden perder algo, en los meses en que se cosecharía: en las últimas temporadas enteras, una por una.

Dice de dónde viene, no cuánto faltará: una parte que se pierde en la chacra puede llegar de otro lado. Una provincia que siembra abajo y arriba cuenta entera: el mercado no dice de qué altura es.
Y no nombra todas: de la región Arequipa casi todo sale a nombre de la provincia de Arequipa, y de Islay, nada. Esas van en ``sinNombrar``: un cero diría que de ahí no llega.
La que no pierde nada en ninguno de los casos tampoco entra en la suma, y va en ``sinPerder``: lo suyo llega igual.
``lima`` junta las dos cosas: lo que cada lugar perdería en su chacra, por lo que ese lugar mandó a Lima en esos meses. Es lo que esos lugares dejarían de mandar, no lo que faltaría en Lima: en 2026 mandaron
40 % menos y las demás regiones, 14 % más. Eso lo cuenta ``paso``, con las toneladas de la última temporada.
"""

from __future__ import annotations

import gzip
from collections import defaultdict
from datetime import date, timedelta
from pathlib import Path
from typing import Iterable, Mapping, NamedTuple, Optional, Sequence

from . import origenes
from .cultivos_siembras import siguiente

ORIGEN = "siea-origen.csv.gz"
MES = "enero febrero marzo abril mayo junio julio agosto setiembre octubre noviembre diciembre".split()
TEMPORADAS = 4
#: Hasta cuánto, en %, a Lima entró «lo usual», y desde cuánto menos se nombra un mes.
DE_SIEMPRE, SE_NOMBRA = 5, 10
#: Si el calor quitó lo más que dice la regla, qué parte de lo que quedaba falta todavía para decir que no alcanza. Sin noches calurosas, el azar llega a eso en una temporada de cada cien (lo midió quien valida).
SIN_EXPLICAR = 0.40
PorMes = Mapping[str, Mapping[str, float]]
"""lugar → mes → toneladas. De dos números, un departamento; de cuatro, una provincia."""
PorDia = Mapping[str, Mapping[str, float]]
"""Lo mismo, por día."""
Par = tuple[float, float]
"""Cuántas toneladas hubo y cuántas son lo usual; en la regla, lo menos y lo más que quita."""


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

class Llega(NamedTuple):
    """Lo que entra a Lima cada semana y cuánto creció, de donde la pantalla saca «lo usual». Con otra vara, diciembre de 2026 salía 11 % menos aquí y 18 % menos en «De dónde llega»."""

    total: Mapping[date, Optional[float]]
    crece: Mapping[date, float]

    def validas(self) -> set[date]:
        return {s for s, v in self.total.items() if v is not None}

    def contra(self, serie: Mapping[date, Optional[float]], semanas: Sequence[date]) -> Par:
        """Lo de esas semanas y lo usual en ellas. ``ValueError``: alguna no tiene con qué compararse."""
        usuales = [origenes.usual(serie, s, self.validas(), self.crece.get(s, 1.0)) for s in semanas]
        if None in usuales:
            raise ValueError("menos de tres años para comparar")
        return sum(serie.get(s, 0.0) for s in semanas), sum(usuales)


def _domingo(lunes: date) -> date:
    return lunes + timedelta(days=6)


def _por_semana(dias: Mapping[str, float]) -> dict[date, float]:
    sale: dict[date, float] = defaultdict(float)
    for dia, v in dias.items():
        d = date.fromisoformat(dia)
        sale[d - timedelta(days=d.weekday())] += v
    return dict(sale)


def _nombre(mes: str) -> str:
    return MES[int(mes[5:]) - 1]


def _dice(v: int) -> str:
    return f"{abs(v)} % {'más' if v > 0 else 'menos'}" if v else "lo usual"


def _el_peor(por_mes: Sequence[int]) -> Optional[int]:
    """Cuál de sus meses se nombra: el que más bajó, si bajó bastante y no es el único."""
    i = min(range(len(por_mes)), key=por_mes.__getitem__)
    return i if len(por_mes) > 1 and por_mes[i] <= -SE_NOMBRA else None


def frase(alimento: str, x: Mapping) -> str:
    primero, ultimo, peor = x["meses"][0], x["meses"][-1], _el_peor(x["porMes"])
    cuando = f"{f'De {_nombre(primero)} a' if primero != ultimo else 'En'} {_nombre(ultimo)} de {ultimo[:4]}"
    mandaron = f"{_dice(x['estos'])} {alimento} que lo usual" if x["estos"] else f"lo usual de {alimento}"
    entro = "lo usual" if abs(x["todo"]) <= DE_SIEMPRE else _dice(x["todo"])
    cola = "" if peor is None else f" El peor mes fue {_nombre(x['meses'][peor])}, con {_dice(x['porMes'][peor])}."
    return f"{cuando} esos valles mandaron {mandaron}, y las demás regiones, {_dice(x['demas'])}: a Lima entró {entro}.{cola}"


class _Mes(NamedTuple):
    """Lo que entró a Lima y lo que mandó cada uno de esos lugares, los dos con lo usual al lado."""

    mes: str
    hasta: date
    todo: Par
    suyo: Mapping[str, Par]


def _meses(t: PorDia, lugares: Iterable[str], temporada: Sequence[str], llega: Llega) -> list[_Mes]:
    """Un mes son las semanas con dato cuyo domingo cae en él. ``ValueError``: a uno le faltan todas, o no hay con qué compararlo."""
    series = {x: _por_semana(t.get(x, {})) for x in lugares}
    sale = []
    for m in temporada:
        suyas = [s for s in sorted(llega.validas()) if f"{_domingo(s):%Y-%m}" == m]
        sale.append(_Mes(m, _domingo(max(suyas)), llega.contra(llega.total, suyas), {x: llega.contra(serie, suyas) for x, serie in series.items()}))
    return sale


def _suma(pares: Iterable[Par]) -> Par:
    hay, usual = map(sum, zip(*pares))
    return hay, usual


def _cambio(x: Par) -> int:
    return round(100 * (x[0] / x[1] - 1))


def _calor(x: _Mes, pierde: Mapping[tuple[str, str], Par]) -> Optional[dict]:
    """Lo que mandaron ese mes al lado de lo que la regla quita con las noches que hubo, cada lugar por lo que suele mandar. Solo si, quitando lo más que da la regla, todavía falta bastante."""
    hay, usual = _suma(x.suyo.values())
    mandaron = _cambio((hay, usual))
    menos, mas = (round(-sum(u * pierde.get((lugar, x.mes), (0.0, 0.0))[k] for lugar, (_, u) in x.suyo.items()) / usual) for k in (0, 1))
    if not mas or hay / usual > (1 - SIN_EXPLICAR) * (1 - mas / 100):
        return None
    return {"mes": x.mes, "mandaron": mandaron, "quita": [menos, mas],
            "frase": f"Que cada hectárea rinda menos por el calor de las noches no alcanza para explicar {_nombre(x.mes)}: quita de {menos} a {mas} %, y esos valles mandaron {-mandaron} % menos."}


def paso(t: PorDia, alimento: str, lugares: Sequence[str], temporada: Sequence[str], llega: Llega, pierde: Mapping[tuple[str, str], Par]) -> Optional[dict]:
    """La última temporada que terminó, contra lo usual de la pantalla: cuánto mandaron esos lugares y los demás, y cuánto entró a Lima. ``pierde``: (lugar, mes de cosecha) → lo menos y lo más que la
    regla quita, en %, con las noches que hubo; de ahí sale ``calor``, si el peor mes bajó más que eso. ``None`` si a un mes le falta dato o con qué compararse."""
    try:
        meses = _meses(t, lugares, temporada, llega)
    except ValueError:
        return None
    todo, suyo = _suma(x.todo for x in meses), _suma(par for x in meses for par in x.suyo.values())
    sale = {"meses": list(temporada), "hasta": meses[-1].hasta.isoformat(), "estos": _cambio(suyo), "demas": _cambio((todo[0] - suyo[0], todo[1] - suyo[1])), "todo": _cambio(todo),
            "porMes": [_cambio(x.todo) for x in meses]}
    peor = _el_peor(sale["porMes"])
    calor = None if peor is None else _calor(meses[peor], pierde)
    return {**sale, "frase": frase(alimento, sale), **({"calor": calor} if calor else {})}
