"""Las cinco series del BCRP de «Alimentos», de su servicio de datos.

Responde al nombre del proyecto (``enso.nombre``), comprobado el 31 de diciembre de 2026: antes se copiaban a mano porque rechazaba al nombre
de fábrica de la biblioteca. El servicio ordena las series como quiere y no repite el código: se reconocen por su nombre, y una que no se
reconoce detiene la lectura en vez de ponerle el valor de otra."""

from __future__ import annotations

from typing import Optional

from .ext_base import FuenteCaida

API = "https://estadisticas.bcrp.gob.pe/estadisticas/series/api/"
#: código → el nombre con que termina en la respuesta. «IPC» solo es el de todos los precios, así que se compara entero.
NOMBRES = {"PN39445PM": "Índice de precios Lima Metropolitana (índice Dic.2021 = 100) - IPC Alimentos y Bebidas",
           "PN09822PM": "Índice de precios Lima Metropolitana (var% 12 meses) - IPC Alimentos y Bebidas",
           "PN01273PM": "Índice de precios Lima Metropolitana (var% 12 meses) - IPC",
           "PN02124PM": "Remuneraciones - Remuneración Mínima Vital - Nominal (S/)",
           "PN37696PM": "Remuneraciones - Ingreso promedio del sector formal privado - Nominal (S/)"}
#: Lo que cada serie puede valer. Fuera de aquí es otra unidad u otra base: el índice se rebasa cada tanto, y con otra base la canasta saldría mal.
CREIBLE = {"PN39445PM": (100, 250), "PN09822PM": (-15, 60), "PN01273PM": (-10, 60), "PN02124PM": (1025, 5000), "PN37696PM": (2000, 12000)}
SIN_DATO = "n.d."
BASE = 2025  # el año de la línea de pobreza con que se arma la canasta


def direccion(ano: int) -> str:
    return f"{API}{'-'.join(NOMBRES)}/json/{BASE}-1/{ano}-12"


def _valor(codigo: str, mes: str, texto: str) -> Optional[float]:
    if texto == SIN_DATO:
        return None
    v, (desde, hasta) = float(texto), CREIBLE[codigo]
    if not desde <= v <= hasta:
        raise FuenteCaida("una serie del BCRP trae un valor que no es creíble", f"{codigo}, {mes}: {texto}")
    return v


def _serie(codigo: str, lugar: int, meses: list[dict]) -> dict[str, float]:
    van = ((m["name"], _valor(codigo, m["name"], m["values"][lugar])) for m in meses)
    return {mes: v for mes, v in van if v is not None}


def lee(doc: dict) -> dict:
    """La misma forma que ``datos/bcrp_alimentos.json``: el índice promedio de 2025 y, por código, mes → valor."""
    nombres, codigo_de = [s["name"] for s in doc["config"]["series"]], {n: c for c, n in NOMBRES.items()}
    if sorted(nombres) != sorted(codigo_de):
        raise FuenteCaida("el BCRP cambió el nombre o la cantidad de sus series", "; ".join(sorted(set(nombres) ^ set(codigo_de)))[:300])
    series = {codigo_de[n]: _serie(codigo_de[n], k, doc["periods"]) for k, n in enumerate(nombres)}
    base = [v for mes, v in series["PN39445PM"].items() if mes.endswith(str(BASE))]
    if len(base) != 12:
        raise FuenteCaida("faltan meses de 2025 en el índice de alimentos del BCRP", str(len(base)))
    return {"promedio2025": {"PN39445PM": round(sum(base) / 12, 4)}, "series": series}
