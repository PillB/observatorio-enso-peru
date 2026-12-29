"""¿Qué forma de poner un umbral propio halla más desbordes por cada aviso, en años que no vio?

    python -m tools.umbrales_rios --camels CARPETA --eventos eventos.csv [--salida ../data/rios/umbrales.json]

Tres formas, todas con el rojo de hoy como tope, porque solo se quiere avisar antes:

- `parte`: una parte fija del rojo.
- `propios`: un cuantil de los caudales con que ya se desbordó ese río. Con menos de tres, el 85 % del rojo.
- `retorno`: el caudal que el río alcanza cada tantos años, según sus máximos. Con menos de ocho años, el 85 % del rojo.

Cada una aprende con los años anteriores a un corte y se prueba con los siguientes. Entran las estaciones que pasan el placebo
de `tools.backtest_rios`, y valen sus dos límites: media del día, y desbordes que nadie registró. Un umbral más bajo siempre
halla más y siempre avisa más: por eso se compara a igual número de avisos, y no solo lo hallado.

Los desbordes se cuentan uno por uno, también los que llegaron con el río bajo en la estación: esos no los halla ningún umbral, y
callarlos hacía parecer que se halla más.
"""

from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Callable
from dataclasses import dataclass
from datetime import timedelta
from pathlib import Path

import numpy as np

from enso.estaciones.rios import PARTE_DEL_ROJO, documento

from . import backtest_rios as bt

SALIDA = bt.RAIZ / "data/rios/umbrales.json"
SIN_PASADO = 0.85
PARTES = (1.0, 0.95, 0.9, 0.85, 0.8, 0.7, 0.6, 0.5)
BAJAS = (0.95, 0.9, 0.85, 0.8)
SORTEOS = 4000


@dataclass(frozen=True)
class Crecidas:
    """Las de una estación, con el caudal entre el rojo: cada pico, si dejó registro y su año; cada máximo anual; y cada desborde
    registrado un día con caudal medido, con el pico más alto a su lado (0 si no hay ninguno) y su año."""

    nombre: str
    x: np.ndarray
    y: np.ndarray
    anio: np.ndarray
    maximos: dict[int, float]
    desborde: np.ndarray
    desborde_anio: np.ndarray

    def antes(self, corte: int) -> Crecidas:
        return self._solo(lambda anio: anio < corte)

    def desde(self, corte: int) -> Crecidas:
        return self._solo(lambda anio: anio >= corte)

    def _solo(self, vale: Callable) -> Crecidas:
        o, d = vale(self.anio), vale(self.desborde_anio)
        return Crecidas(self.nombre, self.x[o], self.y[o], self.anio[o], {a: m for a, m in self.maximos.items() if vale(a)},
                        self.desborde[d], self.desborde_anio[d])


Forma = Callable[[Crecidas], float]


def parte(p: float) -> Forma:
    return lambda pasado: p


def propios(cuantil: float) -> Forma:
    return lambda pasado: float(np.quantile(pasado.x[pasado.y], cuantil)) if pasado.y.sum() >= 3 else SIN_PASADO


def retorno(anios: float) -> Forma:
    return lambda pasado: float(np.quantile(list(pasado.maximos.values()), 1 - 1 / anios)) if len(pasado.maximos) >= 8 else SIN_PASADO


FORMAS: dict[str, Forma] = {
    **{f"parte {p:g}": parte(p) for p in PARTES},
    **{f"propios {c:g}": propios(c) for c in (0, 0.1, 0.2, 0.3, 0.5)},
    **{f"retorno {n:g}": retorno(n) for n in (1.25, 1.5, 2, 3, 5)}}


def _anio(d: int) -> int:
    return (bt.INICIO + timedelta(days=int(d))).year


def _al_lado(d: int, picos: np.ndarray, x: np.ndarray) -> float:
    """El pico más alto en los mismos días en que `con_registro` une una crecida con su parte."""
    o = (d - picos >= -bt.ANTES) & (d - picos <= bt.DESPUES)
    return float(x[o].max()) if o.any() else 0.0


def lee(r: bt.Rio) -> Crecidas:
    picos, x = bt.crecidas(r)
    dias = np.array([_anio(d) for d in range(len(r.q))])
    maximos = {int(a): float(np.nanmax(r.q[dias == a])) / r.rojo for a in np.unique(dias) if (~np.isnan(r.q[dias == a])).sum() > 300}
    con_caudal = [d for d in r.desbordes if not np.isnan(bt._pico(r.q, d))]
    return Crecidas(r.nombre, x, bt.con_registro(picos, r.desbordes), np.array([_anio(d) for d in picos], dtype=int), maximos,
                    np.array([_al_lado(d, picos, x) for d in con_caudal]), np.array([_anio(d) for d in con_caudal], dtype=int))


def cuenta(rios: list[Crecidas], umbral: list[float]) -> dict:
    """Con un umbral por estación, nunca más alto que el rojo: cuántos desbordes registrados halla, cuántos avisos da y cuántos de
    esos avisos dejaron registro."""
    topes = [min(u, 1) for u in umbral]
    return {"hallados": int(sum((r.desborde >= u).sum() for r, u in zip(rios, topes))),
            "avisos": int(sum((r.x >= u).sum() for r, u in zip(rios, topes))),
            "conRegistro": int(sum(r.y[r.x >= u].sum() for r, u in zip(rios, topes)))}


def _todas(rios: list[Crecidas], p: float) -> dict:
    return cuenta(rios, [p] * len(rios))


def paga(rios: list[Crecidas], p: float) -> float:
    """De los avisos que se agregan al bajar del rojo a `p`, qué parte dejó registro. NaN si no agrega ninguno."""
    rojo, bajo = _todas(rios, 1), _todas(rios, p)
    mas = bajo["avisos"] - rojo["avisos"]
    return (bajo["conRegistro"] - rojo["conRegistro"]) / mas if mas else float("nan")


def acierto(rios: list[Crecidas]) -> float:
    c = _todas(rios, 1)
    return c["conRegistro"] / c["avisos"] if c["avisos"] else float("nan")


def elige(antes: list[Crecidas], despues: list[Crecidas]) -> dict:
    """La parte del rojo que mejor pagó los avisos de más antes del corte, y lo que pagó después, junto a lo que pagó el rojo."""
    mejor = max(BAJAS, key=lambda p: np.nan_to_num(paga(antes, p), nan=-1))
    return {"parte": mejor, "paganLosDeMas": round(paga(despues, mejor), 3), "paganLosDelRojo": round(acierto(despues), 3)}


def _parte_en(rios: list[Crecidas], corte: int) -> tuple[list[Crecidas], list[Crecidas]]:
    """El antes y el después de cada estación que tiene crecidas a los dos lados."""
    pares = [(r.antes(corte), r.desde(corte)) for r in rios]
    pares = [p for p in pares if all(len(lado.x) for lado in p)]
    return [a for a, _ in pares], [d for _, d in pares]


def adelante(rios: list[Crecidas], corte: int) -> dict:
    """Cada forma aprende antes del corte y se cuenta después."""
    antes, despues = _parte_en(rios, corte)
    return {"corte": corte, "registrados": int(sum(len(d.desborde) for d in despues)), "aniosEstacion": sum(len(d.maximos) for d in despues),
            "elegida": elige(antes, despues), "formas": {n: cuenta(despues, [f(a) for a in antes]) for n, f in FORMAS.items()}}


def por_estacion(rios: list[bt.Rio], propuestas: dict[str, float]) -> list[dict]:
    """Lo que costaría cada propuesta en su propia estación, pase o no el placebo."""
    return [{"nombre": r.nombre, "aniosConDato": round(float((~np.isnan(r.q)).sum() / 365.25), 1), "registrados": len(c.desborde),
             "propuesta": propuestas[r.codigo], "conElRojo": cuenta([c], [1]), "conLaPropuesta": cuenta([c], [propuestas[r.codigo] / r.rojo])}
            for r in rios if r.codigo in propuestas for c in [lee(r)]]


def frente_al_rojo(rios: list[Crecidas], p: float) -> dict:
    """Lo que pagan los avisos de más, y el intervalo del 95 % de su diferencia con lo que paga el rojo, sorteando estaciones."""
    azar = np.random.default_rng(1)
    dif = []
    for ii in azar.integers(0, len(rios), (SORTEOS, len(rios))):
        suyos = [rios[i] for i in ii]
        dif.append(paga(suyos, p) - acierto(suyos))
    a, b = np.nanquantile(dif, (0.025, 0.975))
    return {"parte": p, **_todas(rios, p), "paganLosDeMas": round(paga(rios, p), 3),
            "menosLoDelRojo": [round(float(a), 3), round(float(b), 3)]}


def estudia(rios: list[Crecidas]) -> dict:
    return {"estaciones": [r.nombre for r in rios], "registrados": int(sum(len(r.desborde) for r in rios)),
            "sinCrecida": int(sum((r.desborde == 0).sum() for r in rios)), "elegida": PARTE_DEL_ROJO,
            "rojo": {**_todas(rios, 1), "pagan": round(acierto(rios), 3)},
            "partes": [frente_al_rojo(rios, p) for p in BAJAS],
            "adelante": [adelante(rios, c) for c in bt.CORTES]}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--camels", type=Path, required=True)
    ap.add_argument("--eventos", type=Path, required=True)
    ap.add_argument("--salida", type=Path, default=SALIDA)
    a = ap.parse_args(argv)
    todos = bt.lee_rios(a.camels, a.eventos)
    doc = estudia([lee(r) for r in todos if bt.explica(bt.placebo(r))])
    propuestas = {e["codigo"]: e["propuesta"]["valor"] for e in documento()["estaciones"] if e["propuesta"]}
    doc["porEstacion"] = por_estacion(todos, propuestas)
    a.salida.write_text(json.dumps(doc, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"{len(doc['estaciones'])} estaciones, {doc['registrados']} desbordes. Rojo: {doc['rojo']}")
    for p in doc["partes"]:
        print(p)
    return 0


if __name__ == "__main__":
    sys.exit(main())
