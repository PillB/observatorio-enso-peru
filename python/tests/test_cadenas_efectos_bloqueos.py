"""Las dos frases sobre la ciudad que queda detrás de un cierre: que salgan juntas, con todas las ciudades y con las cifras medidas."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

pytest.importorskip("numpy")

from enso.cadenas import efectos_bloqueos as b  # noqa: E402
from enso.cadenas.efectos_ciudad import EnElCaso  # noqa: E402

HALLADO = {"cifra": [0.318, -0.306, 0.942, -0.645, 1.282], "episodios": 23}


def _caso(**sube) -> dict[str, EnElCaso]:
    return {c[1:]: EnElCaso(v, 1, 1, 0.0, {}) for c, v in sube.items()}


def test_van_todas_las_bloqueadas_de_la_que_mas_subio_a_la_que_menos_y_las_que_callaron():
    """Ica y Tacna bajan 3: a igual cifra, por su nombre. Andahuaylas y Juliaca son provincias; las demás, la capital de su departamento."""
    (sale,) = b.arma(HALLADO, _caso(_23=-2.54, _17=35.03, _11=-2.82, _0302=-6.07, _08=0.88), ["2111"])["bloqueos"]
    assert [(x["nombre"], x["valor"]) for x in sale["semanas"]["ciudades"]] == [("Puerto Maldonado", 35), ("Cusco", 1), ("Ica", -3), ("Tacna", -3), ("Andahuaylas", -6)]
    assert sale["semanas"]["sinInformar"] == ["Juliaca"] and sale["semanas"]["bloqueadas"] == 6


def test_el_rango_del_cierre_corto_es_el_de_95_de_cada_100():
    dias = b.arma(HALLADO, _caso(_17=35.0), [])["bloqueos"][0]["dias"]
    assert (dias["valor"], dias["rango"], dias["episodios"], dias["ciudades"]) == (0.3, [-0.6, 1.3], 23, 26)
    assert (dias["desde"], dias["hasta"]) == ("2019-01", "2025-12")


def test_lo_que_se_publica_son_las_diez_que_informaron_y_la_que_callo():
    """A mano, de la tabla de ``efectos-resultados.md``, que Validación repitió con su propio programa."""
    (sale,) = json.loads((Path(b.__file__).parents[1] / "data" / "cadenas" / "partes" / "bloqueos.json").read_text(encoding="utf-8"))["bloqueos"]
    assert {x["nombre"]: x["valor"] for x in sale["semanas"]["ciudades"]} == {"Puerto Maldonado": 35, "Puno": 32, "Abancay": 31, "Pucallpa": 8, "Moquegua": 5, "Arequipa": 2, "Cusco": 1, "Tacna": -3,
                                                                              "Ica": -3, "Andahuaylas": -6}
    assert (sale["semanas"]["sinInformar"], sale["dias"]["rango"], sale["semanas"]["hasta"]) == (["Juliaca"], [-0.6, 1.3], "2023-01")
    assert (sale["dias"]["frase"], sale["semanas"]["frase"]) == (b.DIAS, b.SEMANAS)
