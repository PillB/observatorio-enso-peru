"""De dónde sale lo que llega a Lima. Cifras inventadas, cuentas a mano."""
from __future__ import annotations

import csv
import gzip
from datetime import date, timedelta

import pytest

from enso.cadenas import origenes as o

LUNES = date(2026, 12, 21)
S = o.SEMANA


def _archivo(carpeta, filas):
    with gzip.open(carpeta / o.ARCHIVO, "wt", encoding="utf-8", newline="") as f:
        csv.writer(f).writerows([["serie", "lugar", "fecha", "valor", "publicado"], *filas])


def test_junta_por_semana_y_por_lugar_solo_lo_pedido(tmp_path):
    _archivo(tmp_path, [["origen.papa", "15", LUNES, 3, LUNES], ["origen.papa", "15", LUNES + timedelta(days=6), 4, LUNES], ["origen.papa", "15", LUNES + S, 9, LUNES],
                        ["origen.papa", "1502", LUNES, 2, LUNES], ["origen.papaya", "15", LUNES, 100, LUNES]])
    assert o.lee(tmp_path, ["papa"]) == {"papa": {"15": {LUNES: 7.0, LUNES + S: 9.0}, "1502": {LUNES: 2.0}}}
    with pytest.raises(ValueError, match="el origen de limon"):
        o.lee(tmp_path, ["papa", "limon"])


def test_lo_usual_cuenta_las_semanas_en_que_un_lugar_no_mando_nada():
    """Tres años, una semana válida de cada uno: mandó 9 y 3, y el otro año nada. Son 4 y no 6."""
    hace = [LUNES - timedelta(days=364 * n) for n in (1, 2, 3)]
    assert o.usual({hace[0]: 9.0, hace[1]: 3.0}, LUNES, set(hace)) == 4.0
    assert o.usual({hace[0]: 9.0}, LUNES, set(hace[:2])) is None, "con dos años no se dice"
    assert o.usual({}, LUNES, {hace[0] + k * S for k in (-2, -1, 0, 1, 2)}) is None, "cinco semanas de un mismo año son un año"


def _historia(**lugares):
    """Cada lugar con (lo de siempre, lo de la última semana), en cinco años y pico."""
    semanas = [LUNES - k * S for k in range(300)]
    de = {c: {s: (ahora if s == LUNES else siempre) for s in semanas} for c, (siempre, ahora) in ((k[1:], v) for k, v in lugares.items())}
    return de, {s: float(sum(v[s] for c, v in de.items() if len(c) == 2)) for s in semanas}


def test_se_ve_quien_dejo_de_mandar_y_lo_usual_de_los_lugares_suma_lo_usual_del_total():
    de, total = _historia(d15=(60, 5), d1502=(50, 1), d1501=(9, 4), d12=(40, 70), d1201=(39, 69), d1202=(1, 1))
    sale = o.arma("papa", de, total)
    assert sale["nodo"] == "abasto-papa" and len(sale["semanas"]) == 26 and sale["semanas"][-1] == "2026-12-27"
    ultimo = {x["nombre"]: (x["serie"][-1], x["usual"][-1]) for x in [*sale["departamentos"], *sale["provincias"]]}
    assert ultimo == {"Lima": (4, 9), "Junín": (70, 40), "Barranca": (1, 50), "Huancayo": (69, 39)}, "Lima provincia pisa a Lima departamento en este diccionario"
    assert [x["usual"][-1] for x in sale["departamentos"]] == [40, 60] and set(sale["sinLugar"]) == {0}
    assert "1202" not in {x["lugar"] for x in sale["provincias"]}, "puso 1 de cada 100: queda dentro de Junín"


def test_lo_que_viene_sin_departamento_se_dice_y_un_total_distinto_detiene():
    de, total = _historia(d15=(90, 90))
    assert o.arma("papa", de, {**total, LUNES: 100.0})["sinLugar"][-2:] == [0, 10]
    for otro in (101.0, 88.0):
        with pytest.raises(o.NoCuadra, match=f"papa, semana del 2026-12-21: los departamentos suman 90 t y el total dice {otro:.0f} t"):
            o.arma("papa", de, {**total, LUNES: otro})


def test_una_semana_sin_reporte_del_mercado_no_es_un_cero_de_cada_lugar():
    de, total = _historia(d15=(90, 0))
    sale = o.arma("papa", de, {**total, LUNES: None})
    assert sale["departamentos"][0]["serie"][-2:] == [90, None] and sale["sinLugar"][-1] is None


def test_la_misma_epoca_son_cinco_semanas_de_cinco_anios():
    cuales = o.vecinas(LUNES)
    assert len(set(cuales)) == 25 and all(s.weekday() == 0 for s in cuales)
    assert sorted(cuales)[-5:] == [date(2025, 12, 8), date(2025, 12, 15), date(2025, 12, 22), date(2025, 12, 29), date(2026, 1, 5)]


def test_el_que_ya_no_manda_nada_sigue_a_la_vista_y_el_que_nunca_mando_no():
    """Lleva medio año en cero: por lo que manda hoy no saldría, y es justo el que hay que ver."""
    de, _ = _historia(d15=(60, 60), d1502=(50, 50), d12=(40, 40), d1201=(40, 40), d20=(0, 0))
    hoy = [LUNES - k * S for k in range(26)]
    for lugar in ("15", "1502"):
        de[lugar].update(dict.fromkeys(hoy, 0))
    total = {s: float(sum(de[c][s] for c in ("15", "12"))) for s in de["12"]}
    sale = o.arma("papa", de, total)
    assert [(x["lugar"], x["serie"][-1], x["usual"][-1]) for x in sale["provincias"]] == [("1201", 40, 40), ("1502", 0, 50)]
    assert [x["lugar"] for x in sale["departamentos"]] == ["12", "15"]
