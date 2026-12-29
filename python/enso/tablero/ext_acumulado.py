"""Cuántos cortes de agua, cortes de luz, cierres de vía y daños por huaico **distintos** hubo cada día, para sumarlos desde el 1 de noviembre.

Las cifras de estas filas son una foto: cuántos hay ahora. Sumar las fotos de cada día contaría varias veces un corte que dura tres.
Aquí cada uno se cuenta una vez, el día en que empezó, desde las tablas que los flujos del equipo guardan en ramas de solo datos. Va en
la fila del país que ya existe, sin agregar otra::

    "acumula": {"nuevos": {"desde": "2026-12-01", "dias": 1, "valores": [50, 52, …]}}

* **Desde cuándo.** ``desde`` es el primer día con datos, y nunca antes del 1 de noviembre. Si es posterior, el total es parcial y la pantalla dice desde qué día.
* **Hasta ayer.** El día de hoy está a medias.
* **Agua.** Cada código de la SUNASS es un corte: si la empresa lo partió en dos códigos, son dos (cerca del 3 %). Uno anunciado que no empezó
  no cuenta. La tabla empieza el 1 de diciembre; noviembre y el año pasado salen de ``series-referencia.json``, contados igual, de la misma fuente.
  Es un mínimo: hay empresas que dejan de registrar.
* **Luz.** Los registros repetidos y los que la fuente retiró no cuentan.
* **Vías.** Un tramo cuenta el primer día en que un reporte lo da por interrumpido. El primer reporte es del 20 de diciembre: ese día entran
  también los que ya estaban cerrados.
* **Huaicos.** Tramos con un huaico, por la fecha del hecho. Es un mínimo: lo que se reparó antes del 20 de diciembre no está en la tabla. Un tramo cerrado
  por un huaico está en las dos cuentas, y por eso no se suman entre sí.
"""

from __future__ import annotations

import csv
import io
from collections import Counter
from datetime import date, datetime, timedelta
from typing import Callable, Iterable

from . import ext_luz, ext_mtc_tabla, ext_sunass_detalle
from .ext_base import LIMA, Contexto, FuenteCaida
from .ext_serie import referencia

INICIO = date(2026, 11, 1)
HISTORICO = ext_mtc_tabla.CSV.replace("vias_mtc.csv", "vias_mtc_historico.csv")
UN_ANIO = timedelta(days=364)
#: Lo anterior a las tablas y el año pasado, contado igual (``series-referencia.json``).
REFERENCIA = {"agua-cortes:PE/nuevos": "agua-cortes-nuevos:PE"}


def _filas(cuerpo: bytes, columnas: set[str], que: str) -> list[dict]:
    lector = csv.DictReader(io.StringIO(cuerpo.decode("utf-8-sig", errors="replace")))
    if faltan := columnas - set(lector.fieldnames or []):
        raise FuenteCaida(f"la tabla de {que} ya no trae {sorted(faltan)[:3]}")
    filas = list(lector)
    if not filas or any(None in f or None in f.values() for f in filas):
        raise FuenteCaida(f"la tabla de {que} llegó vacía o cortada")
    return filas


def _hora(texto: str) -> datetime:
    try:
        return datetime.fromisoformat(texto)
    except ValueError as exc:
        raise FuenteCaida(f"una hora de la tabla no se lee: {texto[:30]!r}") from exc


def agua(cuerpo: bytes) -> Iterable[date]:
    """El día en que empezó cada corte de agua. Un corte es un código de la fuente."""
    filas = _filas(cuerpo, {"codigo", "inicio"}, "cortes de agua")
    return [_hora(inicio).date() for inicio in {f["codigo"]: f["inicio"] for f in filas}.values()]


def luz(cuerpo: bytes) -> Iterable[date]:
    return (c["inicio"].astimezone(LIMA).date() for c in ext_luz.tabla(cuerpo)[0])


def vias(cuerpo: bytes) -> Iterable[date]:
    """El primer reporte en que cada tramo figura interrumpido."""
    primero: dict[str, date] = {}
    for f in _filas(cuerpo, {"reporte", "codigo", "estado"}, "reportes de vías"):
        dia = _hora(f["reporte"][:10]).date()
        if f["estado"] == "interrumpido":
            primero[f["codigo"]] = min(dia, primero.get(f["codigo"], dia))
    return primero.values()


_HUAICO = "huaico"


def huaicos(cuerpo: bytes) -> Iterable[date]:
    filas = _filas(cuerpo, {"codigo", "evento", "fecha_evento", "ocurrencia"}, "vías")
    suyas = {f["codigo"]: f for f in filas if f["fecha_evento"] and _HUAICO in ext_mtc_tabla.con_huaicos(f["evento"], f["ocurrencia"]).lower()}
    return [_hora(f["fecha_evento"]).date() for f in suyas.values()]


#: Fila del país → (nombre de la cuenta, clave, dirección, lector).
CUENTAS: tuple[tuple[str, str, str, str, Callable], ...] = (
    ("agua-cortes:PE", "nuevos", ext_sunass_detalle.CLAVE, ext_sunass_detalle.CSV, agua),
    ("luz-cortes:PE", "nuevos", "cortes-luz-copia.csv", ext_luz.CSV, luz),
    ("vias:PE", "nuevos", "vias-mtc-historico.csv", HISTORICO, vias),
    ("vias:PE", "huaicos", ext_mtc_tabla.CLAVE, ext_mtc_tabla.CSV, huaicos),
)


def _antes(cual: str, van: dict[date, int]) -> dict[date, int]:
    """Lo de la referencia, solo en los días anteriores al primero de la tabla."""
    antes = {date.fromisoformat(d): n for d, n in referencia().get(REFERENCIA.get(cual, ""), {}).items()}
    return {d: n for d, n in antes.items() if INICIO <= d and (not van or d < min(van))}


def _hace_un_anio(cual: str, dias: list[date]) -> dict:
    antes = referencia().get(REFERENCIA.get(cual, ""), {})
    hace = [antes.get((d - UN_ANIO).isoformat()) for d in dias]
    return {"haceUnAno": hace} if any(n is not None for n in hace) else {}


def por_dia(cual: str, dias: Iterable[date], hoy: date) -> dict | None:
    """Los de cada día, del primero con datos desde noviembre hasta ayer. Un día sin ninguno, entre medio, es un cero."""
    van = Counter(d for d in dias if INICIO <= d < hoy)
    van.update(_antes(cual, van))
    if not van:
        return None
    desde = min(van)
    son = [desde + timedelta(n) for n in range((hoy - desde).days)]
    return {"desde": desde.isoformat(), "dias": 1, "valores": [van[d] for d in son], **_hace_un_anio(cual, son)}


def lee(ctx: Contexto) -> list[str]:
    """Actualiza las cuentas en la memoria. Si una tabla no llega, queda la anterior, que termina en su propio día. Devuelve lo que falló.
    Va antes que los demás lectores: son cuatro archivos chicos, y al final de una corrida larga ya no quedaba tiempo para pedirlos."""
    memoria, fallas = ctx.estado.setdefault("acumulado", {}), []
    hoy = ctx.ahora.astimezone(LIMA).date()
    for id_, que, clave, url, cuenta in CUENTAS:
        try:
            memoria[f"{id_}/{que}"] = por_dia(f"{id_}/{que}", cuenta(ctx.pedir(clave, url)), hoy)
        except FuenteCaida as exc:
            fallas.append(f"{id_} ({que}): {exc}")
    return fallas


def agrega(estado: dict, indicadores: list[dict]) -> None:
    """Pone ``acumula`` en las filas del país que tienen una cuenta."""
    por_id = {i["id"]: i for i in indicadores}
    for cual, serie in estado.get("acumulado", {}).items():
        id_, _, que = cual.partition("/")
        if serie and id_ in por_id:
            por_id[id_].setdefault("acumula", {})[que] = serie
