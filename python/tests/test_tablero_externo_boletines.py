"""Diarreas, respiratorias y mercado mayorista del tablero: tres boletines en PDF. Los valores esperados se leyeron a mano en
los PDF (SE 48 de 2026 y 23 de diciembre). Las alteraciones se hacen sobre el texto que sale del PDF archivado."""

from __future__ import annotations

import gzip
import json
from datetime import date

import pytest

from enso.tablero import ext_boletines, ext_lento, ext_midagri, externo
from enso.tablero.ext_base import FuenteCaida
from tests.test_tablero_externo import FIXTURES
from tests.test_tablero_externo_servicios import AHORA, con

VIGILANCIA = gzip.decompress((FIXTURES / "cdc-vigilancia.html.gz").read_bytes()).decode()
#: Sin las salas interactivas: los boletines son el respaldo (las salas se prueban en ``test_tablero_externo_salas``).
SIN_SALAS = {f"sala-{n}.html": FuenteCaida("no respondió") for n in ("eda", "ira")} | {"cdc-diaria-leptospirosis": FuenteCaida("no respondió")}
CDC = {**SIN_SALAS, "cdc-vigilancia.html": VIGILANCIA, "cdc-edas.pdf": (FIXTURES / "cdc-edas.pdf").read_bytes(),
       "cdc-iras.pdf": (FIXTURES / "cdc-iras.pdf").read_bytes()}
#: Del boletín de leptospirosis se archivaron las tres páginas que se leen, sin sus imágenes: entero pesa 5,4 MB.
LENTO = {"cdc-vigilancia.html": VIGILANCIA, "cdc-leptospirosis.pdf": (FIXTURES / "cdc-leptospirosis.pdf").read_bytes()}
EDA, IRA = (ext_boletines.texto(CDC[f"cdc-{n}.pdf"]) for n in ("edas", "iras"))
LEPTO = ext_boletines.texto(LENTO["cdc-leptospirosis.pdf"])
LISTA, MES = (gzip.decompress((FIXTURES / f"midagri-{n}.html.gz").read_bytes()).decode() for n in ("lista", "mes"))
MIDAGRI = {"midagri-lista.html": LISTA, "midagri-mes.html": MES, "midagri-boletin.pdf": (FIXTURES / "midagri-boletin.pdf").read_bytes()}


# --- Diarreas y respiratorias --------------------------------------------------------------------------------------------

def test_diarreas_de_la_semana_48():
    ids, lectura, _ = con(ext_boletines.diarreas, CDC)
    assert {c: ids[f"diarreas-casos:{c}"]["valor"] for c in ("PE", "15", "16", "10", "17", "07")} == {
        "PE": 1435435, "15": 432945, "16": 103053, "10": 44944, "17": 8854, "07": 60048}
    assert (ids["diarreas-muertes:PE"]["valor"], ids["diarreas-cambio:PE"]["valor"]) == (28, 13.8)
    assert len([i for i in ids if i.startswith("diarreas-casos:")]) == 26
    assert ids["diarreas-casos:PE"]["datosHasta"] == "2026-12-06T04:59:59Z", "el sábado 5, a medianoche de Lima"


def test_el_boletin_enlaza_su_pdf_y_avisa_que_es_el_respaldo():
    ids, lectura, _ = con(ext_boletines.diarreas, CDC)
    assert ids["diarreas-casos:PE"]["enlace"].endswith("/2026/SE48/edas.pdf")
    assert [c for c, _ in lectura.avisos] == ["tablero-fuente-caida"] and "boletín en PDF" in lectura.avisos[0][1]


def test_respiratorias_dice_que_son_menores_de_5():
    ids, _, _ = con(ext_boletines.respiratorias, CDC)
    assert (ids["respiratorias-casos:PE"]["valor"], ids["respiratorias-cambio:PE"]["valor"]) == (1674222, -7.9)
    assert all("menores de 5 años" in i["nombre"] for i in ids.values())


@pytest.mark.parametrize("lee, texto, antes, despues, dice", [
    (ext_boletines.lee_eda, EDA, "AREQUIPA 109287 7,6 660,1 108308", "AREQUIPA 109387 7,6 660,1 108408", "no suma el total"),
    (ext_boletines.lee_eda, EDA, "AREQUIPA 109287 7,6 660,1 108308", "AREQUIPA 109387 7,6 660,1 108308", "formas clínicas de AREQUIPA"),
    (ext_boletines.lee_eda, EDA, "TUMBES 11464", "TUMBES s/d", "24 de 25"),
    (ext_boletines.lee_eda, EDA, "Se han reportado 28 muertes", "Se han reportado 29 muertes", "no suma el total"),
    (ext_boletines.lee_eda, EDA, "Hasta la SE 48 - 2026", "Hasta la SE 47 - 2026", "hasta la SE 48 de 2026"),
    (ext_boletines.lee_eda, EDA, "se notificó 1260888", "se notificó 1260889", "no son los de su tabla"),
    (ext_boletines.lee_ira, IRA, "7494,53 casos", "494,53 casos", "menores de 5 años"),
    (ext_boletines.lee_ira, IRA, "la razón es de", "la tasa es de", "menores de 5 años"),
    (ext_boletines.lee_lepto, LEPTO, "se notificaron 21214 casos", "se notificaron 21241 casos", "dos totales de casos"),
    (ext_boletines.lee_lepto, LEPTO, "Piura (16)", "Piura (17)", "no suman el total"),
    (ext_boletines.lee_lepto, LEPTO, "2026 se notificaron", "2026 se registraron", "los casos hasta la SE 48"),
    (ext_boletines.lee_lepto, LEPTO, "se observa una reducción", "hay una reducción", "ya no compara"),
])
def test_un_boletin_que_no_cuadra_no_se_publica(lee, texto, antes, despues, dice):
    assert texto.count(antes) == 1
    with pytest.raises(FuenteCaida, match=dice):
        lee(texto.replace(antes, despues), 2026, 48)


def test_el_pdf_se_baja_una_vez_por_edicion_y_la_nueva_manda():
    estado: dict = {}
    assert con(ext_boletines.diarreas, CDC, estado=estado)[2] == ["sala-eda.html", "cdc-vigilancia.html", "cdc-edas.pdf"]
    assert con(ext_boletines.diarreas, CDC, estado=estado)[2] == ["sala-eda.html", "cdc-vigilancia.html"]
    nueva = {**CDC, "cdc-vigilancia.html": VIGILANCIA + VIGILANCIA.replace("SE48/edas.pdf", "SE49/edas.pdf")}
    ids, lectura, pedidos = con(ext_boletines.diarreas, nueva, estado=estado)
    assert pedidos[-1] == "cdc-edas.pdf", "la 49 está enlazada: se pide"
    assert "hasta la SE 48" in ids["diarreas-casos:PE"]["nombre"], "ese PDF dice 48, no 49: sigue la anterior, con su fecha"
    assert "se sigue con la edición anterior" in lectura.avisos[1][1]


def test_un_boletin_viejo_se_rotula_y_sin_memoria_una_caida_es_un_hueco():
    motivo = {h: con(ext_boletines.diarreas, CDC, h)[0]["diarreas-casos:20"]["motivo"] for h in ("2026-12-19T04:00:00Z", "2026-12-19T06:00:00Z")}
    assert list(motivo.values()) == [None, "El último boletín llega hasta el 05/12"]
    with pytest.raises(FuenteCaida, match="respondió otra cosa"):
        con(ext_boletines.diarreas, {**CDC, "cdc-edas.pdf": b"<html>portada</html>"})
    with pytest.raises(FuenteCaida, match="ya no enlaza"):
        con(ext_boletines.respiratorias, {**CDC, "cdc-vigilancia.html": VIGILANCIA.replace("iras.pdf", "ira.pdf")})


# --- Leptospirosis: se baja aparte ---------------------------------------------------------------------------------------

def _baja(carpeta, respuestas=LENTO) -> tuple[int, dict | None]:
    """(salida de ext_lento, la memoria que deja) con esas respuestas."""
    fuente = carpeta / "respuestas"
    fuente.mkdir(exist_ok=True)
    for clave, cuerpo in respuestas.items():
        (fuente / clave).write_bytes(cuerpo.encode() if isinstance(cuerpo, str) else cuerpo)
    memoria = carpeta / "lento.json"
    salida = ext_lento.main(["--memoria", str(memoria), "--ahora", AHORA, "--fixtures", str(fuente)])
    return salida, json.loads(memoria.read_text()) if memoria.exists() else None


def test_leptospirosis_de_la_semana_48_llega_de_la_corrida_aparte(tmp_path):
    salida, memoria = _baja(tmp_path)
    assert salida == 0
    ids, _, pedidos = con(ext_boletines.leptospirosis, SIN_SALAS, estado=memoria)
    assert {k: (i["valor"], i["estado"]) for k, i in ids.items()} == {
        "leptospirosis-casos:PE": (21214, "atrasado"), "leptospirosis-muertes:PE": (92, "atrasado")}, "la sala diaria es más nueva"
    otra, _, mas = con(ext_boletines.boletin_lepto, {"cdc-vigilancia.html": VIGILANCIA}, estado=memoria)
    assert {k: (i["valor"], i["estado"]) for k, i in otra.items()} == {"leptospirosis-cambio:PE": (-63.1, "vigente")}
    pedidos += mas
    assert not any(".pdf" in str(p) for p in pedidos), "la corrida de cada hora no espera al boletín"
    assert ids["leptospirosis-casos:PE"]["datosHasta"] == "2026-12-06T04:59:59Z"


def test_una_edicion_nueva_ilegible_falla_y_conserva_la_anterior(tmp_path, capsys):
    _, antes = _baja(tmp_path)
    salida, despues = _baja(tmp_path, {**LENTO, "cdc-vigilancia.html": VIGILANCIA.replace("SE48/lepto", "SE49/lepto")})
    assert (salida, despues) == (1, antes)
    assert "se sigue con la edición anterior" in capsys.readouterr().err


def test_sin_edicion_ninguna_dice_por_que(tmp_path):
    assert _baja(tmp_path, {**LENTO, "cdc-leptospirosis.pdf": "<html>"}) == (1, None)
    with pytest.raises(FuenteCaida, match="una vez al día"):
        con(ext_boletines.leptospirosis, SIN_SALAS, estado={})


def test_la_corrida_de_cada_hora_publica_lo_que_dejo_la_aparte(tmp_path):
    assert _baja(tmp_path)[1] == {k: v for k, v in json.loads((FIXTURES / "estado-inicial.json").read_text()).items() if k == "cdc-leptospirosis"}
    (tmp_path / "estado.json").write_text('{"avisos": {}}')
    a = ["--out", str(tmp_path / "doc.json"), "--fixtures", str(FIXTURES), "--corte", AHORA, "--estado", str(tmp_path / "estado.json")]
    valores = []
    for lento in ([], ["--lento", str(tmp_path / "lento.json")]):
        externo.main(a + lento)
        filas = json.loads((tmp_path / "doc.json").read_text())["indicadores"]
        valores.append([i["valor"] for i in filas if i["fuente"].startswith("cdc-leptospirosis")])
    assert valores == [[None, None], [21214, 92, -63.1]]


@pytest.mark.parametrize("dice, cambio", [("una reducción del 63,1%", -63.1), ("un incremento del 12%", 12.0), ("un aumento del 7,5 %", 7.5)])
def test_el_sentido_del_cambio(dice, cambio):
    assert ext_boletines.lee_lepto(LEPTO.replace("una reducción del 63,1%", dice), 2026, 48)["cambio"] == cambio


# --- Mercado mayorista ---------------------------------------------------------------------------------------------------

def test_mercado_del_23_de_diciembre():
    ids, lectura, _ = con(ext_midagri.mercado, MIDAGRI)
    assert {k: i["valor"] for k, i in ids.items()} == {
        "mercado-total:15": 6785, "mercado-total-cambio:15": 38, "mercado-papa:15": 2255, "mercado-papa-cambio:15": 45}
    assert ids["mercado-total-cambio:15"]["nombre"] == "Ingreso de alimentos frente a los cuatro miércoles anteriores"
    assert ids["mercado-total:15"]["datosHasta"] == "2026-12-23T11:00:00Z" and "no al país" in lectura.detalle


def _con_texto(monkeypatch, antes: str, despues: str) -> dict:
    texto = " ".join(ext_midagri.pdf_text(MIDAGRI["midagri-boletin.pdf"]).split())
    assert texto.count(antes) == 1
    monkeypatch.setattr(ext_midagri, "pdf_text", lambda _: texto.replace(antes, despues))
    return con(ext_midagri.mercado, MIDAGRI)[0]


def test_menor_resta_y_similar_no_inventa_un_cero(monkeypatch):
    ids = _con_texto(monkeypatch, "toneladas de productos, cantidad mayor en 38% respecto al", "toneladas de productos, cantidad menor en 38% respecto al")
    assert ids["mercado-total-cambio:15"]["valor"] == -38
    monkeypatch.undo()
    ids = _con_texto(monkeypatch, "toneladas de papa, cantidad mayor en 45% respecto al", "toneladas de papa, cantidad similar al")
    papa = ids["mercado-papa-cambio:15"]
    assert (papa["valor"], papa["estado"], ids["mercado-papa:15"]["valor"]) == (None, "vigente", 2255) and "similar al promedio" in papa["nombre"]


@pytest.mark.parametrize("antes, despues, dice", [
    ("Lima, 23 de diciembre", "Lima, 22 de diciembre", "fecha de su nombre"),
    ("Asimismo, ingresaron 2 255", "Asimismo, ingresaron 22 255", "no cabe en el total"),
    ("Asimismo, ingresaron 2 255", "Además, hubo 2 255", "como antes"),
])
def test_un_boletin_del_mercado_que_no_cuadra_no_se_publica(monkeypatch, antes, despues, dice):
    with pytest.raises(FuenteCaida, match=dice):
        _con_texto(monkeypatch, antes, despues)


def test_la_fecha_del_boletin_en_setiembre_y_en_septiembre(monkeypatch):
    texto = " ".join(ext_midagri.pdf_text(MIDAGRI["midagri-boletin.pdf"]).split())
    for mes in ("setiembre", "septiembre"):
        monkeypatch.setattr(ext_midagri, "pdf_text", lambda _, m=mes: texto.replace("23 de diciembre", f"23 de {m}"))
        assert ext_midagri.lee_boletin(b"", date(2026, 9, 23))["dia"] == "2026-09-23"


def test_cambio_de_mes_y_boletin_ilegible():
    """El 1 de enero la lista muestra una página nueva y vacía: sigue el último de diciembre hasta que venza."""
    estado: dict = {}
    con(ext_midagri.mercado, MIDAGRI, estado=estado)
    assert con(ext_midagri.mercado, MIDAGRI, estado=estado)[2] == ["midagri-lista.html", "midagri-mes.html"]
    vacia = {**MIDAGRI, "midagri-mes.html": "<html>sin boletines</html>"}
    ids, lectura, _ = con(ext_midagri.mercado, vacia, "2026-12-29T10:00:00Z", estado)
    assert ids["mercado-total:15"]["estado"] == "vigente" and "todavía no tiene" in lectura.avisos[0][1]
    ids, _, _ = con(ext_midagri.mercado, vacia, "2026-12-29T12:00:00Z", estado)
    assert ids["mercado-total:15"]["motivo"] == "El último boletín es el del 23/12"


def test_la_lista_elige_el_mes_mas_nuevo_y_recuerda_la_pagina():
    ctx = type("C", (), {"estado": {}, "pedir": staticmethod(lambda *_: (LISTA + LISTA.replace("/8885736-", "/9001000-")).encode())})()
    assert "/9001000-boletin-de-abastecimiento" in ext_midagri._pagina_del_mes(ctx)
    ctx.pedir = lambda *_: b"<html>otra lista</html>"
    assert "/9001000-" in ext_midagri._pagina_del_mes(ctx)
