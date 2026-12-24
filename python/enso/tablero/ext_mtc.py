"""Carreteras nacionales interrumpidas o restringidas: el reporte de cada mañana del centro de emergencias del MTC.

El MTC sube un libro de Excel al día. La hoja ``Transportes`` trae una fila por tramo afectado y la hoja ``Resumen``, los
totales: solo se publica si las dos coinciden. Cubre la red vial nacional: una vía regional o vecinal cortada no figura.
Reemplazó al registro a mano: la SUTRAN responde 403 a la lectura automática (``docs/tablero/externo.md``).

El libro trae nombres y teléfonos del personal de cada obra: solo se leen departamento y estado.
"""

from __future__ import annotations

import re
from datetime import date, datetime, time
from typing import Callable, Optional

from ..cenepred_escenario import sheets
from ..feeds import FormatChanged
from ..textnorm import fold
from .ext_base import (LIMA, PERU, UTC, Contexto, Fuente, FuenteCaida, Lectura, ambito, codigo_dep, departamentos, horas,
                       indicador)

PAGINA = "https://www.gob.pe/institucion/mtc/informes-publicaciones/2826745-reportes-diarios-diurnos"
#: Sale cada mañana, también los domingos y feriados. Con 36 horas ya faltó uno.
MTC = Fuente("mtc-vias", "MTC, centro de emergencias", "Reporte diario de vías nacionales", PAGINA,
             "Información pública (Ley N° 27806)", "reporte", 36, "transporte")
_ENLACE = re.compile(r"https://cdn\.www\.gob\.pe/uploads/document/file/\d+/[\w-]*?-(\d\d)-(\d\d)-(\d\d)-[\w-]*\.xlsx")
#: Columnas de ``Transportes`` que se leen: (posición, cómo empieza su título).
_COLUMNAS = ((0, "n°"), (3, "departamento"), (5, "estado"))
#: El 22 de diciembre el resumen decía 5 interrumpidas y la lista, 6: una fila de diferencia es un descuido del día.
TOLERA = 1
INTERRUMPIDO, RESTRINGIDO, NORMAL = "transito interrumpido", "transito restringido", "transito normal"


def ultimo_enlace(pagina: str) -> tuple[date, str]:
    """El reporte más nuevo que ofrece la página, por la fecha de su nombre (no por el orden en que aparece)."""
    hallados = [(date(2000 + int(x[3]), int(x[2]), int(x[1])), x[0]) for x in _ENLACE.finditer(pagina)]
    if not hallados:
        raise FuenteCaida("su página ya no enlaza el reporte diario en Excel")
    return max(hallados)


def _celda(fila: list, i: int) -> str:
    return fold(str(fila[i] if i < len(fila) and fila[i] is not None else "")).strip()


def _empieza(filas: list[list]) -> int:
    """La fila que sigue a los títulos de la tabla de tramos."""
    for n, fila in enumerate(filas):
        if all(_celda(fila, i).startswith(titulo) for i, titulo in _COLUMNAS):
            return n + 1
    raise FuenteCaida("la hoja «Transportes» cambió de columnas")


def _tramos(filas: list[list]) -> dict[str, list[int]]:
    """Departamento → [interrumpidos, restringidos]. Los que ya volvieron a la normalidad no cuentan."""
    out: dict[str, list[int]] = {}
    for fila in filas[_empieza(filas):]:
        lugar, estado = str(fila[3] if len(fila) > 3 and fila[3] else "").split("\n")[0].strip(), _celda(fila, 5)
        if not lugar and not estado:
            continue
        if estado not in (INTERRUMPIDO, RESTRINGIDO, NORMAL):
            raise FuenteCaida(f"un tramo trae un estado desconocido: {estado[:40]!r}")
        cuenta = out.setdefault(codigo_dep(lugar), [0, 0])
        if estado != NORMAL:
            cuenta[estado == RESTRINGIDO] += 1
    return out


def _resumen(filas: list[list]) -> list[int]:
    """[interrumpidas, restringidas] según la hoja de resumen."""
    for fila in filas:
        i = next((n for n in range(len(fila)) if _celda(fila, n) == "vias terrestres"), None)
        if i is not None:
            return [n for n in fila[i + 1:i + 3] if isinstance(n, int)]
    raise FuenteCaida("la hoja «Resumen» ya no trae el total de vías terrestres")


def lee_libro(cuerpo: bytes) -> dict[str, list[int]]:
    try:
        libro = sheets(cuerpo)
        tramos, resumen = _tramos(libro["Transportes"]), _resumen(libro["Resumen"])
    except (FormatChanged, KeyError) as exc:
        raise FuenteCaida(f"el libro del reporte cambió de forma ({str(exc)[:80]})") from exc
    pais = [sum(t[n] for t in tramos.values()) for n in (0, 1)]
    if len(resumen) != 2 or abs(pais[0] - resumen[0]) + abs(pais[1] - resumen[1]) > TOLERA:
        raise FuenteCaida(f"los tramos ({pais[0]} interrumpidos, {pais[1]} restringidos) no coinciden con su resumen {resumen}")
    return tramos | {"PE": pais}


def _reporte(ctx: Contexto) -> dict:
    dia, url = ultimo_enlace(ctx.pedir("mtc-pagina.html", PAGINA).decode("utf-8", errors="replace"))
    guardado = ctx.estado.get("mtc")
    if guardado and guardado["url"] == url:
        return guardado
    if dia > ctx.ahora.astimezone(LIMA).date():
        raise FuenteCaida(f"el último reporte tiene una fecha futura: {dia.isoformat()}")
    ctx.estado["mtc"] = {"dia": dia.isoformat(), "url": url, "tramos": lee_libro(ctx.pedir("mtc-reporte.xlsx", url))}
    return ctx.estado["mtc"]


def _atraso(ctx: Contexto, hasta: datetime, dia: date) -> Optional[str]:
    return f"El último reporte es el del {dia.day:02d}/{dia.month:02d}" if horas(ctx.ahora, hasta) > MTC.max_horas else None


def vias(ctx: Contexto) -> Lectura:
    """``vias:<dep>``: tramos interrumpidos, de todos los afectados. Un departamento que el reporte no nombra tiene cero:
    el reporte es de todo el país y sus totales cuadran."""
    r = _reporte(ctx)
    dia = date.fromisoformat(r["dia"])
    hasta = datetime.combine(dia, time(0), LIMA).astimezone(UTC)
    tarde, out = _atraso(ctx, hasta, dia), []
    for codigo in ["PE", *departamentos()]:
        cerradas, a_medias = r["tramos"].get(codigo, [0, 0])
        out.append(indicador(f"vias:{codigo}", "transporte", "Vías nacionales interrumpidas", "tramos afectados", MTC,
                             dict(PERU) if codigo == "PE" else ambito(codigo), cerradas, hasta,
                             denominador=cerradas + a_medias, enlace=r["url"] if codigo == "PE" else None, atrasado=tarde))
    detalle = f"Reporte de la mañana del {dia.day:02d}/{dia.month:02d}. Solo la red vial nacional"
    return Lectura(out, hasta, None, tarde or detalle)


LECTORES: list[tuple[Fuente, Callable[[Contexto], Lectura]]] = [(MTC, vias)]
