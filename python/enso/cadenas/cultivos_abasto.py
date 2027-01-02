"""De dónde viene lo que llega a Lima, por departamento y provincia, día por día y mes por mes. Lo usan el calendario de cultivos y la lista de provincias frescas."""

from __future__ import annotations

import gzip
from collections import defaultdict
from pathlib import Path
from typing import Mapping

ORIGEN = "siea-origen.csv.gz"
PorMes = Mapping[str, Mapping[str, float]]
"""lugar → mes → toneladas. De dos números, un departamento; de cuatro, una provincia."""
PorDia = Mapping[str, Mapping[str, float]]
"""Lo mismo, por día."""


def por_dia(carpeta: Path, alimento: str) -> PorDia:
    """El archivo trae ochocientas mil filas: se mira el principio de cada una antes de partirla."""
    suya, sale = f"origen.{alimento},", defaultdict(lambda: defaultdict(float))
    with gzip.open(carpeta / ORIGEN, "rt", encoding="utf-8") as f:
        for fila in f:
            if fila.startswith(suya):
                _, lugar, fecha, valor, *_ = fila.split(",")
                sale[lugar][fecha] += float(valor)
    return {lugar: dict(m) for lugar, m in sale.items()}


def por_mes(t: PorDia) -> PorMes:
    sale: dict[str, dict[str, float]] = {}
    for lugar, dias in t.items():
        suyo = sale[lugar] = defaultdict(float)
        for dia, v in dias.items():
            suyo[dia[:7]] += v
    return {lugar: dict(m) for lugar, m in sale.items()}


def lee(carpeta: Path, alimento: str) -> PorMes:
    return por_mes(por_dia(carpeta, alimento))
