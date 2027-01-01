"""La lectura de todos los días: las últimas cinco semanas del SIEA, con las mismas cifras que daría leer los ocho años.

Lo que pide toda la historia (qué mercados son los habituales, cuánto pesa cada variedad, con qué se compara su precio) está en ``Fijo``, que la corrida
completa deja en ``siea-fijo.json``. Aquí se guarda y se lee, y se revisa que la fuente siga usando los mismos nombres.

* **Un nombre nuevo no entra callado.** Si una variedad, un mercado o una provincia aparece cuando otro del mismo alimento se calla, lo más probable es que le
  cambiaron el nombre, y las cuentas quedarían sin él. Se detiene y dice los dos. Si solo aparece, sin que nada falte, se avisa y se sigue.
* **Un día que falta no es un cero, y uno repetido no es un día.** Eso lo ven las cuentas (``datos_siea``). Aquí, el cuadro que se quedó callado.
"""

from __future__ import annotations

from collections import defaultdict
from datetime import date, timedelta
from itertools import chain
from typing import Iterable, Iterator, NamedTuple

from ..tablero.alimentos_siea import ALIMENTOS
from ..tablero.ext_base import FuenteCaida
from .datos_base import ficha
from .datos_canasta import ESCALA, Canasta, Tramo
from .datos_siea import Carga, Fijo, Habito, Ingreso, Leido, Precio, alimento
from .refresco import FuenteCambio

#: Los días de antes que hacen falta para saber si el primero repite al anterior.
MARGEN = timedelta(days=5)
#: Más días seguidos sin nada que los que tuvo nunca: de 2019 a 2026 a Lima no le faltó uno solo, y a las ciudades, tres. Con margen para los feriados de fin de año.
SIN_NADA = timedelta(days=7)
#: Un nombre se calló si venía en esta parte de los días de las semanas anteriores y falta en todos los de estos días o más desde que apareció el nuevo.
#: Con esta regla, entre 2020 y 2026 habría saltado en los cambios de octubre de 2023 a enero de 2024 y en 9 días más.
SEGUIDO, ESPERA = 0.8, 3
#: Los días con precios en que puede faltar el de un alimento que entra a diario: de 2019 a 2026 fueron cuatro como mucho, salvo los nueve de mayo de 2020.
SIN_PRECIO = 5


# --- Lo fijo, en un archivo --------------------------------------------------------------------------------------------------

def _de_canasta(c: Canasta) -> dict:
    """Solo la de ``ESCALA``: es la que usa todo día de ese año en adelante."""
    return {"normal": c.tramos[ESCALA].normal, "pesos": c.tramos[ESCALA].pesos, "nivel": c.nivel[ESCALA], "relevos": c.relevos} if ESCALA in c.tramos else {}


def _a_canasta(x: dict) -> Canasta:
    return Canasta({ESCALA: Tramo(x["normal"], x["pesos"])}, {ESCALA: x["nivel"]}, x["relevos"]) if x else Canasta({}, {})


def a_json(fijo: Fijo, vistos: Nombres, hasta: date) -> dict:
    habitos = {que: {"mercados": sorted(h.mercados.get(ESCALA, ())), "principal": h.principal.get(ESCALA), "flojos": sorted(h.flojos), "origenes": h.origenes,
                     "variedades": h.variedades, "diario": h.diario} for que, h in fijo.habitos.items()}
    return {"hasta": hasta.isoformat(), "habitos": habitos, "mercado": fijo.mercado,
            "nombres": {"|".join(g): sorted(de) for g, de in vistos.items()},
            "lima": {que: _de_canasta(c) for que, c in fijo.lima.items()}, "variasLima": sorted(fijo.varias_lima),
            "ciudades": {"|".join(clave): _de_canasta(c) for clave, c in fijo.ciudades.items()}, "variasCiudades": sorted("|".join(x) for x in fijo.varias_ciudades)}


def _habito(x: dict) -> Habito:
    return Habito({ESCALA: set(x["mercados"])}, {ESCALA: x["principal"]} if x["principal"] else {}, set(x["flojos"]), x["origenes"], x["variedades"], x["diario"])


def de_json(x: dict) -> Fijo:
    par = lambda clave: tuple(clave.split("|"))
    return Fijo({que: _habito(h) for que, h in x["habitos"].items()}, x["mercado"], {que: _a_canasta(c) for que, c in x["lima"].items()}, set(x["variasLima"]),
                {par(c): _a_canasta(v) for c, v in x["ciudades"].items()}, {par(c) for c in x["variasCiudades"]})


# --- Los nombres que usa la fuente -------------------------------------------------------------------------------------------

class Grupo(NamedTuple):
    """Donde un nombre puede tomar el lugar de otro: las variedades de un alimento en un mercado, los mercados de Lima, las provincias de un departamento."""
    cuadro: str
    donde: str
    que: str


Nombres = dict[Grupo, dict[str, set[date]]]
VARIEDADES, PRECIOS, CIUDAD, MERCADOS, PROVINCIAS = "toneladas de Lima", "precios de Lima", "precios de ciudades", "mercados de Lima", "provincias de origen"
EN_LIMA = "150000/"  # los puestos de Lima, en el cuadro de ciudades
DE_LA_PAGINA, PAGINA = {p.grupo for p in ALIMENTOS.values()}, {ficha(x) for x in ALIMENTOS}


def _de_cargas(cargas: Iterable[Carga]) -> Iterator[tuple[Grupo, str, date]]:
    for c in cargas:
        yield Grupo(MERCADOS, "", ""), c.mercado, c.dia
        yield Grupo(PROVINCIAS, str(c.departamento), ""), str(c.provincia), c.dia
        if c.grupo in DE_LA_PAGINA:
            yield Grupo(VARIEDADES, "", alimento(c.grupo, c.variedad)), c.variedad, c.dia


def _de_precios(precios: Iterable[Precio], cuadro: str) -> Iterator[tuple[Grupo, str, date]]:
    for p in precios:
        if p.grupo in DE_LA_PAGINA:
            yield Grupo(cuadro, p.mercado if cuadro == CIUDAD else "", alimento(p.grupo, p.variedad)), p.variedad, p.dia


def nombres(leido: Leido) -> Nombres:
    """Qué días apareció cada nombre. De las variedades, solo las de los alimentos de la página."""
    salen: Nombres = defaultdict(lambda: defaultdict(set))
    for g, nombre, dia in chain(_de_cargas(leido.abasto), _de_precios(leido.lima, PRECIOS), _de_precios(leido.ciudades, CIUDAD)):
        salen[g][nombre].add(dia)
    return salen


class Relevo(NamedTuple):
    grupo: Grupo
    nuevo: str
    callado: str  # vacío: nada dejó de informarse


def _callados(de: dict[str, set[date]], nuevo: str) -> Iterator[str]:
    """Los nombres que venían casi siempre y faltan desde que apareció el nuevo. Con menos de ``ESPERA`` días no se sabe si es otro nombre o un día flojo."""
    dias, desde = sorted(set().union(*de.values())), min(de[nuevo])
    antes, despues = [d for d in dias if d < desde], [d for d in dias if d >= desde]
    if len(despues) >= ESPERA <= len(antes):
        yield from (n for n, suyos in de.items() if len(suyos & set(antes)) >= SEGUIDO * len(antes) and not suyos & set(despues))


def relevos(vistos: Nombres, conocidos: dict[Grupo, set[str]]) -> Iterator[Relevo]:
    """Cada nombre que la historia no tenía, con el que se calló cuando apareció."""
    for g, de in vistos.items():
        for nuevo in sorted(de.keys() - conocidos.get(g, set())):
            yield from (Relevo(g, nuevo, n) for n in [*_callados(de, nuevo)] or [""])


def _dice(r: Relevo) -> str:
    lugar = " ".join(x for x in (r.grupo.cuadro, r.grupo.donde, r.grupo.que) if x)
    return f"{lugar}: apareció «{r.nuevo}»" + (f" y dejó de venir «{r.callado}»" if r.callado else ", que la historia no tiene")


# --- El día -------------------------------------------------------------------------------------------------------------------

def _callada(leido: Leido, desde: date, hoy: date) -> None:
    """Un cuadro que no trae nada en ``SIN_NADA`` días seguidos no tuvo una mala semana: algo se rompió."""
    for cuadro, filas in zip(("lo que entra a Lima", "los precios de Lima", "los precios de las ciudades"), leido):
        dias = sorted({desde, hoy, *(x.dia for x in filas)})
        for antes, luego in zip(dias, dias[1:]):
            if luego - antes > SIN_NADA:
                raise FuenteCaida(f"el SIEA no trae {cuadro} entre el {antes} y el {luego}")


def _sin_precio(vistos: Nombres, que: str, hoy: date) -> bool:
    """Si no tuvo precio en ninguno de los últimos ``SIN_PRECIO`` días con precios. El de hoy está a medio informar y no cuenta."""
    dias = {g.que: set().union(*de.values()) for g, de in vistos.items() if g.cuadro == PRECIOS}
    return not dias.get(que, set()) & set(sorted(d for d in set().union(*dias.values()) if d < hoy)[-SIN_PRECIO:])


def _ausentes(leido: Leido, vistos: Nombres, fijo: Fijo, hoy: date) -> Iterator[tuple[bool, str]]:
    """(si detiene la lectura, qué falta): los alimentos que entran a diario y dejaron de venir. Si la fuente le cambia el nombre a uno entero, no queda ningún
    nombre suyo que comparar: sin esto, la papa saldría en cero. De 2019 a 2026 a ninguno le faltaron ``ESPERA`` días seguidos."""
    suma = Ingreso(leido.abasto, hoy, fijo.habitos)
    for que in (q for q, h in fijo.habitos.items() if h.diario and q in PAGINA):
        if n := suma.callado(que):
            yield n >= ESPERA, f"no trae {que} en lo que entra a Lima en los últimos {n} días" + ("" if n >= ESPERA else ": será un cero cuando vuelva")
        if que in fijo.lima and _sin_precio(vistos, que, hoy):
            yield True, f"no trae precios de {que} en Lima en los últimos {SIN_PRECIO} días"


def _cambiados(hay: list[Relevo]) -> Iterator[tuple[bool, str]]:
    for r in hay:
        yield bool(r.callado) and (r.grupo.cuadro != CIUDAD or r.grupo.donde.startswith(EN_LIMA)), _dice(r)


def _adelantados(leido: Leido, hoy: date) -> Iterator[tuple[bool, str]]:
    if dias := {x.dia for x in chain(*leido) if x.dia > hoy}:
        yield False, f"trajo filas del {max(dias)}, que todavía no llega: no entran"


def revisa(leido: Leido, guardado: dict, desde: date, hoy: date) -> tuple[Fijo, list[str]]:
    """Lo fijo para las cuentas de hoy, y lo que hay que avisar. Si a una variedad le cambiaron el nombre en una ciudad, ese alimento no sale de esa ciudad hasta
    que se decida. Si pasa en Lima, de donde salen los pronósticos, no sale nada."""
    _callada(leido, desde, hoy)
    fijo, vistos = de_json(guardado), nombres(leido)
    hay = list(relevos(vistos, {Grupo(*g.split("|")): set(de) for g, de in guardado["nombres"].items()}))
    dicho = [*_cambiados(hay), *_ausentes(leido, vistos, fijo, hoy), *_adelantados(leido, hoy)]
    if graves := [x for detiene, x in dicho if detiene]:
        raise FuenteCambio("el SIEA cambió. " + "; ".join(graves))
    fuera = {(r.grupo.donde, r.grupo.que) for r in hay if r.callado}
    return fijo._replace(ciudades={c: x for c, x in fijo.ciudades.items() if c not in fuera}), [x for _, x in dicho]
