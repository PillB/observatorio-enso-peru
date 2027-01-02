"""Cuánto ayuda cada señal a pronosticar lo que cuesta comer en un departamento: el mayorista de Lima, la lluvia, los cierres de su camino a Lima y el diésel.

La receta, escrita antes de la primera nota, está en ``docs/tablero/cadenas/pronostico-senales.md``. Solo informa: los modelos que se publican no miran las tres últimas.

    python -m enso.cadenas.pronostico_canasta_senales CARPETA INTENTOS
    python -m enso.cadenas.pronostico_canasta_senales antes CARPETA 3 5 7   # cuánto ruido lleva el testigo
"""

from __future__ import annotations

import csv
import sys
from datetime import date
from functools import partial
from pathlib import Path
from typing import Iterable, Sequence

import numpy as np

from . import pronostico_banco as banco
from . import pronostico_canasta as canasta
from .pronostico_bases import Modelo
from .pronostico_causas import LLUVIA, LLUVIAS, RUTAS, Partes, cortes, diesel, lluvia
from .pronostico_panel import Tabla, Uso, _filas
from .pronostico_rango import que_corrige_lo_propio
from .pronostico_senales import CAUSA, FINO, SEMILLAS, SORTEO, TESTIGO, Ayuda, ayuda, dice_ayudas, encendida, mejora, testigo, testigos

FAMILIAS = {"lineal": canasta._lineal, "arboles": canasta._arboles}
MAYORISTA = "mayorista"
CAUSAS = {"lluvia": LLUVIA, "cortes": "causa.cortes", "diesel": "causa.diesel", **{t: CAUSA[t].serie for t in SORTEO}}
#: Como ``pronostico_senales.RUIDO``: para que ``lineal`` mejore cerca de 4 y de 2 % en los lunes de 2021.
RUIDO = {TESTIGO: 1.9, FINO: 2.5}
#: Lima y el Callao no tienen camino a Lima. Loreto tampoco, y eso lo dice el archivo de rutas.
SIN_CAMINO = ("07", "15")


# --- De la provincia al departamento ---------------------------------------------------------------------------------------

def _provincias(carpeta: Path) -> Partes:
    """departamento → todas sus provincias, con el mismo peso: la lluvia que cae en él."""
    hay = {lugar for _, lugar, *_ in _filas(carpeta / LLUVIAS[LLUVIA], lambda *_: True)}
    suyas = {d: sorted(p for p in hay if p[:2] == d) for d in canasta.pesos()}
    return {d: {p: 1 / len(ps) for p in ps} for d, ps in suyas.items()}


def _capitales(carpeta: Path) -> Partes:
    """departamento → su capital, que es la provincia 01, si tiene ruta a Lima."""
    with open(carpeta / RUTAS, encoding="utf-8", newline="") as f:
        con_ruta = {x["origen"] for x in csv.DictReader(f)}
    return {d: {f"{d}01": 1.0} for d in canasta.pesos() if f"{d}01" in con_ruta and d not in SIN_CAMINO}


def causas(carpeta: Path) -> list[tuple]:
    """Una serie por departamento. El diésel es el mismo para todos, y de los cierres no hay serie donde no hay camino."""
    un_diesel = [(serie, d, *resto) for serie, _, *resto in diesel(carpeta) for d in canasta.pesos()]
    return [*lluvia(carpeta, _provincias(carpeta)), *cortes(carpeta, _capitales(carpeta)), *un_diesel]


def _lo_que_viene(y: np.ndarray) -> np.ndarray:
    """La respuesta de esta pregunta está cuatro semanas después, en la misma serie."""
    return np.concatenate([np.log(y[canasta.MES:] / 100), np.full(canasta.MES, np.nan)])


def _los_19() -> dict[tuple[str, str], str]:
    return {o: o[1] for o in canasta.pregunta().objetivos}


def tabla(carpeta: Path, uso: Uso = Uso.ELEGIR) -> Tabla:
    filas = [*canasta.filas(carpeta, uso), *causas(carpeta)]
    return Tabla([*filas, *testigos(Tabla(filas, uso), _los_19(), _lo_que_viene, RUIDO)], uso)


# --- Con y sin cada una ----------------------------------------------------------------------------------------------------

def modelos() -> dict[str, Modelo]:
    """Cada familia como va al examen, sin el mayorista, y con cada causa encima."""
    return {**{f"{f}{cual}": partial(de, con) for f, de in FAMILIAS.items() for con, cual in ((True, ""), (False, canasta.SIN))},
            **{f"{f}-{c}": partial(de, True, causas=(serie,)) for f, de in FAMILIAS.items() for c, serie in CAUSAS.items()}}


def encendidas(t: Tabla, senal: str, lunes: Sequence[date]) -> np.ndarray:
    """(lunes, departamento). Del mayorista, cuánto empuja: lo que está hoy sobre su mes, pesando lo que se gasta en cada alimento."""
    vistas = [t.vista(o) for o in lunes]
    if senal == MAYORISTA:
        k = canasta.RASGOS.index(MAYORISTA)
        return np.array([[encendida(y) for y in (m.x[..., k] * m.mueve)] for m in map(canasta.mira, vistas)])
    ds = sorted(canasta.pesos())
    return np.array([[(CAUSAS[senal], d) in v.claves and encendida(v.de(CAUSAS[senal], d)) for d in ds] for v in vistas])


def ayudas(t: Tabla, c: banco.Corrida, n: banco.Notas) -> list[Ayuda]:
    pierde = {m.removesuffix(banco.PROPIO): n.perdida[k] for k, m in enumerate(c.modelos)}
    con_sin = {MAYORISTA: ("", canasta.SIN), **{s: (f"-{s}", "") for s in CAUSAS}}
    prendida = {s: encendidas(t, s, c.origenes) for s in con_sin}
    return [ayuda(pierde[f"{f}{con}"], pierde[f"{f}{sin}"], prendida[s], f, s) for s, (con, sin) in con_sin.items() for f in FAMILIAS]


def corre(t: Tabla, cuales: dict[str, Modelo], procesos: int = 4) -> banco.Corrida:
    c = banco.repite(t, {"ultimo": canasta.MODELOS["ultimo"], **cuales}, banco.origenes(), canasta.pregunta(), procesos)
    return banco.desde(que_corrige_lo_propio(banco.suple(c, "ultimo"), t.solo_de(canasta.pregunta().objetivos)))


def antes(carpeta: Path, ruidos: Iterable[float]) -> None:
    """Cuánto mejora ``lineal`` con el testigo, con cada ruido, en lunes que no se califican."""
    filas, cuales = [*canasta.filas(carpeta, Uso.ELEGIR), *causas(carpeta)], {m: modelos()[m] for m in ("lineal", f"lineal-{TESTIGO}")}
    for ruido in ruidos:
        salen = [100 * mejora(Tabla([*filas, *testigo(Tabla(filas), _los_19(), _lo_que_viene, ruido, s)]), cuales, canasta.pregunta()) for s in SEMILLAS]
        print(f"lo básico, ruido {ruido:g}: {np.mean(salen):+.1f} % " + " ".join(f"{x:+.1f}" for x in salen), flush=True)


def main(argv: list[str]) -> int:
    if len(argv) < 2:
        print(__doc__)
        return 2
    if argv[0] == "antes":
        antes(Path(argv[1]), map(float, argv[2:]))
        return 0
    t = tabla(Path(argv[0]))
    c, chica = corre(t, modelos()), t.solo_de(canasta.pregunta().objetivos)
    registro = banco.Registro(Path(argv[1]), "Modelos", "costo de lo básico en 19 departamentos, 4 semanas contra 4", "señales de una en una: solo informan (pronostico-senales.md)")
    print(banco.muestra(banco.resultados(c, chica, f"ultimo{banco.PROPIO}", registro)))
    dice_ayudas(ayudas(t, c, banco.pon_notas(c, chica)))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
