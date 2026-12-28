"""Carreteras nacionales interrumpidas o restringidas: el reporte de cada mañana del centro de emergencias del MTC.

El MTC sube un libro de Excel al día. La hoja ``Transportes`` trae una fila por tramo afectado y la hoja ``Resumen``, los
totales: solo se publica si las dos coinciden. Cubre la red vial nacional: una vía regional o vecinal cortada no figura.
Reemplazó al registro a mano: la SUTRAN responde 403 a la lectura automática (``docs/tablero/externo.md``).

De cada tramo interrumpido se dicen además la fecha del hecho, la provincia, la vía y qué pasó. El libro trae nombres y
teléfonos del personal de cada obra: esas columnas no se leen.
"""

from __future__ import annotations

import re
from datetime import date, datetime, time, timedelta
from typing import Callable, Optional

from ..cenepred_escenario import sheets
from ..feeds import FormatChanged
from ..textnorm import fold
from .ext_base import (HORAS_HECHO, LIMA, PERU, UTC, Contexto, Fuente, FuenteCaida, Lectura, ListaAtrasada, ambito, codigo_dep, departamentos,
                       de_esta_corrida, horas, indicador)

PAGINA = "https://www.gob.pe/institucion/mtc/informes-publicaciones/2826745-reportes-diarios-diurnos"
#: Sale cada mañana, también los domingos y feriados. Con 36 horas ya faltó uno.
MTC = Fuente("mtc-vias", "MTC, centro de emergencias", "Reporte diario de vías nacionales", PAGINA,
             "Información pública (Ley N° 27806)", "reporte", 36, "transporte")
TRAMOS = Fuente("mtc-tramos", MTC.institucion, "Vías nacionales interrumpidas, una por una", PAGINA, MTC.licencia, "reporte",
                HORAS_HECHO, "transporte")
_ENLACE = re.compile(r"https://cdn\.www\.gob\.pe/uploads/document/file/\d+/[\w-]*?-(\d\d)-(\d\d)-(\d\d)-[\w-]*\.xlsx")
#: Todas las columnas de ``Transportes`` que se leen: (posición, cómo empieza su título). Si el MTC mueve una, no se publica nada
#: del libro: a su lado están las de nombres y teléfonos.
_COLUMNAS = ((0, "n°"), (1, "ver mapa"), (2, "fecha"), (3, "departamento"), (4, "afectacion"), (5, "estado"), (7, "evento"))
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


def _texto(fila: list, i: int) -> str:
    return str(fila[i] if i < len(fila) and fila[i] is not None else "").strip()


def _dia(serial: str) -> Optional[date]:
    """La fecha del hecho: el libro la guarda como número de días de Excel. ``None`` si no se lee."""
    if not re.fullmatch(r"4\d{4}(\.\d+)?", serial):
        return None
    return date(1899, 12, 30) + timedelta(days=int(float(serial)))


def _codigo(fila: list) -> str:
    """El código del tramo, solo con lo que el contrato admite en un ``id``: uno raro haría rechazar el documento entero."""
    return re.sub(r"[^A-Za-z0-9_.-]+", "-", _texto(fila, 1) or _texto(fila, 0)).strip("-") or "sin-codigo"


def _cortado(fila: list) -> dict:
    """Un tramo interrumpido: qué vía, dónde, desde cuándo y por qué. Lo que falte se dice; no tumba el conteo."""
    dep, _, resto = _texto(fila, 3).partition("\n")
    via = re.search(r"PE-\w+(?: \(([^)]+)\))?", _texto(fila, 4))
    que = _texto(fila, 7).split("\n")[0].split(" - ")[-1].strip()
    dia = _dia(_texto(fila, 2))
    return {"id": _codigo(fila), "dep": codigo_dep(dep.strip()), "lugar": re.sub(r"\s*/\s*", ", ", resto.strip()),
            "dia": dia.isoformat() if dia else None, "via": (via[1] or via[0]) if via else "Vía nacional", "que": que[:80] or "no dice qué ocurrió"}


def _cortados(filas: list[list]) -> list[dict]:
    return [_cortado(f) for f in filas[_empieza(filas):] if _celda(f, 5) == INTERRUMPIDO]


def _resumen(filas: list[list]) -> list[int]:
    """[interrumpidas, restringidas] según la hoja de resumen."""
    for fila in filas:
        i = next((n for n in range(len(fila)) if _celda(fila, n) == "vias terrestres"), None)
        if i is not None:
            return [n for n in fila[i + 1:i + 3] if isinstance(n, int)]
    raise FuenteCaida("la hoja «Resumen» ya no trae el total de vías terrestres")


def lee_libro(cuerpo: bytes) -> tuple[dict[str, list[int]], list[dict]]:
    try:
        libro = sheets(cuerpo)
        tramos, resumen = _tramos(libro["Transportes"]), _resumen(libro["Resumen"])
        cortados = _cortados(libro["Transportes"])
    except (FormatChanged, KeyError) as exc:
        raise FuenteCaida(f"el libro del reporte cambió de forma ({str(exc)[:80]})") from exc
    pais = [sum(t[n] for t in tramos.values()) for n in (0, 1)]
    if len(resumen) != 2 or abs(pais[0] - resumen[0]) + abs(pais[1] - resumen[1]) > TOLERA:
        raise FuenteCaida(f"los tramos ({pais[0]} interrumpidos, {pais[1]} restringidos) no coinciden con su resumen {resumen}")
    return tramos | {"PE": pais}, cortados


def _reporte(ctx: Contexto) -> dict:
    dia, url = ultimo_enlace(ctx.pedir("mtc-pagina.html", PAGINA).decode("utf-8", errors="replace"))
    guardado = ctx.estado.get("mtc")
    if guardado and guardado["url"] == url and "cortados" in guardado:
        return guardado
    if dia > ctx.ahora.astimezone(LIMA).date():
        raise FuenteCaida(f"el último reporte tiene una fecha futura: {dia.isoformat()}")
    tramos, cortados = lee_libro(ctx.pedir("mtc-reporte.xlsx", url))
    ctx.estado["mtc"] = {"dia": dia.isoformat(), "url": url, "tramos": tramos, "cortados": cortados}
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
    ctx.capas["mtc"] = ListaAtrasada(hasta, tarde) if tarde else (r, hasta)
    detalle = f"Reporte de la mañana del {dia.day:02d}/{dia.month:02d}. Solo la red vial nacional"
    return Lectura(out, hasta, None, tarde or detalle)


#: Un hecho más viejo que ``HORAS_HECHO`` haría rechazar el documento entero, con los avisos de todas las fuentes.
UN_ANIO = timedelta(days=365)


def _desde(dia: Optional[str], hasta: datetime) -> tuple[datetime, str]:
    """(la hora del hecho, lo que hay que decir de ella). Sin fecha legible va la del reporte. Una de hace más de un año queda
    en un año, y una futura, en la del reporte: en las dos el texto da la que escribió el MTC."""
    if not dia:
        return hasta, " (sin fecha del hecho)"
    escrita = date.fromisoformat(dia)
    desde = datetime.combine(escrita, time(0), LIMA).astimezone(UTC)
    creible = min(max(desde, hasta - UN_ANIO), hasta)
    return creible, "" if creible == desde else f" (el reporte dice que desde el {escrita:%d/%m/%Y})"


def _tramo(id_: str, c: dict, url: str, hasta: datetime) -> dict:
    """Un tramo sin fecha creíble se lista igual y lo dice: cortarlo de la lista sería peor."""
    desde, nota = _desde(c["dia"], hasta)
    nombre = f"{c['via']}, interrumpida en {c['lugar']}: {c['que'].lower()}{nota}"
    return indicador(id_, "transporte", nombre, "tramo", TRAMOS, ambito(c["dep"]), None, desde, enlace=url)


def uno_por_uno(ctx: Contexto) -> Lectura:
    """Si el libro repite un código, el segundo tramo lleva «-2»: el contrato pide que cada ``id`` sea único."""
    r, hasta = de_esta_corrida(ctx, "mtc", "el reporte de vías")
    veces: dict[str, int] = {}
    out = []
    for c in r["cortados"]:
        veces[c["id"]] = n = veces.get(c["id"], 0) + 1
        out.append(_tramo(f"tramo:{c['id']}{f'-{n}' if n > 1 else ''}", c, r["url"], hasta))
    return Lectura(out, hasta, detalle="La fecha es la del hecho")


LECTORES: list[tuple[Fuente, Callable[[Contexto], Lectura]]] = [(MTC, vias), (TRAMOS, uno_por_uno)]
