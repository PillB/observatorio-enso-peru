"""El trazado de los desvíos sobre calles: un barrio inventado donde cada regla cambia el camino, y lo publicado contra el reparto revisado a mano."""

from __future__ import annotations

import json
import re

import pytest

from tools import build_trazos_desvios as b
from tools.trazado import Calles, SinCamino, bajo_tierra, largo, metros, nombres, sentidos, vuelta_en_u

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
        assert [p[0] for p in c["por"]] == [p["n"] for p in RECORRIDOS["carretera"][k]["por"]], k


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
