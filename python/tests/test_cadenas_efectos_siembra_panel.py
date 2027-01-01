"""La tabla de siembra: que una campaña sea de agosto a julio, que lo corregido después entre y que un hueco no pase por cero."""

from __future__ import annotations

import csv
import gzip
from math import log
from pathlib import Path

import pytest

from enso.cadenas import efectos_siembra_panel as s


def _deja(ruta: Path, *filas: dict) -> None:
    with (gzip.open if ruta.suffix == ".gz" else open)(ruta, "wt", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, filas[0].keys())
        w.writeheader()
        w.writerows(filas)


def _boletin(campana: int, orden: int, hectareas, acumulado: float = 99, alimento: str = "papa", lugar: str = "21") -> dict:
    return {"alimento": alimento, "lugar": lugar, "campana": campana, "orden": orden, "hectareas": hectareas, "acumulado": acumulado}


def _cierre(fecha: str, valor: float, serie: str = "siembra-cierre.papa", lugar: str = "21") -> dict:
    return {"serie": serie, "lugar": lugar, "fecha": fecha, "valor": valor}


@pytest.fixture
def datos(tmp_path: Path) -> Path:
    _deja(tmp_path / "siembra-2001-2015.csv.gz", _boletin(2012, 12, 5, acumulado=60), _boletin(2012, 1, 30), _boletin(2012, 5, 10), _boletin(2012, 6, ""), _boletin(2012, 1, 7, alimento="arroz"))
    _deja(tmp_path / "siembra-2015-16.csv", *({"alimento": "papa", "lugar": "21", "campana": c, "hectareas": ha} for c, ha in ((2014, 1), (2015, 50))))
    _deja(tmp_path / "cultivos-siembras.csv.gz", _cierre("2016-08-01", 20), _cierre("2017-07-01", 4), _cierre("2017-08-01", 9), _cierre("2016-09-01", 7, lugar="2101"), _cierre("2016-09-01", 7, lugar="PE"),
          _cierre("2016-09-01", 7, serie="siembra-avance.papa"), _cierre("2016-08-01", 7, lugar="03"), _cierre("2023-08-01", 7, lugar="03"))
    return tmp_path


def test_enero_es_de_la_campana_que_empezo_el_agosto_anterior():
    assert [s.AGOSTO.campana_de(2013, 7), s.AGOSTO.campana_de(2013, 8), s.MARZO.campana_de(2013, 2), s.MARZO.campana_de(2013, 3)] == [2012, 2013, 2012, 2013]
    assert [s.AGOSTO.ano_de(2012, 1), s.AGOSTO.ano_de(2012, 8)] == [2013, 2012]


def test_de_cada_departamento_sus_meses_y_el_que_no_se_publico_queda_en_blanco(datos):
    """El boletín cuenta los meses desde agosto: el 1 es agosto, el 5 diciembre, el 6 enero, el 12 julio. Ni provincias, ni el país, ni lo que todavía se corrige."""
    meses = s.por_mes(datos)
    assert meses["papa", "21"] == {(2012, 8): 30, (2012, 12): 10, (2013, 1): None, (2013, 7): 5, (2016, 8): 20, (2017, 7): 4, (2017, 8): 9}
    assert set(meses) == {("papa", "21"), ("papa", "03")}


def test_la_campana_entera_es_el_acumulado_de_julio_y_no_la_suma_de_los_meses(datos):
    """30 + 10 + 5 no es 60: lo que se corrigió después solo está en el acumulado. De 2015-16 vale el anuario, y de ahí solo esa. Apurímac 2023, a la que le falta un mes, no entra."""
    ha = s.hectareas(datos, s.por_mes(datos), s.AGOSTO)
    assert ha == {("papa", "21", 2012): 60, ("papa", "21", 2015): 50, ("papa", "21", 2016): 24, ("papa", "21", 2017): 9, ("papa", "03", 2016): 7}


def test_con_el_ano_cortado_en_marzo_se_suman_los_meses_y_no_entra_el_que_tiene_un_hueco(datos):
    """Enero de 2013, sin cifra, deja fuera 2012. Julio de 2013 ya es del año de siembra 2013; julio y agosto de 2017, del mismo."""
    assert s.hectareas(datos, s.por_mes(datos), s.MARZO) == {("papa", "21", 2013): 5, ("papa", "21", 2017): 13}


def test_el_calendario_no_mira_antes_de_2004_ni_la_campana_que_solo_esta_entera():
    siembra = s.calendario({("papa", "21"): {(2003, 9): 1000, (2004, 9): 30, (2005, 2): 10, (2015, 9): 500, (2016, 1): 500, (2016, 9): None, (2017, 9): 0}})
    assert siembra == {("papa", "21"): {9: 0.75, 2: 0.25}}


def test_una_semana_es_del_mes_de_su_jueves_y_cada_provincia_pesa_sus_hectareas(tmp_path):
    """Del lunes 28 de enero de 2013 el jueves es 31: enero. Del 29 de julio, el 1 de agosto. La provincia sin papa no cuenta, y el departamento donde ninguna tiene no sale."""
    _deja(tmp_path / "clima-umbral-dano.csv", *({"alimento": "papa", "lugar": p, "hectareas_2012": h} for p, h in (("2101", 30), ("2102", 10), ("2103", 0), ("0901", 0))))
    _deja(tmp_path / "x.csv", *({"serie": serie, "lugar": p, "fecha": f, "valor": v} for serie, p, f, v in (
        ("lluvia-papa", "2101", "2013-01-21", 2), ("lluvia-papa", "2101", "2013-01-28", 4), ("lluvia-papa", "2102", "2013-01-28", 7), ("lluvia-papa", "2103", "2013-01-28", 99), ("lluvia-papa", "0901", "2013-01-28", 99),
        ("lluvia-papa", "2101", "2013-07-29", 8), ("lluvia-tomate", "2101", "2013-01-28", 99), ("otra-papa", "2101", "2013-01-28", 99))))
    assert s.clima(tmp_path, "x.csv", "lluvia", 2) == {("papa", "21"): {(2013, 1): pytest.approx(2 * (3 * 30 + 7 * 10) / 40), (2013, 8): 16}}


def test_lo_usual_es_el_promedio_de_1991_a_2020():
    suyo = {(ano, mes): float(valor) for mes in range(1, 13) for ano, valor in ((1990, 100), (1991, 2 * mes), (2020, 4 * mes), (2021, 100))}
    assert s.usual(suyo) == {mes: 3 * mes for mes in range(1, 13)}


def test_antes_son_los_siete_meses_de_enero_a_julio_y_al_sembrar_el_mes_y_el_anterior():
    assert sorted(s.ventana(s.AGOSTO, 2012, {}, True)) == [((2012, m), 1 / 7) for m in range(1, 8)]
    assert min(s.ventana(s.MARZO, 2012, {}, True))[0] == (2011, 8)
    assert sorted(s.ventana(s.AGOSTO, 2012, {9: 0.75, 1: 0.25}, False)) == [((2012, 8), 0.375), ((2012, 9), 0.375), ((2012, 12), 0.125), ((2013, 1), 0.125)]


def test_el_calor_se_aparta_en_grados_y_la_lluvia_en_veces_lo_usual():
    v, normal = [((2012, 1), 0.5), ((2012, 2), 0.5)], {1: 40.0, 2: 20.0}
    assert s.se_aparta({(2012, 1): 50, (2012, 2): 30}, normal, v, lluvia=False) == 10
    assert s.se_aparta({(2012, 1): 30, (2012, 2): 12}, normal, v, lluvia=True) == pytest.approx(log(0.7))
    assert s.se_aparta({(2012, 1): 30}, normal, v, lluvia=False) is None


def test_donde_casi_no_llueve_la_lluvia_no_dice_nada_y_el_calor_si():
    """La raya es 30 mm usuales al mes: con 30 justos, todavía cuenta."""
    v = [((2012, 1), 1.0)]
    assert s.se_aparta({(2012, 1): 10}, {1: 29.9}, v, lluvia=True) is None
    assert s.se_aparta({(2012, 1): 30}, {1: 30.0}, v, lluvia=True) == 0
    assert s.se_aparta({(2012, 1): 10}, {1: 9.0}, v, lluvia=False) == 1


def test_el_precio_es_la_mediana_de_febrero_a_julio_en_soles_de_2010(tmp_path):
    """14,12 soles, mal escrito, no mueve la campaña. Con dos meses no hay precio."""
    def chacra(alimento, *meses):
        return [{"alimento": alimento, "lugar": "14", "fecha": f"2014-{m:02d}-01", "soles_kilo": v} for m, v in meses]
    _deja(tmp_path / "ipc-anual.csv", {"ano": 2014, "ipc": 125}, {"ano": 2020, "ipc": 200})
    _deja(tmp_path / "precio-chacra-2001-2015.csv.gz", *chacra("tomate", (1, 90), (2, 1.0), (3, 1.5), (7, 14.12), (8, 90), (9, 90), (4, 0)), *chacra("papa", (2, 1), (3, 1)), *chacra("arroz", (2, 1), (3, 1), (4, 1)))
    _deja(tmp_path / "precio-chacra.csv.gz", *({"serie": serie, "lugar": "14", "fecha": f"2020-0{m}-01", "valor": v} for serie, m, v in (
        ("precio-chacra-cierre.cebolla", 2, 1.0), ("precio-chacra-cierre.cebolla", 3, 2.0), ("precio-chacra-cierre.cebolla", 4, 4.0), ("precio-chacra-avance.cebolla", 5, 90), ("precio-chacra-avance.cebolla", 6, 90))))
    assert s.precio(tmp_path) == {("tomate", "14", 2014): 1.2, ("cebolla", "14", 2020): 1.0}
