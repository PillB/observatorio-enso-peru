"""La tabla de la sala diaria del CDC a la que le falta un departamento: no se usa, y se avisa (``ext_diaria``)."""

from __future__ import annotations

import json
from datetime import date

import pytest

from enso.tablero import ext_diaria, externo
from enso.tablero.ext_base import Contexto, FuenteCaida, desde_iso
from tests.test_tablero_externo_salas import AHORA, RESPUESTAS, alterada


def _sin(enfermedad: str, departamento: str) -> bytes:
    def quita(d):
        datos = d["tablas"]["casos"]["datos"]
        n = datos["Departamento"].index(departamento)
        for columna in datos.values():
            del columna[n]
    [(_, sala)] = alterada(f"cdc-diaria-{enfermedad}", quita).items()
    return json.dumps(sala).encode()


def _lee(cruda: bytes, estado: dict, enfermedad: str = "dengue"):
    return ext_diaria.lee(Contexto(desde_iso(AHORA), lambda *_: cruda, estado), enfermedad)


@pytest.mark.parametrize("enfermedad, quien", [("dengue", "LIMA"), ("dengue", "PIURA"), ("leptospirosis", "LORETO")])
def test_una_tabla_sin_un_departamento_que_tenia_casos_no_se_usa(enfermedad, quien):
    """La tabla omite al que no tiene casos: uno que falta por error quedaría en cero, y el país con menos, sin que nada lo diga."""
    clave, estado = f"cdc-diaria-{enfermedad}", {}
    entera, _ = _lee(RESPUESTAS[clave], estado, enfermedad)
    del estado[clave]["leido"]  # ya toca releer
    leida, avisos = _lee(_sin(enfermedad, quien), estado, enfermedad)
    assert (leida.tablas, estado[clave]["tablas"]) == (entera.tablas, entera.tablas)
    [dice] = [dice for codigo, dice in avisos if codigo == "tablero-fuente-caida"]
    assert quien.capitalize() in dice and "ya no trae a" in dice


def test_cuando_el_departamento_vuelve_la_tabla_se_usa_y_el_aviso_se_va():
    clave, estado = "cdc-diaria-dengue", {}
    _lee(RESPUESTAS[clave], estado)
    for cruda, avisa in ((_sin("dengue", "LIMA"), True), (RESPUESTAS[clave], False)):
        estado[clave].pop("leido", None)
        _, avisos = _lee(cruda, estado)
        assert any("ya no trae a" in dice for _, dice in avisos) is avisa


def test_el_total_del_pais_no_baja_en_el_documento():
    """La corrida entera: sin Lima, el Tablero decía 172 412 casos en vez de 207 064, y que el dengue bajaba 8 %."""
    clave, estado = "cdc-diaria-dengue", {}
    lectores = [x for x in externo.LECTORES if x[0].id == "cdc-dengue"]

    def corre(cruda):
        def pedir(que, _url):
            if que != clave:
                raise FuenteCaida("no respondió")
            return cruda
        doc, eventos, *_ = externo.documento(Contexto(desde_iso(AHORA), pedir, estado), desde_iso(AHORA), lectores)
        return {i["id"]: i["valor"] for i in doc["indicadores"]}, [e["message"] for e in eventos]
    antes, _ = corre(RESPUESTAS[clave])
    del estado[clave]["leido"]
    despues, mensajes = corre(_sin("dengue", "LIMA"))
    assert despues == antes and antes["dengue-casos:PE"] == 207064
    assert any("ya no trae a Lima" in m for m in mensajes)


def test_al_que_tenia_pocos_casos_o_en_un_anio_nuevo_si_se_le_cree():
    guardada = {"corte": "2026-12-30", "anio": 2026, "tablas": {"casos": {"17": [19], "20": [20]}}}

    def leida(anio: int, **casos) -> ext_diaria.Diaria:
        return ext_diaria.Diaria(date(anio, 1, 5), anio, {"casos": casos}, 0)
    ext_diaria._comprueba_que_esten(leida(2026, **{"17": [0], "20": [20]}), guardada, "dengue")
    ext_diaria._comprueba_que_esten(leida(2027, **{"17": [0], "20": [0]}), guardada, "dengue")
    ext_diaria._comprueba_que_esten(leida(2026, **{"17": [0], "20": [0]}), None, "dengue")
    with pytest.raises(FuenteCaida, match="Piura"):
        ext_diaria._comprueba_que_esten(leida(2026, **{"17": [1], "20": [0]}), guardada, "dengue")
