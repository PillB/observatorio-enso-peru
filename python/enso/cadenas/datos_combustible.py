"""El diésel en soles por galón: cada semana por departamento (MINEM, desde mayo de 2024) y cada mes en Lima desde 2010 (BCRP).

El BCRP publica un índice **real**: lo que costó el diésel descontada la inflación. Lo que paga un camionero es lo nominal, así que aquí se le
devuelve la inflación con el IPC de la misma respuesta, y se lleva a soles con los meses en que también informó el MINEM.

También el dólar y el petróleo WTI de cada día, que se mueven semanas antes que el grifo.
"""

from __future__ import annotations

import re
from collections import defaultdict
from datetime import date
from statistics import median
from typing import Iterable, Iterator

from ..tablero.ext_ritmo import habil
from .datos_base import PAIS, Fila, codigo, lunes

SERIE = "precio-combustible.diesel"
CUADRO = re.compile(r"PRECIOS?\s+DE\s+DI[EÉ]SEL\s+B5[^\n]*UV[^\n]*")
CORTE = re.compile(r"Fecha:\s*Al\s+(\d{1,2})[./-](\d{1,2})[./-](\d{4})")
FILA = re.compile(r"^\s*([A-ZÁÉÍÓÚÑ][A-Za-zÁÉÍÓÚÑáéíóúñ. ]+?)\s+(\d{1,2}\.\d{2})\s+(\d{1,2}\.\d{2})\s+(\d{1,2}\.\d{2})\s*$", re.M)
MESES = {m: i for i, m in enumerate("Ene Feb Mar Abr May Jun Jul Ago Set Oct Nov Dic".split(), 1)} | {"Sep": 9}
#: Con menos departamentos que estos el cuadro no se leyó entero.
DEPARTAMENTOS = 20
#: El BCRP actualiza el mes anterior en los primeros días del siguiente: visto el 4 de diciembre para noviembre de 2026. Con margen, el 7.
DIA_BCRP = 7


def _lugar(nombre: str) -> str | None:
    llano = re.sub(r"^PROV\.?\s*CONST\.?\s*(DEL?)?\s*", "", nombre.strip(), flags=re.I)
    return PAIS if llano.lower().startswith("total") else codigo(llano)


def _precios(cuadro: str) -> dict[str, float]:
    """Lugar → promedio, hasta la fila del total. Lo que sigue ya es otro cuadro."""
    precios: dict[str, float] = {}
    for nombre, minimo, medio, maximo in FILA.findall(cuadro):
        lugar = _lugar(nombre)
        if not lugar or lugar in precios:
            continue
        if not float(minimo) <= float(medio) <= float(maximo):
            raise ValueError(f"el promedio de {nombre} ({medio}) no está entre su mínimo y su máximo ({minimo} y {maximo})")
        precios[lugar] = float(medio)
        if lugar == PAIS:
            break
    return precios


def semana(texto: str) -> tuple[date, dict[str, float]]:
    """La fecha del informe del MINEM y el precio promedio por departamento. ``ValueError`` si falta algo o si un promedio se sale de su mínimo y su máximo."""
    corte, cuadro = CORTE.search(texto), CUADRO.search(texto)
    if not corte or not cuadro:
        raise ValueError("al informe le falta la fecha" if not corte else "el informe no trae el cuadro del diésel")
    precios = _precios(texto[cuadro.end():])
    if PAIS not in precios or len(precios) < DEPARTAMENTOS:
        raise ValueError(f"solo se leyeron {len(precios)} lugares del cuadro del diésel")
    return date(int(corte[3]), int(corte[2]), int(corte[1])), precios


def semanales(informes: Iterable[tuple[str, date]]) -> Iterator[Fila]:
    """Cada informe es su texto y el día en que se publicó. Si dos caen en la misma semana vale el último."""
    por_semana: dict[date, tuple[date, date, dict[str, float]]] = {}
    for texto, publicado in informes:
        corte, precios = semana(texto)
        previo = por_semana.get(lunes(corte))
        if previo is None or corte > previo[0]:
            por_semana[lunes(corte)] = corte, max(publicado, corte), precios
    for inicio, (_, publicado, precios) in por_semana.items():
        yield from (Fila(f"{SERIE}.semanal", lugar, inicio, precio, publicado) for lugar, precio in precios.items())


def nominal(respuesta: dict) -> dict[date, float]:
    """El índice real por el IPC: cuánto costó el diésel cada mes, en una escala cualquiera. Un mes «n.d.» no sale."""
    sale = {}
    for p in respuesta["periods"]:
        mes, anio = p["name"].split(".")
        try:
            real, ipc = (float(v) for v in p["values"])
        except ValueError:
            continue
        sale[date(int(anio), MESES[mes], 1)] = real * ipc / 100
    return sale


def mensuales(respuesta: dict, semanas: Iterable[Fila]) -> Iterator[Fila]:
    """El mes en soles por galón de Lima: la escala es la mediana de MINEM entre BCRP en los meses con los dos."""
    indice, en_lima = nominal(respuesta), defaultdict(list)
    for f in semanas:
        if f.lugar == "15":
            en_lima[f.fecha.replace(day=1)].append(f.valor)
    razones = [sum(v) / len(v) / indice[m] for m, v in en_lima.items() if m in indice]
    if not razones:
        raise ValueError("ningún mes tiene a la vez el índice del BCRP y el precio del MINEM: no hay cómo llevarlo a soles")
    escala = median(razones)
    for mes, valor in indice.items():
        sale = date(mes.year + mes.month // 12, mes.month % 12 + 1, DIA_BCRP)
        yield Fila(f"{SERIE}.mensual", "15", mes, valor * escala, sale)


def diarias(respuesta: dict, serie: str) -> Iterator[Fila]:
    """Una serie diaria del BCRP. El dato de un día se pudo leer el hábil siguiente (visto el 31 de diciembre de 2026 con el del 30)."""
    for p in respuesta["periods"]:
        dia, mes, anio = p["name"].split(".")
        if p["values"][0] != "n.d.":
            fecha = date(2000 + int(anio), MESES[mes], int(dia))
            yield Fila(serie, PAIS, fecha, float(p["values"][0]), habil(fecha, 1))
