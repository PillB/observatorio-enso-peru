"""Ningún cambio de la fuente publica otra lista de dengue sin que nadie se entere (``tools/deriva_dengue.py``)."""

from __future__ import annotations

from collections import defaultdict

import pytest

from tools import deriva_dengue as d
from tools.deriva_tablero import BENIGN, LOUD, SILENT

DOC = {"corte": "x", "semana": 1, "periodo": 1, "pais": 1, "alto": [1], "entra": [2], "otros": [3], "avisos": [{"codigo": "a", "texto": "t"}]}


@pytest.fixture(scope="module")
def casos():
    return d.simula()


def test_ningun_cambio_pasa_callado(casos):
    """Cada guarda de la lectura tiene aquí el cambio que la hizo falta: quitar cualquiera de ellas deja uno en silencio."""
    assert [f"{c.clave} {c.cambio}: {c.detalle}" for c in d.malos(casos)] == []


def test_lo_que_se_acepta_en_silencio_sigue_siendo_lo_unico(casos):
    """Falla si una excepción ya no hace falta y queda escrita: taparía el mismo cambio el día en que vuelva a pasar callado."""
    assert {(c.clave, c.cambio) for c in casos if c.veredicto == SILENT} == set(d.ALLOWLIST)


def test_se_prueban_los_mismos_cambios_en_cada_escena(casos):
    """Falla si una escena deja de correr o si los cambios ya no tocan la lectura: sin cambios, todo sale igual."""
    por_escena = defaultdict(set)
    for c in casos:
        por_escena[c.clave].add(c.cambio)
    assert por_escena.pop("cierre") == {"sin-cambio", *d.DEL_ANIO} and set(por_escena) == set(d.escenas())
    assert set.intersection(*por_escena.values()) >= {*d.CUADRAN, "semanas-corridas", "semanas-adelantadas", "vacia", "cortado", "renombra:TODOS"}


def test_solo_un_cambio_de_los_que_cuadran_da_lo_mismo(casos):
    """Falla si un cambio deja de tocar la lectura y pasa por inofensivo. Con una sola semana del año, sus acumulados son los mismos casos."""
    iguales = [(c.clave, c.cambio) for c in casos if c.veredicto == BENIGN and c.cambio in {*d.CUADRAN, *d.DEL_ANIO}]
    assert iguales == [("enero", "acumulados")]


def test_una_lista_que_cambia_sin_aviso_es_silenciosa():
    otra, avisada = {**DOC, "entra": [9]}, {**DOC, "avisos": [*DOC["avisos"], {"codigo": "b", "texto": "u"}]}
    assert [d.veredicto(DOC, x)[0] for x in (otra, {**otra, "avisos": avisada["avisos"]}, avisada, {**DOC, "nota": 1}, {**otra, "avisos": []})] == [
        SILENT, LOUD, LOUD, BENIGN, SILENT]


def test_la_cuenta_de_avisos_sobre_la_historia_hecha_a_mano():
    """Trece semanas de 2026: en la 12 un distrito de Piura pasa de 20 a 110 casos, y ese aviso dura dos; en la 13 no trae ninguno y el país baja
    de 120 a 60. Falla si se salta la última semana o si el mayor cambio se busca solo hacia arriba."""
    semanas = [(2026, s) for s in range(1, 14)]
    r = d.umbrales(semanas, {"200101": [20] * 11 + [110, 0], "150101": [100 - s for s in range(11)] + [10, 60]})
    assert r == {"semanas": 2, "den-pais-salta": 1, "den-silencio": 1, "den-salto": 2, "copiada": 0,
                 "elPaisCambio": [2.0, 1.83, 1.85], "menosCasos": 60, "menosDistritos": 1}
