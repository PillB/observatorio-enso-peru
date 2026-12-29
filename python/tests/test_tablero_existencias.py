"""Las existencias de DIGEMID que lleva la página salen de sus tablas."""

from tools import tablero_existencias


def test_el_archivo_de_la_pagina_es_el_que_dan_las_tablas():
    assert tablero_existencias.SALIDA.read_text(encoding="utf-8") == tablero_existencias.modulo(), "correr python -m tools.tablero_existencias"


def test_las_36_regiones_suman_en_sus_25_departamentos():
    """Sumas hechas a mano con el cuadro oficial: las tres de Piura, las cinco de Lima y las tres de Apurímac."""
    por = tablero_existencias.por_departamento()
    assert len(por) == 25
    assert por["20"] == [84 + 202 + 150, 14 + 121 + 92, 0 + 6 + 6]
    assert por["15"] == [343 + 97 + 146 + 121 + 91, 108 + 10 + 8 + 2 + 0, 18 + 0 + 0 + 1 + 0]
    assert por["03"] == [276 + 96 + 57, 11 + 2 + 6, 0]
