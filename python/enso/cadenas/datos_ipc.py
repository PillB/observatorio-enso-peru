"""El índice de precios de Lima, del propio INEI: el mismo que el BCRP copia en su serie PN38705PM. Para cuando el BCRP no responde.

La página de índices del INEI enlaza un Excel por mes, con nombre nuevo cada vez (``…-lm_nov26.xlsx``): primero se busca el enlace y después se lee. Pasa por las mismas
revisiones que lo del BCRP (``inflacion.filas``), y de diciembre de 2018 a noviembre de 2026 da sus mismas 96 cifras (la de julio
de 2024 difiere en el cuarto decimal).
"""

from __future__ import annotations

import io
import re
from typing import Iterator

from . import inflacion
from .refresco import Filas, FuenteCambio

PAGINA = "https://www.inei.gob.pe/estadisticas/indice-tematico/price-indexes/"
ENLACE = re.compile(r'href="(/media/MenuRecursivo/indices_tematicos/[^"]*indice-precios_al_consumidor-lm[^"]*\.xlsx)"')
CABECERA = ("Año", "Mes", "Índice")
MESES = ("Enero", "Febrero", "Marzo", "Abril", "Mayo", "Junio", "Julio", "Agosto", "Setiembre", "Octubre", "Noviembre", "Diciembre")
#: Desde qué año se lee: lo mismo que se pide al BCRP.
DESDE = (2018, 12)


def enlace(pagina: str) -> str:
    """La dirección del Excel de este mes."""
    hallados = sorted(set(ENLACE.findall(pagina)))
    if len(hallados) != 1:
        raise FuenteCambio(f"la página de índices del INEI trae {len(hallados)} archivos del índice de precios de Lima y se esperaba uno: {hallados}")
    return f"https://www.inei.gob.pe{hallados[0]}"


def _hoja(xlsx: bytes) -> list[tuple]:
    from openpyxl import load_workbook

    libro = load_workbook(io.BytesIO(xlsx), data_only=True, read_only=True)
    hojas = [h for h in libro.worksheets if "2021" in h.title]
    if len(hojas) != 1:
        raise FuenteCambio(f"el Excel del INEI trae las hojas {libro.sheetnames} y se buscaba una sola de base diciembre de 2021: puede haber cambiado de base")
    return [tuple(f[:3]) for f in hojas[0].iter_rows(values_only=True)]


def _meses(filas: list[tuple]) -> Iterator[tuple[int, int, float]]:
    """(año, mes, índice). El año solo está escrito en enero; el pie de página no trae un mes."""
    if CABECERA not in filas:
        raise FuenteCambio(f"el Excel del INEI ya no trae las columnas {CABECERA}")
    anio = 0
    for a, mes, valor in filas[filas.index(CABECERA) + 1:]:
        anio = int(a) if str(a or "").strip().isdigit() else anio
        if (nombre := str(mes or "").strip()) in MESES and valor is not None:
            yield anio, MESES.index(nombre) + 1, float(valor)


def filas(xlsx: bytes) -> Filas:
    meses = [m for m in _meses(_hoja(xlsx)) if m[:2] >= DESDE]
    periodos = [{"name": f"{inflacion.MESES[mes - 1]}.{anio}", "values": [valor]} for anio, mes, valor in meses]
    return inflacion.filas({"config": {"series": [{"name": inflacion.NOMBRE}]}, "periods": periodos})
