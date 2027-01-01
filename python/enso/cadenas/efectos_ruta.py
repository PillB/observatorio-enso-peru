"""E9: llovió fuerte en el camino y no en el campo. ¿Llega menos? Separa la carretera de la cosecha sin necesitar una historia de cierres.

**Se llama «lluvia en la ruta» y nunca «vía cerrada»:** nadie sabe si se cerró. La ruta es la más rápida de un mapa (``rutas-a-lima.csv``), no la que alguien vio
usar, y la lluvia es la de las zonas de cultivo de cada provincia que cruza, no la de la carretera.
"""

from __future__ import annotations

import csv
from functools import lru_cache
from pathlib import Path
from typing import Iterator, Mapping, NamedTuple, Optional, Sequence

import numpy as np

from .efectos import Encargo
from .efectos_azar import Azar, reparto
from .efectos_enlaces import Muestra, lee_solo, muestra
from .efectos_lluvia import ALIMENTOS, MEDIDA, Lluvia, casos, misma_frecuencia, tabla
from .efectos_lp import ANTES, REZAGOS_CAUSA, Panel
from .efectos_panel import calendario, categorias, normal, porcentaje, semanal

#: Talara no tiene cantidad propia, porque casi no siembra: lleva la de la costa norte.
MM_COSTA_NORTE = {"mm_bajo": 15.0, "mm_medio": 28.0, "mm_alto": 41.0}
CALLAO, LIMA = "0701", "1501"


class Salida(NamedTuple):
    """Un alimento que sale de una provincia, y por cuáles pasa."""

    alimento: str
    origen: str
    cruza: tuple[str, ...]


@lru_cache(maxsize=4)
def rutas(datos: Path) -> dict[str, tuple[tuple[str, ...], float]]:
    """Origen → las provincias que cruza la ruta usual, sin la de salida, y las horas."""
    sale: dict[str, tuple[tuple[str, ...], float]] = {}
    with open(datos / "rutas-a-lima.csv", encoding="utf-8", newline="") as f:
        for x in csv.DictReader(f):
            if x["ruta"] == "1":
                cruza, _ = sale.get(x["origen"], ((), 0.0))
                sale[x["origen"]] = (cruza + ((x["provincia"],) if x["provincia"] not in (x["origen"], CALLAO) else ()), float(x["horas"]))
    return sale


# --- Lluvia de todas las provincias ----------------------------------------------------------------------------------------

@lru_cache(maxsize=8)
def _mm(datos: Path, fuente: str, lugares: tuple[str, ...]) -> tuple[np.ndarray, int]:
    claves = [(f"lluvia.total.{fuente}", x) for x in lugares]
    v = lee_solo(datos / f"clima-lluvia-{fuente}.csv.gz", claves)
    return semanal(v, claves, v.primera, len(v.semanas)), v.primera


@lru_cache(maxsize=16)
def lluvia(datos: Path, lugares: tuple[str, ...], fuente: str = "pisco", dano: str = "mm_medio") -> Lluvia:
    zona = tabla(datos / "clima-umbral-dano.csv", "cinco")
    corte = np.array([float(zona[x][dano]) if x in zona else MM_COSTA_NORTE[dano] for x in lugares])
    mm, primera = _mm(datos, fuente, lugares)
    if fuente != "pisco":
        base, desde = _mm(datos, "pisco", lugares)
        n = min(len(base) - (primera - desde), len(mm))
        corte = misma_frecuencia(base[primera - desde:][:n], mm[:n], corte)
    return Lluvia(lugares, categorias(mm, corte, calendario(primera, len(mm))), primera)


# --- El panel --------------------------------------------------------------------------------------------------------------

@lru_cache(maxsize=4)
def salidas(datos: Path) -> tuple[tuple[Salida, ...], np.ndarray]:
    """Cada alimento por origen con 2 % o más (los de ``clima-provincias-servibles.csv``), y sus toneladas por semana."""
    m, caminos = muestra(antes=REZAGOS_CAUSA + ANTES), rutas(datos)
    claves = [(f"origen.{a}", p) for a in ALIMENTOS for p in tabla(datos / "clima-provincias-servibles.csv", a)]
    t = semanal(lee_solo(datos / "siea-origen.csv.gz", claves), claves, m.primera, m.semanas)
    de = [(j, Salida(a, p, caminos[p][0])) for j, (a, p) in enumerate((s.split(".")[1], p) for s, p in claves) if caminos[p][0]]
    return tuple(x for _, x in de), t[:, [j for j, _ in de]]


def _lugares(cuales: Sequence[Salida]) -> tuple[str, ...]:
    return tuple(sorted({p for x in cuales for p in (*x.cruza, x.origen)}))


def en_la_ruta(categoria: np.ndarray, lugares: Sequence[str], cuales: Sequence[Salida]) -> np.ndarray:
    """(semana, salida, 4): lluvia dañina en el camino y el campo seco, que es lo que se mide; dañina en el campo; fuerte sin daño en el camino, y en el campo."""
    donde = {p: j for j, p in enumerate(lugares)}
    sale = np.zeros((len(categoria), len(cuales), 4))
    for u, x in enumerate(cuales):
        camino, campo = categoria[:, [donde[p] for p in x.cruza]].max(1), categoria[:, donde[x.origen]]
        seco = 1 - campo[:, 0]
        sale[:, u] = np.stack([camino[:, 0] * seco, campo[:, 0], camino[:, 1] * (1 - camino[:, 0]), campo[:, 1]], axis=-1)
    return sale


def _fijos(m: Muestra, cuales: Sequence[Salida], por_semana: bool) -> tuple[np.ndarray, ...]:
    c, n = m.calendario, len(cuales)
    u, alimento = np.arange(n)[None], np.array([ALIMENTOS.index(x.alimento) for x in cuales])[None]
    lugar = (c.mes[:, None] * 1000 + u, c.campania[:, None] * 1000 + u)
    return (np.arange(m.semanas)[:, None] * 10 + alimento, *lugar) if por_semana else lugar


def panel(datos: Path, fuente: str = "pisco", dano: str = "mm_medio", por_semana: bool = True, solo: Optional[str] = None) -> tuple[Panel, tuple[Salida, ...], Muestra]:
    """Cada alimento pesa lo mismo, y dentro de él cada origen pesa lo que suele mandar. Se compara el mismo alimento en la misma semana."""
    m = muestra(antes=REZAGOS_CAUSA + ANTES)
    cuales, t = salidas(datos)
    n = normal(t, m.calendario)
    peso = np.nan_to_num(n)
    for a in ALIMENTOS:
        suyos = [j for j, x in enumerate(cuales) if x.alimento == a]
        peso[:, suyos] *= (solo in (None, a)) / peso[:, suyos].sum(1).mean()
    x = lluvia(datos, _lugares(cuales), fuente, dano)
    causa = en_la_ruta(x.categoria[m.primera - x.primera:][:m.semanas], x.provincias, cuales)
    grupo = np.unique([x.origen[:2] for x in cuales], return_inverse=True)[1]
    return Panel(porcentaje(t, n), causa, peso, _fijos(m, cuales, por_semana), grupo), cuales, m


def causas(datos: Path, semilla: int, veces: int) -> Iterator[np.ndarray]:
    """La misma cuenta con la lluvia de otras campañas, entera y con su mapa."""
    rng = np.random.default_rng(semilla)
    cuales, m = salidas(datos)[0], muestra(antes=REZAGOS_CAUSA + ANTES)
    x = lluvia(datos, _lugares(cuales))
    campania, desde = calendario(x.primera, len(x.categoria)).campania, m.primera - x.primera
    return (en_la_ruta(x.categoria[reparto(campania, desde, desde + m.semanas, rng)], x.provincias, cuales) for _ in range(veces))


def ajena(x: Salida, caminos: Mapping[str, tuple[tuple[str, ...], float]]) -> tuple[str, ...]:
    """El camino a Lima, desde otro origen, que no comparte ninguna provincia con el suyo y dura lo más parecido. Sin la de Lima, donde acaban todos."""
    suyo, horas = {*x.cruza, x.origen} - {LIMA}, caminos[x.origen][1]
    otros = {o: (tuple(p for p in cruza if p != LIMA), h) for o, (cruza, h) in caminos.items()}
    return min((abs(h - horas), o, cruza) for o, (cruza, h) in otros.items() if cruza and not suyo & {*cruza, o})[2]


def con_ajena(p: Panel, datos: Path, cuales: Sequence[Salida], m: Muestra) -> Panel:
    """Lluvia dañina en ese otro camino. La del suyo y la del campo se siguen descontando: si no, lo que pierde el vecino se vería como ganancia propia."""
    otras = [Salida(x.alimento, x.origen, ajena(x, rutas(datos))) for x in cuales]
    x = lluvia(datos, _lugares(otras))
    causa = en_la_ruta(x.categoria[m.primera - x.primera:][:m.semanas], x.provincias, otras)
    return p._replace(causa=np.concatenate([causa[:, :, :1], p.causa], axis=2))


def encargo_ruta(datos: Path, azar: Azar) -> Encargo:
    p, cuales, m = panel(datos)
    otros = {"lluvia de IMERG": panel(datos, "imerg")[0], "cantidad de daño baja": panel(datos, dano="mm_bajo")[0], "cantidad de daño alta": panel(datos, dano="mm_alto")[0],
             "sin comparar en la misma semana": panel(datos, por_semana=False)[0]}
    vale = np.where((np.isfinite(p.resultado) & (p.peso > 0))[:, :, None], p.causa, 0)
    return Encargo(p, MEDIDA, -1, azar, casos(vale, 1.0), {"lluvia en el camino de otros": con_ajena(p, datos, cuales, m)}, otros, m.calendario.anio, [f"{x.alimento} de {x.origen}" for x in cuales])
