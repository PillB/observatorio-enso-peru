"""Lee los PNG de los radares del SENAMHI sin instalar nada: cuánta lluvia dibujan, y cómo guardarlos juntos ocupando poco.

El PNG trae la imagen comprimida con zlib y cada fila escrita como diferencia con la de al lado o la de arriba. Volver a
comprimirlo con gzip casi no ayuda (2 a 4 %). Lo que ayuda es que de una imagen a la siguiente cambia muy poco: varias seguidas en un
solo .xz ocupan cerca de la quinta parte. Se guardan las filas tal como vienen y las otras partes del PNG, así que la imagen
que se saca del paquete es la misma, punto por punto, aunque el archivo no sea idéntico byte por byte."""
from __future__ import annotations

import base64
import functools
import hashlib
import json
import lzma
import struct
import zlib
from pathlib import Path
from typing import Callable, Iterable, Iterator, NamedTuple, Optional

from tools import equipo

FIRMA = b"\x89PNG\r\n\x1a\n"


class Roto(ValueError):
    """El archivo no es un PNG entero, o el paquete no trae lo que dice."""


def _o_roto(lee: Callable) -> Callable:
    """Un PNG raro puede fallar en cualquier línea de quien lo lee. Para quien llama es siempre lo mismo: no se pudo leer."""
    @functools.wraps(lee)
    def con_cuidado(*args):
        try:
            return lee(*args)
        except Roto:
            raise
        except Exception as e:  # noqa: BLE001
            raise Roto(f"no se pudo leer el PNG ({type(e).__name__}: {e})") from e
    return con_cuidado


class Partes(NamedTuple):
    """Un PNG abierto: lo de antes de la imagen, sus filas sin comprimir y lo de después."""

    antes: bytes
    filas: bytes
    despues: bytes
    ancho: int
    alto: int
    puntos: int  # bytes por punto: 3 (RGB) o 4 (RGBA)

    @property
    def huella(self) -> str:
        """Del dibujo y no del archivo: dos PNG con los mismos puntos y distinta compresión tienen la misma."""
        return hashlib.sha256(self.antes + self.filas).hexdigest()


def _trozos(png: bytes) -> Iterator[tuple[bytes, bytes, bytes]]:
    """(tipo, contenido, el trozo entero). Cada uno trae su suma: así se ve un archivo cortado o dañado."""
    if not png.startswith(FIRMA):
        raise Roto(f"no es un PNG; empieza así: {png[:60]!r}")
    i, tipo = len(FIRMA), b""
    while i + 12 <= len(png) and tipo != b"IEND":
        largo, tipo = struct.unpack(">I4s", png[i:i + 8])
        fin = i + 12 + largo
        if fin > len(png) or zlib.crc32(png[i + 4:fin - 4]) != struct.unpack(">I", png[fin - 4:fin])[0]:
            tipo = b""
            break
        yield tipo, png[i + 8:fin - 4], png[i:fin]
        i = fin
    if tipo != b"IEND":
        raise Roto(f"el PNG llegó cortado o dañado ({len(png)} bytes)")


@_o_roto
def medidas(png: bytes) -> tuple[int, int]:
    """Ancho y alto, si el archivo está entero."""
    primero, contenido, _ = list(_trozos(png))[0]
    if primero != b"IHDR":
        raise Roto(f"el PNG no empieza con sus medidas sino con {primero!r}")
    return struct.unpack(">II", contenido[:8])


@_o_roto
def abre(png: bytes) -> Partes:
    antes, datos, despues, cabeza = b"", b"", b"", b""
    for tipo, contenido, entero in _trozos(png):
        if tipo == b"IHDR":
            cabeza = contenido
        if tipo == b"IDAT":
            datos += contenido
        elif datos:
            despues += entero
        else:
            antes += entero
    ancho, alto, prof, color, *_, entrelazado = struct.unpack(">IIBBBBB", cabeza)
    if prof != 8 or color not in (2, 6) or entrelazado:
        raise Roto(f"otro tipo de PNG: {prof} bits, color {color}, entrelazado {entrelazado}")
    puntos, filas = {2: 3, 6: 4}[color], zlib.decompress(datos)
    if len(filas) != alto * (ancho * puntos + 1):
        raise Roto(f"faltan filas: {len(filas)} bytes para {ancho}×{alto}")
    return Partes(antes, filas, despues, ancho, alto, puntos)


def arma(p: Partes) -> bytes:
    datos = zlib.compress(p.filas, 6)
    cuerpo = b"IDAT" + datos
    return FIRMA + p.antes + struct.pack(">I", len(datos)) + cuerpo + struct.pack(">I", zlib.crc32(cuerpo)) + p.despues


# --- los puntos ----------------------------------------------------------------

def _suma(a: bytes, b: bytes) -> bytes:
    """Byte por byte, módulo 256, de una vez: los pares y los impares por separado para que ninguno le lleve al vecino."""
    n = len(a)
    pares = int.from_bytes(b"\xff\x00" * (n // 2 + 1), "little") & ((1 << 8 * n) - 1)
    x, y = int.from_bytes(a, "little"), int.from_bytes(b, "little")
    impares = pares << 8 & ((1 << 8 * n) - 1)
    return (((x & pares) + (y & pares) & pares) | ((x & impares) + (y & impares) & impares)).to_bytes(n, "little")


def _izquierda(r: bytearray, k: int) -> None:
    for c in range(k):  # cada color por su lado: la suma corrida es lo mismo que sumar el vecino ya resuelto
        total = 0
        for x in range(c, len(r), k):
            total = total + r[x] & 255
            r[x] = total


def _paeth(r: bytearray, arriba: bytes, k: int) -> None:
    for c in range(k):
        a = e = 0  # el de la izquierda y el de arriba a la izquierda
        for x in range(c, len(r), k):
            b = arriba[x]
            if a == b:  # lo más común en un mapa; con los dos iguales, la norma siempre elige ese
                a = r[x] + a & 255
            else:
                pa, pb = b - e, a - e
                pc = pa + pb
                pa, pb, pc = pa if pa >= 0 else -pa, pb if pb >= 0 else -pb, pc if pc >= 0 else -pc
                a = r[x] + (a if pa <= pb and pa <= pc else b if pb <= pc else e) & 255
            r[x], e = a, b


def _media(r: bytearray, arriba: bytes, k: int) -> None:
    for x in range(len(r)):
        r[x] = r[x] + ((r[x - k] if x >= k else 0) + arriba[x] >> 1) & 255


def puntos(p: Partes) -> Iterator[bytes]:
    """Cada fila con sus colores de verdad."""
    ancho = p.ancho * p.puntos
    arriba = bytes(ancho)
    for y in range(p.alto):
        i = y * (ancho + 1)
        filtro, r = p.filas[i], p.filas[i + 1:i + 1 + ancho]
        if filtro == 2:
            r = _suma(r, arriba)
        elif filtro:
            r = bytearray(r)
            {1: lambda: _izquierda(r, p.puntos), 3: lambda: _media(r, arriba, p.puntos), 4: lambda: _paeth(r, arriba, p.puntos)}[filtro]()
            r = bytes(r)
        arriba = r
        yield r


# --- la lluvia -----------------------------------------------------------------

class Escala(NamedTuple):
    """La barra de colores del pie. ``colores`` en None: no se conoce y se toma de la imagen."""

    valores: tuple[float, ...]
    colores: tuple[Optional[str], ...]
    desde: int  # la casilla desde la que cuenta como lluvia, contando desde 1: 1 mm/h, o su parecido en dBZ


#: Piura e Ica dan mm/h. Lima da la fuerza del eco: 23 dBZ es cerca de 1 mm/h (Z = 200 R^1,6). Vistas el 25 de diciembre de 2026.
MM_H = Escala((0.1, 1, 3, 5, 10, 15, 20, 30, 40, 50, 60, 70, 80, 90),
              ("d9f0ff", "66b3ff", "0066cc", "00a650", "ffff00", "ffcc00", "ff9900", "ff4d00", "ff0000", "e60066", "cc00cc", "b900b9", "a600a6", "930093"), 2)
DBZ = Escala((2, 7, 12, 18, 21, 23, 28, 34, 37, 39, 44, 50, 53, 55, 60, 66),
             (None, None, "00a8ac", "008261", None, "00c027") + (None,) * 10, 6)
PANEL = (168, 1248)  # filas del mapa; arriba y al costado van los perfiles de altura, y abajo la barra
BARRA = 1260


class Lluvia(NamedTuple):
    casillas: bytes  # una por punto del mapa: 0 sin lluvia, 1 la primera casilla de la escala
    ancho: int
    cuenta: list[int]  # puntos en cada casilla


def colores(fila: bytes, p: Partes, escala: Escala) -> list[str]:
    """Los de la barra, uno por casilla. Si alguno no es el conocido cambió la escala, y lo que se lea ya no son esos mm/h."""
    n = len(escala.valores)
    vistos = [fila[x:x + 3].hex() for x in (p.puntos * int((i + 0.5) * p.ancho / n) for i in range(n))]
    otros = [f"{v:g}: #{a} y antes #{b}" for v, a, b in zip(escala.valores, vistos, escala.colores) if b not in (None, a)]
    if otros or len(set(vistos)) != n:
        raise Roto(f"cambió la barra de colores ({'; '.join(otros[:3]) or 'colores repetidos'})")
    return vistos


@_o_roto
def lluvia(p: Partes, escala: Escala, ancho_mapa: int) -> Lluvia:
    """Donde el mapa tiene exactamente un color de la barra. Queda fuera lo que tapan los nombres, los anillos y las líneas, y lo
    apagado que cae en las zonas con obstáculos: es menos de lo que hay, y siempre de la misma manera."""
    filas = list(puntos(p))
    casilla = {bytes.fromhex(c) + b"\xff" * (p.puntos - 3): i for i, c in enumerate(colores(filas[BARRA], p, escala), 1)}
    k, junto = p.puntos, bytearray()
    for r in filas[PANEL[0]:PANEL[1]]:
        junto += bytes([casilla.get(r[x:x + k], 0) for x in range(0, ancho_mapa * k, k)])
    casillas = bytes(junto)
    return Lluvia(casillas, ancho_mapa, [casillas.count(i) for i in range(1, len(escala.valores) + 1)])


MITAD = 128  # desde aquí un punto es fijo


def _donde(casillas: bytes, desde: int) -> int:
    """Un número con un 1 por cada punto que llega a ``desde``: comparar dos mapas enteros es una sola operación."""
    return int.from_bytes(casillas.translate(bytes(int(i >= desde) for i in range(256))), "little")


def se_mueve(casillas: bytes, fijos: Optional[bytes], desde: int) -> int:
    """Puntos con lluvia que no están entre los fijos."""
    quietos = _donde(fijos, MITAD) if fijos and len(fijos) == len(casillas) else 0
    return bin(_donde(casillas, desde) & ~quietos).count("1")


def aprende(fijos: Optional[bytes], casillas: bytes, desde: int) -> bytes:
    """Cuán seguido marca lluvia cada punto, de 0 a 255, con una imagen por hora. Los cerros devuelven el rayo siempre en el mismo
    sitio y parecen lluvia; uno pasa a fijo con 24 horas seguidas y deja de serlo de a poco. Se empieza sin ninguno: hasta que pase
    un día los cerros cuentan como lluvia y se baja de más, que es mejor que restar la tormenta del primer día."""
    if fijos is None or len(fijos) != len(casillas):
        fijos = bytes(len(casillas))
    return bytes([f + (255 - f >> 5) if c >= desde else f - (f >> 5) for f, c in zip(fijos, casillas)])


def lee_fijos(donde: Path) -> Optional[bytes]:
    try:
        return zlib.decompress(donde.read_bytes())
    except (OSError, zlib.error):
        return None


def guarda_fijos(fijos: bytes) -> bytes:
    return zlib.compress(fijos)


# --- paquetes: varias imágenes en un .xz ----------------------------------------

class Guardada(NamedTuple):
    hora: str  # HHMM, UTC
    partes: Partes


def _base64(b: bytes) -> str:
    return base64.b64encode(b).decode()


def empaca(destino: Path, imagenes: Iterable[Guardada]) -> int:
    """Por cada imagen, una línea con su hora, sus medidas y su huella, y después sus filas. Va de a una: juntas no entran en la
    memoria. Antes de darle su nombre al paquete se abre otra vez y se compara cada huella, así que después se pueden borrar los
    originales. Devuelve cuánto pesa."""
    puestas = []
    with equipo.borrador(destino) as aparte:
        with aparte.open("wb") as f:
            with lzma.open(f, "wb", preset=6) as x:
                for hora, p in imagenes:
                    puestas.append((hora, p.huella))
                    x.write(json.dumps({"hora": hora, "huella": p.huella, "medidas": [p.ancho, p.alto, p.puntos], "largo": len(p.filas),
                                        "antes": _base64(p.antes), "despues": _base64(p.despues)}).encode() + b"\n" + p.filas)
            equipo.al_disco(f)
        if [(g.hora, g.partes.huella) for g in desempaca(aparte)] != puestas:
            raise Roto(f"{destino.name}: el paquete no devuelve lo que se guardó")
    return destino.stat().st_size


def desempaca(paquete: Path) -> Iterator[Guardada]:
    """Las imágenes, cada una comparada con su huella. Un paquete dañado falla en vez de dar otra cosa."""
    try:
        with lzma.open(paquete, "rb") as x:
            for linea in iter(x.readline, b""):
                i = json.loads(linea)
                p = Partes(base64.b64decode(i["antes"]), x.read(i["largo"]), base64.b64decode(i["despues"]), *i["medidas"])
                if p.huella != i["huella"]:
                    raise Roto(f"{paquete.name}: la imagen de las {i['hora']} no es la que se guardó")
                yield Guardada(i["hora"], p)
    except (lzma.LZMAError, EOFError, KeyError, TypeError, ValueError) as e:
        raise e if isinstance(e, Roto) else Roto(f"{paquete.name} está dañado ({type(e).__name__}: {e})") from e
