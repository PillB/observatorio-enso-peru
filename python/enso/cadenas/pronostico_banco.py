"""El banco de pruebas: repite cada pronóstico como si se hubiera hecho en su fecha y le pone nota con lo que pasó después.

``corre`` es la única entrada: recibe la tabla completa, corta por su cuenta lo que se sabía ese lunes y pregunta a todos los modelos lo mismo. Las notas se
comparan solo donde todos respondieron. Un modelo que falla no se tapa: queda anotado con su motivo, y su casilla, vacía.

Las reglas del examen son de la validación (protocolo del equipo): los modelos se eligen con los lunes de 2022 y 2023, y lo posterior está sellado.
"""

from __future__ import annotations

import csv
from concurrent.futures import ProcessPoolExecutor
from datetime import date
from multiprocessing import get_context
from pathlib import Path
from typing import Iterator, NamedTuple, Optional, Sequence

import numpy as np

from . import pronostico_notas as notas
from .pronostico_bases import Modelo, Pregunta
from .pronostico_panel import ULTIMO_LIBRE, DatosNoSirven, Tabla, Uso, Vista, lunes_entre, semana_de

#: El primer lunes que se pronostica. Antes hay tres años para aprender.
DESDE = date(2022, 1, 3)
#: El ingreso se compara con el de un año entero: su última semana puede ser de feriado o de bloqueo.
ANIO = 52


class Falla(NamedTuple):
    modelo: str
    origen: date
    motivo: str


class Corrida(NamedTuple):
    """Lo que respondió cada modelo: (modelo, origen, objetivo, horizonte, cuantil), en la unidad de la serie."""

    modelos: list[str]
    origenes: list[date]
    pregunta: Pregunta
    cuantiles: np.ndarray
    #: (origen, objetivo): con qué se divide para que un punto valga lo mismo en todas las series.
    referencia: np.ndarray
    fallas: list[Falla]


def origenes(desde: date = DESDE, hasta: date = ULTIMO_LIBRE) -> list[date]:
    return lunes_entre(desde, hasta)


def _referencia(vista: Vista, objetivo: tuple[str, str]) -> float:
    """El último precio conocido; de un ingreso, el medio de las últimas 52 semanas."""
    y = vista.de(*objetivo)
    con = y[np.isfinite(y)]
    if not len(con):
        raise DatosNoSirven(f"{objetivo} no tiene ninguna semana completa antes del {vista.origen}")
    return float(np.nanmean(y[-ANIO:])) if objetivo[0].startswith("ingreso") else float(con[-1])


def _revisa(q: np.ndarray, p: Pregunta) -> np.ndarray:
    """Un pronóstico con otra forma, sin número o con los cuantiles cruzados es un error del modelo, no algo que se acomode aquí."""
    forma = (len(p.objetivos), len(p.horizontes), len(p.niveles))
    if np.shape(q) != forma:
        raise DatosNoSirven(f"devolvió {np.shape(q)} y se esperaba {forma}")
    if not np.isfinite(q).all() or (q < 0).any():
        raise DatosNoSirven("devolvió un valor vacío o negativo")
    if (np.diff(q, axis=-1) < -1e-9 * np.abs(q[..., 1:])).any():
        raise DatosNoSirven("devolvió cuantiles cruzados: el de 5 % no puede pasar al de 95 %")
    return q


def corre(tabla: Tabla, origen: date, modelos: dict[str, Modelo], p: Pregunta) -> tuple[np.ndarray, np.ndarray, list[Falla]]:
    """Un lunes: (modelo, objetivo, horizonte, cuantil), la referencia de cada objetivo y lo que falló."""
    vista, fallas = tabla.vista(origen), []
    salen = np.full((len(modelos), len(p.objetivos), len(p.horizontes), len(p.niveles)), np.nan)
    for n, (nombre, modelo) in enumerate(modelos.items()):
        try:
            salen[n] = _revisa(modelo(vista, p), p)
        except (ValueError, ArithmeticError, np.linalg.LinAlgError) as exc:
            fallas.append(Falla(nombre, origen, f"{type(exc).__name__}: {exc}"))
    return salen, np.array([_referencia(vista, o) for o in p.objetivos]), fallas


def _varios(tabla: Tabla, fechas: list[date], modelos: dict[str, Modelo], p: Pregunta) -> list[tuple]:
    return [corre(tabla, o, modelos, p) for o in fechas]


def _reparte(tabla: Tabla, fechas: list[date], modelos: dict[str, Modelo], p: Pregunta, procesos: int) -> Iterator[tuple[date, tuple]]:
    """Las fechas salteadas entre los procesos: las últimas tienen más historia y tardan más."""
    partes = [fechas[n::procesos] for n in range(procesos)]
    with ProcessPoolExecutor(procesos, mp_context=get_context("spawn")) as grupo:
        for parte, hechas in zip(partes, grupo.map(_varios, *zip(*((tabla, x, modelos, p) for x in partes)))):
            yield from zip(parte, hechas)


def repite(tabla: Tabla, modelos: dict[str, Modelo], fechas: Sequence[date], p: Pregunta, procesos: int = 1) -> Corrida:
    """Todos los modelos en todas las fechas. Con más de un proceso, los modelos tienen que poder copiarse a otro."""
    fechas = list(fechas)
    hechas = dict(zip(fechas, _varios(tabla, fechas, modelos, p)) if procesos == 1 else _reparte(tabla, fechas, modelos, p, procesos))
    cuantiles, referencia, fallas = zip(*(hechas[o] for o in fechas))
    return Corrida(list(modelos), fechas, p, np.stack(cuantiles, axis=1), np.array(referencia), [f for fs in fallas for f in fs])


def promedia(c: Corrida, nombre: str, cuales: Sequence[str]) -> Corrida:
    """Suma a la corrida la media de los cuantiles de varios modelos, todos con el mismo peso: es difícil de superar (Wang y otros, 2023). Donde falta uno, falta."""
    q = c.cuantiles[[c.modelos.index(m) for m in cuales]].mean(0, keepdims=True)
    return c._replace(modelos=[*c.modelos, nombre], cuantiles=np.concatenate([c.cuantiles, q]))


# --- Poner notas -----------------------------------------------------------------------------------------------------------

def lo_que_paso(verdad: Vista, fechas: Sequence[date], p: Pregunta) -> np.ndarray:
    """(origen, objetivo, horizonte): el valor de la semana pronosticada, o ``nan`` si nunca se supo."""
    sale = np.full((len(fechas), len(p.objetivos), len(p.horizontes)), np.nan)
    for s, objetivo in enumerate(p.objetivos):
        historia = verdad.de(*objetivo)
        for o, fecha in enumerate(fechas):
            semanas = semana_de(fecha) - 1 - verdad.primera + np.array(p.horizontes)
            hay = semanas < len(historia)
            sale[o, s, hay] = historia[semanas[hay]]
    return sale


class Notas(NamedTuple):
    """(modelo, origen, objetivo, horizonte). Solo donde respondieron todos y se sabe lo que pasó; lo demás, ``nan``."""

    perdida: np.ndarray
    error: np.ndarray  # lo que se aparta el cuantil del medio, en partes de la referencia; con signo: más es quedarse corto
    en50: np.ndarray
    en80: np.ndarray
    en90: np.ndarray


def pon_notas(c: Corrida, tabla: Tabla) -> Notas:
    if tabla.uso is Uso.PUBLICAR:
        raise DatosNoSirven("una tabla para publicar no pone notas: dejaría ver el examen. Las notas salen con Uso.ELEGIR")
    y = lo_que_paso(tabla.verdad(), c.origenes, c.pregunta) / c.referencia[..., None]
    q = c.cuantiles / c.referencia[..., None, None]
    y = np.where(np.isfinite(y) & np.isfinite(q).all(axis=(0, -1)), y, np.nan)
    niveles = c.pregunta.niveles
    with np.errstate(invalid="ignore"):
        return Notas(notas.perdida(q, y, niveles), y - q[..., list(niveles).index(0.5)], *(notas.dentro(q, y, parte, niveles) for parte in (0.5, 0.8, 0.9)))


def media(x: np.ndarray, ejes) -> np.ndarray:
    """La media de lo que hay; ``nan`` donde no hay nada, sin avisos de numpy."""
    cuenta = np.isfinite(x).sum(ejes)
    return np.divide(np.nansum(x, ejes), cuenta, out=np.full(np.shape(cuenta), np.nan), where=cuenta > 0)


def por_lunes(x: np.ndarray) -> np.ndarray:
    """(modelo, origen): la media de objetivos y horizontes. Es lo que se remuestrea: lo que pasa una semana les pasa a todos juntos."""
    return media(x, (2, 3))


class Fila(NamedTuple):
    """Un modelo en la tabla de resultados, contra el mejor de los simples."""

    modelo: str
    perdida: float
    contra: str
    ventaja: Optional[notas.Ventaja]
    en50: float
    en80: float
    en90: float
    fallas: int


def el_mejor_simple(c: Corrida, n: Notas, simples: Sequence[str]) -> str:
    """El simple con menos pérdida en toda la prueba. Elegirlo después de ver las notas le da ventaja a él, no al modelo complejo."""
    if not np.isfinite(n.perdida).any():
        raise DatosNoSirven(f"ninguna semana tiene nota de todos los modelos: {len(c.fallas)} fallas, la primera {c.fallas[:1]}")
    return min(simples, key=lambda m: np.nanmean(n.perdida[c.modelos.index(m)]))


def resultados(c: Corrida, n: Notas, simples: Sequence[str]) -> list[Fila]:
    """Del mejor al peor. Están todos los que se probaron, también los que perdieron."""
    rival = el_mejor_simple(c, n, simples)
    lunes = por_lunes(n.perdida)

    def fila(k: int, m: str) -> Fila:
        v = None if m == rival else notas.ventaja(lunes[k], lunes[c.modelos.index(rival)])
        return Fila(m, float(np.nanmean(n.perdida[k])), rival, v, *(float(np.nanmean(x[k])) for x in (n.en50, n.en80, n.en90)), sum(f.modelo == m for f in c.fallas))

    return sorted((fila(k, m) for k, m in enumerate(c.modelos)), key=lambda f: f.perdida)


# --- Dejar constancia ------------------------------------------------------------------------------------------------------

DETALLE = ["modelo", "origen", "serie", "lugar", "horizonte", *(f"p{round(t * 100):02d}" for t in notas.CON_NOTA), "referencia", "real"]
INTENTOS = ["fecha", "quien", "pregunta", "modelo", "cambio", "origenes", "perdida", "vara"]


def detalle(c: Corrida, tabla: Tabla) -> Iterator[list]:
    """Una fila por modelo, lunes, objetivo y horizonte, con lo que pasó: basta para volver a sacar las notas con otro código."""
    y = lo_que_paso(tabla.verdad(), c.origenes, c.pregunta)
    cuales = [list(c.pregunta.niveles).index(t) for t in notas.CON_NOTA]
    for m, o, s, k in np.ndindex(c.cuantiles.shape[:4]):
        yield [c.modelos[m], c.origenes[o], *c.pregunta.objetivos[s], c.pregunta.horizontes[k], *(f"{x:.6g}" for x in c.cuantiles[m, o, s, k, cuales]),
               f"{c.referencia[o, s]:.6g}", f"{y[o, s, k]:.6g}"]


def guarda_detalle(ruta: Path, c: Corrida, tabla: Tabla) -> None:
    with open(ruta, "w", encoding="utf-8", newline="") as f:
        csv.writer(f).writerows([DETALLE, *detalle(c, tabla)])


def anota(ruta: Path, filas: Sequence[Fila], *, hoy: date, quien: str, pregunta: str, cambio: str, cuantos: int) -> None:
    """Suma al registro **cada** configuración con nota, también las que perdieron: la validación las cuenta."""
    nuevo = not ruta.exists()
    with open(ruta, "a", encoding="utf-8", newline="") as f:
        salida = csv.writer(f)
        if nuevo:
            salida.writerow(INTENTOS)
        salida.writerows([hoy, quien, pregunta, x.modelo, cambio, cuantos, f"{x.perdida:.6f}", x.contra] for x in filas)
