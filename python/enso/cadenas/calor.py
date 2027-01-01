"""El calor en los valles de la región Lima, semana a semana: la mínima de la noche donde se siembra papa.

Es una **estimación**, no una medición: lo que diría la malla del SENAMHI, calculado con los aeropuertos y la NASA, porque esa malla termina en 2025. En
años que no había visto falla unos 0,9 °C por semana, y en un año caliente se queda corta. 2026 es más caliente que todo lo que aprendió.

Va la mínima y no la máxima porque la papa forma el tubérculo de noche y con fresco. Cuánto calor aguanta cada cultivo llega aparte, de estudios.
"""

from __future__ import annotations

import csv
import gzip
from collections import defaultdict
from datetime import date, timedelta
from pathlib import Path

TEMPERATURA, HECTAREAS = "clima-temperatura-estimada-alimento.csv.gz", "clima-umbral-dano.csv"
SERIE = "temperatura.minima.estimada-papa"
#: Lima, Barranca, Cañete y Huaral: los de la costa. Huaura mezcla valle y chacras altas, con noches de 14 °C; las provincias de la sierra siembran en otra época.
VALLES = ("1501", "1502", "1505", "1506")
FUENTE = {"institucion": "Estimación propia con SENAMHI (PISCOt), NASA (MERRA-2) y aeropuertos", "url": "https://doi.org/10.6084/m9.figshare.35281606.v1"}


def hectareas(carpeta: Path) -> dict[str, float]:
    """Cuánta papa tenía cada valle en el censo de 2012: con eso pesa."""
    with open(carpeta / HECTAREAS, encoding="utf-8", newline="") as f:
        son = {x["lugar"]: float(x["hectareas_2012"]) for x in csv.DictReader(f) if x["alimento"] == "papa" and x["lugar"] in VALLES}
    if faltan := sorted(set(VALLES) - set(son)):
        raise ValueError(f"{HECTAREAS} no trae la papa de {', '.join(faltan)}")
    return son


def noches(carpeta: Path) -> dict[date, float]:
    """Lunes → °C. Una semana en que falta un valle no sale: el promedio cambiaría por el que falta y no por el clima."""
    pesan, vistas = hectareas(carpeta), defaultdict(dict)
    with gzip.open(carpeta / TEMPERATURA, "rt", encoding="utf-8", newline="") as f:
        for x in csv.DictReader(f):
            if x["serie"] == SERIE and x["lugar"] in pesan:
                vistas[date.fromisoformat(x["fecha"])][x["lugar"]] = float(x["valor"])
    if not vistas:
        raise ValueError(f"{TEMPERATURA} no trae {SERIE} de los valles de Lima")
    total = sum(pesan.values())
    return {s: sum(v[c] * pesan[c] for c in pesan) / total for s, v in vistas.items() if len(v) == len(pesan)}


def hasta(por_semana: dict[date, float], corte: date) -> dict[date, float]:
    return {s: v for s, v in por_semana.items() if s + timedelta(days=6) <= corte}
