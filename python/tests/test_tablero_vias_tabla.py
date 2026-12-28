"""Las vías del MTC según la tabla del equipo (``ext_mtc_tabla``).

La tabla es la real de la rama ``data-vias-mtc``, al reporte de la mañana del 26 de diciembre de 2026. Las cifras esperadas son las del
resumen que el propio MTC puso en ese libro: 6 interrumpidas y 118 restringidas.
"""

from __future__ import annotations

import csv
import gzip
import io
from collections import Counter

import pytest
from enso.tablero import ext_mtc, ext_mtc_tabla
from enso.tablero.ext_base import FuenteCaida
from tests.test_tablero_externo import FIXTURES
from tests.test_tablero_externo_servicios import PAGINA, con

CUERPO = gzip.decompress((FIXTURES / "vias-mtc-2026-12-26.csv.gz").read_bytes())
AHORA = "2026-12-27T01:00:00Z"
ENLACE = "https://cdn.www.gob.pe/uploads/document/file/1/1-reporte-del-coe-mtc-{}-manana.xlsx"
CAIDO = FuenteCaida("se cortó la conexión")


def _tabla(cambia=lambda f: f) -> bytes:
    filas = list(csv.DictReader(io.StringIO(CUERPO.decode("utf-8-sig"))))
    salida = io.StringIO()
    out = csv.DictWriter(salida, filas[0].keys())
    out.writeheader()
    out.writerows(filter(None, (cambia(dict(f)) for f in filas)))
    return salida.getvalue().encode()


def _de_noche(f: dict) -> dict:
    return f | {"ultimo_reporte": f["ultimo_reporte"].replace("26 dia", "26 noche")}


def _vias(cuerpo=CUERPO, pagina=ENLACE.format("26-12-26"), ahora=AHORA, estado=None):
    return con(ext_mtc.vias, {ext_mtc_tabla.CLAVE: cuerpo, "mtc-pagina.html": pagina}, ahora, {} if estado is None else estado)


def _hechos(cuerpo=CUERPO) -> dict[str, dict]:
    estado: dict = {}
    _vias(cuerpo, estado=estado)
    return {h["id"]: h for h in estado["mtc"]["hechos"]}


def test_la_tabla_cuadra_con_el_resumen_del_mtc_y_el_libro_no_se_baja():
    ids, lectura, pedidos = _vias()
    assert (ids["vias:PE"]["valor"], ids["vias:PE"]["denominador"], lectura.avisos) == (6, 124, [])
    assert [ids[f"vias:{c}"]["valor"] for c in ("04", "21", "14", "20", "15")] == [2, 2, 1, 1, 0]
    assert pedidos == ["vias-mtc.csv", "mtc-pagina.html"]
    assert Counter(h["familia"] for h in _hechos().values()) == {"tramo": 6, "via-limitada": 16, "via-demora": 102}


def test_de_un_tramo_salen_su_ruta_su_kilometro_y_desde_cuando_esta_asi():
    atico, quiroz = _hechos()["VIALES-006971"], _hechos()["VIALES-007033"]
    assert (atico["lugar"], atico["codigo"], atico["via"], atico["km"]) == ("Atico (Arequipa)", "040303", "Panamericana Sur", "km 722+800 a 735+000")
    assert (atico["dia"], atico["libro"]) == ("2026-12-26", "2026-12-01")  # estaba restringida y volvió a cerrarse
    assert (quiroz["dia"], quiroz["alterna"], quiroz["tramo"]) == ("2026-12-08", "Pte Quiroz - Jambur", "Tambo Grande - Puente Macará")


def test_dos_kilometrajes_del_mismo_punto_no_se_mezclan():
    """``km_inicio`` y ``km_fin`` decían 41,7 y 1074,32: un tramo de mil kilómetros."""
    assert _hechos()["VIALES-007009"]["km"] == "km 41+700 a 41+900"


@pytest.mark.parametrize("inicio, fin, dicho", [("255.66", "256.2", "km 255+660 a 256+200"), ("780.05", "", "km 780+050"), ("", "", "sin kilómetro en el reporte")])
def test_sin_kilometro_en_el_sector_valen_las_columnas(inicio, fin, dicho):
    cuerpo = _tabla(lambda f: f | {"sector": "Chacaneque", "km_inicio": inicio, "km_fin": fin})
    assert _hechos(cuerpo)["VIALES-007136"]["km"] == dicho


@pytest.mark.parametrize("ubigeo, codigo", [("210308", "210308"), ("", "21"), ("219999", "21"), ("040206", "21")])
def test_un_distrito_que_no_existe_o_es_de_otro_departamento_no_se_usa(ubigeo, codigo):
    cuerpo = _tabla(lambda f: f | ({"ubigeo": ubigeo} if f["codigo"] == "VIALES-007136" else {}))
    assert _hechos(cuerpo)["VIALES-007136"]["codigo"] == codigo


def test_lo_que_entendio_el_modelo_no_cambia_nada():
    assert _hechos(_tabla(lambda f: f | {"paso_texto": "libre", "revisar": "si"})) == _hechos()


@pytest.mark.parametrize("cuerpo, libro, hasta", [
    (CUERPO, "26-12-26", "2026-12-26T05:00:00Z"), (_tabla(_de_noche), "26-12-26", "2026-12-26T17:00:00Z"), (CUERPO, "25-12-26", "2026-12-26T05:00:00Z")])
def test_vale_la_tabla_si_su_reporte_es_igual_o_mas_nuevo(cuerpo, libro, hasta):
    ids, _, pedidos = _vias(cuerpo, ENLACE.format(libro))
    assert ids["vias:PE"]["datosHasta"] == hasta and "mtc-reporte.xlsx" not in pedidos


def test_si_el_libro_es_mas_nuevo_vale_el_libro():
    libro = (FIXTURES / "mtc-reporte.xlsx").read_bytes()
    ids, lectura, _ = con(ext_mtc.vias, {ext_mtc_tabla.CLAVE: _tabla(_de_noche), "mtc-pagina.html": ENLACE.format("27-12-26"), "mtc-reporte.xlsx": libro},
                          "2026-12-27T14:00:00Z", {})
    assert (ids["vias:PE"]["valor"], ids["vias:PE"]["datosHasta"], lectura.avisos) == (7, "2026-12-27T05:00:00Z", [])


def test_el_libro_toma_de_la_tabla_desde_cuando_esta_cerrada_una_via():
    """Sin memoria de la corrida anterior, el libro solo da la fecha del primer daño: decía 1 de diciembre."""
    estado: dict = {}
    pagina = ENLACE.format("27-12-26")
    libro = (FIXTURES / "mtc-reporte.xlsx").read_bytes()
    con(ext_mtc.vias, {ext_mtc_tabla.CLAVE: CUERPO, "mtc-pagina.html": pagina, "mtc-reporte.xlsx": libro}, "2026-12-27T14:00:00Z", estado)
    assert next(h for h in estado["mtc"]["hechos"] if h["id"] == "VIALES-006971")["dia"] == "2026-12-26"


def _sin(columna: str) -> bytes:
    return CUERPO.replace(columna.encode(), b"otra", 1)


@pytest.mark.parametrize("cuerpo, porque", [
    (CAIDO, "se cortó"), (_sin("estado_desde"), "ya no trae"), (_tabla(lambda f: f | {"ultimo_reporte": "ayer"}), "de qué reporte"),
    (_tabla(lambda f: f | ({"ultimo_reporte": "2026-12-26 noche"} if f["codigo"] == "VIALES-007136" else {})), "a medias"),
    (_tabla(lambda f: f | {"vigente": "no"}), "a medias"), (_tabla(lambda f: f | {"estado": "normal"}), "a medias"),
    (_tabla(lambda f: f | {"fuente": "https://otro.pe/x.xlsx"}), "no enlaza"), (_tabla(lambda f: f | {"departamento": "Atlántida"}), "desconocido"),
    (_tabla(lambda f: f | {"ultimo_reporte": "2026-12-30 dia"}), "futura")])
def test_una_tabla_que_no_sirve_deja_el_libro_y_lo_avisa(cuerpo, porque):
    libro = (FIXTURES / "mtc-reporte.xlsx").read_bytes()
    ids, lectura, _ = con(ext_mtc.vias, {ext_mtc_tabla.CLAVE: cuerpo, "mtc-pagina.html": PAGINA, "mtc-reporte.xlsx": libro}, "2026-12-24T14:00:00Z", {})
    assert ids["vias:PE"]["valor"] == 7 and porque in lectura.avisos[0][1]


def test_si_falla_la_pagina_del_mtc_basta_con_la_tabla():
    ids, lectura, _ = _vias(pagina=CAIDO)
    assert ids["vias:PE"]["valor"] == 6 and "vale la tabla" in lectura.avisos[0][1]
    with pytest.raises(FuenteCaida, match="se cortó"):
        _vias(CAIDO, CAIDO)


@pytest.mark.parametrize("ahora, estado", [("2026-12-28T05:00:00Z", "vigente"), ("2026-12-28T05:00:01Z", "atrasado")])
def test_con_mas_de_36_horas_la_tabla_sale_atrasada(ahora, estado):
    """El reporte de la noche cuenta desde el mediodía: el MTC no dice su hora."""
    assert _vias(_tabla(_de_noche), ahora=ahora)[0]["vias:PE"]["estado"] == estado


def test_cada_nombre_de_ruta_es_el_que_escribe_el_mtc():
    """En los reportes del 24 al 26 de diciembre; la vista por ruta los busca con ese nombre."""
    rutas = Counter(h["via"] for h in _hechos().values() if not h["via"].startswith("PE-"))
    assert rutas == {"Panamericana Norte": 10, "Panamericana Sur": 4, "Carretera Central": 2, "Corredor Vial Interoceánico Sur": 11}
