"""Cuando una semana llega poco a Lima, ¿cuánto tarda en volver? Cuenta lo que pasó; no anuncia nada.

La pregunta se escribió antes de abrir los datos, con el visto bueno de quien valida: ``docs/tablero/cadenas/metodos.md``, sección 5. Una **caída** es la primera semana
con 15 % menos que lo usual; **volvió** es la primera, después, a 5 % por debajo de lo usual o mejor. Dentro de una caída no empieza otra. Las que empiezan en semana de
feriado van aparte.

Uso, desde ``python/``: ``python -m enso.cadenas.escasez CARPETA``, con la carpeta que trae ``siea-ingreso.csv.gz``.
"""

from __future__ import annotations

import json
import math
import sys
from collections import Counter
from datetime import date, timedelta
from pathlib import Path
from typing import Iterable, NamedTuple, Optional, Sequence

import numpy as np

from . import crecimiento, origenes

ALIMENTOS = ("papa", "cebolla", "limon", "tomate", "zanahoria")
CAE, VUELVE, SEMANAS, DE_DIEZ = -15.0, -5.0, 8, 0.8
#: 2026 lo mira quien valida, y desde el 29 de junio es emergencia: se lista y no se cuenta.
HASTA = date(2025, 12, 22)
SEMANA = timedelta(days=7)
#: Feriados con fecha fija: mes, día y desde qué año. Jueves y Viernes Santo se calculan.
FIJOS = ((1, 1, 0), (5, 1, 0), (6, 7, 2024), (6, 29, 0), (7, 23, 2023), (7, 28, 0), (7, 29, 0), (8, 6, 2022), (8, 30, 0), (10, 8, 0), (11, 1, 0), (12, 8, 0), (12, 9, 2022), (12, 25, 0))


class Caida(NamedTuple):
    alimento: str
    empieza: date
    #: En cuántas semanas volvió. ``None`` si la serie se acabó antes: ``seguida`` dice cuántas se miraron.
    duro: Optional[int]
    seguida: int
    feriado: bool
    #: Cuánto faltaba, en %, en la semana en que empezó y en las siguientes, hasta 8.
    faltaba: tuple[float, ...]


# --- El calendario ---------------------------------------------------------------------------------------------------------

def pascua(anio: int) -> date:
    """El algoritmo gregoriano anónimo (Meeus, Jones y Butcher)."""
    a, b, c = anio % 19, anio // 100, anio % 100
    h = (19 * a + b - b // 4 - (b - (b + 8) // 25 + 1) // 3 + 15) % 30
    k = (32 + 2 * (b % 4) + 2 * (c // 4) - h - c % 4) % 7
    m = (a + 11 * h + 22 * k) // 451
    n = h + k - 7 * m + 114
    return date(anio, n // 31, n % 31 + 1)


def semanas_de_feriado(anios: Iterable[int]) -> set[date]:
    """Los lunes de las semanas con un feriado nacional de lunes a sábado."""
    dias = [d for a in anios for d in (pascua(a) - timedelta(days=3), pascua(a) - timedelta(days=2), *(date(a, m, d) for m, d, desde in FIJOS if a >= desde))]
    return {d - timedelta(days=d.weekday()) for d in dias if d.weekday() < 6}


# --- De las toneladas a las caídas -----------------------------------------------------------------------------------------

def apartado(llego: dict[date, Optional[float]], crece: dict[date, float]) -> dict[date, float]:
    """Cuánto se apartó cada semana de lo usual, en %, con la misma vara de la pantalla."""
    validas = {s for s, v in llego.items() if v is not None}
    usuales = {s: origenes.usual(llego, s, validas, crece[s]) for s in sorted(validas) if s in crece}
    return {s: 100 * (llego[s] / u - 1) for s, u in usuales.items() if u}


def caidas(alimento: str, aparta: dict[date, float], feriados: set[date], cae: float = CAE, vuelve: float = VUELVE) -> list[Caida]:
    """Una semana sin dato no empieza una caída ni la termina."""
    semanas, salen, i = sorted(aparta), [], 1
    while i < len(semanas):
        if aparta[semanas[i]] > cae or aparta[semanas[i - 1]] <= cae:
            i += 1
            continue
        fin = next((j for j in range(i + 1, len(semanas)) if aparta[semanas[j]] >= vuelve), None)
        hasta = semanas[-1] if fin is None else semanas[fin]
        pasaron = (hasta - semanas[i]).days // 7
        salen.append(Caida(alimento, semanas[i], None if fin is None else pasaron, pasaron, semanas[i] in feriados,
                           tuple(aparta.get(semanas[i] + SEMANA * k, math.nan) for k in range(SEMANAS + 1))))
        i = len(semanas) if fin is None else fin + 1
    return salen


def ya_de_dos(lista: Sequence[Caida], cae: float = CAE) -> list[Caida]:
    """Las que a la segunda semana seguían igual de abajo, contadas desde esa segunda."""
    return [c._replace(duro=c.duro and c.duro - 1, seguida=c.seguida - 1, faltaba=c.faltaba[1:]) for c in lista if c.faltaba[1] <= cae]


# --- Cuántas de cada 10 ----------------------------------------------------------------------------------------------------

def volvieron(lista: Sequence[Caida]) -> list[float]:
    """Qué parte había vuelto a la semana 1, 2… 8. Una cuyo final no se vio cuenta mientras se la siguió (Kaplan y Meier)."""
    quedan, salen = 1.0, []
    for k in range(1, SEMANAS + 1):
        en_juego = sum(c.seguida >= k for c in lista)
        quedan *= 1 - sum(c.duro == k for c in lista) / en_juego if en_juego else 1.0
        salen.append(1 - quedan)
    return salen


def wilson(parte: float, casos: int, z: float = 1.96) -> tuple[float, float]:
    medio, ancho = (parte + z * z / 2 / casos) / (1 + z * z / casos), z / (1 + z * z / casos) * math.sqrt(parte * (1 - parte) / casos + (z / 2 / casos) ** 2)
    return medio - ancho, medio + ancho


def campania(semana: date) -> int:
    """De julio a junio; lleva el año en que termina."""
    jueves = semana + timedelta(days=3)
    return jueves.year + (jueves.month >= 7)


def rangos(lista: Sequence[Caida], semilla: int = 1, veces: int = 2000) -> list[tuple[float, float]]:
    """El más ancho de dos rangos de 95 %: volver a sortear bloques de alimento y campaña, y contar casos. El primero solo se queda corto cerca de 0 y de 10."""
    bloques: dict[tuple[str, int], list[Caida]] = {}
    for c in lista:
        bloques.setdefault((c.alimento, campania(c.empieza)), []).append(c)
    grupos, rng = list(bloques.values()), np.random.default_rng(semilla)
    sorteos = [volvieron([c for g in rng.integers(0, len(grupos), len(grupos)) for c in grupos[g]]) for _ in range(veces)]
    bajo, alto = np.percentile(sorteos, [2.5, 97.5], axis=0)
    return [(min(a, w[0]), max(b, w[1])) for a, b, w in zip(bajo.tolist(), alto.tolist(), (wilson(p, len(lista)) for p in volvieron(lista)))]


def semanas_hasta(partes: Sequence[float], meta: float = DE_DIEZ) -> Optional[int]:
    """Las primeras semanas en que ya volvió esa parte. ``None`` si en 8 no se llegó."""
    return next((k for k, p in enumerate(partes, 1) if p >= meta - 1e-9), None)


def por_azar(aparta: dict[str, dict[date, float]], feriados: set[date], veces: int = 9999, semilla: int = 2) -> np.ndarray:
    """Qué parte vuelve en una semana si las semanas de cada alimento van en cualquier orden dentro de su campaña. El feriado viaja con su semana."""
    rng, salen = np.random.default_rng(semilla), []
    for _ in range(veces):
        lista: list[Caida] = []
        for a, serie in aparta.items():
            semanas = sorted(serie)
            de = np.array([campania(s) for s in semanas])
            orden = np.lexsort((rng.random(len(semanas)), de))
            lista += caidas(a, {s: serie[semanas[j]] for s, j in zip(semanas, orden)}, {s for s, j in zip(semanas, orden) if semanas[j] in feriados})
        salen.append(volvieron([c for c in lista if not c.feriado])[0])
    return np.array(salen)


def _de_diez(partes: Iterable[float]) -> list[float]:
    return [round(10 * float(p), 1) for p in partes]


def _faltaba(lista: Sequence[Caida]) -> list[list[int]]:
    """De la semana en que empezó a cuatro después: el caso del medio, y entre qué y qué estuvieron 8 de cada 10."""
    return [[round(float(x)) for x in np.nanpercentile([c.faltaba[k] for c in lista], [10, 50, 90])] for k in range(5)]


def cuenta(lista: Sequence[Caida]) -> dict:
    """Con menos de 10 casos se listan y no se dice «N de cada 10»."""
    sale: dict = {"casos": len(lista), "porAlimento": dict(Counter(c.alimento for c in lista))}
    if len(lista) < 10:
        return {**sale, "lista": [[c.alimento, c.empieza.isoformat(), c.duro] for c in lista]}
    partes, (abajo, arriba) = volvieron(lista), zip(*rangos(lista))
    return {**sale, "volvieron": _de_diez(partes), "abajo": _de_diez(abajo), "arriba": _de_diez(arriba), "semanas": semanas_hasta(partes),
            "semanasRango": [semanas_hasta(arriba), semanas_hasta(abajo)], "faltaba": _faltaba(lista)}


# --- Los archivos ----------------------------------------------------------------------------------------------------------

def llegaron(filas: Iterable[tuple[str, date, float]]) -> dict[str, dict[date, Optional[float]]]:
    """Alimento → lunes → toneladas de la semana entera. ``None`` si le falta un día."""
    dias: dict[str, dict[date, list[float]]] = {a: {} for a in ALIMENTOS}
    for serie, dia, v in filas:
        if (a := serie.partition(".")[2]) in dias:
            dias[a].setdefault(dia - timedelta(days=dia.weekday()), []).append(v)
    return {a: {s: sum(v) if len(v) == 7 else None for s, v in semanas.items()} for a, semanas in dias.items()}


def lee(carpeta: Path, hasta: date = HASTA) -> dict[str, dict[date, float]]:
    """Alimento → lunes → cuánto se apartó de lo usual."""
    crece = crecimiento.carga(carpeta)
    return {a: {s: v for s, v in apartado(x, crece).items() if s <= hasta} for a, x in llegaron(crecimiento.por_dia(carpeta / crecimiento.ARCHIVO)).items()}


def resume(aparta: dict[str, dict[date, float]], feriados: set[date]) -> dict:
    todas = [c for a, s in aparta.items() for c in caidas(a, s, feriados)]
    fuera = [c for c in todas if not c.feriado]
    return {"fueraDeFeriado": cuenta(fuera), "enFeriado": cuenta([c for c in todas if c.feriado]), "yaDeDosSemanas": cuenta(ya_de_dos(fuera)),
            "sinCebolla": cuenta([c for c in fuera if c.alimento != "cebolla"])}


def main(argv: list[str]) -> int:
    if len(argv) != 1:
        print(__doc__)
        return 2
    aparta, feriados = lee(Path(argv[0])), semanas_de_feriado(range(2018, HASTA.year + 2))
    azar, sale = por_azar(aparta, feriados), resume(aparta, feriados)
    una = volvieron([c for a, s in aparta.items() for c in caidas(a, s, feriados) if not c.feriado])[0]
    lejos = abs(azar - azar.mean()) >= abs(una - azar.mean()) - 1e-12
    print(json.dumps({**sale, "porAzar": {"enUnaSemana": round(10 * float(azar.mean()), 1), "entre": [round(10 * float(x), 1) for x in np.percentile(azar, [2.5, 97.5])],
                                          "p": round(float((1 + lejos.sum()) / (1 + len(azar))), 4)}}, ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
