"""Los soles de otro año, en soles de hoy. Los números del BCRP son los de su respuesta del 31 de diciembre de 2026."""
from __future__ import annotations

from datetime import date

import pytest

from enso.cadenas import inflacion as i
from enso.cadenas.refresco import Clave, Dato, FuenteCambio, escribe


def doc(*periodos, nombre=i.NOMBRE):
    return {"config": {"series": [{"name": nombre, "dec": "2"}]}, "periods": [{"name": m, "values": [str(v)]} for m, v in periodos]}


BCRP = doc(("Oct.2026", 121.548649), ("Nov.2026", 122.863044))


def test_cada_mes_con_el_dia_en_que_se_supo():
    """El de diciembre se sabe el 1 de enero del año que sigue."""
    sale = i.filas(doc(("Nov.2018", 90.3), ("Dic.2018", 90.4218937443323), ("Ene.2019", 90.48)))
    assert list(sale.items())[1:] == [(Clave("ipc.lima", "15", "2018-12-01"), Dato(90.4219, "2019-01-01")), (Clave("ipc.lima", "15", "2019-01-01"), Dato(90.48, "2019-02-01"))]


def test_un_sol_de_antes_vale_mas_soles_de_hoy_y_mientras_no_sale_el_mes_vale_el_ultimo(tmp_path):
    escribe(tmp_path / i.ARCHIVO, i.filas(doc(("Nov.2026", 100), ("Dic.2026", 104))))
    ipc = i.carga(tmp_path)
    assert ipc.lleva(2.0, date(2026, 11, 30), date(2026, 12, 1)) == pytest.approx(2.08)
    assert ipc.lleva(2.0, date(2026, 12, 31), date(2026, 11, 1)) == pytest.approx(2 / 1.04)
    assert ipc.de(date(2027, 4, 30)) == 104


def test_los_meses_de_mas_atras_van_en_su_propio_archivo(tmp_path):
    escribe(tmp_path / "bcrp-ipc-desde-2012-1.csv.gz", i.filas(doc(("Ene.2012", 74), ("Feb.2012", 75))))
    escribe(tmp_path / i.ARCHIVO, i.filas(BCRP))
    assert i.carga(tmp_path, "2012-1").de(date(2012, 1, 31)) == 74 and i.carga(tmp_path).de(date(2026, 10, 1)) == 121.5486


@pytest.mark.parametrize("dia", [date(2027, 5, 1), date(2026, 10, 31)])
def test_un_indice_que_dejo_de_salir_no_se_estira(dia):
    ipc = i.Ipc({i._meses(date(2026, 11, 1)): 100.0, i._meses(date(2026, 12, 1)): 104.0})
    with pytest.raises(FuenteCambio, match=f"para {dia}: el del BCRP va de 2026-11 a 2026-12"):
        ipc.de(dia)


@pytest.mark.parametrize(("mal", "dice"), [
    (doc(("Nov.2026", 122.8), nombre="Índice de precios Lima Metropolitana (índice Dic.2021 = 100) - IPC Alimentos y Bebidas"), "Alimentos y Bebidas.* y se pidió"),
    (doc(("Set.2026", 120.8)), "un mes que no se entiende: «Set.2026»"), (doc(("Sep.26a", 120.8)), "no se entiende"),
    (doc(("Oct.2026", 121.5), ("Dic.2026", 122.8)), "le falta un mes: pasa de 2026-10 a 2026-12"),
    (doc(("Oct.2026", 121.5), ("Nov.2026", 100.2)), "parece otra base"), (doc(("Oct.2026", 100), ("Nov.2026", 105.1)), "parece otra base")])
def test_lo_que_cambia_la_fuente_se_nombra(mal, dice):
    with pytest.raises(FuenteCambio, match=dice):
        i.filas(mal)


def test_un_mes_caro_no_es_otra_base():
    assert len(i.filas(doc(("Oct.2026", 100), ("Nov.2026", 104.9)))) == 2 and len(i.filas(BCRP)) == 2
