"""Los que van al examen del precio mayorista y de las toneladas, y el programa que los corre.

Salen de la regla escrita antes de la primera nota (``docs/tablero/cadenas/pronostico.md``): el de menos pérdida entre los que cumplen sus rangos y, en los precios,
también el mejor de otra familia. Uso, desde ``python/``. Sin ``examen``, con los lunes de 2022 y 2023, que sirven de ensayo; con ``examen``, los de 2024 a 2026, que
corre una sola vez quien valida, y en otra carpeta de corridas::

    python -m enso.cadenas.pronostico_finalistas corre datos/ corridas/ precio-mayor [examen]
    python -m enso.cadenas.pronostico_finalistas juzga datos/ corridas/ precio-mayor intentos/ [examen]

Piden ``rivales/requirements.txt`` y los pesos de ``pronostico_previos.PESOS``.
"""

from __future__ import annotations

import sys
from datetime import date
from pathlib import Path
from typing import NamedTuple, Sequence

import numpy as np

from . import pronostico_banco as banco
from . import pronostico_rivales as rivales
from .pronostico_bases import BASES
from .pronostico_clasicos import CLASICOS
from .pronostico_cuestiones import pregunta
from .pronostico_panel import Tabla, Uso
from .pronostico_prueba import gana, rangos

FINALISTAS = {"precio-mayor": ("chronos-2-synth-PIC", "toto-2-P"), "ingreso": ("chronos-2-synth-P",)}
ANCHO = {"precio-mayor": banco.CORRIGE, "ingreso": banco.PROPIO}
EXAMEN = date(2024, 1, 22), date(2026, 11, 30)
#: Del protocolo de la validación: del 29 de noviembre al 23 de enero el rango de 80 % contiene 70 de cada 100 o más, o esas semanas no se publica nada.
FIN_DE_ANIO, MINIMO = ((11, 29), (1, 23)), 70


class Lunes(NamedTuple):
    uso: Uso
    previo: date
    primero: date
    ultimo: date


#: El medio año de antes se corre sin nota: sus errores dicen cuánto ensanchar los primeros rangos.
DE_ENSAYO = Lunes(Uso.ELEGIR, banco.PREVIO, banco.DESDE, banco.ULTIMO_LIBRE)
DEL_EXAMEN = Lunes(Uso.EXAMEN, EXAMEN[0] - (banco.DESDE - banco.PREVIO), *EXAMEN)


def corre(carpeta: Path, corridas: Path, grupo: str, cuando: Lunes, procesos: int = 4) -> None:
    """Las reglas simples y los finalistas, cada uno en su archivo. El que ya está no se corre otra vez."""
    todos, t = rivales.modelos(grupo), Tabla(rivales.filas(carpeta), cuando.uso)
    faltan = [m for m in (*BASES, *CLASICOS, *FINALISTAS[grupo]) if not (corridas / f"{grupo}~{m}.pkl").exists()]
    for m in faltan:
        rivales.guarda(corridas, grupo, m, banco.repite(t, {m: todos[m]}, banco.origenes(cuando.previo, cuando.ultimo), pregunta(grupo), procesos))


def en_fin_de_anio(lunes: Sequence[date]) -> np.ndarray:
    desde, hasta = FIN_DE_ANIO
    return np.array([(o.month, o.day) >= desde or (o.month, o.day) <= hasta for o in lunes])


def con_rango(corridas: Path, t: Tabla, grupo: str, cuando: Lunes) -> banco.Corrida:
    """Solo las simples y los finalistas, aunque en la carpeta haya otros. Donde uno calló va el rival."""
    c = banco.promedia(rivales.lee(corridas, grupo), "promedio-4", rivales.PROMEDIO)
    c = banco.solo(c, [*BASES, *CLASICOS, "promedio-4", *FINALISTAS[grupo]], [s for s, _ in c.pregunta.objetivos])
    c = rivales.con_rango(c, t, grupo, banco.RIVAL[grupo])
    return banco.desde(c, cuando.primero)


def juzga(carpeta: Path, corridas: Path, grupo: str, intentos: Path, cuando: Lunes) -> list[dict]:
    """De cada finalista: cuánto menos pierde que el rival, si le gana, y cuánto contuvo su rango de 80 % en fin de año."""
    t = Tabla(rivales.filas(carpeta), cuando.uso).solo_de(pregunta(grupo).objetivos)
    c = con_rango(corridas, t, grupo, cuando)
    n = banco.pon_notas(c, t)
    registro = banco.Registro(intentos, "Modelos", f"{grupo} de 5 alimentos, 1 a 4 semanas", f"finalistas, {cuando.uso.value}")
    filas = banco.resultados(c, t, banco.RIVAL[grupo], registro)
    print(banco.muestra([f for f in filas if f.modelo.endswith(ANCHO[grupo])]))
    fin = en_fin_de_anio(c.origenes)
    salen = []
    for f in (f for m in FINALISTAS[grupo] for f in filas if f.modelo == m + ANCHO[grupo]):
        medido = rangos(c, n, f.modelo)
        contuvo = 100 * float(np.nanmean(n.en80[c.modelos.index(f.modelo)][fin]))
        salen.append({"modelo": f.modelo, "ventaja": f.ventaja, "gana": gana(f, medido), "rangos": medido, "finDeAnio": contuvo, "callaEnFinDeAnio": contuvo < MINIMO})
    return salen


def main(argv: list[str]) -> int:
    argv, cuando = (argv[:-1], DEL_EXAMEN) if argv[-1:] == ["examen"] else (argv, DE_ENSAYO)
    if (argv[:1], len(argv)) not in ((["corre"], 4), (["juzga"], 5)) or argv[3] not in FINALISTAS:
        print(__doc__)
        return 2
    carpeta, corridas, grupo = Path(argv[1]), Path(argv[2]), argv[3]
    if argv[0] == "corre":
        corre(carpeta, corridas, grupo, cuando)
        return 0
    for x in juzga(carpeta, corridas, grupo, Path(argv[4]), cuando):
        print(x)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
