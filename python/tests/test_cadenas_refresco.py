"""Lo que la fuente cambia sin avisar: se anota si es una corrección, y detiene la lectura si lo que cambió es la fuente."""
from __future__ import annotations

import gzip
from datetime import date

import pytest

from enso.cadenas import refresco as r

DESDE, HOY = date(2026, 12, 1), date(2027, 1, 4)


def k(dia, serie="ingreso.papa", lugar="lima-mayor"):
    return r.Clave(serie, lugar, f"2026-{dia}")


@pytest.fixture
def historia():
    """Cien días en diciembre no caben: cien lugares. Cada uno con 10, sabido dos días después; y un día de noviembre que no se vuelve a pedir."""
    return {k("12-10", lugar=f"{n:04}"): r.Dato(10.0, "2026-12-12") for n in range(100)} | {k("11-30"): r.Dato(7.0, "2026-12-02")}


def lo_mismo(historia, **cambia):
    """Lo que la fuente respondería hoy si nada hubiera cambiado. ``cambia``: lugar → valor; None, si ya no viene."""
    dice = {c: d.valor for c, d in historia.items() if c.fecha >= DESDE.isoformat()}
    for lugar, v in cambia.items():
        dice[k("12-10", lugar=lugar[1:])] = v
    return {c: v for c, v in dice.items() if v is not None}


def test_lo_nuevo_lleva_el_dia_en_que_se_leyo_y_lo_que_ya_se_sabia_conserva_el_suyo(historia):
    sale = r.junta(historia, lo_mismo(historia) | {k("12-31"): 3.0}, DESDE, HOY)
    assert sale.filas == historia | {k("12-31"): r.Dato(3.0, "2027-01-04")}
    assert (sale.nuevas, sale.cambios) == (1, [])


def test_una_correccion_vale_y_queda_anotada_con_lo_que_decia_antes(historia):
    sale = r.junta(historia, lo_mismo(historia, _0003=12.5, _0004=None), DESDE, HOY)
    assert sale.filas[k("12-10", lugar="0003")] == r.Dato(12.5, "2026-12-12") and k("12-10", lugar="0004") not in sale.filas
    assert sale.cambios == [r.Cambio(k("12-10", lugar="0003"), 10.0, 12.5), r.Cambio(k("12-10", lugar="0004"), 10.0, None)] and sale.nuevas == 0
    assert sale.filas[k("11-30")] == r.Dato(7.0, "2026-12-02"), "lo que no se volvió a pedir no se toca"


@pytest.mark.parametrize(("ahora", "cambios"), [(10.04, 0), (10.06, 1), (9.96, 0), (9.94, 1), (0.0, 1)])
def test_el_redondeo_no_es_una_correccion(historia, ahora, cambios):
    assert len(r.junta(historia, lo_mismo(historia, _0003=ahora), DESDE, HOY).cambios) == cambios


def test_una_fuente_que_rehace_semanas_enteras_se_declara(historia):
    """La NASA rehízo la lluvia de julio y agosto de 2026 de una vez. Quitar filas sigue sin valer."""
    rehecha = lo_mismo(historia, **{f"p{n:04}": 11.0 for n in range(100)})
    with pytest.raises(r.FuenteCambio, match="corrigió 100 de 100"):
        r.junta(historia, rehecha, DESDE, HOY)
    assert len(r.junta(historia, rehecha, DESDE, HOY, reescritas=1.0).cambios) == 100
    with pytest.raises(r.FuenteCambio, match="retiró 6 de 100"):
        r.junta(historia, lo_mismo(historia, **{f"p{n:04}": None for n in range(6)}), DESDE, HOY, reescritas=1.0)


@pytest.mark.parametrize(("cuantas", "valor", "para"), [(5, None, None), (6, None, "retiró 6 de 100"), (20, 11.0, None), (21, 11.0, "corrigió 21 de 100")])
def test_media_historia_reescrita_no_entra(historia, cuantas, valor, para):
    dice = lo_mismo(historia, **{f"_{n:04}": valor for n in range(cuantas)})
    if para is None:
        assert len(r.junta(historia, dice, DESDE, HOY).cambios) == cuantas
    else:
        with pytest.raises(r.FuenteCambio, match=para):
            r.junta(historia, dice, DESDE, HOY)


@pytest.mark.parametrize("veces", [1000, 1.26, 0.79, 0.001])
def test_otra_unidad_detiene_la_lectura_y_dice_la_serie_y_cuanto(historia, veces):
    """El tomate también viene, bien: la falla nombra la que cambió."""
    tomate = k("12-10", "ingreso.tomate")
    with pytest.raises(r.FuenteCambio, match=f"«ingreso.papa» vino multiplicada por {veces:g} "):
        r.junta(historia | {tomate: r.Dato(5.0, "2026-12-12")}, {c: v * veces for c, v in lo_mismo(historia).items()} | {tomate: 5.0}, DESDE, HOY)


def test_un_mercado_cerrado_un_dia_no_es_otra_unidad(historia):
    """Un cero que se corrige, o un valor que pasa a cero, no dice nada de la escala. Del ajo hay un solo día, y queda en cero."""
    cero, ajo = k("12-11"), k("12-10", "ingreso.ajo")
    sale = r.junta(historia | {cero: r.Dato(0.0, "2026-12-13"), ajo: r.Dato(5.0, "2026-12-12")}, lo_mismo(historia, _0001=0.0) | {cero: 900.0, ajo: 0.0}, DESDE, HOY)
    assert len(sale.cambios) == 3


def test_el_primer_dia_que_se_pide_ya_es_de_lo_que_se_vuelve_a_leer(historia):
    primero = k("12-01")
    historia[primero] = r.Dato(8.0, "2026-12-03")
    assert r.junta(historia, lo_mismo(historia) | {primero: 9.0}, DESDE, HOY).filas[primero] == r.Dato(9.0, "2026-12-03")
    assert primero not in r.junta(historia, {c: v for c, v in lo_mismo(historia).items() if c != primero}, DESDE, HOY).filas


def test_una_serie_que_deja_de_venir_se_nombra_y_un_lugar_que_deja_de_mandar_no_detiene_nada(historia):
    """Con siete series menos, nombra cinco y cuenta las otras."""
    historia |= {k("12-10", f"origen.{c}"): r.Dato(1.0, "2026-12-12") for c in "abcdefg"}
    with pytest.raises(r.FuenteCambio, match="dejó de dar origen.a, origen.b, origen.c, origen.d, origen.e y 2 series más"):
        r.junta(historia, {c: v for c, v in lo_mismo(historia).items() if c.serie == "ingreso.papa"}, DESDE, HOY)
    assert r.junta(historia, lo_mismo(historia, _0050=None), DESDE, HOY).cambios


def test_pedir_mal_las_fechas_es_un_error_nuestro(historia):
    with pytest.raises(ValueError, match="se pidió desde el 2026-12-01 y vino") as e:
        r.junta(historia, lo_mismo(historia) | {k("11-30"): 7.0}, DESDE, HOY)
    assert not isinstance(e.value, r.FuenteCambio)


def test_de_ida_y_vuelta_y_lo_mismo_da_el_mismo_archivo(tmp_path, historia):
    una, otra = tmp_path / "una.csv.gz", tmp_path / "otra.csv.gz"
    r.escribe(una, historia)
    r.escribe(otra, dict(reversed(historia.items())))
    assert r.lee(una) == historia and una.read_bytes() == otra.read_bytes()
    assert una.read_bytes()[4:8] == bytes(4), "sin la hora en que se hizo"
    assert sorted(x.name for x in tmp_path.iterdir()) == ["otra.csv.gz", "una.csv.gz"], "no queda nada a medias"


def test_otras_columnas_se_dicen(tmp_path):
    with gzip.open(tmp_path / "a.csv.gz", "wt", encoding="utf-8") as f:
        f.write("serie,lugar,dia,valor,publicado\n")
    with pytest.raises(r.FuenteCambio, match="a.csv.gz trae las columnas .*'dia'"):
        r.lee(tmp_path / "a.csv.gz")
