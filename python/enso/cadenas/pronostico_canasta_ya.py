"""Cuánto cambió ya lo básico en cada departamento: las cuatro semanas que terminaron contra las cuatro anteriores. Es una cuenta, no un pronóstico.

Va al lado del rango porque el rango casi siempre cruza el cero: sin lo que ya pasó, la página diría «puede subir o bajar» diecinueve veces.

Aquí se mira además cuánto pesan los alimentos que entran en la cuenta. Contarlos no basta: el 28 de diciembre de 2026 Apurímac tenía precio de 13 de sus 14 en los dos meses que se
comparan, y el que faltaba era la papa: más de la tercera parte de lo que cuestan juntos, y lo que más había subido. La cuenta pasó de 28 a 2 % en una semana porque la papa salió de
ella, no porque algo bajara.
"""

from __future__ import annotations

from typing import NamedTuple, Optional

import numpy as np

from . import pronostico_canasta as canasta
from .pronostico_panel import Vista

#: Qué parte de lo que cuestan juntos tienen que traer los alimentos con precio. En 99 de cada 100 semanas desde 2020 la traen.
PESAN = 0.9
#: Lo usual: entre qué cifras cayeron 8 de cada 10 de estos mismos cambios. Con menos de dos años no se dice.
USUAL, SEMANAS = (0.1, 0.9), 104
#: Cuántos alimentos se nombran como mucho, y cuántos soles de cada 100 tiene que haber agregado cada uno: por menos, el tercer lugar cambiaba con un día más de precios.
SE_NOMBRAN, AGREGA = 3, 1.0
NOMBRES = {"aceite": "el aceite", "ajo": "el ajo", "arroz": "el arroz", "azucar": "el azúcar", "camote": "el camote", "carne-de-res": "la carne de res", "cebolla": "la cebolla",
           "choclo": "el choclo", "fideos": "los fideos", "huevos": "los huevos", "leche": "la leche", "lenteja": "la lenteja", "limon": "el limón", "papa": "la papa",
           "platano": "el plátano", "pollo": "el pollo", "tomate": "el tomate", "yuca": "la yuca", "zanahoria": "la zanahoria", "zapallo": "el zapallo"}


class Mes(NamedTuple):
    """(alimento, semana). ``hay``: con precio en esas cuatro semanas; ``con_los_dos``: y en las cuatro de antes; ``cuesta``: lo que se paga por él, con su último precio conocido."""

    alimentos: list[str]
    pct: np.ndarray  # (semana)
    hay: np.ndarray
    con_los_dos: np.ndarray
    cuesta: np.ndarray
    suma: np.ndarray  # (alimento): de cada 100 soles de las cuatro semanas de antes, cuántos agregó en las que terminaron


def _ultimo(x: np.ndarray) -> np.ndarray:
    """(alimento, semana) → el último conocido hasta esa semana. Del que nunca tuvo, nada."""
    cual = np.maximum.accumulate(np.where(np.isfinite(x), np.arange(x.shape[1]), -1), axis=1)
    return np.where(cual >= 0, np.take_along_axis(x, np.maximum(cual, 0), 1), np.nan)


def _mes(vista: Vista, departamento: str) -> Mes:
    kilos = canasta.pesos()[departamento]
    alimentos, pesan = list(kilos), np.array(list(kilos.values()))
    mes = canasta.del_mes(canasta._por_ciudad(vista, departamento, alimentos, canasta._semanal))
    antes = canasta._antes(mes, canasta.MES)
    hay, antes_hay = np.isfinite(mes), np.isfinite(antes)
    a, b, _ = (x[:, -1] for x in canasta.cada_uno(antes, mes, pesan))
    return Mes(alimentos, 100 * np.expm1(canasta.cambio(antes, mes, pesan)), hay.any(0), (hay & antes_hay).any(0), _ultimo(canasta.del_medio(mes)) * pesan[:, None],
               100 * (b - a) / max(a.sum(), 1e-9))


def _parte(entran: np.ndarray, cuesta: np.ndarray) -> np.ndarray:
    """(semana) → de cada sol de lo básico, cuánto es de los que entran."""
    todo = np.nansum(cuesta, 0)
    return np.divide(np.nansum(np.where(entran, cuesta, 0.0), 0), todo, out=np.zeros(len(todo)), where=todo > 0)


def lo_que_falta(vista: Vista, departamento: str) -> str:
    """Por qué lo que se pronostica no sería lo básico, o vacío: el alimento que más pesa, si los que no tienen precio pasan de la décima parte."""
    m = _mes(vista, departamento)
    if _parte(m.hay, m.cuesta)[-1] >= PESAN:
        return ""
    sin = np.where(m.hay[:, -1], 0.0, np.nan_to_num(m.cuesta[:, -1]))
    nombre = f"de {NOMBRES[m.alimentos[int(sin.argmax())]]}".replace("de el ", "del ")
    return f"en el último mes no hay precio {nombre}, que es {100 * sin.max() / np.nansum(m.cuesta[:, -1]):.0f} de cada 100 soles de lo básico"


def _los_que_mas(m: Mes) -> list[dict]:
    """Los que más lo subieron, de más a menos, en soles de cada 100. Es una suma y no una causa: con los que bajaron da ``pct``."""
    soles = [(round(float(m.suma[k]), 1), m.alimentos[k]) for k in np.argsort(-m.suma, kind="stable")[:SE_NOMBRAN]]
    return [{"nombre": NOMBRES[a].split(" ", 1)[1], "soles": s} for s, a in soles if s >= AGREGA]


def ya_cambio(vista: Vista, departamento: str) -> Optional[dict]:
    """``pct``, y entre qué cifras (``usual``) cayeron 8 de cada 10 de esos cambios desde 2019, sin los que comparten semanas con este. Nada si faltan alimentos que pesan. Si subió
    más de lo usual, también qué alimentos lo subieron más (``alimentos``)."""
    m = _mes(vista, departamento)
    pct = np.where(_parte(m.con_los_dos, m.cuesta) >= PESAN, m.pct, np.nan)
    antes = pct[:-canasta.MES]
    antes = antes[np.isfinite(antes)]
    if len(antes) < SEMANAS or not np.isfinite(pct[-1]):
        return None
    dice = {"pct": round(float(pct[-1]), 1), "usual": [round(float(x), 1) for x in np.quantile(antes, USUAL)]}
    nombra = _los_que_mas(m) if dice["pct"] > max(dice["usual"][1], 0) else []
    return {**dice, "alimentos": nombra} if nombra else dice
