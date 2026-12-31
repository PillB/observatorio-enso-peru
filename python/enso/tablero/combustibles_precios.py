"""Mediana y percentiles del último precio que cada grifo declaró a OSINERGMIN.

Cálculo puro. Quien lee el Excel es ``tools/combustibles_precios.py``. Las reglas, en ``docs/tablero/combustibles.md``.

* **Un precio por grifo y combustible.** Si hay dos horas, queda la más nueva. Gasohol y gasolina a la vez: queda el gasohol.
  En diésel queda el B5 S-50, luego el diésel 2 S-50, luego el B5 UV y al final el diésel 2 UV. Dos precios del mismo producto a la misma
  hora detienen la lectura: no se promedian. Un precio que no es creíble no tapa al otro.
* **Ventana de 30 días** hasta el registro más nuevo del archivo, inclusive. El reloj de la celda no trae zona: se estampa como UTC,
  igual que la lectura anterior. Sumarle cinco horas (Lima) haría que un precio de la mañana quede después de una bajada al mediodía
  y el contrato lo rechazaría (C4). Si el reloj era de Lima, «Atrasado» puede aparecer cinco horas antes: se dice, no se esconde.
* **Mediana par.** El promedio de los dos precios del medio (NIST/SEMATECH Engineering Statistics Handbook, 1.3.5.2), al céntimo
  con redondeo half-up: S/ 10,10 y 10,11 dan 10,11. No es el redondeo del banquero, que dejaría 10,10.
* **Percentiles sin interpolar.** Con n grifos, contando desde 0: lugar ⌊0,1·(n−1)⌋ y ⌊0,9·(n−1)+0,5⌋. Con menos de 11 no se publican.
* **Un solo grifo** publica [null, 1], sin precio. Ese precio sí entra en la mediana del país: ahí no señala a nadie.
"""

from __future__ import annotations

import json
import unicodedata
from collections import Counter, defaultdict
from datetime import datetime, timedelta, timezone
from decimal import Decimal, ROUND_FLOOR, ROUND_HALF_UP
from typing import Callable, NamedTuple

from .ext_base import iso

ESQUEMA = "combustibles-precios/1"
VENTANA_DIAS, MINIMO_INCREIBLES, UMBRAL_OTRO = 30, 10, 20
CENT = Decimal("0.01")
ORDEN = ("regular", "premium", "diesel", "glp", "gnv")
#: Los mismos límites que ``SOLES`` en ``docs/tablero/contrato/validar.py``. Una prueba exige que no se separen.
SOLES = {"regular": (Decimal("10"), Decimal("60")), "premium": (Decimal("10"), Decimal("60")), "diesel": (Decimal("10"), Decimal("60")),
         "glp": (Decimal("3"), Decimal("40")), "gnv": (Decimal("0.8"), Decimal("10"))}
_NOMBRES = {"regular": ("gasohol regular", "gasolina regular"), "premium": ("gasohol premium", "gasolina premium"),
            "diesel": ("diesel b5 s-50 uv", "diesel 2 s-50 uv", "diesel b5 uv", "diesel 2 uv"),
            "glp": ("glp - g",), "gnv": ("gas natural vehicular comprimido",)}
PRODUCTOS = {nombre: producto for producto, nombres in _NOMBRES.items() for nombre in nombres}
#: El Excel no escribe el nombre del INEI. Sin esto, Callao y Fitzcarrald no tendrían provincia.
ALIAS = {"PROV. CONST. DEL CALLAO": "CALLAO", "CARLOS F. FITZCARRALD": "CARLOS FERMIN FITZCARRALD"}
_EPOCH = datetime(1899, 12, 30, tzinfo=timezone.utc)


class LecturaCaida(Exception):
    """El Excel no se puede publicar. El segundo argumento es el detalle: nunca un RUC, una razón social ni una dirección."""

    def __str__(self) -> str:
        detalle = self.args[1] if len(self.args) > 1 else ""
        return f"{self.args[0]}{': ' + detalle if detalle else ''}"


class Fila(NamedTuple):
    departamento: str
    provincia: str
    cuando: datetime
    producto: str
    precio: Decimal
    grifo: str
    ultimo: str


class Informe(NamedTuple):
    """Lo que esta lectura no publicó. ``no_ultimo`` no entra en el 5 %: OSINERGMIN ya lo marcó aparte."""

    no_ultimo: int
    fuera: int
    incredibles: int
    otros: int


def instante(serial: str) -> datetime:
    """El número de Excel, al segundo, con Z. El medio segundo sube: no es el redondeo del banquero."""
    segundos = (Decimal(serial) * Decimal(86400)).quantize(Decimal(1), rounding=ROUND_HALF_UP)
    return _EPOCH + timedelta(seconds=int(segundos))


def clase(nombre: str) -> str:
    """El combustible del contrato, ``salta`` (gasolina 84) u ``otro``."""
    clave = " ".join(nombre.casefold().split())
    if clave == "gasolina 84":
        return "salta"
    return PRODUCTOS.get(clave, "otro")


def mediana(precios: list[Decimal]) -> float:
    """La del medio, o el promedio de los dos del medio si son pares, al céntimo y con el 5 hacia arriba."""
    orden = sorted(precios)
    mitad = len(orden) // 2
    medio = orden[mitad] if len(orden) % 2 else (orden[mitad - 1] + orden[mitad]) / 2
    return float(medio.quantize(CENT, rounding=ROUND_HALF_UP))


def _tomado(orden: list[Decimal], peso: Decimal) -> float:
    extra = Decimal("0.5") if peso > Decimal("0.5") else Decimal(0)
    lugar = int((peso * (len(orden) - 1) + extra).to_integral_value(rounding=ROUND_FLOOR))
    return float(orden[lugar])


def cifras(precios: list[Decimal]) -> list:
    """[null, 1], [mediana, n] hasta 10, o [mediana, n, p10, p90] desde 11. El percentil es un precio de la lista."""
    n = len(precios)
    if n == 0:
        raise LecturaCaida("una provincia quedó sin precios")
    if n == 1:
        return [None, 1]
    medio = mediana(precios)
    if n < 11:
        return [medio, n]
    orden = sorted(precios)
    return [medio, n, _tomado(orden, Decimal("0.1")), _tomado(orden, Decimal("0.9"))]


def creible(f: Fila) -> bool:
    desde, hasta = SOLES[clase(f.producto)]
    return desde <= f.precio <= hasta


def exige_conocidos(filas: list[Fila]) -> None:
    """Menos de 20 filas de un producto que no está en la lista se saltan. 20 o más, la lectura se detiene."""
    otros = Counter(f.producto for f in filas if clase(f.producto) == "otro")
    muchos = [f"{nombre} ({cuantos})" for nombre, cuantos in sorted(otros.items()) if cuantos >= UMBRAL_OTRO]
    if muchos:
        raise LecturaCaida("hay un producto que no está en la lista y tiene 20 filas o más", "; ".join(muchos))


def vigentes(filas: list[Fila]) -> tuple[list[Fila], int]:
    salen, no = [], 0
    for f in filas:
        if f.ultimo == "SI":
            salen.append(f)
        elif f.ultimo == "NO":
            no += 1
        else:
            raise LecturaCaida("ULT_PRECIO_DIF_CERO no es SI ni NO")
    return salen, no


def _rango(f: Fila) -> int:
    """El producto que va primero en ``_NOMBRES`` gana cuando el grifo declara dos grados a la vez."""
    return _NOMBRES[clase(f.producto)].index(" ".join(f.producto.casefold().split()))


def _mejor(ya: Fila, nueva: Fila) -> Fila:
    if nueva.cuando != ya.cuando:
        return nueva if nueva.cuando > ya.cuando else ya
    if nueva.precio == ya.precio:
        return ya
    if _rango(nueva) == _rango(ya):
        raise LecturaCaida("un grifo tiene dos precios distintos a la misma hora", f"{nueva.grifo} {clase(nueva.producto)}")
    return nueva if _rango(nueva) < _rango(ya) else ya


def uno_por_grifo(filas: list[Fila]) -> list[Fila]:
    mejor: dict[tuple[str, str], Fila] = {}
    for f in filas:
        clave = (f.grifo, clase(f.producto))
        ya = mejor.get(clave)
        mejor[clave] = f if ya is None else _mejor(ya, f)
    return list(mejor.values())


def demasiado(malos: int, buenos: int) -> bool:
    """10 o más, y más del 5 % de ese combustible. El 5 % justo no detiene la lectura."""
    return malos >= MINIMO_INCREIBLES and malos * 20 > buenos + malos


def exige_porcentaje(buenos: list[Fila], malos: list[Fila]) -> None:
    bien, mal = Counter(clase(f.producto) for f in buenos), Counter(clase(f.producto) for f in malos)
    peores = [p for p in mal if demasiado(mal[p], bien[p])]
    if peores:
        raise LecturaCaida("demasiados precios que no son creíbles", ", ".join(sorted(peores)))


def _ultimo(filas: list[Fila]) -> datetime:
    if not filas:
        raise LecturaCaida("el Excel no trae registros")
    return max(f.cuando for f in filas)


def separa(filas: list[Fila]) -> tuple[list[Fila], list[Fila]]:
    buenos, malos = [], []
    for f in filas:
        (buenos if creible(f) else malos).append(f)
    return buenos, malos


def listos(filas: list[Fila]) -> tuple[list[Fila], datetime, Informe]:
    """Los precios que entran en la cuenta, el registro más nuevo y lo que se dejó afuera."""
    exige_conocidos(filas)
    si, no = vigentes(filas)
    nuestros = [f for f in si if clase(f.producto) in SOLES]
    ultimo = _ultimo(filas)
    dentro = [f for f in nuestros if f.cuando >= ultimo - timedelta(days=VENTANA_DIAS)]
    buenos, malos = separa(dentro)
    exige_porcentaje(buenos, malos)
    otros = sum(1 for f in si if clase(f.producto) not in SOLES)
    return uno_por_grifo(buenos), ultimo, Informe(no, len(nuestros) - len(dentro), len(malos), otros)


def del_pais(filas: list[Fila]) -> dict[str, list]:
    grupos: dict[str, list[Decimal]] = defaultdict(list)
    for f in filas:
        grupos[clase(f.producto)].append(f.precio)
    faltan = [p for p in ORDEN if p not in grupos]
    if faltan:
        raise LecturaCaida("un combustible no tiene ningún precio en la ventana", ", ".join(faltan))
    return {p: [mediana(grupos[p]), len(grupos[p])] for p in ORDEN}


def por_provincia(filas: list[Fila], busca: Callable[[str, str], str]) -> list[dict]:
    grupos: dict[str, dict[str, list[Decimal]]] = defaultdict(lambda: defaultdict(list))
    for f in filas:
        grupos[busca(f.departamento, f.provincia)][clase(f.producto)].append(f.precio)
    salen = []
    for ubi in sorted(grupos):
        precios = {p: cifras(grupos[ubi][p]) for p in ORDEN if p in grupos[ubi]}
        salen.append({"ubigeo": ubi, "precios": precios})
    return salen


def documento(filas: list[Fila], leido: datetime, busca: Callable[[str, str], str]) -> tuple[dict, Informe]:
    buenos, ultimo, info = listos(filas)
    doc = {"schema": ESQUEMA, "leidoEn": iso(leido), "registrosHasta": iso(ultimo), "ventanaDias": VENTANA_DIAS,
           "pais": del_pais(buenos), "provincias": por_provincia(buenos, busca)}
    return doc, info


def normaliza(texto: str) -> str:
    plano = unicodedata.normalize("NFD", texto)
    return " ".join("".join(ch for ch in plano if unicodedata.category(ch) != "Mn").upper().split())


def indice_ubigeo(texto: str) -> Callable[[str, str], str]:
    """(departamento, provincia) del Excel → código de cuatro dígitos. Un nombre que no está detiene la lectura."""
    data = json.loads(texto)
    deptos = {normaliza(d["name"]): d["ubigeo"] for d in data["departments"]}
    provs = {(p["ubigeo"][:2], normaliza(p["name"])): p["ubigeo"] for p in data["provinces"]}

    def busca(departamento: str, provincia: str) -> str:
        depto = ALIAS.get(normaliza(departamento), normaliza(departamento))
        nombre = ALIAS.get(normaliza(provincia), normaliza(provincia))
        codigo = deptos.get(depto)
        ubi = provs.get((codigo, nombre)) if codigo else None
        if ubi is None:
            raise LecturaCaida("una provincia del Excel no está en el ubigeo del INEI", f"{departamento} / {provincia}")
        return ubi

    return busca

