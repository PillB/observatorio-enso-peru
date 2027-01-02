"""Qué se compara en cada vínculo: de los archivos de datos al ``Encargo`` que juzga ``efectos.examina``. Una función por diseño de ``efectos.md``."""

from __future__ import annotations

import csv
import gzip
from datetime import date, timedelta
from functools import lru_cache
from pathlib import Path
from typing import Iterable, Iterator, Mapping, NamedTuple, Optional, Sequence

import numpy as np

from .efectos import Encargo, Episodio, Rango, libres_de, mide, rango
from .efectos_azar import Azar
from .efectos_lp import DESPUES, Panel, de_una_vez, episodios
from .efectos_panel import Calendario, calendario, fijos, semanal
from .pronostico_panel import DatosNoSirven, Tabla, Uso, Vista, lunes_de, semana_de

#: 2026 no entra en ninguna cuenta: lo mira una sola vez quien valida.
PRIMERA, ULTIMA = date(2019, 1, 7), date(2025, 12, 22)
SORTEOS = 1000
#: A las cuántas semanas se lee cuánto pasó al puesto.
SEMANA = 3

#: Consumidor y mayorista de la misma variedad. El índice del alimento no sirve: no está en soles de ese día.
PAREJAS = {
    "papa": ("papa.papa-yungay", "papa.papa-yungay"),
    "cebolla": ("cebolla", "cebolla.cebolla-cabeza-roja"),
    "limon": ("limon.limon-sutil-bolsa", "limon.limon-sutil-bolsa"),
    "tomate": ("tomate", "tomate"),
    "zanahoria": ("zanahoria", "zanahoria"),
}
LIMA, CALLAO, MAYORISTA = "15", "07", "lima-mayor"
#: Un cambio semanal del mayorista que cuenta como episodio, en parte del precio de la semana anterior.
SALTO = 0.10
#: Los días en que el SIEA visita los mercados de consumo: lunes, miércoles y viernes.
VISITAS = (0, 2, 4)


class Muestra(NamedTuple):
    primera: int
    semanas: int
    calendario: Calendario


def muestra(antes: int = 0, desde: date = PRIMERA, hasta: date = ULTIMA) -> Muestra:
    a = semana_de(desde) - antes
    n = semana_de(hasta) + 1 - a
    return Muestra(a, n, calendario(a, n))


def lee_solo(ruta: Path, claves: Iterable[tuple[str, str]], hasta: date = ULTIMA) -> Vista:
    """Las series pedidas de un archivo grande, sin pasar por las demás, hasta el domingo de la semana ``hasta``. Lo de 2026 no se lee si no se pide. Cortada en
    un domingo, la última semana está entera aunque la serie traiga un solo día (la lluvia, con fecha de lunes) o tres (el precio al consumidor)."""
    pide, sigue = set(claves), hasta + timedelta(days=7)
    with gzip.open(ruta, "rt", encoding="utf-8", newline="") as f:
        filas = sorted((p, s, lugar, d, v) for s, lugar, d, v, p in csv.reader(f) if (s, lugar) in pide and d < sigue.isoformat())
    faltan = pide - {(s, lugar) for _, s, lugar, *_ in filas}
    if faltan:
        raise DatosNoSirven(f"{ruta.name} no trae {sorted(faltan)[:5]} ({len(faltan)} series): revise si la fuente les cambió el nombre")
    # La última versión de cada día, aunque se publicara después.
    return Tabla([(s, lugar, date.fromisoformat(d), float(v), min(date.fromisoformat(p), sigue - timedelta(days=1))) for p, s, lugar, d, v in filas], Uso.PUBLICAR).vista(sigue)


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


def _saltos(mayor: np.ndarray, bajas: bool) -> list[list[Episodio]]:
    """Por alimento: semanas en que su precio mayorista se movió ``SALTO`` o más, juntas si se siguen."""
    parte = np.diff(mayor, axis=0, prepend=np.nan) / np.vstack([np.full(mayor.shape[1], np.nan), mayor[:-1]])
    hay = (-parte if bajas else parte) >= SALTO
    return [[Episodio(a, b, (u,)) for a, b in episodios(hay[:, u])] for u in range(mayor.shape[1])]


@lru_cache(maxsize=4)
def _consumidor(datos: Path, hasta: date) -> tuple[dict[str, np.ndarray], np.ndarray]:
    m = muestra(hasta=hasta)
    nombres = {"Lima": [(f"precio-consumidor.{c}", LIMA) for c, _ in PAREJAS.values()], "Callao": [(f"precio-consumidor.{c}", CALLAO) for c, _ in PAREJAS.values()]}
    v = lee_solo(datos / "siea-precio-ciudad.csv.gz", [k for ks in nombres.values() for k in ks], hasta)
    mayor = [(f"precio-mayor.{x}", MAYORISTA) for _, x in PAREJAS.values()]
    return {k: semanal(v, ks, m.primera, m.semanas) for k, ks in nombres.items()}, semanal(lee_solo(datos / "siea-precio-lima.csv.gz", mayor, hasta), mayor, m.primera, m.semanas)


class Precios(NamedTuple):
    panel: Panel
    consumidor: Mapping[str, np.ndarray]
    mayor: np.ndarray
    muestra: Muestra


def precios(datos: Path, bajas: bool, solo: Optional[str] = None, hasta: date = ULTIMA) -> Precios:
    """Alzas: soles que sube el puesto por cada sol que sube el mayorista. Bajas: soles que **baja**, para que las dos se lean igual.

    Con ``solo``, un alimento contra sí mismo en otras semanas: no hay con quién compararlo en la misma, y los golpes se cuentan por campaña."""
    m = muestra(hasta=hasta)
    consumidor, mayor = _consumidor(datos, hasta)
    consumidor = {k: v * (-1 if bajas else 1) for k, v in consumidor.items()}
    c, n = m.calendario, len(PAREJAS)
    peso = 1 / np.nanvar(np.diff(mayor, axis=0), axis=0)
    p = Panel(consumidor["Lima"], cambios(mayor, bajas), np.tile(peso / peso.mean(), (m.semanas, 1)), fijos(c, n), np.arange(n), -1)
    if solo is not None:
        este = np.array([float(x == solo) for x in PAREJAS])
        p = p._replace(peso=np.tile(este, (m.semanas, 1)), fijos=fijos(c, n, False), grupo=np.tile((c.campania - c.campania.min())[:, None], (1, n)))
    return Precios(p, consumidor, mayor, m)


def causas_precios(datos: Path, bajas: bool, semilla: int, veces: int, hasta: date = ULTIMA) -> Iterator[np.ndarray]:
    x, rng = precios(datos, bajas, hasta=hasta), np.random.default_rng(semilla)
    return (otras_campanias(x.panel.causa, x.muestra.calendario.campania, rng) for _ in range(veces))


def otros_frescos(puesto: np.ndarray) -> np.ndarray:
    """Por alimento, el promedio de los otros en el puesto, con el vaivén de ese alimento: se mueven igual de fuerte, y el mayorista de uno no los debe mover. Con fideos o
    azúcar, que casi no se mueven, la prueba no podía fallar (``efectos-resultados.md``, D20)."""
    vaiven = np.nanstd(np.diff(puesto, axis=0), axis=0)
    suyos = puesto / vaiven
    return (suyos.sum(1, keepdims=True) - suyos) / (puesto.shape[1] - 1) * vaiven


def encargo_precios(datos: Path, bajas: bool, azar: Azar, solo: Optional[str] = None, hasta: date = ULTIMA) -> Encargo:
    """Por cada sol que cambia el mayorista en una semana, cuánto cambió el consumidor ``SEMANA`` semanas después, sin contar lo que el mayorista haga luego.

    Los cinco juntos cuentan los episodios del alimento que menos tiene: los del tomate no son pruebas nuevas de lo que hace la papa."""
    x = precios(datos, bajas, solo, hasta)
    p, c, saltos = x.panel, x.muestra.calendario, _saltos(x.mayor, bajas)
    # Comparados dentro de la misma semana, los otros cuatro darían menos un cuarto del efecto, por álgebra.
    sin_semana = p._replace(fijos=fijos(c, len(PAREJAS), False))
    otros = {"precio en el Callao": p._replace(resultado=x.consumidor["Callao"])}
    if solo is None:
        otros["sin comparar en la misma semana"] = sin_semana
    suyos = min(saltos, key=len) if solo is None else saltos[list(PAREJAS).index(solo)]
    return Encargo(p, {SEMANA: 1.0}, 1, azar, suyos, {"los otros cuatro alimentos": sin_semana._replace(resultado=otros_frescos(x.consumidor["Lima"]))}, otros, c.anio,
                   list(PAREJAS) if solo is None else [solo])


def saltos(datos: Path, bajas: bool, hasta: date = ULTIMA) -> dict[str, list[Episodio]]:
    """Los episodios de cada alimento."""
    return dict(zip(PAREJAS, _saltos(precios(datos, bajas, hasta=hasta).mayor, bajas)))


def _hasta_cuando(ruta: Path, series: set[str], lugar: str) -> date:
    """El último día que ya traen todas."""
    ultimo = dict.fromkeys(series, "")
    with gzip.open(ruta, "rt", encoding="utf-8", newline="") as f:
        for s, donde, d, *_ in csv.reader(f):
            if donde == lugar and s in series:
                ultimo[s] = max(ultimo[s], d)
    return date.fromisoformat(min(ultimo.values()))


def ultima_semana(datos: Path) -> date:
    """El lunes de la última semana con todos sus precios: los del mayorista llegan al sábado y los del puesto, al viernes."""
    mayor = _hasta_cuando(datos / "siea-precio-lima.csv.gz", {f"precio-mayor.{x}" for _, x in PAREJAS.values()}, MAYORISTA)
    puesto = _hasta_cuando(datos / "siea-precio-ciudad.csv.gz", {f"precio-consumidor.{c}" for c, _ in PAREJAS.values()}, LIMA)
    return lunes_de(min(semana_de(mayor + timedelta(days=2)), semana_de(puesto + timedelta(days=3))) - 1)


def suben_y_bajan(datos: Path, semanas: Sequence[int] = (1, 3, 6)) -> dict[int, Rango]:
    """Cuánto más pasa al consumidor de un sol de alza que de un sol de baja. Cero: igual."""
    p = precios(datos, False).panel
    alza, baja = p.causa[:, :, 0], p.causa[:, :, 1]
    # Con el cambio entero descontado, lo que queda en las bajas es justo la diferencia.
    junto = p._replace(causa=np.stack([baja, alza - baja], axis=-1))
    return {h: rango(mide(junto, {h: 1.0}), libres_de(junto)) for h in semanas}


def _visitas(v: Vista, claves: Sequence[tuple[str, str]], m: Muestra, sigue: bool) -> np.ndarray:
    """(visita, alimento): lunes, miércoles y viernes seguidos. Con ``sigue``, un día sin precio lleva el último conocido."""
    dias = np.stack([v.dias(*k)[m.primera - v.primera:][:m.semanas].reshape(-1) for k in claves], axis=1)
    if sigue:
        ultimo = np.maximum.accumulate(np.where(np.isfinite(dias), np.arange(len(dias))[:, None], 0), axis=0)
        dias = np.take_along_axis(dias, ultimo, axis=0)
    return dias.reshape(m.semanas, 7, -1)[:, list(VISITAS)].reshape(m.semanas * len(VISITAS), -1)


def por_dias(datos: Path, bajas: bool) -> dict[int, Rango]:
    """Lo mismo que E7, contado en visitas y no en semanas: día desde el cambio → cuánto pasó. Dice la demora, que el promedio de la semana esconde."""
    m = muestra()
    consumidor, mayor = [(f"precio-consumidor.{c}", LIMA) for c, _ in PAREJAS.values()], [(f"precio-mayor.{x}", MAYORISTA) for _, x in PAREJAS.values()]
    c = _visitas(lee_solo(datos / "siea-precio-ciudad.csv.gz", consumidor), consumidor, m, False)
    w = _visitas(lee_solo(datos / "siea-precio-lima.csv.gz", mayor), mayor, m, True)
    x, n = Calendario(*(np.repeat(y, len(VISITAS)) for y in m.calendario)), len(PAREJAS)
    peso = 1 / np.nanvar(np.diff(w, axis=0), axis=0)
    p = Panel(c * (-1 if bajas else 1), cambios(w, bajas), np.tile(peso / peso.mean(), (len(c), 1)), fijos(x, n), np.arange(n), -1)
    return {d: rango(x, libres_de(p)) for d, x in de_una_vez(p, {round(7 * k / len(VISITAS)): {k: 1.0} for k in range(DESPUES + 1)}).items()}


def en_partes(azares: Sequence[Azar]) -> Azar:
    return Azar(azares[0].medidas, np.vstack([a.valor for a in azares]), np.vstack([a.error for a in azares]))
