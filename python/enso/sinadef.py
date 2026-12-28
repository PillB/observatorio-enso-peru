"""Muertes por mes y departamento, contadas sobre el archivo abierto del SINADEF (Minsa).

El archivo trae una línea por persona fallecida, con su edad, su distrito y sus causas. Aquí esas líneas se cuentan y se
descartan: solo salen totales, y ningún texto del archivo. Un departamento que no está en ``LUGARES`` se cuenta como «OTRO LUGAR»:
en una línea corrida, esa celda puede traer el nombre de una persona. Lo corre el recolector del Perú (``tools.peru_collector``),
porque el Minsa no le responde a un servidor fuera del país. El archivo pesa 690 MB: se cuenta mientras llega, y sus líneas no se
guardan ni en la memoria ni en el disco de ese equipo.

Aquí no se decide si la cuenta es buena: eso lo hace el tablero (``enso.tablero.ext_defunciones``), que se corrige sin tener que
actualizar el programa de ese equipo.
"""

from __future__ import annotations

import codecs
import csv
import functools
import itertools
import re
import unicodedata
from collections import Counter
from typing import Iterable, Iterator

from .zip_corrido import ZipMalo, entradas

#: El enlace de descarga que da el portal de datos abiertos.
URL = "https://files.minsa.gob.pe/s/RjeWiJt2wX3pMdG/download"
#: Con qué dirección queda el resultado en el índice del recolector: no es el archivo, es lo que se contó en él.
TOTALES = f"{URL}#totales-por-mes"
ESQUEMA = "enso-defunciones/1"
#: Más que esto no se baja: el archivo pesa 690 MB y crece unos 70 al año.
MAX_BYTES = 2_000_000_000
#: Tope de letras de cada fila, que puede ocupar varias líneas de texto: un archivo dañado no puede llenar la memoria del equipo, que
#: esa noche todavía no subió la copia de las demás fuentes.
MAX_FILA = 100_000
#: Los que usa la comparación (``ext_defunciones._desde``): los 36 meses anteriores al que se compara, que puede ser de un año antes.
ANIOS = 5
#: Un día con menos muertes que esta parte de un día promedio no está cargado: recién empieza, o es una fecha mal escrita.
PARTE_DE_UN_DIA = 0.10
FECHA, DEPARTAMENTO = "FECHA", "DEPARTAMENTO_FALLECIMIENTO"
SIN_REGISTRO, EXTRANJERO, OTRO = "SIN REGISTRO", "EXTRANJERO", "OTRO LUGAR"
#: Lo único que puede salir escrito de la columna del departamento.
LUGARES = frozenset([
    "AMAZONAS", "ANCASH", "APURIMAC", "AREQUIPA", "AYACUCHO", "CAJAMARCA", "CALLAO", "CUSCO", "HUANCAVELICA", "HUANUCO", "ICA", "JUNIN",
    "LA LIBERTAD", "LAMBAYEQUE", "LIMA", "LORETO", "MADRE DE DIOS", "MOQUEGUA", "PASCO", "PIURA", "PUNO", "SAN MARTIN", "TACNA", "TUMBES",
    "UCAYALI", SIN_REGISTRO, EXTRANJERO])
DIA = re.compile(r"20[0-9]{2}-(0[1-9]|1[0-2])-[0-3][0-9]")
#: La última copia oficial que se puede abrir desde fuera del Perú (mayo de 2024) separa con «|»; otras cuentas del archivo de
#: hoy, con comas. Se toma el que más aparece en la cabecera.
SEPARADORES = ",|;"


class NoSeCuenta(ValueError):
    """El archivo no se puede contar. Su texto se publica: nunca repite nada del archivo."""


def motivo(entrada: dict) -> str:
    """Por qué el índice del recolector no trae la cuenta de esa noche. Se publica en una incidencia: sin direcciones ni el detalle de
    un error de conexión, que los escribe el servidor que responde."""
    ultimo = entrada.get("last_attempt") or entrada
    estado = ultimo.get("status")
    dice = str(ultimo.get("error") or (f"HTTP {estado}" if estado not in (None, 200) else "no se pidió"))
    dice = re.sub(r"^(\w+): .*", r"\1", re.sub(r"https?://\S+", "otra dirección", dice), flags=re.S)
    return dice[:160].encode("utf-8", "backslashreplace").decode()


def _columnas(cabecera: list[str]) -> tuple[int, int]:
    faltan = [c for c in (FECHA, DEPARTAMENTO) if c not in cabecera]
    if faltan:
        raise NoSeCuenta(f"el archivo ya no trae la columna {', '.join(faltan)}")
    return cabecera.index(FECHA), cabecera.index(DEPARTAMENTO)


@functools.lru_cache(maxsize=1024)
def _lugar(celda: str) -> str:
    letras = unicodedata.normalize("NFKD", celda.upper())
    limpia = " ".join("".join(c for c in letras if not unicodedata.combining(c)).split())
    return limpia if limpia in LUGARES else OTRO if limpia else SIN_REGISTRO


def _con_tope(lineas: Iterable[str], letras: list[int]) -> Iterator[str]:
    """Las líneas de texto, mientras la fila que se está leyendo no pase de ``MAX_FILA``. ``letras``: las que lleva esa fila."""
    for linea in lineas:
        letras[0] += len(linea)
        if letras[0] >= MAX_FILA:
            raise NoSeCuenta(f"una de sus filas pasa de {MAX_FILA} letras")
        yield linea


def _dias(lineas: Iterable[str]) -> tuple[Counter, int]:
    """((departamento, día) → muertes, líneas leídas). Lo demás de cada línea no se mira, y de la celda del departamento solo se
    guarda su lugar: con un texto distinto en cada línea, guardarlas todas llenaría la memoria."""
    letras, lineas = [0], iter(lineas)
    primera = next(lineas, "")
    tabla = csv.reader(_con_tope(itertools.chain([primera], lineas), letras), delimiter=max(SEPARADORES, key=primera.count))
    cabecera = next(tabla, [])
    fecha, departamento = _columnas(cabecera)
    dias: Counter = Counter()
    filas = letras[0] = 0
    for fila in tabla:
        filas, letras[0] = filas + 1, 0
        if len(fila) == len(cabecera) and DIA.fullmatch(fila[fecha]):
            dias[_lugar(fila[departamento][:60]), fila[fecha]] += 1
    return dias, filas


def _hasta(dias: Counter) -> str:
    """El último día cargado. No es el mayor del archivo: una sola fecha mal escrita, del año que viene, lo detendría todo."""
    por_dia: Counter = Counter()
    for (_, dia), n in dias.items():
        por_dia[dia] += n
    minimo = sum(por_dia.values()) / len(por_dia) * PARTE_DE_UN_DIA
    return max(dia for dia, n in por_dia.items() if n >= minimo)


def cuenta(lineas: Iterable[str]) -> dict:
    """{«hasta», «filas», «ilegibles», «series»: departamento → mes → muertes}. «ilegibles» son las líneas sin una fecha que se lea
    o con otro número de columnas: no se sabe de qué mes son y no entran en ninguna serie."""
    dias, filas = _dias(lineas)
    if not dias:
        raise NoSeCuenta(f"ninguna de sus {filas} líneas se puede leer")
    hasta = _hasta(dias)
    desde = f"{int(hasta[:4]) - ANIOS + 1}-01"
    series: dict[str, Counter] = {}
    for (lugar, dia), n in dias.items():
        if desde <= dia <= hasta:
            series.setdefault(lugar, Counter())[dia[:7]] += n
    return {"esquema": ESQUEMA, "fuente": URL, "hasta": hasta, "filas": filas, "ilegibles": filas - sum(dias.values()),
            "series": {k: dict(sorted(series[k].items())) for k in sorted(series)}}


def _lineas(contenido: Iterable[bytes]) -> Iterator[str]:
    """El texto, línea por línea. Una que no acaba sale cortada al llegar a ``MAX_FILA``: ahí la detiene ``_con_tope``. Un retorno de
    carro suelto en la celda de una persona no es una línea nueva, y ``csv`` se niega a leerlo: vale como un espacio."""
    resto = ""
    for texto in codecs.iterdecode(contenido, "utf-8-sig", "replace"):
        *enteras, resto = (resto + texto).split("\n")
        yield from (linea.removesuffix("\r").replace("\r", " ") + "\n" for linea in enteras)
        if len(resto) >= MAX_FILA:
            yield resto
    if resto:
        yield resto.removesuffix("\r").replace("\r", " ")


def totales(partes: Iterable[bytes]) -> dict:
    """``cuenta`` sobre el único CSV del ZIP que llega en ``partes``. Nada de lo leído queda, ni en la memoria ni en el disco."""
    cuentas = []
    try:
        for nombre, contenido in entradas(partes):
            if nombre.lower().endswith(".csv"):
                if cuentas:
                    raise NoSeCuenta("el ZIP trae más de un archivo CSV y se esperaba uno")
                cuentas.append(cuenta(_lineas(contenido)))
    except ZipMalo as exc:
        raise NoSeCuenta(str(exc)) from exc
    if not cuentas:
        raise NoSeCuenta("el ZIP no trae ningún archivo CSV")
    return cuentas[0]
