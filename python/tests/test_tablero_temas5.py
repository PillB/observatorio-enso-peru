"""Los datos fijos de los cinco temas del Tablero contra la fuente de la que se copiaron: nombres de provincia y personas por
departamento. Un código mal copiado pintaría otra provincia, y una población vieja cambiaría quién encabeza el dengue.
La lógica se prueba con ``tablero-cinco-temas.test.mjs``; las pantallas, con ``test_tablero_pantallas.py``.
"""

from __future__ import annotations

import csv
import json
import subprocess
from collections import Counter
from pathlib import Path

from test_geo_console import _need_node

RAIZ = Path(__file__).resolve().parents[2]


def test_las_provincias_y_la_poblacion_son_las_de_sus_fuentes():
    modulo = (RAIZ / "public/assets/js/tablero/lugares-peru.js").as_uri()
    r = subprocess.run([_need_node(), "--input-type=module", "-e", f"import * as L from '{modulo}'; console.log(JSON.stringify([L.PROVINCIA, L.POBLACION]))"], capture_output=True, text=True, timeout=30)
    assert r.returncode == 0, r.stderr
    provincias, poblacion = json.loads(r.stdout)
    with (RAIZ / "public/assets/historico/indicadores-provincia.csv").open(encoding="utf-8-sig", newline="") as f:
        de_la_fuente = {x["codigo"]: x["nombre"] for x in csv.DictReader(f) if x["nivel"] == "provincia"}
    assert provincias == de_la_fuente and len(provincias) == 196
    suma: Counter[str] = Counter()
    for codigo, d in json.loads((RAIZ / "python/enso/tablero/datos/den_base.json").read_text(encoding="utf-8"))["distritos"].items():
        suma[codigo[:2]] += d["poblacion"]
    assert poblacion == dict(suma) and len(poblacion) == 25


def test_la_gente_por_distrito_y_las_viviendas_son_las_de_sus_fuentes():
    """Con estas cifras el mapa dice qué parte de un departamento está en aviso y cuántas conexiones hay sin agua por mil viviendas."""
    modulo = (RAIZ / "public/assets/js/tablero/poblacion-distritos.js").as_uri()
    r = subprocess.run([_need_node(), "--input-type=module", "-e", f"import * as L from '{modulo}'; console.log(JSON.stringify([Object.fromEntries(L.GENTE), L.VIVIENDAS]))"], capture_output=True, text=True, timeout=30)
    assert r.returncode == 0, r.stderr
    gente, viviendas = json.loads(r.stdout)
    distritos = json.loads((RAIZ / "python/enso/tablero/datos/den_base.json").read_text(encoding="utf-8"))["distritos"]
    assert gente == {c: d["poblacion"] for c, d in distritos.items()} and len(gente) == 1891
    suma: Counter[str] = Counter()
    for codigo, d in distritos.items():
        suma[codigo[:2]] += d["viviendas"]
    assert viviendas == dict(suma) and len(viviendas) == 25
