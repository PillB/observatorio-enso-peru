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
from conftest import ROOT

from enso.zip_corrido import CIERRE, ZipMalo, _Cinta, _cierra, entradas

#: Lo que trae el ZIP del Minsa del 24 de diciembre de 2026 y cuánto pesa cada cosa.
DEL_MINSA = {"SINADEF_DATOS_ABIERTOS_2/": 0, "SINADEF_DATOS_ABIERTOS_2/DICCIONARIO DATOS ABIERTOS.xlsx": 12_951,
             "SINADEF_DATOS_ABIERTOS_2/SINADEF_DATOS_ABIERTOS.csv": 690_212_509}


#: Un ZIP hecho con el programa del servidor del Minsa (PHPZipStreamer, el de Nextcloud), con los nombres del de verdad y otro
#: contenido. Con los pesos de ``DEL_MINSA``, ese programa escribe 690 226 290 bytes, los mismos que mandó el Minsa.
DE_NEXTCLOUD = ROOT / "tests/fixtures/sinadef/nextcloud.zip"
CONTENIDO = dict(zip(DEL_MINSA, (b"", b"PK\x03\x04 un Excel es otro ZIP PK\x07\x08", b"N,FECHA\r\n1,2026-12-23\r\n")))


def como_el_del_minsa(archivos: dict[str, bytes]) -> bytes:
    """Lo mismo que escribe ese programa, byte por byte. Todos los pesos de 4 bytes dicen «mira el campo de 64 bits». Los de un archivo
    van después del contenido; los de una carpeta, solo en ese campo."""
    cuerpo, indice, hora, no_cabe = b"", b"", (29524, 23447), 2**32 - 1
    for nombre, dato in archivos.items():
        n, suma, donde, carpeta = nombre.encode(), zlib.crc32(dato), len(cuerpo), nombre.endswith("/")
        marcas = 0 if carpeta else 8
        cuerpo += b"PK\x03\x04" + struct.pack("<5H3L2H", 45, marcas, 0, *hora, 0, no_cabe, no_cabe, len(n), 32) + n
        cuerpo += struct.pack("<2H3QL", 1, 28, 0, 0, donde, 0) + dato
        cuerpo += b"" if carpeta else CIERRE + struct.pack("<L2Q", suma, len(dato), len(dato))
        indice += b"PK\x01\x02" + struct.pack("<6H3L5H2L", 813, 45, marcas, 0, *hora, suma, no_cabe, no_cabe, len(n), 32, 0, 2**16 - 1, 0,
                                             1106051088 if carpeta else 2175008768, no_cabe)
        indice += n + struct.pack("<2H3QL", 1, 28, len(dato), len(dato), donde, 0)
    fin = b"PK\x06\x06" + struct.pack("<Q2H2L4Q", 44, 813, 45, 0, 0, *[len(archivos)] * 2, len(indice), len(cuerpo))
    fin += b"PK\x06\x07" + struct.pack("<LQL", 0, len(cuerpo) + len(indice), 1)
    return cuerpo + indice + fin + b"PK\x05\x06" + struct.pack("<4H2LH", *[2**16 - 1] * 2, *[len(archivos)] * 2, no_cabe, no_cabe, 0)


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
    for m, v, g in itertools.product((zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED), (False, True), (False, True))}


def partido(dato: bytes, de_a: int):
    return (dato[i:i + de_a] for i in range(0, len(dato), de_a))


def lee(partes) -> dict[str, bytes]:
    return {nombre: b"".join(contenido) for nombre, contenido in entradas(partes)}


def test_el_zip_de_prueba_es_el_que_escribe_el_programa_del_minsa():
    assert como_el_del_minsa(CONTENIDO) == DE_NEXTCLOUD.read_bytes()
    assert len(como_el_del_minsa(dict.fromkeys(DEL_MINSA, b""))) == 690_226_290 - sum(DEL_MINSA.values()), "el de verdad del 24 de diciembre"
    with zipfile.ZipFile(io.BytesIO(FORMAS["minsa"])) as z:
        assert {i.filename: z.read(i) for i in z.infolist()} == ARCHIVOS and z.testzip() is None


def test_el_zip_del_programa_del_minsa_se_lee():
    """El 28 de diciembre no se leyó: el peso de la carpeta, que está en el campo de 64 bits, se tomaba por 4 GB."""
    assert lee([DE_NEXTCLOUD.read_bytes()]) == CONTENIDO


@pytest.mark.parametrize("campos, da", [
    (struct.pack("<2HQ", 1, 8, 5), 5), (struct.pack("<2H4s2H2Q", 7, 4, b"otro", 1, 16, 6, 6), 6),
    (b"", None), (struct.pack("<2HQ", 7, 8, 5), None), (struct.pack("<2HL", 1, 4, 5), None), (struct.pack("<2HQ", 1, 0, 5), None)])
def test_el_peso_de_64_bits_se_busca_en_su_campo(campos, da):
    zip_ = b"PK\x03\x04" + struct.pack("<5H3L2H", 45, 0, 0, 0, 0, zlib.crc32(b"a" * (da or 0)), *[2**32 - 1] * 2, 1, len(campos)) + b"n" + campos
    if da:
        assert lee([zip_ + b"a" * da + b"PK\x01\x02"]) == {"n": b"a" * da}
    else:  # sin él no se sabe dónde acaba: se dice antes de leer 4 GB
        llegan = iter([zip_, b"a" * 10])
        with pytest.raises(ZipMalo, match="dañado o incompleto"):
            lee(llegan)
        assert next(llegan)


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
