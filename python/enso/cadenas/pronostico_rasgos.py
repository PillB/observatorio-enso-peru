"""Lo que mira un modelo que aprende de muchos alimentos a la vez: una fila por alimento y semana, todo sin unidad y todo ya conocido esa semana.

Un modelo común para noventa alimentos solo tiene sentido si 10 % en el huevo y 10 % en el limón no son lo mismo: el huevo casi no se mueve. Por eso los
cambios se dividen entre lo que esa serie suele moverse en una semana (``escala``), medido solo con lo anterior.

**Desde dónde se cuenta** (``base``): un precio, desde su último día; un ingreso, desde la media de ocho semanas, porque su última semana trae mucho ruido y
las toneladas vuelven a su nivel de siempre.

Los tres juegos van uno dentro del otro: ``P`` la propia historia y la del mercado; ``PI`` suma la otra mitad (toneladas si se pronostica el precio mayorista, ese precio si
se pronostican las toneladas o lo que cuesta en el puesto); ``PIC`` suma lluvia, caminos y diésel (``pronostico_causas.py``). En las toneladas los tres ven además los
feriados de la semana que se pronostica: se conocen años antes.
"""

from __future__ import annotations

from datetime import date, timedelta
from functools import lru_cache
from typing import NamedTuple, Sequence

import numpy as np

from .pronostico_bases import ANIO, Historia, Pregunta, _de_la_epoca, historia_de
from .datos_feriados import feriados
from .pronostico_largo import CON_ARCHIVO, de_ley
from .pronostico_panel import DatosNoSirven, Vista, lunes_de

#: Cuántas semanas seguidas puede faltar una causa.
SIN_CAUSA = 4
#: Semanas con dato para que un alimento ayude a aprender.
HISTORIA = 104
#: Un alimento que en una semana normal se mueve menos que esto (fideos, aceite) no enseña nada sobre uno que sí.
SE_MUEVE = 0.01
#: Un cambio de más de estas veces lo normal se recorta al aprender: uno solo no decide el ajuste.
TOPE = 4.0
#: Los que cambian según cuántas semanas adelante se pronostica. Los demás son los mismos para las cuatro.
POR_HORIZONTE = ("epoca", "feriados", "fiestas")
OTRA = {"precio-mayor": "ingreso", "ingreso": "precio-mayor", "precio-consumidor": "precio-mayor"}


class Causa(NamedTuple):
    """Un indicador que podría empujar. ``por_alimento``: su lugar lleva el nombre del alimento (la lluvia de donde viene cada uno)."""

    serie: str
    lugar: str
    por_alimento: bool = False


class Aprende(NamedTuple):
    """Las filas de un horizonte que ya tienen respuesta."""

    x: np.ndarray
    z: np.ndarray
    semana: np.ndarray


class Filas(NamedTuple):
    """(alimento, semana) en los dos primeros ejes. Los objetivos van primero, en el orden de la pregunta."""

    alimentos: list[str]
    nombres: list[str]
    x: np.ndarray  # (alimento, semana, horizonte, rasgo)
    z: np.ndarray  # (alimento, semana, horizonte): lo que se movió desde la base, en veces lo normal. Lo que no se sabe, nan
    base: np.ndarray
    escala: np.ndarray


# --- Cuentas hacia atrás ---------------------------------------------------------------------------------------------------

def _antes(y: np.ndarray, n: int) -> np.ndarray:
    return np.concatenate([np.full((*y.shape[:-1], n), np.nan), y[..., :-n]], axis=-1)


def _media_movil(y: np.ndarray, n: int) -> np.ndarray:
    """La media de las ``n`` últimas semanas con dato, contando esta. Con menos de la mitad, nada."""
    hay = np.isfinite(y)
    suma, cuenta = (np.cumsum(np.concatenate([np.zeros((*y.shape[:-1], 1)), v], -1), -1) for v in (np.where(hay, y, 0.0), hay.astype(float)))
    desde = np.maximum(np.arange(y.shape[-1]) + 1 - n, 0)
    s, c = suma[..., 1:] - suma[..., desde], cuenta[..., 1:] - cuenta[..., desde]
    return np.divide(s, c, out=np.full(y.shape, np.nan), where=c >= n / 2)


def escala_de(y: np.ndarray) -> np.ndarray:
    """Cuánto cambia de una semana a la siguiente, en el último año. Sin contar la semana actual, que puede venir a medias."""
    d = np.abs(y - _antes(y, 1))
    return _antes(_media_movil(d, ANIO), 1) * 1.25  # en una normal, la desviación es 1,25 veces la media del valor absoluto


# --- Los grupos de rasgos --------------------------------------------------------------------------------------------------

def _de_si_misma(h: Historia, s: np.ndarray) -> dict[str, np.ndarray]:
    """Los cambios recientes y a qué distancia está de su nivel de 8, 26 y 52 semanas."""
    y, v = h.y, h.vista
    r = {"dia-semana": h.dia - v, "cambio-1": v - _antes(y, 1), "cambio-2": _antes(y, 1) - _antes(y, 2), "cambio-4": _antes(y, 2) - _antes(y, 4),
         "cambio-8": _antes(y, 4) - _antes(y, 8)}
    r.update({f"nivel-{n}": h.dia - _antes(_media_movil(y, n), 1) for n in (8, 26, 52)})
    return {n: x / s for n, x in r.items()}


def _nivel_de_otra(h: Historia, s: np.ndarray) -> dict[str, np.ndarray]:
    y, v = h.y, h.vista
    r = {"otra-dia": h.dia - v, "otra-1": v - _antes(y, 1), "otra-4": v - _antes(_media_movil(y, 4), 1), "otra-26": v - _antes(_media_movil(y, 26), 1), "otra-52": v - _antes(_media_movil(y, 52), 1)}
    return {n: x / s for n, x in r.items()}


def de_causa(y: np.ndarray, nombre: str) -> dict[str, np.ndarray]:
    """Lo de esta semana, y la media de las últimas 4 y 12, contra lo usual del último año. En veces lo que suele variar."""
    centro = _media_movil(y, ANIO)
    s = np.sqrt(_media_movil((y - centro) ** 2, ANIO))
    s = np.where(s > 0, s, np.nan)
    return {f"{nombre}-{n}": (_media_movil(y, n) - centro) / s for n in (1, 4, 12)}


def _junta(alimento: str, h: Historia) -> bool:
    d = np.abs(np.diff(h.y))
    return np.isfinite(d).sum() >= HISTORIA and np.nanmedian(d) >= SE_MUEVE


def _historia(vista: Vista, serie: str, lugar: str) -> Historia | None:
    try:
        return historia_de(vista, serie, lugar)
    except DatosNoSirven:
        return None


def _alimentos(vista: Vista, grupo: str, lugar: str, primero: Sequence[str]) -> dict[str, Historia]:
    """Los objetivos y todos los que se mueven y tienen historia. A un objetivo sin datos no se le busca reemplazo: se dice."""
    salen = {a: historia_de(vista, f"{grupo}.{a}", lugar) for a in primero}
    for serie, donde in vista.claves:
        nombre = serie.split(".")
        if donde == lugar and nombre[0] == grupo and len(nombre) == 2 and nombre[1] not in salen:
            h = _historia(vista, serie, lugar)
            if h is not None and _junta(nombre[1], h):
                salen[nombre[1]] = h
    return salen


def _epocas(h: Historia, s: np.ndarray, horizontes: Sequence[int]) -> np.ndarray:
    """(semana, horizonte): lo que esas semanas suelen cambiar cada año."""
    return np.stack([(_de_la_epoca(h, k) - h.vista) / s for k in horizontes], -1)


def _causa(vista: Vista, c: Causa, alimento: str, vacia: np.ndarray) -> np.ndarray:
    """De un alimento sin orígenes conocidos no se sabe si llovió: va vacía, no en cero."""
    clave = (c.serie, alimento if c.por_alimento else c.lugar)
    return vista.de(*clave) if clave in vista.claves else vacia


def con_causas(vista: Vista, p: Pregunta, causas: Sequence[Causa]) -> None:
    """Una causa que dejó de llegar detiene al modelo que la pide. Vacía pasaría por «lo de siempre», y se diría que no ayuda cuando no estaba."""
    vacia = np.full(len(vista.semanas), np.nan)
    for c in causas:
        for serie, _ in p.objetivos:
            if not np.isfinite(_causa(vista, c, serie.split(".")[1], vacia)[-SIN_CAUSA:]).any():
                raise DatosNoSirven(f"de «{c.serie}» para {serie} no hay nada en las últimas {SIN_CAUSA} semanas")


@lru_cache(maxsize=None)
def feriados_de(desde: date, semanas: int) -> np.ndarray:
    """(semana, 2): cuántos feriados trae, y si cae en ella Navidad o Año Nuevo."""
    salen, hasta = np.zeros((semanas, 2)), desde + timedelta(weeks=semanas, days=-1)
    for dia in de_ley(desde, hasta) | {f.fecha for f in feriados(max(desde, CON_ARCHIVO), hasta) if f.tipo == "feriado" and "PE" in f.lugares}:
        fila = salen[(dia - desde).days // 7]
        fila[0] += 1
        fila[1] = max(fila[1], float((dia.month, dia.day) in ((12, 25), (1, 1))))
    return salen


def _del_calendario(vista: Vista, semanas: int, horizontes: Sequence[int]) -> np.ndarray:
    """(semana, horizonte, 2): los de la semana que se pronostica."""
    todas = feriados_de(lunes_de(vista.primera), semanas + max(horizontes))
    return np.stack([todas[k:k + semanas] for k in horizontes], 1)


def _columnas(vista: Vista, alimento: str, h: Historia, s: np.ndarray, grupo: str, lugar: str, juego: str, causas: Sequence[Causa]) -> dict[str, np.ndarray]:
    r = _de_si_misma(h, s)
    if juego == "P":
        return r
    vacia = np.full(len(h.y), np.nan)
    otra = _historia(vista, f"{OTRA[grupo]}.{alimento}", lugar) or Historia(vacia, vacia, vacia)
    r.update(_nivel_de_otra(otra, escala_de(otra.y)))
    for c in causas if juego == "PIC" else ():
        r.update(de_causa(_causa(vista, c, alimento, vacia), c.serie))
    return r


def _del_mercado(x: np.ndarray, nombres: list[str]) -> np.ndarray:
    """La media de todos los alimentos esa semana: si todo sube a la vez, no es el limón."""
    v = x[..., [nombres.index("cambio-1"), nombres.index("nivel-8")]]
    cuenta = np.isfinite(v).sum(0)
    media = np.divide(np.nansum(v, 0), cuenta, out=np.full(cuenta.shape, np.nan), where=cuenta > 0)
    return np.broadcast_to(media, v.shape)


def _objetivo(h: Historia, base: np.ndarray, s: np.ndarray, horizontes: Sequence[int]) -> np.ndarray:
    adelante = np.stack([np.concatenate([h.y[k:], np.full(k, np.nan)]) for k in horizontes], -1)
    return (adelante - base[:, None]) / s[:, None]


def _grupo(p: Pregunta) -> tuple[str, str]:
    """El grupo y el lugar, comunes a todos los objetivos: un modelo aprende precios o toneladas, no las dos cosas a la vez."""
    (grupo,), (lugar,) = {o[0].split(".")[0] for o in p.objetivos}, {o[1] for o in p.objetivos}
    return grupo, lugar


def _base(h: Historia, grupo: str) -> np.ndarray:
    return h.dia if grupo.startswith("precio") else _media_movil(h.vista, 8)


def filas(vista: Vista, p: Pregunta, juego: str, causas: Sequence[Causa] = ()) -> Filas:
    """Todo lo que se puede aprender y, en la última semana, desde donde se pronostica."""
    grupo, lugar = _grupo(p)
    con_causas(vista, p, causas if juego == "PIC" else ())
    historias = _alimentos(vista, grupo, lugar, [o[0].split(".")[1] for o in p.objetivos])
    escala, base = (np.stack([de(h) for h in historias.values()]) for de in (lambda h: escala_de(h.y), lambda h: _base(h, grupo)))
    por = [_columnas(vista, a, h, s, grupo, lugar, juego, causas) for (a, h), s in zip(historias.items(), escala)]
    nombres = list(por[0])
    x = np.stack([np.stack(list(r.values()), -1) for r in por])
    x = np.concatenate([x, _del_mercado(x, nombres)], -1)
    epoca = np.stack([_epocas(h, s, p.horizontes) for h, s in zip(historias.values(), escala)])
    x = np.concatenate([np.broadcast_to(x[:, :, None, :], (*epoca.shape, x.shape[-1])), epoca[..., None]], -1)
    del_calendario = []
    if grupo == "ingreso":
        dias, del_calendario = _del_calendario(vista, x.shape[1], p.horizontes), ["feriados", "fiestas"]
        x = np.concatenate([x, np.broadcast_to(dias, (*epoca.shape, 2))], -1)
    z = np.stack([_objetivo(h, b, s, p.horizontes) for h, b, s in zip(historias.values(), base, escala)])
    # El nivel del índice cambia cada año al empalmarlo. Nada de aquí depende de él, salvo la última cifra de la cuenta: redondeada, un árbol no cambia de rama.
    return Filas(list(historias), [*nombres, "mercado-1", "mercado-8", "epoca", *del_calendario], np.round(x, 9), np.round(z, 9), base, escala)


def aprende(f: Filas, h: int) -> Aprende:
    """Las de todos los alimentos, con la respuesta recortada a ``TOPE``."""
    z = f.z[:, :, h]
    sirve = np.isfinite(z)
    return Aprende(f.x[:, :, h][sirve], np.clip(z[sirve], -TOPE, TOPE), np.broadcast_to(np.arange(z.shape[1]), z.shape)[sirve])


def desde_z(f: Filas, z: np.ndarray, objetivos: int) -> np.ndarray:
    """De (objetivo, horizonte, cuantil) en veces lo normal a la unidad de la serie."""
    base, escala = f.base[:objetivos, -1], f.escala[:objetivos, -1]
    if not (np.isfinite(base) & np.isfinite(escala)).all():
        raise DatosNoSirven(f"la última semana no tiene con qué partir: {[a for a, b in zip(f.alimentos, base * escala) if not np.isfinite(b)]}")
    return np.exp(base[:, None, None] + escala[:, None, None] * z)
