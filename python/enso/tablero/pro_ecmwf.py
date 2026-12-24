"""Probabilidad de lluvia del ECMWF (datos abiertos, ``enfo-ep``): solo el Perú y solo el día pluviométrico de Lima.

El ECMWF publica, por corrida, la probabilidad de que en 24 horas llueva 1, 5, 10, 20, 25, 50 y 100 mm o más
(``tpg1`` … ``tpg100``), en una grilla mundial de 0,25°. Cada mensaje GRIB pesa unos 300 KB; el índice dice dónde
empieza y cuánto mide cada uno, así que se piden por ``Range`` solo los que hacen falta.

Qué ventanas se usan: las que van de las 12z a las 12z, es decir de las 07:00 a las 07:00 de Lima, porque así mide el
día de lluvia el SENAMHI. Las corridas traen ventanas cada 12 horas y la mitad va de 00z a 00z: esas no se pueden
comparar con ninguna medición y se descartan (``dia_de_ventana``).

Licencia CC-BY-4.0 (https://www.ecmwf.int/en/forecasts/datasets/open-data). El archivo en línea guarda pocas corridas:
lo que no se archiva (``pro_archivo.py``) no se puede verificar después.
"""

from __future__ import annotations

import json
import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from typing import Callable, Iterable, Optional

import httpx

from ..fetch import UA

BASE = "https://data.ecmwf.int/forecasts"
#: Los umbrales que publica el ECMWF, en mm por 24 h.
UMBRALES = (1, 5, 10, 20, 25, 50, 100)
PARAMS = {f"tpg{u}": u for u in UMBRALES}
#: Cada corrida viene en dos archivos: hasta las 240 h y de ahí a las 360 h.
PARTES = ("240", "360")
#: Recuadro que se guarda: el Perú con un margen de más de una celda (lat norte, lat sur, lon oeste, lon este).
CAJA = (1.0, -19.5, -82.5, -67.5)
PASO = 0.25
LIMA = timezone(timedelta(hours=-5))
HILOS = 6
INTENTOS = 3


class EcmwfError(RuntimeError):
    """No se pudo leer una corrida: dice cuál, qué se esperaba y qué llegó."""


@dataclass(frozen=True)
class Mensaje:
    """Un mensaje GRIB por pedir: la probabilidad de un umbral en un día pluviométrico."""

    parte: str
    dia: date
    umbral: int
    paso: str
    inicio: int
    largo: int


def url(corrida: datetime, parte: str, extension: str) -> str:
    d, h = corrida.strftime("%Y%m%d"), corrida.strftime("%H")
    return f"{BASE}/{d}/{h}z/ifs/0p25/enfo/{d}{h}0000-{parte}h-enfo-ep.{extension}"


def dia_de_ventana(corrida: datetime, paso: str) -> Optional[date]:
    """El día de Lima en que empieza la ventana ``paso`` («36-60»), o ``None`` si no va de 07:00 a 07:00 de Lima."""
    desde, _, hasta = paso.partition("-")
    if not (desde.isdigit() and hasta.isdigit()) or int(hasta) - int(desde) != 24:
        return None
    inicio = (corrida + timedelta(hours=int(desde))).astimezone(LIMA)
    return inicio.date() if (inicio.hour, inicio.minute) == (7, 0) else None


def _mensaje(corrida: datetime, parte: str, fila: dict) -> Optional[Mensaje]:
    if fila.get("param") not in PARAMS:
        return None
    dicho = f"{fila.get('date')}{fila.get('time')}"
    if dicho != corrida.strftime("%Y%m%d%H%M"):
        raise EcmwfError(f"{url(corrida, parte, 'index')}: el índice dice corrida {dicho}, se pidió {corrida:%Y%m%d%H%M}")
    dia = dia_de_ventana(corrida, str(fila.get("step")))
    if dia is None:
        return None
    return Mensaje(parte, dia, PARAMS[fila["param"]], fila["step"], int(fila["_offset"]), int(fila["_length"]))


def leer_indice(corrida: datetime, parte: str, texto: str) -> list[Mensaje]:
    """Los mensajes útiles de un ``.index`` (una línea JSON por mensaje)."""
    filas = [json.loads(linea) for linea in texto.splitlines() if linea.strip()]
    return [m for fila in filas if (m := _mensaje(corrida, parte, fila)) is not None]


def comprobar(corrida: datetime, mensajes: list[Mensaje]) -> None:
    """Cada día trae los siete umbrales una vez: si falta uno, el índice cambió y no se adivina."""
    por_dia: dict[date, list[int]] = {}
    for m in mensajes:
        por_dia.setdefault(m.dia, []).append(m.umbral)
    malos = {str(d): sorted(us) for d, us in por_dia.items() if sorted(us) != list(UMBRALES)}
    if malos or len(por_dia) < 13:
        raise EcmwfError(f"corrida {corrida:%Y-%m-%dT%HZ}: {len(por_dia)} días (se esperaban 14) y umbrales incompletos "
                         f"en {malos or 'ninguno'}; ¿cambió el índice de {BASE}?")


# --- Decodificar --------------------------------------------------------------------------------------------------

def ejes() -> tuple[list[float], list[float]]:
    """Latitudes (de norte a sur) y longitudes (de oeste a este) del recorte, en grados."""
    norte, sur, oeste, este = CAJA
    return ([norte - i * PASO for i in range(round((norte - sur) / PASO) + 1)],
            [oeste + j * PASO for j in range(round((este - oeste) / PASO) + 1)])


def _origen(ec, g) -> tuple[int, int]:
    """Fila y columna del recorte en la grilla del mensaje, comprobando que la grilla es la que creemos."""
    claves = ("Ni", "Nj", "latitudeOfFirstGridPointInDegrees", "longitudeOfFirstGridPointInDegrees",
              "iDirectionIncrementInDegrees", "jDirectionIncrementInDegrees", "iScansNegatively", "jScansPositively", "units")
    dada = tuple(ec.codes_get(g, k) for k in claves)
    if dada != (1440, 721, 90.0, 180.0, PASO, PASO, 0, 0, "%"):
        raise EcmwfError(f"la grilla del ECMWF cambió: {dict(zip(claves, dada))}")
    return round((90.0 - CAJA[0]) / PASO), round((CAJA[2] + 180.0) / PASO)


def recortar(contenido: bytes, m: Mensaje, corrida: datetime):
    """El recorte del Perú de un mensaje, en % tal como lo da el ECMWF (fila 0 al norte, columna 0 al oeste)."""
    import eccodes as ec

    g = ec.codes_new_from_message(contenido)
    try:
        dicho = (ec.codes_get(g, "shortName"), ec.codes_get(g, "stepRange"), ec.codes_get(g, "dataDate"), ec.codes_get(g, "dataTime"))
        pedido = (f"tpg{m.umbral}", m.paso, int(corrida.strftime("%Y%m%d")), corrida.hour * 100)
        if dicho != pedido:
            raise EcmwfError(f"el mensaje bajado es {dicho} y se pidió {pedido}")
        fila, columna = _origen(ec, g)
        valores = ec.codes_get_values(g).reshape(721, 1440)
    finally:
        ec.codes_release(g)
    lats, lons = ejes()
    corte = valores[fila:fila + len(lats), columna:columna + len(lons)]
    if not (corte.min() >= 0 and corte.max() <= 100):
        raise EcmwfError(f"probabilidad fuera de 0 a 100 en {pedido}: de {corte.min()} a {corte.max()}")
    return corte


# --- Bajar --------------------------------------------------------------------------------------------------------

@dataclass
class Corrida:
    """Una corrida ya recortada: ``p[dia, umbral, fila, columna]`` en % entero.

    Entero y no con decimales: son 51 pronósticos, y con tan pocos una probabilidad de 50 % tiene un error de muestreo de
    unos 7 puntos. Lo que se guarda es exactamente lo que se publica, así que un pronóstico se rehace igual. Guardar
    décimas pesaba 405 KB por corrida en vez de 230 (medido con la corrida del 23-12-2026 12z).
    """

    corrida: datetime
    dias: list[date]
    p: object
    bytes_bajados: int = 0

    def valor(self, dia: date, umbral: int, fila: int, columna: int) -> float:
        """Probabilidad de 0 a 1."""
        return round(float(self.p[self.dias.index(dia), UMBRALES.index(umbral), fila, columna]) / 100, 2)


def _pide(cliente: httpx.Client, direccion: str, rango: Optional[tuple[int, int]] = None,
          espera: Callable[[float], None] = time.sleep) -> bytes:
    """GET con reintentos ante fallas pasajeras. Un rango exige 206 y el largo exacto: 200 sería el archivo entero."""
    cabeceras = {"Range": f"bytes={rango[0]}-{rango[0] + rango[1] - 1}"} if rango else {}
    fallo = ""
    for intento in range(INTENTOS):
        if intento:
            espera(2.0 ** intento)
        try:
            r = cliente.get(direccion, headers=cabeceras)
        except httpx.TransportError as e:
            fallo = repr(e)
            continue
        if r.status_code == (206 if rango else 200) and (rango is None or len(r.content) == rango[1]):
            return r.content
        fallo = f"HTTP {r.status_code}, {len(r.content)} bytes"
        if r.status_code in (401, 403, 404):
            break  # una negativa no se insiste
    raise EcmwfError(f"{direccion} {cabeceras.get('Range', '')}: {fallo}")


def cliente_http() -> httpx.Client:
    return httpx.Client(timeout=60, headers={"User-Agent": UA}, follow_redirects=False)


def bajar(corrida: datetime, cliente: httpx.Client) -> Corrida:
    """Baja y recorta una corrida entera. O llega completa o falla: nunca una corrida con huecos."""
    import numpy as np

    mensajes = [m for parte in PARTES
                for m in leer_indice(corrida, parte, _pide(cliente, url(corrida, parte, "index")).decode("utf-8"))]
    comprobar(corrida, mensajes)
    dias = sorted({m.dia for m in mensajes})
    lats, lons = ejes()
    p = np.zeros((len(dias), len(UMBRALES), len(lats), len(lons)), dtype="uint8")

    def uno(m: Mensaje) -> int:
        contenido = _pide(cliente, url(corrida, m.parte, "grib2"), (m.inicio, m.largo))
        p[dias.index(m.dia), UMBRALES.index(m.umbral)] = np.rint(recortar(contenido, m, corrida))
        return len(contenido)

    with ThreadPoolExecutor(HILOS) as hilos:
        total = sum(hilos.map(uno, mensajes))
    return Corrida(corrida, dias, p, total)


def candidatas(ahora: datetime, cuantas: int = 8) -> Iterable[datetime]:
    """Las corridas de 00z y 12z ya empezadas, de la más nueva a la más vieja."""
    t = ahora.astimezone(timezone.utc).replace(minute=0, second=0, microsecond=0)
    t -= timedelta(hours=t.hour % 12)
    return [t - timedelta(hours=12 * i) for i in range(cuantas)]
