"""La historia del PECHP desde el 1 de noviembre (enso/tablero/ext_pechp_dias.py). Los números reales de diciembre se leyeron a mano de los
informes; los demás casos se arman con cifras chicas que se suman a ojo."""

from __future__ import annotations

from datetime import date
from pathlib import Path

import pytest

from enso.tablero import ext_pechp as p
from enso.tablero import ext_pechp_dias as dias
from enso.tablero.ext_base import Contexto, FuenteCaida, desde_iso

AQUI = Path(__file__).parent / "fixtures/tablero/externo-pechp"
MAXIMO, LLUVIA, CAUDAL = "caudal-maximo:PECHP-ARDILLA", "lluvia-dia:PECHP-SULLANA", "caudal:PECHP-SULLANA"
HOY = date(2026, 11, 10)


def historia(id_: str, por_dia: dict[int, float], hoy: date = HOY, sin_leer: tuple[int, ...] = (), perdidos: tuple[int, ...] = ()) -> dict:
    """Lo que lleva la fila si en noviembre el informe del día ``d`` dijo ``por_dia[d]`` y los demás la dejaron en blanco."""
    leidos = {f"2026-11-{d:02d}": ({id_: por_dia[d]} if d in por_dia else {}) for d in range(1, hoy.day + 1) if d not in (*sin_leer, *perdidos)}
    return dias.con_historia([{"id": id_}], dias.Historia(leidos, frozenset(f"2026-11-{d:02d}" for d in perdidos)), hoy)[0]


def test_el_caudal_de_las_siete_lleva_un_valor_por_dia_y_null_donde_no_se_sabe():
    assert historia(CAUDAL, {1: 5, 3: 7}, date(2026, 11, 4)) == {
        "id": CAUDAL, "serie": {"desde": "2026-11-01", "dias": 1, "valores": [5, None, 7, None], "incompletos": 0}}


def test_el_maximo_de_un_periodo_es_el_mayor_y_la_lluvia_se_suma():
    p_ = historia(MAXIMO, {d: 100 - d for d in range(1, 11)})["periodos"]
    assert p_["temporada"] == {"valor": 99, "desde": "2026-11-01", "hasta": "2026-11-10"}
    assert p_["semana"] == {"valor": 96, "desde": "2026-11-04", "hasta": "2026-11-10"}, "siete días, con el de hoy"
    ll = historia(LLUVIA, {d: 0.1 for d in range(1, 11)})["periodos"]
    assert (ll["temporada"]["valor"], ll["semana"]["valor"]) == (1.0, 0.7)


def test_el_mes_son_28_dias_y_no_empieza_antes_de_la_temporada():
    leidos = {d: {MAXIMO: 1} for d in dias._dias(date(2026, 11, 1), date(2026, 12, 29))}
    assert dias.con_historia([{"id": MAXIMO}], dias.Historia(leidos), date(2026, 12, 29))[0]["periodos"]["mes"]["desde"] == "2026-12-02"
    assert historia(MAXIMO, {d: 1 for d in range(1, 11)})["periodos"]["mes"]["desde"] == "2026-11-01"


def test_un_maximo_con_dias_en_blanco_es_un_minimo_y_empieza_cuando_empieza_a_medirse():
    empieza_tarde = historia(MAXIMO, {8: 3, 9: 4, 10: 2})["periodos"]["temporada"]
    assert empieza_tarde == {"valor": 4, "desde": "2026-11-08", "hasta": "2026-11-10"}
    assert historia(MAXIMO, {8: 3, 10: 2})["periodos"]["temporada"] == {"valor": 3, "desde": "2026-11-08", "hasta": "2026-11-10", "minimo": True}
    assert historia(MAXIMO, {8: 3, 9: 4})["periodos"]["temporada"]["minimo"] is True, "falta el de hoy"


def test_la_lluvia_siempre_es_un_minimo():
    """El informe deja igual el día seco y el pluviómetro sin leer: ni con todos los días anotados se sabe que no falte algo."""
    assert historia(LLUVIA, {d: 1 for d in range(1, 11)})["periodos"]["temporada"]["minimo"] is True
    assert historia(LLUVIA, {2: 5})["periodos"]["temporada"] == {"valor": 5, "desde": "2026-11-01", "hasta": "2026-11-10", "minimo": True}


def test_un_hueco_no_se_guarda_como_cifra():
    assert dias.valores([{"id": "a", "valor": None}, {"id": "b", "valor": 0}]) == {"b": 0}


def test_un_periodo_sin_ninguna_cifra_no_sale():
    assert set(historia(LLUVIA, {1: 5})["periodos"]) == {"temporada", "mes"}, "nada anotado en la semana no es cero"
    assert historia(LLUVIA, {}) == {"id": LLUVIA}


def test_un_periodo_al_que_le_falta_un_informe_por_leer_no_sale():
    todos = {d: 1 for d in range(1, 11)}
    assert set(historia(MAXIMO, todos, sin_leer=(2,))["periodos"]) == {"semana"}
    assert "periodos" not in historia(MAXIMO, todos, sin_leer=(7,))


def test_el_volumen_de_poechos_no_lleva_historia():
    assert historia("embalse-volumen:PECHP-POECHOS", {1: 5}) == {"id": "embalse-volumen:PECHP-POECHOS"}


def test_la_nota_de_ardilla_sale_solo_si_el_mayor_es_esa_cifra():
    def nota(valores):
        leidos = {d: {MAXIMO: valores.get(d, 1)} for d in dias._dias(date(2026, 11, 1), date(2026, 12, 29))}
        return dias.con_historia([{"id": MAXIMO}], dias.Historia(leidos), date(2026, 12, 29))[0]["periodos"]["semana"].get("nota")
    assert nota({"2026-12-28": 4200}) == "sin confirmar"
    assert nota({"2026-12-28": 4200, "2026-12-29": 4300}) is None
    assert nota({"2026-12-27": 4200}) is None


# -- lo que se pide y lo que se recuerda

def corre(estado: dict, lee_dia, ahora: str = "2026-11-30T15:00:00Z"):
    """Lo leído y los avisos de una corrida, con el informe del 30 de noviembre como el de hoy."""
    h, avisos = historia_de(estado, lee_dia, ahora)
    return h.leidos, avisos


def historia_de(estado: dict, lee_dia, ahora: str = "2026-11-30T15:00:00Z"):
    ctx = Contexto(desde_iso(ahora), lambda clave, url: b"", estado)
    return dias.recuerda(ctx, "pechp", date(2026, 11, 30), {CAUDAL: 9}, lee_dia)


def malos(*cuales: int):
    """Un servidor que no da los informes de esos días de noviembre."""
    def lee_dia(d):
        if d.day in cuales:
            raise FuenteCaida("cambió de formato")
        return {CAUDAL: d.day}
    return lee_dia


def test_los_viejos_se_piden_de_a_pocos_y_una_sola_vez():
    pedidos: list[date] = []

    def lee_dia(d):
        pedidos.append(d)
        return {CAUDAL: d.day}
    estado: dict = {}
    leidos, avisos = corre(estado, lee_dia)
    assert (len(pedidos), pedidos[0], len(leidos)) == (20, date(2026, 11, 29), 21), "del más nuevo al más viejo"
    assert avisos == [("tablero-edicion-pendiente", "faltan 9 informes del PECHP desde noviembre")]
    leidos, avisos = corre(estado, lee_dia)
    assert len(pedidos) == len(set(pedidos)) == 29 and avisos == [] and leidos["2026-11-30"] == {CAUDAL: 9}
    corre(estado, lee_dia)
    assert len(pedidos) == 29


def test_si_el_servidor_falla_se_deja_de_pedir_y_se_dice():
    pedidos: list[date] = []

    def cae(d):
        pedidos.append(d)
        raise FuenteCaida("no respondió")
    leidos, avisos = corre({}, cae)
    assert len(pedidos) == 3 and list(leidos) == ["2026-11-30"]
    assert avisos == [("tablero-edicion-pendiente", "faltan 29 informes del PECHP desde noviembre; 2026-11-27: no respondió")]


def test_un_informe_malo_no_impide_leer_los_demas_y_se_vuelve_a_pedir():
    def uno_malo(d):
        if d.day == 20:
            raise FuenteCaida("cambió de formato")
        return {CAUDAL: 1}
    estado: dict = {}
    corre(estado, uno_malo)
    leidos, _ = corre(estado, uno_malo)
    assert len(leidos) == 29 and "2026-11-20" not in leidos
    leidos, avisos = corre(estado, lambda d: {CAUDAL: 2})
    assert leidos["2026-11-20"] == {CAUDAL: 2} and avisos == []


def test_tres_informes_ilegibles_no_tapan_a_los_mas_viejos():
    """Se pedía siempre del más nuevo al más viejo: con tres malos seguidos, cada corrida moría en los mismos tres."""
    estado: dict = {}
    vistos = [len(corre(estado, malos(8, 9, 10, 26, 27, 28))[0]) for _ in range(5)]
    assert vistos[-1] == 24, vistos
    leidos = corre(estado, malos(8, 9, 10, 26, 27, 28))[0]
    assert {d for d in dias._dias(date(2026, 11, 1), date(2026, 11, 30)) if d not in leidos} == {f"2026-11-{d:02d}" for d in (8, 9, 10, 26, 27, 28)}


def test_un_informe_que_nunca_llega_se_da_por_perdido_en_otro_dia_y_no_antes():
    estado: dict = {}
    for hora in ("13", "15", "17", "19"):
        h, avisos = historia_de(estado, malos(20), f"2026-11-30T{hora}:00:00Z")
        assert h.perdidos == frozenset() and avisos[0][0] == "tablero-edicion-pendiente", "un solo día malo del servidor no basta"
    h, avisos = historia_de(estado, malos(20), "2026-12-01T04:00:00Z")
    assert not h.perdidos, "en Lima todavía es el mismo día"
    h, avisos = historia_de(estado, malos(20), "2026-12-01T13:00:00Z")
    assert h.perdidos == {"2026-11-20"}
    assert avisos == [("tablero-fila-ilegible", "PECHP: se cuentan como días sin dato, porque su informe no se pudo leer: 2026-11-20")]


def test_dos_fallas_en_dos_dias_todavia_no_bastan():
    estado: dict = {}
    historia_de(estado, malos(20))
    historia_de(estado, malos(20))
    estado["pechp"]["fallas"] = {"2026-11-20": [1, "2026-11-30", "2026-11-30"]}
    assert not historia_de(estado, malos(20), "2026-12-01T13:00:00Z")[0].perdidos


def test_si_el_informe_perdido_aparece_se_lee_y_se_corrige_solo():
    estado: dict = {}
    for dia in ("2026-11-30", "2026-12-01", "2026-12-02"):
        h, _ = historia_de(estado, malos(20), f"{dia}T15:00:00Z")
    assert h.perdidos
    h, avisos = historia_de(estado, malos(), "2026-12-03T15:00:00Z")
    assert (h.leidos["2026-11-20"], h.perdidos, avisos, estado["pechp"]["fallas"]) == ({CAUDAL: 20}, frozenset(), [], {})


def test_con_un_informe_perdido_los_periodos_salen_como_un_minimo():
    todos = {d: 20 - d for d in range(1, 11)}
    p_ = historia(MAXIMO, todos, perdidos=(2,))["periodos"]
    assert p_["temporada"] == {"valor": 19, "desde": "2026-11-01", "hasta": "2026-11-10", "minimo": True}
    assert "minimo" not in p_["semana"], "ese día no está en la semana"
    assert historia(MAXIMO, {9: 1, 10: 2}, perdidos=(2,))["periodos"]["temporada"] == {"valor": 2, "desde": "2026-11-09", "hasta": "2026-11-10", "minimo": True}
    assert "periodos" not in historia(MAXIMO, todos, sin_leer=(7,), perdidos=(6,)), "falta uno que todavía se está bajando"


def test_lo_guardado_con_otra_version_se_vuelve_a_leer():
    viejo = {"pechp": {"version": dias.VERSION + 1, "fallas": {}, "dias": {"2026-11-29": {CAUDAL: 777}}}}
    assert corre(viejo, lambda d: {CAUDAL: 1})[0]["2026-11-29"] == {CAUDAL: 1}


def test_solo_se_recuerdan_los_dias_de_la_temporada():
    estado = {"pechp": {"version": dias.VERSION, "fallas": {"2026-10-30": [5, "2026-11-01", "2026-11-09"]}, "dias": {"2026-10-31": {CAUDAL: 1}, "2026-12-01": {CAUDAL: 1}, "2026-11-01": {CAUDAL: 1}}}}
    leidos, avisos = corre(estado, lambda d: {})
    assert not {"2026-10-31", "2026-12-01"} & set(leidos) and "2026-11-01" in leidos
    assert avisos == [("tablero-edicion-pendiente", "faltan 8 informes del PECHP desde noviembre")]


# -- con los informes reales

def lee_real(archivo_de=lambda dia: dia, ahora: str = "2026-12-29T15:16:00Z", guardado: dict | None = None):
    """Hoy y los informes del 23, 24 y 28 son los reales; los demás ya están leídos, sin cifras."""
    reales, hoy = ("2026-12-23", "2026-12-24", "2026-12-28"), ahora[:10]
    pedidos: list[tuple[str, str]] = []

    def pedir(clave, url):
        pedidos.append((clave, url))
        return (AQUI / f"{hoy if clave == p.CLAVE else archivo_de(clave[6:16])}.csv").read_bytes()
    previos = {d: {} for d in dias._dias(date(2026, 11, 1), date.fromisoformat(hoy)) if d not in reales}
    r = p.lee(Contexto(desde_iso(ahora), pedir, {p.PECHP.id: {"version": dias.VERSION, "fallas": {}, "dias": {**previos, **(guardado or {})}}}))
    return r, {i["id"]: i for i in r.indicadores}, pedidos


def test_la_lectura_junta_los_informes_reales():
    r, i, pedidos = lee_real()
    assert pedidos[1] == ("pechp/2026-12-28.csv", f"{p.PAGINA}/csv/2026-12-28") and len(pedidos) == 4
    assert i[MAXIMO]["periodos"]["semana"] == {"valor": 4200, "desde": "2026-12-23", "hasta": "2026-12-29", "minimo": True, "nota": "sin confirmar"}
    assert i[CAUDAL]["serie"]["valores"][-7:] == [1000, 1360, None, None, None, 1280, 2350]
    assert i["caudal-entrada:PECHP-POECHOS"]["serie"]["valores"][-2:] == [None, 2521.85], "el 28 las cuentas no cuadran"
    assert len(i) == len(r.indicadores), "ninguna fila repetida"
    assert "periodos" not in i["embalse-volumen:PECHP-POECHOS"] and r.avisos == []


def test_el_punto_que_hoy_no_anota_lluvia_no_pierde_lo_que_sumo():
    """El 28 Los Ejidos vino en blanco; el 23 anotó 155 mm."""
    _, i, _ = lee_real(ahora="2026-12-28T15:16:00Z")
    fila = i["lluvia-dia:PECHP-EJIDOS"]
    assert (fila["valor"], fila["estado"]) == (None, "sin_dato") and "no se sabe" in fila["motivo"]
    assert fila["periodos"]["semana"]["valor"] >= 155


def test_un_informe_con_otra_fecha_no_se_guarda_como_si_fuera_ese_dia():
    r, i, _ = lee_real(lambda dia: "2026-12-24" if dia == "2026-12-28" else dia)
    assert "periodos" not in i[MAXIMO] and [c for c, _ in r.avisos] == ["tablero-edicion-pendiente"]
    assert i[CAUDAL]["valor"] == 2350 and i[CAUDAL]["serie"]["valores"][-2:] == [None, 2350], "lo de hoy sale igual"


@pytest.mark.parametrize("familia", ["caudal", "caudal-entrada"])
def test_la_serie_termina_en_la_cifra_de_hoy(familia):
    _, i, _ = lee_real()
    assert all(x["serie"]["valores"][-1] == x["valor"] for x in i.values() if x["id"].split(":")[0] == familia)
