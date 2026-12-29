"""Los informes del PECHP desde el 1 de noviembre, para que el Tablero diga cada caudal y cada lluvia por periodo (``ext_pechp``).

* **Cada medida se junta a su modo.** El caudal de las 07:00 y lo que entró a Poechos van en ``serie``, un valor por día, y la pantalla los
  promedia. El máximo de 24 horas y la lluvia van en ``periodos``: el mayor y la suma. El agua guardada no lleva historia: vale la última.
* **Un día sin dato no se rellena.** En la serie va ``null``. Un máximo con días sin dato en medio es un mínimo, y empieza el primer día con dato.
  La lluvia siempre es un mínimo: el informe deja en blanco igual el día seco y el pluviómetro que nadie leyó.
* **Los informes viejos se piden de a pocos** y se recuerdan. Un periodo al que todavía le faltan informes por leer no sale.
"""

from __future__ import annotations

from datetime import date, timedelta
from typing import Callable, Optional

from .ext_base import Contexto, FuenteCaida
from .ext_serie import TEMPORADA

#: Informes viejos que se piden en una corrida (medio segundo cada uno), y cuántas pueden fallar antes de dejarlo para la siguiente.
POR_CORRIDA, FALLAS = 20, 3
PERIODOS = {"mes": 28, "semana": 7}
DIARIAS = ("caudal", "caudal-entrada")
#: Familia → cómo se junta un periodo.
SE_JUNTA = {"caudal-maximo": max, "lluvia-dia": lambda v: round(sum(v), 2)}
#: Cifras que publicó el operador y que ninguna otra fuente confirma. A las 04:00 de ese día el SENAMHI medía 1 864 m³/s en La Ardilla, subiendo.
SIN_CONFIRMAR = {("caudal-maximo:PECHP-ARDILLA", "2026-12-28")}
#: Cambia cuando cambia lo que se guarda de un informe: así lo recordado se vuelve a leer.
VERSION = 1

Valores = dict[str, float]


def _dias(desde: date, hasta: date) -> list[str]:
    return [(desde + timedelta(days=n)).isoformat() for n in range((hasta - desde).days + 1)]


def valores(filas: list[dict]) -> Valores:
    return {i["id"]: i["valor"] for i in filas if i["valor"] is not None}


def _guardado(ctx: Contexto, fuente: str, toca: list[str]) -> dict[str, Valores]:
    antes = ctx.estado.get(fuente) or {}
    return {d: v for d, v in antes["dias"].items() if d in toca} if antes.get("version") == VERSION else {}


def _pide(faltan: list[str], lee_dia: Callable[[date], Valores]) -> tuple[dict[str, Valores], list[str]]:
    """Los informes que se pudieron leer, y las fallas."""
    leidos: dict[str, Valores] = {}
    fallas: list[str] = []
    for d in faltan[:POR_CORRIDA]:
        try:
            leidos[d] = lee_dia(date.fromisoformat(d))
        except FuenteCaida as exc:
            fallas.append(f"{d}: {exc}")
        if len(fallas) == FALLAS:
            break
    return leidos, fallas


def recuerda(ctx: Contexto, fuente: str, hoy: date, de_hoy: Valores, lee_dia: Callable[[date], Valores]) -> tuple[dict[str, Valores], list[tuple[str, str]]]:
    """Día → lo que dijo su informe, y el aviso si faltan. Se piden del más nuevo al más viejo."""
    toca = _dias(TEMPORADA, hoy)
    leidos = {**_guardado(ctx, fuente, toca), hoy.isoformat(): de_hoy}
    nuevos, fallas = _pide([d for d in reversed(toca) if d not in leidos], lee_dia)
    leidos.update(nuevos)
    ctx.estado[fuente] = {"version": VERSION, "dias": leidos}
    faltan = len(toca) - len(leidos)
    dicho = f"faltan {faltan} informes del PECHP desde noviembre" + (f"; {fallas[-1]}" if fallas else "")
    return leidos, [("tablero-edicion-pendiente", dicho)] if faltan else []


def _serie(id_: str, leidos: dict[str, Valores], hoy: date) -> dict:
    return {"desde": TEMPORADA.isoformat(), "dias": 1, "valores": [leidos.get(d, {}).get(id_) for d in _dias(TEMPORADA, hoy)], "incompletos": 0}


def _reservas(id_: str, con: Valores, dias: list[str], valor: float) -> dict:
    """``minimo`` si falta algún día del periodo, y siempre en la lluvia; ``nota`` si el mayor es una cifra sin confirmar."""
    minimo = id_.startswith("lluvia-dia:") or len(con) < len(dias)
    dudosa = any((id_, d) in SIN_CONFIRMAR and v == valor for d, v in con.items())
    return {**({"minimo": True} if minimo else {}), **({"nota": "sin confirmar"} if dudosa else {})}


def _periodo(id_: str, leidos: dict[str, Valores], dias: list[str]) -> Optional[dict]:
    """El periodo de una medida, o ``None`` si le falta un informe por leer o si ningún informe la trae."""
    con = {d: leidos[d][id_] for d in dias if id_ in leidos.get(d, {})}
    if not con or not set(dias) <= set(leidos):
        return None
    familia = id_.split(":")[0]
    if familia == "caudal-maximo":  # el punto que empezó a medirse después: su periodo empieza ahí
        dias = [d for d in dias if d >= min(con)]
    valor = SE_JUNTA[familia](con.values())
    return {"valor": valor, "desde": dias[0], "hasta": dias[-1], **_reservas(id_, con, dias, valor)}


def _periodos(id_: str, leidos: dict[str, Valores], hoy: date) -> dict:
    inicios = {"temporada": TEMPORADA, **{p: max(TEMPORADA, hoy - timedelta(days=n - 1)) for p, n in PERIODOS.items()}}
    hechos = {p: _periodo(id_, leidos, _dias(inicio, hoy)) for p, inicio in inicios.items()}
    return {p: v for p, v in hechos.items() if v}


def _historia(id_: str, leidos: dict[str, Valores], hoy: date) -> dict:
    familia = id_.split(":")[0]
    if familia in DIARIAS:
        return {"serie": _serie(id_, leidos, hoy)}
    periodos = _periodos(id_, leidos, hoy) if familia in SE_JUNTA else {}
    return {"periodos": periodos} if periodos else {}


def con_historia(filas: list[dict], leidos: dict[str, Valores], hoy: date) -> list[dict]:
    """Las mismas filas, cada una con su serie o sus periodos."""
    return [{**i, **_historia(i["id"], leidos, hoy)} for i in filas]
