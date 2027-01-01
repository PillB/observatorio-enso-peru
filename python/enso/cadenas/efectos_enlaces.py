"""Qué se compara en cada vínculo: de los archivos de datos al ``Encargo`` que juzga ``efectos.examina``. Una función por diseño de ``efectos.md``."""

from __future__ import annotations

import csv
import gzip
from datetime import date
from pathlib import Path
from typing import Iterable, Mapping, NamedTuple, Sequence

import numpy as np

from .efectos import Encargo, Episodio
from .efectos_azar import Azar, prepara, sortea
from .efectos_lp import Panel, episodios, tramos
from .efectos_panel import Calendario, calendario, fijos, semanal
from .pronostico_panel import DatosNoSirven, Tabla, Uso, Vista, semana_de

#: 2026 no entra en ninguna cuenta: lo mira una sola vez quien valida.
PRIMERA, ULTIMA = date(2019, 1, 7), date(2025, 12, 22)
SORTEOS = 1000

#: Consumidor y mayorista de la misma variedad. El índice del alimento no sirve: no está en soles de ese día.
PAREJAS = {
    "papa": ("papa.papa-yungay", "papa.papa-yungay"),
    "cebolla": ("cebolla", "cebolla.cebolla-cabeza-roja"),
    "limon": ("limon.limon-sutil-bolsa", "limon.limon-sutil-bolsa"),
    "tomate": ("tomate", "tomate"),
    "zanahoria": ("zanahoria", "zanahoria"),
}
#: Vienen de fábrica o de afuera: el precio mayorista de la papa no los mueve. Uno por alimento, en el mismo orden.
DE_FABRICA = ("fideos", "azucar", "lenteja", "aceite", "arroz")
LIMA, CALLAO, MAYORISTA = "15", "07", "lima-mayor"
#: Un cambio semanal del mayorista que cuenta como episodio, en parte del precio de la semana anterior.
SALTO = 0.10


class Muestra(NamedTuple):
    primera: int
    semanas: int
    calendario: Calendario


def muestra(antes: int = 0, desde: date = PRIMERA, hasta: date = ULTIMA) -> Muestra:
    a = semana_de(desde) - antes
    n = semana_de(hasta) + 1 - a
    return Muestra(a, n, calendario(a, n))


def lee_solo(ruta: Path, claves: Iterable[tuple[str, str]]) -> Vista:
    """Las series pedidas de un archivo grande, sin pasar por las demás. Lo de 2026 no se lee."""
    pide = set(claves)
    with gzip.open(ruta, "rt", encoding="utf-8", newline="") as f:
        filas = [(s, lugar, date.fromisoformat(d), float(v), date.fromisoformat(p)) for s, lugar, d, v, p in csv.reader(f)
                 if (s, lugar) in pide and d <= f"{ULTIMA.year}-12-28"]
    faltan = pide - {(s, lugar) for s, lugar, *_ in filas}
    if faltan:
        raise DatosNoSirven(f"{ruta.name} no trae {sorted(faltan)[:5]} ({len(faltan)} series): revise si la fuente les cambió el nombre")
    return Tabla(filas, Uso.PUBLICAR).verdad()


# --- E7: del precio al por mayor al precio al consumidor -------------------------------------------------------------------

def cambios(mayor: np.ndarray, bajas: bool) -> np.ndarray:
    """(semana, alimento, 2): cuánto subió y cuánto bajó, en soles y sin signo. Primero, el que se mide."""
    d = np.nan_to_num(np.diff(mayor, axis=0, prepend=np.nan))
    return np.stack([np.maximum(-d, 0), np.maximum(d, 0)] if bajas else [np.maximum(d, 0), np.maximum(-d, 0)], axis=-1)


def otras_campanias(causa: np.ndarray, campania: np.ndarray, rng: np.random.Generator) -> np.ndarray:
    """Cada alimento conserva sus propios cambios, con las campañas enteras en otro orden. Ninguna queda en su lugar."""
    sale = np.empty_like(causa)
    cuales, cuantas = np.unique(campania, return_counts=True)
    donde = {c: np.flatnonzero(campania == c) for c in cuales}
    enteras, bordes = cuales[cuantas >= 52], cuales[cuantas < 52]
    for u in range(causa.shape[1]):
        orden = rng.permutation(len(enteras))
        while (orden == np.arange(len(enteras))).any():
            orden = rng.permutation(len(enteras))
        for a, b in [*zip(enteras, enteras[orden]), *zip(bordes, bordes[::-1])]:
            sale[donde[a], u] = causa[np.resize(donde[b], len(donde[a])), u]
    return sale


def _saltos(mayor: np.ndarray, bajas: bool) -> list[Episodio]:
    """Semanas en que el mayorista de algún alimento se movió ``SALTO`` o más, juntas si se siguen."""
    parte = np.diff(mayor, axis=0, prepend=np.nan) / np.vstack([np.full(mayor.shape[1], np.nan), mayor[:-1]])
    hay = (-parte if bajas else parte) >= SALTO
    return [Episodio(a, b, tuple(np.flatnonzero(hay[a:b + 1].any(0)).tolist())) for a, b in episodios(hay.any(1))]


def _consumidor(datos: Path, m: Muestra) -> tuple[dict[str, np.ndarray], np.ndarray]:
    nombres = {"Lima": [(f"precio-consumidor.{c}", LIMA) for c, _ in PAREJAS.values()], "Callao": [(f"precio-consumidor.{c}", CALLAO) for c, _ in PAREJAS.values()],
               "de fábrica": [(f"precio-consumidor.{x}", LIMA) for x in DE_FABRICA]}
    v = lee_solo(datos / "siea-precio-ciudad.csv.gz", [k for ks in nombres.values() for k in ks])
    mayor = [(f"precio-mayor.{x}", MAYORISTA) for _, x in PAREJAS.values()]
    return {k: semanal(v, ks, m.primera, m.semanas) for k, ks in nombres.items()}, semanal(lee_solo(datos / "siea-precio-lima.csv.gz", mayor), mayor, m.primera, m.semanas)


class Precios(NamedTuple):
    panel: Panel
    consumidor: Mapping[str, np.ndarray]
    mayor: np.ndarray
    muestra: Muestra


def precios(datos: Path, bajas: bool) -> Precios:
    m = muestra()
    consumidor, mayor = _consumidor(datos, m)
    peso = 1 / np.nanvar(np.diff(mayor, axis=0), axis=0)
    p = Panel(consumidor["Lima"], cambios(mayor, bajas), np.tile(peso / peso.mean(), (m.semanas, 1)), fijos(m.calendario, len(PAREJAS)), np.arange(len(PAREJAS)), -1)
    return Precios(p, consumidor, mayor, m)


def sortea_precios(datos: Path, bajas: bool, semilla: int, veces: int) -> Azar:
    x = precios(datos, bajas)
    rng = np.random.default_rng(semilla)
    return sortea(prepara(x.panel, tramos(x.panel)), (otras_campanias(x.panel.causa, x.muestra.calendario.campania, rng) for _ in range(veces)))


def encargo_precios(datos: Path, bajas: bool, azar: Azar, semana: int = 3) -> Encargo:
    """Por cada sol que cambia el mayorista en una semana, cuánto cambió el consumidor ``semana`` semanas después, sin contar lo que el mayorista haga luego."""
    x = precios(datos, bajas)
    p, c = x.panel, x.muestra.calendario
    otros = {"precio en el Callao": p._replace(resultado=x.consumidor["Callao"]), "sin comparar en la misma semana": p._replace(fijos=fijos(c, len(PAREJAS), False))}
    return Encargo(p, {semana: 1.0}, -1 if bajas else 1, azar, _saltos(x.mayor, bajas), {"alimentos de fábrica": p._replace(resultado=x.consumidor["de fábrica"])}, otros, c.anio,
                   list(PAREJAS))


def en_partes(azares: Sequence[Azar]) -> Azar:
    return Azar(azares[0].medidas, np.vstack([a.valor for a in azares]), np.vstack([a.error for a in azares]))
