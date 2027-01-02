"""El sistema de combustible, luz y comida contra las reglas simples. Orígenes de 2000 a 2016: lo de 2017 en adelante lo abre la validación.

    python -m tools.cadenas_sistema baja CARPETA PRECIOS-DEL-MUNDO.xlsx   # sistema-mensual.csv; pide openpyxl y el macro-mensual.csv de la misma carpeta
    python -m tools.cadenas_sistema corre CARPETA                         # sistema-centros.csv
    python -m tools.cadenas_sistema juzga CARPETA                         # sistema.csv y sistema-detalle.csv

El libro es el «Pink Sheet» mensual del Banco Mundial: https://www.worldbank.org/en/research/commodity-markets
``ENSAYO=1`` revuelve los años, para probar el código sin ver nada. La regla está en ``docs/tablero/cadenas/macro.md``.
"""

from __future__ import annotations

import csv
import os
import sys
from concurrent.futures import ProcessPoolExecutor
from functools import partial
from pathlib import Path
from typing import NamedTuple

import numpy as np

from enso.cadenas import macro_concurso as co
from enso.cadenas import macro_datos as d
from enso.cadenas import macro_pronostico as pr
from enso.cadenas import sistema_mercados as sm
from tools import cadenas_macro as mensual

DESDE, TARIFA = d.mes(1994, 1), d.mes(2010, 1)
#: Código del BCRP y si es un cambio de cada mes, en %, o un nivel.
SERIES = {"dolar": ("PN01234PM", False), "combustible": ("PN01309PM", True), "servicios": ("PN01311PM", True), "tarifa": ("PN01444PM", False), "precios": ("PN01271PM", True),
          "gwh": ("PN01765AM", False), "cosecha": ("PN01755AM", False), "comida": ("PN01313PM", True), "resto": ("PN01276PM", True), "pbi": ("PN01770AM", False)}
GRANOS = ("Maize", "Wheat, US HRW", "Soybean oil", "Rice, Thai 5%")
MENSUAL, CENTROS, RESUMEN, DETALLE = "sistema-mensual.csv", "sistema-centros.csv", "sistema.csv", "sistema-detalle.csv"
PRINCIPAL, OTROS = "mitad", ("sistema", "corregido", "bvar", "vecm", "promedio-de-cuatro")
REGLAS, RIVAL = ("autorregresion", "repite", "promedio"), "autorregresion"
DECIDEN, LUZ = (0, 2), 1
ORIGENES = range(pr.CALIENTA, pr.EXAMEN)


# --- Bajar ---------------------------------------------------------------------------------------------------------------------

def _serie(codigo: str) -> dict[int, float]:
    periodos = mensual._pide(f"{d.SITIO}/{codigo}/json/1993-12/2026-12/esp")["periods"]
    return {d._cuando(p["name"]): float(p["values"][0]) for p in periodos if p["values"][0] != d.SIN_DATO}


def _del_mundo(libro: Path) -> dict[str, dict[int, float]]:
    import openpyxl

    filas = list(openpyxl.load_workbook(libro, read_only=True)["Monthly Prices"].iter_rows(values_only=True))
    cabeza = [str(x or "").strip(" *") for x in filas[4]]
    def columna(nombre: str) -> dict[int, float]:
        j = cabeza.index(nombre)
        return {d.mes(int(f[0][:4]), int(f[0][5:])): float(f[j]) for f in filas[6:] if isinstance(f[j], (int, float))}
    return {k: columna(k) for k in ("Crude oil, average", "Urea", *GRANOS)}


def _logaritmos(v: dict[int, float], cambio: bool, largo: int) -> np.ndarray:
    x = np.array([v.get(DESDE + t, np.nan) for t in range(largo)])
    return np.cumsum(np.log1p(x / 100)) if cambio else np.log(x)


def _luz(y: dict[str, np.ndarray]) -> np.ndarray:
    """Los servicios públicos hasta 2009, y desde 2010 la tarifa de la casa, que viene sin la inflación: se le devuelve."""
    corte = TARIFA - DESDE
    tarifa = y["tarifa"] + y["precios"]
    return np.concatenate([y["servicios"][:corte + 1], tarifa[corte + 1:] - tarifa[corte] + y["servicios"][corte]])


def baja(carpeta: Path, libro: Path) -> None:
    mundo, pais = _del_mundo(libro), {k: (_serie(c), cambio) for k, (c, cambio) in SERIES.items()}
    icen = {d.mes(int(r["fecha"][:4]), int(r["fecha"][5:7])): float(r["valor"]) for r in csv.DictReader((carpeta / mensual.MENSUAL).open()) if r["serie"] == "icen"}
    largo = max(max(v) for v, _ in pais.values()) - DESDE + 1
    y = {k: _logaritmos(v, cambio, largo) for k, (v, cambio) in pais.items()}
    de = {k: _logaritmos(v, False, largo) for k, v in mundo.items()}
    y |= {"petroleo": de["Crude oil, average"], "urea": de["Urea"], "granos": np.mean([de[g] for g in GRANOS], axis=0), "luz": _luz(y)}
    with (carpeta / MENSUAL).open("w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["mes", *sm.NOMBRES, "mar"])
        w.writerows([DESDE + t, *(round(float(y[k][t]), 6) for k in sm.NOMBRES), icen.get(DESDE + t, float("nan"))] for t in range(largo))


# --- Correr --------------------------------------------------------------------------------------------------------------------

def _revuelve(p: sm.Panel) -> sm.Panel:
    """Otro mundo, hasta 2016: los cambios de cada mes, sorteados por años enteros."""
    largo = min(pr.EXAMEN - p.desde, len(p.y) - 1) // 12 * 12
    c = np.diff(p.y[:largo + 1], axis=0).reshape(-1, 12, p.y.shape[1])[np.random.default_rng(11).permutation(largo // 12)].reshape(largo, -1)
    return sm.Panel(p.desde, np.vstack([p.y[:1], p.y[0] + np.cumsum(c, axis=0)]), np.roll(p.mar[:largo + 1], 108))


def lee(carpeta: Path) -> sm.Panel:
    with (carpeta / MENSUAL).open() as f:
        filas = [[float(x) for x in r] for r in list(csv.reader(f))[1:]]
    a = np.array(filas)
    p = sm.Panel(int(a[0, 0]), a[:, 1:-1], a[:, -1])
    return _revuelve(p) if os.environ.get("ENSAYO") else p


def _uno(p: sm.Panel, origen: int) -> list[tuple]:
    return [(origen, *k, v) for k, v in sm.centros(p, origen, pr.DISTANCIAS).items()]


def corre(carpeta: Path) -> None:
    with ProcessPoolExecutor() as varios:
        filas = [f for x in varios.map(partial(_uno, lee(carpeta)), ORIGENES, chunksize=8) for f in x]
    _guarda(carpeta / CENTROS, ["origen", "modelo", "mercado", "distancia", "centro"], filas)


# --- Juzgar --------------------------------------------------------------------------------------------------------------------

def _guarda(archivo: Path, cabeza: list[str], filas: list) -> None:
    with archivo.open("w", newline="") as f:
        csv.writer(f).writerows([cabeza, *filas])


def _cruza(mercado: str, t: int) -> bool:
    """El año que termina en ``t`` mezcla los servicios públicos con la tarifa."""
    return mercado == "luz" and TARIFA <= t < TARIFA + 12


def _real(p: sm.Panel, mercado: str, t: int) -> float:
    return float("nan") if _cruza(mercado, t) else sm.en_un_anio(p.y, mercado, t - p.desde)


def _notas_de(clave: tuple[str, str, int], suyos: dict[int, float], fallas: dict[int, float]) -> list[pr.Nota]:
    modelo, mercado, h = clave
    sale, tarda = [], sm.TARDA.get(mercado, 1)
    for o in (o for o in fallas if o >= pr.ELEGIR):
        q = pr.rango(suyos[o], [f for x, f in fallas.items() if x + h + tarda <= o])
        if q is not None:
            sale.append(pr.Nota(o, modelo, sm.MERCADOS.index(mercado), h, suyos[o] + fallas[o], q))
    return sale


def notas(p: sm.Panel, centros: dict[tuple[str, str, int], dict[int, float]], hasta: int = pr.EXAMEN) -> list[pr.Nota]:
    """Cada pronóstico desde 2005 cuyo resultado cae antes de ``hasta``, con el rango de los errores que ese modelo ya se conocía."""
    sale = []
    for clave, suyos in centros.items():
        fallas = {o: _real(p, clave[1], o + clave[2]) - v for o, v in suyos.items() if o + clave[2] < hasta}
        sale += _notas_de(clave, suyos, {o: f for o, f in fallas.items() if np.isfinite(f)})
    return sale


def _simples(p: sm.Panel, mercado: str, h: int) -> dict[tuple[str, str, int], dict[int, float]]:
    """Las dos reglas que se agregaron después de ver los resultados. ``regla``: la más fuerte de ese precio, ``grifo`` o el arrastre."""
    i, tarda = sm.NOMBRES.index(mercado), sm.TARDA.get(mercado, 1)
    return {("arrastre", mercado, h): {o: pr.arrastre(p.y[:o - tarda - p.desde + 1, i], p.desde, o + h) for o in ORIGENES},
            ("regla", mercado, h): {o: sm.regla(p.hasta(o), mercado, o + h - p.desde) for o in ORIGENES}}


def _lee_centros(carpeta: Path) -> dict[tuple[str, str, int], dict[int, float]]:
    sale: dict[tuple[str, str, int], dict[int, float]] = {}
    with (carpeta / CENTROS).open() as f:
        for r in csv.DictReader(f):
            sale.setdefault((r["modelo"], r["mercado"], int(r["distancia"])), {})[int(r["origen"])] = float(r["centro"])
    return sale


class Mirada(NamedTuple):
    origenes: list[int]
    perdidas: dict[str, np.ndarray]
    medio: dict[str, np.ndarray]


def _mira(todas: list[pr.Nota], series: tuple[int, ...]) -> Mirada:
    o, p = co.por_origen(todas, RIVAL, series)
    return Mirada(o, p, co.por_origen(todas, RIVAL, series, solo_el_medio=True)[1])


def _cubre(todas: list[pr.Nota], modelo: str, series: tuple[int, ...]) -> float:
    return 100 * float(np.mean([n.cuantiles[1] <= n.real <= n.cuantiles[-2] for n in todas if n.modelo == modelo and n.serie in series]))


def _filas(que: str, todas: list[pr.Nota], series: tuple[int, ...]) -> list[list]:
    m = _mira(todas, series)
    resto = [k for k in m.perdidas if k not in (PRINCIPAL, *OTROS, RIVAL)]
    juicios = {k: j for g in ([PRINCIPAL], list(OTROS), resto) for k, j in co.juzga(m.origenes, m.perdidas, RIVAL, g).items()}
    mejor = min(REGLAS, key=lambda k: float(m.perdidas[k].mean()))
    suelta = co.contra_la_regla(todas, "regla", series, ([PRINCIPAL], OTROS))
    def fila(k: str, j: co.Juicio) -> list:
        candidato, dentro = k in (PRINCIPAL, *OTROS), _cubre(todas, k, series)
        contra = 100 * (1 - float(m.perdidas[k].mean() / m.perdidas[mejor].mean()))
        return [que, k, *(round(x, 1) for x in (j.gana, *j.rango)), round(j.p, 3) if candidato else "", mejor, round(contra, 1), *(round(x, 1) for x in j.por_tramo), round(j.sin_su_mejor_anio, 1),
                round(100 * (1 - float(m.medio[k].mean())), 1), round(dentro), ("no", "si")[co.pasa(j, dentro) and contra > 0] if candidato else "", *suelta.get(k, ("", "")), len(m.origenes)]
    return [fila(k, j) for k, j in juicios.items()]


def juzga(carpeta: Path) -> None:
    p = lee(carpeta)
    todas = notas(p, _lee_centros(carpeta) | {k: v for m in sm.MERCADOS for h in pr.DISTANCIAS for k, v in _simples(p, m, h).items()})
    filas = [f for que, s in (("decide: combustible y comida", DECIDEN), *((m, (i,)) for i, m in enumerate(sm.MERCADOS))) for f in _filas(que, todas, s)]
    _guarda(carpeta / RESUMEN, ["que", "modelo", "gana", "desde", "hasta", "p_de_todos", "mejor_regla", "gana_a_la_mejor_regla", "tramo_1", "tramo_2", "tramo_3", "sin_su_mejor_anio", "gana_el_medio",
                                "cubre80", "pasa", "gana_a_la_regla_fuerte", "p_regla_fuerte", "origenes"], filas)
    casos: dict[tuple, list[pr.Nota]] = {}
    for n in todas:
        casos.setdefault((n.serie, n.distancia, n.modelo), []).append(n)
    def pierde(c: tuple) -> float:
        return float(np.mean([n.perdida for n in casos[c]]))
    _guarda(carpeta / DETALLE, ["mercado", "distancia", "modelo", "casos", "perdida", "gana", "cubre80"],
            [[sm.MERCADOS[c[0]], *c[1:], len(casos[c]), round(pierde(c), 4), round(100 * (1 - pierde(c) / pierde((*c[:2], RIVAL))), 1),
              round(100 * float(np.mean([n.cuantiles[1] <= n.real <= n.cuantiles[-2] for n in casos[c]])))] for c in sorted(casos)])


def main(args: list[str]) -> int:
    hace = {("baja", 2): baja, ("corre", 1): corre, ("juzga", 1): juzga}.get((args[0] if args else "", len(args) - 1))
    if hace is None:
        print(__doc__, file=sys.stderr)
        return 2
    hace(*map(Path, args[1:]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
