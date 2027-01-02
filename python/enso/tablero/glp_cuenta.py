"""Lee la lista de precios de GLP de OSINERGMIN fila por fila y se queda solo con qué días registró cada grifo.

El archivo trae la razón social, el RUC y la dirección de cada grifo. De cada fila se miran nueve casillas, ninguna de esas tres;
el código del grifo solo sirve para no contarlo dos veces y vive en la memoria mientras dura la lectura. Nada de una fila se
escribe, se imprime ni va en el texto de un error: los errores dicen cuántas filas y de qué clase
(``test_glp_privacidad.py`` lo comprueba con filas inventadas).
"""

from __future__ import annotations

import csv
import json
import re
import unicodedata
from collections import Counter
from datetime import date
from functools import lru_cache
from itertools import dropwhile
from pathlib import Path
from typing import Iterable, Iterator

UBIGEO = Path(__file__).resolve().parents[1] / "data" / "ubigeo.json"
COLUMNAS = ("ACTIVIDAD", "REGISTRO DE HIDROCARBUROS", "DEPARTAMENTO", "PROVINCIA", "FECHA DE REGISTRO", "PRODUCTO", "TIPO DE CLIENTE",
            "PRECIO DE VENTA SOLES", "UNIDAD")
#: Como escribe OSINERGMIN lo que el INEI escribe de otra manera.
OTROS_NOMBRES = {("PROV CONST DEL CALLAO", "PROV CONST DEL CALLAO"): "0701", ("ANCASH", "ANTONIO RAIMONDI"): "0203", ("ICA", "NASCA"): "1103"}
NO_ES_GRIFO = re.compile("MAYORISTA|PLANTA|COMERCIALIZADOR|PRODUCTOR|IMPORTADOR|CONSUMIDOR|DISTRIBUIDOR")
FECHA = re.compile(r"(\d{4})[-/](\d\d)[-/](\d\d)(?:[ T](\d\d):\d\d(?::\d\d)?(?:\.\d+)?)?$")
PRECIO = re.compile(r"\d+([.,]\d+)?$")
#: Una fila es de unos 950 bytes. Sin un salto de línea en todo esto, no es la lista.
FILA_MAXIMA = 1 << 20


class ArchivoRaro(RuntimeError):
    """El archivo no es el de siempre. ``motivo``: «formato» o «cortado», los del contrato."""

    def __init__(self, motivo: str, dice: str):
        super().__init__(dice)
        self.motivo = motivo


class ArchivoVacio(ArchivoRaro):
    """No trae nada. Si lo mandó el servidor, es que no la mandó: lo de antes sigue valiendo (``glp_red``)."""

    def __init__(self):
        super().__init__("cortado", "llegó vacío")


@lru_cache(maxsize=4096)
def limpia(texto: str) -> str:
    """Mayúsculas, sin tildes y con un solo espacio entre palabras."""
    sin = "".join(c for c in unicodedata.normalize("NFKD", texto.upper()) if not unicodedata.combining(c))
    return " ".join(re.sub("[^A-Z0-9]+", " ", sin).split())


@lru_cache(maxsize=1)
def provincias() -> dict[tuple[str, str], str]:
    """(departamento, provincia) → ubigeo."""
    u = json.loads(UBIGEO.read_text(encoding="utf-8"))
    dep = {d["ubigeo"]: limpia(d["name"]) for d in u["departments"]}
    return {(dep[p["ubigeo"][:2]], limpia(p["name"])): p["ubigeo"] for p in u["provinces"]} | OTROS_NOMBRES


def lineas(trozos: Iterable[bytes]) -> Iterator[bytes]:
    """Las líneas enteras de un texto que llega en trozos; la última, aunque no termine en salto."""
    queda = b""
    for trozo in trozos:
        *enteras, queda = (queda + trozo).split(b"\n")
        yield from enteras
        if len(queda) > FILA_MAXIMA:
            raise ArchivoRaro("formato", "una línea pasa de 1 MB: no es la lista de precios")
    if queda:
        yield queda


def casillas(linea: bytes) -> list[str]:
    texto = linea.decode("utf-8", "replace").rstrip("\r\n")
    return next(csv.reader([texto], delimiter=";"), []) if '"' in texto else texto.split(";")


def _es_glp_de_carro(producto: str, unidad: str) -> bool:
    return "CILINDRO" not in producto and (producto.endswith("GLP G") or unidad.startswith("GALON"))


def _dia(texto: str) -> tuple[int, int] | None:
    """(el día, su hora) de la fecha de registro, que viene en hora de Lima."""
    m = FECHA.match(texto.strip())
    try:
        return date(int(m[1]), int(m[2]), int(m[3])).toordinal(), int(m[4] or 0)
    except (TypeError, ValueError):
        return None


class Lector:
    """Recibe el encabezado y las filas. ``registros``: {(provincia, grifo): los días en que registró}."""

    def __init__(self, encabezado: bytes):
        nombres = [limpia(c) for c in casillas(encabezado.removeprefix(b"\xef\xbb\xbf"))]
        faltan = [c for c in COLUMNAS if c not in nombres]
        if faltan:  # se nombran las que se buscaban, no lo que llegó
            raise ArchivoRaro("formato", f"faltan columnas: {', '.join(faltan)}")
        self._en, self._ancho = [nombres.index(c) for c in COLUMNAS], len(nombres)
        self.registros: dict[tuple, set[int]] = {}
        self.filas, self.malas, self.por_dia, self.horas = 0, Counter(), Counter(), {}
        self.desorden = 0
        self._ultimo = 0

    def recibe(self, linea: bytes) -> None:
        if not linea.strip():
            return
        self.filas += 1
        fila = casillas(linea)
        if len(fila) != self._ancho:
            self.malas["otro número de casillas"] += 1
            return
        actividad, grifo, dep, prov, cuando, producto, cliente, precio, unidad = (fila[k] for k in self._en)
        if not self._sirve(actividad, producto, cliente, unidad):
            return
        dia, codigo = _dia(cuando), grifo.strip().split("-")[0]
        if not dia or not codigo or not PRECIO.match(precio.strip()):
            self.malas["sin fecha, código o precio que se entienda"] += 1
            return
        self._anota(provincias().get((limpia(dep), limpia(prov))), (dep, prov, codigo), *dia)

    @staticmethod
    def _sirve(actividad: str, producto: str, cliente: str, unidad: str) -> bool:
        return (_es_glp_de_carro(limpia(producto), limpia(unidad)) and limpia(cliente) == "USUARIO FINAL"
                and not NO_ES_GRIFO.search(limpia(actividad)))

    def _anota(self, ubigeo: str | None, quien: tuple, dia: int, hora: int) -> None:
        self.registros.setdefault((ubigeo, quien[2] if ubigeo else quien), set()).add(dia)
        self.por_dia[dia] += 1
        self.horas[dia] = max(hora, self.horas.get(dia, 0))
        self.desorden += dia < self._ultimo
        self._ultimo = dia

    def corta_la_ultima(self, linea: bytes) -> bool:
        """Si la última línea quedó a medias."""
        return len(casillas(linea)) != self._ancho


def _en_blanco(linea: bytes) -> bool:
    return not linea.strip(b"\xef\xbb\xbf \r")


def lee(trozos: Iterable[bytes], encabezado: bytes | None = None) -> Lector:
    """Todo el archivo, o su parte final si ya se tiene el encabezado: entonces la primera línea está a medias y no cuenta."""
    filas = lineas(trozos)
    if encabezado is None:
        filas = dropwhile(_en_blanco, filas)
    primera = next(filas, None)
    if primera is None:
        raise ArchivoVacio()
    lector, anterior = Lector(primera if encabezado is None else encabezado), None
    for linea in filas:
        if anterior is not None:
            lector.recibe(anterior)
        anterior = linea
    if anterior is None and encabezado is None:  # solo el encabezado: ``glp.tramo`` dice si es la lista nueva de enero
        return lector
    if anterior is None or lector.corta_la_ultima(anterior):
        raise ArchivoRaro("cortado", f"la última fila está incompleta, después de {lector.filas} filas")
    lector.recibe(anterior)
    return lector
