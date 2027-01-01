"""Las semanas de crisis, por departamento: vías bloqueadas, vías cortadas por lluvias y lluvias fuera de lo usual.

La lista sale solo de vías y lluvia, y se cierra **antes** de que nadie vea dónde falla un pronóstico. Si se eligieran las semanas mirando el error,
la prueba mediría eso y no al modelo. Las reglas son tres y no dependen del alimento:

* ``bloqueo``: la Defensoría registró bloqueos en 3 días o más de esa semana en el departamento.
* ``via-cortada``: el MTC contó en algún día 3 vías interrumpidas o más a la vez. Una sola vía cortada por meses no hace una crisis de meses.
* ``lluvia``: en la semana llovió más que en 99 de cada 100 semanas de 1998 a 2018. El umbral termina antes de la primera semana que se juzga.

Una semana sin datos de vías no es una semana tranquila: ``vistas`` dice en cuáles informó el MTC.
"""

from __future__ import annotations

from collections import defaultdict
from datetime import date, timedelta
from typing import Iterable, Iterator, NamedTuple

from .datos_base import PAIS, Fila, lunes

DIAS_BLOQUEO, VIAS_A_LA_VEZ = 3, 3
RARA = 0.99
DESDE, BASE_LLUVIA = date(2019, 1, 1), date(2018, 12, 31)
#: Desde cuántos departamentos a la vez una semana es de crisis en el país.
EN_EL_PAIS = 4


class Semana(NamedTuple):
    semana: date
    lugar: str
    causa: str
    fuente: str
    publicado: date


def _por_semana(filas: Iterable[Fila]) -> dict[tuple[str, date], list[Fila]]:
    juntas: dict = defaultdict(list)
    for f in filas:
        if len(f.lugar) == 2 and f.lugar != PAIS and f.fecha >= DESDE:
            juntas[f.lugar, lunes(f.fecha)].append(f)
    return juntas


def bloqueos(filas: Iterable[Fila]) -> Iterator[Semana]:
    for (lugar, semana), dias in _por_semana(f for f in filas if f.serie == "via.bloqueos").items():
        if sum(f.valor > 0 for f in dias) >= DIAS_BLOQUEO:
            yield Semana(semana, lugar, "bloqueo", "defensoria", max(f.publicado for f in dias))


def cortadas(filas: Iterable[Fila]) -> Iterator[Semana]:
    for (lugar, semana), dias in _por_semana(f for f in filas if f.serie.startswith("via.interrumpidas.")).items():
        if max(f.valor for f in dias) >= VIAS_A_LA_VEZ:
            yield Semana(semana, lugar, "via-cortada", "mtc-" + min(f.serie for f in dias).rsplit(".", 1)[1], max(f.publicado for f in dias))


def vistas(filas: Iterable[Fila]) -> set[date]:
    """Las semanas en que el MTC informó de todo el país alguna vez. En las demás, que no haya ``via-cortada`` no dice nada."""
    return {lunes(f.fecha) for f in filas if f.serie.startswith("via.interrumpidas.") and f.lugar == PAIS}


def _umbral(valores: list[float]) -> float:
    ordenados = sorted(valores)
    return ordenados[min(len(ordenados) - 1, int(RARA * len(ordenados)))]


def _del_departamento(filas: Iterable[Fila]) -> dict[str, dict[date, tuple[float, date]]]:
    """La lluvia de la semana en cada departamento: el promedio de sus provincias, y cuándo se supo la última."""
    junta: dict = defaultdict(lambda: defaultdict(list))
    for f in filas:
        if len(f.lugar) == 4:
            junta[f.lugar[:2]][f.fecha].append((f.valor, f.publicado))
    return {dep: {dia: (sum(v for v, _ in hay) / len(hay), max(p for _, p in hay)) for dia, hay in dias.items()} for dep, dias in junta.items()}


def lluvias(filas: Iterable[Fila], serie: str) -> Iterator[Semana]:
    for dep, semanas in _del_departamento(f for f in filas if f.serie == serie).items():
        umbral = _umbral([v for dia, (v, _) in semanas.items() if dia <= BASE_LLUVIA])
        yield from (Semana(lunes(dia), dep, "lluvia", serie.rsplit(".", 1)[1], p) for dia, (v, p) in semanas.items() if dia >= DESDE and v > umbral)


def del_pais(semanas: Iterable[Semana]) -> Iterator[Semana]:
    """Las semanas en que la misma causa golpeó a ``EN_EL_PAIS`` departamentos o más."""
    juntas: dict = defaultdict(list)
    for s in semanas:
        juntas[s.semana, s.causa].append(s)
    for (semana, causa), hay in juntas.items():
        if len({s.lugar for s in hay}) >= EN_EL_PAIS:
            yield Semana(semana, PAIS, causa, "+".join(sorted({s.fuente for s in hay})), max(s.publicado for s in hay))


class Episodio(NamedTuple):
    lugar: str
    desde: date
    hasta: date
    causa: str
    fuente: str
    publicado: date


def episodios(semanas: Iterable[Semana], hueco: int = 1) -> Iterator[Episodio]:
    """Semanas seguidas de una misma causa y lugar, hasta con ``hueco`` semanas en medio, son un solo episodio."""
    abierto: Episodio | None = None
    for s in sorted(semanas, key=lambda s: (s.lugar, s.causa, s.semana)):
        fin = s.semana + timedelta(days=6)
        if abierto and (abierto.lugar, abierto.causa) == (s.lugar, s.causa) and (s.semana - abierto.hasta).days <= 7 * hueco + 1:
            fuentes = sorted({*abierto.fuente.split("+"), *s.fuente.split("+")})
            abierto = abierto._replace(hasta=fin, fuente="+".join(fuentes), publicado=max(abierto.publicado, s.publicado))
            continue
        if abierto:
            yield abierto
        abierto = Episodio(s.lugar, s.semana, fin, s.causa, s.fuente, s.publicado)
    if abierto:
        yield abierto
