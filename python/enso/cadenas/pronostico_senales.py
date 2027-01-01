"""Cuánto ayuda cada señal a pronosticar, de una en una: las toneladas al precio, el precio a las toneladas, y la lluvia, los cierres y el diésel a los dos.

    python -m enso.cadenas.pronostico_senales corre datos/ senales/ ingreso lineal-cortes arboles-cortes   # cada uno en su archivo
    python -m enso.cadenas.pronostico_senales corre datos/ senales/ ingreso lineal-testigo lineal-cortes-girada1   # una señal que hace trampa, y los cierres del alimento de al lado
    python -m enso.cadenas.pronostico_senales antes datos/ - ingreso 3 5 7   # qué tan parecidas son, y cuánto mejora el testigo con cada ruido, sin ver una nota
    python -m enso.cadenas.pronostico_senales compara datos/ senales/ ingreso intentos/

En ``senales/`` hacen falta también ``P`` y ``PI`` de las dos familias, que son contra quienes se compara. La receta, escrita antes de la primera nota:
``docs/tablero/cadenas/pronostico-senales.md``.
"""

from __future__ import annotations

import sys
from datetime import date, timedelta
from pathlib import Path
from typing import Callable, Iterable, Mapping, NamedTuple, Sequence

import numpy as np

from . import pronostico_banco as banco
from . import pronostico_rivales as rivales
from .pronostico_arboles import arboles
from .pronostico_bases import Modelo, Pregunta
from .pronostico_causas import CAUSAS
from .pronostico_cuestiones import ARCHIVOS, pregunta
from .pronostico_lineal import lineal
from .pronostico_notas import Ventaja, ventaja
from .pronostico_panel import Tabla, Uso, lunes_de, lunes_entre
from .pronostico_rasgos import OTRA, Causa, de_causa

FAMILIAS = {"lineal": lineal, "arboles": arboles}
MITAD, TESTIGO, FINO = "mitad", "testigo", "testigo-fino"
#: Cada testigo, con su sorteo.
SORTEO = {TESTIGO: 11, FINO: 12}
CAUSA = {**dict(zip(("lluvia", "cortes", "diesel"), CAUSAS)), **{t: Causa(f"causa.{t}", "", por_alimento=True) for t in SORTEO}}
#: señal → el juego que la ve y el que no.
CONTRA = {MITAD: ("PI", "P"), **{c: (c, "PI") for c in CAUSA}}
#: Con la señal de otro: cada alimento lleva la del que está a 1, 2, 3 o 4 lugares.
GIRADA, GIROS = "-girada", (1, 2, 3, 4)
#: Cuánto ruido lleva cada testigo, en veces lo que se mueve lo que pasó. Puesto con ``antes`` en los lunes de 2021, que no se califican: con ``TESTIGO`` mejora ``lineal`` cerca de
#: 4 %, y si la prueba no lo ve ningún «no ayuda» cuenta; con ``FINO``, cerca de 2 %, y no decide nada: dice qué tan fina es la prueba.
RUIDO = {"precio-mayor": {TESTIGO: 3.5, FINO: 5.0}, "ingreso": {TESTIGO: 0.7, FINO: 1.0}}
ANTES, SEMILLAS = (date(2021, 2, 1), date(2021, 12, 27)), (1, 2, 3)
#: Encendida: se aparta de su media del año más que en esta parte de las semanas de ese año.
ANIO, ENCENDIDA = 52, 0.8
SEMANAS = (1, 2, 3, 4)


def modelos() -> dict[str, Modelo]:
    return {**{f"{f}-{j}": de(j) for f, de in FAMILIAS.items() for j in ("P", "PI")}, **{f"{f}-{c}": de("PIC", (causa,)) for f, de in FAMILIAS.items() for c, causa in CAUSA.items()}}


def _es(grupo: str, senal: str, serie: str, lugar: str) -> str:
    """De qué alimento es esa serie, si es de esa señal; si no, vacío."""
    if senal == MITAD:
        return serie.split(".")[1] if serie.startswith(f"{OTRA[grupo]}.") else ""
    return lugar if serie == CAUSA[senal].serie else ""


def girada(t: Tabla, grupo: str, senal: str, pasos: int) -> Tabla:
    """La tabla en que cada alimento lleva esa señal de otro: los cinco, la de otro de los cinco, y los que solo enseñan, la de otro de ellos."""
    cinco = {serie.split(".")[1] for serie, _ in pregunta(grupo).objetivos}
    t = t.girada(lambda serie, lugar: _es(grupo, senal, serie, lugar) in cinco, pasos)
    return t.girada(lambda serie, lugar: _es(grupo, senal, serie, lugar) not in {"", *cinco}, pasos)


def _lo_que_viene(y: np.ndarray) -> np.ndarray:
    """Cuánto cambió de esa semana a la media de las cuatro que siguieron, en logaritmo."""
    sale, lejos = np.full(len(y), np.nan), max(SEMANAS)
    for k in range(len(y) - lejos):
        sale[k] = np.log(y[k + 1:k + 1 + lejos].mean() / y[k])
    return sale


def testigo(t: Tabla, quienes: Mapping[tuple[str, str], str], viene: Callable[[np.ndarray], np.ndarray], ruido: float, semilla: int, cual: str = TESTIGO) -> list[tuple]:
    """Una señal que sí ayuda, porque hace trampa: lo que de verdad pasó después, con ruido. Si la prueba no la ve, tampoco vería una señal buena de ese tamaño.
    ``quienes``: de cada serie, con qué nombre de lugar la busca el modelo."""
    verdad, azar, salen = t.verdad(), np.random.default_rng(semilla), []
    lunes = [lunes_de(int(s)) for s in verdad.semanas]
    for clave, lugar in quienes.items():
        sigue = viene(verdad.de(*clave))
        dice = sigue + azar.normal(0, ruido * np.nanstd(sigue), len(sigue))
        salen += [(CAUSA[cual].serie, lugar, d, float(v), d + timedelta(days=6)) for d, v in zip(lunes, dice) if np.isfinite(v)]
    return salen


def testigos(t: Tabla, quienes: Mapping[tuple[str, str], str], viene: Callable[[np.ndarray], np.ndarray], ruidos: Mapping[str, float]) -> list[tuple]:
    return [f for cual, ruido in ruidos.items() for f in testigo(t, quienes, viene, ruido, SORTEO[cual], cual)]


def con_testigos(carpeta: Path, grupo: str, uso: Uso = Uso.ELEGIR) -> Tabla:
    filas = rivales.filas(carpeta)
    t = Tabla(filas, uso)
    return Tabla([*filas, *testigos(t, _del_grupo(t, grupo), _lo_que_viene, RUIDO[grupo])], uso)


def _del_grupo(t: Tabla, grupo: str) -> dict[tuple[str, str], str]:
    return {c: c[0].split(".")[1] for c in t.claves if c[0].startswith(f"{grupo}.")}


def tabla_de(carpeta: Path, grupo: str, nombre: str, uso: Uso = Uso.ELEGIR) -> tuple[Tabla, str]:
    """La que ve ese modelo, y el modelo sin el giro. ``lineal-cortes-girada2``: los cierres del que está a dos lugares."""
    modelo, _, pasos = nombre.partition(GIRADA)
    juego = modelo.partition("-")[2]
    t = con_testigos(carpeta, grupo, uso) if juego in SORTEO else Tabla(rivales.filas(carpeta), uso)
    return girada(t, grupo, MITAD if juego == "PI" else juego, int(pasos)) if pasos else t, modelo


def corre(carpeta: Path, corridas: Path, grupo: str, nombres: Sequence[str]) -> None:
    for nombre in nombres:
        t, modelo = tabla_de(carpeta, grupo, nombre)
        rivales.guarda(corridas, grupo, nombre, banco.repite(t, {nombre: modelos()[modelo]}, banco.origenes(), pregunta(grupo), 4))


def mejora(t: Tabla, sin_y_con: dict[str, Modelo], p: Pregunta, procesos: int = 4) -> float:
    """Cuánto menos pierde el modelo con el testigo de esa tabla que sin él, en los lunes de antes de los que se califican."""
    c = banco.con_todos(banco.repite(t, sin_y_con, lunes_entre(*ANTES), p, procesos))
    sin, con = np.nanmean(banco.pon_notas(c, t).perdida, axis=(1, 2, 3))
    return float(1 - con / sin)


# --- Comparar --------------------------------------------------------------------------------------------------------------

def encendida(y: np.ndarray) -> bool:
    """Si lo último de la señal se aparta de su media del año más que en cuatro de cada cinco semanas. ``y``, por semana hasta la última conocida."""
    y = y[np.isfinite(y)][-ANIO - 1:]
    if len(y) <= ANIO:
        return False
    aparta = np.abs(y - y[:-1].mean())
    return bool(aparta[-1] > np.quantile(aparta[:-1], ENCENDIDA))


def _clave(grupo: str, senal: str, alimento: str) -> tuple[str, str]:
    """Dónde está la señal que mira ese alimento."""
    if senal == MITAD:
        return f"{OTRA[grupo]}.{alimento}", "lima-mayor"
    c = CAUSA[senal]
    return c.serie, alimento if c.por_alimento else c.lugar


def _claves(grupo: str, senal: str) -> list[tuple[str, str]]:
    return [_clave(grupo, senal, serie.split(".")[1]) for serie, _ in pregunta(grupo).objetivos]


def encendidas(t: Tabla, grupo: str, senal: str, lunes: Sequence[date]) -> np.ndarray:
    """(lunes, alimento)."""
    claves = _claves(grupo, senal)
    chica, mide = t.solo_de(sorted(set(claves))), np.log if senal == MITAD else np.asarray
    vistas = [chica.vista(o) for o in lunes]
    return np.array([[encendida(mide(v.de(*c))) for c in claves] for v in vistas])


def parecido(t: Tabla, grupo: str, senal: str) -> np.ndarray:
    """La correlación de cada par de alimentos en esa señal, como la mira el modelo: la última semana contra su año, en los lunes que se califican. Cerca de uno, girarla no prueba nada."""
    v, mide = t.vista(banco.ULTIMO_LIBRE), np.log if senal == MITAD else np.asarray
    ve = np.array([de_causa(mide(v.de(*c)), "")["-1"] for c in _claves(grupo, senal)])[:, -len(banco.origenes(banco.DESDE)):]
    juntos = ve[:, np.isfinite(ve).all(0)]
    return np.corrcoef(juntos)[np.triu_indices(len(juntos), 1)]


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
    pierde = _pierde(c, n)
    salen = []
    for senal, (con, sin) in CONTRA.items():
        prendida = encendidas(t, grupo, senal, c.origenes)
        salen += [ayuda(pierde[f"{f}-{con}"], pierde[f"{f}-{sin}"], prendida, f, senal) for f in FAMILIAS if f"{f}-{con}" in pierde]
    return salen


def _pierde(c: banco.Corrida, n: banco.Notas) -> dict[str, np.ndarray]:
    return {m.rsplit("+", 1)[0]: n.perdida[k] for k, m in enumerate(c.modelos)}


def propias(c: banco.Corrida, n: banco.Notas) -> dict[str, dict[str, Ventaja]]:
    """señal → familia → cuánto menos pierde cada alimento con la suya que con la de otro, en la media de los cuatro giros."""
    pierde, salen = _pierde(c, n), {}
    for senal, (con, _) in CONTRA.items():
        giros = {f: [pierde[g] for k in GIROS if (g := f"{f}-{con}{GIRADA}{k}") in pierde] for f in FAMILIAS}
        if all(len(g) == len(GIROS) for g in giros.values()):
            salen[senal] = {f: ventaja(_donde(pierde[f"{f}-{con}"], np.True_), _donde(np.mean(g, axis=0), np.True_)) for f, g in giros.items()}
    return salen


def ayudan(salen: Sequence[Ayuda], senales: Iterable[str] = tuple(CONTRA)) -> list[str]:
    """Las señales que mejoran a las dos familias."""
    return [s for s in senales if sum(a.clara for a in salen if a.senal == s) == len(FAMILIAS)]


def veredicto(salen: Sequence[Ayuda], senal: str) -> str:
    """«No ayuda» no se dice nunca: se dice lo más que podría ayudar. Y eso, solo si la prueba vio al testigo."""
    if senal in ayudan(salen):
        return "ayuda"
    if TESTIGO not in ayudan(salen):
        return "sin dato: la prueba tampoco vio al testigo"
    techo = max(a.toda.ls95 for a in salen if a.senal == senal)
    return f"no se ve; si ayuda, es menos de {100 * techo:.1f} %" if techo > 0 else "empeora"


def _dice(v: Ventaja) -> str:
    return f"{100 * v.valor:+.1f} [{100 * v.li95:+.1f}, {100 * v.ls95:+.1f}]"


def dice_ayudas(salen: Sequence[Ayuda]) -> None:
    for a in salen:
        print(f"{a.senal:12s} {a.familia:8s} {_dice(a.toda)} | " + " | ".join(map(_dice, a.semanas)) + f" | encendida ({a.casos}) {_dice(a.encendida)} | apagada {_dice(a.apagada)}")
    for senal in dict.fromkeys(a.senal for a in salen):
        print(f"{senal}: {veredicto(salen, senal)}")


def compara(carpeta: Path, corridas: Path, grupo: str, intentos: Path) -> list[Ayuda]:
    grande = con_testigos(carpeta, grupo)
    t = grande.solo_de(pregunta(grupo).objetivos)
    c = rivales.con_rango(rivales.lee(corridas, grupo), t, grupo, "lineal-P")
    registro = banco.Registro(intentos, "Modelos", f"{grupo} de 5 alimentos, 1 a 4 semanas", "señales de una en una: solo informan (pronostico-senales.md)")
    print(banco.muestra(banco.resultados(c, t, next(m for m in c.modelos if m.startswith("lineal-PI+")), registro)))
    n = banco.pon_notas(c, t)
    salen = ayudas(grande, c, n, grupo)
    dice_ayudas(salen)
    for senal, de in propias(c, n).items():
        print(f"{senal}, la suya contra la de otro: " + " | ".join(f"{f} {_dice(v)}" for f, v in de.items()))
    return salen


def antes(carpeta: Path, grupo: str, ruidos: Iterable[float]) -> None:
    """Lo que se escribe antes de la primera nota."""
    filas, cuales = rivales.filas(carpeta), {j: modelos()[f"lineal-{j}"] for j in ("PI", TESTIGO)}
    t = Tabla(filas)
    for senal in (MITAD, "lluvia", "cortes"):
        r = parecido(t, grupo, senal)
        print(f"{grupo} {senal}: los {len(r)} pares, de {r.min():+.2f} a {r.max():+.2f}, media {r.mean():+.2f}", flush=True)
    for ruido in ruidos:
        salen = [100 * mejora(Tabla([*filas, *testigo(t, _del_grupo(t, grupo), _lo_que_viene, ruido, s)]), cuales, pregunta(grupo)) for s in SEMILLAS]
        print(f"{grupo} ruido {ruido:g}: {np.mean(salen):+.1f} % " + " ".join(f"{x:+.1f}" for x in salen), flush=True)


def main(argv: list[str]) -> int:
    hace = {"corre": lambda *a: corre(*map(Path, a[:2]), a[2], a[3:]), "compara": lambda *a: compara(*map(Path, a[:2]), a[2], Path(a[3])),
            "antes": lambda *a: antes(Path(a[0]), a[2], map(float, a[3:]))}
    if len(argv) < 5 or argv[0] not in hace or argv[3] not in ARCHIVOS:
        print(__doc__)
        return 2
    hace[argv[0]](*argv[1:])
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
