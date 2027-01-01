"""Las preguntas que se responden cada lunes: de qué archivos sale cada una, quiénes pueden responderla y a quién hay que ganarle.

Lo usan la pantalla, el sello, la repetición del pasado y la competencia de cada semana. Así las cuatro hacen el mismo pronóstico con los mismos pasos: si
cada una tuviera los suyos, un día el que se publica no sería el que se examinó.
"""

from __future__ import annotations

from datetime import date, timedelta
from functools import partial
from pathlib import Path
from typing import Callable, NamedTuple, Sequence

from . import pronostico_banco as banco
from . import pronostico_consumo as consumo
from .documento import ALIMENTOS
from .pronostico_bases import BASES, Modelo, Pregunta
from .pronostico_clasicos import CLASICOS
from .pronostico_panel import DatosNoSirven, Tabla, Uso, Vista, lee
from .pronostico_rango import CAMBIOS, que_corrige

ARCHIVOS = {"precio-mayor": "siea-precio-lima.csv.gz", "ingreso": "siea-ingreso.csv.gz"}


class Cuestion(NamedTuple):
    archivos: tuple[str, ...]
    pregunta: Pregunta
    lee: Callable[[Path, Uso], Tabla]
    modelos: dict[str, Modelo]
    rival: str
    medias: dict[str, tuple[str, ...]]


def _del_mercado(grupo: str) -> Cuestion:
    """Solo las series de los cinco alimentos: el archivo trae cientos por variedad."""
    p = Pregunta(tuple((f"{grupo}.{a}", "lima-mayor") for a in ALIMENTOS))
    return Cuestion((ARCHIVOS[grupo],), p, partial(_lee, ARCHIVOS[grupo], {s for s, _ in p.objetivos}), {**BASES, **CLASICOS}, banco.RIVAL[grupo], {})


def _lee(archivo: str, series: set[str], carpeta: Path, uso: Uso) -> Tabla:
    return lee([carpeta / archivo], uso, series)


CUESTIONES = {**{g: _del_mercado(g) for g in ARCHIVOS},
              consumo.CONSUMO: Cuestion(tuple(consumo.ARCHIVOS.values()), consumo.pregunta(), consumo.tabla, {**consumo.simples(), **consumo.modelos()}, "ultimo-dia",
                                        consumo.medias())}


def pregunta(grupo: str) -> Pregunta:
    return CUESTIONES[grupo].pregunta


def tabla(carpeta: Path, grupo: str, uso: Uso) -> Tabla:
    return CUESTIONES[grupo].lee(carpeta, uso)


def al_dia(vista: Vista, p: Pregunta) -> None:
    """Un pronóstico que parte de un precio de hace dos semanas no es de esta semana, aunque salga."""
    for serie, lugar in p.objetivos:
        if (sabido := vista.ultimo_dia(serie, lugar)) < vista.origen - timedelta(weeks=1):
            raise DatosNoSirven(f"lo último que se sabe de {serie} es del {sabido}: la fuente viene atrasada")


def _sueltos_y_medias(t: Tabla, cual: Cuestion, lunes: Sequence[date], nombres: Sequence[str], procesos: int) -> banco.Corrida:
    """Los modelos que hacen falta para esos nombres, y las medias que se piden."""
    sueltos = [n.removesuffix(banco.CORRIGE) for n in (cual.rival, *nombres)]
    medias = {n: cual.medias[n] for n in dict.fromkeys(sueltos) if n in cual.medias}
    corren = dict.fromkeys(m for n in sueltos for m in medias.get(n, (n,)))
    c = banco.repite(t, {n: cual.modelos[n] for n in corren}, lunes, cual.pregunta, procesos)
    for nombre, cuales in medias.items():
        c = banco.promedia(c, nombre, cuales)
    return c


def corrida(t: Tabla, grupo: str, desde: date, hasta: date, nombres: Sequence[str], procesos: int = 1) -> banco.Corrida:
    """Esas reglas en todos los lunes del tramo y en los de antes que hagan falta: los últimos dicen cuánto se mueve cada alimento y, si un rango se corrige
    solo, los de siempre dan su ancho. Donde una no respondió va la del rival, y la falla queda contada."""
    cual, corrige = CUESTIONES[grupo], any(n.endswith(banco.CORRIGE) for n in nombres)
    lunes = banco.origenes(banco.PREVIO if corrige else desde - CAMBIOS * timedelta(weeks=1), hasta)
    c = banco.suple(_sueltos_y_medias(t, cual, lunes, nombres, procesos), cual.rival)
    return banco.une(c, que_corrige(c, t)) if corrige else c


def responden(c: banco.Corrida, grupo: str) -> banco.Corrida:
    """La misma, si todas respondieron el último lunes. Lo que se publica o se sella no se suple."""
    if hoy := [f for f in c.fallas if f.origen == c.origenes[-1]]:
        raise DatosNoSirven(f"{grupo}, {c.origenes[-1]}: {hoy[0].motivo}")
    return c


def corridas(t: Tabla, grupo: str, origen: date, nombres: Sequence[str], procesos: int = 1) -> banco.Corrida:
    """Hasta hoy, y solo si hoy se puede: la fuente al día y todas las reglas con respuesta."""
    al_dia(t.vista(origen), CUESTIONES[grupo].pregunta)
    return responden(corrida(t, grupo, origen, origen, nombres, procesos), grupo)
