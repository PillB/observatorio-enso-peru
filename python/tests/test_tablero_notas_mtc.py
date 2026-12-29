"""Las notas del MTC junto a sus tramos cerrados (enso/tablero/ext_mtc_notas.py). La lista es la que dio gob.pe el 28 de diciembre
de 2026 por la noche y los tramos, los del reporte de esa noche."""

from __future__ import annotations

import json

import pytest

from enso.tablero import ext_mtc_notas, externo
from enso.tablero.ext_base import Contexto, FuenteCaida, desde_iso, pedir_de
from tests.test_tablero_externo import FIXTURES

LISTA = (FIXTURES / "mtc-notas.json").read_bytes()
CRUDAS = json.loads(LISTA)
PLAZO, PUENTE = "via-nota:1492295", "via-nota:1492230"


def cerrado(tramo: str, dia: str | None = "2026-12-26", codigo: str = "040206", familia: str = "tramo") -> dict:
    return {"familia": familia, "tramo": tramo, "dia": dia, "codigo": codigo}


#: Los quince cierres del reporte de la noche del 28 de diciembre, sin los repetidos del mismo tramo.
NOCHE = [cerrado("Hualapampa - Sondor", "2026-12-28", "200304"), cerrado("Ite - Tacahuay", "2026-12-28", "230303"),
         cerrado("Oyotún - La Florida", "2026-12-28", "140110"), cerrado("Boca de Río - Puerto Grau", "2026-12-27", "230109"),
         cerrado("Carrasquillo - Morropón", "2026-12-27", "200402"), cerrado("Atico - Ocoña"), cerrado("Olmos - Piura", codigo="140308"),
         cerrado("Atico - Ocoña", "2026-12-25"), cerrado("Buenos Aires - Canchaque", "2026-12-27", "200406"),
         cerrado("Tambo Grande - Puente Macará", "2026-12-08", "200210"), cerrado("Atico - Ocoña", "2026-12-25", "040303")]


def corre(hechos=NOCHE, lista=LISTA, estado=None, ahora="2026-12-29T02:22:00Z"):
    """(filas por id, ficha, eventos) como las vería el documento."""
    def pedir(clave: str, url: str) -> bytes:
        assert (clave, url) == ("mtc-notas.json", "https://www.gob.pe/institucion/mtc/noticias.json")
        if isinstance(lista, Exception):
            raise lista
        return lista if isinstance(lista, bytes) else json.dumps(lista).encode()
    ctx = Contexto(desde_iso(ahora), pedir, {} if estado is None else estado, {"mtc": ({"hechos": hechos}, desde_iso("2026-12-28T17:00:00Z"))})
    ficha, filas, eventos = externo.lee_fuente(ext_mtc_notas.NOTAS, ext_mtc_notas.notas, ctx)
    return {i["id"]: i for i in filas}, ficha, eventos


def nota(titulo: str, resumen: str = "x", dia: str = "28 de diciembre de 2026", num: int = 7) -> dict:
    return {"title": titulo, "description": resumen, "url": f"https://www.gob.pe/institucion/mtc/noticias/{num}-x", "date": dia}


def test_el_plazo_de_15_dias_sale_con_las_palabras_del_ministerio_y_su_enlace():
    filas, ficha, eventos = corre()
    assert (list(filas), ficha["estado"], eventos) == ([PLAZO, PUENTE], "ok", [])
    f = filas[PLAZO]
    assert f["nombre"] == ("«Comando FEN: MTC anuncia ruta alterna que conecta Lima y Arequipa tras huaicos que han afectado la Panamericana Sur»\n"
                           "El Gobierno dispuso el traslado de una estructura modular para recuperar la conectividad en el tramo Atico-Ocoña, que "
                           "estará cerrada unos 15 días...\nTramo: Atico - Ocoña")
    assert f["enlace"].startswith("https://www.gob.pe/institucion/mtc/noticias/1492295-") and f["datosHasta"] == "2026-12-27T05:00:00Z"
    assert (f["valor"], f["nivel"], f["denominador"], f["ambito"]["codigo"]) == (None, None, None, "04")


@pytest.mark.parametrize("titulo, sale", [
    ("Ático–Ocoña: sigue el cierre", True), ("Cierre entre Atico y Ocoña", True), ("Puentes en Atico y Ocoña", False),
    ("Bus de Atico a Ocoña gana un premio", False),    ("Alcalde de Atico viaja a Lima y a Ocoña", False), ("Atico - Ocoñas", False), ("Panamericana Sur sigue cerrada", False)])
def test_la_nota_tiene_que_nombrar_juntos_los_dos_extremos(titulo, sale):
    assert bool(corre(lista=[nota(titulo)])[0]) is sale


def test_una_nota_de_antes_del_cierre_habla_de_otro_y_no_sale():
    assert list(corre([cerrado("Atico - Ocoña", "2026-12-27")])[0]) == [PLAZO]
    assert corre([cerrado("Atico - Ocoña", "2026-12-28")])[0] == {}
    assert len(corre([cerrado("Atico - Ocoña", "2026-12-28"), cerrado("Atico - Ocoña", None)])[0]) == 2, "sin fecha no se descarta ninguna"


@pytest.mark.parametrize("ahora, sale", [("2027-01-26T04:59:00Z", [PLAZO, PUENTE]), ("2027-01-26T05:00:00Z", [PLAZO]), ("2027-01-27T04:59:00Z", [PLAZO]),
                                         ("2027-01-27T05:00:00Z", [])])
def test_una_nota_vale_treinta_dias_de_lima(ahora, sale):
    """Son del 26 y del 27 de diciembre."""
    estado: dict = {}
    corre(estado=estado)
    assert list(corre(lista=[nota("MTC inaugura una obra")], estado=estado, ahora=ahora)[0]) == sale


def test_una_nota_con_fecha_de_hace_anios_no_frena_el_documento():
    """El contrato rechaza el envío entero, con los avisos de todas las fuentes, si trae un dato vigente de hace más de 400 días."""
    vieja = nota("Cierre Atico - Ocoña", dia="27 de diciembre de 2024")
    assert corre([cerrado("Atico - Ocoña", None)], [vieja])[0] == {}


def test_el_mismo_tramo_con_y_sin_tilde_es_uno():
    """Así estaban en la tabla del 26 de diciembre."""
    dos = [cerrado("San Gaban - Ollachea"), cerrado("San Gabán - Ollachea")]
    assert list(corre(dos, [nota("Ruta San Gabán–Ollachea")])[0]) == ["via-nota:7"]


def test_si_el_ministerio_corrige_una_nota_vale_la_corregida():
    estado: dict = {}
    corre(lista=[nota("Atico - Ocoña: 15 días")], estado=estado)
    for lista in ([nota("Atico - Ocoña: 20 días")], [nota("otra", num=8)]):
        assert "20 días" in corre(lista=lista, estado=estado)[0]["via-nota:7"]["nombre"]
    for lista in ([nota("Aviso retirado")], [nota("otra", num=8)]):
        assert corre(lista=lista, estado=estado)[0] == {}, "si la corrección ya no nombra el tramo, la de antes no vuelve"


def test_solo_mientras_el_reporte_lo_da_por_cerrado_y_aunque_la_nota_ya_no_este_en_la_lista():
    estado: dict = {}
    corre(estado=estado)
    otras = [nota("MTC inaugura una obra")]
    assert list(corre(lista=otras, estado=estado, ahora="2027-01-08T12:00:00Z")[0]) == [PLAZO, PUENTE]
    con_limite = [cerrado("Atico - Ocoña", familia="via-limitada")]
    assert corre(con_limite, otras, estado, "2027-01-09T12:00:00Z")[0] == {}
    assert list(corre(lista=otras, estado=estado, ahora="2027-01-10T12:00:00Z")[0]) == [PLAZO, PUENTE], "un reporte que omite el tramo no las borra"
    assert corre(lista=otras, estado=estado, ahora="2027-02-10T12:00:00Z")[0] == {} == estado["mtc-notas"]


def test_no_se_guardan_las_notas_que_no_hablan_de_un_cierre():
    estado: dict = {}
    corre(estado=estado)
    assert sorted(estado["mtc-notas"]) == ["1492230", "1492295"] and len(CRUDAS) == 9


def test_si_la_lista_no_llega_van_las_guardadas_y_se_dice():
    estado: dict = {}
    corre(estado=estado)
    filas, ficha, eventos = corre(lista=FuenteCaida("se cortó"), estado=estado)
    assert list(filas) == [PLAZO, PUENTE] and {i["estado"] for i in filas.values()} == {"atrasado"}
    assert ficha["estado"] == "atrasado" and "se cortó" in filas[PLAZO]["motivo"] and [e["code"] for e in eventos] == ["tablero-fuente-caida"]
    assert len(estado["mtc-notas"]) == 2


@pytest.mark.parametrize("guardadas, hechos", [(False, NOCHE), (True, NOCHE[:3])])
def test_sin_la_lista_y_sin_ninguna_nota_que_mostrar_no_dice_al_dia(guardadas, hechos):
    estado: dict = {}
    if guardadas:
        corre(estado=estado)
    filas, ficha, _ = corre(hechos, FuenteCaida("se cortó"), estado)
    assert (ficha["estado"], [i["estado"] for i in filas.values()]) == ("error", ["sin_dato"])


@pytest.mark.parametrize("lista", [b"<html>", b"[]", b"{}", b'["x"]', [{**n, "date": "ayer"} for n in CRUDAS], [{**n, "date": "31 de febrero de 2026"} for n in CRUDAS],
                                   [{**n, "url": "https://otro.pe/1-x"} for n in CRUDAS], [{**n, "title": None} for n in CRUDAS],
                                   [{**n, "description": "x" * 601} for n in CRUDAS],
                                   [{k: v for k, v in n.items() if k != "description"} for n in CRUDAS]])
def test_una_lista_que_cambio_de_forma_se_dice(lista):
    assert corre(lista=lista)[1]["estado"] == "error"


def test_una_nota_ilegible_no_tapa_a_las_demas():
    rota = {**CRUDAS[0], "title": "Atico - Ocoña \ud83d"}
    filas, _, eventos = corre(lista=[rota, *CRUDAS[1:]])
    assert list(filas) == [PLAZO, PUENTE] and "1 sin leer" in eventos[0]["message"]


def test_una_nota_con_fecha_de_manana_espera_y_no_tapa_a_las_demas():
    manana = nota("Atico - Ocoña", dia="29 de diciembre de 2026")
    assert list(corre(lista=[manana, *CRUDAS])[0]) == [PLAZO, PUENTE], "a las 9 de la noche del 28 en Lima ya es 29 en UTC"
    assert list(corre(lista=[manana, *CRUDAS], ahora="2026-12-29T05:00:00Z")[0]) == ["via-nota:7", PLAZO, PUENTE]


def test_una_nota_sobre_dos_tramos_sale_en_los_dos_con_otro_id():
    filas = corre(lista=[nota("Cerradas Atico - Ocoña y Olmos - Piura")])[0]
    assert {k: v["nombre"].split("Tramo: ")[1] for k, v in filas.items()} == {"via-nota:7": "Atico - Ocoña", "via-nota:7-2": "Olmos - Piura"}


def test_sin_el_reporte_de_vias_no_se_sabe_que_sigue_cerrado():
    ctx = Contexto(desde_iso("2026-12-29T02:22:00Z"), pedir_de(FIXTURES), {})
    ficha, filas, _ = externo.lee_fuente(ext_mtc_notas.NOTAS, ext_mtc_notas.notas, ctx)
    assert ficha["estado"] == "error" and "vías" in filas[0]["motivo"]
