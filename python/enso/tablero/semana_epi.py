"""La semana epidemiológica: empieza en domingo, y la 1 es la que tiene el 4 de enero.

No importa nada del Tablero. ``ext_salud`` lee la sala con ``ext_diaria``, y los dos necesitan estas fechas: puestas en ``ext_salud`` se
importaban en círculo, y ``dengue`` dejaba de cargar según qué módulo se pidiera primero.
"""
from __future__ import annotations

from datetime import date, timedelta

UN_DIA = timedelta(days=1)


def _domingo_1(anio: int) -> date:
    """El domingo en que empieza la semana 1: la primera con al menos cuatro días de enero (la que tiene el 4)."""
    d = date(anio, 1, 4)
    return d - timedelta(days=(d.weekday() + 1) % 7)


def fechas_se(anio: int, semana: int) -> tuple[date, date]:
    """(domingo, sábado) de una semana epidemiológica."""
    inicio = _domingo_1(anio) + timedelta(weeks=semana - 1)
    if semana < 1 or inicio >= _domingo_1(anio + 1):
        raise ValueError(f"{anio} no tiene semana epidemiológica {semana}")
    return inicio, inicio + 6 * UN_DIA


def se_de(d: date) -> tuple[int, int]:
    """(año, semana) de un día. Los primeros días de enero pueden ser de la última semana del año anterior."""
    anio = next(a for a in (d.year + 1, d.year, d.year - 1) if _domingo_1(a) <= d)
    return anio, (d - _domingo_1(anio)).days // 7 + 1


def previa(anio: int, semana: int) -> tuple[int, int]:
    return se_de(fechas_se(anio, semana)[0] - UN_DIA)


def siguiente(anio: int, semana: int) -> tuple[int, int]:
    return se_de(fechas_se(anio, semana)[1] + UN_DIA)


def cerrada(corte: date) -> tuple[int, int]:
    """La última semana que ya tuvo siete días para completarse. Antes, faltan muchos casos por llegar (``den_lista.COMPLETA``)."""
    dia = corte - 7 * UN_DIA
    anio, semana = se_de(dia)
    return (anio, semana) if fechas_se(anio, semana)[1] == dia else previa(anio, semana)
