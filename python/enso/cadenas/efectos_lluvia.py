"""E1 y E2: de la lluvia dañina en los campos a las toneladas que salen de cada origen, y a lo que llega y cuesta en Lima.

La lluvia es la de PISCO. IMERG es la segunda fuente, con sus propios percentiles y con la cantidad de daño que se supera con la misma frecuencia que en PISCO.
Solo entran provincias donde la lluvia sirve para estimar (``clima-provincias-servibles.csv``, que se hizo mirando solo la lluvia).
"""

from __future__ import annotations

import csv
import gzip
from datetime import date
from functools import lru_cache
from pathlib import Path
from typing import Mapping, NamedTuple, Optional, Sequence

import numpy as np

from .efectos import Encargo, Episodio
from .efectos_azar import Azar, prepara, reparto, sortea
from .efectos_enlaces import DE_FABRICA, MAYORISTA, PAREJAS, ULTIMA, Muestra, lee_solo, muestra
from .efectos_lp import ANTES, REZAGOS_CAUSA, Panel, episodios, tramos
from .efectos_panel import calendario, categorias, exposicion, fijos, normal, partes, porcentaje, semanal
from .pronostico_panel import Vista, semana_de

ALIMENTOS = tuple(PAREJAS)
SIRVEN, DUDOSAS = ("sirve",), ("sirve", "duda")
#: 2019 da las primeras partes de cada lugar.
PRIMER_ANIO_E2 = 2020
#: Qué parte de la oferta de un alimento tiene que estar bajo lluvia dañina para contar un episodio.
EXPUESTO = 0.10


class Corte(NamedTuple):
    """Con qué lluvia, qué cantidad de daño y qué provincias."""

    fuente: str = "pisco"
    dano: str = "mm_medio"
    cuales: tuple[str, ...] = DUDOSAS


class Lluvia(NamedTuple):
    """(semana, provincia, categoría) de toda la historia, desde la semana ``primera``."""

    provincias: tuple[str, ...]
    categoria: np.ndarray
    primera: int


# --- Lluvia ----------------------------------------------------------------------------------------------------------------

def tabla(ruta: Path, alimento: str) -> dict[str, dict]:
    with open(ruta, encoding="utf-8", newline="") as f:
        return {x["lugar"]: x for x in csv.DictReader(f) if x["alimento"] == alimento}


def provincias(datos: Path, alimento: str, cuales: Sequence[str]) -> tuple[str, ...]:
    return tuple(k for k, x in tabla(datos / "clima-provincias-servibles.csv", alimento).items() if x["pisco"] in cuales)


@lru_cache(maxsize=8)
def _toda_la_lluvia(datos: Path, fuente: str, hasta: date) -> Vista:
    """De una sola lectura, la de todos los alimentos: el archivo es grande y cada vuelta cuesta segundos."""
    return lee_solo(datos / f"clima-lluvia-{fuente}-alimento.csv.gz", [(f"lluvia.total.{fuente}-{a}", x) for a in ALIMENTOS for x in provincias(datos, a, DUDOSAS)], hasta)


def _milimetros(datos: Path, fuente: str, alimento: str, lugares: tuple[str, ...], hasta: date = ULTIMA) -> tuple[np.ndarray, int]:
    v = _toda_la_lluvia(datos, fuente, hasta)
    return semanal(v, [(f"lluvia.total.{fuente}-{alimento}", x) for x in lugares], v.primera, len(v.semanas)), v.primera


def misma_frecuencia(de: np.ndarray, a: np.ndarray, corte: np.ndarray) -> np.ndarray:
    """La cantidad que ``a`` supera tantas veces como ``de`` supera su ``corte``, lugar por lugar."""
    return np.array([np.quantile(a[:, j], 1 - (de[:, j] >= corte[j]).mean()) for j in range(len(corte))])


def _dano(datos: Path, alimento: str, corte: Corte, lugares: tuple[str, ...]) -> np.ndarray:
    """Cuántos milímetros a la semana hacen daño en cada lugar, en la escala de esa fuente."""
    dano = np.array([float(tabla(datos / "clima-umbral-dano.csv", alimento)[x][corte.dano]) for x in lugares])
    if corte.fuente == "pisco":
        return dano
    (base, desde), (mm, primera) = (_milimetros(datos, f, alimento, lugares) for f in ("pisco", corte.fuente))
    n = min(len(base) - (primera - desde), len(mm))
    return misma_frecuencia(base[primera - desde:][:n], mm[:n], dano)


@lru_cache(maxsize=64)
def lluvia(datos: Path, alimento: str, corte: Corte, hasta: date = ULTIMA) -> Lluvia:
    lugares = provincias(datos, alimento, corte.cuales)
    mm, primera = _milimetros(datos, corte.fuente, alimento, lugares, hasta)
    return Lluvia(lugares, categorias(mm, _dano(datos, alimento, corte, lugares), calendario(primera, len(mm))), primera)


def _de_la_muestra(x: Lluvia, m: Muestra) -> np.ndarray:
    return x.categoria[m.primera - x.primera:][:m.semanas]


# --- E1: lo que sale de cada origen ----------------------------------------------------------------------------------------

def _departamentos(lugares: Sequence[str]) -> np.ndarray:
    return np.unique([x[:2] for x in lugares], return_inverse=True)[1]


def origen(datos: Path, corte: Corte = Corte(), alimento: str = "papa", por_semana: bool = True) -> tuple[Panel, Lluvia, Muestra]:
    """Toneladas de cada provincia en % de una semana suya normal, pesadas por lo normal."""
    m = muestra(antes=REZAGOS_CAUSA + ANTES)
    x = lluvia(datos, alimento, corte)
    claves = [(f"origen.{alimento}", p) for p in x.provincias]
    t = semanal(lee_solo(datos / "siea-origen.csv.gz", claves), claves, m.primera, m.semanas)
    n = normal(t, m.calendario)
    peso = np.nan_to_num(n)
    p = Panel(porcentaje(t, n), _de_la_muestra(x, m), peso / peso[peso.sum(1) > 0].sum(1).mean(), fijos(m.calendario, len(x.provincias), por_semana), _departamentos(x.provincias))
    return p, x, m


# --- E2: lo que llega y cuesta en Lima -------------------------------------------------------------------------------------

def _toneladas(datos: Path, productos: Sequence[str], m: Muestra) -> np.ndarray:
    claves = [(f"ingreso.{x}", MAYORISTA) for x in productos]
    return semanal(lee_solo(datos / "siea-ingreso.csv.gz", claves), claves, m.primera, m.semanas)


def _precio(datos: Path, productos: Sequence[str], m: Muestra) -> np.ndarray:
    """Cien veces el logaritmo: cerca de cero se lee como porcentaje; lejos, no (23 es 26 %)."""
    claves = [(f"precio-mayor.{x}", MAYORISTA) for x in productos]
    return 100 * np.log(semanal(lee_solo(datos / "siea-precio-lima.csv.gz", claves), claves, m.primera, m.semanas))


def _resultado(datos: Path, productos: Sequence[str], m: Muestra, que: str) -> np.ndarray:
    if que == "precio":
        y = _precio(datos, productos, m)
    else:
        t = _toneladas(datos, productos, m)
        y = porcentaje(t, normal(t, m.calendario))
    return np.where(m.calendario.anio[:, None] >= PRIMER_ANIO_E2, y, np.nan)


@lru_cache(maxsize=8)
def _partes(datos: Path, cuales: tuple[str, ...]) -> tuple[np.ndarray, ...]:
    """Por alimento, (semana, provincia): qué parte suya se espera de cada una."""
    m = muestra()
    lugares = {a: provincias(datos, a, cuales) for a in ALIMENTOS}
    v, total = lee_solo(datos / "siea-origen.csv.gz", [(f"origen.{a}", x) for a in ALIMENTOS for x in lugares[a]]), _toneladas(datos, ALIMENTOS, m)
    return tuple(partes(semanal(v, [(f"origen.{a}", x) for x in lugares[a]], m.primera, m.semanas), total[:, j], m.calendario) for j, a in enumerate(ALIMENTOS))


def expuesto(datos: Path, corte: Corte, filas: Optional[np.ndarray] = None) -> np.ndarray:
    """(semana, alimento, categoría): qué parte de la oferta está bajo esa lluvia. ``filas``: de qué semana de la historia sale la lluvia de cada una."""
    m = muestra()
    return np.stack([exposicion(p, _de_la_muestra(x, m) if filas is None else x.categoria[filas])
                     for p, x in ((p, lluvia(datos, a, corte)) for p, a in zip(_partes(datos, corte.cuales), ALIMENTOS))], axis=1)


def lima(datos: Path, que: str, corte: Corte = Corte(), por_semana: bool = True) -> tuple[Panel, Muestra]:
    """Cada alimento pesa lo mismo. ``que``: «toneladas», en % de lo normal, o «precio», como cambio desde la semana anterior a la lluvia."""
    m, n = muestra(), len(ALIMENTOS)
    return Panel(_resultado(datos, ALIMENTOS, m, que), expuesto(datos, corte), np.ones((m.semanas, n)), fijos(m.calendario, n, por_semana), np.arange(n),
                 -1 if que == "precio" else None), m


class Ahora(NamedTuple):
    """Cuánto de lo que se espera de un alimento sale de lugares con lluvia dañina en una semana, y cuáles son."""

    parte: float
    lugares: tuple[str, ...]


@lru_cache(maxsize=32)
def suelen_mandar(datos: Path, mes: int) -> dict[str, dict[str, float]]:
    """Alimento → provincia → qué parte de lo que llega a Lima en ese mes, sumados los años de la muestra."""
    m = muestra()
    claves = [(f"origen.{a}", x) for a in ALIMENTOS for x in provincias(datos, a, DUDOSAS)]
    t, total = semanal(lee_solo(datos / "siea-origen.csv.gz", claves), claves, m.primera, m.semanas), _toneladas(datos, ALIMENTOS, m)
    salen: dict[str, dict[str, float]] = {a: {} for a in ALIMENTOS}
    for j, (serie, lugar) in enumerate(claves):
        alimento = serie.split(".")[1]
        todo = total[:, ALIMENTOS.index(alimento)]
        cuenta = (m.calendario.mes == mes) & np.isfinite(todo)
        salen[alimento][lugar] = float(np.nansum(t[cuenta, j]) / todo[cuenta].sum())
    return salen


def expuesto_en(datos: Path, alimento: str, semana: date, corte: Corte = Corte("imerg")) -> Ahora:
    """La semana del lunes ``semana``. Cada lugar cuenta por lo que suele mandar en ese mes."""
    x, suelen = lluvia(datos, alimento, corte, semana), suelen_mandar(datos, int(calendario(semana_de(semana), 1).mes[0]))[alimento]
    con = tuple(p for p, si in zip(x.provincias, x.categoria[-1, :, 0] > 0) if si)
    return Ahora(sum(suelen[p] for p in con), con)


# --- Azar y encargo --------------------------------------------------------------------------------------------------------

def _filas(x: Lluvia, m: Muestra, rng: np.random.Generator) -> np.ndarray:
    campania = calendario(x.primera, len(x.categoria)).campania
    desde = m.primera - x.primera
    return reparto(campania, desde, desde + m.semanas, rng)


def sortea_lluvia(datos: Path, que: str, semilla: int, veces: int) -> Azar:
    """``que``: «origen», «toneladas» o «precio»."""
    rng, corte = np.random.default_rng(semilla), Corte()
    if que == "origen":
        p, x, m = origen(datos)
        return sortea(prepara(p, tramos(p)), (x.categoria[_filas(x, m, rng)] for _ in range(veces)))
    p, m = lima(datos, que)
    x = lluvia(datos, "papa", corte)
    return sortea(prepara(p, tramos(p)), (expuesto(datos, corte, _filas(x, m, rng)) for _ in range(veces)))


OTROS_CORTES = {"lluvia de IMERG": Corte("imerg"), "cantidad de daño baja": Corte(dano="mm_bajo"), "cantidad de daño alta": Corte(dano="mm_alto"),
                "sin las provincias dudosas": Corte(cuales=SIRVEN)}
#: La cifra principal de los dos diseños: el promedio de la semana de la lluvia y la siguiente.
MEDIDA, NOMBRE = {0: 0.5, 1: 0.5}, "semanas-0-1"


def casos(causa: np.ndarray, corte: float) -> list[Episodio]:
    hay = causa[:, :, 0] >= corte
    return [Episodio(a, b, tuple(np.flatnonzero(hay[a:b + 1].any(0)).tolist())) for a, b in episodios(hay.any(1))]


def encargo_lima(datos: Path, que: str, azar: Azar) -> Encargo:
    p, m = lima(datos, que)
    otros = {k: lima(datos, que, c)[0] for k, c in OTROS_CORTES.items()} | {"sin comparar en la misma semana": lima(datos, que, por_semana=False)[0]}
    vale = np.where(m.calendario.anio[:, None, None] >= PRIMER_ANIO_E2, p.causa, 0)
    return Encargo(p, MEDIDA, 1 if que == "precio" else -1, azar, casos(vale, EXPUESTO), {"alimentos de fábrica": p._replace(resultado=_resultado(datos, DE_FABRICA, m, que))}, otros,
                   m.calendario.anio, list(ALIMENTOS))


@lru_cache(maxsize=4)
def _mandan(datos: Path, alimento: str) -> frozenset[str]:
    """Todas las provincias y departamentos que mandan ese alimento a Lima."""
    with gzip.open(datos / "siea-origen.csv.gz", "rt", encoding="utf-8", newline="") as f:
        return frozenset(x[1] for x in csv.reader(f) if x[0] == f"origen.{alimento}")


def parecidas(de: Sequence[str], libres: Sequence[str], horas: Mapping[str, float]) -> tuple[str, ...]:
    """Para cada una, en orden, la libre con las horas de viaje más parecidas. Sin repetir."""
    sale: list[str] = []
    for x in de:
        sale.append(min((p for p in libres if p not in sale), key=lambda p: (abs(horas[p] - horas[x]), p)))
    return tuple(sale)


def lejanas(datos: Path, de: tuple[str, ...], horas: Mapping[str, float], alimento: str = "papa") -> tuple[str, ...]:
    """Una provincia por origen que no manda ese alimento, de un departamento sin ningún origen, a las horas de Lima más parecidas."""
    fuera, mandan = {x[:2] for x in de}, _mandan(datos, alimento)
    return parecidas(de, [p for p in tabla(datos / "clima-umbral-dano.csv", "cinco") if p in horas and p not in mandan and p[:2] not in fuera], horas)


def encargo_origen(datos: Path, azar: Azar, otra_lluvia: Optional[Lluvia] = None) -> Encargo:
    """``otra_lluvia``: la de provincias que no siembran ese alimento, una por origen. No debería mover nada."""
    p, x, m = origen(datos)
    otros = {k: origen(datos, c)[0] for k, c in OTROS_CORTES.items()}
    vale = np.where(np.isfinite(p.resultado)[:, :, None], p.causa, 0)
    placebos = {} if otra_lluvia is None else {"lluvia donde no hay papa": p._replace(causa=_de_la_muestra(otra_lluvia, m))}
    return Encargo(p, MEDIDA, -1, azar, casos(vale, 1.0), placebos, otros, m.calendario.anio, list(x.provincias))
