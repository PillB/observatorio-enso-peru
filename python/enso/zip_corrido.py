"""Lee un ZIP mientras llega, sin guardarlo en la memoria ni en el disco.

``zipfile`` empieza por el índice, que va al final, y por eso necesita el archivo entero. Aquí cada archivo de adentro sale por
pedazos, en el orden en que viene, y al terminar se comprueba su suma (CRC-32): si algo se perdió o cambió en el camino, falla. Lee
lo que escriben los programas comunes: sin comprimir o con «deflate», y con el peso antes del contenido o después (así lo manda un
servidor que arma el ZIP al vuelo, como el Nextcloud del Minsa).
"""

from __future__ import annotations

import struct
import zlib
from typing import Iterable, Iterator

ARCHIVO, INDICE, VACIO, CIERRE = b"PK\x03\x04", b"PK\x01\x02", b"PK\x05\x06", b"PK\x07\x08"
#: En lugar de un peso, dice que el de verdad está en el campo de 64 bits, aunque sea 0: así escribe Nextcloud cada carpeta.
EN_EL_CAMPO = 2**32 - 1
#: Lo más que se infla de una vez: un ZIP de 1 MB puede traer 1 GB.
TROZO = 1 << 16


class ZipMalo(ValueError):
    """El ZIP no se puede leer. Su texto se publica: nunca repite nada del archivo."""


def _roto() -> ZipMalo:
    return ZipMalo("el ZIP está dañado o incompleto")


class _Cinta:
    """Los bytes en el orden en que llegan. ``hay`` son los que llegaron y nadie tomó todavía."""

    def __init__(self, partes: Iterable[bytes]):
        self.partes, self.hay = iter(partes), b""

    def mas(self) -> None:
        parte = next(self.partes, None)
        if parte is None:
            raise _roto()
        self.hay += parte

    def mira(self, n: int) -> bytes:
        while len(self.hay) < n:
            self.mas()
        return self.hay[:n]

    def toma(self, n: int) -> bytes:
        parte = self.mira(n)
        self.hay = self.hay[n:]
        return parte


def _cierra(cinta: _Cinta, suma: int, entro: int, salio: int) -> bool:
    """¿Lo que sigue es el cierre de lo leído hasta aquí? Repite la suma y los dos pesos, en 4 bytes cada uno o en 8, y después viene
    otro archivo o el índice."""
    for forma, cabe in (("<3L", 2**32), ("<L2Q", 2**64)):
        cierre = CIERRE + struct.pack(forma, suma, entro % cabe, salio % cabe)
        sigue = cinta.mira(len(cierre) + 4)
        if sigue.startswith(cierre) and sigue.endswith((ARCHIVO, INDICE)):
            cinta.toma(len(cierre))
            return True
    return False


def _hasta_su_cierre(cinta: _Cinta) -> Iterator[bytes]:
    """Sin comprimir y sin decir antes cuánto pesa. Acaba donde hay un cierre que coincide con lo leído: la firma sola no basta,
    porque el contenido puede traerla (un Excel es otro ZIP)."""
    suma = pesa = 0
    while cinta.mira(4) != CIERRE or not _cierra(cinta, suma, pesa, pesa):
        otra = cinta.hay.find(CIERRE, 1)
        parte = cinta.toma(otra if otra > 0 else len(cinta.hay) - 3)  # las 3 últimas pueden ser el comienzo de una firma
        suma, pesa = zlib.crc32(parte, suma), pesa + len(parte)
        yield parte


def _peso(pesa: int, extra: bytes) -> int:
    """Cuánto pesa el contenido: lo dice la cabecera, o el campo de 64 bits (el 1), que lo trae primero."""
    while pesa == EN_EL_CAMPO:
        if len(extra) < 12:
            raise _roto()
        campo, largo, peso = struct.unpack("<2HQ", extra[:12])
        if campo == 1 and largo >= 8:
            return peso
        extra = extra[4 + largo:]
    return pesa


def _medido(cinta: _Cinta, suma: int, pesa: int) -> Iterator[bytes]:
    va = 0
    while pesa:
        cinta.mira(1)
        parte = cinta.toma(min(pesa, len(cinta.hay)))
        va, pesa = zlib.crc32(parte, va), pesa - len(parte)
        yield parte
    if va != suma:
        raise _roto()


def _inflado(cinta: _Cinta, suma: int | None) -> Iterator[bytes]:
    """``suma`` es la de la cabecera, o ``None`` si viene en el cierre."""
    infla = zlib.decompressobj(-zlib.MAX_WBITS)
    va = entro = salio = 0
    while not infla.eof:
        cinta.mira(1)
        antes = len(cinta.hay)
        try:
            parte = infla.decompress(cinta.hay, TROZO)
        except zlib.error:
            raise _roto() from None
        cinta.hay = infla.unconsumed_tail or infla.unused_data
        va, entro, salio = zlib.crc32(parte, va), entro + antes - len(cinta.hay), salio + len(parte)
        yield parte
    if not (_cierra(cinta, va, entro, salio) if suma is None else va == suma):
        raise _roto()


def entradas(partes: Iterable[bytes]) -> Iterator[tuple[str, Iterator[bytes]]]:
    """(nombre, sus pedazos) de cada archivo de adentro. Lo que no se lea de uno se salta al pedir el siguiente, y se comprueba
    igual."""
    cinta = _Cinta(partes)
    while (firma := cinta.toma(4)) == ARCHIVO:
        _, marcas, metodo, _, _, suma, _, pesa, nombre, extra = struct.unpack("<5H3L2H", cinta.toma(26))
        titulo = cinta.toma(nombre).decode("utf-8", "replace")
        campos = cinta.toma(extra)
        if marcas & 1 or metodo not in (0, 8):
            raise ZipMalo("el ZIP usa una compresión o una clave que no se sabe leer")
        despues = bool(marcas & 8)
        contenido = (_inflado(cinta, None if despues else suma) if metodo else
                     _hasta_su_cierre(cinta) if despues else _medido(cinta, suma, _peso(pesa, campos)))
        yield titulo, contenido
        for _ in contenido:
            pass
    if firma not in (INDICE, VACIO):
        raise _roto()
