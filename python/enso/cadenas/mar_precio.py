"""¿El calor de la costa dice algo del precio en chacra seis meses después, que no diga ya lo que el precio venía haciendo?

La regla, escrita antes de juntar el mar con los precios, está en ``docs/tablero/cadenas/macro.md``.

    python -m enso.cadenas.mar_precio CARPETA MACRO-MENSUAL.csv SALIDA.csv     # con precio-chacra.csv.gz y precio-chacra-2001-2015.csv.gz
"""

from __future__ import annotations

import csv
import gzip
import sys
from pathlib import Path
from typing import NamedTuple

import numpy as np

from .macro_concurso import BLOQUES, CORTE, contra_los_signos
from .macro_datos import mes

ALIMENTOS = ("papa", "cebolla", "limon", "tomate", "camote")
CIERRE = "precio-chacra-cierre."
DESDE, HASTA = mes(2001, 1), mes(2025, 12)
ANIO, DISTANCIA, TARDA_PRECIO, TARDA_MAR = 12, 6, 2, 3
MIN_LUGARES, AGOSTO = 3, 7
PIDE, CUANTOS = 5.0, 3
#: Alzas puestas a mano, en logaritmo por cada grado.
DANIOS = (0.0, 0.05, 0.10, 0.20)


class Filas(NamedTuple):
    """Una por mes de origen: lo que pasó, y lo que se sabía."""

    origen: np.ndarray
    y: np.ndarray
    sabia: np.ndarray


def _precios(archivo: Path, serie: str, valor: str, prefijo: str = "") -> list[tuple[str, str, int, float]]:
    with gzip.open(archivo, "rt", encoding="utf-8", newline="") as f:
        return [(r[serie].removeprefix(prefijo), r["lugar"], mes(int(r["fecha"][:4]), int(r["fecha"][5:7])) - DESDE, float(r[valor]))
                for r in csv.DictReader(f) if r[serie].startswith(prefijo) and r["lugar"] != "PE"]


def lee(carpeta: Path) -> dict[str, list[np.ndarray]]:
    """De cada alimento, dos tablas (mes, departamento) en logaritmo, una por archivo: nunca se resta un precio de una con el de otra."""
    sale: dict[str, list[np.ndarray]] = {a: [] for a in ALIMENTOS}
    for filas in (_precios(carpeta / "precio-chacra-2001-2015.csv.gz", "alimento", "soles_kilo"), _precios(carpeta / "precio-chacra.csv.gz", "serie", "valor", CIERRE)):
        for a in ALIMENTOS:
            suyas = [f for f in filas if f[0] == a and 0 <= f[2] <= HASTA - DESDE and f[3] > 0]
            lugares = sorted({f[1] for f in suyas})
            tabla = np.full((HASTA - DESDE + 1, len(lugares)), np.nan)
            for _, lugar, t, v in suyas:
                tabla[t, lugares.index(lugar)] = np.log(v)
            sale[a].append(tabla)
    return sale


def _cambio(tablas: list[np.ndarray], ahora: int, antes: int) -> float:
    """La mediana de los departamentos con los dos precios, de la tabla que los tenga."""
    for t in tablas:
        if antes >= 0 and ahora < len(t):
            d = t[ahora] - t[antes]
            if np.isfinite(d).sum() >= MIN_LUGARES:
                return float(np.nanmedian(d))
    return float("nan")


def filas(tablas: list[np.ndarray]) -> Filas:
    o = np.arange(ANIO + TARDA_PRECIO, HASTA - DESDE - DISTANCIA + 1)
    y = np.array([_cambio(tablas, t + DISTANCIA, t + DISTANCIA - ANIO) for t in o])
    ya = np.array([_cambio(tablas, t - TARDA_PRECIO, t + DISTANCIA - ANIO) for t in o])
    anual = np.array([_cambio(tablas, t - TARDA_PRECIO, t - TARDA_PRECIO - ANIO) for t in o])
    sirve = np.isfinite(y) & np.isfinite(ya) & np.isfinite(anual)
    return Filas(o[sirve] + DESDE, y[sirve], np.column_stack([ya, anual])[sirve])


def errores(f: Filas, mar: np.ndarray) -> dict[str, np.ndarray]:
    """El error absoluto de cada origen, aprendiendo sin su campaña ni los doce meses de cada lado."""
    campania, sale = (f.origen - AGOSTO) // ANIO, {k: np.zeros(len(f.y)) for k in ("usual", "regla", "mar")}
    for c in np.unique(campania):
        es, primero = campania == c, c * ANIO + AGOSTO
        de = (f.origen < primero - ANIO) | (f.origen >= primero + 2 * ANIO)
        fase = f.origen % ANIO
        usual = np.array([f.sabia[de & (fase == k), 0].mean() for k in range(ANIO)])
        sabia = np.column_stack([np.ones(len(f.y)), f.sabia[:, 0] - usual[fase], f.sabia[:, 1]])
        for nombre, x in (("usual", sabia[:, :1]), ("regla", sabia), ("mar", np.column_stack([sabia, mar]))):
            b = np.linalg.lstsq(x[de], f.y[de], rcond=None)[0]
            sale[nombre][es] = abs(f.y[es] - x[es] @ b)
    return sale


class Juicio(NamedTuple):
    #: Cuánto menos falla con el mar, en %, por alimento.
    gana: dict[str, float]
    p: float

    @property
    def pasa(self) -> bool:
        return sum(g >= PIDE for g in self.gana.values()) >= CUANTOS and self.p <= CORTE


def juzga(todas: dict[str, Filas], icen: np.ndarray, desde: int, danio: float = 0.0) -> Juicio:
    """``icen``: una cifra por mes desde ``desde``. ``danio``: se pone a mano sobre lo que pasó."""
    gana, por_mes = {}, {}
    for a, f in todas.items():
        mar = icen[f.origen - TARDA_MAR - desde]
        e = errores(f._replace(y=f.y + danio * mar), mar)
        gana[a] = 100 * float(1 - e["mar"].mean() / e["regla"].mean())
        for o, d in zip(f.origen, (e["regla"] - e["mar"]) / e["regla"].mean()):
            por_mes.setdefault(int(o), []).append(d)
    serie = np.array([np.mean(por_mes[o]) for o in sorted(por_mes)])
    return Juicio(gana, float(contra_los_signos(np.array([[x.mean()] for x in np.array_split(serie, BLOQUES)]))[0]))


def se_veria(todas: dict[str, Filas], icen: np.ndarray, desde: int) -> dict[float, tuple[int, int]]:
    """Con el índice corrido años enteros, tres o más, para que no sea el de verdad: cuántas veces pasa cada alza puesta a mano, y de cuántas."""
    anios = len(icen) // ANIO
    corridos = [np.roll(icen[:anios * ANIO], ANIO * k) for k in range(3, anios - 2)]
    return {d: (sum(juzga(todas, c, desde, d).pasa for c in corridos), len(corridos)) for d in DANIOS}


def main(argv: list[str]) -> int:
    todas = {a: filas(t) for a, t in lee(Path(argv[0])).items()}
    with open(argv[1], encoding="utf-8", newline="") as f:
        indice = [(mes(int(r["fecha"][:4]), int(r["fecha"][5:7])), float(r["valor"])) for r in csv.DictReader(f) if r["serie"] == "icen"]
    desde, icen = indice[0][0], np.array([v for _, v in indice])
    with open(argv[2], "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["que", "cual", "valor", "de"])
        w.writerows([["pasa_con_alza_puesta", d, *v] for d, v in se_veria(todas, icen, desde).items()])
        j = juzga(todas, icen, desde)
        for a, x in todas.items():
            e = errores(x, icen[x.origen - TARDA_MAR - desde])
            w.writerow(["gana_con_el_mar", a, round(j.gana[a], 1), len(x.y)])
            w.writerow(["gana_la_regla_a_lo_usual", a, round(100 * float(1 - e["regla"].mean() / e["usual"].mean()), 1), len(x.y)])
        w.writerow(["p_de_los_cinco", "", round(j.p, 3), ""])
        w.writerow(["pasa", "", "si" if j.pasa else "no", ""])
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
