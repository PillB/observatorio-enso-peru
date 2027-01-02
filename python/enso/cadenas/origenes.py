"""De dónde sale lo que llega a Lima: cada semana, cuánto mandó cada departamento y cada provincia, y cuánto suele mandar en esa época.

No dice por qué. Es una cuenta: los departamentos suman lo que llegó, así que se ve quién dejó de mandar y quién lo reemplazó. ``lugar`` es desde
donde se despachó la carga: casi siempre donde se cosechó, pero no siempre.

El SIEA a veces conoce el departamento y no la provincia (hasta 11 % de las toneladas de una semana). Por eso van los dos niveles, que no se suman
entre sí. Lo que no trae ni departamento va aparte, en ``sinLugar``.
"""

from __future__ import annotations

import csv
import gzip
import json
from collections import defaultdict
from datetime import date, timedelta
from pathlib import Path
from statistics import fmean, quantiles
from typing import Callable, Iterable, NamedTuple, Optional

NOMBRES = Path(__file__).resolve().parents[1] / "data" / "ubigeo.json"
ARCHIVO, SEMANA, SEMANAS, ANIOS = "siea-origen.csv.gz", timedelta(days=7), 26, 5
#: Una provincia sale con su nombre si puso esta parte de las toneladas, en lo que se muestra o en lo usual. Las demás quedan dentro de su departamento.
PARTE = 0.02
#: Los departamentos nunca suman más que el total (salvo redondeo), y lo que llega sin departamento no pasa de esta parte.
REDONDEO, SIN_LUGAR = 0.01, 0.10
#: Cuántas semanas se juntan en la pantalla, y con cuántos casos se puede decir entre qué y qué suele moverse un alimento.
VENTANAS, CASOS = (4, 1), 104
#: Lo corriente se mide hasta el domingo 28 de junio de 2026. Con los meses de la emergencia adentro, la vara se estira y lo raro deja de verse.
CALMA = date(2026, 6, 29)
FIESTAS = {"12-25": "Navidad", "01-01": "Año Nuevo"}
PorSemana = dict[date, float]


class NoCuadra(ValueError):
    """Los departamentos y el total de la semana, que vienen de dos tablas de la fuente, no dicen lo mismo: alguna cambió."""


def lee(carpeta: Path, alimentos: Iterable[str]) -> dict[str, dict[str, PorSemana]]:
    """alimento → lugar → lunes → toneladas. Un lugar sin fila esa semana no mandó nada: si el mercado no reportó, lo dice el total."""
    pide = {f"origen.{a}": a for a in alimentos}
    salen: dict[str, dict[str, PorSemana]] = {a: defaultdict(lambda: defaultdict(float)) for a in pide.values()}
    lunes: dict[str, date] = {}
    with gzip.open(carpeta / ARCHIVO, "rt", encoding="utf-8", newline="") as f:
        for fila in csv.DictReader(f):
            if (alimento := pide.get(fila["serie"])) and (dia := fila["fecha"]):
                if dia not in lunes:
                    d = date.fromisoformat(dia)
                    lunes[dia] = d - timedelta(days=d.weekday())
                salen[alimento][fila["lugar"]][lunes[dia]] += float(fila["valor"])
    if faltan := sorted(a for a, lugares in salen.items() if not lugares):
        raise ValueError(f"{ARCHIVO} no trae el origen de {', '.join(faltan)}")
    return salen


def vecinas(semana: date) -> list[date]:
    """La misma época, dos semanas a cada lado, en los cinco años anteriores. 364 días atrás es el mismo día de la semana."""
    return [semana - timedelta(days=364 * n) + SEMANA * k for n in range(1, ANIOS + 1) for k in range(-2, 3)]


def fiesta(semana: date) -> str:
    """Navidad o Año Nuevo, si la semana trae uno."""
    dias = (f"{semana + timedelta(days=n):%m-%d}" for n in range(7))
    return next((FIESTAS[d] for d in dias if d in FIESTAS), "")


def iguales(semana: date) -> list[date]:
    """La misma época para las toneladas: la semana de Navidad se compara con semanas de Navidad; la de Año Nuevo, con las suyas; las demás, sin ninguna de las dos. En
    fin de año llega menos siempre: mezcladas, la Navidad de 2026 parecía 3 a 5 puntos peor y las semanas de al lado, 3 mejores. De los otros feriados no se ve."""
    return [s for s in vecinas(semana) if fiesta(s) == fiesta(semana)]


def usual(por_semana: PorSemana, semana: date, validas: set[date], crece: float = 1.0, epoca: Callable[[date], list[date]] = iguales) -> Optional[float]:
    """El promedio, y no la mediana: así lo usual de los lugares suma lo usual del total. Con menos de tres años no se dice. ``crece``:
    ``crecimiento.py``, el mismo para el total y para cada lugar. ``epoca``: ``iguales`` para decir cuánto suele llegar; ``vecinas`` para repartirlo por provincia."""
    hay = [s for s in epoca(semana) if s in validas]
    if len({(semana - s).days // 350 for s in hay}) < 3:
        return None
    return crece * fmean(por_semana.get(s, 0.0) for s in hay)


def _usuales(total: dict[date, Optional[float]], antes_de: date, crece: PorSemana) -> dict[date, float]:
    """Lo usual de cada semana con dato, si se puede decir al tamaño de entonces."""
    validas = {s for s, v in total.items() if v is not None}
    salen = {s: usual(total, s, validas, crece[s]) for s in validas if s < antes_de and s in crece}
    return {s: u for s, u in salen.items() if u}


def _cambios(total: dict[date, Optional[float]], usuales: dict[date, float], juntas: int) -> list[float]:
    """Cuánto se apartó de lo usual, en %, cada grupo de ``juntas`` semanas seguidas. Un grupo al que le falta una no es un caso."""
    grupos = [g for s in usuales if usuales.keys() >= set(g := [s - SEMANA * k for k in range(juntas)])]
    return [100 * (sum(total[s] for s in g) / sum(usuales[s] for s in g) - 1) for g in grupos]


def suele(total: dict[date, Optional[float]], juntas: int, antes_de: date, crece: PorSemana) -> Optional[list[int]]:
    """Cuánto se aparta un alimento de lo usual, en %, 8 de cada 10 veces: el corte de 10 y el de 90, con semanas anteriores a ``antes_de``: lo que se está
    mirando no fija su propia vara. Una caída de 5 % puede ser rara en un alimento y corriente en otro."""
    cambios = _cambios(total, _usuales(total, antes_de, crece), juntas)
    if len(cambios) < CASOS:
        return None
    cortes = quantiles(cambios, n=10, method="inclusive")
    return [round(cortes[0]), round(cortes[-1])]


def atras(por_semana: dict[date, Optional[float]], semanas: list[date], validas: set[date]) -> list[list[Optional[int]]]:
    """Las mismas semanas de un año antes, de dos… tal como llegaron: así se ve si un lugar manda más que antes. ``atras[1][k]`` es de dos años antes de ``semanas[k]``."""
    salen: list[list[Optional[int]]] = []
    while validas.intersection(antes := [s - timedelta(days=364 * (len(salen) + 1)) for s in semanas]):
        salen.append([round(por_semana.get(s) or 0) if s in validas else None for s in antes])
    return salen


class Lugar(NamedTuple):
    codigo: str
    serie: list[Optional[float]]
    usual: list[Optional[float]]

    def pesa(self) -> tuple[float, float]:
        return sum(v or 0 for v in self.serie), sum(v or 0 for v in self.usual)


def _lugares(de: dict[str, PorSemana], digitos: int, semanas: list[date], validas: set[date], crece: PorSemana) -> list[Lugar]:
    def uno(codigo: str) -> Lugar:
        propia = de[codigo]
        return Lugar(codigo, [propia.get(s, 0.0) if s in validas else None for s in semanas], [usual(propia, s, validas, crece.get(s, 1.0)) for s in semanas])
    return [uno(c) for c in sorted(de) if len(c) == digitos]


def _que_pesan(lugares: list[Lugar], departamentos: list[Lugar]) -> list[Lugar]:
    ahora, siempre = (sum(p) for p in zip(*(x.pesa() for x in departamentos)))
    return [x for x in lugares if x.pesa()[0] > PARTE * ahora or x.pesa()[1] > PARTE * siempre]


def _sin_lugar(alimento: str, lugares: list[Lugar], semanas: list[date], total: dict[date, Optional[float]]) -> list[Optional[float]]:
    """Las toneladas de cada semana que la fuente no asigna a ningún departamento."""
    salen: list[Optional[float]] = []
    for n, s in enumerate(semanas):
        llego = total[s]
        falta = None if llego is None else llego - sum(x.serie[n] or 0 for x in lugares)
        if falta is not None and not -max(1.0, REDONDEO * llego) <= falta <= max(1.0, SIN_LUGAR * llego):
            raise NoCuadra(f"{alimento}, semana del {s}: los departamentos suman {llego - falta:.0f} t y el total dice {llego:.0f} t")
        salen.append(None if falta is None else max(0.0, falta))
    return salen


def nombres() -> dict[str, dict]:
    datos = json.loads(NOMBRES.read_text(encoding="utf-8"))
    return {x["ubigeo"]: x for x in [*datos["departments"], *datos["provinces"]]}


def _red(serie: list[Optional[float]]) -> list[Optional[int]]:
    return [None if v is None else round(v) for v in serie]


def _sale(x: Lugar, lugares: dict[str, dict]) -> dict:
    donde = lugares[x.codigo]
    return {"lugar": x.codigo, "nombre": donde["name"], "lat": donde["lat"], "lon": donde["lon"], "serie": _red(x.serie), "usual": _red(x.usual)}


def arma(alimento: str, de: dict[str, PorSemana], total: dict[date, Optional[float]], crece: PorSemana) -> dict:
    """Las últimas semanas de un alimento, por departamento y por provincia. ``total``: lo que llegó, de lunes a domingo."""
    semanas, validas = sorted(total)[-SEMANAS:], {s for s, v in total.items() if v is not None}
    departamentos = [x for x in _lugares(de, 2, semanas, validas, crece) if sum(x.pesa()) > 0]
    provincias = _que_pesan(_lugares(de, 4, semanas, validas, crece), departamentos)
    codigos = nombres()
    return {"nodo": f"abasto-{alimento}", "semanas": [(s + timedelta(days=6)).isoformat() for s in semanas], "sinLugar": _red(_sin_lugar(alimento, departamentos, semanas, total)),
            "suele": {str(n): suele(total, n, min(CALMA, semanas[-1] - SEMANA * (n - 1)), crece) for n in VENTANAS},
            "atras": atras(total, semanas, validas), "departamentos": [{**_sale(x, codigos), "atras": atras(de[x.codigo], semanas, validas)} for x in departamentos],
            "provincias": [_sale(x, codigos) for x in provincias]}
