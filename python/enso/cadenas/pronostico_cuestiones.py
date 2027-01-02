"""Las preguntas que se responden cada lunes: de qué archivos sale cada una, quiénes pueden responderla y a quién hay que ganarle.

Lo usan la pantalla, el sello, la repetición del pasado y la competencia de cada semana. Así las cuatro hacen el mismo pronóstico con los mismos pasos: si
cada una tuviera los suyos, un día el que se publica no sería el que se examinó.
"""

from __future__ import annotations

from datetime import date, timedelta
from functools import partial
from pathlib import Path
from typing import Callable, NamedTuple, Optional, Sequence

from . import pronostico_banco as banco
from . import pronostico_consumo as consumo
from .documento import ALIMENTOS
from .pronostico_bases import BASES, Modelo, Pregunta
from .pronostico_clasicos import CLASICOS
from .pronostico_panel import DatosNoSirven, Tabla, Uso, Vista, lee
from .pronostico_rango import CAMBIOS, que_corrige
from .pronostico_rango_salto import DESDE, con_salto

ARCHIVOS = {"precio-mayor": "siea-precio-lima.csv.gz", "ingreso": "siea-ingreso.csv.gz"}


class Cuestion(NamedTuple):
    archivos: tuple[str, ...]
    pregunta: Pregunta
    lee: Callable[[Path, Uso], Tabla]
    modelos: dict[str, Modelo]
    rival: str
    medias: dict[str, tuple[str, ...]]
    #: De un alimento, por qué no se puede pronosticar ese lunes, o vacío.
    falta: Callable[[Vista, str, str], str] = Vista.atraso


def _del_mercado(grupo: str) -> Cuestion:
    """Solo las series de los cinco alimentos: el archivo trae cientos por variedad."""
    p = Pregunta(tuple((f"{grupo}.{a}", "lima-mayor") for a in ALIMENTOS))
    return Cuestion((ARCHIVOS[grupo],), p, partial(_lee, ARCHIVOS[grupo], {s for s, _ in p.objetivos}), {**BASES, **CLASICOS}, banco.RIVAL[grupo], {})


def _lee(archivo: str, series: set[str], carpeta: Path, uso: Uso) -> Tabla:
    return lee([carpeta / archivo], uso, series)


CUESTIONES = {**{g: _del_mercado(g) for g in ARCHIVOS},
              consumo.CONSUMO: Cuestion(tuple(consumo.ARCHIVOS.values()), consumo.pregunta(), consumo.tabla, {**consumo.simples(), **consumo.modelos()}, "ultimo-dia",
                                        consumo.medias(), consumo.falta)}


def pregunta(grupo: str) -> Pregunta:
    return CUESTIONES[grupo].pregunta


def tabla(carpeta: Path, grupo: str, uso: Uso) -> Tabla:
    return CUESTIONES[grupo].lee(carpeta, uso)


def faltan(vista: Vista, grupo: str) -> dict[str, str]:
    """serie → por qué ese lunes no se pronostica. Una no se lleva a las demás: solo se niega si faltan todas."""
    cual = CUESTIONES[grupo]
    motivos = {serie: motivo for serie, lugar in cual.pregunta.objetivos if (motivo := cual.falta(vista, serie, lugar))}
    if len(motivos) == len(cual.pregunta.objetivos):
        raise DatosNoSirven(next(iter(motivos.values())))
    return motivos


def _los_que_hay(t: Tabla, grupo: str, modelos: dict[str, Modelo], c: banco.Corrida) -> banco.Corrida:
    """Los lunes en que un modelo calló porque faltaba parte de los alimentos, repetidos con los otros. Si faltan todos, callado queda."""
    for origen in sorted({f.origen for f in c.fallas}):
        try:
            sin = faltan(t.vista(origen), grupo)
        except DatosNoSirven:
            continue
        c = banco.sin_los_que_faltan(c, t, origen, modelos, sin) if sin else c
    return c


def _sueltos_y_medias(t: Tabla, grupo: str, lunes: Sequence[date], nombres: Sequence[str], procesos: int) -> banco.Corrida:
    """Los modelos que hacen falta para esos nombres, y las medias que se piden."""
    cual = CUESTIONES[grupo]
    sueltos = [n.removesuffix(banco.CORRIGE).removesuffix(banco.SALTO) for n in (cual.rival, *nombres)]
    medias = {n: cual.medias[n] for n in dict.fromkeys(sueltos) if n in cual.medias}
    corren = {m: cual.modelos[m] for n in sueltos for m in medias.get(n, (n,))}
    c = _los_que_hay(t, grupo, corren, banco.repite(t, corren, lunes, cual.pregunta, procesos))
    for nombre, cuales in medias.items():
        c = banco.promedia(c, nombre, cuales)
    return c


def _con_salto(t: Tabla, grupo: str, c: banco.Corrida, nombre: str, procesos: int) -> banco.Corrida:
    """La misma corrida, con esa regla de ancho. Su ancho aprende desde su propio primer lunes, que es anterior a los de los demás. De esos, el que no tuvo respuesta
    se salta, como en su examen: un precio que falta en 2020 no deja sin pronóstico a esta semana."""
    suelto = nombre.removesuffix(banco.SALTO)
    larga = banco.con_todos(_sueltos_y_medias(t, grupo, banco.origenes(DESDE, c.origenes[-1]), [nombre], procesos))
    sale = con_salto(banco.solo(larga, [suelto], {serie for serie, _ in c.pregunta.objetivos}), t)
    return banco.une(c, banco.desde(sale._replace(fallas=[f for f in sale.fallas if f.modelo == nombre]), c.origenes[0]))


def corrida(t: Tabla, grupo: str, desde: date, hasta: date, nombres: Sequence[str], procesos: int = 1) -> banco.Corrida:
    """Esas reglas en todos los lunes del tramo y en los de antes que hagan falta: los últimos dicen cuánto se mueve cada alimento y, si un rango se corrige
    solo, los de siempre dan su ancho. Donde una no respondió va la del rival, y la falla queda contada."""
    cual, saltan = CUESTIONES[grupo], [n for n in nombres if n.endswith(banco.SALTO)]
    corrige = bool(saltan) or any(n.endswith(banco.CORRIGE) for n in nombres)
    lunes = banco.origenes(banco.PREVIO if corrige else desde - CAMBIOS * timedelta(weeks=1), hasta)
    c = banco.suple(_sueltos_y_medias(t, grupo, lunes, nombres, procesos), cual.rival)
    c = banco.une(c, que_corrige(c, t)) if corrige else c
    for nombre in saltan:
        c = _con_salto(t, grupo, c, nombre, procesos)
    return c


def responden(t: Tabla, c: banco.Corrida, grupo: str, piden: Sequence[str]) -> banco.Corrida:
    """Lo que de verdad se respondió el último lunes, que es lo que se publica o se sella: sin los alimentos que faltan y sin las reglas que callaron, aunque en la
    corrida lleven el número de otra. Si calló una de las que ``piden``, no hay respuesta."""
    sin, callaron = faltan(t.vista(c.origenes[-1]), grupo), {f.modelo: f.motivo for f in c.fallas if f.origen == c.origenes[-1]}
    if mudas := [m for m in piden if m in callaron]:
        raise DatosNoSirven(f"{grupo}, {c.origenes[-1]}: {callaron[mudas[0]]}")
    return banco.solo(c, [m for m in c.modelos if m not in callaron], [serie for serie, _ in c.pregunta.objetivos if serie not in sin])


def corridas(t: Tabla, grupo: str, origen: date, nombres: Sequence[str], procesos: int = 1, piden: Optional[Sequence[str]] = None) -> banco.Corrida:
    """Hasta hoy, y solo si hoy se puede. ``piden``: las reglas sin las que no sirve, que si no se dice son todas."""
    faltan(t.vista(origen), grupo)
    return responden(t, corrida(t, grupo, origen, origen, nombres, procesos), grupo, nombres if piden is None else piden)
