"""Lo de hoy que no es del SIEA: los cortes de vías, por dónde viene cada alimento y el diésel, como partes del documento de «Cómo se conecta».

El equipo ya los deja en dos ramas, ``data-vias-mtc`` y ``data-combustibles``: de ahí se leen, y no se pregunta otra vez a la fuente. Lo que no cambia de un
día a otro está en ``enso/data/cadenas/``: las rutas a Lima (``tools/cadenas_rutas.py``) y los conteos de cortes de 2025 y 2026, para decir cuántos son lo usual.
"""

from __future__ import annotations

import csv
import gzip
import json
import re
import subprocess
from collections import defaultdict
from datetime import date, timedelta
from pathlib import Path
from typing import Callable

import httpx

from enso.cadenas import datos_caminos, datos_hoy, origenes
from enso.cadenas.datos_base import lee, lunes
from enso.cadenas.refresco import FuenteCambio
from enso.tablero.ext_base import FuenteCaida

REPO = "PillB/observatorio-enso-peru"
VIAS, COMBUSTIBLES = "data-vias-mtc", "data-combustibles"
FIJOS = Path(__file__).resolve().parents[1] / "enso" / "data" / "cadenas"
VISOR = Path(__file__).resolve().parents[2] / "public" / "assets" / "tablero" / "combustibles" / "visor.json"
#: Los alimentos con ruta en la pantalla.
ALIMENTOS = ("papa", "limon", "cebolla", "zanahoria", "tomate")
#: Una semana con menos días que estos no dice cuánto suele llegar.
DIAS_DE_SEMANA = 6
#: El diésel del país no se duplica de una lectura a la otra: en marzo de 2026, la peor racha, subió 54 % en cuatro semanas. Un galón son casi cuatro litros.
OTRA_UNIDAD = 2
#: (rama, archivo) → su texto.
Trae = Callable[[str, str], str]


def _entrega(rama: str) -> str:
    """El número de la última entrega de una rama. Los archivos se piden por él: por el nombre de la rama se podrían mezclar dos entregas."""
    r = subprocess.run(["git", "ls-remote", f"https://github.com/{REPO}", f"refs/heads/{rama}"], capture_output=True, text=True, timeout=60, check=False)
    if not (visto := re.match(r"[0-9a-f]{40}", r.stdout)):
        raise FuenteCaida(f"la rama {rama} no está", r.stderr[:200])
    return visto[0]


def de_github(cliente: httpx.Client) -> Trae:
    entregas: dict[str, str] = {}

    def trae(rama: str, archivo: str) -> str:
        entregas[rama] = entregas.get(rama) or _entrega(rama)
        r = cliente.get(f"https://raw.githubusercontent.com/{REPO}/{entregas[rama]}/{archivo}")
        if r.status_code != 200:
            raise FuenteCaida(f"no se pudo leer {archivo} de {rama}", f"HTTP {r.status_code}")
        return r.text
    return trae


def _columnas(texto: str, pide: set[str], archivo: str) -> str:
    lineas = csv.reader(texto.splitlines())
    if faltan := pide - set(next(lineas, [])):
        raise FuenteCambio(f"a {archivo} le falta {', '.join(sorted(faltan))}")
    if next(lineas, None) is None:
        raise FuenteCaida(f"{archivo} vino sin filas")
    return texto


def _del_dia(nodo: dict, hoy: date) -> date:
    """El día del último dato, si todavía sirve."""
    dia = date.fromisoformat(nodo["hoy"]["fecha"])
    if not hoy - timedelta(days=nodo["maxDias"]) <= dia <= hoy:
        raise FuenteCaida(f"el último dato de «{nodo['nombre']}» es del {dia} y hoy es {hoy}")
    return dia


def _semanas(historia: Path) -> dict[str, dict[date, float]]:
    """Alimento → lunes → toneladas, solo de las semanas con casi todos sus días."""
    dias: dict[str, dict[date, list[float]]] = defaultdict(lambda: defaultdict(list))
    for f in lee(historia / "siea-ingreso.csv.gz"):
        if (que := f.serie.removeprefix("ingreso.")) in ALIMENTOS:
            dias[que][lunes(f.fecha)].append(f.valor)
    return {que: {semana: sum(t) for semana, t in suyas.items() if len(t) >= DIAS_DE_SEMANA} for que, suyas in dias.items()}


def _caminos(historia: Path, csv_vias: str, vias: dict, dia: date) -> dict:
    rutas = datos_caminos.caminos((FIJOS / "rutas-a-lima.csv").read_text(encoding="utf-8"), json.loads(gzip.decompress((FIJOS / "rutas-a-lima.json.gz").read_bytes())))
    (hay, sin_lugar), (medias, _) = datos_caminos.cortes(csv_vias), datos_caminos.cortes(csv_vias, "restringido")
    if len(hay) + sin_lugar != vias["hoy"]["valor"]:
        raise FuenteCaida(f"el reporte de vías del {dia} cuenta {vias['hoy']['valor']} cortes y vias_mtc.csv trae {len(hay) + sin_lugar}")
    de, semanas = origenes.lee(historia, ALIMENTOS), _semanas(historia)
    return {"caminos": [datos_caminos.arma(que, dia, de[que], semanas[que], rutas, hay, medias) for que in ALIMENTOS]}


def caminos_y_vias(trae: Trae, historia: Path, hoy: date) -> dict[str, dict]:
    """``vias`` y ``caminos``. En ``historia`` están ``siea-ingreso.csv.gz`` y ``siea-origen.csv.gz``: cuánto suele mandar cada lugar en esta época."""
    reportes = _columnas(trae(VIAS, "vias_mtc_reportes.csv"), datos_hoy.DE_REPORTES, "vias_mtc_reportes.csv")
    csv_vias = _columnas(trae(VIAS, "vias_mtc.csv"), datos_caminos.DE_VIAS, "vias_mtc.csv")
    vias = datos_hoy.vias(reportes, datos_hoy.conteos((FIJOS / "vias-mimp.csv").read_text(encoding="utf-8")))
    return {"vias": {"nodos": [vias]}, "caminos": _caminos(historia, csv_vias, vias, _del_dia(vias, hoy))}


def _precio(texto: str) -> dict[str, float]:
    """Día → soles por galón, del ``precios.json`` de la rama."""
    try:
        leido = json.loads(texto)
        return {date.fromisoformat(leido["registrosHasta"][:10]).isoformat(): float(leido["pais"]["diesel"][0])}
    except (KeyError, IndexError, TypeError, ValueError) as exc:
        raise FuenteCambio(f"precios.json ya no trae el diésel del país como antes: {exc!r}"[:200]) from exc


def diesel(trae: Trae, hoy: date, antes: dict | None = None) -> dict[str, dict]:
    """``antes``: la parte de ayer, que trae la serie. La rama solo guarda el último día. Sin ella se empieza por la de la página de combustibles."""
    serie = antes["nodos"][0]["serie"] if antes else datos_hoy.del_visor(json.loads(VISOR.read_text(encoding="utf-8")))
    nuevo = _precio(trae(COMBUSTIBLES, "precios.json"))
    nodo, previo = datos_hoy.diesel(serie, nuevo), datos_hoy.diesel(serie)["hoy"]
    if not previo["valor"] / OTRA_UNIDAD < nodo["hoy"]["valor"] < previo["valor"] * OTRA_UNIDAD:
        raise FuenteCambio(f"el diésel pasó de {previo['valor']} ({previo['fecha']}) a {nodo['hoy']['valor']} ({nodo['hoy']['fecha']}): parece otra unidad")
    _del_dia(nodo, hoy)
    return {"diesel": {"nodos": [nodo]}}
