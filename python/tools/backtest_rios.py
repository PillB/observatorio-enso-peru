"""¿Se desborda el río cuando pasa el umbral rojo? 45 años de caudal diario contra los desbordes registrados.

    python -m tools.backtest_rios --camels CARPETA --eventos eventos.csv [--salida ../data/rios/historial.json]

- Caudal: CAMELS-PE v1.0.1 (zenodo.org/records/21195425, CC BY 4.0), media diaria observada por el SENAMHI, 1981 a 2025.
- Desbordes: la memoria de desastres de este sitio (`public/assets/historico/eventos.zip`), por río y departamento.

Tres preguntas, en orden, y ninguna se salta:

1. **Placebo.** ¿El caudal de la estación era más alto en las fechas de desborde que en esas mismas fechas de otros años?
   Si no, esos desbordes vienen de otro tramo o de un afluente, y la estación no los explica: no se sigue con ella.
2. **Tramos.** De las crecidas independientes, ¿cuántas dejaron registro de desborde, según lo que alcanzó el caudal?
3. **Adelante.** Con las crecidas anteriores a un año se ajusta una curva; con las posteriores se compara con el umbral rojo
   usado como sí o no, y con la tasa fija. Cada ventaja lleva su intervalo del 95 %, sacando crecidas al azar con
   reposición. Los cortes comparten crecidas: no son cuatro pruebas independientes.

Dos límites que no se arreglan con cálculo: la media diaria queda por debajo del pico de unas horas con que se declara el
rojo, y un desborde que nadie registró no aparece. Por eso se dice «con registro de desborde» y nunca «no se desbordó».
"""

from __future__ import annotations

import argparse
import csv
import json
import math
import re
import sys
import unicodedata
from collections.abc import Callable
from dataclasses import dataclass
from datetime import date, timedelta
from pathlib import Path

import numpy as np

from enso.estaciones.rios import FUENTE_CAUDAL, PARTE_DEL_ROJO

RAIZ = Path(__file__).resolve().parents[2]
ESTACIONES = RAIZ / "data/rios/estaciones.json"
SALIDA = RAIZ / "data/rios/historial.json"
INICIO = date(1981, 1, 1)
PELIGROS = {"Desborde de rio", "Inundacion fluvial"}
AJENO = re.compile(r"quebrada|qda|laguna|canal")
ANTES, DESPUES = 3, 5              # días entre la crecida y el registro: el parte llega después, y la fecha es del parte
PISO = 0.3                         # solo crecidas que llegan al 30 % del rojo
TRAMOS = (0.3, 0.5, 0.7, 0.85, 1.0, 1.25, 1.5, math.inf)
MIN_PLACEBO, P_PLACEBO = 4, 0.05
MIN_REPORTES = 20                  # con menos, los tramos no se publican por estación
CORTES = (1995, 2000, 2005, 2010)
MIN_POR_LADO = 5                   # registros de desborde a cada lado del corte
SORTEOS = 2000


@dataclass(frozen=True)
class Rio:
    """Una estación con su umbral rojo, su caudal diario y las fechas de desborde registradas en su río."""

    codigo: str
    nombre: str
    rojo: float
    area: float
    q: np.ndarray                  # m3/s por día desde INICIO, con NaN en los huecos
    desbordes: list[int]           # días desde INICIO, sin repetir en una semana


def _llano(s: str) -> str:
    s = unicodedata.normalize("NFD", s).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z ]", "", s).strip()


def lee_caudal(camels: Path, codigo: str, area: float) -> np.ndarray:
    """De mm/día sobre la cuenca a m3/s. El archivo empieza el 1981-01-01 y no salta días; si los saltara, falla."""
    p = camels / "03_timeseries/by_catchment" / f"PE_{codigo}.csv"
    with p.open(newline="", encoding="utf-8") as f:
        filas = [(r["date"], r["flow_obs"]) for r in csv.DictReader(f)]
    if any(date.fromisoformat(d) != INICIO + timedelta(days=k) for k, (d, _) in enumerate(filas)):
        raise ValueError(f"{p}: las fechas no son días seguidos desde {INICIO}")
    return np.array([float(v) if v not in ("", "NA", "NaN", "nan") else np.nan for _, v in filas]) * area / 86.4


def lee_areas(camels: Path) -> dict[str, float]:
    with (camels / "02_attributes/topographic_attributes.csv").open(newline="", encoding="utf-8") as f:
        filas = list(csv.DictReader(f))
    clave, area = next(iter(filas[0])), next(c for c in filas[0] if "area" in c)
    return {f[clave].removeprefix("PE_"): float(f[area]) for f in filas}


def _es_de_rio(r: dict[str, str]) -> bool:
    """Un desborde con su día y con el nombre de un río, no de una quebrada, una laguna o un canal."""
    cuerpo = _llano(r["CuerpoAgua"])
    return r["DangerType"] in PELIGROS and bool(cuerpo) and not AJENO.search(cuerpo) and len(r["Date"]) >= 10


def lee_desbordes(eventos: Path, estaciones: list[dict]) -> dict[str, list[date]]:
    """Fechas de desborde del río de cada estación, en los departamentos que quedan aguas abajo."""
    with eventos.open(newline="", encoding="utf-8-sig") as f:
        filas = [(date.fromisoformat(r["Date"][:10]), _llano(r["Departamento"]).upper(), set(_llano(r["CuerpoAgua"]).split()))
                 for r in csv.DictReader(f) if _es_de_rio(r)]
    return {e["codigo"]: sorted({d for d, dep, cuerpo in filas if dep in e["departamentos"] and cuerpo & set(e["cuerpos"])})
            for e in estaciones}


def separa(dias: list[int], minimo: int = 7) -> list[int]:
    """Un solo desborde por semana: varios partes del mismo episodio no son varios episodios."""
    salida: list[int] = []
    for d in dias:
        if not salida or d - salida[-1] > minimo:
            salida.append(d)
    return salida


def _pico(q: np.ndarray, d: int) -> float:
    """El mayor caudal entre dos días antes y el siguiente. NaN si falta más de la mitad."""
    v = q[max(d - 2, 0):d + 2]
    return float(np.nanmax(v)) if (~np.isnan(v)).sum() >= 2 else math.nan


def _misma_fecha(dia: date, anio: int) -> date:
    """Ese día y mes en otro año. El 29 de febrero, donde no lo hay, es el 28."""
    try:
        return dia.replace(year=anio)
    except ValueError:
        return dia.replace(year=anio, day=28)


def placebo(r: Rio, vueltas: int = 4000) -> dict:
    """Percentil del caudal de cada desborde entre las mismas fechas de los otros años. Al azar daría 0,50."""
    rangos = []
    for d in r.desbordes:
        v = _pico(r.q, d)
        dia = INICIO + timedelta(days=d)
        otros = [_pico(r.q, (_misma_fecha(dia, y) - INICIO).days) for y in
                 range(INICIO.year, INICIO.year + len(r.q) // 365) if y != dia.year]
        otros = [x for x in otros if x == x]
        if v == v and len(otros) >= 10:
            rangos.append(float(np.mean(np.array(otros) < v)))
    if len(rangos) < MIN_PLACEBO:
        return {"n": len(rangos), "percentil": None, "p": None}
    azar = np.random.default_rng(1).random((vueltas, len(rangos))).mean(1)
    return {"n": len(rangos), "percentil": round(float(np.mean(rangos)), 2), "p": round(float((azar >= np.mean(rangos)).mean()), 4)}


def crecidas(r: Rio) -> tuple[np.ndarray, np.ndarray]:
    """Picos independientes: (día, caudal entre el rojo). Separados 5 días + ln(área en millas cuadradas), como el USGS."""
    aparte = 5 + max(math.log(r.area / 2.59), 0)
    picos: list[int] = []
    altos = np.flatnonzero(np.nan_to_num(r.q) >= PISO * r.rojo)
    for d in sorted(altos, key=lambda d: -r.q[d]):
        if all(abs(d - p) >= aparte for p in picos):
            picos.append(int(d))
    picos.sort()
    return np.array(picos), r.q[picos] / r.rojo


def con_registro(picos: np.ndarray, desbordes: list[int]) -> np.ndarray:
    return np.array([any(-ANTES <= e - d <= DESPUES for e in desbordes) for d in picos])


def por_tramo(x: np.ndarray, y: np.ndarray) -> list[dict]:
    return [{"desde": a, "hasta": None if b == math.inf else b, "crecidas": int(o.sum()), "conRegistro": int(y[o].sum())}
            for a, b in zip(TRAMOS, TRAMOS[1:]) for o in [(x >= a) & (x < b)]]


def desde(x: np.ndarray, y: np.ndarray, parte: float) -> dict:
    """Las crecidas que llegan a esa parte del rojo, y cuántas dejaron registro."""
    return {"crecidas": int((x >= parte).sum()), "conRegistro": int(y[x >= parte].sum())}


def ajusta_curva(x: np.ndarray, y: np.ndarray, vueltas: int = 60) -> tuple[float, float]:
    """P(registro) = logística de ln(caudal/rojo), con una previa suave que impide pendientes absurdas."""
    z, b = np.c_[np.ones(len(x)), np.log(x)], np.array([-1.0, 2.0])
    centro, freno = np.array([-1.0, 2.0]), np.diag([1 / 9, 1 / 4])
    for _ in range(vueltas):
        p = 1 / (1 + np.exp(-z @ b))
        b = b + np.linalg.solve(z.T @ (z * (p * (1 - p))[:, None]) + freno, z.T @ (y - p) - freno @ (b - centro))
    return float(b[0]), float(b[1])


def _auc(y: np.ndarray, nota: np.ndarray) -> float:
    a, b = nota[y][:, None], nota[~y]
    return float(((a > b) + 0.5 * (a == b)).mean())


def _intervalo(n: int, ventaja: Callable[[np.ndarray], float]) -> dict:
    """La ventaja sobre las `n` crecidas y su intervalo del 95 %. Los sorteos sin las dos clases dan NaN y no cuentan."""
    azar = np.random.default_rng(1)
    v = np.array([ventaja(azar.integers(0, n, n)) for _ in range(SORTEOS)])
    a, b = np.nanquantile(v, (0.025, 0.975))
    return {"valor": round(ventaja(np.arange(n)), 3), "ic95": [round(float(a), 3), round(float(b), 3)]}


def _ventajas(y: np.ndarray, caudal: np.ndarray, curva: np.ndarray, rojo: np.ndarray) -> dict:
    """Cuánto mejor ordena el caudal que el sí o no del rojo (AUC), y cuánto menos se equivoca la curva (Brier)."""
    def auc(i: np.ndarray) -> float:
        if y[i].all() or not y[i].any():
            return math.nan
        return _auc(y[i], caudal[i]) - _auc(y[i], (caudal[i] >= 1).astype(float))

    def brier(i: np.ndarray) -> float:
        return float(np.mean((rojo[i] - y[i]) ** 2) - np.mean((curva[i] - y[i]) ** 2))
    return {"ventajaAuc": _intervalo(len(y), auc), "ventajaBrier": _intervalo(len(y), brier)}


def adelante(r: Rio, picos: np.ndarray, x: np.ndarray, y: np.ndarray) -> list[dict]:
    """La curva y el rojo, puestos a prueba en los años que no vieron."""
    anio = np.array([(INICIO + timedelta(days=int(d))).year for d in picos])
    salida = []
    for corte in CORTES:
        ve, no = anio < corte, anio >= corte
        if min(y[ve].sum(), y[no].sum()) < MIN_POR_LADO:
            continue
        a, b = ajusta_curva(x[ve], y[ve].astype(float))
        curva, pasa = 1 / (1 + np.exp(-(a + b * np.log(x[no])))), x >= 1
        tasa = float(y[ve].mean())
        si, nunca = (float(y[ve & m].mean()) if (ve & m).any() else tasa for m in (pasa, ~pasa))
        rojo = np.where(pasa[no], si, nunca)
        brier = {k: round(float(np.mean((v - y[no]) ** 2)), 3) for k, v in
                 (("curva", curva), ("rojo", rojo), ("tasaFija", np.full(int(no.sum()), tasa)))}
        salida.append({"corte": corte, "crecidas": int(no.sum()), "conRegistro": int(y[no].sum()), "brier": brier,
                       "aucCaudal": round(_auc(y[no], x[no]), 2), "aucRojo": round(_auc(y[no], (x[no] >= 1).astype(float)), 2),
                       **_ventajas(y[no], x[no], curva, rojo)})
    return salida


def explica(pl: dict) -> bool:
    return pl["p"] is not None and pl["p"] < P_PLACEBO


def estudia(r: Rio) -> dict:
    base = {"codigo": r.codigo, "nombre": r.nombre, "rojo": r.rojo, "areaKm2": r.area,
            "aniosConDato": int((~np.isnan(r.q)).sum() / 365.25)}
    pl = placebo(r)
    if not explica(pl):
        return {**base, "placebo": pl, "explica": False}
    picos, x = crecidas(r)
    y = con_registro(picos, r.desbordes)
    return {**base, "placebo": pl, "explica": True, "crecidas": len(picos), "conRegistro": int(y.sum()),
            "alRojo": desde(x, y, 1), "al90": desde(x, y, PARTE_DEL_ROJO),
            "tramos": por_tramo(x, y), "publicable": bool(y.sum() >= MIN_REPORTES), "adelante": adelante(r, picos, x, y)}


def junta(estudios: list[dict]) -> list[dict]:
    """Los tramos de todas las estaciones que explican sus desbordes, sumados."""
    buenos = [e["tramos"] for e in estudios if e["explica"]]
    return [{**t[0], "crecidas": sum(q["crecidas"] for q in t), "conRegistro": sum(q["conRegistro"] for q in t)}
            for t in zip(*buenos)]


def comparables(estaciones: list[dict]) -> list[dict]:
    """Las que tienen caudal en CAMELS-PE y el rojo en caudal. Un rojo en metros no se compara con metros cúbicos."""
    return [e for e in estaciones if e["camels"] and e["rojo"] and e["unidad"] == "m³/s"]


def lee_rios(camels: Path, eventos: Path) -> list[Rio]:
    est = comparables(json.loads(ESTACIONES.read_text(encoding="utf-8"))["estaciones"])
    areas, fechas = lee_areas(camels), lee_desbordes(eventos, est)
    return [Rio(e["codigo"], e["nombre"], e["rojo"]["valor"], areas[e["camels"]], lee_caudal(camels, e["camels"], areas[e["camels"]]),
                separa([(d - INICIO).days for d in fechas[e["codigo"]] if d >= INICIO])) for e in est]


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--camels", type=Path, required=True)
    ap.add_argument("--eventos", type=Path, required=True)
    ap.add_argument("--salida", type=Path, default=SALIDA)
    a = ap.parse_args(argv)
    estudios = [estudia(r) for r in lee_rios(a.camels, a.eventos)]
    doc = {"fuentes": [FUENTE_CAUDAL, "Memoria de desastres del observatorio, public/assets/historico/eventos.zip"],
           "caudal": "media diaria, 1981-01-01 a 2025-12-31", "ventanaDias": [-ANTES, DESPUES],
           "juntas": junta(estudios), "estaciones": estudios}
    a.salida.write_text(json.dumps(doc, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    for e in estudios:
        print(f"{e['nombre']:22} placebo {e['placebo']}  crecidas {e.get('crecidas')}  con registro {e.get('conRegistro')}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
