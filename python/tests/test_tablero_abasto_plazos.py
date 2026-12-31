"""De las normas a los días que cubre cada emergencia (enso/tablero/ext_abasto_plazos.py).

La lista y la serie salen de los mismos plazos: cada caso comprueba las dos con fechas contadas a mano. Las redacciones son las de las normas archivadas, con
otros lugares y plazos; las de ampliar, de ``test_tablero_crisis``.
"""

from __future__ import annotations

from datetime import date

import pytest
from enso.tablero import ext_abasto, ext_minem
from enso.tablero import ext_abasto_plazos as plazos
from enso.tablero.ext_base import desde_iso
from tests.test_tablero_crisis import _ctx, _norma

DECLARA, TERMINA = "Declarar en emergencia el suministro de GLP", "Disponer la terminación de la declaratoria de emergencia del suministro de GLP"
AMPLIA = "Ampliar la declaratoria de emergencia del suministro de GLP"
DOS = "combustibles líquidos y GLP"


def ve(normas, dia: int, producto: str = "glp"):
    """(las abiertas a mediodía de ese día de diciembre como (desde, hasta, lugares), la serie de cada día hasta la víspera)."""
    lista = {p["id"]: p for p in ext_abasto.por_producto([_norma(*n) for n in reversed(normas)], desde_iso(f"2026-12-{dia:02}T17:00:00Z"))}
    def corto(x):
        return x and int(x[-2:]) if not x or x.startswith("2026-12") else x
    return [(corto(a["desde"]), corto(a["hasta"]), a["lugares"]) for a in lista[producto]["abiertas"]], lista[producto]["dias"]["valores"]


@pytest.mark.parametrize("que, normas, dia, abiertas, serie", [
    ("sin plazo", [(2, f"{DECLARA} en Piura")], 5, [(2, None, ["20"])], [1, 1, 1]),
    ("un plazo cuenta desde que rige", [(2, f"{DECLARA} en Piura por cinco (5) días a partir del 5 de diciembre de 2026")], 9, [(5, 9, ["20"])], [0, 0, 0, 1, 1, 1, 1]),
    ("y se acaba", [(2, f"{DECLARA} en Piura por cinco (5) días a partir del 5 de diciembre de 2026")], 11, [], [0, 0, 0, 1, 1, 1, 1, 1, 0]),
    ("ampliada guarda su primer día", [(2, f"{DECLARA} en Piura por quince (15) días"), (14, f"{AMPLIA} en Piura por diez (10) días")], 18, [(2, 26, ["20"])], [1] * 16),
    ("ampliada sin decir dónde", [(2, f"{DECLARA} en Piura por cinco (5) días"), (6, f"{AMPLIA} por diez (10) días")], 10, [(2, 16, ["20"])], [1] * 8),
    ("ampliada hasta una fecha", [(2, f"{DECLARA} en Piura por cinco (5) días"), (6, f"{AMPLIA} en Piura hasta el 20 de diciembre de 2026")], 10, [(2, 20, ["20"])], [1] * 8),
    ("ampliada en uno de sus lugares", [(2, f"{DECLARA} en Piura y Tumbes por cinco (5) días"), (6, f"{AMPLIA} en Piura por diez (10) días")], 10, [(2, 16, ["20"])], [2] * 5 + [1] * 3),
    ("ampliada sin que se viera empezar", [(5, "Aprobar un programa"), (10, f"{AMPLIA} en Piura por diez (10) días")], 12, [(None, 19, ["20"])], [None] * 5 + [1, 1]),
    ("termina otro día", [(2, f"{DECLARA} en Piura"), (4, f"{TERMINA} en Piura a partir del 7 de diciembre de 2026")], 6, [(2, 6, ["20"])], [1, 1, 1, 1]),
    ("y ese día ya no está", [(2, f"{DECLARA} en Piura"), (4, f"{TERMINA} en Piura a partir del 7 de diciembre de 2026")], 9, [], [1, 1, 1, 1, 1, 0, 0]),
    ("termina en uno de sus lugares", [(2, f"{DECLARA} en Piura y Tumbes"), (5, f"{TERMINA} en Tumbes")], 7, [(2, None, ["20"])], [2, 2, 2, 1, 1]),
    ("termina la que la búsqueda no trae", [(2, "Aprobar un programa"), (5, f"{TERMINA} en Piura")], 7, [], [None, None, None, 0, 0]),
    ("termina la de otro lugar", [(2, f"{DECLARA} en Ica"), (5, f"{TERMINA} en Piura")], 7, [(2, None, ["11"])], [None, None, None, 1, 1]),
    ("termina una que ya había vencido", [(2, f"{DECLARA} en Piura por dos (2) días"), (7, f"{TERMINA} en Piura")], 9, [], [1, 1, None, None, None, 0, 0]),
    ("termina dos veces", [(2, f"{DECLARA} en Piura"), (4, f"{TERMINA} en Piura"), (7, f"{TERMINA} en Piura")], 9, [], [1, 1, 0, None, None, 0, 0]),
    ("termina una de dos y no dice cuál", [(2, f"{DECLARA} en Piura"), (3, f"{DECLARA} en Ica"), (5, TERMINA)], 7, [(3, None, ["11"]), (2, None, ["20"])], [1, 2, 2, None, None]),
    ("sin lugar, termina la única", [(2, f"{DECLARA} en Piura"), (5, TERMINA)], 7, [], [1, 1, 1, 0, 0]),
    ("declarada otra vez", [(2, f"{DECLARA} en Piura por diez (10) días"), (5, f"{DECLARA} en Piura por diez (10) días")], 7, [(5, 14, ["20"])], [1] * 5),
    ("dos en el mismo lugar no suman dos", [(2, f"{DECLARA} en Piura"), (3, f"{DECLARA} en Piura y Tumbes")], 5, [(3, None, ["20", "24"]), (2, None, ["20"])], [1, 2, 2]),
    ("anunciada", [(2, f"{DECLARA} en Piura a partir del 7 de diciembre de 2026")], 4, [(7, None, ["20"])], [0, 0]),
    ("anunciada y dejada sin efecto antes", [(2, f"{DECLARA} en Piura a partir del 7 de diciembre de 2026"), (4, f"{TERMINA} en Piura")], 9, [], [0] * 7),
    ("cambiada sin que se entienda", [(2, f"{DECLARA} en Piura"), (4, "Suspender la declaratoria de emergencia del suministro de GLP en Piura")], 6, [(2, None, ["20"])], [1, 1, None, None]),
    ("sin un lugar que se reconozca", [(2, f"{DECLARA} de la Concesión Norte")], 4, [(2, None, None)], [None, None]),
    ("de un producto que no se reconoce", [(2, f"{DECLARA} en Piura"), (4, "Declarar en emergencia el suministro de hidrógeno en Ica por dos (2) días")], 8,
     [(2, None, ["20"])], [1, 1, None, None, 1, 1]),
], ids=lambda x: x if isinstance(x, str) else "")
def test_la_lista_y_la_serie_dicen_lo_mismo(que, normas, dia, abiertas, serie):
    assert ve(normas, dia) == (abiertas, serie)


@pytest.mark.parametrize("terminado, sigue", [("GLP", "combustibles"), ("combustibles líquidos", "glp")])
def test_terminar_un_producto_no_termina_el_otro(terminado, sigue):
    normas = [(2, f"Declarar en emergencia el suministro de {DOS} en Piura"), (5, f"{TERMINA.replace('GLP', terminado)} en Piura")]
    otro = {"glp": "combustibles", "combustibles": "glp"}[sigue]
    assert ve(normas, 7, sigue) == ([(2, None, ["20"])], [1] * 5)
    assert ve(normas, 7, otro) == ([], [1, 1, 1, 0, 0])


def test_lo_que_la_norma_nombra_al_explicarse_no_es_lo_que_declara():
    n = _norma(2, "Declarar en emergencia el suministro de Gas Natural en Ica hasta que puedan pasar los camiones cisterna que transportan GLP")
    assert plazos.productos_de(n) == ("gas-natural",)


def _preventiva():
    """La R. M. 490-2026, en sus palabras: todo el país, combustibles y GLP."""
    return {**_norma(13, "Declarar en situación de emergencia las actividades de hidrocarburos vinculadas al abastecimiento de combustibles a nivel nacional"),
            "hora": desde_iso("2026-11-13T05:00:00Z"), "enlace": "https://www.gob.pe/institucion/minem/normas-legales/8840724-490-2026-minem-dm"}


def test_la_de_un_lugar_no_cambia_la_preventiva_de_todo_el_pais():
    normas = [_norma(10, f"{TERMINA} en Piura"), _norma(4, f"{DECLARA} en Piura"), _preventiva()]
    glp = ext_abasto.por_producto(normas, desde_iso("2026-12-12T17:00:00Z"))[1]
    assert [(n["lugares"], n["hasta"], n["preventiva"]) for n in glp["abiertas"]] == [(["PE"], "2027-07-18", True)]
    assert glp["dias"]["valores"][-9:] == [0] + [1] * 6 + [0, 0]


def test_terminar_una_que_no_se_vio_no_le_quita_ese_lugar_a_la_preventiva():
    glp = ext_abasto.por_producto([_norma(10, f"{TERMINA} en Piura"), _preventiva()], desde_iso("2026-12-12T17:00:00Z"))[1]
    assert [n["lugares"] for n in glp["abiertas"]] == [["PE"]]
    assert glp["dias"]["valores"] == [None] * 27 + [0, 0]  # del 13 de noviembre al 9 de diciembre, no se sabe


def test_la_que_termina_en_todo_el_pais_tambien_cierra_la_preventiva():
    normas = [_norma(10, f"{TERMINA} a nivel nacional"), _preventiva()]
    por = {p["id"]: p["abiertas"] for p in ext_abasto.por_producto(normas, desde_iso("2026-12-12T17:00:00Z"))}
    assert por["glp"] == [] and len(por["combustibles"]) == 1


def test_en_setiembre_se_ven_la_de_todo_el_pais_y_la_terminada_un_dia_antes():
    ctx = _ctx()
    ext_minem.emergencias(ctx)
    normas = [n for n in ext_minem.recordadas(ctx)[1] if n["hora"] <= desde_iso("2026-09-05T00:00:00Z")]
    p = {x["id"]: x["dias"] for x in ext_abasto.por_producto(normas, desde_iso("2026-09-05T17:00:00Z"))}
    assert p["gas-natural"]["desde"] == "2026-08-18"  # antes de la primera norma no se sabe
    # 18 al 26 de agosto: tres; la 140 sale el 28 «con eficacia a partir del 27»; del 31 al 2 de setiembre, los 25
    assert p["gas-natural"]["valores"] == [3] * 9 + [0] * 4 + [25] * 3 + [0] * 2
    assert p["glp"]["valores"] == [0] * 3 + [5] * 15


def test_todo_producto_que_reconoce_el_lector_de_normas_tiene_su_lugar():
    assert {nombre for _, nombre in ext_minem._PRODUCTOS} == set(plazos._PRODUCTO)
    assert set(plazos._PRODUCTO.values()) == set(plazos.PRODUCTOS) == set(ext_abasto._NOMBRA)


@pytest.mark.parametrize("texto, dia", [
    ("a partir del 20 de diciembre de 2026", 20), ("a partir del 20 de Diciembre 2026", 20), ("a partir del día siguiente", 18),
    ("a partir del 31 de febrero de 2026", 18), ("a partir del 20 de diciembre de 2062", 18), ("a partir del 20 de brumario de 2026", 18)])
def test_desde_que_dia_rige(texto, dia):
    assert plazos.rige_desde(_norma(18, f"{DECLARA} en Piura {texto}")) == date(2026, 12, dia)


def test_una_anunciada_se_ve_y_dice_que_todavia_no_rige():
    normas = [_norma(18, f"{DECLARA} en Piura a partir del 22 de diciembre de 2026")]
    assert [ext_abasto.por_producto(normas, desde_iso(f"2026-12-{d}T12:00:00Z"))[1]["abiertas"][0]["rige"] for d in (21, 22)] == [False, True]
