"""Lo que se sabía en cada fecha: lee las tablas de datos y las entrega por semana, sin nada que se publicara después.

Es la guarda principal contra el error más común al probar un pronóstico: usar sin querer un dato del futuro. Un modelo nunca recibe
la ``Tabla`` completa, solo una ``Vista``: las filas con ``publicado`` antes de ese día, por semana de lunes a domingo.

El formato de los archivos (``serie,lugar,fecha,valor,publicado``) es el del plan del equipo. Una falta es una fila que no está, nunca un cero.

**El examen final está sellado.** Quien lee dice para qué (``Uso``). Para elegir modelos, lo que ocurrió desde ``SELLADO`` se descarta al leer y no se
puede pronosticar después del ``ULTIMO_LIBRE``. El examen lo abre solo quien valida, y al publicar no se ponen notas.
"""

from __future__ import annotations

import csv
import gzip
import math
from copy import copy
from datetime import date, timedelta
from enum import Enum
from pathlib import Path
from typing import Callable, Iterable, Optional, Sequence

import numpy as np

from .series import regla_de

COLUMNAS = ["serie", "lugar", "fecha", "valor", "publicado"]
#: El último lunes en que se puede probar un modelo para elegirlo. El examen empieza cuatro semanas después, y solo lo corre la validación.
ULTIMO_LIBRE = date(2023, 12, 25)
#: Lo que ocurrió desde aquí no se lee: la semana más lejana de aquel pronóstico, la cuarta, termina el día anterior.
SELLADO = ULTIMO_LIBRE + timedelta(weeks=4)
SEMANA = 7
#: El lunes 5 de enero de 1970: las semanas se cuentan desde ahí.
_LUNES = date(1970, 1, 5).toordinal()


class DatosNoSirven(ValueError):
    """Qué archivo o serie falla, qué se esperaba, qué llegó y qué hacer. Nunca se sigue con lo que quede."""


class Uso(Enum):
    ELEGIR = "elegir"
    EXAMEN = "examen"
    PUBLICAR = "publicar"


def semana_de(dia: date) -> int:
    return (dia.toordinal() - _LUNES) // SEMANA


def lunes_de(semana: int) -> date:
    return date.fromordinal(_LUNES + semana * SEMANA)


class Vista:
    """Lo que alguien podía saber el lunes ``origen``: por serie, una fila por semana ya terminada y una columna por día."""

    def __init__(self, origen: date, primera: int, cubos: dict[tuple[str, str], np.ndarray]):
        self.origen, self.primera, self._cubos = origen, primera, cubos
        self.semanas = np.arange(primera, primera + (len(next(iter(cubos.values()))) if cubos else 0))

    @property
    def claves(self) -> list[tuple[str, str]]:
        return list(self._cubos)

    def dias(self, serie: str, lugar: str) -> np.ndarray:
        """(semana, día), con ``nan`` donde no hubo dato. Es una copia: lo que haga un modelo no llega al siguiente."""
        if (serie, lugar) not in self._cubos:
            raise DatosNoSirven(f"la serie «{serie}» de «{lugar}» no tiene ningún dato publicado antes del {self.origen}; hay {len(self._cubos)} series")
        return self._cubos[serie, lugar].copy()

    def ultimo_dia(self, serie: str, lugar: str) -> date:
        """El último con dato, sea de una semana entera o no."""
        semana, dia = np.argwhere(np.isfinite(self.dias(serie, lugar)))[-1]
        return lunes_de(self.primera + int(semana)) + timedelta(days=int(dia))

    def atraso(self, serie: str, lugar: str) -> str:
        """Por qué no se puede partir de esa serie, o vacío. Un pronóstico que parte de un precio de hace dos semanas no es de esta semana, aunque salga."""
        if (serie, lugar) not in self._cubos:
            return f"de {serie} no se sabe nada"
        sabido = self.ultimo_dia(serie, lugar)
        return "" if sabido >= self.origen - timedelta(weeks=1) else f"lo último que se sabe de {serie} es del {sabido}: la fuente viene atrasada"

    def de(self, serie: str, lugar: str) -> np.ndarray:
        """La historia por semana, junta con la regla de su grupo (``series.py``)."""
        return regla_de(serie).junta(self.dias(serie, lugar), None)

    def dias_como_hoy(self, serie: str, lugar: str) -> np.ndarray:
        """Cada semana de la historia con los mismos días que hoy se conocen de la última.

        Un lunes todavía faltan los últimos días de la semana que terminó. Si un modelo aprende con semanas enteras y después recibe una a medias, sale a
        pronosticar con otra cosa que la que aprendió. Lo que se mira va con esto; lo que se quiere acertar, con ``de``. Si la última semana no alcanza el
        mínimo, no lleva número y se parte de la anterior: ahí no hay nada que recortar."""
        cubo = self.dias(serie, lugar)
        if np.isfinite(self.de(serie, lugar)[-1]):
            cubo[:, np.flatnonzero(np.isfinite(cubo[-1]))[-1] + 1:] = np.nan
        return cubo

    def como_hoy(self, serie: str, lugar: str) -> np.ndarray:
        return regla_de(serie).junta(self.dias_como_hoy(serie, lugar), self.dias(serie, lugar))


def _por_publicacion(f: tuple) -> tuple:
    return f[0], f[1], f[2], f[4]


def _que_sirven(filas: Iterable[tuple], uso: Uso) -> list[tuple]:
    """En orden de serie, lugar, fecha y publicación. Para elegir modelos, sin nada del examen sellado."""
    salen = sorted((f for f in filas if uso is not Uso.ELEGIR or f[2] < SELLADO), key=_por_publicacion)
    if not salen:
        raise DatosNoSirven("no quedó ninguna fila: revise la ruta de los datos y que alguna fecha sea anterior al examen sellado")
    return salen


class Tabla:
    """Las filas de uno o más archivos, con su fecha de publicación."""

    def __init__(self, filas: Iterable[tuple[str, str, date, float, date]], uso: Uso = Uso.ELEGIR):
        self.uso = uso
        ordenadas = _que_sirven(filas, uso)
        self.claves = sorted({(s, lugar) for s, lugar, *_ in ordenadas})
        numero = {c: n for n, c in enumerate(self.claves)}
        self.clave = np.array([numero[s, lugar] for s, lugar, *_ in ordenadas])
        self.dia = np.array([f[2].toordinal() for f in ordenadas])
        self.valor = np.array([f[3] for f in ordenadas], dtype=float)
        self.publicado = np.array([f[4].toordinal() for f in ordenadas])
        self.primera = int((self.dia.min() - _LUNES) // SEMANA)

    def _cubos(self, sirven: np.ndarray, hasta: int) -> dict[tuple[str, str], np.ndarray]:
        """Las filas elegidas, por serie, semana y día. De dos versiones de un mismo día queda la última publicada."""
        k, d = self.clave[sirven], self.dia[sirven] - _LUNES
        cubo = np.full((len(self.claves), hasta - self.primera, SEMANA), np.nan)
        # Van en orden de publicación dentro de cada día: la última que se escribe es la que vale.
        cubo[k, d // SEMANA - self.primera, d % SEMANA] = self.valor[sirven]
        return {self.claves[n]: cubo[n] for n in np.unique(k)}

    def vista(self, origen: date) -> Vista:
        """Lo que se sabía al empezar el lunes ``origen``: semanas terminadas y filas publicadas antes de ese día."""
        if origen.weekday():
            raise DatosNoSirven(f"un pronóstico se hace un lunes, y el {origen} no lo es")
        if self.uso is Uso.ELEGIR and origen > ULTIMO_LIBRE:
            raise DatosNoSirven(f"el {origen} es del examen sellado: para elegir modelos solo sirven los lunes hasta el {ULTIMO_LIBRE}")
        hasta, hoy = semana_de(origen), origen.toordinal()
        if hasta <= self.primera:
            raise DatosNoSirven(f"el {origen} es anterior a los datos, que empiezan el {lunes_de(self.primera)}")
        return Vista(origen, self.primera, self._cubos(np.flatnonzero((self.publicado < hoy) & (self.dia < hoy)), hasta))

    def solo_de(self, claves: Sequence[tuple[str, str]]) -> Tabla:
        """La misma tabla con esas series y nada más, para no cargar las otras donde no se miran."""
        otra, numero = copy(self), np.full(len(self.claves), -1)
        otra.claves = sorted(claves)
        numero[[self.claves.index(c) for c in otra.claves]] = np.arange(len(otra.claves))
        van = numero[self.clave] >= 0
        for columna in ("dia", "valor", "publicado"):
            setattr(otra, columna, getattr(self, columna)[van])
        otra.clave = numero[self.clave[van]]
        return otra

    def girada(self, cuales: Callable[[str, str], bool], pasos: int = 1) -> Tabla:
        """La misma tabla con cada una de esas series puesta donde iba otra de ellas. Si un modelo mejora igual con la de otro alimento, lo que le servía no era la suya."""
        suyas = [k for k, (serie, lugar) in enumerate(self.claves) if cuales(serie, lugar)]
        otra, donde = copy(self), np.arange(len(self.claves))
        donde[suyas] = np.roll(suyas, pasos)
        otra.clave = donde[self.clave]
        return otra

    def sabida(self, origen: date) -> Tabla:
        """La tabla que se tenía al empezar ese lunes, para poner las notas que se habrían puesto entonces."""
        hoy, otra = origen.toordinal(), copy(self)
        van = (self.publicado < hoy) & (self.dia < hoy)
        for columna in ("clave", "dia", "valor", "publicado"):
            setattr(otra, columna, getattr(self, columna)[van])
        return otra

    def verdad(self) -> Vista:
        """Todo, con su última versión: solo para poner notas. La última semana de cada serie no cuenta si todavía no llega su último día: a medias no es lo
        que pasó, y completarla sería ponerle nota a un pronóstico con otro."""
        fin = int((self.dia.max() - _LUNES) // SEMANA) + 1
        cubos = self._cubos(np.arange(len(self.dia)), fin)
        for (serie, _), cubo in cubos.items():
            if not np.isfinite(cubo[-1, regla_de(serie).cierra:]).any():
                cubo[-1] = np.nan
        return Vista(lunes_de(fin), self.primera, cubos)


# --- Leer los archivos -----------------------------------------------------------------------------------------------------

def _fila(ruta: Path, n: int, f: dict) -> tuple[str, str, date, float, date]:
    try:
        fecha, publicado, valor = date.fromisoformat(f["fecha"]), date.fromisoformat(f["publicado"]), float(f["valor"])
    except (TypeError, ValueError) as exc:
        raise DatosNoSirven(f"{ruta.name}, línea {n}: {exc}. Llegó {dict(f)}; se esperaban fechas AAAA-MM-DD y un número") from exc
    if not math.isfinite(valor):
        raise DatosNoSirven(f"{ruta.name}, línea {n}: el valor es {f['valor']}. Un dato que falta no lleva fila")
    if publicado < fecha:
        raise DatosNoSirven(f"{ruta.name}, línea {n}: dice publicado el {publicado}, antes de que ocurriera ({fecha}): dejaría ver el futuro")
    return f["serie"], f["lugar"], fecha, valor, publicado


#: Qué (serie, lugar) se quiere de un archivo que trae muchas más.
Sirve = Callable[[str, str], bool]


def _filas(ruta: Path, sirve: Sirve) -> list[tuple[str, str, date, float, date]]:
    abre = gzip.open if ruta.suffix == ".gz" else open
    with abre(ruta, "rt", encoding="utf-8", newline="") as f:
        lector = csv.DictReader(f)
        if lector.fieldnames != COLUMNAS:
            raise DatosNoSirven(f"{ruta.name}: columnas {lector.fieldnames}; se esperaban {COLUMNAS}")
        filas = [_fila(ruta, n, x) for n, x in enumerate(lector, start=2) if sirve(x["serie"], x["lugar"])]
    repetidas = len(filas) - len({(s, lugar, d, p) for s, lugar, d, _, p in filas})
    if repetidas:
        raise DatosNoSirven(f"{ruta.name}: {repetidas} filas repiten serie, lugar, fecha y publicado: no se sabe cuál vale")
    return filas


def solo(ruta: Path, series: set[str], lugar: Optional[str] = None) -> list[tuple[str, str, date, float, date]]:
    """Las filas de esas series, y de ese lugar si se dice. Tienen que estar todas."""
    filas = _filas(ruta, lambda s, donde: s in series and lugar in (None, donde))
    if faltan := sorted(series - {f[0] for f in filas}):
        raise DatosNoSirven(f"{ruta.name} no trae {', '.join(faltan)}{f' de «{lugar}»' if lugar else ''}")
    return filas


def lee(rutas: Sequence[Path], uso: Uso = Uso.ELEGIR, series: Optional[set[str]] = None) -> Tabla:
    """Junta los archivos en una tabla, para el ``uso`` que se diga. Con ``series``, solo esas, y cada archivo tiene que traerlas todas."""
    return Tabla([f for ruta in rutas for f in (_filas(Path(ruta), lambda *_: True) if series is None else solo(Path(ruta), series))], uso)


def lunes_entre(desde: date, hasta: date) -> list[date]:
    """Todos los lunes de ``desde`` a ``hasta``, los dos incluidos."""
    primero = desde + timedelta(days=(-desde.weekday()) % SEMANA)
    return [primero + timedelta(weeks=n) for n in range(max(0, (hasta - primero).days // SEMANA + 1))]
