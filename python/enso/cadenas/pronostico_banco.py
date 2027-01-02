"""El banco de pruebas: repite cada pronóstico como si se hubiera hecho en su fecha y le pone nota con lo que pasó después.

``corre`` es la única entrada: recibe la tabla completa, corta por su cuenta lo que se sabía ese lunes y pregunta a todos los modelos lo mismo. Un modelo que
falla queda anotado con su motivo y ese lunes lleva el pronóstico del rival, como pasaría en la vida real. Quitar la fecha la quitaría para todos, y las
difíciles se irían primero.

Las reglas del examen son de la validación (protocolo del equipo): los modelos se eligen con los lunes de 2022 y 2023, y lo posterior está sellado.
"""

from __future__ import annotations

import csv
from concurrent.futures import ProcessPoolExecutor
from datetime import date, datetime, timezone
from multiprocessing import get_context
from pathlib import Path
from typing import Collection, Iterator, NamedTuple, Optional, Sequence
from uuid import uuid4

import numpy as np

from . import pronostico_notas as notas
from .pronostico_bases import Modelo, Pregunta
from .pronostico_panel import ULTIMO_LIBRE, DatosNoSirven, Tabla, Uso, Vista, lunes_entre, semana_de

#: El primer lunes con nota. Antes hay tres años para aprender.
DESDE = date(2022, 1, 3)
#: Los de este medio año anterior también se pronostican, sin nota: sus errores dicen cuánto ensanchar los primeros rangos (``pronostico_rango.py``).
PREVIO = date(2021, 7, 5)
#: El simple con menos pérdida en 2022 y 2023, fijado por la validación antes del examen (protocolo, sección 3).
RIVAL = {"precio-mayor": "ultimo-dia", "ingreso": "arima"}
#: Lo que se agrega al nombre de un modelo cuando su rango se corrige solo (``pronostico_rango.py``).
CORRIGE = "+corrige"
#: Lo mismo, con un ancho para cada alimento.
PROPIO = "+propio"
#: El que mira también cuánto saltó ya el precio (``pronostico_rango_salto.py``).
SALTO = "+salto"
#: Un modelo que falla en más lunes que esta parte no se aprueba.
FALLAS = 0.05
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


def origenes(desde: date = PREVIO, hasta: date = ULTIMO_LIBRE) -> list[date]:
    return lunes_entre(desde, hasta)


def referencia(vista: Vista, objetivo: tuple[str, str]) -> float:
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
    return salen, np.array([referencia(vista, o) for o in p.objetivos]), fallas


def sin_los_que_faltan(c: Corrida, tabla: Tabla, origen: date, modelos: dict[str, Modelo], faltan: Collection[str]) -> Corrida:
    """Ese lunes otra vez, sin las series que ``faltan``, para los modelos que callaron. De ellas no queda número, y los demás alimentos no se pierden."""
    callaron = [f.modelo for f in c.fallas if f.origen == origen]
    hay = [k for k, (serie, _) in enumerate(c.pregunta.objetivos) if serie not in faltan]
    q, _, fallas = corre(tabla, origen, {m: modelos[m] for m in callaron}, c.pregunta._replace(objetivos=tuple(c.pregunta.objetivos[k] for k in hay)))
    salen = c.cuantiles.copy()
    salen[np.ix_([c.modelos.index(m) for m in callaron], [c.origenes.index(origen)], hay)] = q[:, None]
    return c._replace(cuantiles=salen, fallas=[*(f for f in c.fallas if f.origen != origen), *fallas])


def solo(c: Corrida, modelos: Sequence[str], series: Collection[str]) -> Corrida:
    """Esos modelos y esos alimentos."""
    hay = [k for k, (serie, _) in enumerate(c.pregunta.objetivos) if serie in series]
    return c._replace(modelos=list(modelos), pregunta=c.pregunta._replace(objetivos=tuple(c.pregunta.objetivos[k] for k in hay)),
                      cuantiles=c.cuantiles[np.ix_([c.modelos.index(m) for m in modelos], range(len(c.origenes)), hay)], referencia=c.referencia[:, hay])


def _varios(tabla: Tabla, fechas: list[date], modelos: dict[str, Modelo], p: Pregunta) -> list[tuple]:
    return [corre(tabla, o, modelos, p) for o in fechas]


def _reparte(tabla: Tabla, fechas: list[date], modelos: dict[str, Modelo], p: Pregunta, procesos: int) -> Iterator[tuple[date, tuple]]:
    """A cada proceso, fechas seguidas: lo que un modelo aprende sirve para varias."""
    largo = -(-len(fechas) // procesos)
    partes = [fechas[n:n + largo] for n in range(0, len(fechas), largo)]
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
    """Suma a la corrida la media de los cuantiles de varios modelos, todos con el mismo peso: es difícil de superar (Wang y otros, 2023). Donde falta uno, falta, y se cuenta."""
    q = c.cuantiles[[c.modelos.index(m) for m in cuales]].mean(0, keepdims=True)
    sin = {f.origen: Falla(nombre, f.origen, f"le falta {f.modelo}: {f.motivo}") for f in reversed(c.fallas) if f.modelo in cuales}
    return c._replace(modelos=[*c.modelos, nombre], cuantiles=np.concatenate([c.cuantiles, q]), fallas=[*c.fallas, *sin.values()])


def une(*corridas: Corrida) -> Corrida:
    """Varias corridas de los mismos lunes y la misma pregunta: un modelo lento se corre aparte."""
    una = corridas[0]
    for c in corridas[1:]:
        if c.origenes != una.origenes or c.pregunta != una.pregunta or not np.array_equal(c.referencia, una.referencia):
            raise DatosNoSirven(f"{c.modelos} no se puede comparar con {una.modelos}: cambian los lunes, la pregunta o los datos")
    return una._replace(modelos=[m for c in corridas for m in c.modelos], cuantiles=np.concatenate([c.cuantiles for c in corridas]), fallas=[f for c in corridas for f in c.fallas])


def suple(c: Corrida, rival: str) -> Corrida:
    """Donde un modelo no respondió va el pronóstico del rival. La falla sigue contada."""
    de_rival = c.cuantiles[c.modelos.index(rival)]
    if not np.isfinite(de_rival).all():
        raise DatosNoSirven(f"el rival «{rival}» tampoco respondió: {[f for f in c.fallas if f.modelo == rival][:1]}")
    return c._replace(cuantiles=np.where(np.isfinite(c.cuantiles), c.cuantiles, de_rival))


def desde(c: Corrida, primero: date = DESDE) -> Corrida:
    """Solo los lunes con nota."""
    return _de_lunes(c, [o for o in c.origenes if o >= primero])


def con_todos(c: Corrida) -> Corrida:
    """Solo los lunes en que respondieron todos los modelos."""
    return _de_lunes(c, sorted({*c.origenes} - {f.origen for f in c.fallas}))


def _de_lunes(c: Corrida, lunes: list[date]) -> Corrida:
    van = np.isin(c.origenes, lunes)
    return c._replace(origenes=lunes, cuantiles=c.cuantiles[:, van], referencia=c.referencia[van], fallas=[f for f in c.fallas if f.origen in lunes])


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
    """(modelo, origen, objetivo, horizonte). Donde no se sabe lo que pasó, ``nan``."""

    perdida: np.ndarray
    error: np.ndarray  # lo que se aparta el cuantil del medio, en partes de la referencia; con signo: más es quedarse corto
    en50: np.ndarray
    en80: np.ndarray
    en90: np.ndarray


def pon_notas(c: Corrida, tabla: Tabla) -> Notas:
    if tabla.uso is Uso.PUBLICAR:
        raise DatosNoSirven("una tabla para publicar no pone notas: dejaría ver el examen. Las notas salen con Uso.ELEGIR")
    if not np.isfinite(c.cuantiles).all():
        raise DatosNoSirven("hay modelos que no respondieron en algún lunes: pase antes la corrida por suple()")
    y = lo_que_paso(tabla.verdad(), c.origenes, c.pregunta) / c.referencia[..., None]
    q = c.cuantiles / c.referencia[..., None, None]
    niveles = c.pregunta.niveles
    with np.errstate(invalid="ignore"):
        return Notas(notas.perdida(q, y, niveles), y - q[..., list(niveles).index(0.5)], *(notas.dentro(q, y, parte, niveles) for parte in (0.5, 0.8, 0.9)))


def por_lunes(x: np.ndarray) -> np.ndarray:
    """(modelo, origen): la media de objetivos y horizontes. Es lo que se remuestrea: lo que pasa una semana les pasa a todos juntos."""
    return notas.media(x, (2, 3))


class Fila(NamedTuple):
    """Un modelo en la tabla de resultados, contra el rival fijado."""

    modelo: str
    perdida: float
    contra: str
    ventaja: Optional[notas.Ventaja]
    en50: float
    en80: float
    en90: float
    casos: int
    fallas: int


class Registro(NamedTuple):
    """La carpeta donde se anota cada intento, quién lo hizo y qué cambió. No se puede ver una nota sin dejarla escrita."""

    carpeta: Path
    quien: str
    pregunta: str
    cambio: str


def _contra(c: Corrida, modelo: str, rival: str) -> str:
    """Un modelo con el rango corregido se mide con el rival corregido igual: si no, ganaría algo que no es suyo."""
    igual = next((rival + como for como in (CORRIGE, PROPIO) if modelo.endswith(como)), rival)
    return igual if igual in c.modelos else rival


def resultados(c: Corrida, tabla: Tabla, rival: str, registro: Registro) -> list[Fila]:
    """Del mejor al peor, y todos al registro: también los que perdieron."""
    n = pon_notas(c, tabla)
    lunes, casos = por_lunes(n.perdida), int(np.isfinite(n.perdida[0]).sum())

    def fila(k: int, m: str) -> Fila:
        contra = _contra(c, m, rival)
        v = None if m == contra else notas.ventaja(lunes[k], lunes[c.modelos.index(contra)])
        return Fila(m, float(np.nanmean(n.perdida[k])), contra, v, *(float(np.nanmean(x[k])) for x in (n.en50, n.en80, n.en90)), casos, sum(f.modelo == m for f in c.fallas))

    filas = sorted((fila(k, m) for k, m in enumerate(c.modelos)), key=lambda f: f.perdida)
    _anota(registro, filas, len(c.origenes))
    return filas


def muestra(filas: Sequence[Fila]) -> str:
    """Una línea por modelo, del mejor al peor."""
    def ventaja(f: Fila) -> str:
        return "el rival" if f.ventaja is None else f"{100 * f.ventaja.valor:+.1f} % [{100 * f.ventaja.li95:+.1f}, {100 * f.ventaja.ls95:+.1f}]"

    return "\n".join(f"{f.modelo:22s} {f.perdida:.5f}  {ventaja(f):26s} en 50/80/90: {f.en50:.3f} {f.en80:.3f} {f.en90:.3f}  fallas {f.fallas}" for f in filas)


# --- Dejar constancia ------------------------------------------------------------------------------------------------------

DETALLE = ["modelo", "origen", "serie", "lugar", "horizonte", *(f"p{round(t * 100):02d}" for t in notas.CON_NOTA), "referencia", "real"]
INTENTOS = ["fecha", "quien", "pregunta", "modelo", "cambio", "origenes", "perdida", "vara", "casos", "fallas"]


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


def _anota(r: Registro, filas: Sequence[Fila], cuantos: int) -> Path:
    """**Cada** configuración con nota, en un archivo nuevo por corrida. Nunca se vuelve a escribir uno que ya está: la carpeta es compartida, y dos que
    escriben a la vez el mismo archivo pierden filas."""
    r.carpeta.mkdir(parents=True, exist_ok=True)
    ruta = r.carpeta / f"{datetime.now(timezone.utc):%Y%m%dT%H%M%S}-{uuid4().hex[:12]}.csv"
    with open(ruta, "x", encoding="utf-8", newline="") as f:
        salida = csv.writer(f)
        salida.writerow(INTENTOS)
        salida.writerows([date.today(), r.quien, r.pregunta, x.modelo, r.cambio, cuantos, f"{x.perdida:.6f}", x.contra, x.casos, x.fallas] for x in filas)
    return ruta


def intentos(carpeta: Path) -> list[dict]:
    """Todos los de la carpeta, del más antiguo al más nuevo."""
    return [fila for ruta in sorted(carpeta.glob("*.csv")) for fila in csv.DictReader(open(ruta, encoding="utf-8", newline=""))]
