"""Cuánto creció lo que llega a Lima desde los años con que se compara. Sin esto una semana cualquiera sale por encima de lo usual y una escasez parece menor.

Un solo crecimiento para todos los alimentos: la mediana de cuánto creció cada uno, en las 52 semanas que terminan 26 antes contra esas mismas de los cinco años
anteriores. Con el de cada alimento, el limón de 2024, normal después de un 2023 malo, salía 16 % por encima de lo usual; uno solo no mueve la mediana de 77. Y como es el mismo
para cada región, las regiones siguen sumando el total. Lo que cuesta: la papa crece más que el resto y su escasez se ve 3 o 4 puntos menor de lo que puede ser.

Tiene un piso, la tendencia de todos los años: si la emergencia dura un año más, lo que llega de menos no se vuelve lo usual. Validación lo midió en la nota 20 de sus veredictos.
"""

from __future__ import annotations

import csv
import gzip
from datetime import date, timedelta
from itertools import combinations
from pathlib import Path
from statistics import median
from typing import Optional

import numpy as np

ARCHIVO, SERIE, LUGAR, SEMANA = "siea-ingreso.csv.gz", "ingreso", "lima-mayor", timedelta(days=7)
#: La ventana, en semanas; con cuántas de cada lado vale; cuántos años son «los anteriores»; y cuántos bloques de un año mira la tendencia.
ANIO, LEJOS, RECIENTES, ANTERIORES, ANIOS, BLOQUES, MINIMO_BLOQUES = 52, 26, 40, 150, 5, 7, 3
#: Un alimento cuenta si tiene dato en nueve de cada diez semanas, y una semana del total, si lo tienen nueve de cada diez alimentos.
COMPLETO = 0.9


def _lunes(dia: date) -> date:
    return dia - timedelta(days=dia.weekday())


def por_dia(ruta: Path) -> list[tuple[str, date, float]]:
    with gzip.open(ruta, "rt", encoding="utf-8", newline="") as f:
        filas = [(x["serie"], date.fromisoformat(x["fecha"]), float(x["valor"])) for x in csv.DictReader(f) if x["lugar"] == LUGAR and x["serie"].startswith(f"{SERIE}.")]
    if not filas:
        raise ValueError(f"{ruta.name} no trae ningún ingreso a Lima")
    return filas


def lee(carpeta: Path) -> tuple[date, np.ndarray]:
    """(el primer lunes, alimentos × semanas). Queda en blanco la semana a la que le falta un día y aquella en que no llegó nada: el que llega por temporadas no dice cuánto crece."""
    filas = por_dia(carpeta / ARCHIVO)
    desde, hasta = _lunes(min(dia for _, dia, _ in filas)), max(dia for _, dia, _ in filas)
    donde = {s: n for n, s in enumerate(sorted({s for s, _, _ in filas}))}
    suma, hay = (np.zeros((len(donde), (hasta - desde).days // 7 + 1)) for _ in range(2))
    for s, dia, v in filas:
        cual = donde[s], (dia - desde).days // 7
        suma[cual] += v
        hay[cual] += 1
    return desde, np.where((hay == 7) & (suma > 0), suma, np.nan)


def _media(m: np.ndarray, cuales: list[int], minimo: int) -> np.ndarray:
    """De cada fila, la media de esas columnas; en blanco si tiene ``minimo`` o menos."""
    trozo = m[:, [c for c in cuales if c >= 0]]
    hay = np.isfinite(trozo).sum(1)
    return np.where(hay > minimo, np.nansum(trozo, 1) / np.maximum(hay, 1), np.nan)


def _ventana(i: int, anio: int = 0) -> list[int]:
    """Las 52 semanas que terminan 26 antes de ``i``, o las mismas de ``anio`` años atrás."""
    return [i - LEJOS - k - ANIO * anio for k in range(1, ANIO + 1)]


def de_los_alimentos(m: np.ndarray, i: int) -> Optional[float]:
    """La mediana, entre los alimentos, de cuánto creció cada uno."""
    with np.errstate(invalid="ignore", divide="ignore"):
        veces = _media(m, _ventana(i), RECIENTES) / _media(m, [c for n in range(1, ANIOS + 1) for c in _ventana(i, n)], ANTERIORES)
    veces = veces[np.isfinite(veces)]
    return float(np.median(veces)) if len(veces) else None


def de_la_tendencia(total: np.ndarray, i: int) -> Optional[float]:
    """Lo que crece el total en los tres años que hay, en promedio, hasta los cinco anteriores: la pendiente de en medio entre los promedios de cada año."""
    bloques = {n: float(v) for n in range(BLOQUES) if np.isfinite(v := _media(total[None], _ventana(i, n), RECIENTES - 1)[0]) and v > 0}
    if len(bloques) < MINIMO_BLOQUES:
        return None
    return float(np.exp((ANIOS + 1) / 2 * median((np.log(bloques[a]) - np.log(bloques[b])) / (b - a) for a, b in combinations(bloques, 2))))


def crecimiento(desde: date, m: np.ndarray) -> dict[date, float]:
    """Lunes → por cuánto hay que multiplicar el promedio de los cinco años anteriores. Las semanas sin historia suficiente no están."""
    m = m[np.isfinite(m).mean(1) >= COMPLETO]
    total = np.where(np.isfinite(m).mean(0) >= COMPLETO, np.nansum(m, 0), np.nan) if len(m) else np.zeros(0)
    salen = {desde + SEMANA * i: (de_los_alimentos(m, i), de_la_tendencia(total, i)) for i in range(len(total))}
    return {s: max(mediana, piso or 0.0) for s, (mediana, piso) in salen.items() if mediana}


def carga(carpeta: Path) -> dict[date, float]:
    return crecimiento(*lee(carpeta))
