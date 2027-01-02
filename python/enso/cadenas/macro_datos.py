"""Las series del país para medir cuánto mueve El Niño a la economía: cuánto se produce cada mes, los precios y los términos de intercambio. Salen del servicio
abierto del Banco Central (BCRP), y el índice de la costa (ICEN), del archivo del IGP.

* **Se leen por el nombre y se ordenan por fecha:** el servicio cambia el orden de las series y, si una empieza después, también el de los meses.
* **Son las cifras de hoy.** El PBI se corrige cada trimestre y el banco no guarda lo que dijo antes.
* **Un hueco en medio de una serie es un error,** no un cero.
"""

from __future__ import annotations

from typing import Mapping, NamedTuple

import numpy as np

from .refresco import FuenteCambio

SITIO = "https://estadisticas.bcrp.gob.pe/estadisticas/series/api"
MESES = {n: k for k, n in enumerate("Ene Feb Mar Abr May Jun Jul Ago Set Oct Nov Dic".split(), 1)} | {"Sep": 9}
_PBI = "Producto bruto interno y demanda interna (índice 2007 = 100) - "
_IPC = "Índice de precios Lima Metropolitana (var% mensual) - "
#: Nombre corto: (código, nombre que da el BCRP).
SERIES = {
    "pbi": ("PN01770AM", _PBI + "PBI"),
    "campo": ("PN01755AM", _PBI + "Agropecuario"),
    "pesca": ("PN01758AM", _PBI + "Pesca"),
    "industria": ("PN01763AM", _PBI + "Manufactura - Procesadores Recursos Primarios"),
    "ipc-alimentos": ("PN01313PM", _IPC + "IPC Alimentos y Bebidas"),
    "ipc-frescos": ("PN01308PM", "Índice de precios al consumidor Lima Metropolitana: clasificación sectorial (variación porcentual) - Inflación No Subyacente - Alimentos"),
    "sin-alimentos": ("PN38706PM", "Índice de precios Lima Metropolitana (índice Dic.2021 = 100) - IPC Sin Alimentos y Bebidas"),
    "ipc-todo": ("PN01271PM", _IPC + "IPC"),
    "intercambio": ("PN38923BM", "Términos de intercambio de comercio exterior (índice 2007 = 100) - Términos de Intercambio"),
}
GRUPOS = (("pbi", "campo", "pesca", "industria"), ("ipc-alimentos", "ipc-frescos", "ipc-todo", "sin-alimentos"), ("intercambio",))
SIN_DATO = "n.d."


class Serie(NamedTuple):
    """Meses seguidos. ``desde``: el primero, contado en meses desde el año 0."""

    desde: int
    valor: np.ndarray

    def tramo(self, desde: int, hasta: int) -> np.ndarray:
        """De ``desde`` a ``hasta``, los dos incluidos; lo que no hay es ``nan``."""
        sale = np.full(hasta - desde + 1, np.nan)
        a, b = max(desde, self.desde), min(hasta, self.hasta)
        if a <= b:
            sale[a - desde:b - desde + 1] = self.valor[a - self.desde:b - self.desde + 1]
        return sale

    @property
    def hasta(self) -> int:
        return self.desde + len(self.valor) - 1


def mes(anio: int, m: int) -> int:
    return 12 * anio + m - 1


def pregunta(grupo: tuple[str, ...], hasta: int) -> str:
    return f"{SITIO}/{'-'.join(SERIES[k][0] for k in grupo)}/json/1992-1/{hasta}-12/esp"


def _cuando(nombre: str) -> int:
    m, anio = nombre.split(".")
    return mes(int(anio), MESES[m])


def seguida(meses: Mapping[int, float], que: str) -> Serie:
    if not meses:
        raise FuenteCambio(f"no llegó ningún mes de «{que}»")
    a, b = min(meses), max(meses)
    if falta := [f"{m // 12}-{m % 12 + 1:02d}" for m in range(a, b + 1) if m not in meses]:
        raise FuenteCambio(f"a «{que}» le faltan meses en medio: {', '.join(falta[:5])}")
    return Serie(a, np.array([meses[m] for m in range(a, b + 1)]))


def lee(doc: dict, grupo: tuple[str, ...]) -> dict[str, Serie]:
    nombres = [s["name"] for s in doc["config"]["series"]]
    sale = {}
    for k in grupo:
        if SERIES[k][1] not in nombres:
            raise FuenteCambio(f"el BCRP no trae «{SERIES[k][1]}» ({SERIES[k][0]}); trae {nombres}")
        i = nombres.index(SERIES[k][1])
        sale[k] = seguida({_cuando(p["name"]): float(p["values"][i]) for p in doc["periods"] if p["values"][i] != SIN_DATO}, k)
    return sale


def lee_icen(texto: str) -> Serie:
    """El archivo del IGP: año, mes, valor; las líneas con % son notas."""
    filas = [x.split() for x in texto.splitlines() if x.strip() and not x.lstrip().startswith("%")]
    return seguida({mes(int(a), int(m)): float(v) for a, m, v in filas}, "ICEN")


def nivel(cambio: Serie) -> Serie:
    """De cambios de cada mes, en %, a un índice."""
    return Serie(cambio.desde, 100 * np.cumprod(1 + cambio.valor / 100))
