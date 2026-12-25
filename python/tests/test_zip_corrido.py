"""Leer un ZIP mientras llega: lo mismo que ``zipfile``, sin tenerlo entero, y sin dar por bueno uno dañado."""

from __future__ import annotations

import io
import itertools
import os
import random
import struct
import tracemalloc
import zipfile
import zlib

import pytest

from enso.zip_corrido import CIERRE, ZipMalo, _Cinta, _cierra, entradas

#: Lo que trae el ZIP del Minsa del 24 de diciembre de 2026 y cuánto pesa cada cosa.
DEL_MINSA = {"SINADEF_DATOS_ABIERTOS_2/": 0, "SINADEF_DATOS_ABIERTOS_2/DICCIONARIO DATOS ABIERTOS.xlsx": 12_951,
             "SINADEF_DATOS_ABIERTOS_2/SINADEF_DATOS_ABIERTOS.csv": 690_212_509}


def como_el_del_minsa(archivos: dict[str, bytes]) -> bytes:
    """Un ZIP armado al vuelo por el servidor: sin comprimir, con los pesos después del contenido y campos de 64 bits."""
    cuerpo, indice = b"", b""
    for nombre, dato in archivos.items():
        n, suma, donde = nombre.encode(), zlib.crc32(dato), len(cuerpo)
        cuerpo += b"PK\x03\x04" + struct.pack("<5H3L2H", 45, 8, 0, 0, 0, 0, 0, 0, len(n), 28) + n + struct.pack("<2H3Q", 1, 24, 0, 0, 0)
        cuerpo += dato + CIERRE + struct.pack("<L2Q", suma, len(dato), len(dato))
        indice += b"PK\x01\x02" + struct.pack("<6H3L5H2L", 45, 45, 8, 0, 0, 0, suma, *[2**32 - 1] * 2, len(n), 28, 0, 0, 0, 0, 2**32 - 1)
        indice += n + struct.pack("<2H3Q", 1, 24, len(dato), len(dato), donde)
    fin = b"PK\x06\x06" + struct.pack("<Q2H2L4Q", 44, 45, 45, 0, 0, *[len(archivos)] * 2, len(indice), len(cuerpo))
    fin += b"PK\x06\x07" + struct.pack("<LQL", 0, len(cuerpo) + len(indice), 1)
    return cuerpo + indice + fin + b"PK\x05\x06" + struct.pack("<4H2LH", 0, 0, 2**16 - 1, 2**16 - 1, *[2**32 - 1] * 2, 0)


class _SinVuelta(io.RawIOBase):
    """Un archivo en el que no se puede retroceder: ``zipfile`` escribe entonces los pesos después del contenido."""

    def __init__(self):
        self.hecho = b""

    def writable(self):
        return True

    def write(self, b):
        self.hecho += bytes(b)
        return len(b)


def con_zipfile(archivos: dict[str, bytes], metodo: int, al_vuelo: bool, grande: bool) -> bytes:
    destino = _SinVuelta() if al_vuelo else io.BytesIO()
    with zipfile.ZipFile(destino, "w", metodo) as z:
        for nombre, dato in archivos.items():
            info = zipfile.ZipInfo(nombre)
            info.compress_type = metodo
            with z.open(info, "w", force_zip64=grande) as f:
                f.write(dato)
    return destino.hecho if al_vuelo else destino.getvalue()


def _excel() -> bytes:
    """Un Excel es un ZIP: trae adentro las mismas firmas que el de afuera."""
    return con_zipfile({"xl/a.xml": b"<a/>" * 40, "xl/b.xml": b"<b/>"}, zipfile.ZIP_DEFLATED, True, False)


ARCHIVOS = {"carpeta/": b"", "carpeta/diccionario.xlsx": _excel(), "carpeta/firmas.bin": CIERRE * 9 + b"PK\x07" + b"PK\x03\x04PK\x01\x02P",
            "carpeta/tabla.csv": b"N,FECHA\r\n1,2026-12-23\r\n" * 60, "vacio.csv": b""}
FORMAS = {"minsa": como_el_del_minsa(ARCHIVOS)} | {
    f"{'deflate' if m else 'suelto'}{'-al-vuelo' if v else ''}{'-64' if g else ''}": con_zipfile(ARCHIVOS, m, v, g)
    for m, v, g in itertools.product((zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED), (False, True), (False, True))
    # Falta una: sin comprimir y sin ir al vuelo, ``zipfile`` escribe el peso de 64 bits en otro lugar (``test_lo_que_no_se_sabe_leer_se_dice``).
    if m or v or not g}


def partido(dato: bytes, de_a: int):
    return (dato[i:i + de_a] for i in range(0, len(dato), de_a))


def lee(partes) -> dict[str, bytes]:
    return {nombre: b"".join(contenido) for nombre, contenido in entradas(partes)}


def test_el_zip_de_prueba_tiene_la_forma_del_que_manda_el_minsa():
    """El de verdad pesa 690 226 290 bytes: 830 más que lo que trae. Uno con sus nombres y su forma lleva los mismos 830, y
    ``zipfile`` lo abre."""
    zip_ = como_el_del_minsa(dict.fromkeys(DEL_MINSA, b""))
    assert len(zip_) == 690_226_290 - sum(DEL_MINSA.values()) == 830
    with zipfile.ZipFile(io.BytesIO(FORMAS["minsa"])) as z:
        assert {i.filename: z.read(i) for i in z.infolist()} == ARCHIVOS and z.testzip() is None


@pytest.mark.parametrize("forma", FORMAS)
@pytest.mark.parametrize("de_a", [1, 2, 3, 5, 24, 1000, 10**6])
def test_da_lo_mismo_que_zipfile_llegue_como_llegue(forma, de_a):
    assert lee(partido(FORMAS[forma], de_a)) == ARCHIVOS


@pytest.mark.parametrize("forma", FORMAS)
def test_lo_que_no_se_lee_se_salta(forma):
    assert [nombre for nombre, _ in entradas([FORMAS[forma]])] == list(ARCHIVOS)
    assert [next(contenido, b"")[:1] for _, contenido in entradas([FORMAS[forma]])] == [d[:1] for d in ARCHIVOS.values()]


@pytest.mark.parametrize("forma", FORMAS)
def test_un_zip_cortado_en_cualquier_punto_no_pasa(forma):
    zip_ = FORMAS[forma]
    indice = zip_.rindex(b"PK\x01\x02", 0, zip_.rindex(b"carpeta/diccionario.xlsx"))  # ya con todo el contenido leído
    primero = zip_.rindex(b"PK\x01\x02", 0, indice)
    for corte in range(0, primero + 4):
        with pytest.raises(ZipMalo, match="^el ZIP está dañado o incompleto$"):
            lee([zip_[:corte]])
    assert lee([zip_[:primero + 4]]) == ARCHIVOS


@pytest.mark.parametrize("forma", FORMAS)
def test_un_byte_cambiado_no_cambia_el_contenido_sin_que_se_note(forma):
    """Todos los bytes, uno por uno. Los que no importan (la hora, la versión) dejan el mismo contenido; los demás, un error."""
    zip_, avisan = FORMAS[forma], 0
    for i in range(zip_.index(b"PK\x01\x02", zip_.index(b"vacio.csv"))):
        roto = bytearray(zip_)
        roto[i] ^= 0x10
        try:
            assert list(lee([bytes(roto)]).values()) == list(ARCHIVOS.values()), i
        except ZipMalo:
            avisan += 1
    assert avisan > sum(len(d) for d in ARCHIVOS.values()) * (0.02 if "deflate" in forma else 1)


def _con(zip_: bytes, donde: int, valor: int) -> bytes:
    return zip_[:donde] + bytes([valor]) + zip_[donde + 1:]


def test_lo_que_no_se_sabe_leer_se_dice():
    zip_ = FORMAS["deflate"]
    for malo in (_con(zip_, 6, 1), _con(zip_, 8, 9)):  # con clave; con «deflate64»
        with pytest.raises(ZipMalo, match="^el ZIP usa una compresión o una clave que no se sabe leer$"):
            lee([malo])
    with pytest.raises(ZipMalo, match="dañado o incompleto"):
        lee([con_zipfile(ARCHIVOS, zipfile.ZIP_STORED, False, True)])
    for basura in ([], [b""], [b"<html>"], [b"PK"]):
        with pytest.raises(ZipMalo, match="dañado o incompleto"):
            lee(basura)
    with zipfile.ZipFile(vacio := io.BytesIO(), "w"):
        pass
    assert lee([vacio.getvalue()]) == {}


def test_un_archivo_de_mas_de_4_gb_tambien_cierra():
    """Su peso no cabe en 4 bytes: solo sirve la forma de 8."""
    cierre = CIERRE + struct.pack("<L2Q", 7, 5 * 2**30, 6 * 2**30)
    assert _cierra(cinta := _Cinta([cierre + b"PK\x01\x02" + bytes(42)]), 7, 5 * 2**30, 6 * 2**30) and cinta.hay[:4] == b"PK\x01\x02"


@pytest.mark.parametrize("arma", [
    lambda dato: con_zipfile({"a": dato}, zipfile.ZIP_DEFLATED, True, False), lambda dato: con_zipfile({"a": dato}, zipfile.ZIP_STORED, False, False),
    lambda dato: como_el_del_minsa({"a": dato})])
def test_la_memoria_no_crece_con_el_archivo(arma):
    """60 MB de contenido. El comprimido pesa 60 kB y llega en un solo pedazo: inflado de una vez, llenaría la memoria."""
    pesa = 60_000_000
    zip_ = arma(bytes(pesa))
    partes = partido(memoryview(zip_), 65_536)
    tracemalloc.start()
    try:
        assert sum(len(p) for _, contenido in entradas(map(bytes, partes)) for p in contenido) == pesa
        assert tracemalloc.get_traced_memory()[1] < 1_000_000
    finally:
        tracemalloc.stop()


def test_con_contenidos_al_azar():
    """Otra vez contra ``zipfile``, con contenidos y cortes que nadie eligió. La semilla sale en el mensaje si falla."""
    semilla = int(os.environ.get("SEMILLA", "20261225"))
    azar = random.Random(semilla)
    for _ in range(150):
        archivos = {f"{k}.bin": b"".join(azar.choice([CIERRE, b"PK", b"\0" * 5, azar.randbytes(azar.randrange(60))])
                                         for _ in range(azar.randrange(30))) for k in range(azar.randrange(1, 4))}
        zip_ = azar.choice([como_el_del_minsa, lambda a: con_zipfile(a, zipfile.ZIP_DEFLATED, True, True),
                            lambda a: con_zipfile(a, zipfile.ZIP_STORED, True, False)])(archivos)
        assert lee(partido(zip_, azar.randrange(1, 90))) == archivos, semilla
