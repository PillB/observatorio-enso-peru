"""Los informes del PECHP desde el 1 de noviembre, para que el Tablero diga cada caudal y cada lluvia por periodo (``ext_pechp``).

* **Cada medida se junta a su modo.** El caudal de las 07:00 y lo que entró a Poechos van en ``serie``, un valor por día, y la pantalla los
  promedia. El máximo de 24 horas y la lluvia van en ``periodos``: el mayor y la suma. El agua guardada no lleva historia: vale la última.
* **Un día sin dato no se rellena.** En la serie va ``null``. Un máximo con días sin dato en medio es un mínimo, y empieza el primer día con dato.
  La lluvia siempre es un mínimo: el informe deja en blanco igual el día seco y el pluviómetro que nadie leyó.
* **Los informes viejos se piden de a pocos** y se recuerdan. Un periodo al que todavía le faltan informes por leer no sale.
* **El informe que nunca llega** se cuenta como un día sin dato, y su periodo es un mínimo. Se sigue pidiendo al final: si aparece, se corrige solo.
"""

from __future__ import annotations

from datetime import date, timedelta
from typing import Callable, NamedTuple, Optional

from .ext_base import LIMA, Contexto, FuenteCaida
from .ext_serie import TEMPORADA

#: Informes viejos que se piden en una corrida (medio segundo cada uno), y cuántas pueden fallar antes de dejarlo para la siguiente.
POR_CORRIDA, FALLAS = 20, 3
#: Corridas sin poder leer un informe, en dos días distintos por lo menos, para contarlo como un día sin dato.
INTENTOS = 3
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


class Intento(NamedTuple):
    """Cuántas corridas no pudieron leer un informe, y el primer y el último día en que pasó."""
    veces: int
    primero: str
    ultimo: str

    @property
    def perdido(self) -> bool:
        return self.veces >= INTENTOS and self.primero < self.ultimo


class Historia(NamedTuple):
    """``leidos``: día → lo que dijo su informe. ``perdidos``: los días que se dan por no publicados, mientras no aparezcan."""
    leidos: dict[str, Valores]
    perdidos: frozenset[str] = frozenset()


def _guardado(ctx: Contexto, fuente: str, toca: list[str]) -> tuple[dict[str, Valores], dict[str, Intento]]:
    antes = ctx.estado.get(fuente) or {}
    if antes.get("version") != VERSION:
        return {}, {}
    return {d: v for d, v in antes["dias"].items() if d in toca}, {d: Intento(*v) for d, v in antes["fallas"].items() if d in toca}


def _pide(faltan: list[str], lee_dia: Callable[[date], Valores]) -> tuple[dict[str, Valores], dict[str, str]]:
    """Los informes que se pudieron leer, y por qué fallaron los otros."""
    leidos: dict[str, Valores] = {}
    fallas: dict[str, str] = {}
    for d in faltan[:POR_CORRIDA]:
        try:
            leidos[d] = lee_dia(date.fromisoformat(d))
        except FuenteCaida as exc:
            fallas[d] = f"{d}: {exc}"
        if len(fallas) == FALLAS:
            break
    return leidos, fallas


def _otra_falla(antes: Optional[Intento], ahora: str) -> Intento:
    return Intento(antes.veces + 1, antes.primero, ahora) if antes else Intento(1, ahora, ahora)


def _avisos(pendientes: int, perdidos: frozenset[str], fallas: dict[str, str]) -> list[tuple[str, str]]:
    ultima = f"; {list(fallas.values())[-1]}" if fallas else ""
    espera = [("tablero-edicion-pendiente", f"faltan {pendientes} informes del PECHP desde noviembre{ultima}")] if pendientes else []
    return espera + ([("tablero-fila-ilegible", f"PECHP: se cuentan como días sin dato, porque su informe no se pudo leer: {', '.join(sorted(perdidos))}")] if perdidos else [])


def recuerda(ctx: Contexto, fuente: str, hoy: date, de_hoy: Valores, lee_dia: Callable[[date], Valores]) -> tuple[Historia, list[tuple[str, str]]]:
    """La historia y sus avisos. Se piden primero los que menos fallaron, y de esos el más nuevo: unos pocos ilegibles no tapan a los demás."""
    toca, ahora = _dias(TEMPORADA, hoy), ctx.ahora.astimezone(LIMA).date().isoformat()
    leidos, intentos = _guardado(ctx, fuente, toca)
    leidos[hoy.isoformat()] = de_hoy
    faltan = sorted((d for d in reversed(toca) if d not in leidos), key=lambda d: intentos[d].veces if d in intentos else 0)
    nuevos, fallas = _pide(faltan, lee_dia)
    leidos.update(nuevos)
    intentos = {d: i for d, i in {**intentos, **{d: _otra_falla(intentos.get(d), ahora) for d in fallas}}.items() if d not in leidos}
    ctx.estado[fuente] = {"version": VERSION, "dias": leidos, "fallas": {d: list(i) for d, i in intentos.items()}}
    perdidos = frozenset(d for d, i in intentos.items() if i.perdido)
    return Historia(leidos, perdidos), _avisos(len(toca) - len(leidos) - len(perdidos), perdidos, fallas)


def _serie(id_: str, leidos: dict[str, Valores], hoy: date) -> dict:
    return {"desde": TEMPORADA.isoformat(), "dias": 1, "valores": [leidos.get(d, {}).get(id_) for d in _dias(TEMPORADA, hoy)], "incompletos": 0}


def _reservas(id_: str, con: Valores, incompleto: bool, valor: float) -> dict:
    """``minimo`` si falta algún día del periodo, y siempre en la lluvia; ``nota`` si el mayor es una cifra sin confirmar."""
    minimo = incompleto or id_.startswith("lluvia-dia:")
    dudosa = any((id_, d) in SIN_CONFIRMAR and v == valor for d, v in con.items())
    return {**({"minimo": True} if minimo else {}), **({"nota": "sin confirmar"} if dudosa else {})}


def _periodo(id_: str, h: Historia, dias: list[str]) -> Optional[dict]:
    """El periodo de una medida, o ``None`` si le falta un informe por leer o si ningún informe la trae."""
    con = {d: h.leidos[d][id_] for d in dias if id_ in h.leidos.get(d, {})}
    if not con or not set(dias) <= {*h.leidos, *h.perdidos}:
        return None
    familia, perdio = id_.split(":")[0], bool(h.perdidos & set(dias))
    if familia == "caudal-maximo":  # el punto que empezó a medirse después: su periodo empieza ahí
        dias = [d for d in dias if d >= min(con)]
    valor = SE_JUNTA[familia](con.values())
    return {"valor": valor, "desde": dias[0], "hasta": dias[-1], **_reservas(id_, con, perdio or len(con) < len(dias), valor)}


def _periodos(id_: str, h: Historia, hoy: date) -> dict:
    inicios = {"temporada": TEMPORADA, **{p: max(TEMPORADA, hoy - timedelta(days=n - 1)) for p, n in PERIODOS.items()}}
    hechos = {p: _periodo(id_, h, _dias(inicio, hoy)) for p, inicio in inicios.items()}
    return {p: v for p, v in hechos.items() if v}


def _historia(id_: str, h: Historia, hoy: date) -> dict:
    familia = id_.split(":")[0]
    if familia in DIARIAS:
        return {"serie": _serie(id_, h.leidos, hoy)}
    periodos = _periodos(id_, h, hoy) if familia in SE_JUNTA else {}
    return {"periodos": periodos} if periodos else {}


def con_historia(filas: list[dict], h: Historia, hoy: date) -> list[dict]:
    """Las mismas filas, cada una con su serie o sus periodos."""
    return [{**i, **_historia(i["id"], h, hoy)} for i in filas]
