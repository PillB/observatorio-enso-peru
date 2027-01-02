"""El Niño y la economía con una cifra por año, desde 1950: qué se alcanzaría a ver con los eventos viejos, y cuánto costó lo que rompió cada uno.

    python -m tools.cadenas_macro_anual baja CARPETA              # macro-anual.csv: PBI, campo, pesca y tipo de cambio, del BCRP
    python -m tools.cadenas_macro_anual potencia CARPETA          # macro-anual-potencia.csv: pide también macro-mensual.csv, por el índice de la costa
    python -m tools.cadenas_macro_anual danios CARPETA            # macro-danios.csv: lee macro-danios-fuentes.csv, copiada a mano de cada documento

La regla, escrita antes de mirar, y lo que salió están en ``docs/tablero/cadenas/macro.md``.
"""

from __future__ import annotations

import csv
import sys
from datetime import date
from itertools import product
from pathlib import Path

import numpy as np

from enso.cadenas import macro_anual as an
from enso.cadenas import macro_danios as da
from enso.cadenas import macro_datos as d
from enso.cadenas import macro_efecto as e
from tools import cadenas_macro as mensual

ANUAL, POTENCIA, FUENTES, DANIOS = "macro-anual.csv", "macro-anual-potencia.csv", "macro-danios-fuentes.csv", "macro-danios.csv"
#: Nombre corto: (código del BCRP, cómo termina su nombre).
SERIES = {"pbi": ("PM05000AA", "(millones S/ de 2007) - PBI"), "campo": ("PM04986AA", "(millones S/ de 2007) - Agropecuario"), "pesca": ("PM04989AA", "(millones S/ de 2007) - Pesca"),
          "nominal": ("PM04946AA", "(millones S/) - PBI"), "cambio": ("PM05242PA", "Bancario (promedio del periodo) - Venta")}
#: Primer año con índice y sus dos de atrás.
DESDE = 1952
HIPERINFLACION, PANDEMIA = (1988, 1992), (2020, 2022)
#: Puntos por grado de ese año, del anterior y del de más atrás.
TAMANOS = {"nada": (0, 0, 0), "Banco Central": mensual.PUBLICADOS["Banco Central"], "1, y vuelve": (-1, 1, 0), "2, y vuelve": (-2, 2, 0), "3, y vuelve": (-3, 3, 0),
           "BIS 1276 si durara el año": mensual.PUBLICADOS["BIS 1276"]}


def _una(codigo: str, final: str) -> dict[int, float]:
    doc = mensual._pide(f"{d.SITIO}/{codigo}/json/1950/{date.today().year}/esp")
    if not doc["config"]["series"][0]["name"].endswith(final):
        raise ValueError(f"{codigo} ya no es «{final}»: {doc['config']['series'][0]['name']}")
    return {int(p["name"]): float(p["values"][0]) for p in doc["periods"] if p["values"][0] != d.SIN_DATO}


def baja(carpeta: Path) -> None:
    with (carpeta / ANUAL).open("w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["serie", "anio", "valor"])
        w.writerows([k, a, repr(v)] for k, x in SERIES.items() for a, v in sorted(_una(*x).items()))


def lee(carpeta: Path) -> dict[str, dict[int, float]]:
    sale: dict[str, dict[int, float]] = {}
    with (carpeta / ANUAL).open() as f:
        for r in csv.DictReader(f):
            sale.setdefault(r["serie"], {})[int(r["anio"])] = float(r["valor"])
    return sale


def indice(carpeta: Path) -> np.ndarray:
    """El promedio de cada año entero, desde 1950."""
    v = mensual.lee(carpeta)["icen"].valor
    return v[:len(v) // 12 * 12].reshape(-1, 12).mean(axis=1)


def _sin(y: np.ndarray, anios: np.ndarray, tramo: tuple[int, int], fuera: bool) -> np.ndarray:
    return np.where(fuera & (anios >= tramo[0]) & (anios <= tramo[1]), np.nan, y)


def potencia(carpeta: Path) -> None:
    """Doce maneras de limpiar. Si ni la mejor llega a 50 de 100 con el tamaño del Banco Central, no se estima nada."""
    pbi, x = lee(carpeta)["pbi"], indice(carpeta)
    anios = np.arange(DESDE, max(pbi) + 1)
    y = an.crece(np.array([pbi[a] for a in range(DESDE - 1, max(pbi) + 1)]))[1:]
    desde = DESDE - 1950
    real, historias = an.causas(x)[desde:desde + len(y)], an.falsas(x, desde, len(y))
    with (carpeta / POTENCIA).open("w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["ondas", "sin_1988_1992", "sin_2020_2022", *TAMANOS])
        for ondas, hiper, pandemia in product((0, e.ONDAS, 10), (0, 1), (0, 1)):
            limpia = _sin(_sin(y, anios, HIPERINFLACION, bool(hiper)), anios, PANDEMIA, bool(pandemia))
            w.writerow([ondas, hiper, pandemia, *(round(v) for v in an.potencia(limpia, real, historias, list(TAMANOS.values()), ondas))])


def danios(carpeta: Path) -> None:
    s = lee(carpeta)
    hoy = max(s["nominal"])
    anios = {a: da.Anio(s["nominal"][a], s["pbi"][a], s["cambio"][a]) for a in range(1990, hoy + 1)}
    with (carpeta / FUENTES).open() as f, (carpeta / DANIOS).open("w", newline="") as g:
        w = csv.writer(g)
        w.writerow(["evento", "que", "millones_de_soles", "pct_del_pbi", f"millones_de_soles_de_{hoy}", "fuente"])
        for r in csv.DictReader(f):
            p = da.pesa(float(r["monto"]), r["moneda"], int(r["anio"]), anios, hoy)
            w.writerow([r["evento"], r["que"], round(p.soles), round(p.del_pbi, 2), round(p.de_hoy), r["fuente"]])


def main(args: list[str]) -> int:
    hace = {"baja": baja, "potencia": potencia, "danios": danios}.get(args[0] if len(args) == 2 else "")
    if hace is None:
        print(__doc__, file=sys.stderr)
        return 2
    hace(Path(args[1]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
