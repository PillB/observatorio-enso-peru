"""E2 otra vez, con los siete años que suman las toneladas de EMMSA: cuando llueve fuerte en los campos, ¿llega menos a Lima?, ¿o llega una semana tarde?

La pregunta y sus reglas se escribieron antes de cruzar ninguna lluvia con ninguna tonelada de 2013 a 2019. Deciden esos años solos: los de 2020 a 2025 ya se habían
visto, y de ellos salió la pista de la semana tarde. Los trece años juntos dan el rango que se publica, no una prueba.

Uso, desde ``python/``: ``python -m enso.cadenas.efectos_lluvia_larga DATOS [SALIDA.json]``. Sin ``SALIDA`` solo dice qué se vería, con la lluvia de otras campañas.
"""

from __future__ import annotations

import json
import multiprocessing
import os
import sys
from datetime import date
from functools import lru_cache, partial
from pathlib import Path
from typing import Iterator, Mapping, NamedTuple, Optional, Sequence

import numpy as np

from .efectos import Encargo, Hallazgo, examina
from .efectos_azar import Azar, Listo, detectable, prepara, reparto, sortea
from .efectos_enlaces import MAYORISTA, Muestra, en_partes, lee_solo, muestra
from .efectos_lluvia import ALIMENTOS, DUDOSAS, EXPUESTO, MEDIDA, NOMBRE, OTROS_CORTES, PRIMER_ANIO_E2, Corte, casos, lluvia, partes_de, toneladas
from .efectos_lp import ANTES, REZAGOS_CAUSA, Panel, tramos
from .efectos_panel import calendario, exposicion, fijos, normal, porcentaje, semanal
from .pronostico_panel import semana_de

#: Antes de esta semana el mercado se estaba mudando de La Parada a Santa Anita.
DESDE = date(2012, 12, 31)
#: La última semana que da EMMSA. Desde la siguiente, el SIEA: son una sola serie.
HASTA_EMMSA = date(2018, 12, 31)
#: Primera y última semana de cada protesta que cerró la Carretera Central por un día o más, entre 2013 y 2018: el bloqueo de La Oroya de agosto de 2013 (Agraria), el
#: de agosto de 2015 (Panamericana) y el paro de la papa de 2018 (El Comercio y Provías). En la del 15 de enero de 2018 llovió fuerte donde hay zanahoria y Huancayo
#: estaba cerrado: sin quitarla, el paro pasaría por lluvia. Se escogieron sin ver ninguna tonelada.
PAROS = ((date(2013, 8, 19), date(2013, 8, 19)), (date(2015, 8, 10), date(2015, 8, 10)), (date(2018, 1, 8), date(2018, 2, 5)))
#: Con esta van quince hipótesis, y las que vengan.
HIPOTESIS = 15
TARDE = "semana-tarde"
#: Las dos preguntas: qué distancias suma cada cifra y con qué peso.
PREGUNTAS: Mapping[str, Mapping[int, float]] = {NOMBRE: MEDIDA, TARDE: {0: 1.0, 1: -1.0}}
SORTEOS, TANDAS = 1000, 20


class Periodo(NamedTuple):
    primero: int
    ultimo: int


PERIODOS = {"nuevo": Periodo(2013, 2019), "visto": Periodo(2020, 2025), "junto": Periodo(2013, 2025)}


# --- Las series ------------------------------------------------------------------------------------------------------------

def larga() -> Muestra:
    """Las semanas de antes solo prestan su lluvia."""
    return muestra(REZAGOS_CAUSA + ANTES, DESDE)


@lru_cache(maxsize=2)
def llega(datos: Path) -> np.ndarray:
    """(semana, alimento): toneladas que entraron. ``nan`` antes de ``DESDE`` y en los ``PAROS``."""
    m, corta, claves = larga(), muestra(), [(f"emmsa-ingreso.{a}", MAYORISTA) for a in ALIMENTOS]
    t = semanal(lee_solo(datos / "emmsa.csv.gz", claves, HASTA_EMMSA), claves, m.primera, m.semanas)
    t[:REZAGOS_CAUSA + ANTES] = np.nan
    for a, b in PAROS:
        t[semana_de(a) - m.primera:semana_de(b) - m.primera + 1] = np.nan
    t[corta.primera - m.primera:] = toneladas(datos, ALIMENTOS, corta)
    return t


def usual(partes: np.ndarray, mes: np.ndarray, anio: np.ndarray, de: np.ndarray) -> np.ndarray:
    """(semana de ``de``, lugar): qué parte suele mandar cada lugar en ese mes, el promedio de los años que sí traen origen. Un año cuenta una vez aunque tenga cinco semanas."""
    por_mes = {k: np.mean([partes[(mes == k) & (anio == a)].mean(0) for a in np.unique(anio[mes == k])], axis=0) for k in np.unique(mes)}
    return np.stack([por_mes[k] for k in de])


@lru_cache(maxsize=4)
def de_donde(datos: Path, cuales: tuple[str, ...]) -> tuple[np.ndarray, ...]:
    """Por alimento, (semana, provincia): qué parte se espera de cada una. Hasta 2019 no se sabe de dónde venía, y va lo usual de 2020 a 2025."""
    c, hoy = larga().calendario, muestra().calendario
    con = hoy.anio >= PRIMER_ANIO_E2
    salen = []
    for p in partes_de(datos, cuales):
        q = usual(p[con], hoy.mes[con], hoy.anio[con], c.mes)
        q[c.anio >= PRIMER_ANIO_E2] = p[con]
        salen.append(q)
    return tuple(salen)


def expuesto(datos: Path, corte: Corte = Corte(), filas: Optional[np.ndarray] = None) -> np.ndarray:
    """(semana, alimento, categoría): qué parte de la oferta está bajo esa lluvia. ``filas``: de qué semana de la historia sale la lluvia de cada una."""
    m, salen = larga(), []
    for a, p in zip(ALIMENTOS, de_donde(datos, corte.cuales)):
        x = lluvia(datos, a, corte)
        salen.append(exposicion(p, x.categoria[m.primera - x.primera:][:m.semanas] if filas is None else x.categoria[filas]))
    return np.stack(salen, axis=1)


# --- El panel --------------------------------------------------------------------------------------------------------------

def dentro(anio: np.ndarray, p: Periodo) -> np.ndarray:
    return (anio >= p.primero) & (anio <= p.ultimo)


def panel(datos: Path, cual: str, causa: np.ndarray, por_semana: bool = True) -> Panel:
    """Lo normal de un mes se saca siempre de los trece años; solo cambia qué semanas entran a la cuenta."""
    c, t, n = larga().calendario, llega(datos), len(ALIMENTOS)
    y = np.where(dentro(c.anio, PERIODOS[cual])[:, None], porcentaje(t, normal(t, c)), np.nan)
    return Panel(y, causa, np.ones(y.shape), fijos(c, n, por_semana), np.arange(n))


def encargo(datos: Path, cual: str, pregunta: str, azar: Azar) -> Encargo:
    c, causa = larga().calendario, expuesto(datos)
    otros = {k: panel(datos, cual, expuesto(datos, x)) for k, x in OTROS_CORTES.items()} | {"sin comparar en la misma semana": panel(datos, cual, causa, False)}
    p = panel(datos, cual, causa)
    vale = np.where(np.isfinite(p.resultado)[:, :, None], causa, 0)
    return Encargo(p, PREGUNTAS[pregunta], -1, azar, casos(vale, EXPUESTO), {}, otros, c.anio, list(ALIMENTOS))


# --- El azar ---------------------------------------------------------------------------------------------------------------

def causas(datos: Path, semilla: int, veces: int) -> Iterator[np.ndarray]:
    """La exposición con la lluvia de otras campañas, enteras: ninguna en su lugar."""
    rng, x, m = np.random.default_rng(semilla), lluvia(datos, "papa", Corte()), larga()
    campania, desde = calendario(x.primera, len(x.categoria)).campania, m.primera - x.primera
    return (expuesto(datos, filas=reparto(campania, desde, desde + m.semanas, rng)) for _ in range(veces))


#: Lo que no cambia entre repartos. Los procesos lo heredan ya armado.
_LISTO: Optional[Listo] = None


def _tanda(datos: Path, semilla: int) -> Azar:
    return sortea(_LISTO, causas(datos, semilla, SORTEOS // TANDAS), {TARDE: PREGUNTAS[TARDE]})


def reparte(datos: Path, cual: str) -> Azar:
    """La lluvia verdadera no entra: la causa del panel va vacía."""
    global _LISTO
    p = panel(datos, cual, np.zeros((larga().semanas, len(ALIMENTOS), 2)))
    de_donde(datos, DUDOSAS)
    lluvia(datos, ALIMENTOS[-1], Corte())
    _LISTO = prepara(p, tramos(p))
    try:
        with multiprocessing.get_context("fork").Pool(os.cpu_count()) as procesos:
            return en_partes(procesos.map(partial(_tanda, datos), range(TANDAS), chunksize=1))
    finally:
        _LISTO = None


# --- Lo que sale -----------------------------------------------------------------------------------------------------------

def tipico(causa: np.ndarray) -> dict[str, float]:
    """De cada alimento, qué parte de su oferta estuvo bajo esa lluvia en una semana de las del medio, entre las que tuvieron 10 % o más."""
    return {a: float(np.median(x[x >= EXPUESTO])) for a, x in zip(ALIMENTOS, causa[:, :, 0].T) if (x >= EXPUESTO).any()}


def escribe(h: Hallazgo) -> dict:
    pasa = [x._asdict() for x in h.pruebas]
    return {**h._asdict(), "cifra": h.cifra._asdict(), "previas": h.previas._asdict(), "pruebas": pasa, "con_la_correccion": h.p_azar * HIPOTESIS < 0.05,
            **{k: {n: r._asdict() for n, r in getattr(h, k).items()} for k in ("curva", "otros", "placebos")}}


def main(argv: Sequence[str]) -> int:
    datos = Path(argv[0])
    falsos = {cual: reparte(datos, cual) for cual in PERIODOS}
    for cual, z in falsos.items():
        print(cual, {k: f"se vería desde {detectable(z, k):.0f}; con la corrección, {detectable(z, k, nivel=0.05 / HIPOTESIS):.0f}" for k in PREGUNTAS})
    if len(argv) > 1:
        salen = {cual: {k: escribe(examina(encargo(datos, cual, k, z), k)) for k in PREGUNTAS} for cual, z in falsos.items()}
        Path(argv[1]).write_text(json.dumps(salen | {"tipico": tipico(expuesto(datos)[dentro(larga().calendario.anio, PERIODOS["junto"])])}, ensure_ascii=False, indent=1), "utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
