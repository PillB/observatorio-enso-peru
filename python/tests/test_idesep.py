"""Niveles y zonas de los avisos del SENAMHI desde su GeoServer (IDESEP): enso.senamhi_idesep, enso.zonas y la vigilancia
del mapa gris (sourcefeed.grey_map).

Capturas reales del 18-12-2026 (tests/fixtures/idesep/): el mapa 1 de los avisos meteorológicos N° 528 y N° 522 de
2026 (``g_aviso:view_aviso``, coordenadas redondeadas a 0,001°) y la capa de quebradas (``view_av_activ_qdra``). La
verdad con que se comparan las zonas no sale del código: es la lista de provincias que el propio SENAMHI publica para
el mismo mapa en su aplicación (servicios.senamhi.gob.pe/api/risks/weather-warnings/29471, leída desde el Perú).
"""

from __future__ import annotations

import gzip
import json
from datetime import datetime, timezone

import pytest

from conftest import FIX, ROOT
from enso import hazardparse as H
from enso import news as N
from enso import senamhi_idesep as S
from enso import sourcefeed
from enso import zonas as Z
from enso.boletin import events, segments

IDESEP = FIX.parent / "idesep"
UBIGEO = json.loads((ROOT / "enso" / "data" / "ubigeo.json").read_text(encoding="utf-8"))
PROV = {p["ubigeo"]: p["name"] for p in UBIGEO["provinces"]}

# Lo que dice el SENAMHI del mapa 1 del aviso 528 (19-12-2026, lluvia en la selva, nivel 2): sus provincias.
SENAMHI_528_M1 = {"Atalaya", "Carabaya", "Chanchamayo", "Huanta", "La Convención", "La Mar", "Manu", "Oxapampa",
                  "Paucartambo", "Quispicanchi", "Sandia", "Satipo", "Tambopata"}


def _map(num: int) -> dict:
    return json.loads(gzip.open(IDESEP / f"aviso-{num}-2026-mapa-1.geojson.gz").read())


def _polys(data: dict) -> list:
    return [(r, f["geometry"]) for f in data["features"] if (r := S._rank(f["properties"]["nivel"]))]


# ---------------------------------------------------------------------------
# Zonas: polígonos del aviso → nivel por distrito
# ---------------------------------------------------------------------------
def test_zones_of_aviso_528_are_the_provinces_senamhi_lists():
    levels = Z.district_levels(_polys(_map(528)))
    assert {PROV[c[:4]] for c in levels} == SENAMHI_528_M1
    assert set(levels.values()) == {1}  # un mapa solo de nivel 2 (amarillo)
    assert Z.by_unit(levels, 2).keys() == {"05", "08", "12", "17", "19", "21", "25"}


def test_aviso_522_paints_each_district_with_its_own_level_not_the_aviso_maximum():
    levels = Z.district_levels(_polys(_map(522)))
    counts = {r: sum(1 for v in levels.values() if v == r) for r in (1, 2, 3)}
    # El aviso es nivel 4 (rojo), pero la mayoría de sus distritos está en amarillo: pintar todo de rojo exageraría.
    assert counts[3] and counts[1] > counts[2] > 0 and counts[1] > 5 * counts[3]
    deps = Z.by_unit(levels, 2)
    assert deps["20"] == 3 and deps["24"] == 3   # Piura y Tumbes: rojo en la costa norte
    assert deps["12"] < 3                       # Junín: sin zona roja


def test_raster_counts_cells_inside_and_subtracts_holes():
    sq = [(-75.0, -10.0), (-74.9, -10.0), (-74.9, -9.9), (-75.0, -9.9), (-75.0, -10.0)]
    assert len(Z.raster([sq])) == 25                      # 0,1° / 0,02° = 5 × 5 celdas
    hole = [(-74.98, -9.98), (-74.94, -9.98), (-74.94, -9.94), (-74.98, -9.94), (-74.98, -9.98)]
    assert len(Z.raster([sq, hole])) == 25 - 4            # par-impar: el hueco (2 × 2) se resta
    assert Z.raster([[(-75.0, -10.0), (-74.9, -10.0)]]) == set()  # menos de tres vértices: nada


def test_district_takes_the_highest_level_covering_at_least_five_percent():
    g = Z.Grid.__new__(Z.Grid)
    g.cells = {"150101": list(range(100)), "150102": [500]}
    g.owner = {c: "150101" for c in range(100)} | {500: "150102"}
    assert g.levels({3: set(range(4)), 1: set(range(100))}) == {"150101": 1}   # 4 % rojo: astilla, no cuenta
    assert g.levels({3: set(range(5)), 1: set(range(100))}) == {"150101": 3}   # 5 % rojo: rojo
    assert g.levels({2: set(range(5)), 3: {99}}) == {"150101": 2}              # el rojo de una celda no alcanza
    assert g.levels({1: {500}}) == {"150102": 1}                              # distrito de una sola celda
    assert g.levels({}) == {}


def test_active_levels_drop_finished_days_and_bad_entries():
    it = {"detail": {"zones": [
        {"from": "2026-12-18T05:00:00Z", "until": "2026-12-19T04:59:59Z", "levels": {"3": ["150101"], "1": ["150102"]}},
        {"from": "2026-12-19T05:00:00Z", "until": "2026-12-20T04:59:59Z", "levels": {"1": ["150101"], "2": ["1501"],
                                                                                    "9": ["150103"], "0": ["150104"]}},
    ]}}
    day1 = datetime(2026, 12, 18, 20, tzinfo=timezone.utc)
    day2 = datetime(2026, 12, 19, 20, tzinfo=timezone.utc)
    assert Z.active_levels(it, day1) == {"150101": 3, "150102": 1}
    # El rojo del primer día ya pasó; un código que no es de distrito y un nivel fuera de 1 a 3 se ignoran.
    assert Z.active_levels(it, day2) == {"150101": 1}
    assert Z.active_levels(it, datetime(2026, 12, 21, tzinfo=timezone.utc)) == {}
    assert Z.active_levels({}, day1) == {}


# ---------------------------------------------------------------------------
# Mapas del aviso: lectura, comprobación de que son del aviso citado, nivel y zonas en el feed
# ---------------------------------------------------------------------------
def _get(served: dict):
    """``get`` que responde con el mapa ``(num, k)`` guardado: el de metadatos sin geometría, el de zonas con ella."""
    def get(url: str):
        for (num, k), data in served.items():
            if f"qry:{num}_{k}_2026&" in url:
                return json.dumps(data).encode()
        if "qry:" in url and "_2026&" in url:
            return b'{"type":"FeatureCollection","totalFeatures":0,"features":[]}'
        return None
    return get


def _coen(num: int, start: str, until: str, **kw) -> dict:
    return {"id": f"coen-{num}", "source": "news-indeci-coen", "kind": "pronostico", "phaseAtPublication": "vigente",
            "title": f"Aviso meteorológico N° {num} del SENAMHI: lluvia en la selva (vigencia: …)",
            "valid": {"from": start, "until": until}, "levelStatus": {"code": "pendiente", "label": "Nivel pendiente"},
            **kw}


def test_apply_gives_level_and_zones_of_the_cited_aviso():
    a = _coen(528, "2026-12-19T05:00:00Z", "2026-12-20T04:59:59Z")
    res = S.apply([a], _get({(528, 1): _map(528)}))
    assert res == {"read": 1, "skipped": 0, "problems": [], "unread": []}
    assert a["severity"]["label"] == "Nivel 2" and a["severity"]["rank"] == 1 and "levelStatus" not in a
    (day,) = a["detail"]["zones"]
    assert day["map"] == 1 and day["from"] == "2026-12-19T05:00:00Z" and set(day["levels"]) == {"1"}
    assert {PROV[c[:4]] for c in day["levels"]["1"]} == SENAMHI_528_M1


def test_maps_of_another_aviso_with_the_same_number_are_rejected():
    # El número vuelve a 1 cada año: mapas que empiezan otro día no son del aviso citado.
    a = _coen(528, "2026-03-02T05:00:00Z", "2026-03-04T04:59:59Z")
    res = S.apply([a], _get({(528, 1): _map(528)}))
    assert res["read"] == 0 and res["skipped"] == 1
    assert "severity" not in a and a["levelStatus"]["code"] == "pendiente" and "detail" not in a


def test_unreachable_geoserver_leaves_the_aviso_as_it_was_and_says_why():
    a = _coen(528, "2026-12-19T05:00:00Z", "2026-12-20T04:59:59Z")
    res = S.apply([a], lambda url: None)
    assert res["skipped"] == 1 and "no respondió" in res["problems"][0] and "severity" not in a


def test_table_level_is_kept_and_a_different_map_level_is_noted():
    a = _coen(528, "2026-12-19T05:00:00Z", "2026-12-20T04:59:59Z", severity={"rank": 3, "label": "Nivel 4"})
    S.apply([a], _get({(528, 1): _map(528)}))
    assert a["severity"]["label"] == "Nivel 4" and a["levelConflict"]["label"] == "Nivel 2"


def test_out_of_scale_level_is_reported_not_painted():
    data = _map(528)
    data["features"][1]["properties"]["nivel"] = "Nivel X"
    a = _coen(528, "2026-12-19T05:00:00Z", "2026-12-20T04:59:59Z")
    res = S.apply([a], _get({(528, 1): data}))
    assert res["unread"] == ["Nivel X"] and "detail" not in a


def test_aviso_number_only_from_coen_titles_or_the_table():
    assert S.aviso_number(_coen(522, "x", "y")) == 522
    assert S.aviso_number({"aviso": {"num": 7}}) == 7
    # El identificador del sitio en un mensaje de Telegram no es el número del aviso.
    tg = {"source": "news-senamhi-telegram", "title": "Aviso meteorológico N° 29471 del SENAMHI: …"}
    assert S.aviso_number(tg) is None
    assert S.aviso_number({"source": "news-otro", "title": "Aviso meteorológico N° 5 del SENAMHI: …"}) is None


def test_telegram_aviso_borrows_the_number_of_the_coen_bulletin_with_same_dates_and_subject():
    coen = _coen(528, "2026-12-19T05:00:00Z", "2026-12-21T04:59:59Z")
    coen["title"] = "Aviso meteorológico N° 528 del SENAMHI: lluvia en la selva (vigencia: desde el sábado 19)"
    tg = {"id": "tg-1", "source": "news-senamhi-telegram", "kind": "pronostico",
          "title": "Aviso del SENAMHI: del 19 al 21 de diciembre, se esperan lluvias en la selva.",
          "valid": {"from": "2026-12-19T05:00:00Z", "until": "2026-12-21T04:59:59Z"}}
    other = {**tg, "id": "tg-2", "title": "Aviso del SENAMHI: del 19 al 21 de diciembre, se espera viento en la costa."}
    assert S.borrow_numbers([coen, tg, other]) == {"tg-1": 528}


# ---------------------------------------------------------------------------
# Boletines de corto plazo del COEN («Varios niveles»): zonas de la capa del mismo día
# ---------------------------------------------------------------------------
def _layer(rank: int, codes: list[str], date: str = "2026-12-18T17:00:00Z") -> dict:
    return {"source": "news-senamhi-quebradas", "date": date, "severity": {"rank": rank},
            "detail": {"areas": [{"code": c, "n": 1} for c in codes]}}


def _bulletin(**kw) -> dict:
    return {"source": "news-indeci-coen-boletines", "kind": "pronostico", "phaseAtPublication": "vigente",
            "title": "Aviso de corto plazo ante posible activación de quebradas (boletín N° 252 del COEN)",
            "valid": {"from": "2026-12-18T17:00:00Z", "until": "2026-12-19T17:00:00Z"},
            "levelStatus": {"code": "multinivel", "label": "Varios niveles", "why": "El aviso tiene varios niveles"}, **kw}


def test_short_term_bulletin_gets_zones_of_the_same_day_layer_and_keeps_no_single_level():
    b = _bulletin()
    items = [b, _layer(3, ["240105"]), _layer(1, ["240105", "010403"])]
    assert S.short_term(items) == 1
    assert b["detail"]["zones"][0]["levels"] == {"1": ["010403"], "3": ["240105"]}
    assert b["levelStatus"]["label"] == "Varios niveles, hasta rojo" and "severity" not in b


def test_short_term_bulletin_ignores_a_layer_of_another_day_or_another_hazard():
    old = _bulletin()
    rain = _bulletin(title="Aviso de corto plazo ante lluvias intensas (boletín N° 350 del COEN)")
    assert S.short_term([old, rain, _layer(3, ["240105"], date="2026-12-15T17:00:00Z")]) == 0
    assert S.short_term([rain, _layer(3, ["240105"])]) == 0   # la capa de quebradas no es la de lluvias
    assert "detail" not in old and "detail" not in rain


# ---------------------------------------------------------------------------
# GeoServer del SENAMHI como fuente de las capas, con GEOSINPAD de respaldo
# ---------------------------------------------------------------------------
def test_idesep_quebradas_wfs_is_read_like_the_geosinpad_layer():
    f = N.FEED_BY_ID["senamhi-quebradas"]
    assert "idesep.senamhi.gob.pe/geoserver" in f.url
    assert any("geosinpad" in u for u in f.alt)
    p = H.parse(gzip.open(IDESEP / "quebradas-20261218.json.gz").read(), f.url, "arcgis")
    titles = [i["title"] for i in p.items]
    assert [t.split("nivel ")[1][0] for t in titles] == ["4", "3", "2"]
    assert titles[0].endswith("167 quebradas en 23 distritos de Tumbes, Piura, Amazonas, Tacna y Loreto")
    _check_top_quebradas(p.items[0])


def _check_top_quebradas(top: dict) -> None:
    assert top["published"] == "2026-12-18T17:00:00Z"
    assert top["areas"][0] == {"code": "240105", "name": "San Jacinto", "n": 30}
    assert "cql_filter=nivel%3D%27Nivel%204%27%20AND%20fecha%3D%272026-12-18%27" in top["link"]


def test_geoserver_error_page_is_a_read_error_not_an_empty_layer():
    body = (b'<?xml version="1.0" ?><ServiceExceptionReport><ServiceException code="InvalidParameterValue">'
            b"Unknown type</ServiceException></ServiceExceptionReport>")
    with pytest.raises(Exception, match="(?i)servicio|geoserver|exception"):
        H.parse(body, N.FEED_BY_ID["senamhi-quebradas"].url, "arcgis")


def test_layer_falls_back_to_geosinpad_and_records_the_primary_failure():
    f = N.FEED_BY_ID["senamhi-quebradas"]
    alt = next(u for u in f.alt if "geosinpad" in u)
    body = (FIX / f.fixture).read_bytes()

    def fetch(url):
        return (200, body, "application/json", "") if url == alt else (None, b"", "", "ConnectTimeout: timed out")

    st, found, _ = N._read_feed(f, fetch, datetime(2026, 10, 21, 3, 30, tzinfo=timezone.utc))
    assert st["ok"] and found and st["primaryUrl"] == f.url and st["primaryError"] == "ConnectTimeout: timed out"

    def down(url):
        return None, b"", "", "ConnectTimeout: timed out"

    st, found, _ = N._read_feed(f, down, datetime(2026, 10, 21, 3, 30, tzinfo=timezone.utc))
    assert not st["ok"] and not found and st["altErrors"][0]["url"] == alt


# ---------------------------------------------------------------------------
# Mapa gris: lo que ve quien abre el sitio
# ---------------------------------------------------------------------------
def _live(n_grey: int, n_ok: int) -> list[dict]:
    grey = [{"kind": "pronostico", "phaseAtPublication": "vigente", "levelStatus": {"code": "pendiente"}}] * n_grey
    ok = [{"kind": "pronostico", "phaseAtPublication": "proxima", "severity": {"rank": 1}}] * n_ok
    return grey + ok


class _Log:
    def __init__(self):
        self.events = []

    def add(self, level, source, stage, code, msg):
        self.events.append((level, code, msg))


@pytest.mark.parametrize("grey,ok,fires", [(2, 2, True), (2, 3, False), (3, 0, False), (4, 0, True), (1, 7, False)])
def test_grey_map_warning_from_half_of_at_least_four(grey, ok, fires):
    log = _Log()
    sourcefeed.audit_grey_map({"groups": [{"id": "alertas", "items": _live(grey, ok)}]}, log)
    assert bool(log.events) is fires
    if fires:
        assert log.events[0][1] == "alert-map-grey" and f"{grey} de {grey + ok}" in log.events[0][2]


def test_zones_count_as_colour_and_past_or_reports_do_not_count():
    zoned = {"kind": "pronostico", "phaseAtPublication": "vigente", "levelStatus": {"code": "multinivel"},
             "detail": {"zones": [{"levels": {"2": ["150101"]}}]}}
    past = {"kind": "pronostico", "phaseAtPublication": "vencida"}
    report = {"kind": "reporte", "phaseAtPublication": "vigente"}
    assert sourcefeed.grey_map([zoned, past, report]) == (0, 1, {})
    assert sourcefeed.grey_map(_live(3, 1))[2] == {"pendiente": 3}


# ---------------------------------------------------------------------------
# Boletín: cada departamento con el nivel de las zonas allí
# ---------------------------------------------------------------------------
def test_bulletin_ranks_each_department_by_its_zones_and_names_the_top_provinces():
    now = datetime(2026, 12, 18, 20, tzinfo=timezone.utc)
    it = {"id": "a", "kind": "pronostico", "institution": "SENAMHI", "hazards": ["lluvias"], "date": "2026-12-17T03:00:00Z",
          "title": "Aviso meteorológico N° 522 del SENAMHI: precipitaciones en la costa norte",
          "valid": {"from": "2026-12-18T05:00:00Z", "until": "2026-12-20T04:59:59Z"},
          "severity": {"rank": 3, "label": "Nivel 4"}, "geo": {"places": [{"code": "15", "level": "departamento"}]},
          "detail": {"zones": [{"until": "2026-12-19T04:59:59Z", "levels": {"3": ["200101"], "1": ["120101", "120201"]}}]}}
    feed = {"groups": [{"id": "alertas", "items": [it]}]}
    evs, _, _ = events(feed, now)
    (ev,) = evs
    assert ev["deps"] == ["12", "20"]  # Lima (del texto) no: no está en sus zonas
    assert ev["depRanks"] == {"12": 1, "20": 3}
    _check_segments(evs)
    # Pasado el día de las zonas, el aviso vuelve a pintarse con su propio nivel en los lugares de su texto.
    evs2, _, _ = events(feed, datetime(2026, 12, 19, 12, tzinfo=timezone.utc))
    assert evs2[0]["deps"] == ["15"]
    assert evs2[0]["depRanks"] == {}


def _check_segments(evs: list[dict]) -> None:
    rows = {r["code"]: r for r in segments(evs, [], None)}
    assert rows["20"]["rank"] == 3 and rows["12"]["rank"] == 1 and rows["15"]["rank"] == -1
    assert rows["12"]["places"] == ["Huancayo", "Concepción"]
    assert rows["20"]["places"] == ["Piura"]


def test_a_later_map_that_does_not_answer_invalidates_the_aviso():
    # El mapa 1 responde y el 2 no: con solo el primer día se perdería un nivel más alto de los siguientes.
    served = _get({(528, 1): _map(528)})
    a = _coen(528, "2026-12-19T05:00:00Z", "2026-12-20T04:59:59Z")
    res = S.apply([a], lambda url: None if "qry:528_2_2026&" in url else served(url))
    assert res["skipped"] == 1
    assert "mapa 2" in res["problems"][0]
    assert "severity" not in a
