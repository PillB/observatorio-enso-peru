"""Los modelos contra las reglas simples, en el precio mayorista y en las toneladas, los 104 lunes de 2022 y 2023.

    python -m enso.cadenas.pronostico_rivales corre datos/ corridas/ precio-mayor arboles-PI arboles-PIC   # un modelo lento se corre aparte
    python -m enso.cadenas.pronostico_rivales compara datos/ corridas/ precio-mayor intentos/              # pone nota a todo lo corrido y lo anota

Qué modelos y qué datos: ``docs/tablero/cadenas/pronostico.md``, escrito antes de la primera nota. Aquí no se elige con el examen: la tabla no lo lee.
"""

from __future__ import annotations

import pickle
import sys
from functools import partial
from pathlib import Path
from typing import NamedTuple, Sequence

import numpy as np

from . import pronostico_banco as banco
from .pronostico_arboles import arboles
from .pronostico_bases import BASES, Modelo
from .pronostico_causas import CAUSAS, CON_ESTACIONES, filas_de
from .pronostico_clasicos import CLASICOS
from .pronostico_cuestiones import ARCHIVOS, pregunta
from .pronostico_lineal import lineal
from .pronostico_notas import Ventaja, ventaja
from .pronostico_panel import Tabla, Uso, solo
from .pronostico_previos import PREVIOS
from .pronostico_prueba import gana, rangos
from .pronostico_rango import que_corrige, que_corrige_lo_propio
from .pronostico_red import red
from .pronostico_var import var

#: Con qué datos. El último es ``PIC`` con la lluvia de estaciones, que termina en 2025: no puede ir al examen, solo informa.
JUEGOS = {"P": ("P", ()), "PI": ("PI", ()), "PIC": ("PIC", CAUSAS), "ESTACIONES": ("PIC", CON_ESTACIONES)}
PROMEDIO = ("ultimo", "estacional", "ets", "arima")
PROPIOS = {"lineal": lineal, "var": partial(var, sigue=True), "arboles": arboles, "red": red}


def _series(ruta: Path) -> set[str]:
    """Una por alimento. Las que llevan dos puntos son variedades, y ya están dentro de la suya."""
    import csv
    import gzip

    with gzip.open(ruta, "rt", encoding="utf-8", newline="") as f:
        return {x["serie"] for x in csv.DictReader(f) if x["serie"].count(".") == 1}


def filas(carpeta: Path) -> list[tuple]:
    """Todos los alimentos, sus precios y toneladas, y las tres causas."""
    return [*(f for archivo in ARCHIVOS.values() for f in solo(carpeta / archivo, _series(carpeta / archivo))), *filas_de(carpeta)]


def tabla(carpeta: Path) -> Tabla:
    return Tabla(filas(carpeta), Uso.ELEGIR)


def modelos() -> dict[str, Modelo]:
    return {**BASES, **CLASICOS, **{f"{n}-{j}": de(*con) for n, de in {**PROPIOS, **PREVIOS}.items() for j, con in JUEGOS.items()}}


# --- Correr ----------------------------------------------------------------------------------------------------------------

def corre(carpeta: Path, corridas: Path, grupo: str, nombres: Sequence[str], procesos: int = 4) -> None:
    """Cada modelo en su archivo: si algo se detiene, lo hecho queda."""
    t, todos = tabla(carpeta), modelos()
    for nombre in nombres or todos:
        c = banco.repite(t, {nombre: todos[nombre]}, banco.origenes(), pregunta(grupo), procesos)
        guarda(corridas, grupo, nombre, c)


def guarda(corridas: Path, grupo: str, nombre: str, c: banco.Corrida) -> None:
    corridas.mkdir(parents=True, exist_ok=True)
    (corridas / f"{grupo}~{nombre}.pkl").write_bytes(pickle.dumps(c))
    print(f"{grupo} {nombre}: {len(c.fallas)} lunes sin respuesta", *{f.motivo for f in c.fallas[:3]})


def lee(corridas: Path, grupo: str) -> banco.Corrida:
    """Todo lo corrido de un grupo."""
    return banco.une(*(pickle.loads(r.read_bytes()) for r in sorted(corridas.glob(f"{grupo}~*.pkl"))))  # noqa: S301 (las escribió ``guarda``)


def junta(corridas: Path, grupo: str) -> banco.Corrida:
    """Y los promedios que se puedan sacar."""
    c = lee(corridas, grupo)
    for nombre, cuales in medias(list(c.modelos)).items():
        c = banco.promedia(c, nombre, cuales)
    return c


def medias(hechos: Sequence[str]) -> dict[str, tuple[str, ...]]:
    """``promedio-4`` y, por cada juego, la ``junta``: los propios que corrieron con ese juego y ``promedio-4``, con el mismo peso."""
    sale = {"promedio-4": PROMEDIO}
    for j in JUEGOS:
        suyos = tuple(m for m in hechos if m.endswith(f"-{j}"))
        sale.update({f"junta-{j}": (*suyos, "promedio-4")} if suyos else {})
    return sale


# --- Comparar --------------------------------------------------------------------------------------------------------------

class Aporte(NamedTuple):
    """Cuánta pérdida menos tiene un modelo con más indicadores que él mismo sin ellos."""

    modelo: str
    con: str
    sin: str
    ventaja: Ventaja


def con_rango(c: banco.Corrida, t: Tabla, grupo: str, suple: str) -> banco.Corrida:
    """Donde uno calló va ``suple``. Los precios, con un ancho para todos; las toneladas, con uno por alimento. Solo lunes con nota."""
    corrige = que_corrige if grupo == "precio-mayor" else que_corrige_lo_propio
    return banco.desde(corrige(banco.suple(c, suple), t))


def aportes(c: banco.Corrida, n: banco.Notas) -> list[Aporte]:
    """Las toneladas en el precio o el precio en las toneladas (PI contra P), y las tres causas (PIC contra PI, y con la otra lluvia)."""
    lunes, salen = dict(zip(c.modelos, banco.por_lunes(n.perdida))), []
    for con, sin in (("PI", "P"), ("PIC", "PI"), ("ESTACIONES", "PI")):
        for m in c.modelos:
            familia, _, cola = m.partition(f"-{con}+")
            if cola and f"{familia}-{sin}+{cola}" in lunes:
                salen.append(Aporte(familia, con, sin, ventaja(lunes[m], lunes[f"{familia}-{sin}+{cola}"])))
    return salen


def compara(carpeta: Path, corridas: Path, grupo: str, intentos: Path) -> None:
    t = tabla(carpeta).solo_de(pregunta(grupo).objetivos)  # poner notas no mira los demás alimentos
    c = con_rango(junta(corridas, grupo), t, grupo, banco.RIVAL[grupo])
    n = banco.pon_notas(c, t)
    sufijo = banco.CORRIGE if grupo == "precio-mayor" else banco.PROPIO
    simples = [m + sufijo for m in (*BASES, *CLASICOS, "promedio-4") if m + sufijo in c.modelos]
    pierde = dict(zip(c.modelos, np.nanmean(n.perdida, axis=(1, 2, 3))))
    mejor = min(simples, key=pierde.__getitem__)
    registro = banco.Registro(intentos, "Modelos", f"{grupo} de 5 alimentos, 1 a 4 semanas", "lista cerrada en pronostico.md, con causas y calendario")
    filas = banco.resultados(c, t, mejor, registro)
    print(banco.muestra(filas))
    for f in filas:
        medido = rangos(c, n, f.modelo)
        print(f"{f.modelo:24s} {'GANA' if gana(f, medido) else '    '} {'cumple' if medido['cumple'] else 'no cumple'} {medido['juntos']} {medido['cada']}")
    for a in aportes(c, n):
        print(f"{a.modelo:8s} {a.con} contra {a.sin}: {100 * a.ventaja.valor:+.1f} % [{100 * a.ventaja.li95:+.1f}, {100 * a.ventaja.ls95:+.1f}]")


def main(argv: list[str]) -> int:
    if len(argv) < 4 or argv[0] not in ("corre", "compara") or argv[3] not in ARCHIVOS:
        print(__doc__)
        return 2
    carpeta, corridas, grupo = Path(argv[1]), Path(argv[2]), argv[3]
    if argv[0] == "corre":
        corre(carpeta, corridas, grupo, argv[4:])
    else:
        compara(carpeta, corridas, grupo, Path(argv[4]))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
