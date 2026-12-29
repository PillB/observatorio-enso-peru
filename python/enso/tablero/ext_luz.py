"""Cortes de luz que las empresas reportan a OSINERGMIN: cuántos empezaron en el último día y cuáles no dicen que volvió la luz.

Se le pide a OSINERGMIN en cada corrida (``ext_luz_directo``). Si no responde, se usa ``cortes_luz.csv``, la copia que un flujo del
equipo (``n8n/cortes-luz``) deja en la rama de solo datos ``data-cortes-luz``, y el reporte de la corrida dice por qué.

Tres cautelas de la fuente. Las empresas registran con horas de retraso, así que lo de las últimas horas puede faltar. «Sin
hora de retorno» no prueba que siga cortado: en 30 días, una de cada cuatro fallas nunca la recibió; por eso el color dura un
día. Y los usuarios son del corte entero, no de cada lugar: no se suman.

El color es un acuerdo del equipo, no un nivel oficial. ``detalle`` es texto libre de la empresa y no se publica aquí.
"""

from __future__ import annotations

import csv
import io
from datetime import datetime
from typing import Callable, Optional

from . import ext_luz_directo
from .ext_base import (HORAS_HECHO, LIMA, PERU, UTC, Contexto, Fuente, FuenteCaida, Lectura, ListaAtrasada, ambito, de_esta_corrida,
                       departamentos, horas, indicador)

CSV = "https://raw.githubusercontent.com/PillB/observatorio-enso-peru/data-cortes-luz/cortes_luz.csv"
CLAVE = "cortes-luz.csv"
PAGINA = "https://gisem.osinergmin.gob.pe/InterrupcionesxSE/"
LUZ = Fuente("osinergmin-luz", "OSINERGMIN", "Cortes de luz que reportan las empresas eléctricas", PAGINA,
             "Información pública (Ley N° 27806)", "reporte", 24, "transporte")
UNO = Fuente("osinergmin-cortes", LUZ.institucion, "Cortes de luz, uno por uno", PAGINA, LUZ.licencia, "reporte", HORAS_HECHO, "transporte")

_COLUMNAS = {"registro", "inicio", "fin", "lugares", "ubigeos", "empresa", "motivo", "causa", "usuarios", "registrado", "repetido_de", "retirado"}
#: Horas en que un corte cuenta como de hoy, y en que uno sin hora de retorno lleva color.
HORAS_DIA = 24
#: Horas que se sigue listando, ya sin color, uno del que nunca se anotó el retorno.
HORAS_LISTA = 72
#: Horas con un retorno previsto que aún no llega, o usuarios, desde los que va en rojo. En 30 días, 1 de cada 20 cortes pasó de 42 000 usuarios.
HORAS_ROJO, USUARIOS_ROJO = 8, 50_000
ESCALA = "Acuerdo del equipo: horas sin hora de retorno y usuarios del corte"
LARGO_ZONA = 90
_CAUSAS = {"Fenómenos naturales": " por fenómenos naturales", "Internas": " por una causa interna de la empresa", "Terceros": " por terceros",
           "Otros suministradores": " por otra empresa eléctrica"}


def _hora(texto: str) -> datetime:
    try:
        return datetime.strptime(texto, "%Y-%m-%d %H:%M:%S").replace(tzinfo=LIMA).astimezone(UTC)
    except ValueError as exc:
        raise FuenteCaida(f"una hora de la tabla de cortes de luz no se lee: {texto[:30]!r}") from exc


def _corte(f: dict) -> dict:
    """Una fila con sus horas leídas y sus lugares por departamento."""
    zonas: dict[str, set[str]] = {}
    for u in filter(None, f["ubigeos"].split("; ")):
        zonas.setdefault(u[:2], set()).add(u[:4])
    if not zonas or not set(zonas) <= set(departamentos()):
        raise FuenteCaida(f"un corte de luz trae un ubigeo desconocido: {f['ubigeos'][:30]!r}")
    return {**f, "inicio": _hora(f["inicio"]), "fin": _hora(f["fin"]) if f["fin"] else None, "zonas": zonas,
            "usuarios": int(f["usuarios"]) if f["usuarios"].isdigit() else None}


def _leidas(cuerpo: bytes) -> list[dict]:
    """Las filas del archivo, si llegó entero y con las columnas de siempre."""
    lector = csv.DictReader(io.StringIO(cuerpo.decode("utf-8-sig", errors="replace")))
    faltan = _COLUMNAS - set(lector.fieldnames or [])
    if faltan:
        raise FuenteCaida(f"la tabla de cortes de luz ya no trae {sorted(faltan)[:3]}")
    filas = list(lector)
    if not filas:
        raise FuenteCaida("la tabla de cortes de luz llegó vacía")
    if any(None in f or None in f.values() for f in filas):
        raise FuenteCaida("la tabla de cortes de luz llegó cortada")
    return filas


def tabla(cuerpo: bytes) -> tuple[list[dict], datetime]:
    """(los cortes, sin los repetidos ni los que la fuente retiró; cuándo se registró el último)."""
    filas = _leidas(cuerpo)
    validas = {f["registro"]: f for f in filas if not f["repetido_de"] and f["retirado"] != "si"}
    return [_corte(f) for f in validas.values()], max(_hora(f["registrado"]) for f in filas)


def _programado(c: dict) -> bool:
    return c["motivo"] == "Programado"


def _edad(c: dict, ahora: datetime) -> float:
    return horas(ahora, c["inicio"])


def _sin_retorno(c: dict, ahora: datetime) -> bool:
    """Un corte imprevisto del último día del que no se anotó que volvió la luz, o que anuncia una hora que no ha llegado."""
    return not _programado(c) and _edad(c, ahora) <= HORAS_DIA and (c["fin"] is None or c["fin"] > ahora)


def color(edad: float, usuarios: Optional[int], previsto: bool) -> str:
    """Las horas solo cuentan si la empresa dice que la luz aún no vuelve (``previsto``); sin hora de retorno, pudo haber vuelto."""
    return "rojo" if previsto and edad > HORAS_ROJO or (usuarios or 0) >= USUARIOS_ROJO else "naranja"


def _cuenta(codigo: str, cortes: list[dict], hasta: datetime, tarde: Optional[str]) -> dict:
    return indicador(f"luz-cortes:{codigo}", "transporte", "Cortes de luz que empezaron en las últimas 24 horas", "cortes", LUZ,
                     ambito(codigo), len(cortes), hasta, atrasado=tarde)


def _hace(c: dict, ahora: datetime, tope: int) -> bool:
    return 0 <= _edad(c, ahora) <= tope


def _se_lista(c: dict, ahora: datetime) -> bool:
    return _hace(c, ahora, HORAS_DIA) or c["fin"] is None and _hace(c, ahora, HORAS_LISTA)


def _por_departamento(hoy: list[dict], hasta: datetime, tarde: Optional[str]) -> list[dict]:
    """Solo los departamentos que tuvieron alguno: una lista de ceros no dice nada."""
    suyos = {d: [c for c in hoy if d in c["zonas"]] for d in departamentos()}
    return [_cuenta(d, l, hasta, tarde) for d, l in suyos.items() if l]


def cortes_de_luz(ctx: Contexto) -> Lectura:
    cuerpo, avisos = ext_luz_directo.separa(ctx.pedir(CLAVE, CSV))
    todos, ultimo = tabla(cuerpo)
    hasta = min(ultimo, ctx.ahora)
    tarde = f"El último corte de luz se registró el {hasta.astimezone(LIMA):%d/%m a las %H:%M}" if horas(ctx.ahora, hasta) > LUZ.max_horas else None
    hoy = [c for c in todos if _hace(c, ctx.ahora, HORAS_DIA)]
    abiertos = [c for c in hoy if _sin_retorno(c, ctx.ahora)]
    out = [_cuenta("PE", hoy, hasta, tarde),
           indicador("luz-abiertos:PE", "transporte", "Cortes de luz imprevistos sin hora de retorno", "cortes de las últimas 24 horas", LUZ,
                     dict(PERU), len(abiertos), hasta, denominador=len(hoy), atrasado=tarde),
           *_por_departamento(hoy, hasta, tarde)]
    lista = [c for c in todos if _se_lista(c, ctx.ahora)]
    ctx.capas["luz"] = ListaAtrasada(hasta, tarde) if tarde else (lista, hasta)
    return Lectura(out, hasta, None, tarde or "Las empresas registran con retraso: los de las últimas horas pueden faltar", avisos)


def _donde(departamento: str, provincias: set[str]) -> dict:
    """La provincia, si es una sola. Un ubigeo terminado en 0000 solo dice el departamento."""
    suyas = sorted(p for p in provincias if not p.endswith("00"))
    if len(suyas) != 1:
        return ambito(departamento)
    provincia, depto = ambito(suyas[0]), ambito(departamento)["nombre"]
    return provincia if provincia["nombre"] == depto else {**provincia, "nombre": f"{provincia['nombre']} ({depto})"}


def _retorno(c: dict, ahora: datetime) -> str:
    if c["fin"]:
        return f"{'Volvió' if c['fin'] <= ahora else 'Retorno previsto'}: {c['fin'].astimezone(LIMA):%d/%m %H:%M}"
    if _edad(c, ahora) > HORAS_DIA:
        return "Sin hora de retorno desde hace más de un día: la luz pudo volver sin que la empresa lo anotara"
    return "Sin hora de retorno informada"


def _nombre(c: dict, ahora: datetime) -> str:
    zona = c["lugares"].title()
    zona = zona if len(zona) <= LARGO_ZONA else f"{zona[:LARGO_ZONA].rstrip('; ')}…"
    return f"Corte {'programado' if _programado(c) else 'imprevisto'}{_CAUSAS.get(c['causa'], '')}, {c['empresa'].rstrip('.')}. Zona: {zona}{'' if zona.endswith('…') else '.'} {_retorno(c, ahora)}"


def _filas(c: dict, ahora: datetime) -> list[dict]:
    """El corte, una vez por departamento. Solo lleva color el imprevisto del último día sin hora de retorno."""
    abierto, edad = _sin_retorno(c, ahora), _edad(c, ahora)
    nivel = {"rango": None, "texto": f"{max(1, int(edad))} h desde que empezó", "escala": ESCALA, "original": color(edad, c["usuarios"], c["fin"] is not None)} if abierto else None
    familia = "luz-sin-retorno" if abierto else "luz-otro"
    return [indicador(f"{familia}:{c['registro']}-{d}", "transporte", _nombre(c, ahora), "usuarios en todo el corte", UNO, _donde(d, p), c["usuarios"],
                      c["inicio"], nivel_=nivel) for d, p in sorted(c["zonas"].items())]


def uno_por_uno(ctx: Contexto) -> Lectura:
    lista, hasta = de_esta_corrida(ctx, "luz", "la tabla de cortes de luz")
    return Lectura([f for c in lista for f in _filas(c, ctx.ahora)], hasta, detalle="La hora es la de inicio del corte")


LECTORES: list[tuple[Fuente, Callable[[Contexto], Lectura]]] = [(LUZ, cortes_de_luz), (UNO, uno_por_uno)]
