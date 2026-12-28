"""Cuánto se equivoca la posición futura de una tormenta, y cuántas siguen siendo la misma. Lo usa ``tormentas_ajuste``.

    python -m tools.tormentas_pistas --cache CARPETA [--cada 5]     # escribe CARPETA/pistas.json

Cada tormenta vista a una hora en punto se sigue imagen por imagen hacia adelante, por superposición. El error se mide solo
en las que siguen: por eso se da siempre junto con la parte que siguió. Se compara con dejarla donde estaba.
"""

from __future__ import annotations

import argparse
import json
import sys
from concurrent.futures import ProcessPoolExecutor
from datetime import date
from pathlib import Path

import numpy as np

from enso.tormentas import celulas, malla, movimiento
from enso.tormentas.rasgos import region
from tools.tormentas_ajuste import PRIMERA, abrir_dia, horas_del_dia

PASOS = 12  # dos horas
MINUTOS = (30, 60, 120)
COLUMNAS = ("region", "minutos", "sigue", "error", "error_quieta")


def seguir(t: celulas.Tormenta, silueta: np.ndarray, despues: list[celulas.Manchas]) -> list[tuple[float, ...]]:
    """Una fila por imagen hasta que deja de reconocerse: si sigue, y a cuántos km quedó del centro previsto y del inicial."""
    lugar, filas = float(region()[tuple(int(x) for x in t.centro)]), []
    for paso, m in enumerate(despues, 1):
        cual = celulas.la_misma(celulas.corrida(silueta, t.velocidad, -1), m)
        if cual is None:
            filas += [(lugar, 10 * p, 0, np.nan, np.nan) for p in range(paso, len(despues) + 1)]
            break
        silueta, centro = m.etiqueta == cual, m.datos[cual][0]
        previsto = t.dentro_de(10 * paso)
        filas.append((lugar, 10 * paso, 1, malla.KM * np.hypot(previsto[0] - centro[0], previsto[1] - centro[1]),
                      malla.KM * np.hypot(t.centro[0] - centro[0], t.centro[1] - centro[1])))
    return filas


def dia(ruta: Path) -> np.ndarray:
    lluvia, _ = abrir_dia(ruta)
    horas, hay, filas = horas_del_dia(date.fromisoformat(ruta.stem)), np.isfinite(lluvia).any((1, 2)), []
    for k in range(PRIMERA, PRIMERA + 144, 6):
        if not hay[k - 3:k + PASOS + 1].all():
            continue
        v = movimiento.flujo(horas[k - 3:k + 1], [np.nan_to_num(x) for x in lluvia[k - 3:k + 1]])
        ahora = celulas.manchas(lluvia[k])
        despues = [celulas.manchas(lluvia[k + p]) for p in range(1, PASOS + 1)]
        numero = {datos[0]: cual for cual, datos in ahora.datos.items()}
        for t in celulas.tormentas([horas[k]], [lluvia[k]], v):
            if malla.peru()[tuple(int(x) for x in t.centro)]:
                filas += seguir(t, ahora.etiqueta == numero[t.centro], despues)
    return np.array(filas, np.float32).reshape(-1, len(COLUMNAS))


def resumen(filas: np.ndarray) -> dict:
    salen = {}
    for nombre, sirve in (("peru", filas[:, 0] >= 0), ("costa", filas[:, 0] <= 1)):
        salen[nombre] = {}
        for minutos in MINUTOS:
            f = filas[sirve & (filas[:, 1] == minutos)]
            siguen = f[f[:, 2] == 1]
            salen[nombre][str(minutos)] = {
                "tormentas": len(f), "siguenPct": round(100 * len(siguen) / len(f)),
                "errorKm": [int(x) for x in np.rint(np.percentile(siguen[:, 3], (50, 90)))],
                "errorQuietaKm": [int(x) for x in np.rint(np.percentile(siguen[:, 4], (50, 90)))]}
    return salen


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--cache", type=Path, required=True)
    ap.add_argument("--cada", type=int, default=5, help="uno de cada tantos días")
    ap.add_argument("--procesos", type=int, default=2)
    a = ap.parse_args(argv)
    rutas = sorted(a.cache.glob("20*[0-9].npz"))[::a.cada]
    with ProcessPoolExecutor(a.procesos) as grupo:
        r = resumen(np.concatenate(list(grupo.map(dia, rutas))))
    doc = {"dias": [x.stem for x in rutas], **r}
    (a.cache / "pistas.json").write_text(json.dumps(doc, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(json.dumps(r, ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
