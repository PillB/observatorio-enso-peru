"""Lo que pasó antes del primer reporte del COEN guardado. Los valores se leyeron en los PDF del Congreso, uno por uno."""

from __future__ import annotations

import re

import pytest

from enso.tablero import ext_coen, ext_coen_noviembre as noviembre
from enso.tablero.ext_base import Contexto, _gaz, desde_iso, pedir_de
from tests.test_tablero_externo_coen import AHORA, COEN

DATOS = noviembre.datos()
VICHAYAL = {"grupo": "lluvias", "peligro": "lluvias intensas", "ocurrio": "2026-12-11", "dep": "20", "distrito": "200507", "reporte": "2026-12-14",
            "cifras": {"fallecidos": 1, "afectados": 421}}


def _lee(estado: dict | None = None):
    lectura = ext_coen.lee(Contexto(desde_iso(AHORA), pedir_de(COEN), {ext_coen.HISTORIA: {}} if estado is None else estado))
    return {i["id"]: i for i in lectura.indicadores}, lectura


def test_suma_los_dos_fallecidos_por_lluvias_que_faltaban_y_no_repite_los_que_ya_estaban():
    """Huarmaca (4/12) y Vichayal (11/12) faltaban. La Unión, Ascensión, San Gabán y Sapillica están en los dos lados."""
    v, _ = _lee()
    son = {"fallecidos-lluvias:PE": 5, "fallecidos-lluvias:200304": 1, "fallecidos-lluvias:200507": 1, "fallecidos-lluvias:200110": 2,
           "desaparecidos-lluvias:061102": 1, "fallecidos-huaicos:PE": 90, "fallecidos-huaicos:090118": 25, "fallecidos-huaicos:210309": 64}
    assert {k: v[k]["valor"] for k in son} == son
    assert v["fallecidos-lluvias:PE"]["nombre"].endswith("desde el 01/11")


def test_las_tormentas_electricas_y_lo_que_no_tiene_numero_se_dicen_y_no_se_suman():
    v, lectura = _lee()
    assert not [k for k in v if k in ("fallecidos-lluvias:08", "fallecidos-lluvias:13", "fallecidos-huaicos:13")]
    assert "Sin sumar 2 fallecidos y 2 heridos por tormentas eléctricas" in lectura.detalle and "1 derrumbe con fallecidos no dice cuántos" in lectura.detalle


@pytest.mark.parametrize("titulo, grupo", [
    ("tormentas electricas en el distrito de san antonio - apurimac", "electricas"), ("tormenta electrica en el distrito de checca - cusco", "electricas"),
    ("lluvias intensas y tormentas electricas en el distrito de x", "lluvias"), ("lluvias con tormenta en el distrito de x", "lluvias"),
    ("tormenta en el distrito de x", "lluvias"), ("inundacion en el distrito de x", "lluvias")])
def test_solo_la_tormenta_electrica_queda_fuera(titulo, grupo):
    assert ext_coen._grupo(titulo) == grupo


def test_un_reporte_nuevo_de_tormenta_electrica_tampoco_se_suma(monkeypatch):
    """San Antonio (Apurímac), 24/12: su herido entraba en los de lluvias."""
    antes = _lee()[0]["heridos-lluvias:PE"]["valor"]
    rayo = {**_coen("tormentas electricas en el distrito de san antonio - apurimac", "2026-12-24", "03")[0], "grupo": "electricas", "total": {"heridos": 1}}
    monkeypatch.setattr(ext_coen, "_de_la_temporada", lambda m, de=ext_coen._de_la_temporada: [*de(m), rayo])
    v, lectura = _lee()
    assert v["heridos-lluvias:PE"]["valor"] == antes and "3 heridos por tormentas eléctricas" in lectura.detalle


def _coen(titulo="lluvias intensas en el distrito de vichayal - piura", ocurrio="2026-12-11", dep="20", lugares=None, sinpad=None, nombra=None):
    return [{"grupo": "lluvias", "titulo": titulo, "hora": "2026-12-26T00:00:00Z", "ocurrio": ocurrio, "sinpad": sinpad, "nombra": nombra, "dep": dep,
             "total": {}, "lugares": lugares or {}}]


@pytest.mark.parametrize("emergencia, falta", [
    (_coen(), False),
    (_coen(titulo="huaico en el distrito de vichayal - piura", ocurrio="2026-12-13"), False),
    (_coen(titulo="lluvias intensas en el departamento de piura - piura"), False),
    (_coen(titulo="lluvias intensas", lugares={"200507": {}}), False),
    (_coen(ocurrio="2026-12-15"), True),
    (_coen(titulo="lluvias intensas en el distrito de sechura - piura"), True),
    (_coen(titulo="lluvias intensas en el departamento de tumbes - tumbes", dep="24"), True)],
    ids=["mismo-distrito", "otro-peligro-dos-dias-despues", "todo-el-departamento", "por-su-cuadro", "cuatro-dias-despues", "otro-distrito", "otro-departamento"])
def test_cuando_el_coen_ya_la_cuenta(monkeypatch, emergencia, falta):
    monkeypatch.setattr(noviembre, "datos", lambda: {"hechos": [VICHAYAL], "aparte": []})
    assert bool(noviembre.faltan([emergencia], ext_coen._distrito, ext_coen._cerca)) is falta


@pytest.mark.parametrize("codigo", [{"sinpad": "7"}, {"nombra": "7"}])
def test_el_codigo_junta_aunque_no_coincidan_la_fecha_ni_el_lugar(monkeypatch, codigo):
    """San Gabán: el Congreso dice que ocurrió el 21, y el COEN escribe el 25."""
    monkeypatch.setattr(noviembre, "datos", lambda: {"hechos": [{**VICHAYAL, "sinpad": "7"}], "aparte": []})
    assert noviembre.faltan([_coen(titulo="huaico", ocurrio="2026-12-25", **codigo)], ext_coen._distrito, ext_coen._cerca) == []


def test_si_las_dos_fuentes_difieren_vale_el_coen_y_no_se_suman():
    """Ascensión: el Congreso dice 23 fallecidos y el COEN, 25."""
    suyo = next(h for h in DATOS["hechos"] if h["distrito"] == "090118")
    assert suyo["cifras"]["fallecidos"] == 23
    assert _lee()[0]["fallecidos-huaicos:090118"]["valor"] == 25


def test_cada_emergencia_guarda_el_dia_en_que_ocurrio_y_no_el_de_su_reporte_ni_el_de_la_carga():
    """Hace falta para contar los fallecidos de cada semana."""
    dias = {r["lugares"] and next(iter(r["lugares"])): (r["ocurrio"], r["hora"][:10]) for r in noviembre.faltan([], ext_coen._distrito, ext_coen._cerca)
            if r["total"].get("fallecidos") and r["grupo"] == "lluvias"}
    assert dias["200304"][0] == "2026-12-04" and dias["200507"] == ("2026-12-11", "2026-12-14")


def test_lo_que_se_agrega_de_antes_no_parece_ocurrido_desde_ayer():
    estado = {"cortes": {"2026-12-27": {"fallecidos-lluvias:PE": [3, "x"], "rios:PE": [1, "x"]}}}
    _lee(estado)
    assert estado["cortes"]["2026-12-27"] == {"rios:PE": [1, "x"]}
    estado["cortes"]["2026-12-28"] = {"fallecidos-lluvias:PE": [5, "x"]}
    _lee(estado)
    assert estado["cortes"]["2026-12-28"] == {"fallecidos-lluvias:PE": [5, "x"]}, "desde la segunda vez ya es la misma cuenta"


@pytest.mark.parametrize("primero, dice", [("2026-12-24", None), ("2026-12-25", None), ("2026-12-26", "Sin los reportes del 25/12 al 25/12, que se perdieron"),
                                          ("2027-01-30", "Sin los reportes del 25/12 al 29/01, que se perdieron")])
def test_si_se_pierden_los_reportes_de_la_temporada_se_dice_que_dias_faltan(primero, dice):
    assert noviembre.sin_reportes(primero) == dice


def test_el_hueco_sale_con_las_cifras_y_en_el_registro(monkeypatch):
    assert "tablero-coen-incompleto" not in [c for c, _ in _lee()[1].avisos]
    monkeypatch.setattr(noviembre, "datos", lambda: {**DATOS, "hasta": "2026-12-01"})
    lectura = _lee()[1]
    assert "tablero-coen-incompleto" in [c for c, _ in lectura.avisos] and lectura.detalle.startswith("Sin los reportes del 02/12 al ")


def test_mientras_quedan_reportes_por_leer_no_se_dice_que_se_perdieron():
    """Se leen 40 por corrida, del más nuevo al más viejo: los de diciembre llegan al final."""
    tarde = "2027-01-30T12:00:00Z"
    assert ext_coen._perdidos({"a": "", "b": ""}, {"a": {}}, tarde) is None
    assert ext_coen._perdidos({"a": ""}, {"a": {}}, tarde).startswith("Sin los reportes")


def test_dos_emergencias_del_mismo_dia_y_distrito_suman_las_dos():
    """Tambo Grande, 22/11: una inundación con 15 damnificados y unas lluvias con 50 afectados, en asentamientos humanos distintos."""
    suyas = [r["total"] for r in noviembre.faltan([], ext_coen._distrito, ext_coen._cerca) if r["ocurrio"] == "2026-11-22" and "200114" in r["lugares"]]
    assert suyas == [{"damnificados": 15}, {"afectados": 50}]


FILAS = DATOS["hechos"] + DATOS["aparte"]


def test_los_datos_son_de_noviembre_en_adelante():
    assert all("2026-11-01" <= h["ocurrio"] <= h["reporte"] <= DATOS["hasta"] for h in FILAS)
    assert not {h["reporte"] for h in FILAS} & set(DATOS["sinReporte"])


def test_cada_lugar_existe_y_ninguna_emergencia_se_repite():
    codigos = {(h["dep"], h["distrito"]) for h in FILAS if h["distrito"]}
    assert all(d in _gaz().dists and d[:2] == dep for dep, d in codigos)
    claves = [(h["grupo"], "inunda" in h["peligro"], h["distrito"], h["ocurrio"]) for h in DATOS["hechos"]]
    assert len(claves) == len(set(claves)) and all(ext_coen._grupo(h["peligro"]) == h["grupo"] for h in DATOS["hechos"])


def test_no_hay_mas_que_cifras_ni_nombres_ni_direcciones():
    assert {type(n) for h in FILAS for n in h["cifras"].values()} == {int} and {k for h in FILAS for k in h["cifras"]} <= set(ext_coen.CIFRAS.values())
    assert all(re.fullmatch(r"[a-z ()]+", h["peligro"]) for h in FILAS)
    assert set().union(*FILAS) == {"grupo", "peligro", "ocurrio", "dep", "distrito", "reporte", "cifras", "sinpad", "sinNumero"}
