"""¿Cómo se enlaza un mes con el que sigue? La prueba de ``caminos_nino``, con cada año de 1951 a 2025 escondido.

Desde el diciembre de antes se pronostican los nueve meses que siguen, con la historia sin ese año. Los valores de cada mes son los mismos en los tres juegos; cambia quién va con quién:
**sueltos** (cada mes a la suerte), **enlazados** (como se enlazó lo que se aparta un año de otro) y **en orden** (el más caliente lo es todos los meses). Se mide cuánto yerra cada juego en
«cuántos meses de enero a setiembre fueron cálidos» (CRPS: el error de un pronóstico que da muchos valores). La regla se escribió antes de correrla: ``docs/tablero/cadenas/caminos-de-el-nino.md``.

Uso: ``python -m enso.cadenas.caminos_nino_prueba ICEN.json``
"""

from __future__ import annotations

import json
import sys
from datetime import date
from pathlib import Path

import numpy as np

from .caminos_nino import anos_de, historia
from .datos_calido import CALIDO, serie

HASTA, CAMINOS = 9, 1000


def crps(salen: np.ndarray, fue: float) -> float:
    """Cuánto yerra un pronóstico de muchos valores: cerca de lo que fue y sin abrirse de más."""
    s, n = np.sort(salen), len(salen)
    return float(abs(s - fue).mean() - ((2 * np.arange(1, n + 1) - n - 1) * s).sum() / n**2)


def _puestos(x: np.ndarray) -> np.ndarray:
    return x.argsort(0).argsort(0)


def juegos(resto: np.ndarray, azar: np.random.Generator) -> dict[str, np.ndarray]:
    """Qué puesto toma cada camino en cada mes."""
    enlace = np.linalg.cholesky(np.corrcoef(_puestos(resto), rowvar=False) + 1e-9 * np.eye(resto.shape[1]))
    return {"sueltos": _puestos(azar.random((CAMINOS, HASTA))), "enlazados": _puestos(azar.standard_normal((CAMINOS, HASTA)) @ enlace.T),
            "en orden": np.tile(np.arange(CAMINOS)[:, None], (1, HASTA))}


def un_ano(icen: dict[date, float], ano: int, azar: np.random.Generator) -> dict[str, float]:
    """El error de cada juego ese año, pronosticado sin él."""
    h = historia(icen, sin=ano)
    valores = np.quantile(h.resto[:, :HASTA], (np.arange(CAMINOS) + 0.5) / CAMINOS, axis=0) + (h.empieza + icen[date(ano - 1, 12, 1)] * h.por_grado)[:HASTA]
    fue = sum(icen[date(ano, m, 1)] > CALIDO for m in range(1, HASTA + 1))
    return {n: crps((np.take_along_axis(valores, p, 0) > CALIDO).sum(1).astype(float), fue) for n, p in juegos(h.resto[:, :HASTA], azar).items()}


def compara(a: np.ndarray, b: np.ndarray, azar: np.random.Generator, veces: int = 4000) -> list[float]:
    """Cuánto menos yerra ``a`` que ``b``, en %, y su rango volviendo a sortear los años."""
    cual = azar.integers(0, len(a), (veces, len(a)))
    baja = 100 * (a[cual].mean(1) / b[cual].mean(1) - 1)
    return [round(float(x), 1) for x in (100 * (a.mean() / b.mean() - 1), *np.quantile(baja, [0.025, 0.975]))]


def prueba(icen: dict[date, float]) -> dict:
    azar = np.random.default_rng(13)
    anos = anos_de(icen)
    errores = [un_ano(icen, a, azar) for a in anos]
    todos, calidos = np.ones(len(anos), dtype=bool), np.array([icen[date(a - 1, 12, 1)] > CALIDO for a in anos])
    e = {n: np.array([x[n] for x in errores]) for n in errores[0]}
    pares = [("enlazados", "sueltos"), ("en orden", "sueltos"), ("enlazados", "en orden")]
    return {nombre: {"anos": int(cuales.sum()), "error": {n: round(float(v[cuales].mean()), 2) for n, v in e.items()},
                     **{f"{a} contra {b}": compara(e[a][cuales], e[b][cuales], azar) for a, b in pares}} for nombre, cuales in (("todos", todos), ("diciembre cálido", calidos))}


if __name__ == "__main__":
    print(json.dumps(prueba(serie(json.loads(Path(sys.argv[1]).read_text(encoding="utf-8")))), ensure_ascii=False, indent=1))
