"""Los periodos del Tablero en días, y la memoria de las notas de gob.pe que los llena.

Una búsqueda de gob.pe trae solo sus últimas notas. Lo que ya no trae sale de la memoria: de cada nota que cuenta se guardan su día y los lugares que
nombra. Lo usan la ayuda en alimentos (``ext_alimentos``) y los faltantes de medicinas (``ext_contraloria``).
"""

from __future__ import annotations

from datetime import date, datetime, timedelta
from typing import Callable

from .ext_base import LIMA, Contexto
from .ext_gobpe import identificador
from .ext_serie import TEMPORADA

#: Los periodos que se cuentan en días; el otro va desde el 1 de noviembre. Los dos incluyen el último día.
PERIODOS = {"mes": 28, "semana": 7}


def dia_de(hora: datetime) -> date:
    return hora.astimezone(LIMA).date()


def inicios(hasta: date) -> dict[str, date]:
    """Periodo → su primer día, si termina en ``hasta``. Ninguno empieza antes de noviembre."""
    return {"temporada": TEMPORADA, **{p: max(TEMPORADA, hasta - timedelta(days=dias - 1)) for p, dias in PERIODOS.items()}}


def _alcance(listas: list[list[dict]]) -> tuple[set[str], str]:
    """(los números de lo que traen las búsquedas, el primer día que cubren todas). Del día de la más vieja de una pueden faltar otras: se cuenta desde el siguiente."""
    return {identificador(n["enlace"]) for lista in listas for n in lista}, (max(dia_de(lista[-1]["hora"]) for lista in listas) + timedelta(days=1)).isoformat()


def recuerda(ctx: Contexto, fuente: str, anotadas: dict[str, dict], listas: list[list[dict]]) -> dict:
    """La memoria: ``notas``, el día y los lugares de cada nota que cuenta (``anotadas``: número → {dia, lugares}), y ``desde``, el primer día sin huecos. Las que
    ninguna búsqueda trae ya salen de aquí. Las demás valen como se acaban de leer, así un arreglo de la regla corrige también lo guardado."""
    antes, inicio, (vistas, tope) = ctx.estado.get(fuente) or {}, TEMPORADA.isoformat(), _alcance(listas)
    sigue = bool(antes) and tope <= antes["leido"]
    viejas = {k: n for k, n in antes["notas"].items() if inicio <= n["dia"] < tope and k not in vistas} if sigue else {}
    return {"leido": dia_de(ctx.ahora).isoformat(), "desde": min(antes["desde"], tope) if sigue else tope, "notas": {**viejas, **anotadas}}


def _periodo(memoria: dict, inicio: date, hoy: date, distintos: Callable[[set[str]], set[str]]) -> dict:
    """Cuántos lugares distintos hubo: se cuenta otra vez en cada periodo, porque el mismo lugar sale en varios. Si lo leído empieza después, es un mínimo."""
    desde = max(inicio.isoformat(), memoria["desde"])
    donde = distintos({c for n in memoria["notas"].values() if n["dia"] >= desde for c in n["lugares"]})
    return {"valor": len(donde), "desde": desde, "hasta": hoy.isoformat(), **({"minimo": True} if desde > inicio.isoformat() else {})}


def periodos(memoria: dict, hoy: date, distintos: Callable[[set[str]], set[str]] = set) -> dict[str, dict]:
    """La cifra de cada periodo. ``distintos``: qué lugares quedan de los que nombran las notas."""
    return {p: _periodo(memoria, inicio, hoy, distintos) for p, inicio in inicios(hoy).items()}
