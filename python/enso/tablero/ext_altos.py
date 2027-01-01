"""Qué ríos, distritos con aviso de huaico y lagunas estuvieron altos cada día, para poder contarlos por periodo.

El SENAMHI y el INAIGEM solo publican lo de ahora, y nadie guardaba lo de antes. Desde el primer día que corre este código, el robot anota de cada
lugar el nivel más alto que tuvo ese día. Con eso, la fila del país dice cuántos lugares **distintos** llegaron a naranja o a rojo en cada periodo::

    "altos": {"semana": {"valor": 12, "rojos": 5, "desde": "2026-12-30", "hasta": "2027-01-02", "deptos": {"20": 7, "24": 5}}, …}

* Sumar los de cada día contaría siete veces un río que estuvo alto toda la semana: cada lugar cuenta una vez.
* ``antes`` es cuántos hubo en los mismos días de justo antes, si se leyeron todos. ``bimestre``, los últimos 56 días, sale cuando hay tanta historia: es la otra
  columna de la tarjeta.
* ``desde`` es el primer día que se anotó, si es posterior al del periodo: la pantalla dice desde cuándo se sabe. Lo anterior no se puede recuperar.
* Un día en que la fuente no se leyó no es un día sin ninguno: si falta alguno, la cifra es un mínimo.
* Las lagunas se anotan igual, desde amarillo, que es desde donde las nombra el Tablero. No tienen una fila del país donde contarlas.

En la memoria, cada lugar es una cifra por día («0032»: el tercer día, rojo) y ``leidos`` dice qué días se leyó la fuente. Una temporada son unos 150 kB.
"""

from __future__ import annotations

import re
from collections import Counter
from datetime import date, datetime, timedelta
from typing import Iterable, Iterator, NamedTuple

from .ext_base import LIMA, FuenteCaida, codigo_dep, departamentos
from .ext_dias import inicios

MEMORIA = "altos"
NARANJA, ROJO = 2, 3
SI = "1"
BIMESTRE = 56


class Grupo(NamedTuple):
    familia: str
    #: Desde qué nivel se anota.
    minimo: int
    #: La fila del país que lleva la cuenta, si hay.
    fila: str = ""


GRUPOS = {"rios": Grupo("rio-estacion", NARANJA, "rio-umbral:PE"), "quebradas": Grupo("aviso-quebradas", NARANJA, "quebradas-distritos:PE"),
          "lagunas": Grupo("laguna", 1)}


def _lugar(i: dict) -> str:
    """«20:210503»: su departamento y su código. El de una estación o una laguna está al final de su nombre; si no se reconoce, va vacío y cuenta en el país."""
    donde = i["ambito"]
    if donde["nivel"] == "distrito":
        return f"{donde['codigo'][:2]}:{donde['codigo']}"
    m = re.search(r"\(([^()]+)\)$", donde["nombre"])
    try:
        return f"{codigo_dep(m[1]) if m else ''}:{donde['codigo']}"
    except FuenteCaida:
        return f":{donde['codigo']}"


def _suyas(grupo: Grupo, filas: list[dict]) -> list[dict]:
    return [i for i in filas if i["id"].partition(":")[0] == grupo.familia and i["estado"] == "vigente" and i["nivel"]]


def _se_leyo(grupo: Grupo, filas: list[dict], suyas: list[dict]) -> bool:
    """Un día sin ningún aviso de huaico no trae ningún distrito, y sí se leyó: lo dice la fila del país."""
    return bool(suyas) or any(i["id"] == grupo.fila and i["estado"] == "vigente" and i["valor"] == 0 for i in filas)


def _marca(dias: str, n: int, nivel: int) -> str:
    """El día ``n`` queda con el nivel más alto que tuvo. Los días en que no figuró son cero."""
    dias = dias.ljust(n + 1, "0")
    return f"{dias[:n]}{max(int(dias[n]), nivel)}{dias[n + 1:]}"


def _anota(memoria: dict, grupo: Grupo, filas: list[dict], hoy: date) -> None:
    suyas = _suyas(grupo, filas)
    if not _se_leyo(grupo, filas, suyas):
        return
    desde = date.fromisoformat(memoria.setdefault("desde", hoy.isoformat()))
    n, son = (hoy - desde).days, memoria.setdefault("son", {})
    if n < 0:  # una corrida con la hora de antes no corrige lo anotado
        return
    memoria["leidos"] = _marca(memoria.get("leidos", ""), n, int(SI))
    for i in suyas:
        if i["nivel"]["rango"] >= grupo.minimo:
            son[_lugar(i)] = _marca(son.get(_lugar(i), ""), n, i["nivel"]["rango"])


def _altos(memoria: dict, k: int, fin: int | None = None) -> Iterator[tuple[str, int]]:
    """(lugar, su nivel más alto desde el día ``k``) de los que llegaron a naranja."""
    for lugar, dias in memoria["son"].items():
        if (peor := max(map(int, dias[k:fin]), default=0)) >= NARANJA:
            yield lugar, peor


def _por_depto(lugares: Iterable[str]) -> dict[str, int]:
    valen = set(departamentos())  # un código que no existe haría rechazar el documento entero
    van = Counter(lugar.partition(":")[0] for lugar in lugares)
    return {dep: van[dep] for dep in sorted(van) if dep in valen}


def _antes(memoria: dict, k: int, cuantos: int) -> dict:
    """Cuántos lugares hubo en los ``cuantos`` días anteriores al ``k``. Con un día sin leer no se dice: parecería que después subió."""
    completo = k >= cuantos and memoria["leidos"][k - cuantos:k].count(SI) == cuantos
    return {"antes": sum(1 for _ in _altos(memoria, k - cuantos, k))} if completo else {}


def _periodo(memoria: dict, inicio: date, hoy: date) -> dict:
    primero = date.fromisoformat(memoria["desde"])
    desde = max(inicio, primero)
    k, cuantos = (desde - primero).days, (hoy - desde).days + 1
    son = dict(_altos(memoria, k))
    leidos = memoria["leidos"][k:].count(SI)
    return {"valor": len(son), "rojos": sum(peor == ROJO for peor in son.values()), "desde": desde.isoformat(), "hasta": hoy.isoformat(),
            "deptos": _por_depto(son), **_antes(memoria, k, cuantos), **({"minimo": True} if leidos < cuantos else {})}


def _cuales(memoria: dict, hoy: date) -> dict[str, date]:
    """Los periodos que se cuentan, con su primer día."""
    dos_meses = hoy - timedelta(days=BIMESTRE - 1)
    return {**inicios(hoy), **({"bimestre": dos_meses} if memoria["desde"] <= dos_meses.isoformat() else {})}


def agrega(estado: dict, filas: list[dict], ahora: datetime) -> None:
    """Anota lo de hoy y le pone ``altos`` a las filas del país."""
    hoy, por_id = ahora.astimezone(LIMA).date(), {i["id"]: i for i in filas}
    for clave, grupo in GRUPOS.items():
        memoria = estado.setdefault(MEMORIA, {}).setdefault(clave, {})
        _anota(memoria, grupo, filas, hoy)
        if grupo.fila in por_id and memoria.get("leidos") and date.fromisoformat(memoria["desde"]) + timedelta(len(memoria["leidos"]) - 1) <= hoy:
            por_id[grupo.fila]["altos"] = {p: _periodo(memoria, inicio, hoy) for p, inicio in _cuales(memoria, hoy).items()}
