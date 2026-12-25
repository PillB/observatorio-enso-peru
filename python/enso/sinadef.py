"""Muertes por mes y departamento, contadas sobre el archivo abierto del SINADEF (Minsa).

El archivo trae una línea por persona fallecida, con su edad, su distrito y sus causas. Aquí esas líneas se cuentan y se
descartan: solo salen totales. Lo corre el recolector del Perú (``tools.peru_collector``), porque el Minsa no le responde a un
servidor fuera del país. Las líneas no se guardan en ese equipo ni salen de él; el tablero lee los totales
(``enso.tablero.ext_defunciones``).
"""

from __future__ import annotations

import csv
import io
import re
import zipfile
from collections import Counter
from typing import BinaryIO, Iterable

#: El enlace de descarga que da el portal de datos abiertos.
URL = "https://files.minsa.gob.pe/s/RjeWiJt2wX3pMdG/download"
#: Con qué dirección queda el resultado en el índice del recolector: no es el archivo, es lo que se contó en él.
TOTALES = f"{URL}#totales-por-mes"
ESQUEMA = "enso-defunciones/1"
MAX_BYTES = 500_000_000
#: Los que usa la comparación (``ext_defunciones._desde``): los 36 meses anteriores al que se compara, que puede ser de un año antes.
ANIOS = 5
#: Más líneas sin fecha o con otro número de columnas que esto no son descuidos: el archivo cambió.
PARTE_ILEGIBLE = 0.001
#: Un día con menos muertes que esta parte de un día promedio no está cargado: recién empieza, o es una fecha mal escrita.
PARTE_DE_UN_DIA = 0.10
FECHA, DEPARTAMENTO = "FECHA", "DEPARTAMENTO_FALLECIMIENTO"
SIN_REGISTRO = "SIN REGISTRO"
DIA = re.compile(r"20[0-9]{2}-(0[1-9]|1[0-2])-[0-3][0-9]")


def _columnas(cabecera: list[str]) -> tuple[int, int]:
    faltan = [c for c in (FECHA, DEPARTAMENTO) if c not in cabecera]
    if faltan:
        raise ValueError(f"el archivo ya no trae la columna {', '.join(faltan)}")
    return cabecera.index(FECHA), cabecera.index(DEPARTAMENTO)


def _dias(lineas: Iterable[str]) -> tuple[Counter, int]:
    """((departamento, día) → muertes, líneas leídas). Lo demás de cada línea no se mira."""
    tabla = csv.reader(lineas)
    cabecera = next(tabla, [])
    fecha, departamento = _columnas(cabecera)
    dias: Counter = Counter()
    filas = 0
    for fila in tabla:
        filas += 1
        if len(fila) == len(cabecera) and DIA.fullmatch(fila[fecha]):
            dias[fila[departamento].strip() or SIN_REGISTRO, fila[fecha]] += 1
    return dias, filas


def _hasta(dias: Counter) -> str:
    """El último día cargado. No es el mayor del archivo: una sola fecha mal escrita, del año que viene, lo detendría todo."""
    por_dia: Counter = Counter()
    for (_, dia), n in dias.items():
        por_dia[dia] += n
    minimo = sum(por_dia.values()) / len(por_dia) * PARTE_DE_UN_DIA
    return max(dia for dia, n in por_dia.items() if n >= minimo)


def cuenta(lineas: Iterable[str]) -> dict:
    """{«hasta», «filas», «ilegibles», «series»: departamento → mes → muertes}, con los nombres tal como vienen."""
    dias, filas = _dias(lineas)
    ilegibles = filas - sum(dias.values())
    if not dias or ilegibles > filas * PARTE_ILEGIBLE:
        raise ValueError(f"no se leen {ilegibles} de {filas} líneas")
    hasta = _hasta(dias)
    desde = f"{int(hasta[:4]) - ANIOS + 1}-01"
    series: dict[str, Counter] = {}
    for (lugar, dia), n in dias.items():
        if desde <= dia <= hasta:
            series.setdefault(lugar, Counter())[dia[:7]] += n
    return {"esquema": ESQUEMA, "fuente": URL, "hasta": hasta, "filas": filas, "ilegibles": ilegibles,
            "series": {k: dict(sorted(series[k].items())) for k in sorted(series)}}


def totales(archivo: BinaryIO) -> dict:
    """``cuenta`` sobre el único CSV del ZIP, leído de a poco."""
    with zipfile.ZipFile(archivo) as z:
        tablas = [n for n in z.namelist() if n.lower().endswith(".csv")]
        if len(tablas) != 1:
            raise ValueError(f"el ZIP trae {len(tablas)} archivos CSV y se esperaba uno")
        with z.open(tablas[0]) as crudo:
            return cuenta(io.TextIOWrapper(crudo, "utf-8-sig", errors="replace", newline=""))
