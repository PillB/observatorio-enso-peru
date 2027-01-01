"""Dónde está cortada una vía nacional, según las listas de los mapas de Provías Nacional y del MTC.

Los dos mapas cargan sus puntos de un archivo abierto, sin usuario. Sus servidores no contestan fuera del Perú: los pide el recolector de
allá (``enso.registry._vias_entries``) y aquí se leen de su copia.

Una lista vacía, corta o que cambió de forma no dice que las vías estén libres: se lanza ``NoSeSabe``, y quien la use muestra «s/d»,
nunca cero. La lista del MTC no trae fecha ni vía. El detalle de cada uno de sus eventos sí, junto con nombres y correos de
funcionarios: no se pide.
"""

from __future__ import annotations

import json
from typing import Callable, NamedTuple, Optional

#: Con los filtros que manda su propio mapa al abrirse.
PROVIAS = ("https://wsgcv.proviasnac.gob.pe/emergenciavial/EmergenciaVial/GetEmergenciaList"
           "?fecha=&idDepartamento=&idZonal=&idCondicionTransito=&idEvento=&idTipoAdministracion=1_2_4_5_6")
MTC = "https://wssaecoe.mtc.gob.pe/api/ObtenerVialesMapa"
PAGINAS = {PROVIAS: "https://wsgcv.proviasnac.gob.pe/emergenciavial", MTC: "https://saecoe.mtc.gob.pe/visor"}
#: El 30 de diciembre de 2026 traían 204 y 163 puntos. Con menos de estos no se sabe si faltan.
MINIMO = 30
#: Qué parte de los puntos puede venir ilegible antes de no creer la lista.
MAX_ILEGIBLES = 0.10
INTERRUMPIDO, RESTRINGIDO, NORMAL, POR_CONFIRMAR = "interrumpido", "restringido", "normal", "por confirmar"
_DE_PROVIAS = {"01": NORMAL, "02": RESTRINGIDO, "03": INTERRUMPIDO, "04": POR_CONFIRMAR}
#: Los que su mapa usa para vías. COD-002 a 004 son de puertos y aeropuertos.
_DEL_MTC = {"COD-001": INTERRUMPIDO, "COD-005": NORMAL, "COD-006": RESTRINGIDO}
#: oeste, sur, este y norte del Perú, con un margen.
_PERU = (-81.5, -18.5, -68.5, 0.1)


class NoSeSabe(ValueError):
    """La lista no permite decir cómo están las vías."""


class Punto(NamedTuple):
    id: int
    estado: str
    lat: float
    lon: float
    km: Optional[str] = None
    dias: Optional[int] = None


class Lista(NamedTuple):
    puntos: list[Punto]
    #: Los que no se pudieron leer: si hay alguno, las cuentas son «al menos».
    ilegibles: int


def _punto(id_: object, estado: str, lon: object, lat: object, **mas) -> Punto:
    oeste, sur, este, norte = _PERU
    if not oeste <= float(lon) <= este or not sur <= float(lat) <= norte:
        raise ValueError("fuera del Perú")
    return Punto(int(id_), estado, float(lat), float(lon), **mas)


def _de_provias(x: dict) -> Punto:
    dias = x.get("CantDias")
    return _punto(x["IdEmergenciaVial"], _DE_PROVIAS[x["CondicionTransitoCodigo"]], x["Longitud"], x["Latitud"],
                  km=x.get("ProgresivaInicial") or None, dias=dias if isinstance(dias, int) and dias >= 0 else None)


def _del_mtc(x: dict) -> Punto:
    lon, lat = x["geometry"]["coordinates"][:2]
    return _punto(x["properties"]["intIdEventoGeneral"], _DEL_MTC[x["properties"]["strCodEstado"]], lon, lat)


def _lee(cuerpo: bytes, clave: str, lee: Callable[[dict], Punto]) -> Lista:
    try:
        datos = json.loads(cuerpo.decode("utf-8-sig"))
    except (ValueError, RecursionError):
        raise NoSeSabe("la lista no es un JSON que se pueda leer") from None
    filas = datos.get(clave) if isinstance(datos, dict) else None
    if not isinstance(filas, list):
        raise NoSeSabe(f"la lista ya no trae «{clave}»")
    puntos: dict[int, Punto] = {}
    ilegibles = 0
    for x in filas:
        try:
            p = lee(x)
        except (KeyError, TypeError, ValueError, AttributeError, OverflowError):
            ilegibles += 1
        else:
            # Repetido con dos estados: vale el que dice que no se pasa.
            if p.estado == INTERRUMPIDO or p.id not in puntos:
                puntos[p.id] = p
    if len(puntos) + ilegibles < MINIMO:
        raise NoSeSabe(f"la lista trae {len(puntos) + ilegibles} puntos y se esperaban al menos {MINIMO}: no se sabe si faltan")
    if ilegibles > len(filas) * MAX_ILEGIBLES:
        raise NoSeSabe(f"no se pudieron leer {ilegibles} de {len(filas)} puntos: la lista cambió de forma")
    return Lista(list(puntos.values()), ilegibles)


def lee_provias(cuerpo: bytes) -> Lista:
    """La lista de Provías Nacional. No trae el código de la vía; ``km`` es la progresiva donde empieza y ``dias``, los que lleva abierta."""
    return _lee(cuerpo, "data", _de_provias)


def lee_mtc(cuerpo: bytes) -> Lista:
    """La lista del MTC: solo el lugar y el estado de cada punto."""
    return _lee(cuerpo, "features", _del_mtc)
