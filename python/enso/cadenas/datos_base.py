"""Lo común de las series que alimentan «cadenas»: la forma del archivo, los nombres, los lugares y desde cuándo se supo cada dato.

Cada archivo tiene cinco columnas, ``serie,lugar,fecha,valor,publicado`` (``docs/tablero/cadenas/datos.md``). Dos reglas valen para todos:

* **Un hueco no se escribe.** Un cero solo sale si la fuente informó ese día y dijo, o dejó ver, que no hubo nada.
* **``publicado`` es el primer día en que alguien pudo leer el dato.** Si la fuente no guarda versiones, es la fecha más su atraso usual, y su
  nota lo dice. Un modelo solo puede usar lo que ya estaba publicado: poner una fecha temprana lo haría parecer mejor de lo que es.
"""

from __future__ import annotations

import csv
import gzip
import io
import json
import math
import re
import unicodedata
from datetime import date, timedelta
from functools import lru_cache
from pathlib import Path
from typing import Iterable, Iterator, NamedTuple

COLUMNAS = ("serie", "lugar", "fecha", "valor", "publicado")
PAIS, LIMA_MAYOR = "PE", "lima-mayor"
SERIE = re.compile(r"[a-z0-9]+(-[a-z0-9]+)*(\.[a-z0-9]+(-[a-z0-9]+)*){1,3}")
LUGAR = re.compile(r"PE|lima-mayor|\d{2}|\d{4}|\d{6}")
UBIGEO = Path(__file__).resolve().parents[1] / "data" / "ubigeo.json"


class Fila(NamedTuple):
    serie: str
    lugar: str
    fecha: date
    valor: float
    publicado: date


def ficha(texto: str) -> str:
    """«Papa Blanca» → ``papa-blanca``: sin tildes, en minúscula y con guiones."""
    llano = unicodedata.normalize("NFKD", str(texto)).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "-", llano).strip("-")


def lunes(dia: date) -> date:
    return dia - timedelta(days=dia.weekday())


# --- Los lugares ----------------------------------------------------------------------------------------------------------

@lru_cache(maxsize=1)
def _lugares() -> dict[tuple[str, str], str]:
    """(departamento, provincia) → código, y (departamento, "") → código. Los nombres van como ficha."""
    crudo = json.loads(UBIGEO.read_text(encoding="utf-8"))
    deps = {d["ubigeo"]: ficha(d["name"]) for d in crudo["departments"]}
    return {**{(n, ""): c for c, n in deps.items()}, **{(deps[p["ubigeo"][:2]], ficha(p["name"])): p["ubigeo"] for p in crudo["provinces"]}}


def codigo(departamento: str, provincia: str = "") -> str | None:
    """El UBIGEO de un departamento o de una provincia escritos de cualquier forma. ``None`` si no existe: no se adivina."""
    return _lugares().get((ficha(departamento), ficha(provincia)))


def departamentos() -> list[str]:
    return sorted(c for (_, prov), c in _lugares().items() if not prov)


# --- El archivo ------------------------------------------------------------------------------------------------------------

def _falla(f: Fila) -> str:
    """Qué le falta a una fila para cumplir el contrato. Vacío si cumple."""
    if not SERIE.fullmatch(f.serie):
        return "el nombre de la serie"
    if not LUGAR.fullmatch(f.lugar):
        return "el lugar"
    if not math.isfinite(f.valor):
        return "el valor"
    return "" if f.publicado >= f.fecha else "«publicado», que es anterior a la fecha"


def revisa(filas: Iterable[Fila]) -> Iterator[Fila]:
    """Deja pasar las filas que cumplen y se detiene en la primera que no. Dos valores para un mismo día también lo detienen."""
    vistas: set[tuple] = set()
    for f in filas:
        if (mal := _falla(f)):
            raise ValueError(f"una fila no cumple el contrato de datos.md; está mal {mal}: {f}")
        clave = (f.serie, f.lugar, f.fecha)
        if clave in vistas:
            raise ValueError(f"dos valores para la misma serie, lugar y fecha: {f}")
        vistas.add(clave)
        yield f


def escribe(sale: Path, filas: Iterable[Fila]) -> int:
    """Escribe el archivo ordenado y comprimido, siempre igual con las mismas filas. Dice cuántas fueron."""
    listas = sorted(revisa(filas))
    if not listas:
        raise ValueError(f"{sale.name} saldría vacío: no se escribe, y queda el anterior")
    texto = io.StringIO()
    salida = csv.writer(texto, lineterminator="\n")
    salida.writerow(COLUMNAS)
    salida.writerows((f.serie, f.lugar, f.fecha.isoformat(), f"{f.valor:.6g}", f.publicado.isoformat()) for f in listas)
    sale.parent.mkdir(parents=True, exist_ok=True)
    sale.write_bytes(gzip.compress(texto.getvalue().encode(), 6, mtime=0))
    return len(listas)


def lee(entra: Path) -> Iterator[Fila]:
    with gzip.open(entra, "rt", encoding="utf-8", newline="") as texto:
        filas = csv.reader(texto)
        if tuple(next(filas)) != COLUMNAS:
            raise ValueError(f"{entra.name} no trae las columnas {COLUMNAS}")
        for serie, lugar, fecha, valor, publicado in filas:
            yield Fila(serie, lugar, date.fromisoformat(fecha), float(valor), date.fromisoformat(publicado))
