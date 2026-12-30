"""Las vías de «Alimentos y combustibles» se leen de la tabla del MTC. Los cierres esperados se leyeron a mano del libro del 30 de diciembre."""

from __future__ import annotations

import csv
import gzip
import io
import json
import math
import re

import pytest
from test_tablero_pantallas import ROOT
from test_tablero_publico_alimentos import CIERRES_DEL_MTC

from enso.tablero import entradas
from enso.tablero.ext_base import FuenteCaida
from tools import alimentos_vias

PANORAMA = ROOT / "public/assets/tablero/alimentos/panorama.json"
TABLA = ROOT / "python/tests/fixtures/tablero/externo/vias-mtc-2026-12-30.csv.gz"
LIBRO = "https://cdn.www.gob.pe/uploads/document/file/1/reporte.xlsx"


def filas() -> list[dict]:
    return list(csv.DictReader(io.StringIO(gzip.decompress(TABLA.read_bytes()).decode())))


def carpeta(donde, las: list[dict], dia: str = "2026-12-30", dichos: tuple | None = None):
    """La rama de datos: la tabla y su lista de reportes. ``dichos``: los totales del resumen del MTC, si no son los de la tabla."""
    las = [{**f, "ultimo_reporte": f"{dia} dia", "fuente": LIBRO} for f in las]
    cerrados = sum(f["estado"] == "interrumpido" for f in las)
    dichos = dichos or (cerrados, len(las) - cerrados)
    texto = io.StringIO()
    w = csv.DictWriter(texto, las[0].keys())
    w.writeheader()
    w.writerows(las)
    (donde / "vias_mtc.csv").write_text(texto.getvalue(), encoding="utf-8")
    (donde / "vias_mtc_reportes.csv").write_text(f"reporte,fuente,interrumpidos,restringidos\n{dia} dia,{LIBRO},{dichos[0]},{dichos[1]}\n", encoding="utf-8")
    return donde


def en_blanco() -> dict:
    """El documento sin ningún cierre: lo que la herramienta diga tiene que salir de la tabla."""
    doc = json.loads(PANORAMA.read_text(encoding="utf-8"))
    for d in doc["departamentos"]:
        for e in d["acceso"]["entradas"]:
            e["estado"] = "abierta"
    return doc


def corre(donde, las: list[dict], **otros) -> dict:
    return alimentos_vias.pone_al_dia(en_blanco(), carpeta(donde, las, **otros))[0]


def con(doc: dict, estado: str) -> set[tuple]:
    return {(e["ruta"], *sorted(e["tramo"])) for d in doc["departamentos"] for e in d["acceso"]["entradas"] if e["estado"] == estado}


def test_con_el_reporte_del_30_salen_cerradas_las_cinco_que_dice_el_libro(tmp_path):
    doc = corre(tmp_path, filas())
    assert con(doc, "cerrada") == {(r, *sorted(t)) for r, *t in CIERRES_DEL_MTC}
    assert {("PE-1S", "Caravelí", "Nazca"), ("PE-4B", "Huancabamba", "Lambayeque")} <= con(doc, "restringida")


def test_la_foto_del_repositorio_es_lo_que_da_la_herramienta(tmp_path):
    assert corre(tmp_path, filas())["departamentos"] == json.loads(PANORAMA.read_text(encoding="utf-8"))["departamentos"]


def test_un_cierre_dentro_de_un_departamento_no_cierra_sus_entradas(tmp_path):
    """Quebrada Honda está en Atico, en la Panamericana, al sur de la capital de Caravelí: no corta el camino que viene de Nazca."""
    honda = [f for f in filas() if f["codigo"] == "VIALES-006971"]
    assert [(f["distrito"], f["estado"]) for f in honda] == [("Atico", "interrumpido")] and con(corre(tmp_path, honda), "cerrada") == set()


def test_la_ruta_mal_escrita_no_esconde_un_corte(tmp_path):
    """El reporte da Chala en la PE-1N, que va de Lima al norte. Su punto está en la PE-1S."""
    chala = next(f for f in filas() if f["codigo"] == "VIALES-007170")
    assert chala["ruta"] == "PE-1N"
    assert con(corre(tmp_path, [{**chala, "estado": "interrumpido"}]), "cerrada") == {("PE-1S", "Caravelí", "Nazca")}


def test_cuando_el_mtc_reabre_un_tramo_su_entrada_deja_de_estar_cerrada(tmp_path):
    parinas = next(f for f in filas() if f["codigo"] == "VIALES-007168")
    tumbes = ("PE-1N", "Contralmirante Villar", "Talara")
    assert tumbes in con(corre(tmp_path, [parinas]), "cerrada")
    assert tumbes in con(corre(tmp_path, [{**parinas, "estado": "restringido"}]), "restringida")
    assert tumbes in con(corre(tmp_path, [f for f in filas() if f is not parinas and f["codigo"] != "VIALES-007168"]), "abierta")


def test_la_fecha_es_la_del_reporte(tmp_path):
    doc = corre(tmp_path, filas(), dia="2026-12-31")
    assert {f["id"]: f["datosHasta"] for f in doc["fuentes"]}["acceso"] == "2026-12-31"
    assert [f for f in doc["fuentes"] if f["id"] != "acceso"] == [f for f in en_blanco()["fuentes"] if f["id"] != "acceso"]


@pytest.mark.parametrize("cambia, dice", [
    ({"dia": "2026-12-29"}, "la página ya tiene el del 2026-12-30"),
    ({"dichos": (25, 134)}, "el resumen del MTC dice"),
])
def test_un_reporte_viejo_o_que_no_cuadra_no_toca_la_pagina(tmp_path, capsys, cambia, dice):
    pagina = tmp_path / "panorama.json"
    pagina.write_bytes(PANORAMA.read_bytes())
    assert alimentos_vias.main(["--tabla", str(carpeta(tmp_path, filas(), **cambia)), "--panorama", str(pagina)]) == 1
    assert pagina.read_bytes() == PANORAMA.read_bytes() and dice in capsys.readouterr().out


def test_sin_la_tabla_o_sin_coordenadas_tampoco(tmp_path):
    with pytest.raises(FuenteCaida, match="no está la tabla"):
        alimentos_vias.pone_al_dia(en_blanco(), tmp_path)
    with pytest.raises(FuenteCaida, match="coordenadas"):
        corre(tmp_path, [{k: v for k, v in f.items() if k != "latitud"} for f in filas()])


def test_un_cierre_sin_punto_se_avisa(tmp_path):
    una = {**filas()[0], "estado": "interrumpido", "latitud": "", "codigo": "VIALES-1"}
    assert alimentos_vias.pone_al_dia(en_blanco(), carpeta(tmp_path, [una]))[1] == ["VIALES-1"]


def test_cada_entrada_de_la_pagina_tiene_su_camino():
    doc = en_blanco()
    pares = {(frozenset((d["codigo"], e["desde"])), e["ruta"], frozenset(e["tramo"])) for d in doc["departamentos"] for e in d["acceso"]["entradas"]}
    assert pares == {(frozenset(t["departamentos"]), t["ruta"], frozenset(t["tramo"])) for t in entradas.trazos()}
    assert all(any(x["rutas"] for x in t["lineas"]) for t in entradas.trazos())


def _esfera(a, b) -> float:
    """La distancia entre dos puntos por la fórmula del semiverseno: otra cuenta que la de ``entradas``."""
    (x1, y1), (x2, y2) = (tuple(map(math.radians, p)) for p in (a, b))
    return 2 * 6_371_000 * math.asin(math.sqrt(math.sin((y2 - y1) / 2) ** 2 + math.cos(y1) * math.cos(y2) * math.sin((x2 - x1) / 2) ** 2))


@pytest.mark.parametrize("punto, cercano", [((-76.5, -11.99), (-76.5, -12.0)), ((-77.02, -12.01), (-77.0, -12.0))])
def test_la_distancia_a_una_linea(punto, cercano):
    """A mitad de una línea de oeste a este el punto más cercano está en frente; pasada la punta, es la punta."""
    assert entradas.distancia(punto, [[-77.0, -12.0], [-76.0, -12.0]]) == pytest.approx(_esfera(punto, cercano), rel=0.005)


def test_la_publicacion_renueva_las_vias_antes_de_revisar_el_sitio():
    flujo = (ROOT / ".github/workflows/observatory.yml").read_text(encoding="utf-8")
    paso = flujo.index("python -m tools.alimentos_vias")
    assert paso < flujo.index("browser-checks.sh -m \"nucleo and browser\"") and re.search(r"trae-rama\.sh data-vias-mtc", flujo[:paso])
