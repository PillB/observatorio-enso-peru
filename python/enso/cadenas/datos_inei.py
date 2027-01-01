"""Cómo va el campo, la pesca y la comida, de quien lo calcula: los dos informes mensuales del INEI, «Producción nacional» (el 15) y «Informe de precios» (el día 1).

El Banco Central copia lo del primero ocho días después (``datos_ultimos``, su respaldo). Los dos llegan en la misma forma.

* **El nombre del PDF no dice nada:** el de precios de noviembre se llama «boletin-de-precios.pdf». Se toma el más nuevo de la lista de la página, y el mes, de lo que dice adentro.
* **Al leer el PDF se parten las palabras** («AL IMENTOS Y BEBIDAS», febrero de 2026). Los renglones se comparan sin ningún espacio: cada cifra lleva dos decimales y pegadas se separan igual.
* **Precios: la tabla de Lima.** El informe trae la misma para todo el país: en octubre de 2026, 5,54 y no 6,00. Y se lee la última columna, la de doce meses: en diciembre la tabla trae una menos.
* **Sin comer fuera:** «Alimentos y bebidas no alcohólicas» es lo que se compra para la casa. La serie de alimentos del BCRP junta las dos cosas.
"""

from __future__ import annotations

import io
import re
from datetime import date
from typing import Iterable, Iterator, NamedTuple

from ..feeds import MONTHS_ES
from .datos_ultimos import CAJAS, MUCHO, TODO, UNIDAD, mas, vence
from .refresco import FuenteCambio

SITIO = "https://www.inei.gob.pe"


class Informe(NamedTuple):
    pagina: str
    nombre: str
    #: Cuántos meses pasan entre el mes medido y el de la salida.
    tarda: int


class Salida(NamedTuple):
    """Un informe que ya salió."""

    url: str
    dia: date
    mes: date


PRODUCCION = Informe(f"{SITIO}/biblioteca-virtual/boletines/produccion-nacional/1/", "Producción Nacional", 2)
PRECIOS = Informe(f"{SITIO}/biblioteca-virtual/boletines/informe-de-precios/1/", "Informe de Precios", 1)

_FILA = re.compile(r'<tr[^>]*\brel="(/media/[^"]+\.pdf)"[^>]*>(.*?)</tr>', re.S | re.I)
_DIA = re.compile(r"\b(\d\d)/(\d\d)/(\d{4})\b")
_MES = rf"(?P<mes>{'|'.join(MONTHS_ES)})(?P<ano>20\d\d)"


def mas_nuevo(pagina: str, de: Informe) -> Salida:
    """El último de la lista. El INEI la ordena al revés, pero se busca por la fecha."""
    salidas = [(date(int(d[3]), int(d[2]), int(d[1])), url) for url, celdas in _FILA.findall(pagina) if de.nombre in celdas and (d := _DIA.search(celdas))]
    if not salidas:
        raise FuenteCambio(f"la página del INEI ya no trae la lista de «{de.nombre}»: {de.pagina}")
    dia, url = max(salidas)
    return Salida(SITIO + url, dia, mas(dia, -de.tarda))


def paginas(pdf: bytes) -> Iterator[str]:
    """Una por una: lo que se busca está en las primeras veintitantas, y son más de sesenta."""
    from pypdf import PdfReader
    from pypdf.errors import PyPdfError

    try:
        for p in PdfReader(io.BytesIO(pdf)).pages:
            yield p.extract_text() or ""
    except PyPdfError as e:
        raise FuenteCambio(f"el informe del INEI no se deja leer: {type(e).__name__}: {e}") from e


# --- Las tablas ---------------------------------------------------------------------------------------------------------------

def _pega(texto: str) -> str:
    return re.sub(r"\s+", "", texto)


class Tabla(NamedTuple):
    titulo: str
    #: Cómo empieza o termina el renglón que dice de qué es cada columna. Si cambian de orden, se detiene: la cifra de al lado también parecería buena.
    columna: str
    #: Cuántos decimales lleva el peso, que va antes de las cifras. Pegados, «24,95 11,55» se leería «24,951 1,55».
    peso: int
    #: Cuál de las cifras que siguen.
    cual: int


SECTORES = Tabla("Evolución del Índice Mensual de la Producción Nacional:", r"(?:\w*ración(?:1/)?)?{mes}(?:Enero-{mes}.*|\w{{3}}\d.*)", 2, 0)
FABRIL = Tabla("Subsector Fabril Primario:", SECTORES.columna, 2, 0)
LIMA = Tabla("Variación Porcentual del Índice de Precios al Consumidor de Lima Metropolitana", r"{mes}\d{{4}}.*(?:Ene\.-Dic\.{ano}|{sigue}\.{antes}-{este}\.{ano})", 3, -1)


def _columna(t: Tabla, mes: date) -> re.Pattern[str]:
    nombres = {n: k for k, n in MONTHS_ES.items() if k != "septiembre"}
    corto = {n: k[:3].title() for n, k in nombres.items()}
    return re.compile(t.columna.format(mes=nombres[mes.month].title(), este=corto[mes.month], sigue=corto[mes.month % 12 + 1], ano=f"{mes:%y}", antes=f"{mes.year - 1}"[2:]))


def _renglones(hojas: Iterable[str], t: Tabla, mes: date) -> list[str]:
    """Los renglones, sin espacios, de la primera página con ese título. Tiene que ser del mes que se espera y traer las columnas en su sitio."""
    titulo = re.compile(re.escape(_pega(t.titulo)) + r"(?:\(Base:\w+=100\))?" + _MES, re.I)
    for hoja in hojas:
        if m := titulo.search(_pega(hoja)):
            renglones = [_pega(x) for x in hoja.splitlines()]
            if (dice := f"{m['ano']}-{MONTHS_ES[m['mes'].lower()]:02d}") != f"{mes:%Y-%m}":
                raise FuenteCambio(f"el informe del INEI es de {dice} y se esperaba {mes:%Y-%m}")
            if not any(_columna(t, mes).fullmatch(x) for x in renglones):
                raise FuenteCambio(f"la tabla «{t.titulo}» del INEI ya no trae las columnas de siempre")
            return renglones
    raise FuenteCambio(f"el informe del INEI ya no trae la tabla «{t.titulo}»")


def _cifra(renglones: list[str], t: Tabla, nombre: str) -> float:
    """El renglón puede salir dos veces en la página; tiene que decir lo mismo."""
    renglon = re.compile(re.escape(_pega(nombre)) + rf"\d+[.,]\d{{{t.peso}}}((?:-?\d+[.,]\d\d)+)", re.I)
    halladas = {re.findall(r"-?\d+[.,]\d\d", m[1])[t.cual] for x in renglones if (m := renglon.fullmatch(x))}
    if len(halladas) != 1:
        raise FuenteCambio(f"en «{t.titulo}» del INEI se esperaba una cifra de «{nombre}» y hay {len(halladas)}: {sorted(halladas)}")
    valor = float(halladas.pop().replace(",", "."))
    if not TODO <= valor <= MUCHO:
        raise FuenteCambio(f"el INEI da {valor} en «{nombre}»: no es un cambio en por ciento")
    return valor


def _caja(k: str, que: str, valor: float, de: Informe, salida: Salida, unidad: str = UNIDAD) -> dict:
    return {"caja": k, "valor": round(valor, 1), "unidad": unidad, "mes": f"{salida.mes:%Y-%m}", "que": que, "quien": "INEI", "url": salida.url, "vence": vence(salida.mes, de.tarda).isoformat()}


#: La misma unidad que lleva en la cadena lo que otros esperan (``partes/arrastre.json``): van una al lado de la otra.
SIN_COMER_FUERA = "% en 12 meses, sin comer fuera"
#: Cómo llama el INEI a lo de cada caja.
FILAS = {"comida": (SECTORES, "Agropecuario"), "pesca": (SECTORES, "Pesca"), "industria": (FABRIL, "Sector Fabril Primario"), "pbi": (SECTORES, "Economía Total")}


def produccion(hojas: Iterable[str], salida: Salida) -> dict:
    """Las cuatro cajas de ``datos_ultimos``. La industria, con la cuenta del INEI, que no es la del BCRP."""
    hojas = iter(hojas)
    de = {t: _renglones(hojas, t, salida.mes) for t in (SECTORES, FABRIL)}
    return {"ultimos": [_caja(k, CAJAS[k].que, _cifra(de[t], t, nombre), PRODUCCION, salida) for k, (t, nombre) in FILAS.items()]}


def precios(hojas: Iterable[str], salida: Salida) -> dict:
    valor = _cifra(_renglones(hojas, LIMA, salida.mes), LIMA, "01. ALIMENTOS Y BEBIDAS NO ALCOHÓLICAS")
    return {"ultimos": [_caja("precios", "Comida comprada para la casa, en Lima", valor, PRECIOS, salida, SIN_COMER_FUERA)]}
