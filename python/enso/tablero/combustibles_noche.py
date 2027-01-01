"""Hace cuántos días registró su último precio de GLP cada grifo, por provincia y noche. Solo cuentas: de ningún grifo queda nada.

El Excel de últimos precios trae una fila por grifo y producto, y cada registro nuevo borra la fecha del anterior. Lo que no se cuenta
esa noche se pierde. Cálculo puro: quien lee el Excel y sube las cuentas es ``tools/combustibles_noche.py``. Las reglas y lo que una
copia puede decir, en ``docs/tablero/combustibles.md``, «Las cuentas de GLP de cada noche».

* **De qué noche es una copia.** De la más cercana al último registro del archivo: del mediodía de ese día al mediodía siguiente. Si hay
  varias de la misma noche, queda la que terminó más cerca de la medianoche.
* **El reloj de la celda es el de Lima.** El 1 de enero de 2027, un archivo bajado a las 11:28 de Lima traía registros hasta las 10:59.
* **No es una señal ni una cuenta oficial.** No entra en la regla del GLP ni en ninguna pantalla.
"""

from __future__ import annotations

import json
import re
from collections import Counter
from datetime import date, datetime, timedelta
from typing import Callable, Iterable, Mapping, NamedTuple

from .combustibles_precios import LecturaCaida, clase, instante

ESQUEMA, TOTAL = "glp-noche/1", "PE"
COLUMNAS = ("DEPARTAMENTO", "PROVINCIA", "FCHA_REGISTRO", "PRODUCTO", "CODIGO_OSINERG")
#: Con menos grifos que estos, la provincia va solo en el total del país: la cuenta señalaría a un negocio.
MINIMO = 12
#: La mitad de los 1 791 grifos con GLP del 1 de enero de 2027. Con menos, el archivo está incompleto: no es una falta de gas.
PISO = 900
#: Un total que cambia más que esto de una noche a otra es un archivo malo. Si sigue igual pasados CONFIA días, es el número nuevo, y las
#: noches que esperaban entran con él. Una que en ESPERA_DIAS no se pareció a ninguna se aparta.
SALTO, CONFIA, ESPERA_DIAS = 0.20, 7, 30
#: La parte de las filas que puede venir rota o con fecha futura, y la de grifos sin provincia conocida, antes de rechazar el archivo.
ROTAS, SIN_LUGAR = 0.01, 0.02
MARGEN = timedelta(hours=1)
#: Un archivo hecho a medianoche termina unos minutos antes, en su último registro: igual está completo.
CASI = timedelta(minutes=15)
#: Noches que se guardan: un año y el mes que hace falta para compararlo con el anterior.
GUARDA = 400
#: Después de ese día, ese día, 1 a 7 días antes, 8 a 29, y 30 o más (cerrado o sin vender GLP).
CUBETAS = ("despues", "0", "1", "2", "3", "4", "5", "6", "7", "8-29", "30+")
NOTA = ("Grifos con GLP vehicular según hace cuántos días registraron su último precio, contados desde esa noche. Sale de un archivo que solo "
        "guarda el último registro. PE es todo el país. Una noche que no está es una noche sin dato, no un cero.")
_LUGAR, _HASTA = re.compile(r"PE|\d{4}"), re.compile(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d")


class NoSeEntiende(RuntimeError):
    """Las cuentas guardadas no tienen la forma que este programa escribe: no se pisan."""


class Informe(NamedTuple):
    grifos: int
    rotas: int
    futuras: int
    sin_lugar: int


class _Registro(NamedTuple):
    cuando: datetime
    grifo: str
    lugar: tuple[str, str]
    glp: bool


def _registro(fila: Mapping[str, str | None]) -> _Registro | None:
    if any(not (fila.get(c) or "").strip() for c in COLUMNAS):
        return None
    try:
        cuando = instante(fila["FCHA_REGISTRO"]).replace(tzinfo=None)
    except (ArithmeticError, ValueError):
        return None
    return _Registro(cuando, fila["CODIGO_OSINERG"].strip(), (fila["DEPARTAMENTO"], fila["PROVINCIA"]), clase(fila["PRODUCTO"]) == "glp")


def _tope(malas: int, todas: int, parte: float, que: str) -> None:
    if malas > todas * parte:
        raise LecturaCaida(que, f"{malas} de {todas}")


def _a_tiempo(filas: list, ahora: datetime) -> tuple[list[_Registro], int, int]:
    """Las filas que se entienden y no son del futuro. Unas pocas malas se dejan fuera; muchas detienen la lectura."""
    if not filas:
        raise LecturaCaida("el Excel no trae registros")
    enteras = [r for r in map(_registro, filas) if r]
    rotas = len(filas) - len(enteras)
    _tope(rotas, len(filas), ROTAS, "demasiadas filas incompletas o con una fecha que no se entiende")
    buenas = [r for r in enteras if r.cuando <= ahora + MARGEN]
    futuras = len(enteras) - len(buenas)
    _tope(futuras, len(filas), ROTAS, "el archivo trae fechas futuras, o el reloj de esta máquina está atrasado")
    return buenas, rotas, futuras


def _por_grifo(registros: Iterable[_Registro]) -> dict[str, _Registro]:
    """El registro de GLP más nuevo de cada grifo: repetido o mudado de provincia, cuenta una vez."""
    out: dict[str, _Registro] = {}
    for r in registros:
        if r.glp and (r.grifo not in out or r.cuando > out[r.grifo].cuando):
            out[r.grifo] = r
    return out


def noche_de(hasta: datetime) -> date:
    return (hasta - timedelta(hours=12)).date()


def _cubeta(dias: int) -> int:
    return min(dias, 7) + 1 if dias < 8 else 9 if dias < 30 else 10


def _lugar(busca: Callable[[str, str], str], lugar: tuple[str, str]) -> str | None:
    try:
        return busca(*lugar)
    except LecturaCaida:
        return None


def copia(filas: list[Mapping[str, str | None]], ahora: datetime, busca: Callable[[str, str], str]) -> tuple[str, dict, Informe]:
    """(noche, {"hasta", "lugares"}, informe) de un Excel. ``ahora`` es la hora de Lima, sin zona."""
    registros, rotas, futuras = _a_tiempo(filas, ahora)
    hasta = max(r.cuando for r in registros)
    noche, grifos = noche_de(hasta), _por_grifo(registros)
    if len(grifos) < PISO:
        raise LecturaCaida("el Excel trae muy pocos grifos con GLP", f"{len(grifos)}, y el mínimo es {PISO}")
    cuentas: dict[str, Counter] = {TOTAL: Counter()}
    for r in grifos.values():
        cual = _cubeta((noche - r.cuando.date()).days)
        cuentas[TOTAL][cual] += 1
        cuentas.setdefault(_lugar(busca, r.lugar) or "", Counter())[cual] += 1
    sin_lugar = sum(cuentas.pop("", Counter()).values())
    _tope(sin_lugar, len(grifos), SIN_LUGAR, "demasiados grifos en provincias que no están en el ubigeo del INEI")
    lugares = {u: [c[i] for i in range(len(CUBETAS))] for u, c in sorted(cuentas.items()) if sum(c.values()) >= MINIMO}
    return noche.isoformat(), {"hasta": hasta.isoformat(timespec="seconds"), "lugares": lugares}, Informe(len(grifos), rotas, futuras, sin_lugar)


def _cuenta_bien(c: object) -> bool:
    return isinstance(c, list) and len(c) == len(CUBETAS) and all(type(n) is int and n >= 0 for n in c)


def _hasta_bien(noche: str, hasta: object) -> bool:
    return isinstance(hasta, str) and _HASTA.fullmatch(hasta) is not None and noche_de(datetime.fromisoformat(hasta)).isoformat() == noche


def _lugares_bien(lugares: object) -> bool:
    return isinstance(lugares, dict) and TOTAL in lugares and all(_LUGAR.fullmatch(u) and _cuenta_bien(c) for u, c in lugares.items())


def _noche_bien(noche: str, una: object) -> bool:
    return isinstance(una, dict) and set(una) == {"hasta", "lugares"} and _hasta_bien(noche, una["hasta"]) and _lugares_bien(una["lugares"])


def _exige(doc: object) -> dict[str, dict]:
    """La única forma que entra o sale: fechas, códigos de provincia y cuentas. Un nombre, un RUC o una dirección no caben."""
    try:
        noches = doc["noches"] if isinstance(doc, dict) and set(doc) == {"schema", "nota", "noches"} and doc["schema"] == ESQUEMA and doc["nota"] == NOTA else None
        bien = isinstance(noches, dict) and all(_noche_bien(n, una) for n, una in noches.items())
    except (ArithmeticError, ValueError):
        bien = False
    if not bien:
        raise NoSeEntiende(f"las cuentas no tienen la forma {ESQUEMA}")
    return noches


def abre(texto: str) -> dict[str, dict]:
    """{noche: {"hasta", "lugares"}} de un archivo guardado."""
    try:
        doc = json.loads(texto)
    except ValueError:
        raise NoSeEntiende("las cuentas guardadas están cortadas o dañadas") from None
    return _exige(doc)


def texto(noches: Mapping[str, dict]) -> str:
    """Una noche por línea: así cada una cambia solo la suya."""
    _exige({"schema": ESQUEMA, "nota": NOTA, "noches": dict(noches)})
    filas = ",\n".join(f"{json.dumps(n)}:{json.dumps(una, separators=(',', ':'))}" for n, una in sorted(noches.items()))
    return f'{{"schema":{json.dumps(ESQUEMA)},"nota":{json.dumps(NOTA, ensure_ascii=False)},"noches":{{\n{filas}\n}}}}\n'


def _lejos(noche: str, una: Mapping) -> tuple[timedelta, str]:
    """Cuánto le falta o le sobra para la medianoche en que termina su noche. El empate lo decide la hora, no el orden de llegada."""
    return abs(datetime.fromisoformat(una["hasta"]) - datetime.fromisoformat(noche) - timedelta(days=1)), una["hasta"]


def _cambio_raro(noches: Mapping[str, dict], noche: str, una: Mapping) -> bool:
    """¿El total del país salta frente a todas las noches guardadas en CONFIA días? Sin ninguna tan cerca no hay con qué comparar."""
    dia, ahora = date.fromisoformat(noche), sum(una["lugares"][TOTAL])
    cerca = [sum(c["lugares"][TOTAL]) for n, c in noches.items() if abs((date.fromisoformat(n) - dia).days) <= CONFIA]
    return bool(cerca) and all(abs(ahora - antes) > antes * SALTO for antes in cerca)


def junta(guardadas: Mapping[str, dict], nuevas: Iterable[tuple[str, dict]]) -> tuple[dict[str, dict], list[tuple[str, str]]]:
    """Lo guardado con las copias nuevas, y las (noche, hasta) que no entraron por un salto del total."""
    noches, dudosas = dict(guardadas), []
    for noche, una in sorted(nuevas, key=lambda par: par[1]["hasta"]):
        if _cambio_raro(noches, noche, una):
            dudosas.append((noche, una["hasta"]))
        elif noche not in noches or _lejos(noche, una) < _lejos(noche, noches[noche]):
            noches[noche] = una
    return {n: noches[n] for n in sorted(noches)[-GUARDA:]}, dudosas


def rehace(noches: Mapping[str, dict], dia: date, lejos: int = 3) -> dict | None:
    """Cuántos grifos no registraron ``dia``, entre qué números, por provincia: [mínimo, máximo, grifos en los últimos 30 días].

    Usa la copia de esa noche o, si falta, la de hasta ``lejos`` noches después. Quien registró más tarde borró su fecha: no se sabe, y
    por eso son dos números. Si ``completo`` es falso, el archivo terminó antes de la medianoche y el mínimo puede estar de más.
    """
    for k in range(lejos + 1):
        noche = (dia + timedelta(days=k)).isoformat()
        if noche in noches:
            break
    else:
        return None
    una = noches[noche]
    lugares = {u: [sum(c[k + 2:10]), sum(c[k + 2:10]) + sum(c[:k + 1]), sum(c[:10])] for u, c in una["lugares"].items()}
    return {"estimado": True, "dia": dia.isoformat(), "copia": noche, "hasta": una["hasta"],
            "completo": datetime.fromisoformat(una["hasta"]) >= datetime.fromisoformat(dia.isoformat()) + timedelta(days=1) - CASI, "lugares": lugares}
