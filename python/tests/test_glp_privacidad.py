"""Nada de una fila de la lista de GLP sale de la lectura: ni el dueño, ni el RUC, ni la dirección, ni el código del grifo."""

from __future__ import annotations

import argparse
import json
import re
from datetime import timedelta

import pytest

import glp_muestra as m
from enso.tablero import glp

ROTAS = {
    "bien": lambda b: b,
    "cortada a media fila": lambda b: b[:-90],
    "otro separador": lambda b: b.replace(b";", b"|"),
    "sin una columna": lambda b: b.replace("FECHA DE REGISTRO".encode(), b"FECHA"),
    "fechas al revés": lambda b: re.sub(rb"(\d{4})/(\d\d)/(\d\d)", rb"\3/\2/\1", b),
    "precios con letras": lambda b: b.replace(b"8,49", b"S/ ocho"),
    "sin encabezado: la primera línea es un grifo": lambda b: b.split(b"\r\n", 1)[1],
    "sin saltos de línea": lambda b: b.replace(b"\r\n", b"  "),
    "otra codificación": lambda b: b.decode().encode("latin-1", "replace"),
    "provincias desconocidas": lambda b: b.replace(b"AREQUIPA", b"MARTE").replace(b";LIMA;LIMA;", b";MARTE;MARTE;"),
}


@pytest.mark.parametrize("como", ROTAS)
def test_ni_el_documento_ni_lo_que_se_imprime_traen_nada_de_una_fila(como, tmp_path, capsys, monkeypatch):
    """Se corre el programa entero, como en Actions, con la lista bien y con cada forma de romperse, y se mira todo lo que dejó."""
    callan = m.calla(m.AREQUIPA, .5, m.HOY - timedelta(3), m.HOY)
    (tmp_path / "entra").mkdir()
    lista = tmp_path / "entra" / "lista.csv"
    lista.write_bytes(ROTAS[como](m.lista(callan=callan)))
    monkeypatch.chdir(tmp_path)
    doc = tmp_path / "sale" / "senal.json"
    glp.leer(_args(doc, lista), m.ahora(), None)
    salida = capsys.readouterr()
    dejo = [p for p in tmp_path.rglob("*") if p.is_file() and p != lista]
    assert dejo == [doc]  # ningún archivo aparte del documento
    _sin_nada_de_nadie(doc.read_text(encoding="utf-8") + salida.out + salida.err)


def _sin_nada_de_nadie(todo: str) -> None:
    assert not [x for x in (*m.PRIVADO, "MARTE") if x in todo]
    assert not m.codigos_de_grifo() & set(re.findall(r"\d+", todo))
    assert not re.search(r"\b(10|15|17|20)\d{9}\b", todo)  # la forma de un RUC, sea de quien sea


def _args(doc, *archivos):
    return argparse.Namespace(doc=doc, archivo=list(archivos), forzar=False)


def test_el_documento_solo_tiene_las_claves_del_contrato(tmp_path):
    """Una lista cerrada: una clave nueva, por ejemplo un ejemplo de fila para depurar, hace fallar esto."""
    lista = tmp_path / "lista.csv"
    lista.write_bytes(m.lista(callan=m.calla(m.TACNA, .6, m.HOY - timedelta(3), m.HOY)))
    glp.leer(_args(tmp_path / "s.json", lista), m.ahora(), None)
    doc = json.loads((tmp_path / "s.json").read_text(encoding="utf-8"))
    assert set(doc) == {"schema", "nota", "estado", "motivo", "origen", "leidoEn", "datosHasta", "desde", "intento", "marca", "pais", "provincias", "dias",
                        "lector", "relevo", "difieren", "lecturas"}
    assert doc["lecturas"]["peru"] is None and set(doc["lecturas"]["github"]) == {"en", "motivo", "cuenta"}
    assert set(doc["lecturas"]["github"]["cuenta"]) == {"dia", "habituales", "posibles"}
    _claves_de_las_listas(doc)


def _claves_de_las_listas(doc: dict) -> None:
    assert {k for p in doc["provincias"] for k in p} == {"ubigeo", "habituales", "sin2", "puntos", "posible"}
    assert {k for d in doc["dias"] for k in d} == {"dia", "juzgadas", "posibles"}


def test_la_semilla_solo_trae_cuentas():
    filas = glp.SEMILLA.read_text(encoding="utf-8").splitlines()
    assert filas[0] == "dia,ubigeo,habituales,sin2"
    assert not [f for f in filas[1:] if not re.fullmatch(r"2026-\d\d-\d\d,(PE|\d{4}),\d{1,3},\d{1,3}", f)]


def test_ningun_grifo_solo_en_una_cuenta_publicada(tmp_path):
    """Con menos de doce habituales una provincia ni se nombra: una cuenta de uno señalaría a un negocio."""
    lista = tmp_path / "lista.csv"
    lista.write_bytes(m.lista())
    glp.leer(_args(tmp_path / "s.json", lista), m.ahora(), None)
    doc = json.loads((tmp_path / "s.json").read_text(encoding="utf-8"))
    assert min(p["habituales"] for p in doc["provincias"]) >= 12
    assert "2101" not in {p["ubigeo"] for p in doc["provincias"]}  # Puno, con 8, sí estaba en la lista
