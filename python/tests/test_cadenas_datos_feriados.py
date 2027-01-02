"""Los feriados, contra lo que se sabe por otro lado: las fechas de la Semana Santa y cuántos feriados tuvo cada año."""
from __future__ import annotations

from collections import Counter
from datetime import date

import pytest

from enso.cadenas.datos_feriados import ARCHIVO, FERIADO, PUBLICO, TODOS, feriados

TODO = feriados(date(2019, 1, 1), date(2027, 12, 31))


def test_los_viernes_santos_son_los_del_calendario():
    assert [str(x.fecha) for x in TODO if x.nombre == "Viernes Santo"] == [
        "2019-04-19", "2020-04-10", "2021-04-02", "2022-04-15", "2023-04-07", "2024-03-29", "2025-04-18", "2026-04-03", "2027-03-26"]


def test_cada_feriado_nuevo_empieza_el_anio_que_dice_su_ley():
    """12 al año hasta 2021; se sumaron Junín y Ayacucho en 2022, la Fuerza Aérea en 2023 y Arica en 2024: los 16 que contó El Peruano."""
    por_anio = Counter(x.fecha.year for x in TODO if x.tipo == FERIADO)
    assert por_anio == {2019: 12, 2020: 12, 2021: 12, 2022: 14, 2023: 15, 2024: 16, 2025: 16, 2026: 16, 2027: 16}


@pytest.mark.parametrize("dia, tipo", [
    ("2020-10-09", None),                # el Decreto Supremo 161-2020-PCM lo quitó
    ("2024-11-14", TODOS),               # la cumbre del APEC, en Lima y el Callao
    ("2026-10-09", None), ("2026-12-24", None), ("2026-12-31", None),  # muchos los dan por hechos, y no hubo decreto
])
def test_los_dias_no_laborables_que_se_prestan_a_error(dia, tipo):
    assert [x.tipo for x in TODO if str(x.fecha) == dia] == ([tipo] if tipo else [])


def test_ningun_dia_sale_dos_veces():
    assert len({x.fecha for x in TODO}) == len(TODO)


def test_cada_uno_dice_para_quien_es_donde_y_con_que_norma():
    assert {x.tipo for x in TODO} == {FERIADO, PUBLICO, TODOS}
    assert all(all(x) and x.fuente.startswith("https://") for x in TODO)
    assert {lugar for x in TODO for lugar in x.lugares} == {"PE", "1501", "0701", "06", "13", "14", "20"}


def test_pide_un_tramo_y_los_dos_extremos_entran():
    assert [x.nombre for x in feriados(date(2026, 12, 25), date(2027, 1, 1))] == ["Navidad", "Año Nuevo"]


@pytest.mark.parametrize("desde, hasta", [(date(2018, 12, 31), date(2019, 2, 1)), (date(2027, 12, 1), date(2028, 1, 1))])
def test_un_anio_que_falta_se_dice_en_vez_de_contarlo_como_dias_normales(desde, hasta):
    with pytest.raises(ValueError, match=f"{ARCHIVO.name} trae los feriados de 2019 a 2027"):
        feriados(desde, hasta)
