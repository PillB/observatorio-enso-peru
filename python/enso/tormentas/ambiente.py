"""Qué modelos del tiempo se consultan, cuál es la corrida que toca y dónde queda guardada mientras sirve.

Cada corrida dura 6 horas y el cálculo se repite cada 15 minutos: se baja una vez y el recorte (unos 100 KB) queda en la
rama de datos. Así no se pide 30 veces lo mismo a la fuente y una caída de una hora no se nota.

Cada modelo está en dos servidores con los mismos archivos. La primera copia es la de siempre; la segunda se pide solo si la primera no
entrega entera la corrida que toca, y siempre esa misma corrida: una entera de un lado o entera del otro, nunca mezclada. Solo si ninguna
de las dos la da se sigue con la corrida anterior, y el documento lo dice.
"""

from __future__ import annotations

import contextlib
import io
import threading
import time
from dataclasses import dataclass, replace
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Callable, Optional

import numpy as np

from .. import disco
from ..tablero.pro_red import FuenteError
from . import ecmwf, gfs
from .intentos import Basta, motivo

CADA = timedelta(hours=6)
#: Corridas de cada modelo que se conservan.
CONSERVA = 3
#: Lo que contesta un servidor cuando pide ir más despacio.
ESPERE = (429, 503)
#: A la segunda copia se le hacen dos pedidos a la vez y, si pide esperar, se espera esto antes de insistir (o lo que ella diga).
A_LA_VEZ, PAUSA_S = 2, 5.0
#: Lo más que la segunda copia de un modelo puede demorar una vuelta. Lo normal son unos segundos; la vuelta entera tiene 8 minutos.
PLAZO_S = 120.0
#: Un pedido que pasa esto sin recibir nada se corta. Con sus tres intentos son 66 segundos: si las dos copias se cuelgan, 132 por modelo.
CALLADO_S = 20.0


@dataclass(frozen=True)
class Copia:
    """Un servidor con los archivos de un modelo. Lo que sigue a ``base`` en la dirección es igual en todas."""

    nombre: str
    base: str


@dataclass(frozen=True)
class Fuente:
    """``demora``: cuánto después de su hora ya está publicada. ``maximo``: con más edad no alcanza hasta la última ventana. ``copias``: en el
    orden en que se prueban; ``bajar`` arma las direcciones de la primera."""

    texto: str
    demora: timedelta
    maximo: timedelta
    bajar: Callable[[datetime, gfs.TraeRango], object]
    clase: type
    copias: tuple[Copia, ...]

    def corrida_para(self, emision: datetime) -> datetime:
        """La corrida más nueva que ya estaba publicada a la hora de emitir."""
        t = (emision - self.demora).astimezone(timezone.utc)
        return t.replace(hour=t.hour - t.hour % 6, minute=0, second=0, microsecond=0)


FUENTES = {
    "gfs": Fuente("NOAA, GFS 0,25°", gfs.DEMORA, gfs.MAXIMO, gfs.bajar, gfs.Ambiente,
                  (Copia("Amazon", gfs.BASE), Copia("Google", "https://storage.googleapis.com/global-forecast-system"))),
    "ec": Fuente("ECMWF, IFS 0,25°", ecmwf.DEMORA, ecmwf.MAXIMO, ecmwf.bajar, ecmwf.Ambiente,
                 (Copia("Google", ecmwf.BASE), Copia("Amazon", "https://ecmwf-forecasts.s3.eu-central-1.amazonaws.com"))),
}

Trae = Callable[[str, datetime], object]


class Servidor:
    """La red, para una copia: al que dejó un pedido sin contestar, con sus reintentos, no se le pide nada más en la vuelta. Los que ya iban a la
    vez se cortan a la vez; los que faltan no vuelven a esperar."""

    def __init__(self, red: gfs.TraeRango):
        self._red, self._callado = red, False

    def trae(self, direccion: str, tramo: Optional[tuple[int, int]]) -> bytes:
        if self._callado:
            raise FuenteError(f"{direccion}: no se pidió, porque ese servidor ya había dejado un pedido sin contestar")
        try:
            return self._red(direccion, tramo)
        except FuenteError as e:
            self._callado = self._callado or e.estado is None
            raise


class ConPausas:
    """La red, para una segunda copia: pocos pedidos a la vez y, si contesta que espere, se espera y se insiste hasta que se acabe el plazo. El
    plazo es uno para todo lo que se le pida en la vuelta."""

    def __init__(self, red: gfs.TraeRango, duerme: Callable[[float], None], reloj: Callable[[], float]):
        self._red, self._duerme, self._reloj = red, duerme, reloj
        self._turno, self._primero, self._hasta = threading.Semaphore(A_LA_VEZ), threading.Lock(), None

    def _queda(self) -> float:
        with self._primero:
            if self._hasta is None:
                self._hasta = self._reloj() + PLAZO_S
        return self._hasta - self._reloj()

    def trae(self, direccion: str, tramo: Optional[tuple[int, int]]) -> bytes:
        with self._turno:
            while True:
                if self._queda() <= 0:
                    raise FuenteError(f"{direccion}: se acabaron los {PLAZO_S:.0f} segundos para la segunda copia")
                try:
                    return self._red(direccion, tramo)
                except FuenteError as e:
                    pausa = max(PAUSA_S, e.pausa or 0)
                    if e.estado not in ESPERE or pausa >= self._queda():
                        raise
                self._duerme(pausa)


def _desde(copia: Copia, primera: Copia, red: gfs.TraeRango) -> gfs.TraeRango:
    """La red que pide a ``copia`` lo que ``bajar`` pide a la primera."""
    return lambda direccion, tramo: red(copia.base + direccion.removeprefix(primera.base), tramo)


def _de_alguna_copia(fuente: Fuente, corrida: datetime, redes: list[gfs.TraeRango], avisa: Callable[[str], None]):
    """La corrida entera de la primera copia que la dé. ``redes``: la de cada copia. Falla con lo que dijo cada una."""
    primera = fuente.copias[0]
    dichos = []
    for copia, por in zip(fuente.copias, redes):
        try:
            a = replace(fuente.bajar(corrida, _desde(copia, primera, por)), copia=copia.nombre)
        except Basta:
            raise
        except Exception as e:  # noqa: BLE001 — un índice que llega como página o un GRIB cortado fallan cada uno a su modo
            dichos.append(f"copia de {copia.nombre}: {motivo(e)}")
        else:
            if dichos:
                avisa(f"{fuente.texto}, corrida {corrida:%d/%m %HZ}: se usó la copia de {copia.nombre}, porque no sirvió la primera ({dichos[0]})")
            return a
    raise FuenteError("; ".join(dichos))


def abrir(ruta: Path, nombre: str, corrida: datetime):
    """``copia``: de cuál se bajó. Si no hay nota al lado, de la primera, que era la única cuando no había notas."""
    fuente, nota = FUENTES[nombre], _nota(ruta)
    copia = nota.read_text("utf-8") if nota.exists() else fuente.copias[0].nombre
    with np.load(ruta, allow_pickle=False) as z:
        return fuente.clase(corrida, {k: z[k] for k in z.files}, copia)


def _nota(ruta: Path) -> Path:
    """Va en un archivo aparte: dentro del ``.npz``, una versión anterior del programa la leería como un campo más y no podría calcular."""
    return ruta.with_suffix(".copia")


def _guarda(destino: Path, a, primera: Copia) -> None:
    """La nota va antes que los datos: si se corta entre las dos cosas, se baja otra vez."""
    if a.copia == primera.nombre:
        _nota(destino).unlink(missing_ok=True)
    else:
        disco.escribe(_nota(destino), a.copia.encode("utf-8"))
    buf = io.BytesIO()
    np.savez_compressed(buf, **a.campos)
    disco.escribe(destino, buf.getvalue())
    for vieja in sorted(destino.parent.glob("*.npz"))[:-CONSERVA]:
        vieja.unlink()
        _nota(vieja).unlink(missing_ok=True)


def guardado(carpeta: Path, red: gfs.TraeRango, avisa: Callable[[str], None] = lambda _: None, duerme: Callable[[float], None] = time.sleep,
             reloj: Callable[[], float] = time.monotonic) -> Trae:
    """Trae una corrida: del disco si ya se bajó; si no, de la red, y la guarda y borra las más viejas de ese modelo."""
    redes = {nombre: [Servidor(red).trae, ConPausas(Servidor(red).trae, duerme, reloj).trae] for nombre in FUENTES}

    def trae(nombre: str, corrida: datetime):
        destino, fuente = carpeta / "ambiente" / nombre / f"{corrida:%Y%m%d%H}.npz", FUENTES[nombre]
        with contextlib.suppress(Exception):  # no está, o quedó dañado (zlib, zip, numpy: cada daño falla distinto): se baja otra vez
            return abrir(destino, nombre, corrida)
        a = _de_alguna_copia(fuente, corrida, redes[nombre], avisa)
        _guarda(destino, a, fuente.copias[0])
        return a
    return trae


def reciente(nombre: str, emision: datetime, trae: Trae, avisa: Callable[[str], None]) -> Optional[object]:
    """La corrida que toca o, si no se puede leer, la anterior. ``None`` si ninguna sirve; siempre se dice por qué."""
    fuente = FUENTES[nombre]
    corrida = fuente.corrida_para(emision)
    while emision - corrida <= fuente.maximo:
        try:
            return trae(nombre, corrida)
        except Basta:
            raise
        except Exception as e:  # noqa: BLE001 — un índice que llega como página o un GRIB cortado fallan cada uno a su modo
            avisa(f"{fuente.texto}, corrida {corrida:%d/%m %HZ}, no sirve: {motivo(e)}")
        corrida -= CADA
    return None


def ficha(nombre: str, a: Optional[object], emision: datetime) -> dict:
    """Lo que el documento dice de un modelo: su corrida y de qué copia salió. ``tocaba`` va solo si la corrida que ya debía estar publicada no
    llegó de ninguna copia: es la que falta."""
    fuente = FUENTES[nombre]
    toca = fuente.corrida_para(emision)
    dicho = {"fuente": fuente.texto, "corrida": a and a.corrida}
    return dicho | ({"copia": a.copia} if a else {}) | ({} if a and a.corrida == toca else {"tocaba": toca})


def recientes(emision: datetime, trae: Trae, avisa: Callable[[str], None]) -> dict[str, object]:
    """Los modelos que llegaron. El cálculo tiene un ajuste para cada combinación, también para ninguno."""
    hay = {nombre: reciente(nombre, emision, trae, avisa) for nombre in FUENTES}
    return {nombre: a for nombre, a in hay.items() if a is not None}
