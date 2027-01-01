"""Un precio al por mayor saltó: ¿compro hoy o espero una semana? Dice qué pasó otras veces; no anuncia nada.

La regla se escribió antes de abrir los datos y la repitió quien valida, con otro programa (``docs/tablero/cadenas/metodos.md``, sección 5). Un **alza de golpe** son dos días
de mercado seguidos a 1,5 veces lo usual o más, sin otro día así en las cuatro semanas anteriores, cuando tres días de mercado antes el precio estaba a 1,2 veces o menos.
**Lo usual** es la mediana de los 28 días que terminan cuatro antes.

A diario se mira solo si saltó uno de los cinco. Cuántas veces bajó o subió después viene contado en ``CUENTA``, de 31 verduras que no son ellos. En enero se vuelve a contar::

    cd python && python -m enso.cadenas.alzas CARPETA      # con siea-precio-lima.csv.gz: escribe la cuenta nueva, sin frase ni firma

Sin las dos no sale ningún aviso: las pone quien valida.
"""

from __future__ import annotations

import json
import math
import sys
from bisect import bisect_right
from collections import defaultdict
from datetime import date, timedelta
from pathlib import Path
from statistics import fmean, median
from typing import Callable, Iterable, Iterator, NamedTuple, Optional

import numpy as np

from .documento import ALIMENTOS, dias

CUENTA = Path(__file__).resolve().parents[1] / "data" / "cadenas" / "alzas.json"
ARCHIVO, SERIE, LUGAR = "siea-precio-lima.csv.gz", "precio-mayor", "lima-mayor"
SUBE, CERCA, ATRAS = 1.5, 1.2, 3
#: Lo usual: de 31 a 4 días antes, con 12 precios o más. Dos días de mercado son seguidos si hay cuatro días o menos entre ellos.
DESDE, HASTA, PRECIOS, SEGUIDOS = 31, 4, 12, 4
CALLA, SEMANA = timedelta(days=28), timedelta(days=7)
#: Cuánto se mueve para decir que bajó o subió, en %. Cuántos días vale un precio. Un alza cuenta si después hubo tres precios en dos semanas: sin ellos no se sabe qué pasó.
MUEVE, VALE, DESPUES = 10, 4, 3
#: Las alzas que empiezan en las mismas cuatro semanas suelen tener una misma causa: juntas cuentan una vez.
BLOQUE = 28
OTRAS = ("acelga", "aji-fresco", "ajo", "albahaca", "alcachofa", "apio", "arveja-verde", "berenjena", "beterraga", "caigua", "camote", "choclo", "col", "coliflor", "culantro", "esparrago", "espinaca",
         "haba-grano-verde", "huacatay", "lechuga", "maracuya", "nabo", "olluco", "pepinillo", "perejil", "pimiento-fresco", "poro", "rabanito", "vainita", "yuca", "zapallo")
#: Lo firmado. De 2026 se abrió solo de enero a octubre, una vez, y no entra en la cuenta.
DE, A = date(2019, 1, 1), date(2025, 10, 31)
#: Pasado este tiempo la cuenta ya no vale: falta la de enero.
VENCE = timedelta(days=400)


class Precios(NamedTuple):
    """Los días de mercado, en orden, y el precio de cada uno."""

    dias: list[date]
    valores: list[float]

    @classmethod
    def de(cls, por_dia: dict[date, float]) -> Precios:
        orden = sorted(por_dia)
        return cls(orden, [por_dia[d] for d in orden])

    def usual(self, i: int) -> Optional[float]:
        cerca = self.valores[max(0, i - DESDE):i], self.dias[max(0, i - DESDE):i]
        previos = [v for v, d in zip(*cerca) if HASTA <= (self.dias[i] - d).days <= DESDE]
        return median(previos) if len(previos) >= PRECIOS else None

    def a_una_semana(self, i: int) -> Optional[float]:
        """Cuánto cambió a los siete días, en %: con el último precio, si no es de hace más de cuatro días."""
        hasta = self.dias[i] + SEMANA
        j = bisect_right(self.dias, hasta) - 1
        return 100 * (self.valores[j] / self.valores[i] - 1) if j > i and (hasta - self.dias[j]).days <= VALE else None


class Salto(NamedTuple):
    #: El primer día arriba está en ``i``; el segundo, que lo confirma, en ``i + 1``.
    i: int
    usual: float


def _seguido(p: Precios, i: int, alto: float) -> bool:
    """El día siguiente de mercado, arriba también: un precio mal escrito dura uno."""
    return i + 1 < len(p.dias) and p.valores[i + 1] >= alto and (p.dias[i + 1] - p.dias[i]).days <= SEGUIDOS


def saltos(p: Precios) -> Iterator[Salto]:
    """Las alzas de golpe. La que subió de a pocos no sale, y tampoco deja empezar otra hasta cuatro semanas después."""
    ultimo = date.min
    for i in range(ATRAS, len(p.dias)):
        usual = p.usual(i)
        if usual is None or p.valores[i] < SUBE * usual:
            continue
        if p.dias[i] - ultimo > CALLA and _seguido(p, i, SUBE * usual) and p.valores[i - ATRAS] <= CERCA * usual:
            yield Salto(i, usual)
        ultimo = p.dias[i]


# --- El aviso de hoy --------------------------------------------------------------------------------------------------------

def _firmada(cuenta: dict, hoy: date) -> dict:
    if not (cuenta.get("firma") and cuenta.get("frase")):
        raise ValueError("la cuenta de las alzas de golpe no trae su frase y su firma")
    if hoy - date.fromisoformat(cuenta["hecha"]) > VENCE:
        raise ValueError(f"la cuenta de las alzas de golpe es del {cuenta['hecha']}: falta volver a contar en enero")
    return cuenta


def _de_diez(x: dict) -> dict:
    """La cifra y su rango, de cada 10, como se dicen."""
    return {k: [round(z) for z in v] if isinstance(v, list) else round(v) for k, v in x.items()}


def _veces(p: Precios, s: Salto) -> float:
    """A cuántas veces lo usual llegó, el más alto de sus dos primeros días: hay alzas chicas el primero y enormes el segundo."""
    return round(max(p.valores[s.i:s.i + 2]) / s.usual, 1)


def _tamano(otras: list[float], esta: float) -> dict:
    """``mitad``: la del medio de las que se contaron. ``asi``: cuántas fueron como esta o más. Si casi ninguna, la cuenta es de alzas más chicas, y hay que decirlo."""
    return {"mitad": round(median(otras), 1), "asi": sum(v >= esta for v in otras)}


def aviso(alimento: str, p: Precios, cuenta: dict, hoy: date) -> Optional[dict]:
    """Vale una semana desde el día que confirma el alza, que es desde donde se contó. Si el precio ya volvió, no hay nada que decidir."""
    ultimo = next(reversed(list(saltos(p))), None)
    if ultimo is None:
        return None
    hasta, ahora = p.dias[ultimo.i + 1] + SEMANA, p.valores[-1] / ultimo.usual
    if hasta < hoy or ahora <= CERCA:
        return None
    return {"id": f"alza-{alimento}", "clase": "alza", "alimento": alimento, "nodo": f"precio-{alimento}", "evidencia": "cuenta", "firma": cuenta["firma"], "frase": cuenta["frase"],
            "salto": {"fecha": p.dias[ultimo.i].isoformat(), "veces": _veces(p, ultimo)}, "ahora": {"fecha": p.dias[-1].isoformat(), "veces": round(ahora, 1)},
            "desde": p.dias[ultimo.i + 1].isoformat(), "hasta": hasta.isoformat(), "despues": _de_diez(cuenta["despues"]), "cualquiera": _de_diez(cuenta["cualquiera"]),
            "cuenta": {**{k: cuenta[k] for k in ("casos", "verduras", "desde", "hasta", "hecha")}, **_tamano(cuenta["veces"], _veces(p, ultimo))}}


def _precios(carpeta: Path, cuales: Iterable[str], corte: date) -> dict[str, Precios]:
    leidos = dias(carpeta / ARCHIVO, [f"{SERIE}.{a}" for a in cuales], LUGAR)
    return {s.split(".")[1]: Precios.de({d: v for d, v in por_dia.items() if d <= corte}) for s, por_dia in leidos.items()}


def arma(carpeta: Path, corte: date, ruta: Path = CUENTA) -> dict:
    """La lista ``avisos`` del documento, casi siempre vacía, y hasta qué día llegan los precios. ``corte``: el último día con datos completos."""
    hoy, precios = corte + timedelta(days=1), _precios(carpeta, ALIMENTOS, corte)
    cuenta = _firmada(json.loads(ruta.read_text(encoding="utf-8")), hoy)
    salen = [aviso(a, precios[a], cuenta, hoy) for a in ALIMENTOS]
    return {"avisos": [x for x in salen if x]}


def hasta_cuando(carpeta: Path, corte: date) -> str:
    return max(p.dias[-1] for p in _precios(carpeta, ALIMENTOS, corte).values()).isoformat()


# --- La cuenta de cada enero ------------------------------------------------------------------------------------------------

def _se_sigue(p: Precios, i: int) -> bool:
    return sum(0 < (d - p.dias[i]).days <= 14 for d in p.dias[i + 1:i + 16]) >= DESPUES


def _contadas(p: Precios, desde: date, hasta: date) -> list[Salto]:
    """Las alzas que entran: el día que las confirma, desde donde se cuenta la semana, está en las fechas, y después hubo precios."""
    return [s for s in saltos(p) if desde <= p.dias[s.i + 1] <= hasta and _se_sigue(p, s.i + 1)]


def _casos(precios: dict[str, Precios], desde: date, hasta: date) -> tuple[int, list[list[float]]]:
    """Cuántas alzas, y por bloque, cuánto cambió el precio una semana después de cada una."""
    alzas, bloques = [(p, i) for p in precios.values() for i in (s.i + 1 for s in _contadas(p, desde, hasta))], defaultdict(list)
    for p, i in alzas:
        if (cambio := p.a_una_semana(i)) is not None:
            bloques[(p.dias[i].toordinal() - 1) // BLOQUE].append(cambio)
    return len(alzas), [*bloques.values()]


def _wilson(parte: float, n: int, z: float = 1.96) -> tuple[float, float]:
    medio, ancho = parte + z * z / 2 / n, z * math.sqrt(parte * (1 - parte) / n + z * z / 4 / n / n)
    return (medio - ancho) / (1 + z * z / n), (medio + ancho) / (1 + z * z / n)


def _con_rango(bloques: list[list[float]], cumple: Callable[[float], bool]) -> list[float]:
    """De cada 10, cada bloque una vez. El rango de 95 % es el más ancho de dos: volver a sortear los bloques, y el de Wilson."""
    partes = np.array([fmean(map(cumple, b)) for b in bloques])
    sorteos = partes[np.random.default_rng(1).integers(0, len(partes), (2000, len(partes)))].mean(axis=1)
    menos, mas = _wilson(float(partes.mean()), len(partes))
    return [round(10 * float(x), 1) for x in (partes.mean(), min(np.quantile(sorteos, 0.025), menos), max(np.quantile(sorteos, 0.975), mas))]


def _baja(c: float) -> bool:
    return c <= -MUEVE


def _sube(c: float) -> bool:
    return c >= MUEVE


def cuenta(precios: dict[str, Precios], desde: date, hasta: date, hecha: date) -> dict:
    """Después de un alza de golpe y, al lado, desde cualquier día de mercado: sin eso no se sabe si 5 de cada 10 es mucho."""
    casos, bloques = _casos(precios, desde, hasta)
    de_cada = [[c for i, d in enumerate(p.dias) if desde <= d <= hasta and (c := p.a_una_semana(i)) is not None] for p in precios.values()]
    return {"hecha": hecha.isoformat(), "desde": desde.isoformat(), "hasta": hasta.isoformat(), "verduras": len(precios), "casos": casos, "bloques": len(bloques),
            "veces": sorted(_veces(p, s) for p in precios.values() for s in _contadas(p, desde, hasta)),
            "despues": {"baja": _con_rango(bloques, _baja), "sube": _con_rango(bloques, _sube)},
            "cualquiera": {k: round(10 * fmean(fmean(map(f, cs)) for cs in de_cada), 1) for k, f in (("baja", _baja), ("sube", _sube))}, "frase": None, "firma": None}


def main(argv: list[str]) -> int:
    if len(argv) not in (1, 2):
        print(__doc__)
        return 2
    hasta = date.fromisoformat(argv[1]) if len(argv) == 2 else A
    nueva = cuenta(_precios(Path(argv[0]), OTRAS, date.max), DE, hasta, date.today())
    CUENTA.write_text(json.dumps(nueva, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(json.dumps(nueva, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
