"""Ningún cambio de formato conocido cambia un indicador del tablero en silencio (``tools/deriva_tablero.py``)."""

from __future__ import annotations

from collections import Counter

import entre_todos
import pytest

from enso.tablero import externo
from tools import deriva_tablero as d


@pytest.fixture(scope="module")
def casos(tmp_path_factory):
    """``d.simula()``, familia por familia y repartida entre los procesos que la piden: entera tarda minuto y medio."""
    comun, familias = entre_todos.carpeta_comun(tmp_path_factory, "deriva-tablero"), d._por_familia()
    return sum(entre_todos.reparte(comun, sorted(familias), lambda familia: d.simula({familia}, familias)), [])


def test_ningun_cambio_pasa_callado(casos):
    assert [f"{c.clave} {c.cambio}: {c.detalle}" for c in d.malos(casos)] == []


def test_lo_aceptado_sigue_pasando_callado(casos):
    """Lo de ``ALLOWLIST`` se detecta de verdad. Cuando su lector avise, esta prueba obliga a quitarlo de la lista."""
    assert {(c.clave, c.cambio) for c in casos if c.veredicto == d.SILENT} == set(d.ALLOWLIST)


def test_se_prueban_todas_las_fuentes_que_se_piden(casos):
    pedidas = {f.id for f, _ in externo.LECTORES if f.clase != "manual"}
    assert {par[0].id for pares in d._por_familia().values() for par in pares} == pedidas
    assert {c.clave for c in casos} == set(d._por_familia())
    assert Counter(c.veredicto for c in casos)[d.LOUD] > 150  # si nada avisara, no se estaría probando nada


def test_cada_lector_corre_a_la_hora_de_sus_respuestas():
    """Con una hora anterior se rechaza todo como futuro: cada cambio sale ruidoso y no se prueba nada."""
    futuras = [f.id for f, lee in d.LECTORES for e in d._corre([(f, lee)])[1] if "hora futura" in e["message"]]
    assert futuras == []


def test_las_lagunas_se_leen_enteras_antes_de_cambiarlas():
    """Con lo archivado, sin tocar: las cinco vigentes, tres con su distancia al umbral crítico y ningún aviso."""
    filas, eventos, _ = d._corre([par for par in d.LECTORES if par[0].id == "inaigem-lagunas"])
    textos = [i["nivel"]["texto"] for i in filas.values() if i["estado"] == "vigente"]
    assert (len(textos), sum("umbral crítico" in t for t in textos), eventos) == (5, 3, [])


@pytest.mark.parametrize("cambio", ["escala", "coma", "vacia", "sin-zona"])
def test_los_cambios_pedidos_tocan_algo(casos, cambio):
    assert d.LOUD in {c.veredicto for c in casos if c.cambio == cambio}


def test_un_aviso_que_ya_salia_sin_el_cambio_no_cuenta(monkeypatch):
    """El Excel del MTC archivado avisa siempre de dos respuestas que faltan. Con un lector que pierde un tramo sin decirlo, eso no basta."""
    par = next(p for p in d.LECTORES if p[0].id == "mtc-vias")
    corre = d._corre

    def pierde_uno(lectores, familia="", cambia=None):
        filas, eventos, pedidas = corre(lectores)
        return (dict(list(filas.items())[1:]) if cambia else filas), eventos, pedidas
    monkeypatch.setattr(d, "_por_familia", lambda: {"mtc-reporte.xlsx": [par]})
    monkeypatch.setattr(d, "_corre", pierde_uno)
    assert corre([par])[1] and {c.veredicto for c in d.simula()} == {d.SILENT}


def test_un_valor_que_cambia_sin_aviso_es_silencioso():
    base = {"valor": 3, "denominador": None, "nivel": None, "datosHasta": "x", "estado": "vigente"}
    otro, hueco = {**base, "valor": 4}, {**base, "valor": None, "estado": "sin_dato"}
    veredictos = [d.veredicto({"a": base}, x, e)[0] for x, e in (
        ({"a": otro}, []), ({}, []), ({"a": otro}, [{"message": "m"}]), ({"a": hueco}, []), ({"a": base}, []))]
    assert veredictos == [d.SILENT, d.SILENT, d.LOUD, d.LOUD, d.BENIGN]
