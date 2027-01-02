"""¿Se explica mejor el precio de un alimento fresco si además se mira lo que llegó de los otros? Un mercado solo contra varios enlazados.

No es un pronóstico, porque lo que llegó se da por conocido, ni una causa, porque con el precio alto se manda más. Cada año se esconde por turno.
La regla, escrita antes de juntar los archivos, está en ``docs/tablero/cadenas/macro.md``. No lee 2026.

    python -m enso.cadenas.mercados_juntos CARPETA SALIDA.csv     # con siea-ingreso.csv.gz y siea-precio-lima.csv.gz
"""

from __future__ import annotations

import csv
import gzip
import sys
from datetime import date, timedelta
from pathlib import Path
from typing import NamedTuple

import numpy as np

from .macro_concurso import contra_los_signos

LIMA, DESDE, HASTA = "lima-mayor", date(2018, 12, 31), date(2025, 12, 28)
PASO, TOPE, MIN_DIAS, MIN_PERIODOS = 28, float(np.log(2)), 2200, 0.95
CERRADO = (date(2020, 3, 1), date(2020, 7, 31))
GRUPOS = {
    "tuberculo": "camote olluco papa yuca",
    "verdura": ("acelga aji-fresco ajo alcachofa apio arveja-verde berenjena beterraga caigua cebolla cebolla-otras choclo col coliflor esparrago espinaca frijol-grano-verde haba-grano-verde "
                "lechuga limon nabo pepinillo pimiento-fresco poro rabanito tomate vainita zanahoria zapallo zapallo-otras"),
    "fruta": ("chirimoya ciruela coco fresa granadilla guanabana higo limon-dulce lucuma mandarina mango manzana maracuya melocoton melon membrillo naranja pacae palta papaya pepino pera pina platano "
              "sandia toronja tuna uva"),
}
#: Cuánto sube el precio por cada parte menos que llega: elasticidad de −0,93, 60 % de lo que paga la casa es el mayorista, y la oferta responde 0,1.
PUBLICADA = 1 / (0.6 * 0.93 + 0.1)
#: Cuántos períodos propios hacen falta para que un alimento pese tanto como todos juntos.
CREE = 20
ENCOGE = tuple(10.0 ** k for k in range(0, 5))
MODELOS = ("estacion", "publicada", "propia", "grupo", "sistema", "libre")


class Datos(NamedTuple):
    """Una fila por período y una columna por alimento: el cambio del precio, el de lo que llegó, y cuánta plata mueve cada uno."""

    y: np.ndarray
    x: np.ndarray
    valor: np.ndarray
    grupo: np.ndarray
    anio: np.ndarray
    fase: np.ndarray


# --- Lectura -------------------------------------------------------------------------------------------------------------------

def _sumas(archivo: Path, prefijo: str, nombres: list[str]) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Por período: la suma y cuántos días; y cuántos días en total. Lo que no está entre las dos fechas no se guarda."""
    periodos, columna = ((HASTA - DESDE).days + 1) // PASO, {f"{prefijo}.{n}": i for i, n in enumerate(nombres)}
    suma, dias = np.zeros((periodos, len(nombres))), np.zeros((periodos, len(nombres)))
    with gzip.open(archivo, "rt", encoding="utf-8", newline="") as f:
        for r in csv.DictReader(f):
            i, t = columna.get(r["serie"]), (date.fromisoformat(r["fecha"]) - DESDE).days // PASO
            if i is not None and r["lugar"] == LIMA and 0 <= t < periodos and r["valor"] and float(r["valor"]) > 0:
                suma[t, i] += float(r["valor"])
                dias[t, i] += 1
    return suma, dias, dias.sum(axis=0)


def _cambio(v: np.ndarray) -> np.ndarray:
    with np.errstate(divide="ignore", invalid="ignore"):
        d = np.diff(np.log(v), axis=0)
    return np.where(np.isfinite(d), np.clip(d, -TOPE, TOPE), np.nan)


def arma(toneladas: np.ndarray, precio: np.ndarray, grupo: np.ndarray) -> Datos:
    """Quita los períodos que tocan el encierro, y el que se compara con uno de ellos."""
    empieza = [DESDE + timedelta(days=PASO * t) for t in range(len(precio))]
    sirve = np.array([not (e <= CERRADO[1] and e + timedelta(days=PASO - 1) >= CERRADO[0]) for e in empieza])
    queda = sirve[1:] & sirve[:-1]
    medio = [e + timedelta(days=PASO // 2) for e in empieza[1:]]
    return Datos(_cambio(precio)[queda], _cambio(toneladas)[queda], (toneladas * np.nan_to_num(precio))[1:][queda], grupo, np.array([m.year for m in medio])[queda],
                 np.array([(m.timetuple().tm_yday - 1) // PASO % 13 for m in medio])[queda])


def lee(carpeta: Path) -> tuple[list[str], Datos]:
    nombres = [n for g in GRUPOS.values() for n in g.split()]
    grupo = np.array([i for i, g in enumerate(GRUPOS.values()) for _ in g.split()])
    llega, _, _ = _sumas(carpeta / "siea-ingreso.csv.gz", "ingreso", nombres)
    suma, dias, total = _sumas(carpeta / "siea-precio-lima.csv.gz", "precio-mayor", nombres)
    entra = (total >= MIN_DIAS) & ((llega > 0).mean(axis=0) >= MIN_PERIODOS)
    precio = np.where(dias > 0, suma / np.maximum(dias, 1), np.nan)
    return [n for n, e in zip(nombres, entra) if e], arma(llega[:, entra], precio[:, entra], grupo[entra])


# --- Los modelos ---------------------------------------------------------------------------------------------------------------

def _sin_estacion(v: np.ndarray, fase: np.ndarray, aprende: np.ndarray) -> np.ndarray:
    return v - np.array([np.nanmean(v[aprende & (fase == f)], axis=0) for f in range(13)])[fase]


def _demas(d: Datos, x: np.ndarray, aprende: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """De cada alimento: lo que llegó de los otros de su grupo, y de los demás, según la plata que mueven."""
    plata, hay = d.valor[aprende].mean(axis=0), np.isfinite(x)
    def promedio(quienes: np.ndarray) -> np.ndarray:
        pesa = quienes * plata
        return (np.nan_to_num(x) @ pesa.T) / np.maximum(hay @ pesa.T, 1e-12)
    igual = d.grupo[:, None] == d.grupo[None, :]
    return promedio(igual & ~np.eye(len(igual), dtype=bool)), promedio(~igual)


def _enlazado(y: np.ndarray, causas: list[np.ndarray], aprende: np.ndarray) -> np.ndarray:
    """Una pendiente para todos por cada causa; la primera, la propia, se dobla un poco para cada alimento."""
    x = np.stack(causas, axis=-1)
    sirve = np.isfinite(y) & np.isfinite(x).all(axis=-1) & aprende[:, None]
    pesa = np.where(sirve, 1 / np.nanstd(np.where(sirve, y, np.nan), axis=0), 0)
    b = np.linalg.lstsq((x * pesa[..., None])[sirve], (y * pesa)[sirve], rcond=None)[0]
    resto, propia = np.where(sirve, y - np.nan_to_num(x) @ b, 0), np.where(sirve, x[..., 0], 0)
    tipico = (propia ** 2).sum(axis=0) / sirve.sum(axis=0)
    dobla = (propia * resto).sum(axis=0) / ((propia ** 2).sum(axis=0) + CREE * tipico)
    return x @ b + x[..., 0] * dobla


def _mueven(z: np.ndarray, r: np.ndarray, fuerza: float, de: np.ndarray) -> np.ndarray:
    return z @ np.linalg.solve(z[de].T @ z[de] + fuerza * np.eye(z.shape[1]) * (z[de] ** 2).sum(axis=0).mean() / 100, z[de].T @ r[de])


def _libre(d: Datos, aprende: np.ndarray) -> np.ndarray:
    """La propia, más cada alimento moviendo a cada otro, encogido hacia nada. Cuánto, lo dicen los años que no son el escondido.

    Cada año de prueba se queda también fuera de su estación: dentro de ella, lo suyo es el resto de los otros con el signo cambiado, y acertarle no cuesta nada.
    """
    def limpio(de: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
        y, x = _sin_estacion(d.y, d.fase, de), _sin_estacion(d.x, d.fase, de)
        propia = _enlazado(y, [x], de)
        return np.nan_to_num(x), np.nan_to_num(y - propia), propia
    falla = np.zeros(len(ENCOGE))
    for a in np.unique(d.anio[aprende]):
        de = aprende & (d.anio != a)
        z, r, _ = limpio(de)
        falla += [float(abs(r - _mueven(z, r, k, de))[d.anio == a].sum()) for k in ENCOGE]
    z, r, propia = limpio(aprende)
    return propia + _mueven(z, r, ENCOGE[int(falla.argmin())], aprende)


def explica(d: Datos, escondido: int) -> dict[str, np.ndarray]:
    """Lo que cada modelo dice del cambio del precio, sin la estación, de cada período; aprendido sin el año ``escondido``."""
    aprende = d.anio != escondido
    y, x = _sin_estacion(d.y, d.fase, aprende), _sin_estacion(d.x, d.fase, aprende)
    grupo, resto = _demas(d, x, aprende)
    propia = _enlazado(y, [x], aprende)
    return {"estacion": np.zeros(y.shape), "publicada": -PUBLICADA * x, "propia": propia, "grupo": _enlazado(y, [x, grupo], aprende),
            "sistema": _enlazado(y, [x, grupo, resto], aprende), "libre": _libre(d, aprende)}


def errores(d: Datos) -> dict[str, np.ndarray]:
    """(año, alimento): el error absoluto medio de cada modelo en el año que no vio, todos en los mismos casos."""
    sale: dict[str, list[np.ndarray]] = {m: [] for m in MODELOS}
    for a in np.unique(d.anio):
        es, y = d.anio == a, _sin_estacion(d.y, d.fase, d.anio != a)
        dice = explica(d, a)
        hay = np.isfinite(y) & np.isfinite(dice["publicada"])
        for m in MODELOS:
            sale[m].append(np.nanmean(np.where(hay, abs(y - dice[m]), np.nan)[es], axis=0))
    return {m: np.array(v) for m, v in sale.items()}


def por_anio(e: dict[str, np.ndarray]) -> dict[str, np.ndarray]:
    """Cada alimento pesa lo mismo: su error sobre el usual de ``estacion``."""
    return {m: np.nanmean(v / np.nanmean(e["estacion"], axis=0), axis=1) for m, v in e.items()}


def gana(p: dict[str, np.ndarray], rival: str, modelos: tuple[str, ...]) -> dict[str, tuple[float, float]]:
    """Cuánto menos falla, en %, y la p contando que se miran todos los ``modelos``."""
    d = np.column_stack([p[rival] - p[m] for m in modelos])
    ps = contra_los_signos(d)
    return {m: (100 * float(d[:, j].mean() / p[rival].mean()), float(ps[j])) for j, m in enumerate(modelos)}


def main(argv: list[str]) -> int:
    nombres, d = lee(Path(argv[0]))
    p = por_anio(errores(d))
    sale = {("propia", m): v for m, v in gana(p, "propia", ("grupo", "sistema", "libre")).items()} | {("estacion", m): v for m, v in gana(p, "estacion", ("publicada", "propia")).items()}
    anios = [int(a) for a in np.unique(d.anio)]
    with open(argv[1], "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["rival", "modelo", "falla_menos", "p", *(f"en_{a}" for a in anios), "alimentos", "periodos"])
        for (rival, m), (g, q) in sale.items():
            w.writerow([rival, m, round(g, 1), round(q, 3), *(round(100 * (1 - b / a), 1) for a, b in zip(p[rival], p[m])), len(nombres), len(d.anio)])
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
