"""Cuánta tierra ve inundada el radar del satélite Sentinel-1 en Piura: el producto GFM (Global Flood Monitoring) de Copernicus.

El radar atraviesa las nubes. Pasa por ahí a las 6 de la mañana, más o menos cada 6 días, y Copernicus publica dónde ve agua que
normalmente no está. Cada corrida mira si hay una pasada nueva; solo entonces baja las imágenes (20 MB, unos 8 segundos) y las mide.

* **Es un mínimo.** En casi tres cuartas partes de Piura el radar no puede saber si hay inundación: ciudades, arena seca, cerros y
  vegetación densa. La ciudad de Piura está entre ellas.
* **No da la altura del agua**, ni dice si ya bajó: es lo que había a la hora de la pasada.
* **Solo Piura.** En los demás departamentos lo que marca con lluvias no se distingue de lo que marca en meses secos.
* **Solo las pasadas de la madrugada.** Las de la noche confunden el desierto con agua: en meses secos marcan miles de hectáreas.
* Un distrito cuenta desde un piso, que es más de lo que llegó a marcar en meses sin inundación (``PISO``).

Cómo se midió todo eso, en ``docs/tablero/externo.md``.
"""

from __future__ import annotations

import math
import struct
from datetime import datetime, timedelta
from functools import lru_cache
from typing import Callable, Iterator, Optional
from urllib.parse import urlencode

from .ext_base import LIMA, Contexto, Fuente, FuenteCaida, Lectura, _json, ambito, campo, desde_iso, horas, indicador, iso, no_futura
from .ext_ritmo import CAIDA

WMS = "https://geoserver.gfm.eodc.eu/geoserver/gfm/ows"
#: Una pasada cada 6 días, hasta 8 horas para publicarla y el resto de ese día, por si se atrasa.
MAX_HORAS = 168
GFM = Fuente("copernicus-inundado", "Copernicus", "Inundación vista por radar (GFM, Sentinel-1)", "https://global-flood.emergency.copernicus.eu/",
             "Copernicus: contiene información modificada del Servicio de Gestión de Emergencias de Copernicus, 2026", "observado", MAX_HORAS, "impacto")
DEP, CLAVE = "20", "inundado"
NOMBRE = "Hectáreas inundadas que alcanza a ver el satélite, como mínimo"
#: En 13 pasadas de madrugada sin inundación (ocho de agosto a octubre de 2026 y cinco de diciembre de 2024 y 2025), Sechura llegó a
#: marcar 1 038 ha y ningún otro distrito pasó de 8. Sechura tiene su piso aparte.
PISO, PISOS = 100, {"200801": 1100}
#: La caja que se pide (oeste, norte), en grados; el paso, de unos 55 m, y las teselas de lado a lado y de arriba abajo.
OESTE, NORTE, PASO = -81.35, -4.05, 0.0005
ANCHO, ALTO, COLUMNAS, FILAS = 2150, 2350, 2, 2
#: Horas UTC de una pasada de madrugada (11:01, las 6:01 de Lima), y cuántos días atrás se buscan.
MADRUGADA, DIAS_ATRAS = range(10, 13), 15
#: La provincia de Huancabamba, en el este, la ve entera otra pasada, de otro ancho. Una pasada vale si cubre todos los distritos de las demás:
#: si a una de sus escenas le falta publicarse, el total bajaría como si el agua se hubiera ido.
SIN_ELLA = "2003"


# --- La pasada -----------------------------------------------------------------------------------------------------------

def _pide(capa: str, caja: tuple, ancho: int, alto: int, formato: str, cuando: str) -> str:
    return f"{WMS}?" + urlencode({"service": "WMS", "version": "1.1.1", "request": "GetMap", "layers": capa, "styles": "", "srs": "EPSG:4326",
                                  "bbox": ",".join(f"{v:.4f}" for v in caja), "width": ancho, "height": alto, "format": formato, "time": cuando})


def _anillo(geometria: dict) -> list[float]:
    """El borde de una escena, [x0, y0, x1, y1, …]."""
    if geometria.get("type") != "Polygon":
        raise FuenteCaida("las escenas del satélite cambiaron de forma")
    return [v for punto in geometria["coordinates"][0] for v in punto[:2]]


def _escenas(ctx: Contexto) -> dict[str, list[tuple[datetime, list[float]]]]:
    """Día → sus escenas: (hora, borde)."""
    caja = (OESTE, NORTE - FILAS * ALTO * PASO, OESTE + COLUMNAS * ANCHO * PASO, NORTE)
    cuando = f"{ctx.ahora - timedelta(days=DIAS_ATRAS):%Y-%m-%d}/{ctx.ahora:%Y-%m-%d}"
    datos = _json(ctx.pedir("inundado-escenas.json", _pide("observed_flood_extent_footprint", caja, 500, 500, "application/json;type=geojson", cuando)),
                  "las escenas del satélite")
    if not isinstance(datos.get("features"), list):
        raise FuenteCaida("la lista de escenas del satélite cambió de forma")
    out: dict[str, list] = {}
    for f in datos["features"]:
        hora = no_futura(desde_iso(campo(campo(f, "properties"), "sensing_date")), ctx.ahora)
        out.setdefault(f"{hora:%Y-%m-%d}", []).append((hora, _anillo(campo(f, "geometry"))))
    return out


@lru_cache(maxsize=1)
def _distritos() -> tuple[int, dict[str, dict]]:
    from ..limites import limits

    limites = limits()
    return limites.scale, {c: d for c, d in limites.levels[6].items() if c.startswith(DEP)}


def _cubiertos(escenas: list[tuple[datetime, list[float]]]) -> list[str]:
    """Los distritos que caen enteros en alguna escena o entre varias: las cuatro esquinas de su caja están dentro."""
    from ..limites import _inside

    escala, distritos = _distritos()

    def dentro(x: float, y: float) -> bool:
        return any(_inside(x / escala, y / escala, borde) for _, borde in escenas)

    return [c for c, d in distritos.items() if all(dentro(x, y) for x in d["bbox"][::2] for y in d["bbox"][1::2])]


def _pasada(ctx: Contexto) -> tuple[datetime, list[str]]:
    """(hora, distritos que cubrió) de la última pasada de madrugada que cubrió Piura, salvo Huancabamba. Se pide por día: un día con otra pasada
    a otra hora mezclaría las dos, y no sirve."""
    hacen_falta = {c for c in _distritos()[1] if not c.startswith(SIN_ELLA)}
    for _, escenas in sorted(_escenas(ctx).items(), reverse=True):
        cubre = _cubiertos(escenas) if all(h.hour in MADRUGADA for h, _ in escenas) else []
        if hacen_falta <= set(cubre):
            return max(h for h, _ in escenas), cubre
    raise FuenteCaida(f"no hay ninguna pasada del satélite sobre Piura en {DIAS_ATRAS} días")


# --- La imagen -----------------------------------------------------------------------------------------------------------

def _etiquetas(b: bytes) -> dict[int, tuple[int, ...]]:
    """Las etiquetas numéricas de un TIFF. No se usa una biblioteca de imágenes: la corrida del tablero no instala ninguna."""
    orden = {b"II": "<", b"MM": ">"}.get(b[:2])
    if not orden or struct.unpack_from(orden + "H", b, 2)[0] != 42:
        raise FuenteCaida("la imagen del satélite no llegó como imagen", repr(b[:80]))
    (inicio,) = struct.unpack_from(orden + "I", b, 4)
    out = {}
    for k in range(struct.unpack_from(orden + "H", b, inicio)[0]):
        etiqueta, tipo, n = struct.unpack_from(orden + "HHI", b, inicio + 2 + 12 * k)
        letra, ancho = {3: ("H", 2), 4: ("I", 4)}.get(tipo, ("", 0))
        if letra:
            donde = inicio + 10 + 12 * k
            if n * ancho > 4:
                (donde,) = struct.unpack_from(orden + "I", b, donde)
            out[etiqueta] = struct.unpack_from(f"{orden}{n}{letra}", b, donde)
    return out


def _pixeles(b: bytes) -> bytes:
    """Un byte por punto, fila por fila: 1 donde ve inundación y 0 donde no."""
    try:
        e = _etiquetas(b)
        forma = tuple(e[k][0] for k in (256, 257, 258, 259))
        puntos = b"".join(b[i:i + n] for i, n in zip(e[273], e[279], strict=True))
    except (struct.error, KeyError, ValueError) as exc:
        raise FuenteCaida("la imagen del satélite llegó cortada o cambió de formato", f"{type(exc).__name__}: {exc}") from exc
    if forma != (ANCHO, ALTO, 8, 1) or len(puntos) != ANCHO * ALTO or puntos.count(0) + puntos.count(1) != len(puntos):
        raise FuenteCaida("la imagen del satélite cambió de formato", f"{forma}, {len(puntos)} puntos")
    return puntos


def _cruces(polys: list, y: float) -> list[float]:
    """Dónde cruza una línea horizontal los bordes de un distrito, de oeste a este: entre el primero y el segundo está adentro, etc."""
    out = []
    for anillo in (a for rings in polys for a in rings):
        jx, jy = anillo[-2], anillo[-1]
        for ix, iy in zip(anillo[::2], anillo[1::2]):
            if (iy > y) != (jy > y):
                out.append((jx - ix) * (y - iy) / (jy - iy) + ix)
            jx, jy = ix, iy
    return sorted(out)


def _franjas(distrito: dict, escala: int, oeste: float, norte: float) -> Iterator[tuple[int, int, int]]:
    """(fila, desde, hasta): los puntos de una tesela que caen en un distrito, por el centro de cada punto."""
    caja = distrito["bbox"]
    primera = max(0, math.floor((norte - caja[3] / escala) / PASO))
    ultima = min(ALTO, math.ceil((norte - caja[1] / escala) / PASO))
    for fila in range(primera, ultima):
        x = [min(ANCHO, max(0, math.ceil((v / escala - oeste) / PASO - 0.5))) for v in _cruces(distrito["polys"], (norte - (fila + 0.5) * PASO) * escala)]
        yield from ((fila, a, b) for a, b in zip(x[::2], x[1::2]) if b > a)


def _hectareas(puntos: bytes, distrito: dict, escala: int, oeste: float, norte: float) -> float:
    total = 0.0
    for fila, a, b in _franjas(distrito, escala, oeste, norte):
        n = puntos.count(1, fila * ANCHO + a, fila * ANCHO + b)
        if n:
            total += n * (PASO * 111.32 * math.cos(math.radians(norte - (fila + 0.5) * PASO))) * (PASO * 110.57) * 100
    return total


def _mide(ctx: Contexto, dia: str, cubiertos: list[str]) -> dict[str, float]:
    """Hectáreas inundadas de cada distrito que la pasada cubrió entero."""
    escala, distritos = _distritos()
    suma = dict.fromkeys(cubiertos, 0.0)
    for i in range(COLUMNAS):
        for j in range(FILAS):
            oeste, norte = OESTE + i * ANCHO * PASO, NORTE - j * ALTO * PASO
            caja = (oeste, norte - ALTO * PASO, oeste + ANCHO * PASO, norte)
            puntos = _pixeles(ctx.pedir(f"inundado-{i}{j}.tif", _pide("observed_flood_extent", caja, ANCHO, ALTO, "image/geotiff8", dia)))
            for c in cubiertos:
                suma[c] += _hectareas(puntos, distritos[c], escala, oeste, norte)
    return suma


def _ultima(ctx: Contexto) -> dict:
    """La última pasada, medida: la de la memoria, si no hay otra más nueva."""
    hora, cubiertos = _pasada(ctx)
    antes = ctx.estado.get(CLAVE) or {}
    if antes.get("pasada") != iso(hora):
        suma = _mide(ctx, f"{hora:%Y-%m-%d}", cubiertos)
        ctx.estado[CLAVE] = {"pasada": iso(hora), "distritos": {c: round(v) for c, v in sorted(suma.items())}}
    return ctx.estado[CLAVE]


# --- Lo que se publica ---------------------------------------------------------------------------------------------------

def _tarde(hora: datetime, ahora: datetime) -> Optional[str]:
    return "El satélite no trae una pasada más nueva" if horas(ahora, hora) > MAX_HORAS else None


def inundado(ctx: Contexto) -> Lectura:
    avisos: list[tuple[str, str]] = []
    try:
        memoria = _ultima(ctx)
    except FuenteCaida as exc:
        if not ctx.estado.get(CLAVE):
            raise
        memoria, avisos = ctx.estado[CLAVE], [(CAIDA, f"satélite: {exc} {f'[{exc.tecnico}]' if exc.tecnico else ''}".rstrip())]
    hora, medidos = no_futura(desde_iso(memoria["pasada"]), ctx.ahora), memoria["distritos"]
    altos = {c: v for c, v in medidos.items() if v >= PISOS.get(c, PISO)}
    filas = [indicador(f"inundado-ha:{c}", GFM.dimension, NOMBRE, "ha", GFM, ambito(c), v, hora, atrasado=_tarde(hora, ctx.ahora))
             for c, v in [(DEP, sum(altos.values())), *sorted(altos.items())]]
    detalle = (f"Pasada del {hora.astimezone(LIMA):%d/%m a las %H:%M}. Solo Piura: midió {len(medidos)} de sus {len(_distritos()[1])} distritos y vio inundación en "
               f"{len(altos)}. No puede ver dentro de las ciudades, ni la altura del agua")
    return Lectura(filas, hora, None, detalle, avisos)


LECTORES: list[tuple[Fuente, Callable[[Contexto], Lectura]]] = [(GFM, inundado)]
