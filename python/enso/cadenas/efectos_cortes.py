"""E4: una protesta cortó la vía por la que ese origen manda su comida. ¿Llega menos esa semana y la siguiente?

El corte es de Provías: tránsito interrumpido, con su vía y su provincia, y cuenta para un origen si la ruta usual pasa por esa misma vía en esa misma provincia.
**Nadie sabe cuánto duró** (``fin`` es cuando la vía quedó como antes) ni si el camión pasó por otro lado. Faltan las vías concesionadas antes de 2023, que son casi toda la
Panamericana cerca de Lima y la Carretera Central: un corte que no está se cuenta como vía abierta, y eso acerca la cifra a cero.
"""

from __future__ import annotations

import csv
import gzip
from datetime import date
from functools import lru_cache
from pathlib import Path
from typing import Iterable, Iterator, Mapping, NamedTuple, Sequence

import numpy as np

from .efectos import Encargo
from .efectos_azar import Azar, reparto
from .efectos_enlaces import Muestra
from .efectos_lluvia import MEDIDA, casos
from .efectos_lp import REZAGOS_CAUSA, Panel
from .efectos_panel import calendario
from .efectos_ruta import LIMA, Salida, panel, rutas
from .pronostico_panel import DatosNoSirven, semana_de

#: Semanas enteras con registro: de enero de 2018 a agosto de 2026. 2026 solo presta sus cortes a la prueba de azar; sus toneladas no se miran.
DESDE, HASTA = date(2018, 1, 1), date(2026, 7, 27)
#: La Defensoría empieza en 2019. Un día suelto de bloqueo hay casi todas las semanas: se pide que siga al menos otro.
DEFENSORIA, DIAS = date(2019, 1, 7), 2

Paso = tuple[str, str]


class Corte(NamedTuple):
    semana: int
    paso: Paso
    causa: str
    total: bool


@lru_cache(maxsize=4)
def pasos(datos: Path) -> dict[str, frozenset[Paso]]:
    """Origen → las (provincia, vía) de su ruta usual."""
    sale: dict[str, set[Paso]] = {}
    with open(datos / "rutas-a-lima.csv", encoding="utf-8", newline="") as f:
        for x in csv.DictReader(f):
            if x["ruta"] == "1":
                sale.setdefault(x["origen"], set()).update((x["provincia"], v) for v in x["vias"].split())
    return {k: frozenset(v) for k, v in sale.items()}


@lru_cache(maxsize=4)
def cortes(datos: Path) -> tuple[Corte, ...]:
    with gzip.open(datos / "provias-emergencias.csv.gz", "rt", encoding="utf-8", newline="") as f:
        sale = tuple(Corte(semana_de(date.fromisoformat(x["inicio"])), (x["lugar"], x["via"]), x["causa"], x["transito_al_empezar"] == "interrumpido") for x in csv.DictReader(f))
    if not any(c.causa == "protesta" and c.total for c in sale):
        raise DatosNoSirven("provias-emergencias.csv.gz no trae ningún corte total por protesta: revise si cambiaron los nombres de las causas o del tránsito")
    return sale


def en_su_via(cuales: Iterable[Corte], suyos: Sequence[frozenset[Paso]], primera: int, semanas: int) -> np.ndarray:
    """(semana, salida) en 0 y 1: esa semana empezó un corte en la ruta de esa salida."""
    sale = np.zeros((semanas, len(suyos)))
    for c in cuales:
        if 0 <= c.semana - primera < semanas:
            sale[c.semana - primera] = np.maximum(sale[c.semana - primera], [c.paso in s for s in suyos])
    return sale


def por_causa(datos: Path, causa: str, suyos: Sequence[frozenset[Paso]], primera: int, semanas: int, tambien_a_medias: bool = False) -> np.ndarray:
    return en_su_via((c for c in cortes(datos) if c.causa == causa and (c.total or tambien_a_medias)), suyos, primera, semanas)


def _por_protesta(datos: Path, suyos: Sequence[frozenset[Paso]], primera: int, semanas: int, tambien_a_medias: bool = False) -> np.ndarray:
    return por_causa(datos, "protesta", suyos, primera, semanas, tambien_a_medias)


@lru_cache(maxsize=4)
def _base(datos: Path, por_semana: bool = True) -> tuple[Panel, tuple[Salida, ...], Muestra, np.ndarray]:
    """El panel de E9 y lo que se descuenta siempre: corte por lluvia o derrumbe en su ruta, lluvia dañina en el campo y en el camino."""
    p, cuales, m = panel(datos, por_semana=por_semana)
    suyos = [pasos(datos)[x.origen] for x in cuales]
    natural = en_su_via((c for c in cortes(datos) if c.causa == "naturaleza" and c.total), suyos, m.primera, m.semanas)
    return p, cuales, m, np.stack([natural, p.causa[:, :, 1], p.causa[:, :, 0]], axis=-1)


def _con(p: Panel, primero: np.ndarray, resto: np.ndarray) -> Panel:
    return p._replace(causa=np.concatenate([primero[:, :, None], resto], axis=2))


def panel_cortes(datos: Path, tambien_a_medias: bool = False, por_semana: bool = True) -> tuple[Panel, tuple[Salida, ...], Muestra]:
    p, cuales, m, resto = _base(datos, por_semana)
    return _con(p, _por_protesta(datos, [pasos(datos)[x.origen] for x in cuales], m.primera, m.semanas, tambien_a_medias), resto), cuales, m


def causas(datos: Path, semilla: int, veces: int) -> Iterator[np.ndarray]:
    """Los cortes por protesta de otras campañas, enteras y con su mapa. Lo demás se queda donde estaba."""
    rng = np.random.default_rng(semilla)
    _, cuales, m, resto = _base(datos)
    primera = semana_de(DESDE)
    historia = _por_protesta(datos, [pasos(datos)[x.origen] for x in cuales], primera, semana_de(HASTA) + 1 - primera)
    campania, desde = calendario(primera, len(historia)).campania, m.primera - primera
    return (np.concatenate([historia[reparto(campania, desde, desde + m.semanas, rng)][:, :, None], resto], axis=2) for _ in range(veces))


# --- La segunda fuente y lo que no debe moverse ----------------------------------------------------------------------------

@lru_cache(maxsize=4)
def _dias_bloqueados(datos: Path) -> Mapping[tuple[int, str], int]:
    """(semana, provincia) → días con algún bloqueo registrado por la Defensoría."""
    sale: dict[tuple[int, str], int] = {}
    with gzip.open(datos / "via-bloqueos.csv.gz", "rt", encoding="utf-8", newline="") as f:
        for x in csv.DictReader(f):
            if x["serie"] == "via.bloqueos" and len(x["lugar"]) == 4 and float(x["valor"]) > 0:
                clave = semana_de(date.fromisoformat(x["fecha"])), x["lugar"]
                sale[clave] = sale.get(clave, 0) + 1
    return sale


def defensoria(datos: Path) -> Panel:
    """Dos días o más de bloqueo en una provincia que cruza. Solo dice la provincia: pudo ser en otra carretera. Un día suelto se descuenta aparte."""
    p, cuales, m, resto = _base(datos)
    hay, suyas = _dias_bloqueados(datos), [{*x.cruza, x.origen} - {LIMA} for x in cuales]
    mas = np.array([[max((hay.get((s, q), 0) for q in unas), default=0) for unas in suyas] for s in range(m.primera, m.primera + m.semanas)])
    sin_rezagos = np.arange(m.semanas) + m.primera < semana_de(DEFENSORIA) + REZAGOS_CAUSA
    q = _con(p._replace(resultado=np.where(sin_rezagos[:, None], np.nan, p.resultado)), (mas >= DIAS) * 1.0, resto)
    return q._replace(causa=np.concatenate([q.causa, (mas == 1)[:, :, None] * 1.0], axis=2))


def pasos_ajenos(x: Salida, datos: Path) -> frozenset[Paso]:
    """Los de otro origen que no comparte ninguna provincia con el suyo y tarda lo más parecido, sin la de Lima."""
    suyo, (_, horas) = {*x.cruza, x.origen}, rutas(datos)[x.origen]
    otros = ((abs(h - horas), o) for o, (cruza, h) in rutas(datos).items() if {*cruza, o} - {LIMA} and not (suyo & {*cruza, o}) - {LIMA})
    return frozenset(q for q in pasos(datos)[min(otros)[1]] if q[0] != LIMA)


def encargo_cortes(datos: Path, azar: Azar) -> Encargo:
    p, cuales, m = panel_cortes(datos)
    ajeno = _por_protesta(datos, [pasos_ajenos(x, datos) for x in cuales], m.primera, m.semanas)
    otros = {"bloqueos de la Defensoría": defensoria(datos), "también con paso restringido": panel_cortes(datos, True)[0], "sin comparar en la misma semana": panel_cortes(datos, por_semana=False)[0]}
    vale = np.where((np.isfinite(p.resultado) & (p.peso > 0))[:, :, None], p.causa, 0)
    return Encargo(p, MEDIDA, -1, azar, casos(vale, 1.0), {"cortes en el camino de otros": _con(p, ajeno, p.causa)}, otros, m.calendario.anio, [f"{x.alimento} de {x.origen}" for x in cuales])
