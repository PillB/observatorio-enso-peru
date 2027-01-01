"""Cómo va el campo, la pesca y la comida, de quien lo calcula: los dos informes mensuales del INEI, «Producción nacional» (el 15) y «Informe de precios» (el día 1).

El Banco Central copia lo del primero ocho días después (``datos_ultimos``, su respaldo). Los dos llegan en la misma forma. La industria que procesa pescado, azúcar y metales sale solo de
allá: el INEI no publica sus doce meses.

* **El nombre del PDF no dice nada:** el de precios de noviembre se llama «boletin-de-precios.pdf». Se toma el más nuevo de la lista de la página, y el mes, de lo que dice adentro.
* **Al leer el PDF se parten las palabras** («AL IMENTOS Y BEBIDAS», febrero de 2026). Los renglones se comparan sin ningún espacio: cada cifra lleva dos decimales y pegadas se separan igual.
* **Producción: la última columna, doce meses contra los doce anteriores, y la primera, el mes solo.** En medio va lo que va del año, que en enero no sale. En diciembre el año son los
  doce meses. Las fechas de la columna se comprueban.
* **Precios: la tabla de Lima.** El informe trae la misma para todo el país: en octubre de 2026, 5,54 y no 6,00. Y se lee la última columna, la de doce meses: en diciembre la tabla trae una menos.
* **Sin comer fuera:** «Alimentos y bebidas no alcohólicas» es lo que se compra para la casa. La serie de alimentos del BCRP junta las dos cosas.
"""

from __future__ import annotations

import io
import logging
import re
from datetime import date
from typing import Iterable, Iterator, NamedTuple

from ..feeds import MONTHS_ES
from .datos_ultimos import NOMBRES, caja, cuanto, mas, vence
from .refresco import FuenteCambio

SITIO = "https://www.inei.gob.pe"
#: El mes que más subió desde 1995 fue uno de pesca después de otro casi sin ella. Bajar, no se baja de todo.
TODO, MUCHO = -100, 2000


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


def salidas(pagina: str, de: Informe) -> dict[date, Salida]:
    """Las de la lista, por el mes que miden y la última al final. El INEI la ordena al revés, pero se mira la fecha."""
    hay = [(date(int(d[3]), int(d[2]), int(d[1])), url) for url, celdas in _FILA.findall(pagina) if de.nombre in celdas and (d := _DIA.search(celdas))]
    if not hay:
        raise FuenteCambio(f"la página del INEI ya no trae la lista de «{de.nombre}»: {de.pagina}")
    return {mes: Salida(SITIO + url, dia, mes) for dia, url in sorted(hay) for mes in [mas(dia, -de.tarda)]}


def mas_nuevo(pagina: str, de: Informe) -> Salida:
    hay = salidas(pagina, de)
    return hay[max(hay)]


def paginas(pdf: bytes) -> Iterator[str]:
    """Una por una: lo que se busca está en las primeras veintitantas, y son más de sesenta."""
    from pypdf import PdfReader
    from pypdf.errors import PyPdfError

    logging.getLogger("pypdf").setLevel(logging.ERROR)  # Los del INEI traen nombres repetidos, y por cada uno escribe un renglón.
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


SECTORES = Tabla("Evolución del Índice Mensual de la Producción Nacional:", r"(?:\w*ración(?:1/)?)?{mes}(?:Enero-{mes}{doce}|{sigue}(?:20)?{antes}-{este}(?:20)?{ano}/)", 2)
LIMA = Tabla("Variación Porcentual del Índice de Precios al Consumidor de Lima Metropolitana", r"{mes}\d{{4}}.*(?:Ene\.-Dic\.{ano}|{sigue}\.{antes}-{este}\.{ano})", 3)


def _columna(t: Tabla, mes: date) -> re.Pattern[str]:
    corto = {n: k[:3].title() for n, k in NOMBRES.items()}
    este, sigue, (dos, antes, ano) = corto[mes.month], corto[mes.month % 12 + 1], (f"{mes.year - i}"[2:] for i in (2, 1, 0))
    return re.compile(t.columna.format(mes=NOMBRES[mes.month].title(), este=este, sigue=sigue, antes=antes, ano=ano, doce="" if mes.month == 12 else f"{sigue}{dos}-{este}{antes}"))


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


def _cifras(renglones: list[str], t: Tabla, nombre: str) -> list[float]:
    """El renglón puede salir dos veces en la página; tiene que decir lo mismo."""
    renglon = re.compile(re.escape(_pega(nombre)) + rf"\d+[.,]\d{{{t.peso}}}((?:-?\d+[.,]\d\d)+)", re.I)
    halladas = {m[1] for x in renglones if (m := renglon.fullmatch(x))}
    if len(halladas) != 1:
        raise FuenteCambio(f"en «{t.titulo}» del INEI se esperaba un renglón de «{nombre}» y hay {len(halladas)}: {sorted(halladas)}")
    valores = [float(x.replace(",", ".")) for x in re.findall(r"-?\d+[.,]\d\d", halladas.pop())]
    if not all(TODO <= v <= MUCHO for v in valores):
        raise FuenteCambio(f"el INEI da {valores} en «{nombre}»: no son cambios en por ciento")
    return valores


#: Cómo llama el INEI a lo de cada caja.
FILAS = {"comida": "Agropecuario", "pesca": "Pesca", "pbi": "Economía Total"}
#: La misma unidad que lleva en la cadena lo que otros esperan (``partes/arrastre.json``): van una al lado de la otra.
SIN_COMER_FUERA = "% en 12 meses, sin comer fuera"


def produccion(hojas: Iterable[str], salida: Salida) -> dict:
    """Las cajas de ``datos_ultimos``, menos la industria."""
    renglones, de = _renglones(hojas, SECTORES, salida.mes), {"quien": "INEI", "url": salida.url}
    cifras = {k: _cifras(renglones, SECTORES, nombre) for k, nombre in FILAS.items()}
    return {"ultimos": [caja(k, salida.mes, c[-1], c[0], de) for k, c in cifras.items()]}


def sube_la_comida(hojas: Iterable[str], salida: Salida) -> float:
    """Cuánto más cuesta que un año antes la que se compra para la casa, en Lima, en por ciento."""
    return _cifras(_renglones(hojas, LIMA, salida.mes), LIMA, "01. ALIMENTOS Y BEBIDAS NO ALCOHÓLICAS")[-1]


def precios(hojas: Iterable[str], salida: Salida) -> dict:
    valor, mes = sube_la_comida(hojas, salida), salida.mes
    dice = f"En {NOMBRES[mes.month]} de {mes.year}, la comida que se compra para la casa costaba en Lima {cuanto(valor)} un año antes."
    return {"ultimos": [{"caja": "precios", "valor": round(valor, 1), "unidad": SIN_COMER_FUERA, "mes": f"{mes:%Y-%m}", "que": "Comida comprada para la casa, en Lima", "dice": dice,
                         "quien": "INEI", "url": salida.url, "vence": vence(mes, PRECIOS.tarda).isoformat()}]}
