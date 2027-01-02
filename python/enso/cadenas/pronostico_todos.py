"""El mismo concurso, con todos los alimentos de Lima que se pueden pronosticar y no solo con cinco.

    python -m enso.cadenas.pronostico_todos corre DATOS CORRIDAS precio-mayor [modelo…]
    python -m enso.cadenas.pronostico_todos compara DATOS CORRIDAS precio-mayor SALIDA

Qué alimentos entran se decide con lo que se sabía al empezar 2022, antes del primer lunes con nota. Un alimento sin datos un lunes calla solo: no se lleva a los
demás. Donde un modelo calla y la regla simple no, lleva el pronóstico de la regla simple, como en la vida real. No abre el examen: llega hasta 2023.
"""

from __future__ import annotations

import csv
import pickle
import sys
from concurrent.futures import ProcessPoolExecutor
from datetime import date
from functools import partial
from multiprocessing import get_context
from pathlib import Path
from typing import Callable, Sequence

import numpy as np

from . import pronostico_banco as banco
from . import pronostico_curva as curva
from . import pronostico_red as chica
from .profundo import SE_MUEVE
from .pronostico_bases import ANIO, BASES, Pregunta
from .pronostico_clasicos import CLASICOS
from .pronostico_notas import ventaja
from .pronostico_panel import DatosNoSirven, Tabla, Vista
from .pronostico_rango import que_corrige, que_corrige_lo_propio
from .pronostico_rasgos import filas
from .pronostico_var import _punto, _rellena

LUGAR, CUAL = "lima-mayor", "chronos-2-synth"
#: De las semanas que se conocían al empezar, qué parte tiene que tener dato, y cuántas por lo menos.
COMPLETA, MINIMO = 0.9, 2 * ANIO
#: Bolsas de cosas distintas: cambian con lo que les echan.
BOLSAS = ("otros-", "otras-", "codigos-", "sm-")

#: De lo que se sabía ese lunes y la pregunta, (alimento, semana, cuantil); ``nan`` en el que calla.
Todos = Callable[[Vista, Pregunta], np.ndarray]


def grupo_de(nombre: str, y: np.ndarray) -> str:
    """``entra``, ``casi no cambia`` o ``no alcanza``: lo que se dice de cada uno antes de pronosticarlo."""
    hay = np.isfinite(y) & (np.nan_to_num(y) > 0)
    if nombre.startswith(BOLSAS) or hay.sum() < MINIMO or hay.mean() < COMPLETA:
        return "no alcanza"
    d = np.diff(np.log(np.where(hay, y, np.nan)))
    return "entra" if np.nanmedian(np.abs(d)) >= SE_MUEVE else "casi no cambia"


def grupos(tabla: Tabla, grupo: str) -> dict[tuple[str, str], str]:
    vista = tabla.vista(banco.DESDE)
    return {c: grupo_de(c[0].split(".")[1], vista.de(*c)) for c in sorted(vista.claves) if c[1] == LUGAR and c[0].startswith(f"{grupo}.") and c[0].count(".") == 1}


def pregunta(tabla: Tabla, grupo: str) -> Pregunta:
    return Pregunta(tuple(c for c, g in grupos(tabla, grupo).items() if g == "entra"))


# --- Los modelos -----------------------------------------------------------------------------------------------------------

def de_a_uno(modelo: Callable[[Vista, Pregunta], np.ndarray], vista: Vista, p: Pregunta) -> np.ndarray:
    """El de siempre, alimento por alimento."""
    sale = np.full((len(p.objetivos), len(p.horizontes), len(p.niveles)), np.nan)
    for k, o in enumerate(p.objetivos):
        try:
            sale[k] = modelo(vista, p._replace(objetivos=(o,)))[0]
        except (ValueError, ArithmeticError, np.linalg.LinAlgError):
            continue  # calla ese alimento, ese lunes: queda vacío y se cuenta
    return sale


def _historias(vista: Vista, p: Pregunta) -> dict[int, np.ndarray]:
    """Las que alcanzan para pronosticar ese lunes."""
    sale = {}
    for k, o in enumerate(p.objetivos):
        try:
            sale[k] = _rellena(_punto(vista, o, True), o[0])
        except DatosNoSirven:
            continue
    return sale


def chronos(juntos: bool, vista: Vista, p: Pregunta) -> np.ndarray:
    """``juntos``: todos los alimentos son una sola historia de muchas series, y cada uno ve a los demás. Si no, cada uno solo."""
    from . import pronostico_previos as previos

    pasos, hay = max(p.horizontes), _historias(vista, p)
    dias, largo = previos._calendario(vista, p, pasos), len(vista.semanas)
    al_lado = {"past_covariates": {n: v[:largo] for n, v in dias.items()}, "future_covariates": {n: v[largo:] for n, v in dias.items()}}
    todas = np.stack(list(hay.values()))
    entran = [{"target": todas, **al_lado}] if juntos else [{"target": y, **al_lado} for y in todas]
    q, _ = previos._chronos(CUAL).predict_quantiles(entran, prediction_length=pasos, quantile_levels=list(p.niveles))
    sale = np.full((len(p.objetivos), len(p.horizontes), len(p.niveles)), np.nan)
    sale[list(hay)] = np.exp(np.sort(np.concatenate([x.numpy() for x in q]), axis=-1)[:, [h - 1 for h in p.horizontes]].astype(float))
    return sale


def red(vista: Vista, p: Pregunta) -> np.ndarray:
    """La red chica, que ya aprendía de todos: ahora también contesta por todos."""
    import torch

    torch.set_num_threads(1)
    f, cuantos = filas(vista, p, "P"), len(p.objetivos)
    t, ultima = chica._todo(f), f.z.shape[1] - 1
    redes = curva._redes(t, ultima - (vista.primera + ultima) % chica.CADA, p, curva.Brazo(), np.ones(len(f.alimentos), bool), vista.primera, None)
    hoy = chica._tensores(chica._filas_de(t, (t.semana == ultima) & (np.arange(len(f.alimentos))[:, None] < cuantos)))
    with torch.no_grad():
        z = np.mean([r(*hoy[:2]).numpy() for r in redes], axis=0).astype(float)
    base, escala = f.base[:cuantos, -1], f.escala[:cuantos, -1]
    return np.exp(base[:, None, None] + escala[:, None, None] * z)


MODELOS: dict[str, Todos] = {"ultimo-dia": partial(de_a_uno, BASES["ultimo-dia"]), "arima": partial(de_a_uno, CLASICOS["arima"]),
                             "chronos-solo": partial(chronos, False), "chronos-juntos": partial(chronos, True), "red": red}
#: Solo la red aprende de las toneladas desde 2012. Los demás, desde 2019, como cuando se eligieron para los cinco.
CON_TODA = ("red",)
#: La mediana de tres que no se parecen: la regla simple, el que llega entrenado y la red propia.
JUNTA = ("chronos-solo", "red")


# --- Correr ----------------------------------------------------------------------------------------------------------------

def _varios(tabla: Tabla, fechas: list[date], modelo: Todos, p: Pregunta) -> list[tuple[np.ndarray, np.ndarray]]:
    return [(modelo(v, p), np.array([_referencia(v, o) for o in p.objetivos])) for v in map(tabla.vista, fechas)]


def _referencia(vista: Vista, o: tuple[str, str]) -> float:
    try:
        return banco.referencia(vista, o)
    except DatosNoSirven:
        return np.nan


def corre(tabla: Tabla, nombre: str, fechas: Sequence[date], p: Pregunta, procesos: int = 4) -> banco.Corrida:
    largo = -(-len(fechas) // procesos)
    partes = [list(fechas[n:n + largo]) for n in range(0, len(fechas), largo)]
    with ProcessPoolExecutor(procesos, mp_context=get_context("spawn")) as grupo:
        hechas = [x for parte in grupo.map(_varios, *zip(*((tabla, x, MODELOS[nombre], p) for x in partes))) for x in parte]
    q, referencia = (np.stack(x) for x in zip(*hechas))
    return banco.Corrida([nombre], list(fechas), p, q[None], referencia, [])


# --- Comparar --------------------------------------------------------------------------------------------------------------

def junta(corridas: Sequence[banco.Corrida], rival: str) -> tuple[banco.Corrida, np.ndarray]:
    """Todos en una, y (lunes, alimento): dónde la regla simple pudo contestar. Lo demás no lleva nota para nadie."""
    c = banco.une(*corridas)
    simple = c.cuantiles[c.modelos.index(rival)]
    hay = np.isfinite(simple).all((-2, -1)) & np.isfinite(c.referencia)
    lleno = np.where(hay[..., None, None], simple, 1.0 + np.arange(simple.shape[-1]) * 1e-6)
    q = np.where(np.isfinite(c.cuantiles).all((-2, -1), keepdims=True) & hay[None, :, :, None, None], c.cuantiles, lleno)
    con = c._replace(cuantiles=q, referencia=np.where(hay, c.referencia, 1.0))
    tres = [con.modelos.index(m) for m in (rival, *JUNTA)]
    return con._replace(modelos=[*con.modelos, "mediana"], cuantiles=np.concatenate([q, np.median(q[tres], 0, keepdims=True)])), hay


def por_alimento(perdida: np.ndarray, rival: np.ndarray) -> list:
    """(lunes, alimento) de cada uno: la ventaja de cada alimento, con sus bloques de semanas."""
    return [ventaja(perdida[:, k], rival[:, k]) for k in range(perdida.shape[1])]


def compara(carpeta: Path, corridas: Path, grupo: str, salida: Path) -> None:
    rival, suf = banco.RIVAL[grupo], banco.CORRIGE if grupo == "precio-mayor" else banco.PROPIO
    c, hay = junta([pickle.loads(r.read_bytes()) for r in sorted(corridas.glob(f"todos-{grupo}~*.pkl"))], rival)  # noqa: S301 (las escribió ``main``)
    t = curva.corta(carpeta, grupo).solo_de(c.pregunta.objetivos)
    desde = c.origenes.index(banco.DESDE)
    n = banco.pon_notas(banco.desde((que_corrige if grupo == "precio-mayor" else que_corrige_lo_propio)(c, t)), t)
    sin = ~hay[desde:]
    perdida, en80 = (np.where(sin[None, :, :, None], np.nan, x) for x in (n.perdida, n.en80))
    de = dict(zip(c.modelos, perdida))
    salida.mkdir(parents=True, exist_ok=True)
    print(f"{grupo}: {len(c.pregunta.objetivos)} alimentos, {len(de[rival])} lunes, {100 * sin.mean():.1f} % sin dato")
    for m in sorted(de, key=lambda m: np.nanmean(de[m])):
        v = ventaja(np.nanmean(de[m], (1, 2)), np.nanmean(de[rival], (1, 2))) if m != rival else None
        print(f"{m + suf:24s} {np.nanmean(de[m]):.5f}", f"{100 * v.valor:+.1f} [{100 * v.li95:+.1f}, {100 * v.ls95:+.1f}]" if v else "la regla simple", f"80%: {np.nanmean(en80[c.modelos.index(m)]):.3f}")
    with open(salida / f"todos-{grupo}.csv", "w", encoding="utf-8", newline="") as f:
        escribe = csv.writer(f)
        escribe.writerow(["alimento", "modelo", "lunes", "perdida", "regla_simple", "gana", "li95", "ls95", "en80"])
        for m in (m for m in c.modelos if m != rival):
            for k, (serie, _) in enumerate(c.pregunta.objetivos):
                suyo, otro = (np.nanmean(de[x][:, k], -1) for x in (m, rival))
                con = np.isfinite(suyo) & np.isfinite(otro)
                v = ventaja(suyo[con], otro[con])
                escribe.writerow([serie.split(".")[1], m, int(con.sum()), *(f"{x:.5f}" for x in (suyo[con].mean(), otro[con].mean(), v.valor, v.li95, v.ls95, np.nanmean(en80[c.modelos.index(m)][:, k])))])


def main(argv: list[str]) -> int:
    if len(argv) < 4 or argv[0] not in ("corre", "compara") or argv[3] not in banco.RIVAL:
        print(__doc__)
        return 2
    carpeta, corridas, grupo = Path(argv[1]), Path(argv[2]), argv[3]
    if argv[0] == "compara":
        compara(carpeta, corridas, grupo, Path(argv[4]))
        return 0
    corta = curva.corta(carpeta, grupo)
    p, toda = pregunta(corta, grupo), curva.tabla(carpeta, grupo) if set(argv[4:]) & {*CON_TODA} else None
    corridas.mkdir(parents=True, exist_ok=True)
    for nombre in argv[4:] or [banco.RIVAL[grupo], *(m for m in MODELOS if m not in banco.RIVAL.values())]:
        c = corre(toda if nombre in CON_TODA else corta, nombre, banco.origenes(), p)
        (corridas / f"todos-{grupo}~{nombre}.pkl").write_bytes(pickle.dumps(c))
        print(f"{grupo} {nombre}: {len(p.objetivos)} alimentos, calla {100 * (~np.isfinite(c.cuantiles[0]).all((-2, -1))).mean():.1f} %")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
