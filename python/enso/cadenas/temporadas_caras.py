"""Una verdura lleva un mes costando el doble de lo usual: ¿cuándo vuelve? Dice qué pasó otras veces; no anuncia nada.

Las reglas se escribieron antes de mirar cuánto duró ninguna (``docs/tablero/cadenas/metodos.md``, sección 8).

* **Lo usual** de una semana es la mediana, entre los años de antes, del precio de esas mismas nueve semanas. Hacen falta dos años. Se mira solo lo de antes del alza, para que
  el alza no se cuente a sí misma.
* Una **temporada cara** empieza la primera semana en que el promedio de cuatro semanas llega al doble de lo usual, sin otra así en las trece de antes.
* A los tres meses, a los seis y al año se mira el promedio de cuatro semanas: **volvió** (un cuarto más que lo usual, o menos), **sigue al doble**, o entre las dos. De las que
  volvieron, cuántas quedaron **más baratas que siempre**: es lo que pasaría si todos sembraran lo que estaba caro.

Uso, desde ``python/``: ``python -m enso.cadenas.temporadas_caras CARPETA antes`` solo cuenta los comienzos; sin ``antes``, abre; con ``examen``, mira si lo que empezó de julio de 2025 a
junio de 2026 cabe en lo que salió.
"""

from __future__ import annotations

import json
import math
import sys
from collections import Counter, defaultdict
from collections.abc import Callable, Iterable, Iterator, Sequence
from datetime import date, timedelta
from pathlib import Path
from typing import NamedTuple

import numpy as np

from .alzas import OTRAS
from .documento import dias
from .escasez import ALIMENTOS
from .inflacion import Ipc, carga
from .menos_llega_otra_vez import VARIEDAD

LUGAR = "lima-mayor"
#: Cuántas veces lo usual es caro, hasta cuántas es haber vuelto, y hasta cuántas es estar más barato que siempre: un cuarto más y su espejo.
CARA, VOLVIO, BARATA = 2.0, 1.25, 0.8
#: Semanas que se promedian y las que hacen falta; semanas a cada lado para lo usual y las que hacen falta de las nueve; años de antes; y semanas sin otra temporada.
MES, DEL_MES, LADO, DE_NUEVE, ANIOS, CALMA = 4, 3, 4, 5, 2, 13
ANIO = 52.18
#: Tres meses, seis y un año. Lo que decide es a los seis.
DESPUES, DECIDE = (13, 26, 52), 26
DIAS_CON_PRECIO = 2
#: Las que tardan como la papa, o más, de la siembra a la cosecha. Ninguna fila suya baja de 115 días en el cuadro 11 de la FAO (Riego y drenaje 56); ajo y olluco, 180 (INIA).
#: Limón, maracuyá, poro y las hierbas no están en ninguna de las dos fuentes: no entran aquí.
LENTAS = ("aji-fresco", "ajo", "alcachofa", "apio", "berenjena", "camote", "cebolla", "col", "coliflor", "esparrago", "olluco", "papa", "pimiento-fresco", "tomate", "yuca")
#: El SIEA va por el índice de cada alimento, en soles de hoy. El mercado, antes del SIEA, por su variedad principal y en soles de entonces: el índice de precios que se guarda empieza en 2018.
SIEA, MERCADO = "siea-precio-lima.csv.gz", "emmsa.csv.gz"
DE_SIEA, DE_MERCADO = date(2018, 12, 31), date(2012, 7, 9)
#: Los comienzos que se cuentan. De julio de 2025 a junio de 2026 quedan para el examen, y los de julio de 2026 en adelante, para la apuesta.
CUENTA, EXAMEN = (date(2017, 1, 1), date(2025, 6, 30)), (date(2025, 7, 1), date(2026, 6, 30))
VECES = 2000


class Precio(NamedTuple):
    """El precio de cada semana de una verdura, desde un lunes."""

    alimento: str
    desde: date
    semanas: np.ndarray

    def lunes(self, t: int) -> date:
        return self.desde + timedelta(days=7 * t)


class Temporada(NamedTuple):
    alimento: str
    empieza: date
    #: Cuántas veces lo usual costaba al empezar, y a las 13, 26 y 52 semanas. ``nan``: no hay con qué saberlo.
    veces: float
    despues: tuple[float, ...]

    @property
    def trimestre(self) -> tuple[int, int]:
        """Las que empiezan juntas suelen tener una misma causa."""
        return self.empieza.year, (self.empieza.month - 1) // 3


# --- Leer ------------------------------------------------------------------------------------------------------------------

def por_semana(por_dia: dict[date, float], desde: date, semanas: int) -> np.ndarray:
    juntos = defaultdict(list)
    for d, v in por_dia.items():
        juntos[(d - desde).days // 7].append(v)
    return np.array([np.mean(juntos[k]) if len(juntos[k]) >= DIAS_CON_PRECIO else np.nan for k in range(semanas)])


def _lee(ruta: Path, series: dict[str, str], desde: date, hasta: date, ipc: Ipc | None) -> list[Precio]:
    """Con ``ipc``, en soles del último día."""
    def en_soles(d: date, v: float) -> float:
        return ipc.lleva(v, d, hasta) if ipc else v
    leidos = dias(ruta, [*series.values()], LUGAR)
    semanas = (hasta - desde).days // 7 + 1
    return [Precio(a, desde, por_semana({d: en_soles(d, v) for d, v in leidos[s].items() if desde <= d <= hasta}, desde, semanas)) for a, s in series.items()]


def lee(carpeta: Path, hasta: date) -> list[Precio]:
    """Nada después de ``hasta``: lo que no toca abrir no se lee."""
    siea = _lee(carpeta / SIEA, {a: f"precio-mayor.{a}" for a in (*OTRAS, *ALIMENTOS)}, DE_SIEA, hasta, carga(carpeta))
    return siea + _lee(carpeta / MERCADO, {a: f"emmsa-precio.{a}.{v}" for a, v in VARIEDAD.items()}, DE_MERCADO, DE_SIEA - timedelta(days=1), None)


# --- Qué es usual y qué es caro ---------------------------------------------------------------------------------------------

def usual(v: np.ndarray, t: int, antes_de: int) -> float:
    """De la semana ``t``, con lo que se sabía antes de la semana ``antes_de``."""
    salen = []
    for anio in range(1, 1 + math.ceil(len(v) / ANIO)):
        centro = t - round(anio * ANIO)
        cerca = v[centro - LADO:centro + LADO + 1] if centro >= LADO and centro + LADO < antes_de else np.zeros(0)
        if np.isfinite(cerca).sum() >= DE_NUEVE:
            salen.append(np.nanmean(cerca))
    return float(np.median(salen)) if len(salen) >= ANIOS else math.nan


def _mes(v: np.ndarray, t: int) -> float:
    ultimas = v[t - MES + 1:t + 1] if MES - 1 <= t < len(v) else np.zeros(0)
    return float(np.nanmean(ultimas)) if np.isfinite(ultimas).sum() >= DEL_MES else math.nan


def veces(v: np.ndarray, t: int, antes_de: int | None = None) -> float:
    """Cuántas veces lo usual costó, en promedio, en las cuatro semanas que terminan en ``t``."""
    return _mes(v, t) / usual(v, t, t if antes_de is None else antes_de)


def comienzos(v: np.ndarray, cara: float = CARA) -> Iterator[int]:
    """La que ya venía cara cuando empieza lo que se puede medir no cuenta: no se sabe cuándo empezó."""
    todas = np.array([veces(v, t) for t in range(len(v))])
    ultima = -CALMA - 1
    for t in np.flatnonzero(todas >= cara).tolist():
        if t - ultima > CALMA and np.isfinite(todas[max(0, t - CALMA):t]).any():
            yield t
        ultima = t


def temporadas(p: Precio, cara: float = CARA) -> list[Temporada]:
    """Lo usual de después se queda con lo que se sabía al empezar."""
    return [Temporada(p.alimento, p.lunes(t), veces(p.semanas, t), tuple(veces(p.semanas, t + h, t - MES + 1) for h in DESPUES)) for t in comienzos(p.semanas, cara)]


def _entre(todas: Sequence[Temporada], de: date, a: date) -> list[Temporada]:
    return [t for t in todas if de <= t.empieza <= a]


# --- Contar ----------------------------------------------------------------------------------------------------------------

def _wilson(parte: float, n: int) -> tuple[float, float]:
    z = 1.96
    centro, lado = parte + z * z / (2 * n), z * math.sqrt(parte * (1 - parte) / n + z * z / (4 * n * n))
    return (centro - lado) / (1 + z * z / n), (centro + lado) / (1 + z * z / n)


def _sorteo(si: np.ndarray, grupos: Sequence) -> tuple[float, float]:
    """Se sortean grupos enteros: lo que empezó junto sale junto."""
    _, cual = np.unique(np.array([str(g) for g in grupos]), return_inverse=True)
    n = cual.max() + 1
    suma, cuantos = np.bincount(cual, si), np.bincount(cual)
    van = np.random.default_rng(20270101).integers(0, n, (VECES, n))
    return tuple(np.quantile(suma[van].sum(1) / cuantos[van].sum(1), (0.025, 0.975)).tolist())


def parte(ts: Sequence[Temporada], si: np.ndarray) -> dict:
    """De cada 10, con el rango más ancho: sorteando trimestres, sorteando verduras, y el de Wilson con tantos casos como trimestres."""
    trimestres = [t.trimestre for t in ts]
    rangos = [_sorteo(si, trimestres), _sorteo(si, [t.alimento for t in ts]), _wilson(float(si.mean()), len({*trimestres}))]
    return {"de 10": round(10 * float(si.mean()), 1), "rango": [round(10 * min(r[0] for r in rangos), 1), round(10 * max(r[1] for r in rangos), 1)]}


def _sabidas(ts: Sequence[Temporada], n: int) -> tuple[list[Temporada], np.ndarray]:
    quedan = [t for t in ts if math.isfinite(t.despues[n])]
    return quedan, np.array([t.despues[n] for t in quedan])


def a_las(ts: Sequence[Temporada], semanas: int) -> dict:
    quedan, v = _sabidas(ts, DESPUES.index(semanas))
    return {"casos": len(quedan), "trimestres": len({t.trimestre for t in quedan}), "volvió": parte(quedan, v <= VOLVIO), "sigue al doble": parte(quedan, v >= CARA),
            "más barata que siempre": parte(quedan, v <= BARATA), "la del medio, en veces": round(float(np.median(v)), 2)}


def cualquiera(precios: Sequence[Precio], de: date, a: date) -> dict[str, float]:
    """De cada 10 semanas cualesquiera, en cuántas el precio no pasaba de un cuarto más que lo usual, y en cuántas estaba más barato que siempre."""
    salen = [x for p in precios for t in range(len(p.semanas)) if de <= p.lunes(t) <= a and math.isfinite(x := veces(p.semanas, t))]
    return {n: round(10 * float(np.mean(np.array(salen) <= tope)), 1) for n, tope in (("volvió", VOLVIO), ("más barata que siempre", BARATA))}


def _volvio(ts: Sequence[Temporada]) -> float:
    _, v = _sabidas(ts, DESPUES.index(DECIDE))
    return round(10 * float((v <= VOLVIO).mean()), 1) if len(v) else math.nan


def sin_cada(ts: Sequence[Temporada]) -> dict[str, float]:
    """A los seis meses, sin los comienzos de cada año y sin cada verdura que empezó dos veces o más."""
    def sin(de_quien: Callable[[Temporada], object], cuales: Iterable) -> dict[str, float]:
        return {f"sin {c}": _volvio([t for t in ts if de_quien(t) != c]) for c in sorted(cuales)}
    veces_que = Counter(t.alimento for t in ts)
    return {**sin(lambda t: t.empieza.year, {t.empieza.year for t in ts}), **sin(lambda t: t.alimento, [a for a, n in veces_que.items() if n > 1])}


def resume(precios: Sequence[Precio], de: date = CUENTA[0], a: date = CUENTA[1]) -> dict:
    ts = _entre([t for p in precios for t in temporadas(p)], de, a)
    menos = _entre([t for p in precios for t in temporadas(p, 1.75)], de, a)
    return {"temporadas": len(ts), "verduras": len({t.alimento for t in ts}), **{f"a las {h}": a_las(ts, h) for h in DESPUES}, "una semana cualquiera": cualquiera(precios, de, a),
            "sin cada": sin_cada(ts), "desde 1,75 veces": _volvio(menos), "las que tardan como la papa": _volvio([t for t in ts if t.alimento in LENTAS]), "antes y después de 2019": [_volvio(_entre(ts, de, DE_SIEA)), _volvio(_entre(ts, DE_SIEA, a))]}


# --- Lo que se decide, escrito antes ---------------------------------------------------------------------------------------

#: Casos y trimestres que hacen falta; lo más ancho que puede ser el rango, de cada 10 (con 18 trimestres el de Wilson mide hasta 4,2: uno más ancho que 4,5 dice que mandan unas pocas);
#: y cuánto puede moverse la cifra al quitar un año o una verdura.
PIDE_CASOS, PIDE_TRIMESTRES, ANCHO, MUEVE = 30, 12, 4.5, 1.5


def fallas(r: dict) -> list[str]:
    """Lo que no pasó. Con una basta para no decir nada."""
    seis = r[f"a las {DECIDE}"]
    cifra, (abajo, arriba) = seis["volvió"]["de 10"], seis["volvió"]["rango"]
    def dentro(*cuales: float) -> bool:
        return all(abajo <= x <= arriba for x in cuales)
    pide = {"casos": seis["casos"] >= PIDE_CASOS and seis["trimestres"] >= PIDE_TRIMESTRES, "rango": arriba - abajo <= ANCHO, "sin cada uno": all(abs(x - cifra) <= MUEVE for x in r["sin cada"].values()),
            "desde 1,75 veces": dentro(r["desde 1,75 veces"]), "las que tardan como la papa": dentro(r["las que tardan como la papa"]), "las dos encuestas": dentro(*r["antes y después de 2019"])}
    return [n for n, pasa in pide.items() if not pasa]


def _al_menos(volvieron: int, n: int, p: float) -> float:
    return sum(math.comb(n, k) * p**k * (1 - p)**(n - k) for k in range(volvieron, n + 1))


def cabe(volvieron: int, n: int, rango: Sequence[float]) -> bool:
    """Si lo de un grupo nuevo puede salir de ese rango: por azar pasaría una de cada veinte veces o más, en el borde que más lo ayuda."""
    abajo, arriba = (x / 10 for x in rango)
    return _al_menos(volvieron, n, arriba) >= 0.05 and 1 - _al_menos(volvieron + 1, n, abajo) >= 0.05


def examen(precios: Sequence[Precio], rango: Sequence[float]) -> dict:
    """Lo que empezó después de lo que se contó. Si no cabe en ese rango, la frase no sale."""
    _, v = _sabidas(_entre([t for p in precios for t in temporadas(p)], *EXAMEN), DESPUES.index(DECIDE))
    volvieron = int((v <= VOLVIO).sum())
    return {"temporadas": len(v), "volvieron": volvieron, "cabe": cabe(volvieron, len(v), rango)}


def main(argv: list[str]) -> int:
    if len(argv) not in (1, 2):
        print(__doc__)
        return 2
    carpeta = Path(argv[0])
    precios = lee(carpeta, CUENTA[1] + timedelta(weeks=DECIDE, days=6))
    ts = _entre([t for p in precios for t in temporadas(p)], *CUENTA)
    if argv[1:] == ["antes"]:
        print(json.dumps({"temporadas": len(ts), "trimestres": len({t.trimestre for t in ts}), "verduras": len({t.alimento for t in ts})}, ensure_ascii=False))
        return 0
    r = resume(precios)
    if argv[1:] == ["examen"]:
        print(json.dumps(examen(lee(carpeta, EXAMEN[1] + timedelta(weeks=DECIDE, days=6)), r[f"a las {DECIDE}"]["volvió"]["rango"]), ensure_ascii=False))
        return 0
    print(json.dumps({"lo que no pasa": fallas(r), **r, "cada una": [[t.alimento, t.empieza.isoformat(), *(round(x, 2) for x in (t.veces, *t.despues))] for t in ts]}, ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
