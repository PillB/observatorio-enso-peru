"""ENFEN, titulares, Defensoría y fuentes manuales del tablero. Los valores esperados se leyeron a mano el 24 de
diciembre de 2026. De los reportes de la Defensoría se archivó la tabla por departamento y el mapa de la portada (el
documento entero pesa 3 MB); de los titulares, los de Perú de las 24 horas anteriores a las 09:53 de Lima."""

from __future__ import annotations

import copy
import gzip
import json
import re
from pathlib import Path

import pytest

from enso.tablero import ext_defensoria, ext_manual, externo
from enso.tablero.ext_base import FuenteCaida, departamentos, desde_iso
from enso.tablero.ext_defensoria import conflictos, tabla
from enso.tablero.ext_sitio import de_transporte, enfen, titulares
from tests.test_tablero_externo import FIXTURES, contexto

AHORA = "2026-12-24T15:00:00Z"
OCTUBRE = 2026 * 12 + 9
ETIQUETAS = json.loads((FIXTURES.parent / "titulares-etiquetados.json").read_text(encoding="utf-8"))["titulares"]


def texto(archivo: str) -> str:
    return gzip.decompress((FIXTURES / f"{archivo}.gz").read_bytes()).decode()


REPORTE = texto("conflictos-272.html")
COPIA_ENFEN = json.loads(texto("sitio-enfen.json"))
COPIA_TITULARES = json.loads(texto("sitio-titulares.json"))


def con(lector, respuestas: dict, ahora: str = AHORA, estado: dict | None = None):
    """(indicadores por id, lectura, lo que se pidió). Lo que no está en ``respuestas`` da 404."""
    pedidos = []

    def pedir(clave, url):
        pedidos.append(clave)
        r = respuestas.get(clave, FuenteCaida("no respondió (HTTP 404)"))
        if isinstance(r, Exception):
            raise r
        return r.encode() if isinstance(r, str) else json.dumps(r).encode()
    ctx = contexto(ahora, estado=estado)
    ctx.pedir = pedir
    lectura = lector(ctx)
    return {i["id"]: i for i in lectura.indicadores}, lectura, pedidos


# --- 1.4.3: Defensoría ---------------------------------------------------------------------------------------------------

def test_conflictos_de_octubre_leidos_a_mano():
    ids, lectura, _ = con(conflictos, {"conflictos-272.html": REPORTE})
    dos = {c: (ids[f"conflictos:{c}"]["valor"], ids[f"conflictos-activos:{c}"]["valor"]) for c in ("PE", "20", "21", "16")}
    assert dos == {"PE": (192, 150), "20": (14, 12), "21": (18, 13), "16": (20, 16)}
    assert ids["conflictos-activos:20"]["denominador"] == 14
    assert ids["conflictos:PE"]["datosHasta"] == "2026-11-01T04:59:59Z"
    assert "14 conflictos abarcan varios departamentos" in lectura.detalle
    assert sum(ids[f"conflictos:{d}"]["valor"] for d in departamentos()) == 192 - 14


def test_el_mapa_de_la_portada_no_cambia_de_un_mes_a_otro_y_no_se_usa():
    setiembre = texto("conflictos-271.html")
    assert all("Puno: 20 conflictos" in p for p in (REPORTE, setiembre))
    assert tabla(REPORTE, OCTUBRE)["21"] == [18, 13]
    assert tabla(setiembre, OCTUBRE - 1)["21"] == [20, 17]


def test_lima_suma_la_metropoli_y_las_provincias():
    pagina = REPORTE.replace("Lima Provincias", "Lima Metropolitana")
    assert tabla(pagina, OCTUBRE)["15"] == tabla(REPORTE, OCTUBRE)["15"]
    assert tabla(REPORTE, OCTUBRE)["15"][0] > 8  # 8 son solo los de Lima Metropolitana


@pytest.mark.parametrize("antes, despues, porque", [
    ("tabla-dist-geografica", "otra-tabla", "ya no trae la tabla"),
    ("registrados en octubre de 2026", "registrados en setiembre de 2026", "no dice que sea de octubre"),
    (">192</td>", ">193</td>", "no suman"),
    (">Piura</td>", ">Piurra</td>", "departamento desconocido"),
    (">16</td>", ">1,6</td>", "donde va un número"),
    (">16</td>", ">17</td>", "no suman 20"),
    ("TOTAL NACIONAL", "Otro", "no suman su total nacional")])
def test_un_reporte_que_no_cuadra_no_se_publica(antes, despues, porque):
    assert antes in REPORTE
    with pytest.raises(FuenteCaida, match=porque):
        tabla(REPORTE.replace(antes, despues, 1), OCTUBRE)


def test_un_departamento_que_falta_en_la_tabla_no_es_cero_conflictos():
    sin_piura = re.sub(r'<tr class="dist-row" data-dep="Piura".*?</tr>', "", REPORTE, flags=re.S)
    assert sin_piura != REPORTE
    with pytest.raises(FuenteCaida, match="no suman su total nacional"):
        tabla(sin_piura, OCTUBRE)


def test_el_reporte_leido_no_se_vuelve_a_bajar_y_el_nuevo_lo_reemplaza():
    estado: dict = {}
    _, _, primero = con(conflictos, {"conflictos-272.html": REPORTE}, estado=estado)
    ids, _, segundo = con(conflictos, {}, estado=estado)
    assert (primero, segundo) == (["conflictos-273.html", "conflictos-272.html"], ["conflictos-273.html"])
    assert ids["conflictos:PE"]["valor"] == 192
    nuevo = REPORTE.replace("registrados en octubre de 2026", "registrados en noviembre de 2026")
    ids, _, _ = con(conflictos, {"conflictos-273.html": nuevo}, estado=estado)
    assert ids["conflictos:PE"]["nombre"] == "Conflictos sociales, noviembre de 2026"


@pytest.mark.parametrize("ahora, estado", [("2027-01-02T04:59:59Z", "vigente"), ("2027-01-02T05:00:01Z", "atrasado")])
def test_el_reporte_de_octubre_vence_cuando_ya_debio_salir_el_de_noviembre(ahora, estado):
    ids, _, _ = con(conflictos, {"conflictos-272.html": REPORTE}, ahora=ahora)
    assert ids["conflictos:PE"]["estado"] == estado


def test_con_la_fuente_caida_se_sigue_con_el_reporte_guardado_y_se_avisa():
    estado: dict = {}
    caida = {"conflictos-273.html": FuenteCaida("no respondió (HTTP 503)")}
    with pytest.raises(FuenteCaida, match="503"):
        con(conflictos, caida, estado=estado)
    con(conflictos, {"conflictos-272.html": REPORTE}, estado=estado)
    ids, lectura, _ = con(conflictos, caida, estado=estado)
    assert ids["conflictos:PE"]["valor"] == 192
    assert [c for c, _ in lectura.avisos] == ["tablero-fuente-caida"]


def test_la_direccion_del_reporte_de_diciembre_cruza_el_ano():
    assert ext_defensoria._url(OCTUBRE).endswith("/2026/11/RCS_272_octubre_2026.html")
    assert ext_defensoria._url(OCTUBRE + 2).endswith("/2027/01/RCS_274_diciembre_2026.html")


# --- ENFEN ---------------------------------------------------------------------------------------------------------------

def _enfen(ahora=AHORA, leido=None, **cambios) -> dict:
    copia = copy.deepcopy(COPIA_ENFEN)
    copia["data"]["latest"].update(cambios)
    copia["retrievedAt"] = leido or ahora
    return con(enfen, {"sitio-enfen": copia}, ahora)[0]["enfen-estado:PE"]


def test_el_estado_del_enfen_no_recibe_un_color_que_no_tiene():
    i = _enfen()
    assert (i["nivel"]["texto"], i["nivel"]["rango"], i["valor"]) == ("Alerta de El Niño Costero", None, None)
    assert (i["estado"], i["datosHasta"]) == ("vigente", "2026-12-14T05:00:00Z")
    assert "22-2026" in i["nombre"]


@pytest.mark.parametrize("cambios, estado, porque", [
    ({"ahora": "2026-12-31T23:00:00Z"}, "vigente", None),
    ({"ahora": "2027-01-01T05:00:00Z"}, "atrasado", "para el 30/12"),
    ({"ahora": "2027-01-03T06:00:00Z", "next_issue": None}, "atrasado", "más de 20 días"),
    ({"leido": "2026-12-22T14:00:00Z"}, "atrasado", "más de dos días")])
def test_un_comunicado_vencido_no_se_muestra_como_actual(cambios, estado, porque):
    i = _enfen(**cambios)
    assert i["estado"] == estado
    assert porque is None or porque in i["motivo"]


def test_un_comunicado_sin_estado_es_un_hueco():
    with pytest.raises(FuenteCaida, match="estado de alerta"):
        _enfen(status=None)


# --- 1.4.2: titulares ----------------------------------------------------------------------------------------------------

def test_la_regla_de_transporte_acierta_en_lo_etiquetado_a_mano():
    suyos = [t for t in ETIQUETAS if t["dimension"] == "transporte"]
    elegidos = [t["acierta"] for t in suyos if de_transporte(t["titular"])]
    assert len(elegidos) == len(suyos) == 41
    assert sum(elegidos) / len(elegidos) >= 0.85


@pytest.mark.parametrize("titular", [
    "Lluvias podrían bloquear la Carretera Central", "¿Qué vías están bloqueadas?", "Restablecen tránsito en la Panamericana Sur",
    "Ecuador: huaico bloquea carretera", "Agua de lluvia inunda viviendas en Piura", "Lluvias afectarían carreteras de Lima",
    "Las lluvias llegan a Cusco y dañan viviendas"])
def test_lo_que_no_paso_o_no_es_una_carretera_no_se_cuenta(titular):
    assert not de_transporte(titular)


def _noticias(*filas) -> dict:
    return {"generatedAt": "2026-12-24T14:00:00+00:00", "clusters": [
        {"region": r, "departments": d, "links": [{"title": t, "url": u, "published": p}]} for r, d, t, u, p in filas]}


HUAICO, HORA = "Huaico bloquea la carretera Central", "2026-12-24T10:00:00+00:00"


def test_cada_titular_cuenta_una_vez_y_en_su_departamento():
    ids, _, _ = con(titulares, {"sitio-titulares": _noticias(
        ("peru", ["15"], HUAICO, "https://a.pe/1", HORA), ("peru", ["12"], HUAICO.upper(), "https://b.pe/2", HORA),
        ("peru", [], "Río destruye puente en Tarma", "http://c.pe/3", "2026-12-24T11:00:00+00:00"),
        ("mundo", ["20"], HUAICO + " de Quito", "https://d.ec", HORA),
        ("peru", ["20"], "Lluvias cortan la vía a Canchaque", "https://e.pe", "2026-12-23T13:59:59+00:00"))})
    assert {k: i["valor"] for k, i in ids.items()} == {f"titulares-transporte:{c}": n for c, n in (("PE", 2), ("15", 1), ("12", 1))}
    assert ids["titulares-transporte:12"]["enlace"] == "https://b.pe/2"
    assert ids["titulares-transporte:PE"]["enlace"] is None  # el más nuevo no es https
    assert all(i["nivel"] is None for i in ids.values())


def test_titulares_reales_del_dia():
    ids, _, _ = con(titulares, {"sitio-titulares": COPIA_TITULARES})
    assert ids["titulares-transporte:PE"]["valor"] == sum(
        de_transporte(t) for t in {ln["title"].lower() for c in COPIA_TITULARES["clusters"] for ln in c["links"]
                                   if desde_iso(ln["published"]) > desde_iso("2026-12-23T14:53:08Z")})
    assert ids["titulares-transporte:PE"]["valor"] > 5


@pytest.mark.parametrize("ahora, estado", [("2026-12-25T20:00:00Z", "vigente"), ("2026-12-25T20:00:01Z", "atrasado")])
def test_un_sitio_sin_publicar_deja_los_titulares_atrasados(ahora, estado):
    ids, _, _ = con(titulares, {"sitio-titulares": _noticias(("peru", [], HUAICO, "https://a.pe", HORA))}, ahora)
    assert ids["titulares-transporte:PE"]["estado"] == estado


@pytest.mark.parametrize("copia, porque", [
    ({"generatedAt": HORA, "clusters": []}, "ninguna noticia"), ({"generatedAt": HORA}, "clusters"), ([], "cambió de forma"),
    ("<html>", "no es JSON"), ({"generatedAt": "2026-12-25T10:00:00Z", "clusters": [1]}, "futura")])
def test_una_copia_del_sitio_que_no_sirve_no_es_cero_titulares(copia, porque):
    with pytest.raises(FuenteCaida, match=porque):
        con(titulares, {"sitio-titulares": copia})


# --- 1.4.4: fuentes manuales ---------------------------------------------------------------------------------------------

def _manual() -> dict:
    ctx = contexto(AHORA)
    ctx.pedir = None  # no se pide nada
    doc, eventos = externo.documento(ctx, desde_iso(AHORA), ext_manual.LECTORES)
    assert eventos == []
    return doc


def test_lo_manual_sale_sin_dato_con_su_motivo():
    doc = _manual()
    assert {(f["clase"], f["estado"], f["leidoEn"]) for f in doc["fuentes"]} == {("manual", "sin_dato", None)}
    assert {(i["estado"], i["valor"], bool(i["motivo"])) for i in doc["indicadores"]} == {("sin_dato", None, True)}


def test_las_vias_y_el_impacto_tienen_su_hueco():
    ids = {i["id"] for i in _manual()["indicadores"]}
    assert {f"vias:{d}" for d in departamentos()} < ids
    assert {f"impacto-{k}:PE" for k in ("fallecidos", "desaparecidos", "heridos", "damnificados", "afectados")} < ids
