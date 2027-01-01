"""Lo último medido en el campo, la pesca, la industria que procesa lo de los dos, y todo el país: cuánto se produjo contra el mismo mes de un año antes.

Lo calcula el INEI a mediados del segundo mes, y de ahí se lee (``datos_inei``). El Banco Central lo copia en su servicio de datos hacia el día 23: esta es esa copia, el respaldo. Algunas
veces responde con una revisión contra programas, y no se insiste. Va al lado de lo que otros esperan para 2027, y nunca en su lugar: una cifra es de un mes que pasó y la otra, de un año
que empieza.

* **Se lee por el nombre.** El servicio devuelve las series en otro orden que el pedido: leídas por posición, la pesca quedaría en todo el país.
* **La industria es la del BCRP.** El INEI separa la «fabril primaria» de otra manera: en octubre de 2026, −13,7 % y no −12,9 %. En las otras tres, los dos dicen lo mismo.
* **El mes puede corregirse** hasta años después. Se toma lo que dice hoy.
* **Vence al terminar el mes en que debió salir el que sigue:** octubre se ve hasta el 31 de enero.
"""

from __future__ import annotations

from datetime import date, timedelta
from typing import NamedTuple

from .inflacion import _mes
from .refresco import FuenteCambio


class Caja(NamedTuple):
    serie: str
    #: Cómo la llama el BCRP, sin el grupo.
    nombre: str
    que: str


GRUPO = "Producto bruto interno y demanda interna (variación porcentual interanual)"
CAJAS = {"comida": Caja("PN01713AM", "Agropecuario", "Todo el campo"), "pesca": Caja("PN01716AM", "Pesca", "Pesca"),
         "industria": Caja("PN01721AM", "Manufactura - Procesadores Recursos Primarios", "Industria que procesa pescado, azúcar, metales y petróleo"), "pbi": Caja("PN01728AM", "PBI", "Todo el país")}
SITIO = "https://estadisticas.bcrp.gob.pe/estadisticas/series"
SIN_DATO, UNIDAD = "n.d.", "% contra un año antes"
#: El mes que más subió desde 1995 fue uno de pesca después de otro casi sin ella. Bajar, no se baja de todo.
TODO, MUCHO = -100, 2000


def pregunta(hoy: date) -> str:
    """Desde enero del año pasado: en enero y febrero todavía no hay ningún mes de este."""
    return f"{SITIO}/api/{'-'.join(c.serie for c in CAJAS.values())}/json/{hoy.year - 1}-1/{hoy.year}-12"


def mas(mes: date, cuantos: int) -> date:
    """El primer día de ese mes, tantos meses después."""
    n = 12 * mes.year + mes.month - 1 + cuantos
    return date(n // 12, n % 12 + 1, 1)


def vence(mes: date, tarda: int = 2) -> date:
    """El último día del mes en que tenía que salir el que sigue. ``tarda``: cuántos meses después sale cada uno."""
    return mas(mes, tarda + 2) - timedelta(days=1)


def _ultimo(caja: Caja, meses: list[tuple[date, str]]) -> tuple[date, float]:
    con_dato = [(m, float(v)) for m, v in meses if v != SIN_DATO]
    if not con_dato:
        raise FuenteCambio(f"el BCRP no trae ningún mes de «{caja.nombre}» ({caja.serie})")
    mes, valor = max(con_dato)
    if not TODO <= valor <= MUCHO:
        raise FuenteCambio(f"el BCRP da {valor} en «{caja.nombre}» de {mes:%Y-%m}: no es un cambio en por ciento")
    return mes, valor


def arma(doc: dict) -> dict:
    """La parte del documento, de la respuesta del BCRP."""
    nombres, esperan = [s["name"] for s in doc["config"]["series"]], {f"{GRUPO} - {c.nombre}": (k, c) for k, c in CAJAS.items()}
    if sorted(nombres) != sorted(esperan):
        raise FuenteCambio(f"el BCRP respondió {nombres} y se pidió {[*esperan]}")
    sale = {}
    for i, nombre in enumerate(nombres):
        k, c = esperan[nombre]
        mes, valor = _ultimo(c, [(_mes(p["name"]), p["values"][i]) for p in doc["periods"]])
        sale[k] = {"caja": k, "valor": round(valor, 1), "unidad": UNIDAD, "mes": f"{mes:%Y-%m}", "que": c.que, "quien": "Banco Central de Reserva (BCRP)",
                   "serie": c.serie, "url": f"{SITIO}/mensuales/resultados/{c.serie}/html", "vence": vence(mes).isoformat()}
    return {"ultimos": [sale[k] for k in CAJAS]}
