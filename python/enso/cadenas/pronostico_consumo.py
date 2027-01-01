"""Lo que costará en el puesto del mercado en Lima, de una a cuatro semanas, con el precio mayorista de la misma variedad.

Es la pregunta donde la conexión debería servir: el puesto sigue al mayorista con unos días de demora, y lo que todavía no llegó se puede calcular. Por eso
cada modelo va dos veces, con y sin el mayorista. Qué se probó y qué contaba como ganar quedó escrito antes de la primera nota, en
``docs/tablero/cadenas/pronostico-consumo.md``.

**brecha**: cada semana el puesto cierra una parte de la distancia entre lo que cuesta y lo que costaría con su margen de siempre sobre el mayorista de hoy.
Una sola velocidad para los cinco alimentos. En soles, porque el margen de un puesto es un monto y no un porcentaje.

Uso, desde ``python/``, para poner nota a todos con los lunes de 2022 y 2023::

    python -m enso.cadenas.pronostico_consumo CARPETA CARPETA_DE_INTENTOS
"""

from __future__ import annotations

import sys
from datetime import date
from functools import partial
from pathlib import Path
from typing import NamedTuple

import numpy as np

from . import pronostico_banco as banco
from .efectos_enlaces import LIMA, MAYORISTA, PAREJAS
from .pronostico_arboles import arboles
from .pronostico_bases import BASES, Modelo, Pregunta, historia_de, movimiento
from .pronostico_clasicos import CLASICOS
from .pronostico_lineal import lineal
from .pronostico_notas import Ventaja, ventaja
from .pronostico_panel import DatosNoSirven, Tabla, Uso, Vista, solo
from .pronostico_rango import que_corrige
from .pronostico_var import var

#: Los dos precios llevan el mismo lugar y el mismo nombre de alimento: así un modelo sabe cuál va con cuál.
AQUI = "lima"
CONSUMO, MAYOR = "precio-consumidor", "precio-mayor"
ARCHIVOS = {CONSUMO: "siea-precio-ciudad.csv.gz", MAYOR: "siea-precio-lima.csv.gz"}
#: Otros alimentos con los dos precios. No llevan nota: enseñan a los modelos que aprenden de muchos a la vez.
ENSENAN = ("aceite", "ajo", "arroz", "arveja-verde", "azucar", "camote", "choclo", "huevos", "platano", "pollo", "yuca", "zapallo")
PARES = {**PAREJAS, **{a: (a, a) for a in ENSENAN}}
#: Una semana con menos visitas que estas no lleva nota: la media de un día no es la de la semana (protocolo, 5b).
VISITAS = 2
#: Las semanas que dicen cuál es el margen de siempre, y cuántas hacen falta.
MARGEN, MINIMO = 26, 13
#: Filas para aprender: cuarenta semanas de los cinco.
FILAS = 200


def pregunta() -> Pregunta:
    return Pregunta(tuple((f"{CONSUMO}.{a}", AQUI) for a in PAREJAS))


class TablaDelPuesto(Tabla):
    """Los modelos ven cada semana como llegó. La nota se pone solo con las que tienen sus visitas."""

    def verdad(self) -> Vista:
        todo = super().verdad()
        cubos = {c: todo.dias(*c) for c in todo.claves}
        for (serie, _), cubo in cubos.items():
            if serie.startswith(CONSUMO):
                cubo[np.isfinite(cubo).sum(1) < VISITAS] = np.nan
        return Vista(todo.origen, todo.primera, cubos)


def _de(ruta: Path, grupo: str, lugar: str, series: dict[str, str]) -> list[tuple]:
    """``series``: de cada alimento, su variedad en ese archivo."""
    nombre = {f"{grupo}.{variedad}": f"{grupo}.{a}" for a, variedad in series.items()}
    return [(nombre[s], AQUI, *resto) for s, _, *resto in solo(ruta, set(nombre), lugar)]


def _mayoristas(gira: int) -> dict[str, str]:
    """La variedad mayorista de cada alimento. Con ``gira``, cada uno de los cinco lleva la de otro: la prueba de que lo que sirve es la suya y no cualquiera."""
    cinco = list(PAREJAS)
    de_quien = {a: cinco[(n + gira) % len(cinco)] for n, a in enumerate(cinco)}
    return {a: PARES[de_quien.get(a, a)][1] for a in PARES}


def tabla(carpeta: Path, uso: Uso, gira: int = 0) -> Tabla:
    """El precio en el puesto y el mayorista de la misma variedad, con el mismo nombre."""
    return TablaDelPuesto([*_de(carpeta / ARCHIVOS[CONSUMO], CONSUMO, LIMA, {a: par[0] for a, par in PARES.items()}),
                           *_de(carpeta / ARCHIVOS[MAYOR], MAYOR, MAYORISTA, _mayoristas(gira))], uso)


# --- La brecha -------------------------------------------------------------------------------------------------------------

def _antes(y: np.ndarray, n: int = 1) -> np.ndarray:
    return np.concatenate([np.full(n, np.nan), y[:-n]])


def _usual(y: np.ndarray) -> np.ndarray:
    """La media de las ``MARGEN`` semanas anteriores, sin contar esta."""
    sale = np.full(len(y), np.nan)
    for n in range(MINIMO, len(y)):
        pasado = y[max(0, n - MARGEN):n]
        pasado = pasado[np.isfinite(pasado)]
        sale[n] = pasado.mean() if len(pasado) >= MINIMO else np.nan
    return sale


class Lado(NamedTuple):
    """Un alimento: lo que se mira cada semana, en partes del último precio del puesto, y lo que pasó después."""

    x: np.ndarray  # (semana, rasgo)
    semana: np.ndarray  # el precio de cada semana entera
    dia: np.ndarray  # el último día conocido
    mueve: np.ndarray  # cuánto se mueve de una semana a otra, en logaritmo


def lado(vista: Vista, serie: str, lugar: str, con_mayor: bool) -> Lado:
    c = historia_de(vista, serie, lugar)
    semana, dia = np.exp(c.y), np.exp(c.dia)
    rasgos = [_usual(semana) - dia, dia - _antes(semana)]
    if con_mayor:
        m = historia_de(vista, serie.replace(CONSUMO, MAYOR), lugar)
        mayor, hoy = np.exp(m.y), np.exp(m.dia)
        rasgos += [hoy + _usual(semana - mayor) - dia, hoy - _antes(mayor)]
    return Lado(np.stack(rasgos, -1) / dia[:, None], semana, dia, movimiento(c.dia))


def _listo(a: Lado) -> bool:
    return bool(np.isfinite(a.x[-1]).all() and np.isfinite(a.mueve[-1]))


def falta(vista: Vista, serie: str, lugar: str) -> str:
    """Por qué ese alimento no se puede pronosticar hoy, o vacío: hace falta su precio en el puesto y el mayorista, de las dos últimas semanas."""
    motivo = vista.atraso(serie, lugar) or vista.atraso(serie.replace(CONSUMO, MAYOR), lugar)
    return motivo or ("" if _listo(lado(vista, serie, lugar, True)) else f"la última semana no tiene los dos precios de {serie}")


def medianas(x: np.ndarray, y: np.ndarray, vueltas: int = 60) -> np.ndarray:
    """Los pesos con menos error absoluto: una semana desbocada no decide la velocidad de todas. Mínimos cuadrados repetidos, pesando menos lo que queda lejos."""
    peso = np.ones(len(y))
    for _ in range(vueltas):
        w = x * peso[:, None]
        pesos = np.linalg.lstsq(w.T @ x, w.T @ y, rcond=None)[0]
        peso = 1 / np.maximum(np.abs(y - x @ pesos), 1e-4)
    return pesos


def _un_horizonte(lados: list[Lado], h: int, niveles: tuple[float, ...]) -> np.ndarray:
    """(alimento, cuantil). El centro es una suma en soles; el error, un porcentaje en veces lo que ese alimento se mueve, y de los cinco juntos."""
    x, y, s, real = (np.concatenate(v) for v in zip(*((a.x[:-h], a.semana[h:] / a.dia[:-h] - 1, a.mueve[:-h], a.semana[h:] / a.dia[:-h]) for a in lados)))
    hay = np.isfinite(x).all(1) & np.isfinite(y) & np.isfinite(s)
    if hay.sum() < FILAS:
        raise DatosNoSirven(f"solo {int(hay.sum())} semanas para aprender a {h} semanas; hacen falta {FILAS}")
    x, y, s, real = x[hay], y[hay], s[hay], real[hay]
    pesos = medianas(x / s[:, None], y / s)
    error = np.log(real / _centro(x, pesos)) / s
    ahora, mueve = np.stack([a.x[-1] for a in lados]), np.array([a.mueve[-1] for a in lados])
    return (np.array([a.dia[-1] for a in lados]) * _centro(ahora, pesos))[:, None] * np.exp(mueve[:, None] * np.quantile(error, niveles))


def _centro(x: np.ndarray, pesos: np.ndarray) -> np.ndarray:
    """En veces el último precio del puesto. Nunca menos de un quinto: una suma en soles podría pasar por debajo de cero."""
    return np.maximum(1 + x @ pesos, 0.2)


def _brecha(con_mayor: bool, vista: Vista, p: Pregunta) -> np.ndarray:
    lados = [lado(vista, *o, con_mayor) for o in p.objetivos]
    if mudos := [o[0] for o, a in zip(p.objetivos, lados) if not _listo(a)]:
        raise DatosNoSirven(f"la última semana no tiene los dos precios de {', '.join(mudos)}")
    return np.stack([_un_horizonte(lados, h, p.niveles) for h in p.horizontes], axis=1)


def brecha(con_mayor: bool = True) -> Modelo:
    return partial(_brecha, con_mayor)


# --- Poner nota a todos ----------------------------------------------------------------------------------------------------

SIN = "-sin-mayorista"
CUATRO = ("ultimo", "estacional", "ets", "arima")


def simples() -> dict[str, Modelo]:
    return {**{n: BASES[n] for n in ("ultimo", "ultimo-dia", "reciente", "estacional", "epoca", "suaviza")}, **CLASICOS}


def modelos() -> dict[str, Modelo]:
    """Cada uno con el mayorista y, con el mismo nombre y ``SIN``, sin él."""
    pares = {"brecha": (brecha(), brecha(False)), **{n: (de("PI"), de("P")) for n, de in (("lineal", lineal), ("var", var), ("arboles", arboles))}}
    return {n + cual: m for n, dos in pares.items() for cual, m in zip(("", SIN), dos)}


def medias() -> dict[str, tuple[str, ...]]:
    """Las que salen sin correr nada más: los cuatro simples, los modelos con mayorista y los mismos sin él."""
    con = tuple(m for m in modelos() if not m.endswith(SIN))
    return {"promedio-4": CUATRO, "junta": con, "junta" + SIN: tuple(m + SIN for m in con)}


def junta(c: banco.Corrida) -> banco.Corrida:
    for nombre, cuales in medias().items():
        c = banco.promedia(c, nombre, cuales)
    return c


def corre(t: Tabla, lunes: list[date], procesos: int = 4) -> banco.Corrida:
    """Todos, con el rango que se corrige. Los que callaron llevan el pronóstico del último día. ``lunes`` empieza antes de los que llevan nota, para que el
    rango llegue corregido; esos primeros salen de la corrida."""
    c = junta(banco.repite(t, {**simples(), **modelos()}, lunes, pregunta(), procesos))
    return banco.desde(que_corrige(banco.suple(c, "ultimo-dia"), t))


def mejor_simple(c: banco.Corrida, n: banco.Notas) -> str:
    """El de menos pérdida, con el rango corregido como todos."""
    pierde = dict(zip(c.modelos, np.nanmean(n.perdida, axis=(1, 2, 3))))
    return min((m + banco.CORRIGE for m in (*simples(), "promedio-4")), key=pierde.__getitem__)


def conexion(c: banco.Corrida, n: banco.Notas) -> dict[str, Ventaja]:
    """De cada modelo, cuánto menos se equivoca con el mayorista que sin él."""
    lunes = dict(zip(c.modelos, banco.por_lunes(n.perdida)))
    con = [m.removesuffix(SIN + banco.CORRIGE) for m in c.modelos if m.endswith(SIN + banco.CORRIGE)]
    return {m: ventaja(lunes[m + banco.CORRIGE], lunes[m + SIN + banco.CORRIGE]) for m in con}


def registro(carpeta: Path) -> banco.Registro:
    return banco.Registro(carpeta, "Modelos", "precio al consumidor de 5 alimentos, 1 a 4 semanas", "lista cerrada en pronostico-consumo.md")


def main(argv: list[str]) -> int:
    if len(argv) != 2:
        print(__doc__)
        return 2
    t = tabla(Path(argv[0]), Uso.ELEGIR)
    c = corre(t, banco.origenes())
    n = banco.pon_notas(c, t)
    print(banco.muestra(banco.resultados(c, t, mejor_simple(c, n), registro(Path(argv[1])))))
    print("\nCon el mayorista contra lo mismo sin él:")
    for modelo, v in conexion(c, n).items():
        print(f"{modelo:10s} {100 * v.valor:+.1f} % [{100 * v.li95:+.1f}, {100 * v.ls95:+.1f}]")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
