"""Qué parte de cada alimento viene de lugares con lluvia dañina esta semana. Es lo único de ``efectos.json`` que cambia a diario.

Todo lo que necesita la historia (cuánta lluvia hace daño en cada lugar, cuánto suele mandar cada uno, lo más que se vio) se calcula al volver a medir los vínculos y queda en
``FIJO``, que viene con el código. A diario solo hace falta ``LLUVIA`` con las últimas semanas: ``lluvia.total.imerg-<alimento>, provincia, lunes, milímetros, publicado``.
"""

from __future__ import annotations

import csv
import gzip
import json
from datetime import date, timedelta
from pathlib import Path

import numpy as np

from . import efectos_lluvia as campo
from .efectos_enlaces import muestra
from .efectos_panel import ALTA, JUEVES, PISO_MM, percentiles
from .pronostico_panel import DatosNoSirven, lunes_de, semana_de

FIJO, LLUVIA = "lluvia-que-hace-dano.json", "clima-lluvia-imerg-alimento.csv.gz"
SATELITE = campo.Corte("imerg")
#: Una semana que terminó hace más de estos días ya no es «esta semana».
VENCE = 14


def que_hace_dano(datos: Path) -> dict[str, dict]:
    """Alimento → ``masVisto`` y, por lugar: ``desde`` cuántos milímetros, ``sobre`` cuántos según el día del año, y qué ``parte`` de Lima manda en cada mes.

    Todo con el mismo satélite que trae la lluvia de hoy, y en la misma versión. Los pluviómetros marcan otras semanas (62,6 de cada 100 en la papa, contra 51,9): con ellos de
    vara, «nunca visto» diría en qué se diferencian dos aparatos y no si llueve más que antes.
    """
    todos, maximo = np.arange(1, 367), campo.expuesto(datos, SATELITE)[muestra().calendario.anio >= campo.PRIMER_ANIO_E2, :, 0].max(0)
    suelen, sale = [campo.suelen_mandar(datos, mes) for mes in range(1, 13)], {}
    for j, a in enumerate(campo.ALIMENTOS):
        lugares = campo.provincias(datos, a, SATELITE.cuales)
        mm, primera = campo.milimetros(datos, SATELITE.fuente, a, lugares)
        c, dano = campo.calendario(primera, len(mm)), np.maximum(campo.cuanto_dana(datos, a, SATELITE, lugares), PISO_MM)
        raras = percentiles(mm, c, (ALTA,), todos)[ALTA]
        sale[a] = {"masVisto": round(100 * float(maximo[j]), 1),
                   "lugares": {x: {"desde": round(float(dano[k]), 3), "sobre": raras[:, k].round(4).tolist(), "parte": [round(m[a][x], 5) for m in suelen]} for k, x in enumerate(lugares)}}
    return sale


def _ultimas(datos: Path, corte: date, lugares: dict[str, dict]) -> tuple[date, dict[tuple[str, str], float]]:
    """La última semana entera que trae todos los lugares: su lunes, y los milímetros de cada (alimento, lugar)."""
    hasta, claves = lunes_de(semana_de(corte + timedelta(days=1)) - 1), {(f"lluvia.total.{SATELITE.fuente}-{a}", x): (a, x) for a, y in lugares.items() for x in y}
    desde, mm = hasta - timedelta(days=VENCE), {}
    with gzip.open(datos / LLUVIA, "rt", encoding="utf-8", newline="") as f:
        for serie, lugar, lunes, valor, *_ in csv.reader(f):
            if (serie, lugar) in claves and desde.isoformat() <= lunes <= hasta.isoformat():
                mm.setdefault(lunes, {})[claves[serie, lugar]] = float(valor)
    enteras = [s for s, x in mm.items() if len(x) == len(claves)]
    if not enteras:
        raise DatosNoSirven(f"{LLUVIA} no trae ninguna semana con sus {len(claves)} lugares entre el {desde} y el {hasta}")
    return date.fromisoformat(max(enteras)), mm[max(enteras)]


def hoy_de_la_lluvia(datos: Path, corte: date) -> dict[str, dict]:
    """Alimento → el ``hoy`` de sus vínculos con la lluvia (``lluvia>abasto-<alimento>`` y ``lluvia>precio-<alimento>``). ``corte``: el último día con datos completos."""
    fijo = json.loads((datos / FIJO).read_text(encoding="utf-8"))
    lunes, mm = _ultimas(datos, corte, {a: x["lugares"] for a, x in fijo.items()})
    jueves, sale = lunes + timedelta(days=JUEVES), {}
    for a, suyo in fijo.items():
        con = [x for x, u in suyo["lugares"].items() if mm[a, x] >= u["desde"] and mm[a, x] > u["sobre"][jueves.timetuple().tm_yday - 1]]
        parte = round(100 * sum(suyo["lugares"][x]["parte"][jueves.month - 1] for x in con), 1)
        sale[a] = {"parte": parte, "provincias": con, "desde": lunes.isoformat(), "hasta": (lunes + timedelta(days=6)).isoformat(), "fuente": "NASA, satélite IMERG",
                   "aviso": "El satélite no ve toda la lluvia fuerte: en diciembre de 2026 se le escapó buena parte de la que midieron los pluviómetros. Puede ser más",
                   "masVisto": suyo["masVisto"], "nuncaVisto": parte > suyo["masVisto"]}
    return sale
