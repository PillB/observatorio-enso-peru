"""Precios y toneladas de los 26 alimentos en un solo sitio: el tablero público de abastecimiento y precios del SIEA (MIDAGRI).

Es un Power BI abierto, sin usuario, como el de camas (``ext_camas``). Aquí están las consultas y cómo se lee cada respuesta; el lector
que las manda y publica falta. Qué trae, su ritmo y sus trampas: ``docs/tablero/alimentos-diario.md``.

* **Ciudades:** lunes, miércoles y viernes; al por mayor y al consumidor; también las carnes; el pescado, solo
  en Lima y Callao. Cada ciudad se atrasa por su cuenta.
* **Lima al por mayor:** todos los días hábiles, con las toneladas. Dice lo mismo que los boletines en PDF.
* **Solo se pide lo de ``CAMPOS``.** Del informe solo se toma el número del modelo.
* **Una respuesta cortada no vale.** Llega a 30 000 filas: se pide de a dos semanas y ``filas`` falla si quedó incompleta.
"""

from __future__ import annotations

from collections import defaultdict
from datetime import date, timedelta
from statistics import fmean
from typing import Iterator, NamedTuple, Optional

from .alimentos_diario import CREIBLE, MAYORISTA, MINORISTA, Dato
from .ext_base import FuenteCaida
from .ext_camas import _de_ms, filas

RECURSO = "79fb6c60-0816-4384-9d3d-21f97acc0ed7"
#: La dirección que da hoy su página pública. Si cambia, se lee ahí: ``https://app.powerbi.com/view?r=…``.
API = "https://wabi-paas-1-scus-api.analysis.windows.net/public/reports/"
MODELO = 2229477
CIUDADES, PRECIOS_LIMA, INGRESO_LIMA = "PRECIOS_MAYO_MINO1", "PRECIOS", "ABASTECIMIENTO"
#: tabla → (campo de la fecha, los demás en orden, el número, cómo se resume: 0 suma, 1 promedia). Todo lo que se pide, y nada más.
CAMPOS = {CIUDADES: ("FECHA", ("COD_REGION", "COD_TIPOMCDO", "TXT_DSCGENERO", "TXT_DSCVARIEDAD"), "PRECIO_KG", 1),
          PRECIOS_LIMA: ("Fecha", ("COD_MERCADO_MAYO", "TXT_DSCGENERO", "TXT_DSCVARIEDAD"), "PRECIO_KG", 1),
          INGRESO_LIMA: ("Fecha", ("TXT_NOMBRE", "TXT_DSCGENERO"), "TONELADAS", 0)}
SUMA, PROMEDIA, FILAS, SEMANAS = 0, 1, 30_000, timedelta(days=14)
NIVEL = {1: MAYORISTA, 2: MINORISTA}


class Pide(NamedTuple):
    """Un alimento de la página: su grupo en el SIEA y, si el grupo mezcla cosas distintas, con qué empieza la variedad."""

    grupo: str
    variedad: str = ""
    unidad: str = "kg"


_CARNE, _PESCADO = "Carne Fresca", "Pescado Fresco/Congelado"
ALIMENTOS = {"Papa": Pide("Papa"), "Zanahoria": Pide("Zanahoria"), "Cebolla": Pide("Cebolla", "Cebolla Cabeza"), "Zapallo": Pide("Zapallo", "Zapallo Macre"),
             "Camote": Pide("Camote"), "Ajo": Pide("Ajo"), "Tomate": Pide("Tomate"), "Limón": Pide("Limon"), "Yuca": Pide("Yuca"),
             "Choclo": Pide("Choclo"), "Arveja verde": Pide("Arveja Grano Verde"), "Plátano": Pide("Platano"), "Arroz": Pide("Arroz"),
             "Azúcar": Pide("Azucar Comercial"), "Fideos": Pide("Fideos"), "Aceite": Pide("Aceite", unidad="litro"),
             "Leche": Pide("Leche", "Leche Reconstituida", "lata"), "Huevos": Pide("Huevos"), "Frijol seco": Pide("Frijol Grano Seco"),
             "Lenteja": Pide("Lenteja Grano Seco"), "Pollo": Pide(_CARNE, "Carne De Pollo"), "Carne de res": Pide(_CARNE, "Carne Fresca De Vacuno"),
             "Carne de cerdo": Pide(_CARNE, "Carne De Porcino"), "Carne de oveja": Pide(_CARNE, "Carne De Oveja"),
             "Bonito": Pide(_PESCADO, "Pescado Bonito"), "Jurel": Pide(_PESCADO, "Pescado Jurel")}


# --- Lo que se pide --------------------------------------------------------------------------------------------------------

def _campo(campo: str) -> dict:
    return {"Column": {"Expression": {"SourceRef": {"Source": "t"}}, "Property": campo}}


def _compara(campo: str, clase: int, dia: date) -> dict:
    return {"Condition": {"Comparison": {"ComparisonKind": clase, "Left": _campo(campo), "Right": {"Literal": {"Value": f"datetime'{dia}T00:00:00'"}}}}}


def consulta(tabla: str, desde: date, hasta: date, modelo: int = MODELO, de: dict = CAMPOS) -> dict:
    """El cuerpo de ``POST {API}querydata?synchronous=true``, con ``X-PowerBI-ResourceKey: RECURSO``. ``hasta`` no entra. ``de``: los campos, como en
    ``CAMPOS``; «cadenas» pide además la procedencia y el envase."""
    fecha, campos, numero, resumen = de[tabla]
    return _cuerpo(tabla, (fecha, *campos), numero, resumen, desde, hasta, modelo)


def consulta_origen(desde: date, hasta: date) -> dict:
    """Las toneladas que cada departamento mandó a Lima, por grupo, sumadas en esos días. ``hasta`` no entra. Sin el día: un mes con él pasa de 30 000 filas."""
    return _cuerpo(INGRESO_LIMA, ("DEPARTAMENTO", "TXT_DSCGENERO"), "TONELADAS", SUMA, desde, hasta, MODELO)


def _cuerpo(tabla: str, campos: tuple[str, ...], numero: str, resumen: int, desde: date, hasta: date, modelo: int) -> dict:
    fecha = CAMPOS[tabla][0]
    pide = [*(_campo(c) for c in campos), {"Aggregation": {"Expression": _campo(numero), "Function": resumen}}]
    q = {"Version": 2, "From": [{"Name": "t", "Entity": tabla, "Type": 0}], "Select": [{**p, "Name": f"s{n}"} for n, p in enumerate(pide)],
         "Where": [_compara(fecha, 2, desde), _compara(fecha, 3, hasta)]}
    forma = {"Primary": {"Groupings": [{"Projections": list(range(len(pide)))}]},
             "DataReduction": {"DataVolume": 6, "Primary": {"Window": {"Count": FILAS}}}, "Version": 1}
    orden = {"SemanticQueryDataShapeCommand": {"Query": q, "Binding": forma}}
    return {"version": "1.0.0", "queries": [{"Query": {"Commands": [orden]}}], "cancelQueries": [], "modelId": modelo}


def tramos(desde: date, hasta: date) -> Iterator[tuple[date, date]]:
    """De a dos semanas: un mes entero de ciudades pasa de 30 000 filas y llega cortado."""
    while desde < hasta:
        yield desde, min(desde + SEMANAS, hasta)
        desde += SEMANAS


# --- Lo que responde -------------------------------------------------------------------------------------------------------

def _filas(respuesta: dict) -> list[list]:
    """Las filas de lo que responde ``querydata``, con la fecha ya leída."""
    return [[_de_ms(f[0]).date(), *f[1:]] for f in _crudas(respuesta)]


def origenes(respuesta: dict) -> list[list]:
    """[departamento, grupo, toneladas] de lo que responde ``consulta_origen``."""
    return _crudas(respuesta)


def _crudas(respuesta: dict) -> list[list]:
    try:
        dsr = respuesta["results"][0]["result"]["data"]["dsr"]
    except (KeyError, IndexError, TypeError) as exc:
        raise FuenteCaida("el tablero del SIEA cambió de forma", repr(exc)[:200]) from exc
    salen = list(filas(dsr))
    if not salen:
        raise FuenteCaida("el tablero del SIEA no trajo ninguna fila")
    return salen


def _es(p: Pide, grupo: str, variedad: str) -> bool:
    return grupo == p.grupo and str(variedad).startswith(p.variedad)


def _precio(que: str, v) -> Optional[float]:
    if v is None:
        return None
    if not CREIBLE[0] < float(v) < CREIBLE[1]:
        raise FuenteCaida("un precio salió fuera de lo posible", f"{que}: S/ {v}")
    return float(v)


def ciudades(respuesta: dict) -> list[Dato]:
    """Un dato por alimento, ciudad, nivel y día: el promedio simple de sus variedades. ``mercado`` es el código de la ciudad."""
    vistos: dict[tuple, list[float]] = defaultdict(list)
    for dia, lugar, tipo, grupo, variedad, precio in _filas(respuesta):
        for alimento, p in ALIMENTOS.items():
            if _es(p, grupo, variedad) and (v := _precio(f"{variedad} en {lugar}", precio)) is not None:
                vistos[alimento, NIVEL[int(tipo)], lugar, dia].append(v)
    return [Dato(a, ALIMENTOS[a].variedad or "todas", nivel, lugar, ALIMENTOS[a].unidad, dia, round(fmean(p), 2), None)
            for (a, nivel, lugar, dia), p in sorted(vistos.items())]


def precios_de_lima(respuesta: dict) -> dict[tuple[date, str], float]:
    """(día, variedad) → S/ por kilo al por mayor. Con los nombres de los boletines, para compararlos uno a uno."""
    return {(dia, variedad): p for dia, _, _, variedad, precio in _filas(respuesta) if (p := _precio(variedad, precio)) is not None}


def toneladas_de_lima(respuesta: dict) -> dict[tuple[date, str, str], float]:
    """(día, mercado, grupo) → toneladas."""
    return {(dia, mercado, grupo): float(t) for dia, mercado, grupo, t in _filas(respuesta) if t is not None}


def ultimo_por_ciudad(datos: list[Dato]) -> dict[str, date]:
    """Hasta qué día llega cada ciudad. Va al lado de su cifra: unas llegan a hoy y otras se quedaron en noviembre."""
    ultimo: dict[str, date] = {}
    for d in datos:
        ultimo[d.mercado] = max(d.dia, ultimo.get(d.mercado, d.dia))
    return ultimo
