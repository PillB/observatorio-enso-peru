"""Cuándo el precio oficial de una ciudad se repite tanto que «no cambió» no dice nada."""
import sys
from datetime import date
from pathlib import Path

import pytest

np = pytest.importorskip("numpy")
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from enso.cadenas import efectos_ciudad, precio_quieto as q  # noqa: E402


def _ciudad(cada: int, semanas: int = 41, alimentos: int = 5) -> np.ndarray:
    """(semana, alimento): un precio que cambia una vez cada tantas semanas."""
    return np.repeat((np.arange(semanas) // cada)[:, None] * 0.1, alimentos, axis=1)


def test_cuenta_las_semanas_que_traen_el_precio_de_la_anterior():
    # 40 parejas por alimento: cambia siempre; cambia cada cuatro (30 de 40 iguales); nunca cambia.
    assert q.repite(np.stack([_ciudad(1), _ciudad(4), _ciudad(100)], axis=1)).tolist() == [0.0, 0.75, 1.0]


def test_cada_ciudad_y_cada_alimento_cuentan_por_separado():
    # Dos alimentos quietos y tres que cambian: dos quintos de las parejas, no «alguno cambió».
    x = np.concatenate([_ciudad(100, alimentos=2), _ciudad(1, alimentos=3)], axis=1)
    assert q.repite(np.stack([x, _ciudad(1)], axis=1)) == pytest.approx([0.4, 0.0])


def test_un_hueco_no_es_una_repeticion_ni_la_esconde():
    x = _ciudad(1, semanas=61)
    x[::3] = np.nan  # quedan parejas sueltas, todas con cambio
    assert q.repite(x[:, None]).tolist() == [0.0]
    quieta = _ciudad(100, semanas=61)
    quieta[::3] = np.nan
    assert q.repite(quieta[:, None]).tolist() == [1.0]


def test_el_mismo_promedio_no_sale_igual_hasta_el_ultimo_decimal_y_un_centimo_si_es_un_cambio():
    semanas = np.arange(41)[:, None]
    casi, centimo = np.repeat(semanas % 2 * 1e-15, 5, axis=1), np.repeat(np.log(4 + semanas % 2 * 0.01), 5, axis=1)
    assert q.repite(np.stack([casi, centimo], axis=1)).tolist() == [1.0, 0.0]


def test_con_pocas_parejas_no_se_sabe_y_tampoco_sirve():
    justo, falta = _ciudad(1, semanas=21), _ciudad(1, semanas=21)  # 20 parejas por alimento: 100 en total
    falta[0, 0] = np.nan
    x = np.stack([justo, falta], axis=1)
    assert np.isnan(q.repite(x)).tolist() == [False, True]
    assert q.quietas(x).tolist() == [False, True]


def test_desde_seis_de_cada_diez_semanas_iguales_no_sirve():
    def con(iguales: int) -> np.ndarray:
        return np.repeat(np.concatenate([np.zeros(iguales + 1), np.arange(1, 101 - iguales)])[:, None], 2, axis=1)

    assert q.repite(np.stack([con(59), con(60)], axis=1)) == pytest.approx([0.59, 0.60])
    assert q.quietas(np.stack([con(59), con(60)], axis=1)).tolist() == [False, True]


def test_dice_cada_ciudad_con_su_nombre_y_las_ultimas_52_semanas(monkeypatch, capsys):
    pedido = {}

    def precios(datos, primera, semanas):
        pedido.update(primera=primera, semanas=semanas)
        x = np.full((semanas, len(efectos_ciudad.CIUDADES), 12), np.nan)
        x[:, 0], x[:, 1] = np.arange(semanas)[:, None], 1.0
        return x

    monkeypatch.setattr(efectos_ciudad, "precios", precios)
    assert q.main(["carpeta"]) == 0
    lineas = {x[:20].strip(): x[20:].split() for x in capsys.readouterr().out.splitlines()}
    assert lineas["Chachapoyas"] == ["0", "%"]
    assert lineas["Huaraz"] == ["100", "%", "repite", "demasiado"]
    assert lineas["Cusco"] == ["nan", "%", "repite", "demasiado"]
    from enso.cadenas.pronostico_panel import semana_de
    assert pedido == {"primera": semana_de(date.today()) - 52, "semanas": 52}, "la semana de hoy, a medias, no entra"


def test_sin_carpeta_dice_como_se_usa(capsys):
    assert q.main([]) == 2
    assert "DATOS" in capsys.readouterr().out
