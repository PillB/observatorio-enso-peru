"""Probabilidad de lluvia del ECMWF (datos abiertos, ``enfo-ep``): solo el Perú y solo el día pluviométrico de Lima.

El ECMWF publica, por corrida, la probabilidad de que en 24 horas llueva 1, 5, 10, 20, 25, 50 y 100 mm o más
(``tpg1`` … ``tpg100``), en una grilla mundial de 0,25°. Cada mensaje GRIB pesa unos 300 KB; el índice dice dónde
empieza y cuánto mide cada uno, así que se piden por ``Range`` solo los que hacen falta.

Qué ventanas se usan: las que van de las 12z a las 12z, es decir de las 07:00 a las 07:00 de Lima, porque así mide el
día de lluvia el SENAMHI. Las corridas traen ventanas cada 12 horas y la mitad va de 00z a 00z: esas no se pueden
comparar con ninguna medición y se descartan (``dia_de_ventana``).

Licencia CC-BY-4.0 (https://www.ecmwf.int/en/forecasts/datasets/open-data). El servidor del ECMWF guarda pocas corridas. La copia
que el propio ECMWF mantiene en Google Cloud trae los mismos archivos y el 28 de diciembre de 2026 tenía los de octubre de 2025:
se usa si el primero falla. Nadie promete cuánto los conserva, así que igual se archiva cada corrida (``pro_archivo.py``).
"""

from __future__ import annotations

import json
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from typing import Iterable, Optional

import httpx

from .pro_red import FuenteError, pide

BASE = "https://data.ecmwf.int/forecasts"
ESPEJO = "https://storage.googleapis.com/ecmwf-open-data"
#: En el orden en que se prueban. Los mismos archivos: a los dos se les exige la misma corrida, grilla y umbrales.
ORIGENES = (BASE, ESPEJO)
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


@dataclass(frozen=True)
class Mensaje:
    """Un mensaje GRIB por pedir: la probabilidad de un umbral en un día pluviométrico."""

    parte: str
    dia: date
    umbral: int
    paso: str
    inicio: int
    largo: int


def url(corrida: datetime, parte: str, extension: str, origen: str = BASE) -> str:
    d, h = corrida.strftime("%Y%m%d"), corrida.strftime("%H")
    return f"{origen}/{d}/{h}z/ifs/0p25/enfo/{d}{h}0000-{parte}h-enfo-ep.{extension}"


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
        raise FuenteError(f"{url(corrida, parte, 'index')}: el índice dice corrida {dicho}, se pidió {corrida:%Y%m%d%H%M}")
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
        raise FuenteError(f"corrida {corrida:%Y-%m-%dT%HZ}: {len(por_dia)} días (se esperaban 14) y umbrales incompletos "
                         f"en {malos or 'ninguno'}; ¿cambió el índice de {BASE}?")


# --- Decodificar --------------------------------------------------------------------------------------------------

def ejes(caja: tuple[float, float, float, float] = CAJA) -> tuple[list[float], list[float]]:
    """Latitudes (de norte a sur) y longitudes (de oeste a este) del recorte, en grados."""
    norte, sur, oeste, este = caja
    return ([norte - i * PASO for i in range(round((norte - sur) / PASO) + 1)],
            [oeste + j * PASO for j in range(round((este - oeste) / PASO) + 1)])


def _origen(ec, g, caja: tuple[float, float, float, float]) -> tuple[int, int]:
    """Fila y columna del recorte en la grilla del mensaje, comprobando que la grilla es la que creemos."""
    claves = ("Ni", "Nj", "latitudeOfFirstGridPointInDegrees", "longitudeOfFirstGridPointInDegrees",
              "iDirectionIncrementInDegrees", "jDirectionIncrementInDegrees", "iScansNegatively", "jScansPositively", "units")
    dada = tuple(ec.codes_get(g, k) for k in claves)
    if dada != (1440, 721, 90.0, 180.0, PASO, PASO, 0, 0, "%"):
        raise FuenteError(f"la grilla del ECMWF cambió: {dict(zip(claves, dada))}")
    return round((90.0 - caja[0]) / PASO), round((caja[2] + 180.0) / PASO)


def recortar(contenido: bytes, m: Mensaje, corrida: datetime, caja: tuple[float, float, float, float] = CAJA):
    """El recorte de un mensaje (el Perú, si no se pide otro), en % tal como lo da el ECMWF (fila 0 al norte, columna 0 al oeste)."""
    import eccodes as ec

    g = ec.codes_new_from_message(contenido)
    try:
        dicho = (ec.codes_get(g, "shortName"), ec.codes_get(g, "stepRange"), ec.codes_get(g, "dataDate"), ec.codes_get(g, "dataTime"))
        pedido = (f"tpg{m.umbral}", m.paso, int(corrida.strftime("%Y%m%d")), corrida.hour * 100)
        if dicho != pedido:
            raise FuenteError(f"el mensaje bajado es {dicho} y se pidió {pedido}")
        fila, columna = _origen(ec, g, caja)
        valores = ec.codes_get_values(g).reshape(721, 1440)
    finally:
        ec.codes_release(g)
    lats, lons = ejes(caja)
    corte = valores[fila:fila + len(lats), columna:columna + len(lons)]
    if not (corte.min() >= 0 and corte.max() <= 100):
        raise FuenteError(f"probabilidad fuera de 0 a 100 en {pedido}: de {corte.min()} a {corte.max()}")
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


def bajar(corrida: datetime, cliente: httpx.Client) -> Corrida:
    """Una corrida del ECMWF o, si no la entrega completa, de su copia. Si fallan las dos, dice por qué cada una."""
    fallas = []
    for origen in ORIGENES:
        try:
            return _de(origen, corrida, cliente)
        except (FuenteError, ValueError, KeyError) as e:  # un índice que no es JSON o al que le falta un campo también es una falla del origen
            fallas.append(f"{origen}: {e!r}")
    raise FuenteError(" | ".join(fallas))


def _de(origen: str, corrida: datetime, cliente: httpx.Client) -> Corrida:
    """Baja y recorta una corrida entera. O llega completa o falla: nunca una corrida con huecos."""
    import numpy as np

    mensajes = [m for parte in PARTES
                for m in leer_indice(corrida, parte, pide(cliente, url(corrida, parte, "index", origen)).decode("utf-8"))]
    comprobar(corrida, mensajes)
    dias = sorted({m.dia for m in mensajes})
    lats, lons = ejes()
    p = np.zeros((len(dias), len(UMBRALES), len(lats), len(lons)), dtype="uint8")

    def uno(m: Mensaje) -> int:
        contenido = pide(cliente, url(corrida, m.parte, "grib2", origen), (m.inicio, m.largo))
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
