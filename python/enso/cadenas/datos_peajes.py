"""Camiones que pasaron por cada peaje, por mes: la medida más directa de cuánto cerró una vía de verdad.

Dos registros abiertos: el del MTC, de todos los peajes desde 2014, y el de OSITRAN, de los concesionados, que llega unos meses más cerca de hoy. Donde
los dos informan dan lo mismo, así que el de OSITRAN solo **sigue** al del MTC en los peajes en que su último año en común coincide.

**Los ceros del registro no son «no pasó nadie».** Son meses en que el peaje no cobró: lo quemaron, lo suspendieron o cambió de concesión. No se escriben.
"""

from __future__ import annotations

import csv
import io
from collections import defaultdict
from datetime import date, timedelta
from typing import Iterator

from .datos_base import Fila, codigo, ficha

#: Días entre el cierre de un trimestre y el día en que se subió: 66 en el registro del MTC (marzo de 2026), 61 en el de OSITRAN (septiembre).
ATRASO = 70
#: Un mes que no llega a esta parte de lo usual del peaje es un mes cobrado a medias; se deja, porque también es lo que hace un bloqueo.
IGUALES, EN_COMUN = 0.02, 12
NOMBRES = {"corcona": "corcona-concesion", "casaracra": "casaracra-concesion", "quiulla": "quiulla-concesion", "uchumayo": "uchumayo-concesion",
           "jahuay": "jahuay-chincha", "olmos": "desvio-olmos", "sullana": "piura-sullana", "bayovar": "cruce-bayovar", "camana": "camana",
           "pampa-galeras": "pampa-galera", "paraiso": "el-paraiso", "serpentin": "serpentin-de-pasamayo", "variante": "variante-de-pasamayo",
           "pomahuaca": "pomahuaca-pucara", "pampamarca": "pampamarca-chalhuanca", "pichirhua": "pichirhua-casinchihua", "menocucho": "menocucho-quirihuac",
           "ccasacancha": "ccasacancha-huillque", "utcubamba": "utcubamba-bagua", "km402": "vesique-km402-760", "matarani": "matarani-concesion"}
Meses = dict[date, int]


def _filas(crudo: bytes) -> Iterator[dict[str, str]]:
    try:
        texto = crudo.decode("utf-8-sig")
    except UnicodeDecodeError:
        texto = crudo.decode("latin-1")
    yield from csv.DictReader(io.StringIO(texto), delimiter=";")


def _entero(texto: str | None) -> int:
    """«24 644» → 24644. El registro separa los miles con un espacio que no se parte."""
    return int("".join(c for c in texto or "" if c.isdigit()) or 0)


def del_mtc(crudo: bytes) -> dict[tuple[str, str], Meses]:
    """(peaje, departamento) → mes → vehículos pesados. Un peaje que cambió de administrador sale dos veces en el mes del cambio: se suman."""
    peajes: dict = defaultdict(lambda: defaultdict(int))
    for f in _filas(crudo):
        dep = codigo(f["DEPARTAMENTO"] or "")
        if dep and f["ANIO"]:
            peajes[ficha(f["NOMBRE_PEAJE"]), dep][date(int(f["ANIO"]), int(f["MES"]), 1)] += _entero(f["VEH_PESADOS_TOTAL"])
    return peajes


def de_ositran(crudo: bytes) -> dict[str, Meses]:
    peajes: dict = defaultdict(lambda: defaultdict(int))
    for f in _filas(crudo):
        if f["TIPO_VEHICULO"] == "PESADO":
            nombre = ficha(f["PEAJE"])
            peajes[NOMBRES.get(nombre, nombre)][date(int(f["ANIO"]), int(f["MES"]), 1)] += _entero(f["CANTIDAD"])
    return peajes


def _sigue(mtc: Meses, ositran: Meses) -> Meses:
    """Los meses de OSITRAN posteriores al último del MTC, si en su último año en común los dos dicen lo mismo."""
    comunes = sorted(m for m in mtc if mtc[m] and ositran.get(m))[-EN_COMUN:]
    if len(comunes) < EN_COMUN or any(abs(ositran[m] / mtc[m] - 1) > IGUALES for m in comunes):
        return {}
    return {m: n for m, n in ositran.items() if m > max(mtc)}


def publicado(mes: date) -> date:
    """El trimestre se sube entero: enero se conoce junto con marzo."""
    ultimo = 3 * ((mes.month - 1) // 3) + 3
    cierre = date(mes.year + ultimo // 12, ultimo % 12 + 1, 1) - timedelta(days=1)
    return cierre + timedelta(days=ATRASO)


def series(mtc: bytes, ositran: bytes) -> Iterator[Fila]:
    nuevos = de_ositran(ositran)
    for (peaje, dep), meses in del_mtc(mtc).items():
        for mes, n in {**meses, **_sigue(meses, nuevos.get(peaje, {}))}.items():
            if n:
                yield Fila(f"trafico.pesados.{peaje}", dep, mes, n, publicado(mes))
