"""Concurso de modelos más nuevos para el PBI, el campo y la comida, contra la autorregresión. Orígenes de 2000 a 2016: el examen sigue cerrado.

    python -m tools.cadenas_macro_concurso panel CARPETA METADATA.csv   # macro-panel.csv: grupos enteros de series del BCRP
    python -m tools.cadenas_macro_concurso corre CARPETA SALIDA MODELO   # numpy, bosque, tabpfn o chronos-sint: SALIDA/MODELO.csv
    python -m tools.cadenas_macro_concurso juzga CARPETA SALIDA          # macro-concurso.csv y macro-concurso-detalle.csv

``METADATA.csv`` es la lista de series del BCRP (https://estadisticas.bcrp.gob.pe/estadisticas/series/metadata). ``bosque`` pide scikit-learn; ``tabpfn`` y ``chronos-sint``, sus
paquetes y unos 500 MB de pesos. Los dos aprendieron solo de tablas y series inventadas. ``ENSAYO=1`` corre el índice, el panel y las series de otro orden, para probar el código sin ver nada.

La regla está en ``docs/tablero/cadenas/macro.md``.
"""

from __future__ import annotations

import csv
import io
import os
import sys
from concurrent.futures import ProcessPoolExecutor
from functools import partial
from pathlib import Path
from typing import Callable

import numpy as np

from enso.cadenas import macro_concurso as co
from enso.cadenas import macro_datos as d
from enso.cadenas import macro_pronostico as pr
from tools import cadenas_macro as mensual

PANEL, RESUMEN, DETALLE = "macro-panel.csv", "macro-concurso.csv", "macro-concurso-detalle.csv"
#: Grupos enteros, para no escoger ninguna serie, y cómo se trata cada uno.
GRUPOS = {"Producto bruto interno y demanda interna (índice 2007 = 100)": "vol", "Producción manufacturera (índice 2007 = 100)": "vol",
          "Índice de precios Lima Metropolitana (var% 12 meses)": "ya", "Exportaciones de productos tradicionales (precios)": "vol",
          "Ingresos corrientes del gobierno central en términos reales (millones de soles diciembre 2021)": "vol", "Liquidez del sistema financiero (fin de periodo)": "vol",
          "Crédito de las sociedades creadoras de depósito al sector privado (fin de periodo)": "vol", "Índice del tipo de cambio real (base 2009=100)": "vol",
          "Tasas de interés activas y pasivas promedio de las empresas bancarias en MN (términos efectivos anuales)": "tasa"}
#: De cada sol del PBI de 2007 (BCRP: PM04986AA, PM04989AA y PM04994AA entre PM05000AA).
VALOR_2007 = {"campo": "PM04986AA", "pesca": "PM04989AA", "industria": "PM04994AA", "pbi": "PM05000AA"}
SERIES, DECIDEN, RIVAL = (0, 1, 2, 4), (0, 1, 4), "autorregresion"
CANDIDATOS = ("estable", "factores", "cresta", "bosque", "tabpfn", "chronos-sint", "cambia", "sectores", "media")
#: Se juzga solo; los otros ocho, juntos.
PRINCIPAL = "media"
ORIGENES = range(pr.CALIENTA, pr.EXAMEN)


def _sirve(r: list[str]) -> bool:
    """De los grupos, cada mes, desde 1995 o antes y todavía viva."""
    return len(r) > 16 and r[10] == "Mensual" and r[2] in GRUPOS and r[15][-4:].isdigit() and int(r[15][-4:]) <= 1995 and r[16][-4:] >= "2025"


def _baja(codigo: str) -> list[tuple[str, str]]:
    periodos = mensual._pide(f"{d.SITIO}/{codigo}/json/1994-1/2016-12/esp")["periods"]
    meses = [(d._cuando(p["name"]), p["values"][0]) for p in periodos if p["values"][0] != d.SIN_DATO]
    return [(f"{m // 12}-{m % 12 + 1:02d}-01", v) for m, v in meses]


def panel(carpeta: Path, metadata: Path) -> None:
    filas = [r for r in csv.reader(io.StringIO(metadata.read_text(encoding="latin1")), delimiter=";") if _sirve(r)]
    with (carpeta / PANEL).open("w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["codigo", "trato", "nombre", "fecha", "valor"])
        for r in filas:
            w.writerows([r[0], GRUPOS[r[2]], f"{r[2]} - {r[3]}", *x] for x in _baja(r[0]))


def lee_panel(carpeta: Path) -> np.ndarray:
    """Tratado, una fila por mes desde enero de 1994 y una columna por serie."""
    series: dict[tuple[str, str], dict[int, float]] = {}
    with (carpeta / PANEL).open() as f:
        for r in csv.DictReader(f):
            series.setdefault((r["codigo"], r["trato"]), {})[d.mes(int(r["fecha"][:4]), int(r["fecha"][5:7])) - mensual.DESDE] = float(r["valor"])
    largo = pr.EXAMEN - mensual.DESDE
    return np.column_stack([co.trata(np.array([v.get(t, np.nan) for t in range(largo)]), trato) for (_, trato), v in series.items()])


def _ensaya(m: pr.Mundo, x: np.ndarray) -> tuple[pr.Mundo, np.ndarray]:
    """Otro mundo: los cambios de cada mes, sorteados por años enteros."""
    largo = pr.EXAMEN - m.desde
    c = np.diff(m.y[:largo + 1], axis=0)[:largo // 12 * 12].reshape(-1, 12, m.y.shape[1])
    c = c[np.random.default_rng(7).permutation(len(c))].reshape(-1, m.y.shape[1])
    y = np.vstack([m.y[:1], m.y[0] + np.cumsum(c, axis=0)])
    return pr.Mundo(m.desde, y, np.roll(m.indice, 9 * 12), m.indice_desde), x


def carga(carpeta: Path) -> tuple[pr.Mundo, np.ndarray]:
    m, x = mensual.mundo(mensual.lee(carpeta)), lee_panel(carpeta)
    return _ensaya(m, x) if os.environ.get("ENSAYO") else (m, x)


def _pesos() -> dict[str, float]:
    v = {k: float(mensual._pide(f"{d.SITIO}/{c}/json/2007/2007/esp")["periods"][0]["values"][0]) for k, c in VALOR_2007.items()}
    return {k: v[k] / v["pbi"] for k in co.PRODUCCION}


def _numpy(todo: tuple[pr.Mundo, np.ndarray], pesos: dict[str, float], origen: int) -> list[tuple]:
    s = co.sabe(*todo, origen)
    de = pr.centros(todo[0], [origen], SERIES)[origen] | co.centros(s, pesos, SERIES)
    return [(origen, *k, v) for k, v in de.items()] + [(origen, "vaiven", i, 0, co.vaiven(s, i)) for i in SERIES]


def _tabular(ajusta: Callable, nombre: str, todo: tuple[pr.Mundo, np.ndarray], origen: int) -> list[tuple]:
    s = co.sabe(*todo, origen)
    return [(origen, nombre, i, h, float(ajusta(*co.tabla(s, i, h)))) for i in SERIES for h in pr.DISTANCIAS]


def _bosque(x: np.ndarray, y: np.ndarray, hoy: np.ndarray) -> float:
    from sklearn.ensemble import RandomForestRegressor

    return RandomForestRegressor(500, min_samples_leaf=5, max_features=1 / 3, random_state=1, n_jobs=1).fit(x, y).predict(hoy[None])[0]


def _tabpfn(x: np.ndarray, y: np.ndarray, hoy: np.ndarray) -> float:
    import torch
    from tabpfn import TabPFNRegressor
    from tabpfn.constants import ModelVersion

    torch.set_num_threads(1)
    return TabPFNRegressor.create_default_for_version(ModelVersion.V2, device="cpu", random_state=1).fit(x, y).predict(hoy[None], output_type="median")[0]


def _chronos(todo: tuple[pr.Mundo, np.ndarray]) -> list[tuple]:
    """Cada serie sola, en logaritmos de cada mes: el modelo pone la estación."""
    from chronos import BaseChronosPipeline

    modelo = BaseChronosPipeline.from_pretrained("autogluon/chronos-2-synth", device_map="cpu")
    sale = []
    for o in ORIGENES:
        m = todo[0].hasta(o)
        vistos = [m.y[:pr._ultimo(m.y, i) + 1, i] for i in SERIES]
        medio, _ = modelo.predict_quantiles([100 * v for v in vistos], prediction_length=max(pr.DISTANCIAS) + 4, quantile_levels=[0.5])
        for i, v, q in zip(SERIES, vistos, medio):
            camino = np.full((len(v) + q.shape[1], m.y.shape[1]), np.nan)
            camino[:, i] = np.concatenate([v, np.asarray(q)[0, :, 0] / 100])
            sale += [(o, "chronos-sint", i, h, pr.resultado(camino, i, o - m.desde + h)) for h in pr.DISTANCIAS]
    return sale


def corre(carpeta: Path, salida: Path, modelo: str) -> None:
    todo = carga(carpeta)
    if modelo == "chronos-sint":
        filas = _chronos(todo)
    else:
        uno = partial(_numpy, todo, _pesos()) if modelo == "numpy" else partial(_tabular, {"bosque": _bosque, "tabpfn": _tabpfn}[modelo], modelo, todo)
        with ProcessPoolExecutor() as varios:
            filas = [f for x in varios.map(uno, ORIGENES, chunksize=4) for f in x]
    salida.mkdir(parents=True, exist_ok=True)
    with (salida / f"{modelo}.csv").open("w", newline="") as f:
        csv.writer(f).writerows([("origen", "modelo", "serie", "distancia", "centro"), *filas])


def _arrastre(m: pr.Mundo, o: int, i: int, h: int) -> float:
    tarda = pr.TARDA["precios"] if i in pr.PRECIOS else pr.TARDA["produccion"]
    return pr.arrastre(m.y[:o - tarda - m.desde + 1, i], m.desde, o + h)


def _suma_el_arrastre(m: pr.Mundo, hechos: dict[int, dict]) -> None:
    for o in hechos:
        hechos[o] |= {("arrastre", i, h): _arrastre(m, o, i, h) for i in SERIES for h in pr.DISTANCIAS}


def _hechos(salida: Path) -> tuple[dict[int, dict], dict[tuple[int, int], float]]:
    hechos: dict[int, dict] = {}
    vaiven = {}
    for p in sorted(salida.glob("*.csv")):
        with p.open() as f:
            for r in csv.DictReader(f):
                o, i, v = int(r["origen"]), int(r["serie"]), float(r["centro"])
                if r["modelo"] == "vaiven":
                    vaiven[o, i] = v
                else:
                    hechos.setdefault(o, {})[r["modelo"], i, int(r["distancia"])] = v
    return hechos, vaiven


def _cambia(m: pr.Mundo, hechos: dict[int, dict], vaiven: dict[tuple[int, int], float], n: pr.Nota) -> pr.Nota | None:
    """La autorregresión de siempre, con sus errores estirados al vaivén de hoy."""
    clave = (RIVAL, n.serie, n.distancia)
    tarda = pr.TARDA["precios"] if n.serie in pr.PRECIOS else pr.TARDA["produccion"]
    errores = [(pr.resultado(m.y, n.serie, x + n.distancia - m.desde) - hechos[x][clave], vaiven[x, n.serie]) for x in hechos if x + n.distancia + tarda <= n.origen]
    q = co.rango_que_cambia(hechos[n.origen][clave], [e for e in errores if np.isfinite(e[0])], vaiven[n.origen, n.serie])
    return None if q is None else n._replace(modelo="cambia", cuantiles=q)


def notas(m: pr.Mundo, salida: Path) -> list[pr.Nota]:
    """Solo resultados anteriores a 2017."""
    hechos, vaiven = _hechos(salida)
    _suma_el_arrastre(m, hechos)
    sale = [n for n in pr.notas(m, hechos, pr.ELEGIR) if n.origen + n.distancia < pr.EXAMEN]
    sale += [x for n in sale if n.modelo == RIVAL for x in [_cambia(m, hechos, vaiven, n)] if x is not None]
    juntos = [RIVAL, *(k for k in CANDIDATOS if k != PRINCIPAL)]
    return sale + co.media(sale, juntos)


def _dentro(ns: list[pr.Nota], i: int) -> float:
    return 100 * float(np.mean([n.cuantiles[i] <= n.real <= n.cuantiles[-1 - i] for n in ns]))


def _de(todas: list[pr.Nota], modelo: str, series: tuple[int, ...], distancias: tuple[int, ...] = pr.DISTANCIAS) -> list[pr.Nota]:
    return [n for n in todas if n.modelo == modelo and n.serie in series and n.distancia in distancias]


def _pierde(ns: list[pr.Nota]) -> float:
    return float(np.mean([n.perdida for n in ns]))


def _fila(k: str, j: co.Juicio, todas: list[pr.Nota], medio: np.ndarray) -> list:
    dentro, candidato = _dentro(_de(todas, k, DECIDEN), 1), k in CANDIDATOS
    return [k, "candidato" if candidato else "de antes o gemelo", *(round(x, 1) for x in (j.gana, *j.rango)), round(j.p, 3) if candidato else "", *(round(x, 1) for x in j.por_tramo),
            round(j.sin_su_mejor_anio, 1), round(100 * (1 - float(medio.mean())), 1), round(dentro), {True: "si", False: "no"}[co.pasa(j, dentro)] if candidato else ""]


def _celda(todas: list[pr.Nota], i: int, h: int, k: str) -> list:
    suyas = _de(todas, k, (i,), (h,))
    gana = 100 * (1 - _pierde(suyas) / _pierde(_de(todas, RIVAL, (i,), (h,))))
    return [pr.SERIES[i], h, k, len(suyas), round(_pierde(suyas), 4), round(gana, 1), round(_dentro(suyas, 1)), round(_dentro(suyas, 2))]


def _guarda(archivo: Path, cabeza: list[str], filas: list[list]) -> None:
    with archivo.open("w", newline="") as f:
        csv.writer(f).writerows([cabeza, *filas])


def juzga(carpeta: Path, salida: Path) -> None:
    todas = notas(carga(carpeta)[0], salida)
    origenes, perdidas = co.por_origen(todas, RIVAL, DECIDEN)
    medio = co.por_origen(todas, RIVAL, DECIDEN, solo_el_medio=True)[1]
    grupos = ([PRINCIPAL], [k for k in CANDIDATOS if k != PRINCIPAL], ["var", "var-nino", "cresta-sin-mar", "repite", "promedio", "arrastre"])
    suelta = co.contra_la_regla(todas, "arrastre", DECIDEN, grupos[:2])
    juicios = {k: j for g in grupos for k, j in co.juzga(origenes, perdidas, RIVAL, g).items()}
    destino = salida if os.environ.get("ENSAYO") else carpeta
    _guarda(destino / RESUMEN, ["modelo", "papel", "gana", "desde", "hasta", "p_de_todos", "2005_08", "2009_12", "2013_16", "sin_su_mejor_anio", "gana_el_medio", "cubre80", "pasa", "gana_al_arrastre", "p_arrastre", "origenes"],
            [[*_fila(k, j, todas, medio[k]), *suelta.get(k, ("", "")), len(origenes)] for k, j in juicios.items()])
    _guarda(destino / DETALLE, ["serie", "distancia", "modelo", "casos", "perdida", "gana", "cubre80", "cubre50"],
            [_celda(todas, *c) for c in sorted({(n.serie, n.distancia, n.modelo) for n in todas})])


def main(args: list[str]) -> int:
    hace = {("panel", 2): panel, ("juzga", 2): juzga}.get((args[0] if args else "", len(args) - 1))
    if hace is not None:
        hace(*map(Path, args[1:]))
    elif len(args) == 4 and args[0] == "corre":
        corre(Path(args[1]), Path(args[2]), args[3])
    else:
        print(__doc__, file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
