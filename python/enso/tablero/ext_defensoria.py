"""Conflictos sociales de la Defensoría del Pueblo, por departamento y mes: contexto, no una alerta.

El reporte se publica al mes siguiente, como una página HTML de 3 MB con número correlativo (el 272 es el de octubre de
2026). Su portada trae un mapa que no se actualiza: el 271 y el 272 dicen ahí lo mismo, 20 en Puno, mientras la tabla del
272 dice 18. Solo se lee la tabla ``tabla-dist-geografica``, y solo si sus filas suman el total que declara.
"""

from __future__ import annotations

import html
import re
from calendar import monthrange
from datetime import datetime, time
from typing import Callable, Optional

from .ext_base import (LIMA, PERU, UTC, Contexto, Fuente, FuenteCaida, Lectura, ambito, codigo_dep, departamentos, horas,
                       indicador)

#: El reporte de un mes sale durante el siguiente: el último dato normal tiene, como mucho, 61 días.
DEFENSORIA = Fuente("defensoria-conflictos", "Defensoría del Pueblo", "Reporte de conflictos sociales",
                    "https://www.defensoria.gob.pe/adjuntia/prevencion-de-conflictos/",
                    "Información pública (Ley N° 27806)", "reporte", 62 * 24, "social")
MESES = ("enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "setiembre", "octubre", "noviembre",
         "diciembre")
#: El reporte 272 es el de octubre de 2026.
_BASE = 272 - (2026 * 12 + 9)
_ATRAS = 3
_LIMA_PARTES = {"Lima Metropolitana": "15", "Lima Provincias": "15"}
_SIN_LUGAR = ("Multirregional", "Nacional")


def _url(mes: int) -> str:
    """La dirección del reporte de un mes (contado desde el año 0). Se sube en la carpeta del mes siguiente."""
    anio, m = divmod(mes, 12)
    anio_sube, m_sube = divmod(mes + 1, 12)
    return (f"https://www.defensoria.gob.pe/wp-content/uploads/{anio_sube}/{m_sube + 1:02d}/"
            f"RCS_{mes + _BASE}_{MESES[m]}_{anio}.html")


def _celdas(fila: str) -> list[str]:
    return [html.unescape(re.sub(r"<[^>]+>", "", c)).strip() for c in re.findall(r"<td\b[^>]*>(.*?)</td>", fila, re.S)]


def _entero(v: str) -> int:
    if not re.fullmatch(r"\d{1,4}", v):
        raise FuenteCaida(f"la tabla por departamento trae {v[:30]!r} donde va un número")
    return int(v)


def _fila(celdas: list[str]) -> tuple[str, int, int]:
    """(ámbito, total, activos). Total, activos y latentes tienen que cuadrar en cada fila."""
    if len(celdas) != 5:
        raise FuenteCaida(f"la tabla por departamento trae una fila de {len(celdas)} columnas")
    total, activos, latentes = _entero(celdas[1]), _entero(celdas[3]), _entero(celdas[4])
    if activos + latentes != total:
        raise FuenteCaida(f"{celdas[0]}: {activos} activos y {latentes} latentes no suman {total}")
    return celdas[0], total, activos


def tabla(pagina: str, mes: int) -> dict[str, list[int]]:
    """Ámbito → [total, activos], con «PE» para el país. El mes tiene que ser el que se pidió."""
    m = re.search(r'<table id="tabla-dist-geografica".*?</table>', pagina, re.S)
    if not m:
        raise FuenteCaida("el reporte ya no trae la tabla por departamento")
    if f"registrados en {MESES[mes % 12]} de {mes // 12}" not in pagina:
        raise FuenteCaida(f"el reporte no dice que sea de {MESES[mes % 12]} de {mes // 12}")
    filas = [_fila(c) for c in map(_celdas, re.findall(r"<tr\b.*?</tr>", m[0], re.S)) if c]
    *partes, pais = filas or [("", 0, 0)]
    if pais[0] != "TOTAL NACIONAL" or [sum(f[k] for f in partes) for k in (1, 2)] != list(pais[1:]):
        raise FuenteCaida("las filas de la tabla por departamento no suman su total nacional")
    return _por_codigo(partes) | {"PE": list(pais[1:])}


def _por_codigo(partes: list[tuple[str, int, int]]) -> dict[str, list[int]]:
    """Lima Metropolitana y Lima Provincias son un solo departamento."""
    out: dict[str, list[int]] = {}
    for nombre, total, activos in partes:
        codigo = nombre if nombre in _SIN_LUGAR else _LIMA_PARTES.get(nombre) or codigo_dep(nombre)
        antes = out.get(codigo, [0, 0])
        out[codigo] = [antes[0] + total, antes[1] + activos]
    return out


def _pide(ctx: Contexto, mes: int) -> Optional[dict]:
    """El reporte de un mes, o ``None`` si aún no existe (404). Otro error es de la fuente."""
    try:
        cuerpo = ctx.pedir(f"conflictos-{mes + _BASE}.html", _url(mes))
    except FuenteCaida as exc:
        if "HTTP 404" in str(exc):
            return None
        raise
    return {"mes": mes, "tabla": tabla(cuerpo.decode("utf-8", errors="replace"), mes)}


def _busca(ctx: Contexto, ultimo: int, guardado: Optional[dict]) -> Optional[dict]:
    """El reporte más nuevo: del último mes cerrado hacia atrás, sin pasar del que ya se tiene."""
    desde = guardado["mes"] if guardado else ultimo - _ATRAS
    for mes in range(ultimo, desde, -1):
        nuevo = _pide(ctx, mes)
        if nuevo:
            return nuevo
    return guardado


def _reporte(ctx: Contexto) -> tuple[dict, list[tuple[str, str]]]:
    local, guardado = ctx.ahora.astimezone(LIMA), ctx.estado.get("defensoria")
    try:
        reporte, dichos = _busca(ctx, local.year * 12 + local.month - 2, guardado), []
    except FuenteCaida as exc:
        if not guardado:
            raise
        reporte, dichos = guardado, [("tablero-fuente-caida", f"se sigue con el reporte {guardado['mes'] + _BASE}: {exc}")]
    if not reporte:
        raise FuenteCaida("no se encontró el reporte de ninguno de los últimos meses en su dirección habitual")
    ctx.estado["defensoria"] = reporte
    return reporte, dichos


def conflictos(ctx: Contexto) -> Lectura:
    reporte, dichos = _reporte(ctx)
    anio, m = divmod(reporte["mes"], 12)
    hasta = datetime.combine(datetime(anio, m + 1, monthrange(anio, m + 1)[1]), time(23, 59, 59), LIMA).astimezone(UTC)
    cuando = f"{MESES[m]} de {anio}"
    tarde = f"El último reporte encontrado es el de {cuando}" if horas(ctx.ahora, hasta) > DEFENSORIA.max_horas else None
    filas, out = reporte["tabla"], []
    for codigo in ["PE", *departamentos()]:
        # La tabla suma el total nacional: un departamento sin fila no tiene conflictos registrados ese mes.
        total, activos = filas.get(codigo, [0, 0])
        donde = dict(PERU) if codigo == "PE" else ambito(codigo)
        for id_, nombre, valor, den in (("conflictos", "Conflictos sociales", total, None),
                                        ("conflictos-activos", "Conflictos sociales activos", activos, total)):
            out.append(indicador(f"{id_}:{codigo}", "social", f"{nombre}, {cuando}", "conflictos", DEFENSORIA, donde, valor,
                                 hasta, denominador=den, enlace=_url(reporte["mes"]) if codigo == "PE" else None, atrasado=tarde))
    varios = sum(filas.get(k, [0])[0] for k in _SIN_LUGAR)
    detalle = f"Reporte {reporte['mes'] + _BASE}. {varios} conflictos abarcan varios departamentos y solo cuentan en el total"
    return Lectura(out, hasta, None, tarde or detalle, dichos)


LECTORES: list[tuple[Fuente, Callable[[Contexto], Lectura]]] = [(DEFENSORIA, conflictos)]
