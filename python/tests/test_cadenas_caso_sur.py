"""Las reglas del caso de la Panamericana Sur, con toneladas inventadas."""

from __future__ import annotations

from datetime import date, timedelta

import pytest

from tools import cadenas_caso_sur as caso


def _historia(antes: float, corte: float, despues: float) -> dict[date, float]:
    """Seis años iguales, 100 t cada día: del corte al 10 de enero son 19 días, desde el 31 de diciembre 11, y desde el 2 de diciembre 40."""
    dias = {date(2019, 11, 25) + timedelta(days=k): 100.0 for k in range(365 * 7)}
    for k in range((caso.HASTA - caso.ANTES).days + 1):
        d = caso.ANTES + timedelta(days=k)
        dias[d] = antes if d < caso.DESDE else corte if d <= caso.VISTO else despues
    return dias


@pytest.mark.parametrize("antes,corte,despues,que,lima", [
    (100, 20, 160, "llegó tarde", "no faltó"),                          # 160 + 1 760 = 1 920: alcanza a los otros años
    (100, 20, 100, "dejó de llegar", "faltó"),                          # lo de siempre desde el 31: lo que faltó no volvió
    (100, 20, 90, "siguió sin llegar", "faltó"),                        # menos que todos los años
    (150, 20, 100, "dejó de llegar", "no faltó: había entrado antes"),  # 3 150 + 1 260 pasa de 4 000
])
def test_cada_historia_tiene_su_lectura(antes, corte, despues, que, lima):
    sale = caso.lectura(_historia(antes, corte, despues))
    assert (sale.que, sale.en_lima) == (que, lima)


def test_los_cortes_son_el_menor_de_los_otros_anios():
    otros = [(1900.0 + 10 * k, 1100.0 + 10 * k, 4000.0 + 10 * k) for k in range(6)]
    assert caso.lee_reglas((1900, 1099, 4000), otros) == ("llegó tarde", "no faltó")
    assert caso.lee_reglas((1899, 1100, 3999), otros) == ("dejó de llegar", "faltó")
    assert caso.lee_reglas((1899, 1099, 4000), otros) == ("siguió sin llegar", "no faltó: había entrado antes")


def test_la_tabla_lleva_la_cuenta_dia_por_dia():
    filas = caso.tabla(_historia(100, 20, 160))
    assert filas[0] == (date(2026, 12, 31), 900, 900, 100) and filas[-1] == (caso.HASTA, 1900, 1900, 1100) and len(filas) == 11


def test_sin_los_dias_hasta_el_10_de_enero_no_hay_respuesta():
    historia = _historia(100, 20, 160)
    del historia[caso.HASTA]
    assert caso.lectura(historia) is None


def test_compara_miercoles_con_miercoles():
    assert [caso.miercoles(a) for a in (2019, 2020, 2025)] == [date(2019, 12, 25), date(2020, 12, 23), date(2025, 12, 24)]
    assert all(caso.miercoles(a).weekday() == caso.DESDE.weekday() == 2 for a in range(2015, 2030))
