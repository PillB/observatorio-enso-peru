"""Junta lo que la fuente dice hoy con la historia guardada, sin que un cambio de la fuente entre callado.

La fuente no guarda versiones: corrige días pasados y no avisa. Cada lectura pide las últimas semanas otra vez, y aquí se decide qué pasa con cada fila:

* **Nueva:** entra con la fecha de hoy como ``publicado``. Desde la primera lectura esa fecha es cierta; la de la historia era un atraso supuesto.
* **Corregida:** vale la última, conserva el día en que se supo por primera vez y queda anotada con lo que decía antes.
* **Retirada:** la fuente dejó de darla dentro de lo que se pidió. Se quita y se anota.

Si lo que cambió es la fuente y no el mercado (una serie que falta, otra unidad, media historia reescrita), no se junta nada: ``FuenteCambio`` dice qué fue
y con qué cifra, y sigue valiendo lo de ayer.
"""

from __future__ import annotations

import csv
import gzip
import os
from datetime import date
from pathlib import Path
from statistics import median
from typing import Iterable, Mapping, NamedTuple, Optional

CABECERA = ["serie", "lugar", "fecha", "valor", "publicado"]
#: Un valor cambió si se mueve más de esto: por debajo es redondeo.
MINIMO = 0.005
#: Si la mitad de las filas de una serie que ya se tenían se movió hacia un lado más de esto, es otra unidad u otra escala, y no el mercado.
ESCALA = 1.25
#: Qué parte de las filas ya conocidas puede venir corregida o retirada. Entre el 30 y el 31 de diciembre de 2026 cambió 1 de 13 819 precios de Lima.
REESCRITAS, RETIRADAS = 0.20, 0.05


class Clave(NamedTuple):
    serie: str
    lugar: str
    fecha: str


class Dato(NamedTuple):
    valor: float
    publicado: str


class Cambio(NamedTuple):
    """Una corrección de la fuente. ``ahora`` en None: la retiró."""

    clave: Clave
    antes: float
    ahora: Optional[float]


Filas = dict[Clave, Dato]


class Junta(NamedTuple):
    filas: Filas
    nuevas: int
    cambios: list[Cambio]


class FuenteCambio(ValueError):
    """La fuente ya no es la que era. Quien lo lea tiene que mirar la fuente, no volver a correr."""


def lee(ruta: Path) -> Filas:
    with gzip.open(ruta, "rt", encoding="utf-8", newline="") as f:
        lector = csv.reader(f)
        if (cabecera := next(lector, None)) != CABECERA:
            raise FuenteCambio(f"{ruta.name} trae las columnas {cabecera} y se esperaba {CABECERA}")
        return {Clave(s, lugar, dia): Dato(float(v), p) for s, lugar, dia, v, p in lector}


def escribe(ruta: Path, filas: Filas) -> None:
    """Entero o nada: una corrida que se corta a la mitad no deja media historia. Sin la hora adentro, para que lo mismo dé el mismo archivo."""
    tmp = ruta.with_suffix(".tmp")
    with open(tmp, "wb") as crudo, gzip.GzipFile(fileobj=crudo, mode="wb", mtime=0, filename="") as gz:
        lineas = (",".join([*k, f"{d.valor:.10g}", d.publicado]) for k, d in sorted(filas.items()))
        gz.write("\n".join([",".join(CABECERA), *lineas, ""]).encode("utf-8"))
    os.replace(tmp, ruta)


def _cambio(antes: float, ahora: float) -> bool:
    return abs(ahora - antes) > MINIMO * max(abs(antes), abs(ahora))


def _por_serie(claves: Iterable[Clave]) -> dict[str, list[Clave]]:
    salen: dict[str, list[Clave]] = {}
    for k in claves:
        salen.setdefault(k.serie, []).append(k)
    return salen


def _faltan(ventana: Filas, leido: Mapping[Clave, float]) -> None:
    """Un lugar puede dejar de mandar un mes. Una serie entera, no."""
    if faltan := sorted({k.serie for k in ventana} - {k.serie for k in leido}):
        raise FuenteCambio(f"la fuente dejó de dar {', '.join(faltan[:5])}" + (f" y {len(faltan) - 5} series más" if len(faltan) > 5 else ""))


def _otra_escala(ventana: Filas, leido: Mapping[Clave, float]) -> None:
    comunes = _por_serie(k for k, d in ventana.items() if leido.get(k, 0) > 0 and d.valor > 0)
    for serie, claves in sorted(comunes.items()):
        veces = median(leido[k] / ventana[k].valor for k in claves)
        if not 1 / ESCALA <= veces <= ESCALA:
            raise FuenteCambio(f"«{serie}» vino multiplicada por {round(veces, 3):g} en los días que ya se tenían: la fuente cambió de unidad o de escala")


def _reescrita(ventana: Filas, cambios: list[Cambio], reescritas: float) -> None:
    retiradas = sum(c.ahora is None for c in cambios)
    for cuantas, tope, que in ((retiradas, RETIRADAS, "retiró"), (len(cambios) - retiradas, reescritas, "corrigió")):
        if cuantas > tope * len(ventana):
            raise FuenteCambio(f"la fuente {que} {cuantas} de {len(ventana)} filas que ya se tenían; suele ser menos de {100 * tope:.0f} de cada 100")


def _parte(historia: Filas, corte: str) -> tuple[Filas, Filas]:
    """Lo que ya no se vuelve a pedir y lo que sí."""
    ventana = {k: d for k, d in historia.items() if k.fecha >= corte}
    return {k: d for k, d in historia.items() if k not in ventana}, ventana


def _cambios(ventana: Filas, leido: Mapping[Clave, float]) -> list[Cambio]:
    return [Cambio(k, d.valor, leido.get(k)) for k, d in sorted(ventana.items()) if k not in leido or _cambio(d.valor, leido[k])]


def junta(historia: Filas, leido: Mapping[Clave, float], desde: date, hoy: date, reescritas: float = REESCRITAS) -> Junta:
    """``leido``: todo lo que la fuente dice hoy desde el día ``desde``. Lo anterior no se toca. ``reescritas`` sube solo si esa fuente rehace semanas enteras."""
    corte = desde.isoformat()
    if viejas := [k for k in leido if k.fecha < corte]:
        raise ValueError(f"se pidió desde el {corte} y vino {viejas[0]}")
    fijas, ventana = _parte(historia, corte)
    _faltan(ventana, leido)
    _otra_escala(ventana, leido)
    cambios = _cambios(ventana, leido)
    _reescrita(ventana, cambios, reescritas)
    nuevas = {k: Dato(v, ventana[k].publicado if k in ventana else hoy.isoformat()) for k, v in leido.items()}
    return Junta(fijas | nuevas, len(leido.keys() - ventana.keys()), cambios)
