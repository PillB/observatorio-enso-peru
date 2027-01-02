"""Las dos frases sobre la ciudad que queda detrás de un cierre: que salgan juntas, con todas las ciudades y con las cifras medidas."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

pytest.importorskip("numpy")

from enso.cadenas import efectos_bloqueos as b  # noqa: E402
from enso.cadenas.efectos_ciudad import Bloqueadas, EnElCaso  # noqa: E402
from enso.cadenas.pronostico_panel import DatosNoSirven  # noqa: E402

HALLADO = {"cifra": [0.318, -0.306, 0.942, -0.645, 1.282], "episodios": 23, "ciudades": 19}
PAGADO = {"08": {"valor": 27.5, "li95": 14.1, "ls95": 42.0}}


def _caso(callaron=(), quietas=(), **sube) -> Bloqueadas:
    return Bloqueadas({c[1:]: EnElCaso(v, 1, 1, 0.0, {}) for c, v in sube.items()}, [*callaron], [*quietas])


def test_van_todas_las_bloqueadas_de_la_que_mas_subio_a_la_que_menos_y_las_que_callaron():
    """Ica y Tacna bajan 3: a igual cifra, por su nombre. Andahuaylas y Juliaca son provincias; las demás, la capital de su departamento."""
    (sale,) = b.arma(HALLADO, _caso(["2111"], ["08"], _23=-2.54, _17=35.03, _11=-2.82, _0302=-6.07), PAGADO)["bloqueos"]
    assert [(x["nombre"], x["valor"]) for x in sale["semanas"]["ciudades"]] == [("Puerto Maldonado", 35), ("Ica", -3), ("Tacna", -3), ("Andahuaylas", -6)]
    assert (sale["semanas"]["sinInformar"], sale["semanas"]["precioQuieto"], sale["semanas"]["bloqueadas"]) == (["Juliaca"], ["Cusco"], 6)


@pytest.mark.parametrize("pagado", [{}, {"17": PAGADO["08"]}, {"08": {"valor": 9.0, "li95": 0.0, "ls95": 20.0}}, {"08": {"valor": 9.0, "li95": -1.0, "ls95": 20.0}}], ids=["sin medir", "de otra ciudad", "toca el cero", "con el cero dentro"])
def test_no_se_dice_que_las_familias_pagaron_mas_si_la_encuesta_no_lo_muestra(pagado):
    with pytest.raises(DatosNoSirven, match="^08: su precio oficial se repite"):
        b.arma(HALLADO, _caso(quietas=["08"], _17=35.0), pagado)
    assert b.arma(HALLADO, _caso(_17=35.0), pagado)["bloqueos"][0]["semanas"]["precioQuieto"] == [], "sin ciudades quietas no hace falta"


def test_el_rango_del_cierre_corto_es_el_de_95_de_cada_100():
    dias = b.arma(HALLADO, _caso(_17=35.0), {})["bloqueos"][0]["dias"]
    assert (dias["valor"], dias["rango"], dias["episodios"], dias["ciudades"]) == (0.3, [-0.6, 1.3], 23, 19)
    assert (dias["desde"], dias["hasta"]) == ("2019-01", "2025-12")


def test_lo_que_se_publica_son_las_nueve_que_sirven_la_que_repetia_y_la_que_callo():
    """A mano, de la tabla de ``efectos-resultados.md``, que Validación repitió con su propio programa."""
    (sale,) = json.loads((Path(b.__file__).parents[1] / "data" / "cadenas" / "partes" / "bloqueos.json").read_text(encoding="utf-8"))["bloqueos"]
    assert {x["nombre"]: x["valor"] for x in sale["semanas"]["ciudades"]} == {"Puerto Maldonado": 37, "Puno": 35, "Abancay": 32, "Pucallpa": 9, "Moquegua": 6, "Arequipa": 4, "Tacna": -1, "Ica": 0, "Andahuaylas": -5}
    assert (sale["semanas"]["sinInformar"], sale["semanas"]["precioQuieto"], sale["semanas"]["hasta"]) == (["Juliaca"], ["Cusco"], "2023-01")
    assert (sale["dias"]["valor"], sale["dias"]["rango"], sale["dias"]["episodios"], sale["dias"]["ciudades"]) == (0.9, [-0.4, 2.1], 18, 19)
    assert (sale["dias"]["frase"], sale["semanas"]["frase"]) == (b.DIAS, b.SEMANAS)
