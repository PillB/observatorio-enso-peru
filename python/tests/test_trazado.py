"""El trazado de los desvíos sobre calles: un barrio inventado donde cada regla cambia el camino, y lo publicado contra el reparto revisado a mano."""

from __future__ import annotations

import json
import math
import re

import pytest

from tools import build_trazos_desvios as b
from tools.trazado import Calles, DaVueltas, SinCamino, bajo_tierra, largo, metros, nombres, sentidos, sin_vueltas, vuelta_en_u

# Un barrio de 200 m por cuadra: la avenida va derecho de A a C; la calle de arriba la rodea.
#   D---E---F
#   |   |   |
#   A---B---C
P = {n: [-77 + x * 0.0018365, -12 + y * 0.0018087] for n, x, y in [("A", 0, 0), ("B", 1, 0), ("C", 2, 0), ("D", 0, 1), ("E", 1, 1), ("F", 2, 1)]}


def _via(id_: str, puntos: str, **t) -> dict:
    return {"id": id_, "n": list(puntos), "g": [P[p] for p in puntos], "t": {"highway": "secondary", "name": id_, **t}}


def _barrio(**avenida) -> list[dict]:
    return [_via("Avenida Falsa", "ABC", **avenida), _via("Calle Arriba", "DEF"), _via("Uno", "AD"), _via("Dos", "CF")]


def _ruta(vias, nombradas="falsa", desde="A", hasta="C", **mas):
    calles = Calles(vias, nombradas, **mas)
    camino = calles.ruta([P[desde], P[hasta]])
    return [n for n, _ in nombres(camino)], round(largo([calles.xy[n] for n, _, _ in camino]), -1)


def test_va_derecho_por_la_calle_que_nombra_el_plan():
    assert _ruta(_barrio()) == (["Avenida Falsa"], 400)


@pytest.mark.parametrize("paso", [{"tunnel": "yes"}, {"layer": "-1"}, {"access": "no"}, {"highway": "busway"}, {"highway": "footway"}, {"oneway": "-1"}])
def test_rodea_el_paso_que_se_inunda_lo_cerrado_y_la_contramano(paso):
    assert _ruta(_barrio(**paso)) == (["Uno", "Calle Arriba", "Dos"], 800)


def test_entre_ciudades_un_tunel_es_la_carretera():
    assert _ruta(_barrio(tunnel="yes"), tuneles=True)[0] == ["Avenida Falsa"]


def test_prefiere_lo_que_nombra_el_plan_aunque_sea_mas_largo():
    assert _ruta(_barrio(), "arriba|uno|dos")[0] == ["Uno", "Calle Arriba", "Dos"]
    assert _ruta(_barrio(highway="service"), "arriba")[0] == ["Uno", "Calle Arriba", "Dos"], "una playa de estacionamiento no es un atajo"


def test_una_via_de_un_sentido_no_se_recorre_al_reves():
    solo = [_via("Avenida Falsa", "ABC", oneway="yes")]
    assert _ruta(solo)[1] == 400
    with pytest.raises(SinCamino, match="no se llega"):
        _ruta(solo, desde="C", hasta="A")
    with pytest.raises(SinCamino, match="ninguna calle a 15 m"):
        _ruta(solo, hasta="E")


@pytest.mark.parametrize("etiqueta, va", [({}, (True, True)), ({"oneway": "yes"}, (True, False)), ({"oneway": "-1"}, (False, True)), ({"junction": "roundabout"}, (True, False)), ({"highway": "motorway"}, (True, False)), ({"highway": "motorway", "oneway": "no"}, (True, True))])
def test_el_sentido_de_cada_calle(etiqueta, va):
    assert sentidos({"highway": "secondary", **etiqueta}) == va


def test_un_puente_no_es_un_tunel():
    assert [bajo_tierra(t) for t in ({"layer": "1", "bridge": "yes"}, {"tunnel": "no"}, {"tunnel": "building_passage"}, {"layer": "-2"})] == [False, False, True, True]


def test_encuentra_la_vuelta_en_u_y_no_la_esquina():
    assert vuelta_en_u([P["A"], P["B"], P["E"]]) == []
    assert vuelta_en_u([P["A"], P["B"], [P["A"][0], P["A"][1] + 0.00001]]) == [P["B"]]


def test_no_pasa_dos_veces_por_el_mismo_tramo_ni_de_ida_ni_de_regreso():
    a, b_, c, d, e = (P[n] for n in "ABCDE")
    rodea = [a, b_, c, P["F"], e, d]
    assert sin_vueltas(rodea, "x") is rodea
    assert sin_vueltas([a, a, a, b_], "x") == [a, a, a, b_], "un punto repetido no es un tramo"
    for linea in ([a, b_, e, d, a, b_], [a, b_, c, b_]):
        with pytest.raises(DaVueltas, match=r"Avenida Falsa, al sur: pasa dos veces entre \(-7.*Mueva el punto"):
            sin_vueltas(linea, "Avenida Falsa, al sur")


def test_un_plano_con_un_punto_en_la_calzada_de_enfrente_no_se_arma():
    """Lo que pasó en Benavides: para tocar el punto hay que dar la vuelta a la manzana y volver a pasar por lo ya andado."""
    vias = [_via("Avenida Falsa", "ABC", oneway="yes"), _via("Dos", "BE", oneway="yes"), _via("Calle Arriba", "ED", oneway="yes"), _via("Uno", "DA", oneway="yes")]
    ruta = {"titulo": "Avenida Falsa", "calles": "falsa", "lados": [{"hacia": "Al este", "por": [P["A"], P["D"], P["C"]], "radio": 15}]}
    with pytest.raises(DaVueltas, match="Avenida Falsa, Al este"):
        b.lineas_de(ruta, vias)
    ruta["lados"][0]["por"] = [P["A"], P["B"], P["C"]]
    assert [round(largo(l), -1) for l in b.lineas_de(ruta, vias)[0]["lineas"]] == [400]


def test_cada_punto_puede_llevar_su_radio():
    calles = Calles(_barrio(), "falsa")
    por = lambda radio: [n for n, _ in nombres(calles.ruta([P["A"], P["E"], P["C"]], radio, 0.1))]  # noqa: E731
    assert por([15.0, 250.0, 15.0]) == ["Avenida Falsa"], "con un radio que alcanza a la avenida, el punto no obliga a nada"
    assert "Calle Arriba" in por([15.0, 15.0, 15.0])
    with pytest.raises(ValueError):
        calles.ruta([P["A"], P["C"]], [15.0])


# --- Lo publicado -----------------------------------------------------------------------------------------------------------

RECORRIDOS = json.loads(b.RECORRIDOS.read_text(encoding="utf-8"))


def _publicado(nombre: str) -> dict:
    return json.loads((b.OUT / f"{nombre}.json").read_text(encoding="utf-8"))


def _de_vuelta(plano: dict, ruta: dict):
    """El centro del plano es el punto que se inunda: con él, de metros del plano a longitud y latitud."""
    (x0, y0), (lon, lat) = plano["inunda"][0], ruta["inunda"][0]
    grado = metros([lon, lat], [lon + 0.01, lat]) / 0.01
    return lambda x, y: [lon + (x - x0) / grado, lat - (y - y0) / 110_574]


def _linea(d: str) -> list[list[float]]:
    puntos = []
    for parte in filter(None, d.split("M")):
        inicio, _, resto = parte.partition("l")
        x, y = map(float, inicio.split())
        puntos.append([x, y])
        n = [float(v) for v in re.findall(r"-?\d*\.?\d+", resto)]
        for dx, dy in zip(n[::2], n[1::2]):
            x, y = x + dx, y + dy
            puntos.append([x, y])
    return puntos


def _pasa_en_orden(linea: list, suyo: dict, cual: str) -> None:
    fina = [[a[0] + (c[0] - a[0]) * k / 400, a[1] + (c[1] - a[1]) * k / 400] for a, c in zip(linea, linea[1:]) for k in range(401)]
    desde = 0
    for punto in suyo["por"]:
        desde = next((i for i in range(desde, len(fina)) if metros(fina[i], punto) <= suyo["radio"] + 6), None)
        assert desde is not None, f"{cual}: no pasa por {punto} después del anterior"


@pytest.mark.parametrize("id_", RECORRIDOS["ciudad"])
def test_lo_publicado_pasa_por_los_puntos_revisados_a_mano_y_en_su_orden(id_):
    ruta, plano = RECORRIDOS["ciudad"][id_], _publicado(id_)
    assert [x["hacia"] for x in plano["lados"]] == [x["hacia"] for x in ruta["lados"]] and plano.get("nota") == ruta.get("nota")
    suelta = _de_vuelta(plano, ruta)
    for lado, suyo in zip(plano["lados"], ruta["lados"]):
        _pasa_en_orden([suelta(*p) for p in _linea(lado["d"])], suyo, f"{id_}, {suyo['hacia']}")


def test_el_indice_publicado_es_el_del_reparto():
    indice = _publicado("trazos")
    assert set(indice["ciudad"]) == set(RECORRIDOS["ciudad"]) and set(indice["carretera"]) == set(RECORRIDOS["carretera"])
    for k, c in indice["carretera"].items():
        suyo = RECORRIDOS["carretera"][k]
        assert [p[0] for p in c["por"]] == [p["n"] for p in suyo["por"] + suyo.get("sigue", []) if "n" in p], k
        assert c.get("nota") == suyo.get("nota") and ("osm" in c) == ("red" in suyo), k


@pytest.mark.parametrize("id_", RECORRIDOS["carretera"])
def test_cada_carretera_publicada_pasa_por_sus_puntos_y_va_en_los_pedazos_que_dice(id_):
    """También por los que no llevan nombre: son los que sacan a la línea de la vía equivocada."""
    suyo, c = RECORRIDOS["carretera"][id_], _publicado("trazos")["carretera"][id_]
    pedazos, tramos = [_linea("M" + p) for p in c["d"].split("M") if p], [suyo["por"], *([suyo["sigue"]] if "sigue" in suyo else [])]
    assert len(pedazos) == len(tramos), id_
    unidad = b.project(-77, -12)[0] - b.project(-78, -12)[0]
    for linea, puntos in zip(pedazos, tramos):
        for p in puntos:
            lejos = min(_a_tramo(b.project(*p["xy"]), x, y) for x, y in zip(linea, linea[1:])) / unidad * 111_000
            assert lejos <= p.get("radio", b.RADIO_M) + 250, f"{id_}: a {lejos:.0f} m de {p.get('n', p['xy'])}"


def _a_tramo(p, x, y) -> float:
    """Distancia de un punto a un tramo recto."""
    dx, dy = y[0] - x[0], y[1] - x[1]
    t = max(0, min(1, ((p[0] - x[0]) * dx + (p[1] - x[1]) * dy) / ((dx * dx + dy * dy) or 1)))
    return math.dist(p, (x[0] + t * dx, x[1] + t * dy))


def test_una_carretera_en_dos_pedazos_no_rellena_el_hueco_y_un_punto_sin_nombre_no_sale():
    class Lados:
        def de(self, *_):
            return "990101"
    vias = [_via("Uno", "AB", ref="PE-9"), _via("Dos", "CD", ref="PE-9A")]
    en = lambda punto, **n: {**n, "xy": P[punto], "radio": 10}  # noqa: E731
    ruta = {"vias": "pe-9", "por": [en("A", n="Uno"), en("B")], "sigue": [en("C"), en("D", n="Dos")]}
    c = b.carretera(ruta, vias, Lados())
    assert c["d"].count("M") == 2 and [p[0] for p in c["por"]] == ["Uno", "Dos"] and c["pasa"] == {"990101": ["PE-9", "PE-9A"]}
    assert b._de_su_red({**ruta, "red": "otra"}, {"": ([], "2026-01-01"), "otra": (vias, "2026-01-02")}, Lados())["osm"] == "2026-01-02"
    assert "osm" not in b._de_su_red(ruta, {"": (vias, "2026-01-01")}, Lados()), "la de siempre usa el día del índice"


def test_por_que_distritos_pasa_una_carretera_y_por_que_via():
    """Un distrito inventado a cada lado de un límite: la carretera cambia de código al cruzarlo."""
    lados = b.Distritos.__new__(b.Distritos)
    x = b.project(*P["B"])[0]
    lados.son = [(c, b.caja_de(r, 0), r) for c, r in (("990101", [(x - 9, 0), (x, 0), (x, 999), (x - 9, 999)]), ("990102", [(x, 0), (x + 9, 0), (x + 9, 999), (x, 999)]))]
    vias = [_via("Uno", "AB", ref="PE-9;AB-101"), _via("Dos", "BC", ref="PE-9A")]
    calles = Calles(vias, "uno|dos")
    pasa = b.por_distrito(calles, calles.ruta([P["A"], P["C"]]), lados)
    assert pasa["990101"] == ["AB-101", "PE-9"] and "PE-9A" in pasa["990102"]


def test_los_distritos_se_leen_del_mapa_del_tablero():
    from tools.build_peru_map import project
    distritos = b.Distritos()
    assert [distritos.de(*project(lon, lat)) for lon, lat in ((-77.03, -12.12), (-70.79, -14.62), (-90, 0))] == ["150122", "210808", ""]


def test_el_distrito_de_cada_punta_va_aunque_la_linea_no_llegue():
    class Lados:
        def de(self, x, _):
            return "990101" if x < b.project(*P["B"])[0] else "990102"
    ruta = {"por": [{"n": "Uno", "xy": P["A"]}, {"n": "Medio", "xy": P["B"]}, {"n": "Dos", "xy": P["C"]}]}
    assert b.con_puntas({"990103": ["PE-1"]}, ruta, Lados()) == {"990101": [], "990102": [], "990103": ["PE-1"]}
    assert b.con_puntas({"990101": ["PE-9"]}, ruta, Lados())["990101"] == ["PE-9"], "lo que se sabe no se pisa"


# Las tres líneas que estuvieron mal: cada prueba mira lo publicado, no la herramienta.


def _repite(linea: list, junto: float = 6, lejos: float = 60) -> float:
    """Cuántos metros de la línea vuelven a pasar por donde ya pasó, en el mismo sentido."""
    pasos = []
    for a, c in zip(linea, linea[1:]):
        d, rumbo = math.dist(a, c), math.atan2(c[1] - a[1], c[0] - a[0])
        pasos += [(a[0] + (c[0] - a[0]) * k * 5 / d, a[1] + (c[1] - a[1]) * k * 5 / d, rumbo) for k in range(int(d // 5) + 1)] if d else []
    salto = int(lejos // 5)
    return 5 * sum(any(math.hypot(x - u, y - v) <= junto and math.cos(r - s) > 0.9 for u, v, s in pasos[: max(0, i - salto)]) for i, (x, y, r) in enumerate(pasos))


@pytest.mark.parametrize("id_", RECORRIDOS["ciudad"])
def test_ninguna_linea_publicada_de_la_ciudad_da_una_vuelta_de_mas(id_):
    for lado in _publicado(id_)["lados"]:
        for parte in filter(None, lado["d"].split("M")):
            assert _repite(_linea("M" + parte)) == 0, f"{id_}, {lado['hacia']}"


def test_la_medida_de_las_vueltas_ve_la_que_tenia_benavides():
    manzana = [[0, 0], [215, 0], [215, 80], [0, 80], [0, 0], [215, 0], [400, 0]]
    assert 200 <= _repite(manzana) <= 230 and _repite(manzana[:4]) == 0


def test_la_separadora_acaba_en_la_esquina_de_la_auxiliar_de_el_sol():
    """La línea acababa 14 m antes de la esquina, en medio de la cuadra."""
    plano = _publicado("atu-separadora-el-sol")
    acaba = plano["lados"][1]["va"][1]
    esquinas = [p for parte in plano["calles"]["chicas"].split("M") if parte for p in _linea("M" + parte)]
    assert plano["lados"][1]["hacia"] == "Hacia el oeste" and min(math.dist(acaba, p) for p in esquinas) <= 1


def test_canete_huancayo_pasa_por_pilcomayo_y_las_puntas_salen_como_posibles():
    rutas, distritos = _publicado("trazos")["carretera"], b.Distritos()
    assert "120125" in rutas["cen-03"]["pasa"], "el MTC la manda por Pilcomayo"
    for k, c in rutas.items():
        for punta in (c["por"][0], c["por"][-1]):
            assert distritos.de(*punta[1:]) in c["pasa"], f"{k}: falta el distrito de {punta[0]}"


def _tupida(linea: list) -> list[tuple[float, float]]:
    """Un punto cada 10 m, a lo más."""
    pasos = [(a, c, int(math.dist(a, c) // 10) + 1) for a, c in zip(linea, linea[1:])]
    return [(a[0] + (c[0] - a[0]) * k / n, a[1] + (c[1] - a[1]) * k / n) for a, c, n in pasos for k in range(n + 1)]


@pytest.mark.parametrize("de_todas", _publicado(b.TODAS)["rutas"], ids=lambda r: r["id"])
def test_el_plano_de_todas_dibuja_la_misma_linea_que_el_de_cada_una(de_todas):
    """Son dos archivos: corregir uno y olvidar el otro deja la línea mala en la pantalla."""
    plano = _publicado(de_todas["id"])
    dx, dy = (a - c for a, c in zip(de_todas["xy"][0], plano["inunda"][0]))
    puntos = lambda d: [p for parte in d.split("M") if parte for p in _tupida(_linea("M" + parte))]  # noqa: E731
    una, junta = [(x + dx, y + dy) for lado in plano["lados"] for x, y in puntos(lado["d"])], puntos(de_todas["d"])
    for estos, otros in ((una[::5], junta), (junta[::5], una)):
        assert max(min(math.dist(p, q) for q in otros) for p in estos) <= 25


def test_una_carretera_pasa_por_los_departamentos_que_dice_la_lista():
    """La línea puede no llegar al departamento del cierre, que es lo que se rodea; por los demás sí pasa, y por ninguno que no se diga."""
    lista = {r["id"]: r for r in json.loads((b.OUT.parent / "desvios.json").read_text(encoding="utf-8"))["rutas"]}
    for k, c in _publicado("trazos")["carretera"].items():
        va, cierre = {d[:2] for d in c["pasa"]}, lista[k]["codigo"][:2]
        assert va | {cierre} == {cierre, *lista[k].get("pasa", [])}, k
