"""Las notas oficiales de falta de agua donde la empresa no anota sus cortes (enso/tablero/ext_agua_notas.py). Las listas son las que dio
gob.pe el 29 de diciembre de 2026 a las 23:03 de Lima, con cada texto cortado a 620 letras. Qué notas hablan de una falta de agua se leyó a mano."""

from __future__ import annotations

import pytest

from enso.tablero import ext_agua_notas, ext_sunass, externo
from enso.tablero.ext_base import Contexto, FuenteCaida, ListaAtrasada, desde_iso, pedir_de
from tests.test_tablero_externo import FIXTURES

AHORA = "2026-12-30T04:03:00Z"
GRAU, EMAPICA = ("EPS GRAU", desde_iso("2026-12-11T17:00:00Z")), ("EMAPICA", desde_iso("2026-12-15T17:00:00Z"))
BUZOS, VIVIENDA, CANAL, CISTERNAS = ("agua-nota:20-1492289", "agua-nota:20-1492248", "agua-nota:20-1492173", "agua-nota:20-1491997")


def corre(calladas=None, ahora=AHORA, caidas=(), capa=({}, None, {})):
    """(filas por id, ficha, eventos, lo que se pidió) como las vería el documento."""
    pedidos = []

    def pedir(clave: str, url: str) -> bytes:
        pedidos.append((clave, url))
        if clave in caidas:
            raise FuenteCaida("HTTP 503")
        return pedir_de(FIXTURES)(clave, url)
    ctx = Contexto(desde_iso(ahora), pedir, {}, {"sunass": capa, "sunass-calladas": {"20": GRAU, "11": EMAPICA} if calladas is None else calladas})
    ficha, filas, eventos = externo.lee_fuente(ext_agua_notas.NOTAS, ext_agua_notas.notas_de_agua, ctx)
    return {i["id"]: i for i in filas}, ficha, eventos, pedidos


def test_la_falta_de_agua_de_piura_sale_con_el_titulo_la_fecha_y_el_enlace_de_cada_entidad():
    filas, ficha, eventos, _ = corre()
    assert (list(filas), ficha["estado"], eventos) == ([BUZOS, VIVIENDA, CANAL], "ok", [])
    f = filas[VIVIENDA]
    assert f["nombre"] == "«Piura: Ministerio de Vivienda lidera acciones para acelerar el restablecimiento del servicio de agua potable»"
    assert f["enlace"].startswith("https://www.gob.pe/institucion/vivienda/noticias/1492248-") and f["datosHasta"] == "2026-12-27T04:05:00Z"  # 26 de diciembre, 23:05 de Lima
    assert (f["ambito"]["nombre"], f["dimension"], f["valor"], f["nivel"]) == ("Piura", "agua", None, None), "una nota no dice cuántos cortes ni cuántas horas"


def test_donde_la_empresa_anota_manda_el_registro_y_no_se_pide_nada():
    filas, ficha, eventos, pedidos = corre(calladas={})
    assert (filas, ficha["estado"], eventos, pedidos) == ({}, "ok", [], [])


def test_solo_el_departamento_callado():
    assert corre(calladas={"11": EMAPICA})[0] == {}, "en Ica las notas hablan de obras"


@pytest.mark.parametrize("ahora, sale", [("2026-12-24T15:48:00Z", "agua-nota:20-1491984"), ("2026-12-31T15:49:00Z", CISTERNAS)])
def test_la_misma_nota_de_dos_entidades_va_una_vez(ahora, sale):
    """Vivienda (10:49) y el OTASS (10:23) publicaron el 24 de diciembre «Aumenta a 38 la flota de camiones cisterna…»."""
    con_titulo = [k for k, f in corre(ahora=ahora)[0].items() if "Aumenta a 38" in f["nombre"]]
    assert con_titulo == ([sale] if ahora < "2026-12-25" else [])
    notas = [{"titulo": "Falta de agua en Piura", "texto": "", "hora": h, "enlace": h} for h in (2, 1)]
    assert [n["hora"] for n in ext_agua_notas._suyas(notas, "Piura")] == [2]


def test_pasada_una_semana_la_nota_no_se_muestra():
    """La de los buzos es del 27 de diciembre a las 17:08 de Lima."""
    assert list(corre(ahora="2027-01-03T22:08:00Z")[0]) == [BUZOS]
    assert corre(ahora="2027-01-03T22:09:00Z")[0] == {}


#: De las 100 notas archivadas, las que hablan de una falta de agua o de que vuelva: nueve de Piura y dos de Tumbes.
DE_FALTA = {"1492248", "1491997", "1491984", "1487420", "1492173", "1489950", "1492289", "1491988", "1491357", "1487201", "1486531"}
#: Una capacitación para «el restablecimiento oportuno de los servicios de agua». Coincide y no lo es: no sale porque no nombra un departamento.
CAPACITACION = "1462430"


@pytest.mark.parametrize("titulo, texto, es", [
    ("Camiones cisterna de agua llegan a Castilla", "", True), ("Vecinos de Piura siguen sin agua potable", "", True),
    ("Obras para evitar la falta de agua en Piura", "", False), ("Simulacro de desabastecimiento de agua en Piura", "", False),
    ("Piura: recupera la transitabilidad tras evacuar el agua de lluvia", "", False), ("Nueva obra", "x" * 520 + " falta de agua", False),
    ("Plan para prevenir la falta de agua", "Hoy la falta de agua afecta a miles.", True)])
def test_que_nota_habla_de_una_falta_de_agua(titulo, texto, es):
    assert ext_agua_notas.falta_agua(titulo, texto) is es


@pytest.mark.parametrize("nombre, texto, es", [("Ica", "Ica: sin agua", True), ("Ica", "América sin agua", False), ("Áncash", "En Ancash", True)])
def test_el_departamento_es_una_palabra_entera(nombre, texto, es):
    assert ext_agua_notas.nombra(nombre, texto, "") is es


def test_si_una_entidad_no_responde_salen_las_demas_y_se_dice():
    filas, ficha, eventos, _ = corre(caidas=["agua-notas-mindef.xml"])
    assert VIVIENDA in filas and BUZOS not in filas
    assert "Ministerio de Defensa (HTTP 503)" in ficha["detalle"]
    assert [(e["code"], e["source"]) for e in eventos] == [("tablero-fuente-caida", "agua-notas")]


def test_si_no_responde_ninguna_o_no_hay_registro_la_fuente_lo_dice():
    todas = [f"agua-notas-{e}.xml" for e in ext_agua_notas.ENTIDADES]
    assert corre(caidas=todas)[1]["estado"] == "error"
    assert corre(capa=ListaAtrasada(desde_iso("2026-12-28T17:00:00Z"), "viejo"))[1]["estado"] != "ok"


def test_va_despues_del_registro_que_dice_quien_calla():
    orden = [f.id for f, _ in externo.LECTORES]
    assert orden.index(ext_sunass.SUNASS.id) < orden.index(ext_agua_notas.NOTAS.id)


def test_las_notas_archivadas_que_hablan_de_una_falta_de_agua():
    halladas, todas = set(), 0
    ctx = Contexto(desde_iso(AHORA), pedir_de(FIXTURES), {})
    for clave in ext_agua_notas.ENTIDADES:
        for n in ext_agua_notas.entradas(ctx, f"agua-notas-{clave}.xml", "", clave):
            todas += 1
            if ext_agua_notas.falta_agua(n["titulo"], n["texto"]):
                halladas.add(ext_agua_notas.identificador(n["enlace"]))
    assert todas == 100 and halladas == DE_FALTA | {CAPACITACION}
