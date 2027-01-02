"""Los dos modelos que pasaron en el Perú, sin cambiarles nada, en los países con precios de comida, energía y lo demás desde 1995. Resultados hasta 2016.

    python -m tools.cadenas_sistema_paises junta CARPETA INFLACION.xlsx PRECIOS-DEL-MUNDO.xlsx CAMBIO.zip   # paises-mensual.csv
    python -m tools.cadenas_sistema_paises corre CARPETA                                                     # paises-centros.csv
    python -m tools.cadenas_sistema_paises juzga CARPETA                                                     # paises.csv y paises-detalle.csv

Inflación: https://www.worldbank.org/en/research/brief/inflation-database. Precios del mundo: https://www.worldbank.org/en/research/commodity-markets.
Cambio: https://data.bis.org/static/bulk/WS_XRU_csv_col.zip. Los países salen de una regla, no de una lista. ``ENSAYO=1`` revuelve los años, para probar el código sin ver nada.
"""

from __future__ import annotations

import csv
import io
import os
import sys
import zipfile
from concurrent.futures import ProcessPoolExecutor
from functools import partial
from pathlib import Path

import numpy as np

from enso.cadenas import macro_concurso as co
from enso.cadenas import macro_datos as d
from enso.cadenas import macro_pronostico as pr
from enso.cadenas import sistema_mercados as sm
from tools import cadenas_sistema as peru

DESDE, FIN = d.mes(1995, 1), pr.EXAMEN
HOJAS = {"comida": "fcpi_m", "combustible": "ecpi_m", "resto": "ccpi_m"}
#: Código de tres letras: región y código de dos letras. Cada región pesa lo mismo, porque los países de Europa se mueven juntos.
REGIONES = {"Europa occidental": "AUT:AT BEL:BE CHE:CH DEU:DE DNK:DK ESP:ES FIN:FI FRA:FR GBR:GB GRC:GR IRL:IE ISL:IS ITA:IT LUX:LU NLD:NL NOR:NO PRT:PT SWE:SE",
            "Europa oriental": "BGR:BG CZE:CZ EST:EE HRV:HR HUN:HU LTU:LT LVA:LV POL:PL ROU:RO SVK:SK SVN:SI", "Asia": "CHN:CN IDN:ID IND:IN JPN:JP KOR:KR PHL:PH THA:TH TWN:TW",
            "América": "BRA:BR CAN:CA CHL:CL COL:CO ECU:EC MEX:MX USA:US", "Oriente Medio": "ISR:IL SAU:SA TUR:TR"}
DONDE = {par[:3]: (region, par[4:]) for region, pares in REGIONES.items() for par in pares.split()}
MENSUAL, CENTROS, RESUMEN, DETALLE = "paises-mensual.csv", "paises-centros.csv", "paises.csv", "paises-detalle.csv"
COLUMNAS = ("petroleo", "granos", "dolar", "combustible", "comida", "resto")
PRECIOS = ("comida", "combustible")
CANDIDATOS = ("vecm", "mitad")
#: Las reglas simples de cada precio. El rival es la que menos pierde en todas las regiones: así nadie gana por tener enfrente una regla floja.
REGLAS = {"comida": ("arrastre", "arrastre-largo", "sola"), "combustible": ("arrastre", "arrastre-largo", "sola", "regla")}


# --- Juntar --------------------------------------------------------------------------------------------------------------------

def _hoja(filas: list[tuple]) -> dict[str, np.ndarray]:
    """De cada país, el logaritmo del índice de ``DESDE`` a 2016, si no le falta ningún mes."""
    cabeza = [str(x) for x in filas[0]]
    meses = [cabeza.index(f"{m // 12}{m % 12 + 1:02d}") for m in range(DESDE, FIN)]
    valores = {f[0]: [f[i] for i in meses] for f in filas[1:] if f[0]}
    return {k: np.log(np.array(v, float)) for k, v in valores.items() if all(isinstance(x, (int, float)) and x > 0 for x in v)}


def _cambio(archivo: Path) -> dict[str, np.ndarray]:
    """Por código de dos letras, cuánta moneda del país cuesta un dólar, en promedio de cada mes."""
    with zipfile.ZipFile(archivo) as z, z.open(z.namelist()[0]) as f:
        filas = csv.reader(io.TextIOWrapper(f, "utf8"))
        cabeza = next(filas)
        meses = [cabeza.index(f"{m // 12}-{m % 12 + 1:02d}") for m in range(DESDE, FIN)]  # entre ellos van los trimestres y los años
        cuales = {c: cabeza.index(c) for c in ("FREQ", "REF_AREA", "COLLECTION")}
        return {r[cuales["REF_AREA"]]: np.log([float(r[i] or "nan") for i in meses]) for r in filas if (r[cuales["FREQ"]], r[cuales["COLLECTION"]]) == ("M", "A")}


def junta(carpeta: Path, inflacion: Path, mundo: Path, cambio: Path) -> None:
    import openpyxl

    libro = openpyxl.load_workbook(inflacion, read_only=True)
    hojas = {k: _hoja(list(libro[h].iter_rows(values_only=True))) for k, h in HOJAS.items()}
    monedas, precios = _cambio(cambio), peru._del_mundo(mundo)
    def afuera(nombre: str) -> np.ndarray:
        return np.log([precios[nombre][m] for m in range(DESDE, FIN)])
    petroleo, granos = afuera("Crude oil, average"), np.mean([afuera(g) for g in peru.GRANOS], axis=0)
    filas = []
    for pais in sorted(set.intersection(*(set(h) for h in hojas.values()))):
        dolar = monedas.get(DONDE[pais][1])
        if dolar is not None and np.isfinite(dolar).all():
            y = [petroleo, granos, dolar, hojas["combustible"][pais], hojas["comida"][pais], hojas["resto"][pais]]
            filas += [[pais, DESDE + t, *(round(float(v[t]), 6) for v in y)] for t in range(FIN - DESDE)]
    peru._guarda(carpeta / MENSUAL, ["pais", "mes", *COLUMNAS], filas)


# --- Correr --------------------------------------------------------------------------------------------------------------------

def lee(carpeta: Path) -> dict[str, sm.Panel]:
    """Un panel por país, con una columna quieta por cada serie que no tiene."""
    filas: dict[str, list[list[float]]] = {}
    with (carpeta / MENSUAL).open() as f:
        for r in csv.DictReader(f):
            filas.setdefault(r["pais"], []).append([float(r[k]) for k in COLUMNAS])
    sale = {}
    for pais, v in filas.items():
        y = np.zeros((len(v), len(sm.NOMBRES)))
        y[:, [sm.NOMBRES.index(k) for k in COLUMNAS]] = v
        sale[pais] = sm.Panel(DESDE, y, np.zeros(len(v)))
    return {k: peru._revuelve(p) for k, p in sale.items()} if os.environ.get("ENSAYO") else sale


def centros(p: sm.Panel, origen: int) -> dict[tuple[str, str, int], float]:
    visto = p.hasta(origen)
    largo, hasta = len(visto.y), len(visto.y) + max(pr.DISTANCIAS)
    sistema, vecm, sale = sm.camino(sm.aprende(visto), visto, hasta), sm.camino_vecm(visto, hasta), {}
    for m in PRECIOS:
        i, sola = sm.NOMBRES.index(m), sm.camino_vecm(visto, hasta, de=(m,), cuerdas=False)
        for h in pr.DISTANCIAS:
            t = largo + h
            sale["sola", m, h], sale["arrastre-largo", m, h] = sm.en_un_anio(sola, m, t), pr.arrastre(visto.y[:, i], DESDE, DESDE + t, toda=True)
            sale["sistema", m, h], sale["vecm", m, h], sale["autorregresion", m, h] = sm.en_un_anio(sistema, m, t), sm.en_un_anio(vecm, m, t), sm.autorregresion(visto.y, m, t)
            sale["mitad", m, h] = (sale["sistema", m, h] + sale["autorregresion", m, h]) / 2
            sale["arrastre", m, h], sale["regla", m, h] = pr.arrastre(visto.y[:, i], DESDE, DESDE + t), sm.regla(visto, m, t)
    return sale


def _uno(paneles: dict[str, sm.Panel], caso: tuple[str, int]) -> list[tuple]:
    pais, origen = caso
    return [(pais, origen, *k, v) for k, v in centros(paneles[pais], origen).items()]


def corre(carpeta: Path) -> None:
    paneles = lee(carpeta)
    casos = [(k, o) for k in paneles for o in peru.ORIGENES]
    with ProcessPoolExecutor() as varios:
        filas = [f for x in varios.map(partial(_uno, paneles), casos, chunksize=50) for f in x]
    peru._guarda(carpeta / CENTROS, ["pais", "origen", "modelo", "mercado", "distancia", "centro"], filas)


# --- Juzgar --------------------------------------------------------------------------------------------------------------------

def _lee_centros(carpeta: Path) -> dict[str, dict[tuple[str, str, int], dict[int, float]]]:
    sale: dict[str, dict[tuple[str, str, int], dict[int, float]]] = {}
    with (carpeta / CENTROS).open() as f:
        for r in csv.DictReader(f):
            sale.setdefault(r["pais"], {}).setdefault((r["modelo"], r["mercado"], int(r["distancia"])), {})[int(r["origen"])] = float(r["centro"])
    return sale


def por_region(notas: dict[str, list[pr.Nota]], rival: str, serie: int) -> tuple[list[int], dict[str, dict[str, np.ndarray]]]:
    """De cada región y modelo, una cifra por origen: el promedio de sus países."""
    paises = {k: co.por_origen(ns, rival, (serie,)) for k, ns in notas.items()}
    origenes = sorted(set.intersection(*(set(o) for o, _ in paises.values())))
    regiones: dict[str, list[dict[str, np.ndarray]]] = {}
    for k, (o, perdidas) in paises.items():
        cuales = np.searchsorted(o, origenes)
        regiones.setdefault(DONDE[k][0], []).append({m: v[cuales] for m, v in perdidas.items()})
    return origenes, {r: {m: np.mean([p[m] for p in suyos], axis=0) for m in suyos[0]} for r, suyos in regiones.items()}


def _junta_regiones(regiones: dict[str, dict[str, np.ndarray]], menos: str = "") -> dict[str, np.ndarray]:
    estas = [v for r, v in regiones.items() if r != menos]
    return {m: np.mean([v[m] for v in estas], axis=0) for m in estas[0]}


def _cubre(notas: dict[str, list[pr.Nota]], modelo: str, serie: int) -> float:
    """Con el mismo peso por región."""
    por: dict[str, list[float]] = {}
    for k, ns in notas.items():
        por.setdefault(DONDE[k][0], []).append(peru._cubre(ns, modelo, (serie,)))
    return float(np.mean([np.mean(v) for v in por.values()]))


def _gana(perdidas: dict[str, np.ndarray], modelo: str, rival: str) -> float:
    return 100 * (1 - float(perdidas[modelo].mean() / perdidas[rival].mean()))


def pasa(j: co.Juicio, dentro80: float, sin_la_mayor: float, por_region: list[float]) -> bool:
    return co.pasa(j, dentro80) and sin_la_mayor > 0 and sum(g > 0 for g in por_region) >= 3


def _rival(mercado: str, notas: dict[str, list[pr.Nota]]) -> str:
    juntas = _junta_regiones(por_region(notas, "arrastre", sm.MERCADOS.index(mercado))[1])
    return min(REGLAS[mercado], key=lambda k: float(juntas[k].mean()))


def _fila(mercado: str, modelo: str, rival: str, j: co.Juicio, dentro: float, regiones: dict[str, dict[str, np.ndarray]]) -> list:
    gana = [_gana(regiones[r], modelo, rival) for r in REGIONES]
    sin = _gana(_junta_regiones(regiones, "Europa occidental"), modelo, rival)
    decide = mercado == "comida" and modelo in CANDIDATOS
    return [mercado, modelo, rival, *(round(x, 1) for x in (j.gana, *j.rango)), round(j.p, 3) if modelo in CANDIDATOS else "",
            *(round(x, 1) for x in (*j.por_tramo, j.sin_su_mejor_anio, sin, *gana)), round(dentro), ("no", "si")[pasa(j, dentro, sin, gana)] if decide else ""]


def _filas(mercado: str, notas: dict[str, list[pr.Nota]]) -> list[list]:
    serie, rival = sm.MERCADOS.index(mercado), _rival(mercado, notas)
    origenes, regiones = por_region(notas, rival, serie)
    juntas = _junta_regiones(regiones)
    grupos = (CANDIDATOS, [m for m in juntas if m not in (*CANDIDATOS, rival)])
    juicios = {k: j for g in grupos for k, j in co.juzga(origenes, juntas, rival, g).items()}
    return [[*_fila(mercado, k, rival, j, _cubre(notas, k, serie), regiones), len(origenes)] for k, j in juicios.items()]


def juzga(carpeta: Path) -> None:
    paneles, centro = lee(carpeta), _lee_centros(carpeta)
    notas = {k: peru.notas(paneles[k], centro[k], min(FIN, DESDE + len(paneles[k].y))) for k in centro}
    peru._guarda(carpeta / RESUMEN, ["mercado", "modelo", "rival", "gana", "desde", "hasta", "p", "tramo_1", "tramo_2", "tramo_3", "sin_su_mejor_anio", "sin_europa_occidental", *REGIONES, "cubre80", "pasa", "origenes"],
                 [f for m in PRECIOS for f in _filas(m, notas)])
    detalle, rivales = [], {m: _rival(m, notas) for m in PRECIOS}
    for pais, ns in notas.items():
        for m, rival in rivales.items():
            perdidas = co.por_origen(ns, rival, (sm.MERCADOS.index(m),))[1]
            detalle += [[pais, DONDE[pais][0], m, k, round(100 * (1 - float(v.mean())), 1)] for k, v in perdidas.items() if k != rival]
    peru._guarda(carpeta / DETALLE, ["pais", "region", "mercado", "modelo", "gana_al_rival"], detalle)


def main(args: list[str]) -> int:
    hace = {("junta", 4): junta, ("corre", 1): corre, ("juzga", 1): juzga}.get((args[0] if args else "", len(args) - 1))
    if hace is None:
        print(__doc__, file=sys.stderr)
        return 2
    hace(*map(Path, args[1:]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
