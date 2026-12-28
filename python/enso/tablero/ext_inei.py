"""Cuánto subieron los precios en un año en cada una de las 26 ciudades donde los mide el INEI.

El INEI publica el primer día del mes el informe del mes anterior. No publica la canasta básica por departamento ni por
provincia: el índice de precios de la ciudad es lo más cercano, y así se rotula. El informe se baja una vez al mes.
"""

from __future__ import annotations

import re
from datetime import date, datetime, timedelta
from typing import Callable

from ..documentos import pdf_text
from .ext_base import LIMA, PERU, UTC, Contexto, Fuente, FuenteCaida, Lectura, ambito, horas, indicador

PAGINA = "https://www.gob.pe/institucion/inei/colecciones/6033-informes-de-precios-ipc"
#: Rige hasta el informe siguiente, que sale un mes después de cerrado el suyo; con cinco días de margen por feriados.
INEI = Fuente("inei-precios", "INEI", "Informe mensual de precios, 26 ciudades", PAGINA, "Información pública (Ley N° 27806)", "reporte",
              36 * 24, "alimentos")
_INFORME = re.compile(r"/institucion/inei/informes-publicaciones/(\d+)-informe-de-precios-n-\d+-[a-z0-9-]+")
_PDF = re.compile(r"https://cdn\.www\.gob\.pe/uploads/document/file/\d+/\d+-informe-de-precios-[a-z0-9-]+\.pdf")
_MESES = ("enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "setiembre", "octubre", "noviembre", "diciembre")
#: Ciudad → provincia que la contiene.
CIUDADES = {
    "Abancay": "0301", "Arequipa": "0401", "Ayacucho": "0501", "Cajamarca": "0601", "Cerro de Pasco": "1901", "Chachapoyas": "0101",
    "Chiclayo": "1401", "Chimbote": "0218", "Cusco": "0801", "Huancavelica": "0901", "Huancayo": "1201", "Huánuco": "1001",
    "Huaraz": "0201", "Ica": "1101", "Iquitos": "1601", "Lima Metropolitana": "1501", "Moquegua": "1801", "Moyobamba": "2201",
    "Piura": "2001", "Pucallpa": "2501", "Puerto Maldonado": "1701", "Puno": "2101", "Tacna": "2301", "Tarapoto": "2209",
    "Trujillo": "1301", "Tumbes": "2401"}
_CIFRA = r"(-?\d{1,2},\d\d)"


def _mes(t: str) -> date:
    """El primer día del mes que sigue al medido: hasta ahí llega el dato."""
    m = re.search(rf"Índice de Precios al Consumidor Nacional y de Principales Ciudades ({'|'.join(_MESES)}) (\d{{4}})", t, re.I)
    if not m:
        raise FuenteCaida("el informe ya no trae el cuadro de precios por ciudad")
    k = _MESES.index(m[1].lower()) + 1
    return date(int(m[2]) + k // 12, k % 12 + 1, 1)


def lee_informe(cuerpo: bytes) -> dict:
    t = " ".join(pdf_text(cuerpo).split())
    hasta = _mes(t)
    cuadro = t[t.lower().index("nacional y de principales ciudades " + _MESES[hasta.month - 2]):][:2600]
    anual = {}
    for lugar in ("Nacional", *CIUDADES):
        m = re.search(rf"\b{lugar} {_CIFRA} {_CIFRA} {_CIFRA}", cuadro)
        if not m:
            raise FuenteCaida(f"el cuadro de precios por ciudad ya no trae {lugar}")
        anual[lugar] = float(m[3].replace(",", "."))
    return {"hasta": hasta.isoformat(), "anual": anual}


def _informe(ctx: Contexto) -> dict:
    """El último informe. Se guarda: pesa un megabyte y cambia una vez al mes."""
    lista = ctx.pedir("inei-lista.html", PAGINA).decode("utf-8", errors="replace")
    hallados = [(int(m[1]), f"https://www.gob.pe{m[0]}") for m in _INFORME.finditer(lista)]
    if not hallados:
        raise FuenteCaida("su página ya no enlaza el informe de precios")
    url = max(hallados)[1]
    guardado = ctx.estado.get("inei")
    if not guardado or guardado["url"] != url:
        pdf = _PDF.search(ctx.pedir("inei-informe.html", url).decode("utf-8", errors="replace"))
        if not pdf:
            raise FuenteCaida("el informe de precios ya no enlaza su PDF")
        guardado = ctx.estado["inei"] = {"url": url, **lee_informe(ctx.pedir("inei-informe.pdf", pdf[0]))}
    return guardado


def precios(ctx: Contexto) -> Lectura:
    g = _informe(ctx)
    fin = date.fromisoformat(g["hasta"])
    hasta = (datetime.combine(fin, datetime.min.time(), LIMA) - timedelta(seconds=1)).astimezone(UTC)
    mes = _MESES[fin.month - 2]
    tarde = f"El último informe leído es el de {mes}" if horas(ctx.ahora, hasta) > INEI.max_horas else None
    out = [indicador(f"precios-anual:{d['codigo']}", "alimentos", f"Alza de precios en un año, a {mes}{'' if d is PERU else f', ciudad de {lugar}'}",
                     "%", INEI, dict(d), g["anual"][lugar], hasta, enlace=g["url"], atrasado=tarde)
           for lugar, d in [("Nacional", PERU), *((c, ambito(p)) for c, p in CIUDADES.items())]]
    return Lectura(out, hasta, (len(CIUDADES), len(CIUDADES)), tarde or "Es el índice de precios de la ciudad, no el costo de la canasta")


LECTORES: list[tuple[Fuente, Callable[[Contexto], Lectura]]] = [(INEI, precios)]
