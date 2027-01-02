"""Lo último medido en el campo, la pesca, la industria que procesa lo de los dos, y todo el país: cuánto se produjo en los últimos doce meses contra los doce anteriores y, aparte, en el
último mes contra el mismo de un año antes.

**Va primero lo de doce meses,** que es lo que se puede poner al lado de una cifra de año entero. El mes suelto engaña: en octubre de 2026 el campo produjo 9,7 % menos, y en doce meses, lo
mismo que antes. Desde 2007, lo que dijo un mes en la pesca y en la industria acertó hacia dónde iban los doce siguientes la mitad de las veces.

Lo calcula el INEI a mediados del segundo mes, y de ahí se lee (``datos_inei``). El Banco Central lo copia en su servicio de datos hacia el día 23: esta es esa copia, el respaldo. De la
industria es la única fuente: el INEI no publica sus doce meses, y separa la «fabril primaria» de otra manera (−13,7 % en octubre de 2026 y no −12,9 %). El servicio algunas veces responde con
una revisión contra programas, y no se insiste.

* **Se lee por el nombre.** El servicio devuelve las series en otro orden que el pedido: leídas por posición, la pesca quedaría en todo el país.
* **Los doce meses se suman del índice,** y el índice se comprueba: lo que da cada mes contra un año antes tiene que ser lo que el BCRP publica en otra serie.
* **El mes puede corregirse** hasta años después. Se toma lo que dice hoy.
* **Vence al terminar el mes en que debió salir el que sigue:** octubre se ve hasta el 31 de enero.
"""

from __future__ import annotations

from datetime import date, timedelta
from typing import Iterable, NamedTuple

from ..feeds import MONTHS_ES
from .inflacion import _mes
from .refresco import FuenteCambio


class Caja(NamedTuple):
    #: La serie del índice, y la de cada mes contra el mismo de un año antes.
    indice: str
    cambio: str
    #: Cómo la llama el BCRP, sin el grupo.
    nombre: str
    que: str


INDICE, CAMBIO = (f"Producto bruto interno y demanda interna ({x})" for x in ("índice 2007 = 100", "variación porcentual interanual"))
CAJAS = {"comida": Caja("PN01755AM", "PN01713AM", "Agropecuario", "Todo el campo"), "pesca": Caja("PN01758AM", "PN01716AM", "Pesca", "La pesca"),
         "industria": Caja("PN01763AM", "PN01721AM", "Manufactura - Procesadores Recursos Primarios", "La industria que procesa pescado, azúcar, metales y petróleo"),
         "pbi": Caja("PN01770AM", "PN01728AM", "PBI", "Todo el país")}
SITIO = "https://estadisticas.bcrp.gob.pe/estadisticas/series"
SIN_DATO, UNIDAD = "n.d.", "% en doce meses, contra los doce anteriores"
#: Cuánto pueden diferir las dos series del BCRP, y desde cuánto se dice que algo cambió.
IGUAL, CASI = 0.05, 0.5
NOMBRES = {n: k for k, n in MONTHS_ES.items() if k != "septiembre"}


def pregunta(hoy: date, cuales: Iterable[str] = CAJAS) -> str:
    """Dos años y medio: el último mes puede ser de hace cuatro, y se necesitan los veinticuatro que terminan en él."""
    desde, series = mas(hoy, -30), [s for k in cuales for s in CAJAS[k][:2]]
    return f"{SITIO}/api/{'-'.join(series)}/json/{desde.year}-{desde.month}/{hoy.year}-12"


def mas(mes: date, cuantos: int) -> date:
    """El primer día de ese mes, tantos meses después."""
    n = 12 * mes.year + mes.month - 1 + cuantos
    return date(n // 12, n % 12 + 1, 1)


def vence(mes: date, tarda: int = 2) -> date:
    """El último día del mes en que tenía que salir el que sigue. ``tarda``: cuántos meses después sale cada uno."""
    return mas(mes, tarda + 2) - timedelta(days=1)


# --- Cómo va en el documento --------------------------------------------------------------------------------------------------

def cuanto(valor: float) -> str:
    v = round(valor, 1)
    return "casi lo mismo que" if abs(v) < CASI else f"{abs(v):.1f} % {'más' if v > 0 else 'menos'} que".replace(".", ",")


def caja(k: str, mes: date, doce: float, del_mes: float, de: dict) -> dict:
    """``de``: quién lo dice y dónde se mira."""
    que, nombre = CAJAS[k].que, NOMBRES[mes.month]
    dice = (f"En los doce meses hasta {nombre} de {mes.year}, {que[0].lower()}{que[1:]} produjo {cuanto(doce)} en los doce anteriores. "
            f"En {nombre} solo, {cuanto(del_mes)} un año antes.")
    return {"caja": k, "valor": round(doce, 1), "unidad": UNIDAD, "mes": f"{mes:%Y-%m}", "delMes": round(del_mes, 1), "que": que, "dice": dice, **de, "vence": vence(mes).isoformat()}


# --- La copia del BCRP --------------------------------------------------------------------------------------------------------

def _serie(doc: dict, nombre: str) -> dict[date, float]:
    i = [s["name"] for s in doc["config"]["series"]].index(nombre)
    return {_mes(p["name"]): float(p["values"][i]) for p in doc["periods"] if p["values"][i] != SIN_DATO}


def _suma(indice: dict[date, float], hasta: date, c: Caja) -> float:
    meses = [mas(hasta, -i) for i in range(12)]
    if falta := [f"{m:%Y-%m}" for m in meses if m not in indice]:
        raise FuenteCambio(f"al índice del BCRP de «{c.nombre}» ({c.indice}) le falta {', '.join(sorted(falta))}")
    return sum(indice[m] for m in meses)


def _comprueba(indice: dict[date, float], cambio: dict[date, float], c: Caja) -> None:
    """Mes por mes, el índice tiene que dar el cambio que el mismo banco publica: si no, uno de los dos es de otra cosa."""
    for m in sorted(cambio.keys() & indice.keys()):
        if (antes := indice.get(mas(m, -12))) and abs(100 * (indice[m] / antes - 1) - cambio[m]) > IGUAL:
            raise FuenteCambio(f"el BCRP da {cambio[m]:.1f} en «{c.nombre}» de {m:%Y-%m} ({c.cambio}) y su índice ({c.indice}) da {100 * (indice[m] / antes - 1):.1f}")


def _ultimo(doc: dict, c: Caja) -> tuple[date, float, float]:
    """(El último mes, los doce meses, el mes suelto.)"""
    indice, cambio = (_serie(doc, f"{g} - {c.nombre}") for g in (INDICE, CAMBIO))
    if not (meses := indice.keys() & cambio.keys()):
        raise FuenteCambio(f"el BCRP no trae ningún mes de «{c.nombre}» ({c.indice}, {c.cambio})")
    _comprueba(indice, cambio, c)
    mes = max(meses)
    return mes, 100 * (_suma(indice, mes, c) / _suma(indice, mas(mes, -12), c) - 1), cambio[mes]


def arma(doc: dict, cuales: Iterable[str] = CAJAS) -> dict:
    """La parte del documento, de la respuesta del BCRP."""
    suyas = {k: CAJAS[k] for k in cuales}
    nombres, esperan = [s["name"] for s in doc["config"]["series"]], [f"{g} - {c.nombre}" for g in (INDICE, CAMBIO) for c in suyas.values()]
    if sorted(nombres) != sorted(esperan):
        raise FuenteCambio(f"el BCRP respondió {nombres} y se pidió {esperan}")
    return {"ultimos": [caja(k, *_ultimo(doc, c), {"quien": "Banco Central de Reserva (BCRP)", "serie": c.indice, "url": f"{SITIO}/mensuales/resultados/{c.indice}/html"}) for k, c in suyas.items()]}
