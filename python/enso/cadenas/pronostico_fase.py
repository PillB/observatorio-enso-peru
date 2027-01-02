"""Cuando un alimento viene subiendo, su rango acierta menos de lo que dice: aquí se sabe si viene subiendo y cuánto contuvo el rango en ese caso.

El del puesto promete 8 de cada 10. En calma y bajando cumple; en los alimentos que llevaban cuatro semanas subiendo contuvo 71 de cada 100 en el examen. Mientras no haya un rango
mejor, la pantalla dice la cifra de verdad. Lo midió la validación, con la definición escrita antes, y lo deja en ``pronostico_fase.json``: las preguntas que no están ahí cumplen
también subiendo.
"""

from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path

import numpy as np

from .pronostico_bases import historia_de
from .pronostico_panel import Vista

FASE = Path(__file__).with_name("pronostico_fase.json")
#: Cuatro semanas, contra lo que ese alimento suele cambiar en cuatro. Sin un año de esos cambios no se sabe qué es lo usual.
SEMANAS, MINIMO = 4, 52
#: Cuántas veces lo usual es «viene subiendo».
SUBE = 1.0


@lru_cache(maxsize=1)
def _medido() -> dict[str, dict]:
    return json.loads(FASE.read_text(encoding="utf-8"))


def cuanto_viene(vista: Vista, serie: str, lugar: str) -> float:
    """Lo que cambió entre la última semana con precio y la de cuatro antes, en veces el tamaño del medio de todos sus cambios anteriores. Con signo; ``nan`` si no se sabe."""
    y = historia_de(vista, serie, lugar).y
    ultima = int(np.flatnonzero(np.isfinite(y))[-1])
    cambio = y[SEMANAS:] - y[:-SEMANAS]
    antes = cambio[:max(0, ultima - SEMANAS)]
    antes = antes[np.isfinite(antes)]
    return float(cambio[ultima - SEMANAS] / np.median(np.abs(antes))) if len(antes) >= MINIMO else float("nan")


def subiendo(grupo: str, modelo: str, vista: Vista, serie: str, lugar: str) -> dict:
    """``{"subiendo": …}`` con lo que contuvo su rango de 80 %, si ese alimento viene subiendo y la validación midió que ahí ese modelo acierta menos. Si no, nada."""
    medido = _medido().get(grupo, {}).get(modelo)
    return {"subiendo": medido} if medido and cuanto_viene(vista, serie, lugar) > SUBE else {}
