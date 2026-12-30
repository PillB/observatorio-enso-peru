"""Las notas oficiales de falta de agua donde la empresa no anota sus cortes (enso/tablero/ext_agua_notas.py). Las listas son las que dio
gob.pe el 29 de diciembre de 2026 a las 23:03 de Lima (la EPS Grau, a las 23:26), con cada texto cortado a 620 letras. Qué notas hablan de una falta de agua se leyó a mano."""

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
    notas = [{"titulo": "Falta de agua en Piura", "texto": "", "hora": h, "enlace": h, "de": None} for h in (2, 1)]
    assert [n["hora"] for n in ext_agua_notas._suyas(notas, "20", "Piura")] == [2]


def test_pasada_una_semana_la_nota_no_se_muestra():
    """La de los buzos es del 27 de diciembre a las 17:08 de Lima."""
    assert list(corre(ahora="2027-01-03T22:08:00Z")[0]) == [BUZOS]
    assert corre(ahora="2027-01-03T22:09:00Z")[0] == {}


def test_las_notas_de_la_empresa_salen_aunque_no_nombren_al_departamento():
    """El 18 de diciembre por la tarde la EPS Grau contaba el reparto por cisternas en Talara. La reposición en Sullana, de ese día, no sale."""
    filas = corre(ahora="2026-12-19T04:00:00Z")[0]
    assert "agua-nota:20-1490105" in filas and "agua-nota:20-1490045" not in filas
    assert filas["agua-nota:20-1490105"]["nombre"] == "«EPS Grau refuerza despacho por cisternas en Talara»"


def test_las_notas_de_la_empresa_solo_se_piden_si_es_ella_la_que_calla():
    assert "agua-notas-epssgrau.xml" in [c for c, _ in corre()[3]]
    assert [c for c, _ in corre(calladas={"11": EMAPICA})[3]] == [f"agua-notas-{e}.xml" for e in ext_agua_notas.ENTIDADES]


#: De las 100 notas archivadas de las cuatro entidades, las que hablan de una falta de agua o de que vuelva: nueve de Piura y dos de Tumbes.
DE_FALTA = {"1492248", "1491997", "1491984", "1487420", "1492173", "1489950", "1492289", "1491988", "1491357", "1487201", "1486531"}
#: Una capacitación para «el restablecimiento oportuno de los servicios de agua». Coincide y no lo es: no sale porque no nombra un departamento.
CAPACITACION = "1462430"
#: De las 25 de la EPS Grau: cisternas en Talara (tres), las plantas de Sullana y Curumuy, y un reservorio de Sullana.
#: Se le escapan cinco que cuentan la causa sin decir que falte: tres de las líneas de Talara y Los Órganos, la planta de Lancones y el canal Escobar.
DE_LA_EMPRESA = {"1490105", "1489700", "1489283", "1485512", "1487911", "1484722"}


@pytest.mark.parametrize("titulo, texto, es", [
    ("Camiones cisterna de agua llegan a Castilla", "", True), ("Vecinos de Piura siguen sin agua potable", "", True),
    ("Obras para evitar la falta de agua en Piura", "", False), ("Simulacro de desabastecimiento de agua en Piura", "", False),
    ("Piura: recupera la transitabilidad tras evacuar el agua de lluvia", "", False), ("Nueva obra", "x" * 520 + " falta de agua", False),
    ("Vivienda invierte en obra para dotar de agua potable a 500 familias de Piura", "", False),
    ("Limpian la cisterna de agua tratada", "", False), 
    ("Cisternas succionan el agua de lluvia acumulada en Piura", "", False), ("Restablecen el tránsito cortado por el agua en Piura", "", False),
    ("Restablecen al 100 % el servicio de agua potable en Piura", "Tras días de falta de agua.", False),
    ("Piura: se recuperó el abastecimiento de agua", "Hubo cisternas de agua potable.", False),
    ("Servicio de agua potable quedó restablecido en Piura", "Tras la falta de agua.", False),
    ("Piura", "Se logró restablecer el servicio de agua potable.", False), ("Trabajan para restablecer el servicio de agua potable", "", True),
    ("En Piura no hay desabastecimiento de agua", "", False), ("Piura: se restableció el servicio de agua potable", "", False),
    ("EPS Grau reparte agua en cisternas mientras se restablece el servicio", "", True), ("Aún no se ha restablecido el agua en Castilla", "", True),
    ("Buscan en el menor tiempo posible restablecer el servicio de agua", "", True), ("Falta de agua para riego afecta cultivos en Piura", "", False),
    ("Agricultores de Piura denuncian falta de agua", "", False), ("Falta de agua potable afecta a agricultores de Piura", "", True),
    ("Restablecen el tránsito mientras evacúan el agua de lluvia", "", False),
    ("Vivienda descarta desabastecimiento de agua en Piura", "", False), ("Reservorio evitará la falta de agua en Piura", "", False),
    ("Restablecen al 50 % el servicio de agua potable en Piura", "", True), ("Restablecen parcialmente el servicio de agua en Piura", "", True),
    ("Piura sigue sin agua potable pese a que se restableció el servicio de agua en Sullana", "", True),
    ("EPS Grau aún no logró restablecer el servicio de agua potable", "", True), ("Vecinos de Piura llevan dos semanas sin agua", "", True),
    ("Trabajan para restablecer el agua potable", "", True),
    ("Tras 20 días sin agua, restablecen el servicio de agua potable en Piura", "", False),
    ("EPS Grau recomienda limpiar la cisterna de agua de su vivienda", "", False),
    ("Restablecen el servicio de agua potable al 70 % en Piura", "", True),
    ("EPS Grau: limpieza de reservorios deja sin agua potable a Castilla", "", True), ("Un camión cisterna de agua llega a Castilla", "", True),
    ("EPS Grau anuncia corte de agua potable en Sullana", "", True), ("Rotura de tubería deja sin agua a Castilla", "", True),
    ("Suspenden el servicio de agua potable en Piura", "", True), ("Culminó el corte de agua potable en Sullana", "", False),
    ("Tras corte, restablecen el servicio de agua potable en Piura", "", False), ("EPS Grau ejecuta cortes de agua potable en conexiones inactivas", "", False),
    ("Recuperan parcialmente el agua de riego en el valle del Chira", "", False), ("Regantes de Piura denuncian falta de agua", "", False),
    ("Suspenden clases por el agua acumulada en Piura", "", False), ("Interrumpen el tránsito por el agua de lluvia en Piura", "", False),
    ("Restringen el agua potable en Piura", "", True), ("Planta de Curumuy inactiva deja sin agua potable a Castilla", "", True),
    ("Vuelve el agua potable a Castilla tras diez días sin agua", "", False), ("Vuelve a faltar el agua: Piura sin agua potable", "", True),
    ("ANA recupera canal ante la falta de agua en Piura", "", True),
    ("No se restablece el servicio de agua en Piura", "Sigue la falta de agua.", True),
    ("Plan para prevenir la falta de agua", "Hoy la falta de agua afecta a miles.", True)])
def test_que_nota_habla_de_una_falta_de_agua(titulo, texto, es):
    assert ext_agua_notas.falta_agua(titulo, texto) is es


@pytest.mark.parametrize("nombre, texto, es", [("Ica", "Ica: sin agua", True), ("Ica", "América sin agua", False), ("Áncash", "En Ancash", True),
    ("Lima", "Envían desde Lima camiones cisterna: Piura sigue sin agua potable", False), ("Lima", "Lima, 26 de diciembre. Falta agua en Piura", False),
    ("Lima", "Lima. - Falta agua en Piura", False), ("Lima", "Falta agua en Lima", True),
    ("San Martín", "Falta de agua en San Martín de Porres", False), ("San Martín", "San Martín: falta de agua", True)])
def test_el_departamento_es_una_palabra_entera(nombre, texto, es):
    assert ext_agua_notas.nombra(nombre, texto, "") is es


def test_si_una_entidad_no_responde_salen_las_demas_y_se_dice():
    filas, ficha, eventos, _ = corre(caidas=["agua-notas-mindef.xml"])
    assert VIVIENDA in filas and BUZOS not in filas
    assert "Ministerio de Defensa (HTTP 503)" in ficha["detalle"]
    assert [(e["code"], e["source"]) for e in eventos] == [("tablero-fuente-caida", "agua-notas")]


def test_si_no_responde_ninguna_o_no_hay_registro_la_fuente_lo_dice():
    todas = [f"agua-notas-{e}.xml" for e in [*ext_agua_notas.ENTIDADES, "epssgrau"]]
    assert corre(caidas=todas)[1]["estado"] == "error"
    assert corre(capa=ListaAtrasada(desde_iso("2026-12-28T17:00:00Z"), "viejo"))[1]["estado"] != "ok"


def test_si_la_lista_de_una_entidad_no_llega_a_la_semana_se_dice(monkeypatch):
    """gob.pe da 25 por búsqueda: si todas son de estos días, puede haber más."""
    entero = ext_agua_notas.entradas
    monkeypatch.setattr(ext_agua_notas, "entradas", lambda ctx, clave, *r: entero(ctx, clave, *r)[:2] if "mindef" in clave else entero(ctx, clave, *r))
    filas, ficha, _, _ = corre()
    assert BUZOS in filas and "Ministerio de Defensa (su lista no llega a 7 días)" in ficha["detalle"]
    assert "no llega" not in corre(calladas={})[1]["detalle"]


def test_va_despues_del_registro_que_dice_quien_calla():
    orden = [f.id for f, _ in externo.LECTORES]
    assert orden.index(ext_sunass.SUNASS.id) < orden.index(ext_agua_notas.NOTAS.id)


def test_las_notas_archivadas_que_hablan_de_una_falta_de_agua():
    halladas, todas = set(), 0
    ctx = Contexto(desde_iso(AHORA), pedir_de(FIXTURES), {})
    for clave in [*ext_agua_notas.ENTIDADES, "epssgrau"]:
        for n in ext_agua_notas.entradas(ctx, f"agua-notas-{clave}.xml", "", clave):
            todas += 1
            if ext_agua_notas.falta_agua(n["titulo"], n["texto"]):
                halladas.add(ext_agua_notas.identificador(n["enlace"]))
    assert todas == 125 and halladas == DE_FALTA | {CAPACITACION} | DE_LA_EMPRESA
