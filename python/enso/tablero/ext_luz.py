"""Cortes de luz que las empresas reportan a OSINERGMIN: cuántos empezaron en el último día y cuáles no dicen que volvió la luz.

Se le pide a OSINERGMIN en cada corrida (``ext_luz_directo``). Si no responde, se usa ``cortes_luz.csv``, la copia que un flujo del
equipo (``n8n/cortes-luz``) deja en la rama de solo datos ``data-cortes-luz``, y el reporte de la corrida dice por qué.

Tres cautelas de la fuente. Las empresas registran con horas de retraso, así que lo de las últimas horas puede faltar. «Sin
hora de retorno» no prueba que siga cortado: en 30 días, una de cada cuatro fallas nunca la recibió; por eso su color dura un
día. Si la hora anotada ya pasó, tampoco prueba que la luz volvió: pudo ser un pronóstico que nadie corrigió. Y los usuarios son del corte entero, no de cada lugar: no se suman.

El color es un acuerdo del equipo, no un nivel oficial. ``detalle`` es texto libre de la empresa y no se publica aquí.
"""

from __future__ import annotations

import csv
import io
from datetime import datetime
from typing import Callable, Optional

from . import ext_luz_directo, ext_ritmo
from .ext_luz_directo import ubigeo_conocido
from .ext_base import (HORAS_HECHO, LIMA, PERU, UTC, Contexto, Fuente, FuenteCaida, Lectura, ListaAtrasada, ambito, de_esta_corrida,
                       departamentos, horas, hueco, indicador)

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
    if not zonas or not all(ubigeo_conocido(u) for u in f["ubigeos"].split("; ") if u):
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


def _anuncia(c: dict, ahora: datetime) -> bool:
    """¿Su hora de retorno todavía no llega?"""
    return c["fin"] is not None and c["fin"] > ahora


def _sin_retorno(c: dict, ahora: datetime) -> bool:
    """Un corte imprevisto que anuncia una hora de retorno que no ha llegado, o del último día y sin esa hora. Al primero no se le
    pone plazo: la propia empresa dice que la luz aún no vuelve."""
    return not _programado(c) and (_anuncia(c, ahora) or c["fin"] is None and _edad(c, ahora) <= HORAS_DIA)


def color(edad: float, usuarios: Optional[int], previsto: bool) -> str:
    """Las horas solo cuentan si la empresa dice que la luz aún no vuelve (``previsto``); sin hora de retorno, pudo haber vuelto."""
    return "rojo" if previsto and edad > HORAS_ROJO or (usuarios or 0) >= USUARIOS_ROJO else "naranja"


CUANTOS, ABIERTOS = "Cortes de luz que empezaron en las últimas 24 horas", "Cortes de luz imprevistos aún sin retorno"


def _cuenta(codigo: str, cortes: list[dict], hasta: datetime, tarde: Optional[str]) -> dict:
    return indicador(f"luz-cortes:{codigo}", "transporte", CUANTOS, "cortes", LUZ,
                     ambito(codigo), len(cortes), hasta, atrasado=tarde)


def _abiertos(cortes: list[dict], hasta: datetime, tarde: Optional[str]) -> dict:
    return indicador("luz-abiertos:PE", "transporte", ABIERTOS, "cortes", LUZ, dict(PERU), len(cortes), hasta, atrasado=tarde)


def _se_lista(c: dict, ahora: datetime) -> bool:
    return _anuncia(c, ahora) or _edad(c, ahora) <= (HORAS_DIA if c["fin"] else HORAS_LISTA)


def _por_departamento(hoy: list[dict], hasta: datetime, tarde: Optional[str]) -> list[dict]:
    """Solo los departamentos que tuvieron alguno: una lista de ceros no dice nada."""
    suyos = {d: [c for c in hoy if d in c["zonas"]] for d in departamentos()}
    return [_cuenta(d, l, hasta, tarde) for d, l in suyos.items() if l]


def _vieja(ahora: datetime, hasta: datetime) -> Optional[str]:
    return f"El último corte de luz se registró el {hasta.astimezone(LIMA):%d/%m a las %H:%M}" if horas(ahora, hasta) > LUZ.max_horas else None


def _sin_cuenta(motivo: str) -> list[dict]:
    """De una tabla de hace más de un día no se sabe cuántos hubo en las últimas 24 horas: un cero diría que ninguno."""
    return [hueco(f"{familia}:PE", "transporte", nombre, "cortes", LUZ, dict(PERU), motivo) for familia, nombre in (("luz-cortes", CUANTOS), ("luz-abiertos", ABIERTOS))]


def _copia(avisos: list, hasta: datetime, que: str = "con datos") -> Optional[str]:
    """Lo que se dice en el sitio si los cortes no vinieron de la fuente, sino del último archivo del flujo."""
    return f"Copia {que} hasta el {hasta.astimezone(LIMA):%d/%m a las %H:%M}: OSINERGMIN no se pudo leer" if avisos else None


def _empezados(cuerpo: bytes, ahora: datetime) -> tuple[list[dict], datetime]:
    cortes, ultimo = tabla(cuerpo)
    return [c for c in cortes if c["inicio"] <= ahora], ultimo


def _cuentas(todos: list[dict], ahora: datetime, hasta: datetime, copia: Optional[str]) -> list[dict]:
    """De una copia se cuentan las 24 horas que terminan con ella: medidas desde ahora, una de 23 horas miraba una sola y podía dar 0."""
    hoy = [c for c in todos if _edad(c, hasta if copia else ahora) <= HORAS_DIA]
    return [_cuenta("PE", hoy, hasta, copia), _abiertos([c for c in todos if _sin_retorno(c, ahora)], hasta, copia),
            *_por_departamento(hoy, hasta, copia)]


def cortes_de_luz(ctx: Contexto) -> Lectura:
    cuerpo, avisos = ext_luz_directo.separa(ctx.pedir(CLAVE, CSV))
    todos, ultimo = _empezados(cuerpo, ctx.ahora)
    hasta = min(ultimo, ctx.ahora)
    copia, vieja = _copia(avisos, hasta), _vieja(ctx.ahora, hasta)
    if copia:  # la lista de cortes sale de la misma copia: si es vieja, tampoco es que la institución no publique
        ctx.atrasos[UNO.id] = ext_ritmo.Atraso(ext_ritmo.LECTURA, copia, None)
    if vieja:
        ctx.capas["luz"] = ListaAtrasada(hasta, copia or vieja)
        return Lectura(_sin_cuenta(copia or vieja), hasta, None, copia or vieja, avisos)
    ctx.capas["luz"] = [c for c in todos if _se_lista(c, hasta if copia else ctx.ahora)], hasta, copia
    return Lectura(_cuentas(todos, ctx.ahora, hasta, _copia(avisos, hasta, "de las 24 horas")), hasta, None,
                   copia or "Las empresas registran con retraso: los de las últimas horas pueden faltar", avisos)


def _donde(departamento: str, provincias: set[str]) -> dict:
    """La provincia, si es una sola. Un ubigeo terminado en 0000 solo dice el departamento."""
    suyas = sorted(p for p in provincias if not p.endswith("00"))
    if len(suyas) != 1:
        return ambito(departamento)
    provincia, depto = ambito(suyas[0]), ambito(departamento)["nombre"]
    return provincia if provincia["nombre"] == depto else {**provincia, "nombre": f"{provincia['nombre']} ({depto})"}


def _retorno(c: dict, ahora: datetime) -> str:
    if c["fin"]:
        return f"{'Retorno anotado' if c['fin'] <= ahora else 'Retorno previsto'}: {c['fin'].astimezone(LIMA):%d/%m %H:%M}"
    if _edad(c, ahora) > HORAS_DIA:
        return "Sin hora de retorno desde hace más de un día: la luz pudo volver sin que la empresa lo anotara"
    return "Sin hora de retorno informada"


def _nombre(c: dict, ahora: datetime) -> str:
    zona = c["lugares"].title()
    zona = zona if len(zona) <= LARGO_ZONA else f"{zona[:LARGO_ZONA].rstrip('; ')}…"
    return f"Corte {'programado' if _programado(c) else 'imprevisto'}{_CAUSAS.get(c['causa'], '')}, {c['empresa'].rstrip('.')}. Zona: {zona}{'' if zona.endswith('…') else '.'} {_retorno(c, ahora)}"


def _filas(c: dict, ahora: datetime) -> list[dict]:
    """El corte, una vez por departamento. Solo lleva color el imprevisto aún sin retorno (``_sin_retorno``)."""
    abierto, edad = _sin_retorno(c, ahora), _edad(c, ahora)
    nivel = {"rango": None, "texto": f"{max(1, int(edad))} h desde que empezó", "escala": ESCALA, "original": color(edad, c["usuarios"], c["fin"] is not None)} if abierto else None
    familia = "luz-sin-retorno" if abierto else "luz-otro"
    return [indicador(f"{familia}:{c['registro']}-{d}", "transporte", _nombre(c, ahora), "usuarios en todo el corte", UNO, _donde(d, p), c["usuarios"],
                      c["inicio"], nivel_=nivel) for d, p in sorted(c["zonas"].items())]


def uno_por_uno(ctx: Contexto) -> Lectura:
    lista, hasta, copia = de_esta_corrida(ctx, "luz", "la tabla de cortes de luz")
    return Lectura([f for c in lista for f in _filas(c, ctx.ahora)], hasta, detalle=copia or "La hora es la de inicio del corte")


LECTORES: list[tuple[Fuente, Callable[[Contexto], Lectura]]] = [(LUZ, cortes_de_luz), (UNO, uno_por_uno)]
