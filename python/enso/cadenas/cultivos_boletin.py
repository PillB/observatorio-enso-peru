"""Lee los cuadros por región del boletín mensual «El Agro en Cifras» y del anuario «Producción agrícola», del MIDAGRI.

El boletín no da el mes: da lo acumulado desde que empieza la campaña (agosto, en la siembra) o el año (enero, en la cosecha), hoy y un año antes.
"""

from __future__ import annotations

import re
import unicodedata
import warnings
from pathlib import Path
from typing import Iterator, NamedTuple

Filas = list[list[object]]

CUADROS = (
    ("siembra", re.compile(r"superficie sembrada.*por region(?!.*segun mes)")),
    ("cosecha", re.compile(r"superficie cosechada.*por region")),
    ("produccion", re.compile(r"produccion de principales cultivos por region")),
)
#: Como los escribe cada edición, ya sin tildes, puntos ni guiones, y el nombre que usan las llegadas a Lima.
ALIMENTOS = {
    "aji": "aji", "ajo": "ajo", "arroz": "arroz", "arroz cascara": "arroz", "arveja grano": "arveja-grano-seco", "arveja seca": "arveja-grano-seco",
    "arveja grano seco": "arveja-grano-seco", "arveja verde": "arveja-verde", "arveja grano verde": "arveja-verde", "camote": "camote",
    "cebolla": "cebolla", "cebolla de cabeza": "cebolla", "frijol": "frijol", "frijol seco": "frijol", "frijol grano seco": "frijol",
    "haba grano": "haba-grano-seco", "haba seca": "haba-grano-seco", "haba grano seco": "haba-grano-seco", "limon": "limon", "limon sutil": "limon",
    "maiz a duro": "maiz-amarillo-duro", "maiz amarillo duro": "maiz-amarillo-duro", "maiz amilaceo": "maiz-amilaceo", "maiz choclo": "choclo",
    "mandarina": "mandarina", "mango": "mango", "naranja": "naranja", "oca": "oca", "olluco": "olluco", "palta": "palta", "papa": "papa",
    "papaya": "papaya", "pimiento": "pimiento", "pina": "pina", "platano": "platano", "quinua": "quinua", "tomate": "tomate", "trigo": "trigo",
    "yuca": "yuca", "zanahoria": "zanahoria", "zapallo": "zapallo",
}
#: En el cuadro de siembras, estas columnas suman dos o más cultivos que el anuario trae aparte. Se nota al comparar: 75 678 ha de «maíz amiláceo» en
#: octubre de 2020 son 76 184 de amiláceo y choclo. El frijol junta varios y no se pudo cuadrar con ninguna suma.
JUNTOS = {"maiz-amilaceo": "maiz-amilaceo-y-choclo", "arveja-grano-seco": "arveja-grano", "haba-grano-seco": "haba-grano", "frijol": "frijol-varios"}
#: Lima viene en dos filas que no se cruzan: la región sin la capital (``LIMA_REGION``) y Lima Metropolitana (``1501``).
LIMA_REGION = "15-region"
REGIONES = {
    "amazonas": "01", "ancash": "02", "apurimac": "03", "arequipa": "04", "ayacucho": "05", "cajamarca": "06", "callao": "07", "cusco": "08",
    "huancavelica": "09", "huanuco": "10", "ica": "11", "junin": "12", "la libertad": "13", "lambayeque": "14", "lima": LIMA_REGION,
    "lima metropolitana": "1501", "loreto": "16", "madre de dios": "17", "moquegua": "18", "pasco": "19", "piura": "20", "puno": "21",
    "san martin": "22", "tacna": "23", "tumbes": "24", "ucayali": "25", "nacional": "PE", "total nacional": "PE",
}
MESES = "ene feb mar abr may jun jul ago set oct nov dic".split()
FIN = re.compile(r"preliminar|fuente|elabora|direccion|sigue|contin|nota")
CULTIVO_MENSUAL = re.compile(r"mensual (?:promedio )?(?:de(?:l)? )?(.*?),? segun region")


class Acumulado(NamedTuple):
    variable: str
    alimento: str
    lugar: str
    inicio: int
    """Año en que empieza la campaña o el año agrícola."""
    meses: int
    edicion: str
    """Mes del boletín: ``2026-10``."""
    valor: float


def limpia(x: object) -> str:
    """Sin tildes, mayúsculas, puntos ni guiones de corte de línea («zana- horia»)."""
    texto = unicodedata.normalize("NFD", str(x if x is not None else "")).encode("ascii", "ignore").decode().lower()
    return " ".join(re.sub(r"(?<=[a-z])- (?=[a-z])", "", texto).replace(".", " ").split())


def hojas(archivo: Path) -> list[tuple[str, Filas]]:
    if archivo.suffix == ".xls":
        import xlrd

        return [(h.name, [h.row_values(i) for i in range(h.nrows)]) for h in xlrd.open_workbook(archivo).sheets()]
    import openpyxl

    with warnings.catch_warnings():
        warnings.simplefilter("ignore", UserWarning)        # extensiones de Excel que no traen datos
        libro = openpyxl.load_workbook(archivo, read_only=True, data_only=True)
        return [(h.title, [list(f) for f in h.iter_rows(values_only=True)]) for h in libro.worksheets]


def titulo(filas: Filas, cuantas: int = 4) -> str:
    return limpia(" ".join(str(c) for f in filas[:cuantas] for c in f if c not in (None, "")))


def _numero(x: object) -> float | None:
    return float(x) if isinstance(x, (int, float)) and not isinstance(x, bool) else None


def _bloques(cabecera: list[object]) -> list[tuple[int, dict[int, str]]]:
    """El cuadro repite la columna «Región» cada diez cultivos. Por cada repetición: dónde está y qué alimento hay en cada columna."""
    inicios = [j for j, c in enumerate(cabecera) if limpia(c) == "region"]
    return [(a, {j: ALIMENTOS[limpia(cabecera[j])] for j in range(a, b) if limpia(cabecera[j]) in ALIMENTOS})
            for a, b in zip(inicios, inicios[1:] + [len(cabecera)])]


def _filas_de_region(filas: Filas, columna: int) -> Iterator[tuple[str, int, list[object]]]:
    """Cada región ocupa dos filas: un año antes (0) y ahora (1). Solo la primera lleva el nombre."""
    lugar, orden = None, 0
    for f in filas:
        nombre = limpia(f[columna]) if columna < len(f) else ""
        if FIN.search(nombre):
            return
        if nombre:
            lugar, orden = REGIONES.get(nombre), 0
        elif any(_numero(c) is not None for c in f[columna + 1:]):
            orden += 1
        else:
            continue
        if lugar and orden < 2:
            yield lugar, orden, f


def por_region(filas: Filas) -> Iterator[tuple[str, int, str, float]]:
    """(lugar, 0 si es un año antes y 1 si es ahora, alimento, acumulado)."""
    cabeza = next((i for i, f in enumerate(filas[:12]) if any(limpia(c) == "region" for c in f)), None)
    if cabeza is None:
        return
    for columna, alimentos in _bloques(filas[cabeza]):
        for lugar, orden, f in _filas_de_region(filas[cabeza + 1:], columna):
            for j, alimento in alimentos.items():
                valor = _numero(f[j]) if j < len(f) else None
                if valor is not None:
                    yield lugar, orden, alimento, valor


def ciclo(variable: str, edicion: str) -> tuple[int, int]:
    """Año en que empezó lo que acumula la edición y cuántos meses lleva."""
    anio, mes = int(edicion[:4]), int(edicion[5:])
    if variable != "siembra":
        return anio, mes
    return (anio, mes - 7) if mes >= 8 else (anio - 1, mes + 5)


def boletin(edicion: str, libro: list[tuple[str, Filas]]) -> list[Acumulado]:
    sale: list[Acumulado] = []
    for variable, patron in CUADROS:
        filas = next((f for _, f in libro if patron.search(titulo(f))), None)
        if filas is None:
            raise ValueError(f"el boletín {edicion} no trae el cuadro de {variable} por región")
        inicio, meses = ciclo(variable, edicion)
        nombre = JUNTOS if variable == "siembra" else {}
        sale += [Acumulado(variable, nombre.get(a, a), lugar, inicio - 1 + orden, meses, edicion, v) for lugar, orden, a, v in por_region(filas)]
    return sale


def _cuadro_del_anuario(rotulo: str) -> tuple[str, str] | None:
    """(variable, alimento) de un cuadro mensual por región; nada si es otro cuadro."""
    nombres = {"superficie sembrada": "siembra", "superficie cosechada": "cosecha", "produccion mensual": "produccion"}
    variable = next((v for k, v in nombres.items() if k in rotulo), None)
    cultivo = CULTIVO_MENSUAL.search(rotulo)
    alimento = ALIMENTOS.get(cultivo.group(1)) if cultivo else None
    return (variable, alimento) if variable and alimento else None


def _mes(variable: str, anio: int, mes: int) -> str:
    """El anuario de 2023 trae la campaña de agosto de 2022 a julio de 2023."""
    return f"{anio - (variable == 'siembra' and mes >= 8)}-{mes:02d}"


def _cuadros_del_anuario(filas: Filas) -> Iterator[tuple[str, list[object], Filas]]:
    """(rótulo, fila con los meses, filas que siguen) de cada cuadro de la hoja. El rótulo puede ocupar varias filas antes de «Región»."""
    inicios = [i for i, f in enumerate(filas) if f and limpia(f[0]).startswith("cuadro")]
    for a, b in zip(inicios, inicios[1:] + [len(filas)]):
        cabecera = next((i for i in range(a, b) if filas[i] and limpia(filas[i][0]) == "region"), None)
        if cabecera is not None:
            yield titulo(filas[a:cabecera], cabecera - a), filas[cabecera], filas[cabecera + 1:b]


def _valores_del_anuario(cabecera: list[object], filas: Filas) -> Iterator[tuple[str, int, float]]:
    """(lugar, mes, valor); un hueco no es un cero."""
    columnas = {j: MESES.index(limpia(c)[:3]) + 1 for j, c in enumerate(cabecera) if limpia(c)[:3] in MESES}
    for f in filas:
        lugar = REGIONES.get(limpia(f[0])) if f else None
        for j, mes in columnas.items() if lugar else ():
            valor = _numero(f[j])
            if valor is not None:
                yield lugar, mes, valor


def anuario(anio: int, libro: list[tuple[str, Filas]]) -> dict[tuple[str, str, str, str], float]:
    """{(variable, alimento, lugar, mes): valor}."""
    sale: dict[tuple[str, str, str, str], float] = {}
    for rotulo, cabecera, filas in (c for _, hoja in libro for c in _cuadros_del_anuario(hoja)):
        que = _cuadro_del_anuario(rotulo)
        if que:
            sale.update({(*que, lugar, _mes(que[0], anio, mes)): v for lugar, mes, v in _valores_del_anuario(cabecera, filas)})
    return sale
