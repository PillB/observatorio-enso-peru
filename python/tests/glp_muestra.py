"""Una lista de precios de GLP inventada, con las quince columnas de la de OSINERGMIN: ninguna fila es de un grifo real.

Aquí no se puede usar una respuesta capturada, como en las demás fuentes: la lista trae el nombre, el RUC y la dirección de personas.
Las cantidades sí se parecen a las del 29 de diciembre de 2026 (docs/tablero/glp-senal.md).
"""

from __future__ import annotations

import importlib.util
from datetime import date, datetime, timedelta
from functools import lru_cache
from pathlib import Path

from enso.tablero.ext_base import LIMA

CONTRATO = Path(__file__).resolve().parents[2] / "docs" / "tablero" / "contrato"
_spec = importlib.util.spec_from_file_location("validar_glp", CONTRATO / "validar.py")
validar = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(validar)

CABEZA = "ID;ACTIVIDAD;REGISTRO DE HIDROCARBUROS;RUC;RAZÓN SOCIAL;DEPARTAMENTO;PROVINCIA;DISTRITO;DIRECCIÓN;FECHA DE REGISTRO;PRODUCTO;TIPO DE CLIENTE;MARCA;PRECIO DE VENTA (SOLES);UNIDAD"
#: Lo que nunca puede salir de una lectura: cada una va en todas las filas.
PRIVADO = ("20999999991", "INVERSIONES INVENTADAS", "CALLE FALSA", "MARCA SECRETA")
LIMA_P, AREQUIPA, TACNA, CALLAO, CHICA = ("LIMA", "LIMA"), ("AREQUIPA", "AREQUIPA"), ("TACNA", "TACNA"), ("PROV. CONST. DEL CALLAO", "PROV. CONST. DEL CALLAO"), ("PUNO", "PUNO")
#: Los grifos de cada provincia.
GRIFOS = {LIMA_P: 620, AREQUIPA: 40, TACNA: 20, CALLAO: 30, CHICA: 8}
INICIO, HOY = date(2026, 11, 10), date(2026, 12, 30)


def dias(desde: date, hasta: date) -> list[date]:
    return [desde + timedelta(k) for k in range((hasta - desde).days + 1)]


def codigo(lugar: tuple, n: int) -> str:
    return f"{70000 + list(GRIFOS).index(lugar) * 1000 + n}-107-2099"


def fila(lugar: tuple, n: int, dia: date, hora: str = "21:15:00.000", **cambia: str) -> str:
    casillas = {
        "id": "1", "actividad": "ESTACIÓN DE SERVICIOS CON GASOCENTRO DE GLP", "codigo": codigo(lugar, n), "ruc": PRIVADO[0], "quien": f"{PRIVADO[1]} {n} S.A.C.",
        "dep": lugar[0], "prov": lugar[1], "dist": "DISTRITO", "dir": f'"{PRIVADO[2]} {n}; ESQUINA"', "cuando": f"{dia:%Y/%m/%d} {hora}", "producto": "GLP - G",
        "cliente": "USUARIO FINAL", "marca": PRIVADO[3], "precio": "8,49", "unidad": "Galones"} | cambia
    return ";".join(casillas.values())


@lru_cache(maxsize=None)
def _lados(lugar: tuple, n: int) -> tuple[str, str]:
    """La fila de un grifo, menos la fecha."""
    antes, despues = fila(lugar, n, HOY, "@").split(f"{HOY:%Y/%m/%d} @")
    return antes, despues


def lista(desde: date = INICIO, hasta: date = HOY, callan=lambda lugar, n, dia: False, grifos: dict | None = None, mas: list[str] | None = None) -> bytes:
    """El archivo entero, ordenado por día. ``callan``: qué grifo no registró qué día."""
    filas = [cuando.join(_lados(lugar, n))
             for dia in dias(desde, hasta) for cuando in [f"{dia:%Y/%m/%d} {'09:10' if dia == hasta else '21:15'}:00.000"] for lugar, cuantos in (grifos or GRIFOS).items() for n in range(cuantos) if not callan(lugar, n, dia)]
    return ("\ufeff" + "\r\n".join([CABEZA, *filas, *(mas or [])]) + "\r\n").encode()


def calla(lugar: tuple, parte: float, desde: date, hasta: date):
    """La primera ``parte`` de los grifos de un lugar, sin registrar entre dos días."""
    return lambda otro, n, dia: otro == lugar and n < parte * GRIFOS[lugar] and desde <= dia <= hasta


def codigos_de_grifo() -> set[str]:
    return {codigo(lugar, n).split("-")[0] for lugar, k in GRIFOS.items() for n in range(k)}


def ahora(dia: date = HOY) -> datetime:
    """La hora de la corrida: 21:25 de Lima."""
    return datetime(dia.year, dia.month, dia.day, 21, 25, tzinfo=LIMA)


def fallas(doc: dict) -> list[str]:
    """Lo que no cumple del contrato (docs/tablero/contrato/glp-senal.schema.json)."""
    return validar.validar("glp-senal", doc)


def ubigeos(doc: dict) -> list[str]:
    return [p["ubigeo"] for p in doc["provincias"] if p["posible"]]
