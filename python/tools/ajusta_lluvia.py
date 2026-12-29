"""Rehace la corrección de «más de 20 mm» (``enso.tablero.pro_correccion``) y la prueba con días que no vio.

    python -m tools.ajusta_lluvia --corridas CARPETA --estaciones CARPETA [--colombia CARPETA] [--escribe]

1. **Ajusta** la curva con los pluviómetros del SENAMHI (rama ``data-estaciones``) y las corridas de los 14 días anteriores; las que
   falten en ``--corridas`` se bajan (unos 27 MB cada una).
2. **La prueba en el Perú** sacando cada día, con el anterior y el siguiente, y prediciéndolo con los demás. Al lado van las otras
   formas que se probaron y los umbrales de 50 y 100 mm.
3. **La prueba en Colombia** (``--colombia``, unos 550 MB y media hora la primera vez): un día de cada cinco desde octubre de 2025, con los
   pluviómetros del IDEAM sumados de 07:00 a 07:00. La curva peruana se aplica tal cual.

Los intervalos del 95 % remuestrean días enteros. Con ``--escribe`` guarda la curva y ``docs/tablero/prueba-lluvia.json``, solo si le
gana al modelo en el Perú con todo el intervalo; con otro resultado sale con 1 y no toca nada.
"""

from __future__ import annotations

import argparse
import json
import sys
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Callable, NamedTuple, Optional
from urllib.parse import urlencode

import httpx
import numpy as np

from enso.tablero import pro_archivo, pro_correccion, verificacion
from enso.tablero.pro_ecmwf import ESPEJO, PASO, UMBRALES, Corrida, bajar, leer_indice, recortar, url
from enso.tablero.pro_lluvia import MOSTRADOS, celda
from enso.tablero.pro_red import FuenteError, cliente_http, pide
from tools.ajusta_estaciones import IDEAM

SALIDA = Path(__file__).resolve().parents[2] / "docs/tablero/prueba-lluvia.json"
CAJA_COLOMBIA = (13.5, -5.0, -82.5, -66.0)
COLOMBIA_DESDE, COLOMBIA_DIAS, COLOMBIA_CADA = date(2025, 10, 20), 86, 5
IDEAM_UTC_HASTA, IDEAM_LOCAL_DESDE = date(2026, 7, 23), date(2026, 8, 12)
#: En 10 minutos. Una estación con una lectura mayor, o negativa, no cuenta ese día.
LECTURA_MAXIMA_MM = 60
#: Un día de cada tramo: a 2, 5 y 10 días. Así cada caso colombiano es de una sola corrida.
HORIZONTES = {2: "1-3", 5: "4-7", 10: "8-14"}
VUELTAS = 2000
HILOS = 4


class Datos(NamedTuple):
    """Una fila por corrida, día y pluviómetro."""

    dia: np.ndarray  # ordinal
    horizonte: np.ndarray
    mm: np.ndarray
    p: np.ndarray  # (fila, umbral), de 0 a 1

    def de(self, umbral: int) -> tuple[np.ndarray, np.ndarray]:
        return self.p[:, UMBRALES.index(umbral)], (self.mm > umbral).astype(float)

    def solo(self, m: np.ndarray) -> Datos:
        return Datos(*(x[m] for x in self))


def _une(partes: list[Datos]) -> Datos:
    return Datos(*(np.concatenate(x) for x in zip(*partes)))


# --- Formas de la curva -------------------------------------------------------------------------------------------

def _logistica(rasgo: Callable[[np.ndarray], np.ndarray]):
    """Regresión logística de una variable, por Newton."""
    def ajusta(p: np.ndarray, y: np.ndarray) -> np.ndarray:
        x, t = np.column_stack([np.ones(len(p)), rasgo(p)]), np.zeros(2)
        for _ in range(50):
            q = 1 / (1 + np.exp(-np.clip(x @ t, -30, 30)))
            paso = np.linalg.solve((x * (q * (1 - q))[:, None]).T @ x + 1e-9 * np.eye(2), x.T @ (y - q))
            t = t + paso
            if np.abs(paso).max() < 1e-9:
                return t
        raise ValueError(f"el ajuste no convergió: {t}")

    return ajusta, lambda t, p: 1 / (1 + np.exp(-(t[0] + t[1] * rasgo(p))))


def _logit(p: np.ndarray) -> np.ndarray:
    q = np.clip(p, 0.005, 0.995)
    return np.log(q / (1 - q))


FORMAS = {
    "raiz": _logistica(np.sqrt),
    "logit": _logistica(_logit),
    "factor": (lambda p, y: np.array([y.sum() / p.sum()]), lambda t, p: t[0] * p),
}


# --- Medir --------------------------------------------------------------------------------------------------------

def compara(dia: np.ndarray, antes: np.ndarray, ahora: np.ndarray, y: np.ndarray) -> dict:
    """Cuánto baja el puntaje de Brier, con su intervalo del 95 % remuestreando días."""
    dias, cual = np.unique(dia, return_inverse=True)
    a, b = (np.bincount(cual, (q - y) ** 2) for q in (antes, ahora))
    w = np.random.default_rng(1).multinomial(len(dias), np.full(len(dias), 1 / len(dias)), VUELTAS)
    bajo, alto = np.quantile(1 - (w @ b) / (w @ a), [0.025, 0.975])
    return {"casos": len(y), "dias": len(dias), "ocurrio": round(float(y.mean()), 4), "brierModelo": round(float(a.sum() / len(y)), 4),
            "brierCorregido": round(float(b.sum() / len(y)), 4), "mejoraPct": round(100 * float(1 - b.sum() / a.sum()), 1),
            "intervalo95": [round(100 * float(bajo), 1), round(100 * float(alto), 1)], "diasMejor": int((b < a).sum())}


def sin_ver(d: Datos, umbral: int, forma: str) -> np.ndarray:
    """Cada día predicho por una curva que no lo vio, ni al anterior ni al siguiente."""
    ajusta, aplica = FORMAS[forma]
    p, y = d.de(umbral)
    q = np.zeros(len(p))
    for dia in np.unique(d.dia):
        otros = np.abs(d.dia - dia) > 1
        q[d.dia == dia] = aplica(ajusta(p[otros], y[otros]), p[d.dia == dia])
    return q


def _con_piso(q: np.ndarray, d: Datos) -> np.ndarray:
    return np.maximum(q, d.p[:, UMBRALES.index(50)])


def _altas(p: np.ndarray, y: np.ndarray, desde: float) -> dict:
    m = p >= desde
    return {"desde": desde, "casos": int(m.sum()), "dicho": round(float(p[m].mean()), 2) if m.any() else None,
            "ocurrio": round(float(y[m].mean()), 2) if m.any() else None}


def _tramos(d: Datos) -> dict[str, np.ndarray]:
    return {t: (d.horizonte >= a) & (d.horizonte <= b) for t, a, b in (("1-3", 1, 3), ("4-7", 4, 7), ("8-14", 8, 14))}


def _resultado(d: Datos, q: np.ndarray) -> dict:
    p, y = d.de(pro_correccion.UMBRAL)
    return {t: {**compara(d.dia[m], p[m], q[m], y[m]), "altasModelo": _altas(p[m], y[m], 0.6), "altasCorregido": _altas(q[m], y[m], 0.4)}
            for t, m in _tramos(d).items()}


def _otro_umbral(d: Datos, umbral: int) -> dict:
    """Las tres formas en un umbral que va sin corregir, y cuánto da de más el modelo cuando dice un número alto."""
    p, y = d.de(umbral)
    cerca = _tramos(d)["1-3"]
    return {"altasModelo": _altas(p[cerca], y[cerca], 0.4),
            "formas": {f: {t: compara(d.dia[m], p[m], q[m], y[m]) for t, m in _tramos(d).items()} for f in FORMAS for q in [sin_ver(d, umbral, f)]}}


def prueba_peru(d: Datos) -> dict:
    formas = {f: sin_ver(d, pro_correccion.UMBRAL, f) for f in FORMAS}
    p, y = d.de(pro_correccion.UMBRAL)
    otros = {f"{u} mm": _otro_umbral(d, u) for u in MOSTRADOS if u != pro_correccion.UMBRAL}
    return {"publicada": _resultado(d, _con_piso(formas["raiz"], d)),
            "formas": {f: compara(d.dia, p, q, y) for f, q in formas.items()}, "otrosUmbrales": otros}


# --- Los datos del Perú -------------------------------------------------------------------------------------------

def _de_corrida(c: Corrida, por_dia: dict[date, np.ndarray]) -> list[Datos]:
    salida = []
    for dia, h in verificacion._dias(c):
        if dia in por_dia:
            f, k, mm = por_dia[dia].T
            p = c.p[c.dias.index(dia)][:, f.astype(int), k.astype(int)].T / 100
            salida.append(Datos(np.full(len(mm), dia.toordinal()), np.full(len(mm), h), mm, p))
    return salida


def peru(corridas: Path, estaciones: Path, hoy: date) -> Datos:
    filas: dict[date, list] = {}
    for m in verificacion.medidas(estaciones, hoy):
        filas.setdefault(m.dia, []).append((*celda(m.lat, m.lon), m.mm))
    _completa(corridas, min(filas), max(filas))
    por_dia = {d: np.array(l, dtype=float) for d, l in filas.items()}
    return _une([x for c in pro_archivo.corridas(corridas) for x in _de_corrida(pro_archivo.abrir(corridas, c), por_dia)])


def _completa(carpeta: Path, primero: date, ultimo: date) -> None:
    """Baja lo que falte. Sin una corrida el ajuste sale igual con las demás, y se dice cuál faltó."""
    fin = datetime(ultimo.year, ultimo.month, ultimo.day, tzinfo=timezone.utc)
    n = 2 * ((ultimo - primero).days + verificacion.MAXIMO) + 1
    faltan = [c for k in range(n) if (c := fin - timedelta(hours=12 * k)) not in set(pro_archivo.corridas(carpeta))]

    def una(c: datetime) -> None:
        try:
            with cliente_http() as cliente:
                pro_archivo.guardar(carpeta, bajar(c, cliente))
        except FuenteError as e:
            print(f"::warning::{c:%Y-%m-%d %HZ}: sin esa corrida. {e}", file=sys.stderr)

    with ThreadPoolExecutor(HILOS) as hilos:
        list(hilos.map(una, faltan))


# --- Los datos de Colombia ----------------------------------------------------------------------------------------

def ventana_ideam(d: date) -> tuple[datetime, datetime]:
    """De las 07:00 a las 07:00 de Lima, en la hora que escribía el IDEAM: UTC hasta el 23 de julio de 2026 y hora de Colombia, que es la
    de Lima, desde el 12 de agosto. El cambio no está anunciado: lo dicen sus termómetros, con la mínima a las 11 antes y a las 5 después. En medio,
    todo quedó con fecha del 24 de julio: esos días no sirven."""
    if d + timedelta(days=1) <= IDEAM_UTC_HASTA:
        ini = datetime(d.year, d.month, d.day, 12)
    elif d >= IDEAM_LOCAL_DESDE:
        ini = datetime(d.year, d.month, d.day, 7)
    else:
        raise FuenteError(f"el IDEAM cambió de reloj entre el {IDEAM_UTC_HASTA} y el {IDEAM_LOCAL_DESDE}")
    return ini, ini + timedelta(days=1)


def consulta_ideam(d: date) -> str:
    """Una lectura por estación y minuto: algunas llegan repetidas y la suma las contaba dos veces."""
    ini, fin = ventana_ideam(d)
    grupo = "codigoestacion,latitud,longitud"
    return (f"select {grupo},fechaobservacion,max(valorobservado) as v where fechaobservacion >= '{ini.isoformat()}' "
            f"and fechaobservacion < '{fin.isoformat()}' group by {grupo},fechaobservacion limit 1000000 "
            f"|> select {grupo},sum(v) as mm,count(*) as n,min(v) as menor,max(v) as mayor group by {grupo} limit 50000")


def _pide_ideam(cliente: httpx.Client, d: date) -> list[dict]:
    filas = json.loads(pide(cliente, IDEAM + "?" + urlencode({"$query": consulta_ideam(d)})))
    return [f for f in filas if float(f["menor"]) >= 0 and float(f["mayor"]) <= LECTURA_MAXIMA_MM]


def _pide_modelo(cliente: httpx.Client, d: date, h: int) -> np.ndarray:
    corrida = datetime(d.year, d.month, d.day, 12, tzinfo=timezone.utc) - timedelta(days=h)
    parte = "240" if h < 10 else "360"
    indice = pide(cliente, url(corrida, parte, "index", ESPEJO)).decode("utf-8")
    suyos = {m.umbral: m for m in leer_indice(corrida, parte, indice) if m.dia == d}
    if tuple(sorted(suyos)) != UMBRALES:
        raise FuenteError(f"{corrida:%Y-%m-%d %HZ}, día {d}: umbrales {sorted(suyos)}")
    grib = url(corrida, parte, "grib2", ESPEJO)
    return np.stack([np.rint(recortar(pide(cliente, grib, (m.inicio, m.largo)), m, corrida, CAJA_COLOMBIA)).astype("uint8")
                     for _, m in sorted(suyos.items())])


def _baja_colombia(carpeta: Path) -> None:
    carpeta.mkdir(parents=True, exist_ok=True)

    def uno(d: date) -> None:
        destino = carpeta / f"{d}.npz"
        if destino.exists():
            return
        try:
            with cliente_http() as cliente:
                filas = _pide_ideam(cliente, d)
                p = np.stack([_pide_modelo(cliente, d, h) for h in HORIZONTES])
        except (FuenteError, ValueError, KeyError, TypeError) as e:
            print(f"::warning::Colombia, {d}: sin ese día. {e}", file=sys.stderr)
            return
        v = np.array([[float(f[k]) for k in ("latitud", "longitud", "mm", "n")] for f in filas]).reshape(-1, 4)
        np.savez_compressed(destino, p=p, cod=np.array([f["codigoestacion"] for f in filas], dtype=str), v=v)

    with ThreadPoolExecutor(HILOS) as hilos:
        list(hilos.map(uno, [COLOMBIA_DESDE + timedelta(days=COLOMBIA_CADA * k) for k in range(COLOMBIA_DIAS)]))


def _habituales(dias: list[tuple[date, dict]]) -> dict[str, float]:
    """Cuántas lecturas manda cada estación en un día normal, si se la vio diez días o más."""
    n: dict[str, list[float]] = {}
    for _, z in dias:
        for cod, cuantas in zip(z["cod"].tolist(), z["v"][:, 3].tolist()):
            n.setdefault(cod, []).append(cuantas)
    return {k: float(np.quantile(v, 0.9)) for k, v in n.items() if len(v) >= 10}


def colombia(carpeta: Path) -> Datos:
    """Un día de una estación vale si trae el 80 % de las lecturas que suele mandar: con menos, la suma se queda corta."""
    _baja_colombia(carpeta)
    dias = []
    for ruta in sorted(carpeta.glob("*.npz")):
        with np.load(ruta, allow_pickle=False) as z:
            dias.append((date.fromisoformat(ruta.stem), {k: z[k] for k in z.files}))
    normal, partes = _habituales(dias), []
    for d, z in dias:
        lat, lon, mm, n = z["v"].reshape(-1, 4).T
        f, k = np.rint((CAJA_COLOMBIA[0] - lat) / PASO).astype(int), np.rint((lon - CAJA_COLOMBIA[2]) / PASO).astype(int)
        minimo = np.array([0.8 * normal.get(c, np.inf) for c in z["cod"].tolist()])
        vale = (n >= minimo) & (mm >= 0) & (mm < 500) & (f >= 0) & (f < z["p"].shape[2]) & (k >= 0) & (k < z["p"].shape[3])
        partes += [Datos(np.full(vale.sum(), d.toordinal()), np.full(vale.sum(), h), mm[vale], z["p"][i][:, f[vale], k[vale]].T / 100)
                   for i, h in enumerate(HORIZONTES)]
    return _une(partes)


# --- Todo junto ---------------------------------------------------------------------------------------------------

def gana(tramos: dict) -> bool:
    """Todo el intervalo por encima de cero en los tres tramos."""
    return all(t["intervalo95"][0] > 0 for t in tramos.values())


def main(argv: Optional[list[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--corridas", type=Path, required=True)
    ap.add_argument("--estaciones", type=Path, required=True)
    ap.add_argument("--colombia", type=Path)
    ap.add_argument("--hasta", type=date.fromisoformat, default=date.today(), help="primer día que ya no entra (AAAA-MM-DD)")
    ap.add_argument("--escribe", action="store_true")
    a = ap.parse_args(argv)
    d = peru(a.corridas, a.estaciones, a.hasta)
    p, y = d.de(pro_correccion.UMBRAL)
    t = FORMAS["raiz"][0](p, y)
    desde, hasta = (date.fromordinal(int(x(d.dia))).isoformat() for x in (np.min, np.max))
    curva = {"umbral": pro_correccion.UMBRAL, "a": round(float(t[0]), 3), "b": round(float(t[1]), 3),
             "ajuste": {"desde": desde, "hasta": hasta, "dias": len(np.unique(d.dia)), "casos": len(y)}}
    prueba = {"curva": curva, "peru": prueba_peru(d)}
    if a.colombia:
        c = colombia(a.colombia)
        prueba["colombia"] = {"publicada": _resultado(c, _con_piso(FORMAS["raiz"][1]((curva["a"], curva["b"]), c.de(20)[0]), c))}
    print(json.dumps(prueba, ensure_ascii=False, indent=1))
    if not gana(prueba["peru"]["publicada"]):
        print("::error::La curva no le gana al modelo en todos los tramos: no se guarda.", file=sys.stderr)
        return 1
    if a.escribe:
        pro_correccion.RUTA.write_text(json.dumps(curva, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        SALIDA.write_text(json.dumps(prueba, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
