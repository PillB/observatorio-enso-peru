"""Ningún documento con datos internos de una organización entra al repositorio, que es público.

El tablero estratégico intercambia documentos ``tablero-interno/N`` (sedes, continuidad, personal). En el repositorio
solo puede haber ejemplos inventados, que llevan ``"demo": true``. La prueba mira los archivos que git sigue, no los
del disco, y no usa código del proyecto: si el validador del tablero fallara, esta barrera seguiría en pie.
"""
from __future__ import annotations

import json
import re
import subprocess

import pytest
from conftest import ROOT

REPO = ROOT.parent
_INTERNO = re.compile(rb'"tablero-interno\\?/\d+"')


def _documentos(valor):
    """Todos los objetos ``tablero-interno`` de un JSON, también los anidados en listas o en otro documento."""
    if isinstance(valor, dict):
        if str(valor.get("schema", "")).startswith("tablero-interno/"):
            yield valor
        hijos = valor.values()
    else:
        hijos = valor if isinstance(valor, list) else ()
    for hijo in hijos:
        yield from _documentos(hijo)


def _fugas(contenido: bytes) -> int:
    """Cuántos documentos internos sin ``demo: true`` hay.

    El esquema se mira ya decodificado: ``tablero-interno\\/1``, con la barra escapada como la escribe PHP, es el
    mismo texto. Los bytes solo se buscan si el JSON no se puede leer; si ahí se nombra el esquema, cuenta como fuga.
    """
    try:
        valor = json.loads(contenido)
    except ValueError:
        return int(_INTERNO.search(contenido) is not None)
    return sum(doc.get("demo") is not True for doc in _documentos(valor))


@pytest.mark.nucleo
def test_no_hay_datos_internos_en_los_archivos_que_sigue_git():
    salida = subprocess.run(["git", "ls-files", "-z", "--", "*.json"], cwd=REPO, capture_output=True, check=True)
    archivos = [REPO / nombre for nombre in salida.stdout.decode("utf-8").split("\0") if nombre]
    assert len(archivos) >= 20, archivos  # si git no lista nada, la prueba no probaría nada
    con_fuga = [str(a.relative_to(REPO)) for a in archivos if a.is_file() and _fugas(a.read_bytes())]
    assert not con_fuga, (
        f"documentos internos sin «demo: true» en un repositorio público: {con_fuga}. No basta con borrarlos: "
        "avisa al dueño, porque quedan en el historial (AGENT.md, sección 8)")


@pytest.mark.parametrize(("contenido", "fugas"), [
    (b'{"schema": "tablero-interno/1", "demo": true}', 0),
    (b'{"schema": "tablero-interno/1", "demo": false}', 1),
    (b'{"schema": "tablero-interno/1"}', 1),
    (b'{"schema": "tablero-interno/1", "demo": "true"}', 1),
    (b'{"schema": "tablero-interno/2", "demo": 1}', 1),
    (b'[{"schema": "tablero-interno/1", "demo": true}, {"x": {"schema": "tablero-interno/1"}}]', 1),
    (b'{"schema": "tablero-interno/1", "demo": true', 1),
    (rb'{"schema": "tablero-interno\/1", "demo": false}', 1),
    (rb'{"schema": "tablero-interno\/1", "demo": true}', 0),
    (rb'{"schema": "tablero-interno\/1", "demo": false', 1),
    ('{"schema": "tablero-interno/1", "demo": false}'.encode("utf-16"), 1),
    (b'{"schema": "tablero-externo/1", "demo": false}', 0),
    (b'[{"schema": "tablero-interno/1", "demo": true}, {"schema": "tablero-externo/1", "demo": false}]', 0),
])
def test_la_barrera_distingue_un_ejemplo_de_un_dato_real(contenido, fugas):
    assert _fugas(contenido) == fugas
