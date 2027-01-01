"""E2 otra vez, con los siete años que suman las toneladas de EMMSA: cuando llueve fuerte en los campos, ¿llega menos a Lima?, ¿o llega una semana tarde?

La pregunta y sus reglas se escribieron antes de cruzar ninguna lluvia con ninguna tonelada de 2013 a 2019. Deciden esos años solos: los de 2020 a 2025 ya se habían
visto, y de ellos salió la pista de la semana tarde. Los trece años juntos dan el rango que se publica, no una prueba. La campaña de El Niño costero, de julio de 2016 a
junio de 2017, va aparte: se sabía que en marzo casi no entró limón.

Los dos satélites coinciden poco en qué semana llovió fuerte. Si uno de los dos acierta, el promedio recupera todo el efecto y uno solo, la cuarta parte cuando el que
acierta es el otro (Validación). Por eso la primera pregunta usa el promedio. La segunda se queda con PISCO: una pista se repite con la regla que la dio.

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
from .efectos_lluvia import ALIMENTOS, DUDOSAS, EXPUESTO, MEDIDA, NOMBRE, PRIMER_ANIO_E2, SIRVEN, casos, lluvia, partes_de, toneladas
from .efectos_lluvia import Corte as CorteDeUna
from .efectos_lp import ANTES, REZAGOS_CAUSA, Panel, tramos
from .efectos_panel import Calendario, calendario, exposicion, fijos, normal, porcentaje, semanal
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
SORTEOS, TANDAS = 1000, 20
#: La campaña que va aparte, con el año en que termina.
EL_NINIO_COSTERO = 2017


class Corte(NamedTuple):
    """Con qué lluvia (si son varias, su promedio), qué cantidad de daño y qué provincias."""

    fuentes: tuple[str, ...]
    dano: str = "mm_medio"
    cuales: tuple[str, ...] = DUDOSAS


class Pregunta(NamedTuple):
    #: Qué distancias suma la cifra, y con qué peso.
    medida: Mapping[int, float]
    corte: Corte


class Periodo(NamedTuple):
    primero: int
    ultimo: int
    sin: Optional[int] = EL_NINIO_COSTERO


PISCO, SATELITE, LAS_DOS = ("pisco",), ("imerg",), ("pisco", "imerg")
PREGUNTAS = {NOMBRE: Pregunta(MEDIDA, Corte(LAS_DOS)), TARDE: Pregunta({0: 1.0, 1: -1.0}, Corte(PISCO))}
PERIODOS = {"nuevo": Periodo(2013, 2019), "visto": Periodo(2020, 2025), "junto": Periodo(2013, 2025), "junto, con 2016-17": Periodo(2013, 2025, None)}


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


def expuesto(datos: Path, corte: Corte, semanas: Optional[np.ndarray] = None) -> np.ndarray:
    """(semana, alimento, categoría): qué parte de la oferta está bajo esa lluvia. ``semanas``: de qué semana, contada desde siempre, sale la lluvia de cada una."""
    m, salen = larga(), []
    semanas = np.arange(m.primera, m.primera + m.semanas) if semanas is None else semanas
    for a, p in zip(ALIMENTOS, de_donde(datos, corte.cuales)):
        cada = [lluvia(datos, a, CorteDeUna(f, corte.dano, corte.cuales)) for f in corte.fuentes]
        salen.append(np.mean([exposicion(p, x.categoria[semanas - x.primera]) for x in cada], axis=0))
    return np.stack(salen, axis=1)


# --- El panel --------------------------------------------------------------------------------------------------------------

def dentro(c: Calendario, p: Periodo) -> np.ndarray:
    return (c.anio >= p.primero) & (c.anio <= p.ultimo) & (c.campania != p.sin)


def panel(datos: Path, cual: str, causa: np.ndarray, por_semana: bool = True) -> Panel:
    """Lo normal de un mes se saca siempre de los trece años; solo cambia qué semanas entran a la cuenta."""
    c, t, n = larga().calendario, llega(datos), len(ALIMENTOS)
    y = np.where(dentro(c, PERIODOS[cual])[:, None], porcentaje(t, normal(t, c)), np.nan)
    return Panel(y, causa, np.ones(y.shape), fijos(c, n, por_semana), np.arange(n))


def otras_maneras(corte: Corte) -> dict[str, Corte]:
    """La misma pregunta con las otras lluvias, otras cantidades de daño y menos provincias."""
    fuentes = {"lluvia de PISCO": PISCO, "lluvia de IMERG": SATELITE, "promedio de las dos": LAS_DOS}
    return {**{k: corte._replace(fuentes=f) for k, f in fuentes.items() if f != corte.fuentes}, "cantidad de daño baja": corte._replace(dano="mm_bajo"),
            "cantidad de daño alta": corte._replace(dano="mm_alto"), "sin las provincias dudosas": corte._replace(cuales=SIRVEN)}


def encargo(datos: Path, cual: str, pregunta: str, azar: Azar) -> Encargo:
    medida, corte = PREGUNTAS[pregunta]
    causa = expuesto(datos, corte)
    p = panel(datos, cual, causa)
    otros = {k: panel(datos, cual, expuesto(datos, x)) for k, x in otras_maneras(corte).items()} | {"sin comparar en la misma semana": panel(datos, cual, causa, False)}
    vale = np.where(np.isfinite(p.resultado)[:, :, None], causa, 0)
    return Encargo(p, medida, -1, azar, casos(vale, EXPUESTO), {}, otros, larga().calendario.anio, list(ALIMENTOS))


# --- El azar ---------------------------------------------------------------------------------------------------------------

def causas(datos: Path, fuentes: tuple[str, ...], semilla: int, veces: int) -> Iterator[np.ndarray]:
    """La exposición con la lluvia de otras campañas, enteras: ninguna en su lugar. Con dos lluvias, la misma campaña en las dos, de las que tienen ambas."""
    rng, m = np.random.default_rng(semilla), larga()
    cada = [lluvia(datos, ALIMENTOS[0], CorteDeUna(f)) for f in fuentes]
    primera, fin = max(x.primera for x in cada), min(x.primera + len(x.categoria) for x in cada)
    campania, desde = calendario(primera, fin - primera).campania, m.primera - primera
    return (expuesto(datos, Corte(fuentes), primera + reparto(campania, desde, desde + m.semanas, rng)) for _ in range(veces))


#: Lo que no cambia entre repartos. Los procesos lo heredan ya armado.
_LISTO: Optional[Listo] = None


def _tanda(datos: Path, pregunta: str, semilla: int) -> Azar:
    medida, corte = PREGUNTAS[pregunta]
    return sortea(_LISTO, causas(datos, corte.fuentes, semilla, SORTEOS // TANDAS), {pregunta: medida})


def reparte(datos: Path, cual: str, pregunta: str) -> Azar:
    """La lluvia verdadera no entra: la causa del panel va vacía. Lo que tarda en leerse se lee antes de repartir el trabajo."""
    global _LISTO
    p = panel(datos, cual, np.zeros((larga().semanas, len(ALIMENTOS), 2)))
    next(causas(datos, PREGUNTAS[pregunta].corte.fuentes, 0, 1))
    _LISTO = prepara(p, tramos(p))
    try:
        with multiprocessing.get_context("fork").Pool(os.cpu_count()) as procesos:
            return en_partes(procesos.map(partial(_tanda, datos, pregunta), range(TANDAS), chunksize=1))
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
    falsos = {(cual, k): reparte(datos, cual, k) for cual in PERIODOS for k in PREGUNTAS}
    for (cual, k), z in falsos.items():
        print(f"{cual}, {k}: se vería desde {detectable(z, k):.0f}; con la corrección, {detectable(z, k, nivel=0.05 / HIPOTESIS):.0f}")
    if len(argv) > 1:
        salen = {cual: {k: escribe(examina(encargo(datos, cual, k, falsos[cual, k]), k)) for k in PREGUNTAS} for cual in PERIODOS}
        de_siempre = tipico(expuesto(datos, PREGUNTAS[NOMBRE].corte)[dentro(larga().calendario, PERIODOS["junto"])])
        Path(argv[1]).write_text(json.dumps(salen | {"tipico": de_siempre}, ensure_ascii=False, indent=1), "utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
