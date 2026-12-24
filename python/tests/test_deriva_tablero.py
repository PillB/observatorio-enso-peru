"""Ningún cambio de formato conocido cambia un indicador del tablero en silencio (``tools/deriva_tablero.py``)."""

from __future__ import annotations

from collections import Counter

import pytest

from enso.tablero import externo
from tools import deriva_tablero as d


@pytest.fixture(scope="module")
def casos():
    return d.simula()


def test_ningun_cambio_pasa_callado(casos):
    assert [f"{c.clave} {c.cambio}: {c.detalle}" for c in d.malos(casos)] == []


def test_se_prueban_todas_las_fuentes_que_se_piden(casos):
    pedidas = {f.id for f, _ in externo.LECTORES if f.clase != "manual"}
    assert {par[0].id for pares in d._por_familia().values() for par in pares} == pedidas
    assert {c.clave for c in casos} == set(d._por_familia())
    assert Counter(c.veredicto for c in casos)[d.LOUD] > 150  # si nada avisara, no se estaría probando nada


@pytest.mark.parametrize("cambio", ["escala", "coma", "vacia", "sin-zona"])
def test_los_cambios_pedidos_tocan_algo(casos, cambio):
    assert d.LOUD in {c.veredicto for c in casos if c.cambio == cambio}


def test_un_valor_que_cambia_sin_aviso_es_silencioso():
    base = {"valor": 3, "denominador": None, "nivel": None, "datosHasta": "x", "estado": "vigente"}
    otro, hueco = {**base, "valor": 4}, {**base, "valor": None, "estado": "sin_dato"}
    veredictos = [d.veredicto({"a": base}, x, e)[0] for x, e in (
        ({"a": otro}, []), ({}, []), ({"a": otro}, [{"message": "m"}]), ({"a": hueco}, []), ({"a": base}, []))]
    assert veredictos == [d.SILENT, d.SILENT, d.LOUD, d.LOUD, d.BENIGN]
