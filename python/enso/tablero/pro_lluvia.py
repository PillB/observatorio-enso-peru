"""Probabilidad de lluvia por ciudad: de una corrida del ECMWF ya recortada a los ``pronosticos`` del contrato.

Cada zona es una ciudad y su número es el de la celda más cercana (unos 28 km de lado). Se nombra la ciudad y no el
departamento: la celda de Huaraz no dice nada de Chimbote. ``pVecindad`` es el máximo de las 9 celdas de alrededor y
habla de la posición de la lluvia; no es la probabilidad de la provincia.

La de 20 mm sale corregida con lo que midieron los pluviómetros (``pro_correccion``); ``pModelo`` es la que dio el modelo.

Los días 8 a 14 llevan todos la misma lectura, la de la semana: a esa distancia el modelo no distingue un día de otro.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import date
from functools import lru_cache
from pathlib import Path
from typing import Optional

from .pro_correccion import UMBRAL, Curva, dicho
from .pro_ecmwf import CAJA, PASO, Corrida, ejes

FUENTE = "ecmwf-ens"
UBIGEO = Path(__file__).resolve().parents[1] / "data" / "ubigeo.json"
#: Umbrales que se publican, en mm por 24 h. Los siete siguen en el archivo de corridas.
MOSTRADOS = (20, 50, 100)
#: Ciudades grandes que no son capital de departamento: Jaén, Chimbote, Chincha, Pisco, Chulucanas, Paita, Sullana,
#: Talara, Juliaca y Tarapoto.
OTRAS = ("021801", "060801", "110201", "110501", "200401", "200501", "200601", "200701", "211101", "220901")
#: Las mismas bandas que ``public/assets/js/tablero/modelo2.js``. Provisionales.
BANDAS = ((0.6, "Probable"), (0.4, "Tan probable como no"), (0.2, "Posible"), (0.05, "Poco probable"))


@dataclass(frozen=True)
class Zona:
    codigo: str
    nombre: str
    lat: float
    lon: float


@lru_cache(maxsize=1)
def zonas() -> tuple[Zona, ...]:
    """Las 25 capitales de departamento y diez ciudades más, con las coordenadas del padrón de UBIGEO."""
    datos = json.loads(UBIGEO.read_text(encoding="utf-8"))
    capitales = {f"{d['ubigeo']}0101" for d in datos["departments"]}
    return tuple(Zona(d["ubigeo"], d["capital"], d["lat"], d["lon"])
                 for d in datos["districts"] if d["ubigeo"] in capitales or d["ubigeo"] in OTRAS)


def celda(lat: float, lon: float) -> tuple[int, int]:
    """Fila y columna de la celda más cercana. Fuera del recorte es un error, no la celda del borde."""
    fila, columna = round((CAJA[0] - lat) / PASO), round((lon - CAJA[2]) / PASO)
    lats, lons = ejes()
    if not (0 < fila < len(lats) - 1 and 0 < columna < len(lons) - 1):
        raise ValueError(f"({lat}, {lon}) queda fuera del recorte guardado {CAJA}")
    return fila, columna


def tramo(horizonte: int) -> str:
    return "1-3" if horizonte <= 3 else "4-7" if horizonte <= 7 else "8-14"


def palabra(p: float) -> str:
    return next((texto for corte, texto in BANDAS if p >= corte), "Muy poco probable")


def probabilidad(c: Corrida, dia: date, umbral: int, sitio: tuple[int, int], curva: Optional[Curva]) -> float:
    """Lo que se publica para una celda: el mismo número que después se compara con lo que llovió."""
    return dicho(umbral, c.valor(dia, umbral, *sitio), c.valor(dia, 50, *sitio), curva)


def _probabilidades(c: Corrida, dia: date, lat: float, lon: float, curva: Optional[Curva]) -> list[dict]:
    fila, columna = celda(lat, lon)
    vecinas = [(f, k) for f in (fila - 1, fila, fila + 1) for k in (columna - 1, columna, columna + 1)]
    return [{"evento": f"lluvia24h>{u}mm", "p": probabilidad(c, dia, u, (fila, columna), curva),
             "pVecindad": max(probabilidad(c, dia, u, s, curva) for s in vecinas),
             **({"pModelo": c.valor(dia, u, fila, columna)} if curva and u == UMBRAL else {})} for u in MOSTRADOS]


def pronosticos(c: Corrida, hoy: date, curva: Optional[Curva] = None) -> list[dict]:
    """Un pronóstico por ciudad y día, de hoy al día 14. Lo que la corrida dice de días ya pasados no se publica."""
    dias = [d for d in c.dias if 0 <= (d - hoy).days <= 14]
    return [p for z in zonas() for p in _de_zona(z, {d: _probabilidades(c, d, z.lat, z.lon, curva) for d in dias}, hoy)]


def _de_zona(z: Zona, por_dia: dict[date, list[dict]], hoy: date) -> list[dict]:
    lejos = [ps[0]["p"] for d, ps in por_dia.items() if (d - hoy).days > 7]
    semana = f"Tendencia de la semana, no de un día: {palabra(max(lejos)).lower()}" if lejos else ""
    return [{
        "id": f"lluvia:{z.codigo}:{d}", "peligro": "lluvia",
        "ambito": {"nivel": "distrito", "codigo": z.codigo, "nombre": z.nombre},
        "dia": d.isoformat(), "horizonte": (d - hoy).days, "tramo": tramo((d - hoy).days),
        "clase": "modelo_externo", "fuente": FUENTE, "nivel": None, "probabilidades": ps, "calibrado": False,
        "lectura": semana if (d - hoy).days > 7 else f"{palabra(ps[0]['p'])} que pase de {MOSTRADOS[0]} mm",
    } for d, ps in por_dia.items()]
