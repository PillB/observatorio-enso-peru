"""Cuánto ayuda cada señal a pronosticar, de una en una: las toneladas al precio, el precio a las toneladas, y la lluvia, los cierres y el diésel a los dos.

    python -m enso.cadenas.pronostico_senales corre datos/ senales/ ingreso lineal-cortes arboles-cortes   # cada uno en su archivo
    python -m enso.cadenas.pronostico_senales compara datos/ senales/ ingreso intentos/

En ``senales/`` hacen falta también ``P`` y ``PI`` de las dos familias, que son contra quienes se compara. La receta, escrita antes de la primera nota:
``docs/tablero/cadenas/pronostico-senales.md``.
"""

from __future__ import annotations

import sys
from datetime import date
from pathlib import Path
from typing import Iterable, NamedTuple, Sequence

import numpy as np

from . import pronostico_banco as banco
from . import pronostico_rivales as rivales
from .pronostico_arboles import arboles
from .pronostico_bases import Modelo
from .pronostico_causas import CAUSAS
from .pronostico_cuestiones import ARCHIVOS, pregunta
from .pronostico_lineal import lineal
from .pronostico_notas import Ventaja, ventaja
from .pronostico_panel import Tabla
from .pronostico_rasgos import OTRA

FAMILIAS = {"lineal": lineal, "arboles": arboles}
CAUSA = dict(zip(("lluvia", "cortes", "diesel"), CAUSAS))
MITAD = "mitad"
#: señal → el juego que la ve y el que no.
CONTRA = {MITAD: ("PI", "P"), **{c: (c, "PI") for c in CAUSA}}
GIRADA = "-girada"
#: Encendida: se aparta de su media del año más que en esta parte de las semanas de ese año.
ANIO, ENCENDIDA = 52, 0.8


def modelos() -> dict[str, Modelo]:
    return {**{f"{f}-{j}": de(j) for f, de in FAMILIAS.items() for j in ("P", "PI")}, **{f"{f}-{c}": de("PIC", (causa,)) for f, de in FAMILIAS.items() for c, causa in CAUSA.items()}}


def girada(t: Tabla, grupo: str, senal: str) -> Tabla:
    """La tabla en que cada alimento lleva esa señal de otro."""
    suya = f"{OTRA[grupo]}." if senal == MITAD else CAUSA[senal].serie
    return t.girada(lambda serie: serie.startswith(suya))


def corre(carpeta: Path, corridas: Path, grupo: str, nombres: Sequence[str]) -> None:
    """Con ``-girada`` al final, el mismo modelo con la señal de otro alimento."""
    t = rivales.tabla(carpeta)
    for nombre in nombres:
        modelo = nombre.removesuffix(GIRADA)
        senal = modelo.split("-")[1]
        t_ = girada(t, grupo, MITAD if senal == "PI" else senal) if nombre.endswith(GIRADA) else t
        rivales.guarda(corridas, grupo, nombre, banco.repite(t_, {nombre: modelos()[modelo]}, banco.origenes(), pregunta(grupo), 4))


# --- Comparar --------------------------------------------------------------------------------------------------------------

def encendida(y: np.ndarray) -> bool:
    """Si lo último de la señal se aparta de su media del año más que en cuatro de cada cinco semanas. ``y``, por semana hasta la última conocida."""
    y = y[np.isfinite(y)][-ANIO - 1:]
    if len(y) <= ANIO:
        return False
    aparta = np.abs(y - y[:-1].mean())
    return bool(aparta[-1] > np.quantile(aparta[:-1], ENCENDIDA))


def encendidas(t: Tabla, grupo: str, senal: str, lunes: Sequence[date]) -> np.ndarray:
    """(lunes, alimento)."""
    objetivos = pregunta(grupo).objetivos
    def clave(serie: str, lugar: str) -> tuple[str, str]:
        alimento = serie.split(".")[1]
        if senal == MITAD:
            return f"{OTRA[grupo]}.{alimento}", lugar
        return CAUSA[senal].serie, alimento if CAUSA[senal].por_alimento else CAUSA[senal].lugar
    claves = [clave(*o) for o in objetivos]
    chica, mide = t.solo_de(sorted(set(claves))), np.log if senal == MITAD else np.asarray
    vistas = [chica.vista(o) for o in lunes]
    return np.array([[encendida(mide(v.de(*c))) for c in claves] for v in vistas])


class Ayuda(NamedTuple):
    """Cuánto menos falla una familia con la señal que sin ella: en todo, a cada semana, y con la señal encendida o no."""

    familia: str
    senal: str
    toda: Ventaja
    semanas: tuple[Ventaja, ...]
    encendida: Ventaja
    apagada: Ventaja
    casos: int  # cuántos alimentos y lunes con la señal encendida

    @property
    def clara(self) -> bool:
        return self.toda.li95 > 0


def _donde(pierde: np.ndarray, cuales: np.ndarray) -> np.ndarray:
    """(lunes): la suma de lo que pierde en esos casos. Con sumas, un lunes con cinco casos pesa cinco veces lo que uno con uno."""
    return np.nansum(np.where(cuales, pierde, 0.0), axis=(1, 2))


def ayuda(con: np.ndarray, sin: np.ndarray, prendida: np.ndarray, familia: str, senal: str) -> Ayuda:
    """``con`` y ``sin``: lo que pierde cada uno, (lunes, alimento, horizonte)."""
    todas = np.ones_like(con, bool)
    semana = [np.arange(con.shape[2]) == h for h in range(con.shape[2])]
    def contra(cuales: np.ndarray) -> Ventaja:
        return ventaja(_donde(con, cuales & todas), _donde(sin, cuales & todas))
    return Ayuda(familia, senal, contra(todas), tuple(contra(s) for s in semana), contra(prendida[..., None]), contra(~prendida[..., None]), int(prendida.sum()))


def ayudas(t: Tabla, c: banco.Corrida, n: banco.Notas, grupo: str) -> list[Ayuda]:
    pierde = {m.rsplit("+", 1)[0]: n.perdida[k] for k, m in enumerate(c.modelos)}
    salen = []
    for senal, (con, sin) in CONTRA.items():
        prendida = encendidas(t, grupo, senal, c.origenes)
        salen += [ayuda(pierde[f"{f}-{con}{cual}"], pierde[f"{f}-{sin}"], prendida, f, senal + cual) for f in FAMILIAS for cual in ("", GIRADA) if f"{f}-{con}{cual}" in pierde]
    return salen


def ayudan(salen: Sequence[Ayuda], senales: Iterable[str] = tuple(CONTRA)) -> list[str]:
    """Las señales que mejoran a las dos familias."""
    return [s for s in senales if sum(a.clara for a in salen if a.senal == s) == len(FAMILIAS)]


def _dice(v: Ventaja) -> str:
    return f"{100 * v.valor:+.1f} [{100 * v.li95:+.1f}, {100 * v.ls95:+.1f}]"


def compara(carpeta: Path, corridas: Path, grupo: str, intentos: Path) -> list[Ayuda]:
    grande = rivales.tabla(carpeta)
    t = grande.solo_de(pregunta(grupo).objetivos)
    c = rivales.con_rango(rivales.lee(corridas, grupo), t, grupo, "lineal-P")
    registro = banco.Registro(intentos, "Modelos", f"{grupo} de 5 alimentos, 1 a 4 semanas", "señales de una en una: solo informan (pronostico-senales.md)")
    print(banco.muestra(banco.resultados(c, t, next(m for m in c.modelos if m.startswith("lineal-PI+")), registro)))
    salen = ayudas(grande, c, banco.pon_notas(c, t), grupo)
    for a in salen:
        print(f"{grupo} {a.senal:14s} {a.familia:8s} {_dice(a.toda)} | " + " | ".join(map(_dice, a.semanas)) + f" | encendida ({a.casos}) {_dice(a.encendida)} | apagada {_dice(a.apagada)}")
    print(grupo, "ayudan:", ayudan(salen) or "ninguna")
    return salen


def main(argv: list[str]) -> int:
    hace = {"corre": lambda *a: corre(*map(Path, a[:2]), a[2], a[3:]), "compara": lambda *a: compara(*map(Path, a[:2]), a[2], Path(a[3]))}
    if len(argv) < 5 or argv[0] not in hace or argv[3] not in ARCHIVOS:
        print(__doc__)
        return 2
    hace[argv[0]](*argv[1:])
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
