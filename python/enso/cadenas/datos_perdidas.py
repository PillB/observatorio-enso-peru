"""Hectáreas de cultivo perdidas y afectadas por semana y departamento desde 2003: la base abierta de emergencias del INDECI.

Sale de la Plataforma Nacional de Datos Abiertos (ODC-BY), en dos archivos: 2003-2025 y el primer semestre de 2026. Es el mismo registro que el catálogo de
``datos_emergencias`` (los mismos códigos), con tres diferencias: empieza dieciséis años antes, separa lo perdido de lo afectado, y solo trae las emergencias que el INDECI
evaluó, así que su cero es un cero. Sale dos veces al año: sirve para medir el pasado, no para pronosticar.

* **Perdido y afectado no se suman.** En una de cada siete emergencias traen la misma cifra: ahí lo perdido está contado también en lo afectado.
* **Cada año se registra más:** 3 306 emergencias en 2003 y 16 401 en 2025. Dentro de un año, o entre departamentos de un año, se puede comparar; 2004 con 2024, con cuidado.
* **No dice qué cultivo**, y en la puna incluye pastos.
"""

from __future__ import annotations

import csv
from collections import Counter
from datetime import date, datetime, timedelta
from itertools import product
from typing import Iterable, Iterator, NamedTuple

from .datos_base import Fila, departamentos, lunes
from .datos_emergencias import MAS_QUE_EL_DISTRITO

#: La primera semana entera de la base y la última, y el día en que se modificó el archivo que se leyó: antes, no se sabe qué decía.
DESDE, HASTA, PUBLICADO = date(2003, 1, 6), date(2026, 6, 22), date(2026, 10, 30)
#: Los nombres de los dos archivos: desde 2026 el INDECI usa otros.
_TIPOS = {"lluvia": "LLUVIA INTENSA|LLUVIAS INTENSAS",
          "inundacion": "INUNDACION|INUNDACIÓN POR DESBORDE DE RIO|INUNDACIÓN POR DESBORDE LAGO O LAGUNA|INUNDACIÓN POR DESBORDE DE CANALES|"
                        "INUNDACIÓN POR COLAPSO DE DEFENSA RIBEREÑA|INUNDACIÓN POR SATURACIÓN DEL SUELO PARA DRENAJE (PLUVIAL)",
          "huaico": "HUAYCO|HUAICO|DESLIZAMIENTO|ALUD|ALUVIONES|EROSION|DERRUMBE CERROS|DERRUMBE DE CERRO|DERRUMBE DE ROCAS|REPTACIÓN",
          "frio": "BAJAS TEMPERATURAS|DESCENSO DE TEMPERATURA|FRIAJE|HELADA|GRANIZADAS|NEVADA", "sequia": "SEQUIA|SEQUÍA|DÉFICIT HÍDRICO",
          "viento": "VIENTOS FUERTES", "tormenta": "TORMENTA ELECTRICA|TORMENTAS ELÉCTRICAS", "plaga": "PLAGA|PLAGAS"}
TIPOS = {nombre: tipo for tipo, nombres in _TIPOS.items() for nombre in nombres.split("|")}
#: Lo que no es del clima ni de una plaga. En un incendio, las hectáreas son casi todas de monte.
FUERA = ("INCENDIO", "ACCI. DE TRANSPORTE", "ACTIVIDAD VOLCANICA", "VULCANISMO", "SISMO", "MAREJADA", "OLEAJE", "CONTAMINA", "DERRAME", "COLAPSO DE ESTRUCTURA", "DEFLAGRACIÓN", "EPIDEMIAS", "EXPLOSION",
         "EXPLOSIÓN", "VANDALISMO", "ZOTROS")
#: 124 000 hectáreas de sequía en Tacna (2005), que cosecha unas 4 000 al año. Es la misma cifra que la 71870, de Chivay, que es cinco veces su distrito.
IMPOSIBLES = {9593}
MESES = ("ENERO", "FEBRERO", "MARZO", "ABRIL", "MAYO", "JUNIO", "JULIO", "AGOSTO", "SETIEMBRE", "OCTUBRE", "NOVIEMBRE", "DICIEMBRE")
#: Campo → cómo empieza su columna: entre un archivo y el otro cambian los finales («KM») y los espacios.
MEDIDAS = {"perdidas": "HAS CULTIVO DESTRUIDO", "afectadas": "HAS CULTIVO AFECTADO", "carretera_destruida_km": "CARRETERA DESTRUIDA", "carretera_afectada_km": "CARRETERA AFECTADA",
           "camino_destruido_km": "CAMINO RURAL DESTRUIDO", "camino_afectado_km": "CAMINO RURAL AFECTADO", "puentes_destruidos": "PUENTE DESTRUIDO",
           "puentes_afectados": "PUENTE AFECTADO", "canal_colapsado_km": "CANAL DE REGADIO COLAPSADO", "canal_afectado_km": "CANAL DE REGADIO AFECTADO"}
#: Las diez primeras columnas van por su lugar: los dos archivos las llaman distinto.
_CODIGO, _FECHA, _MES, _UBIGEO, _PELIGRO = 0, 1, 3, 4, 8


class Perdida(NamedTuple):
    codigo: int
    fecha: date
    tipo: str
    lugar: str
    medidas: dict[str, float]  # campos de MEDIDAS


# --- Leer --------------------------------------------------------------------------------------------------------------------

def _tipo(nombre: str) -> str | None:
    nombre = nombre.strip().upper()
    if nombre.startswith(FUERA):
        return None
    if nombre not in TIPOS:
        raise ValueError(f"la base del INDECI trae un peligro que no se sabe dónde poner: «{nombre}». Va en TIPOS o en FUERA")
    return TIPOS[nombre]


def _fecha(texto: str, mes: str) -> date:
    """«25/03/2017» hasta 2024 y «03/25/25» desde 2025. El nombre del mes, que viene aparte, tiene que coincidir."""
    dia = datetime.strptime(texto, "%d/%m/%Y" if len(texto.rpartition("/")[2]) == 4 else "%m/%d/%y").date()
    if MESES[dia.month - 1] != mes.strip().upper().replace("SEPTIEMBRE", "SETIEMBRE"):
        raise ValueError(f"la base del INDECI dice {texto} y mes «{mes}»: cambió el orden de la fecha")
    return dia


def _columnas(cabecera: list[str]) -> dict[str, int]:
    de = {campo: [i for i, c in enumerate(cabecera) if " ".join(c.split()).upper().startswith(nombre)] for campo, nombre in MEDIDAS.items()}
    if mal := [MEDIDAS[c] for c, i in de.items() if len(i) != 1]:
        raise ValueError(f"la base del INDECI ya no trae una columna para: {', '.join(mal)}")
    return {c: i[0] for c, i in de.items()}


def lee(renglones: Iterable[str]) -> Iterator[Perdida]:
    """Las del clima y las plagas. Una emergencia sin nada dañado también sale: sin ella no se sabría que se miró."""
    filas = csv.reader(renglones, delimiter=";")
    de = _columnas(next(filas))
    for f in filas:
        if tipo := _tipo(f[_PELIGRO]):
            yield Perdida(int(f[_CODIGO]), _fecha(f[_FECHA], f[_MES]), tipo, f[_UBIGEO], {c: float(f[i].replace(",", "") or 0) for c, i in de.items()})


# --- Limpiar -----------------------------------------------------------------------------------------------------------------

def _hectareas(p: Perdida) -> tuple[float, float]:
    return p.medidas["perdidas"], p.medidas["afectadas"]


def sin_repetir(perdidas: Iterable[Perdida]) -> Iterator[Perdida]:
    """La misma cifra, en el mismo distrito, con el mismo código o con el mismo día y peligro, es una sola emergencia anotada dos veces. Son 27."""
    vistas = set()
    for p in perdidas:
        suyas = {(p.lugar, p.codigo, *_hectareas(p)), (p.lugar, p.fecha, p.tipo, *_hectareas(p))} if any(_hectareas(p)) else set()
        if not suyas & vistas:
            yield p
        vistas |= suyas


def creible(p: Perdida, area: dict[str, float]) -> bool:
    return p.codigo not in IMPOSIBLES and sum(_hectareas(p)) <= MAS_QUE_EL_DISTRITO * area[p.lugar]


# --- Las series --------------------------------------------------------------------------------------------------------------

def _semanas() -> list[date]:
    return [DESDE + timedelta(weeks=n) for n in range((HASTA - DESDE).days // 7 + 1)]


def series(perdidas: Iterable[Perdida], area: dict[str, float]) -> Iterator[Fila]:
    """``cultivo-perdido.<tipo>`` y ``cultivo-afectado.<tipo>``, en hectáreas. Un cero es que el INDECI no anotó ninguna."""
    suma: Counter = Counter()
    for p in perdidas:
        if creible(p, area):
            for serie, ha in zip(("cultivo-perdido", "cultivo-afectado"), _hectareas(p)):
                suma[serie, p.tipo, p.lugar[:2], lunes(p.fecha)] += ha
    for c in product(("cultivo-perdido", "cultivo-afectado"), _TIPOS, departamentos(), _semanas()):
        yield Fila(f"{c[0]}.{c[1]}", c[2], c[3], round(suma[c], 3), PUBLICADO)
