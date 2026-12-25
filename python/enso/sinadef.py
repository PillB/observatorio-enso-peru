"""Muertes por mes y departamento, contadas sobre el archivo abierto del SINADEF (Minsa).

El archivo trae una línea por persona fallecida, con su edad, su distrito y sus causas. Aquí esas líneas se cuentan y se
descartan: solo salen totales, y ningún texto del archivo. Un departamento que no está en ``LUGARES`` se cuenta como «OTRO LUGAR»:
en una línea corrida, esa celda puede traer el nombre de una persona. Lo corre el recolector del Perú (``tools.peru_collector``),
porque el Minsa no le responde a un servidor fuera del país. Las líneas no se guardan en ese equipo ni salen de él.

Aquí no se decide si la cuenta es buena: eso lo hace el tablero (``enso.tablero.ext_defunciones``), que se corrige sin tener que
actualizar el programa de ese equipo.
"""

from __future__ import annotations

import csv
import io
import re
import time
import unicodedata
import zipfile
from collections import Counter
from typing import BinaryIO, Iterable, Iterator, TextIO

#: El enlace de descarga que da el portal de datos abiertos.
URL = "https://files.minsa.gob.pe/s/RjeWiJt2wX3pMdG/download"
#: Con qué dirección queda el resultado en el índice del recolector: no es el archivo, es lo que se contó en él.
TOTALES = f"{URL}#totales-por-mes"
ESQUEMA = "enso-defunciones/1"
#: Topes del ZIP, de su tabla sin comprimir y de cada línea: un archivo dañado no puede llenar la memoria del equipo, que esa
#: noche todavía no subió la copia de las demás fuentes.
MAX_BYTES, MAX_TABLA, MAX_LINEA = 500_000_000, 2_000_000_000, 100_000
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


def _columnas(cabecera: list[str]) -> tuple[int, int]:
    faltan = [c for c in (FECHA, DEPARTAMENTO) if c not in cabecera]
    if faltan:
        raise ValueError(f"el archivo ya no trae la columna {', '.join(faltan)}")
    return cabecera.index(FECHA), cabecera.index(DEPARTAMENTO)


def _lugar(celda: str) -> str:
    letras = unicodedata.normalize("NFKD", celda.upper())
    limpia = " ".join("".join(c for c in letras if not unicodedata.combining(c)).split())
    return limpia if limpia in LUGARES else OTRO if limpia else SIN_REGISTRO


def _dias(lineas: Iterable[str]) -> tuple[Counter, int]:
    """((departamento, día) → muertes, líneas leídas). Lo demás de cada línea no se mira."""
    tabla = csv.reader(lineas)
    cabecera = next(tabla, [])
    fecha, departamento = _columnas(cabecera)
    crudas: Counter = Counter()
    filas = 0
    for fila in tabla:
        filas += 1
        if len(fila) == len(cabecera) and DIA.fullmatch(fila[fecha]):
            crudas[fila[departamento], fila[fecha]] += 1
    dias: Counter = Counter()
    for (celda, dia), n in crudas.items():
        dias[_lugar(celda), dia] += n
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
        raise ValueError(f"ninguna de sus {filas} líneas se puede leer")
    hasta = _hasta(dias)
    desde = f"{int(hasta[:4]) - ANIOS + 1}-01"
    series: dict[str, Counter] = {}
    for (lugar, dia), n in dias.items():
        if desde <= dia <= hasta:
            series.setdefault(lugar, Counter())[dia[:7]] += n
    return {"esquema": ESQUEMA, "fuente": URL, "hasta": hasta, "filas": filas, "ilegibles": filas - sum(dias.values()),
            "series": {k: dict(sorted(series[k].items())) for k in sorted(series)}}


def _lineas(texto: TextIO, fin: float) -> Iterator[str]:
    while linea := texto.readline(MAX_LINEA):
        if len(linea) == MAX_LINEA:
            raise ValueError(f"una de sus líneas pasa de {MAX_LINEA} letras")
        if time.monotonic() > fin:
            raise TimeoutError("contar el archivo pasó su plazo")
        yield linea


def totales(archivo: BinaryIO, segundos: float) -> dict:
    """``cuenta`` sobre el único CSV del ZIP, leído de a poco y en no más de ``segundos``."""
    fin = time.monotonic() + segundos
    with zipfile.ZipFile(archivo) as z:
        tablas = [i for i in z.infolist() if i.filename.lower().endswith(".csv")]
        if len(tablas) != 1:
            raise ValueError(f"el ZIP trae {len(tablas)} archivos CSV y se esperaba uno")
        if tablas[0].file_size > MAX_TABLA:
            raise ValueError(f"su tabla pasa de {MAX_TABLA // 1_000_000} MB")
        with z.open(tablas[0]) as crudo:
            return cuenta(_lineas(io.TextIOWrapper(crudo, "utf-8-sig", errors="replace", newline=""), fin))
