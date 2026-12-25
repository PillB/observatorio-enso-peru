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

import httpx
import pytest

from conftest import FIX, ROOT
from enso import hazardparse as H
from enso import news as N
from enso import observatory
from enso import senamhi_idesep as S
from enso import sourcefeed
from enso import zonas as Z
from enso.boletin import email_text, events, segments, tile_map
from enso.corroboracion import TABLE
from enso.observatory import EventLog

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
    assert res == {"read": 1, "skipped": 0, "problems": [], "failed": False, "unread": [], "newFen": []}
    assert a["severity"]["label"] == "Nivel 2" and a["severity"]["rank"] == 1 and "levelStatus" not in a
    (day,) = a["detail"]["zones"]
    assert day["map"] == 1 and day["from"] == "2026-12-19T05:00:00Z" and set(day["levels"]) == {"1"}
    assert {PROV[c[:4]] for c in day["levels"]["1"]} == SENAMHI_528_M1


def test_the_maps_keep_the_phenomenon_they_speak_of():
    """Con el código (2, lluvia) el boletín sabe de qué peligro hablan los mapas (``corroboracion``)."""
    a = _coen(528, "2026-12-19T05:00:00Z", "2026-12-20T04:59:59Z")
    S.apply([a], _get({(528, 1): _map(528)}))
    assert [z["fen"] for z in a["detail"]["zones"]] == ["2"]


@pytest.mark.parametrize("sent, kept, new", [("02", "2", []), ("10", "10", []), ("7", "7", []), ("77", "77", ["77"]), (None, "", [])])
def test_a_phenomenon_code_is_read_with_or_without_its_zero_and_a_new_one_is_logged(monkeypatch, sent, kept, new):
    """El GeoServer escribe el mismo fenómeno «1» y «01» (avisos N° 163 y N° 271 de 2026): con el cero, el boletín creía que los
    mapas no hablaban de lluvias. Un código que nadie conoce se anota; el friaje (7) no."""
    data = _map(528)
    for f in data["features"]:
        f["properties"]["cod_fen"] = sent
    a = _coen(528, "2026-12-19T05:00:00Z", "2026-12-20T04:59:59Z")
    monkeypatch.setattr(observatory, "_idesep_get", lambda fetcher: _get({(528, 1): data}))
    log = EventLog()
    observatory.zone_levels({"groups": [{"id": "alertas", "items": [a]}]}, object(), log)
    assert [z["fen"] for z in a["detail"]["zones"]] == [kept]
    said = [e for e in log.events if e.code == "idesep-fen-vocab"]
    assert bool(said) is bool(new) and all(c in said[0].message for c in new)


def test_what_the_server_sends_cannot_add_lines_to_the_log(monkeypatch):
    """Un código o un nivel que nadie conoce va al registro, y de ahí a un issue: solo letras, cifras y guiones, y corto."""
    data = _map(528)
    for f in data["features"]:
        f["properties"].update(cod_fen="9\n::error::@alguien " + "x" * 50, nivel="Nivel <b>\n9")
    monkeypatch.setattr(observatory, "_idesep_get", lambda fetcher: _get({(528, 1): data}))
    log = EventLog()
    observatory.zone_levels({"groups": [{"id": "alertas", "items": [_coen(528, "2026-12-19T05:00:00Z", "2026-12-20T04:59:59Z")]}]}, object(), log)
    said = {e.code: e.message for e in log.events}
    assert "cod_fen 9???error???alguien )" in said["idesep-fen-vocab"].replace("alguien x)", "alguien )")
    assert "«Nivel 4»: Nivel ?b??9." in said["idesep-level-vocab"]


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


SOME_MAPS = "los mapas de algún aviso del SENAMHI"


@pytest.mark.parametrize("get, unread", [
    (lambda url: _get({(528, 1): _map(528)})(url), [TABLE]),
    (lambda url: None, [TABLE, SOME_MAPS]),
    (lambda url: _get({})(url), [TABLE]),
    (lambda url: url.no_existe, [TABLE, SOME_MAPS]),
], ids=["los-leyó", "no-respondió", "respondió-que-aún-no-hay", "falló-el-programa"])
def test_the_feed_says_that_the_table_or_the_maps_were_not_read(monkeypatch, get, unread):
    """Sin eso, la nota «leído en un solo canal» no podría decir que faltó leer los que dan el nivel. Un aviso que todavía no
    tiene mapas no es una falla de lectura."""
    feed = sourcefeed.build({}, {}, None, {}, news_items=[], now=datetime(2026, 12, 19, 18, tzinfo=timezone.utc),
                            feed_status=[{"id": "senamhi-telegram", "ok": True}])
    group = next(g for g in feed["groups"] if g["id"] == "alertas")
    group["items"] = [_coen(528, "2026-12-19T05:00:00Z", "2026-12-20T04:59:59Z")]
    monkeypatch.setattr(observatory, "_idesep_get", lambda fetcher: get)
    observatory.zone_levels(feed, object(), EventLog())
    assert group["unread"] == unread


def test_a_map_that_failed_is_not_lost_behind_six_warnings_without_maps():
    """El resumen guarda seis causas: que falte leer uno no se puede deducir de ellas."""
    days = ("2026-12-19T05:00:00Z", "2026-12-20T04:59:59Z")
    without = [_coen(n, *days) for n in range(501, 508)]
    good = _get({})
    assert S.apply(without, good)["failed"] is False
    def broken(url):
        return b"<html>" if "qry:522_" in url else good(url)

    res = S.apply([*without, _coen(522, *days)], broken)
    assert res["failed"] is True and len(res["problems"]) == 6 and not any("522" in p for p in res["problems"])
    assert S.apply([_coen(522, *days), *without], broken)["failed"] is True, "que los siguientes respondan no lo arregla"


def test_a_map_whose_outline_cannot_be_read_counts_as_a_failure():
    """Se leyó el nivel y no dónde rige: el boletín tiene que decir que faltó."""
    served, asked = _get({(528, 1): _map(528)}), []

    def no_outline(url):
        asked.append(url)
        return served(url) if len(asked) < 3 else None  # los datos del mapa 1, que no hay mapa 2, y su contorno
    a = _coen(528, "2026-12-19T05:00:00Z", "2026-12-20T04:59:59Z")
    res = S.apply([a], no_outline)
    assert res["failed"] is True and a["severity"]["label"] == "Nivel 2" and "detail" not in a and "geometría" in res["problems"][0]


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


def test_idesep_fire_danger_layer_is_read_like_the_geosinpad_layer():
    """GEOSINPAD dejó de responder desde Actions el 17-12-2026 (#198); el mismo índice FWI del día está en la capa «FWI
    actual» del GeoServer del SENAMHI (rango, intensidad, fecha), que se pide sin el nivel bajo. Archivo del
    21-12-2026 con los polígonos recortados a los 6 mayores de cada nivel."""
    from enso import severity as S

    f = N.FEED_BY_ID["senamhi-incendios"]
    assert "idesep.senamhi.gob.pe/geoserver" in f.url and "intensidad%3C%3E%27BAJO%27" in f.url
    assert "geosinpad" in " ".join(f.alt)
    p = H.parse(gzip.open(IDESEP / "fwi-actual-20261221.json.gz").read(), f.url, "arcgis")
    now = datetime(2026, 12, 21, 18, 0, tzinfo=timezone.utc)
    labels = [S.assess(f.id, i["title"], i["summary"], i["published"], now)["severity"]["label"] for i in p.items]
    assert labels == ["Peligro muy alto", "Peligro moderado", "Peligro extremo", "Peligro alto"]
    assert {i["published"] for i in p.items} == {"2026-12-21T17:00:00Z"}
    assert p.items[2]["title"] == "SENAMHI · peligro extremo de incendios forestales (índice FWI > 97): Arequipa"
    assert "cql_filter=intensidad%3D%27EXTREMO%27%20AND%20fecha%3D%272026-12-21%27" in p.items[2]["link"]


def test_fire_danger_layer_fits_the_size_the_feed_allows():
    """La capa completa sin el nivel bajo pesó 5,99 MB el 21-12-2026: más que el tope de un feed (5 MB)."""
    from enso.feedparse import MAX_FEED_BYTES, FeedError, parse

    f = N.FEED_BY_ID["senamhi-incendios"]
    body = gzip.open(IDESEP / "fwi-actual-20261221.json.gz").read()
    big = body[:-1] + b" " * (5_985_042 - len(body)) + body[-1:]
    with pytest.raises(FeedError, match="demasiado grande"):
        parse(big, f.url, adapter="arcgis", max_bytes=MAX_FEED_BYTES)
    assert len(parse(big, f.url, adapter="arcgis", max_bytes=f.max_bytes).items) == 4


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


def _two_day_aviso() -> dict:
    """Aviso N° 526 como el del 18-12-2026: Lambayeque (Chiclayo) naranja el 18 y rojo el 19; Piura solo el 19."""
    return {"id": "l", "kind": "pronostico", "institution": "SENAMHI", "hazards": ["lluvias"], "date": "2026-12-17T03:00:00Z",
            "title": "Aviso meteorológico N° 526 del SENAMHI: lluvias en la costa norte",
            "valid": {"from": "2026-12-18T05:00:00Z", "until": "2026-12-20T04:59:59Z"}, "severity": {"rank": 3, "label": "Nivel 4"},
            "detail": {"zones": [
                {"from": "2026-12-18T05:00:00Z", "until": "2026-12-19T04:59:59Z", "levels": {"2": ["140101"], "1": ["140201"]}},
                {"from": "2026-12-19T05:00:00Z", "until": "2026-12-20T04:59:59Z", "levels": {"3": ["140101"], "1": ["200101"]}}]}}


def test_bulletin_paints_todays_level_and_carries_a_higher_one_coming_later():
    feed = {"groups": [{"id": "alertas", "items": [_two_day_aviso()]}]}
    # Un segundo antes de la medianoche de Lima del 18 al 19: aún es el 18.
    rows = {r["code"]: r for r in segments(events(feed, datetime(2026, 12, 19, 4, 59, 58, tzinfo=timezone.utc))[0], [], None)}
    lam, piu = rows["14"], rows["20"]
    assert (lam["rank"], lam["now"], lam["rankLater"], lam["labelLater"]) == (2, True, 3, "Rojo")
    assert lam["places"] == ["Chiclayo"]  # la provincia naranja hoy; Ferreñafe solo es amarilla
    # Piura: nada hoy, amarillo mañana: próximo, desde el inicio de su día en las zonas (no el del aviso, ya vigente).
    assert (piu["rank"], piu["now"], piu["rankLater"], piu["since"]) == (1, False, 0, "2026-12-19T05:00:00+00:00")
    # Al empezar el 19 Lambayeque ya es rojo, sin «luego».
    rows = {r["code"]: r for r in segments(events(feed, datetime(2026, 12, 19, 5, tzinfo=timezone.utc))[0], [], None)}
    assert (rows["14"]["rank"], rows["14"]["now"], rows["14"]["rankLater"]) == (3, True, 0)
    assert (rows["20"]["rank"], rows["20"]["now"]) == (1, True)



def test_bulletin_email_says_luego_and_marks_the_tile():
    feed = {"groups": [{"id": "alertas", "items": [_two_day_aviso()]}]}
    segs = segments(events(feed, datetime(2026, 12, 18, 20, tzinfo=timezone.utc))[0], [], None)
    for i, r in enumerate(segs, 1):
        r["position"] = i
    tiles = tile_map(segs)
    assert 'title="Lambayeque: Naranja, luego Rojo"' in tiles and "&uarr;" in tiles
    doc = {"edition": 1, "cutoff": "2026-12-18T20:00:00Z", "headline": [], "segments": segs}
    assert "Lambayeque — Naranja, luego Rojo —" in email_text(doc, "https://x.pe")


def test_split_levels_parts_started_and_coming_days_and_a_zone_without_start_is_today():
    it = _two_day_aviso()
    today, later = Z.split_levels(it, datetime(2026, 12, 18, 20, tzinfo=timezone.utc))
    assert today == {"140101": 2, "140201": 1} and later == {"140101": 3, "200101": 1}
    assert Z.later_starts(it, datetime(2026, 12, 18, 20, tzinfo=timezone.utc)) == {"14": "2026-12-19T05:00:00Z", "20": "2026-12-19T05:00:00Z"}
    it["detail"]["zones"][1].pop("from")
    assert Z.split_levels(it, datetime(2026, 12, 18, 20, tzinfo=timezone.utc))[1] == {}


def test_a_later_map_that_does_not_answer_invalidates_the_aviso():
    # El mapa 1 responde y el 2 no: con solo el primer día se perdería un nivel más alto de los siguientes.
    served = _get({(528, 1): _map(528)})
    a = _coen(528, "2026-12-19T05:00:00Z", "2026-12-20T04:59:59Z")
    res = S.apply([a], lambda url: None if "qry:528_2_2026&" in url else served(url))
    assert res["skipped"] == 1
    assert "mapa 2" in res["problems"][0]
    assert "severity" not in a


# ---------------------------------------------------------------------------
# Revisión del 18-12-2026 (los 4 avisos que seguían grises)
# ---------------------------------------------------------------------------
def _meta_server(avisos: dict, calls: list | None = None):
    """GeoServer de mentira: ``avisos`` {número: (fen, [(inicio, fin, nivel), …])}, un mapa por día. Lo que no está
    responde vacío, como el real con un número que no existe."""
    import re

    def get(url):
        if calls is not None:
            calls.append(url)
        num, k = map(int, re.search(r"qry:(\d+)_(\d+)_2026", url).groups())
        fen, days = avisos.get(num, ("", []))
        if k > len(days):
            return b'{"type":"FeatureCollection","totalFeatures":0,"features":[]}'
        a, b, lvl = days[k - 1]
        props = {"nro_aviso": num, "nro_mapa": k, "nivel": lvl, "fech_ini": a, "fech_fin": b, "cod_fen": fen}
        return json.dumps({"type": "FeatureCollection", "features": [{"properties": props, "geometry": None}]}).encode()
    return get


D18, D19, D20 = (("2026-12-18T05:00:00Z", "2026-12-19T04:59:59Z"), ("2026-12-19T05:00:00Z", "2026-12-20T04:59:59Z"),
                 ("2026-12-20T05:00:00Z", "2026-12-21T04:59:59Z"))
# Lo que publica el SENAMHI (observatorio.senamhi.gob.pe, 18-12-2026): 522 precipitaciones 18-20, Extrema; 523 llovizna
# en la costa sur 18-20, Fuerte (Nivel 3); 524 viento 19-21.
SERVER = {522: ("1", [(*D18, "Nivel 4"), (*D19, "Nivel 4"), (*D20, "Nivel 3")]),
          523: ("3", [(*D18, "Nivel 3"), (*D19, "Nivel 3"), (*D20, "Nivel 2")]),
          524: ("10", [(*D19, "Nivel 2")])}


def _tg(title: str, until: str = "2026-12-21T04:59:00Z") -> dict:
    return {"id": "tg", "source": "news-senamhi-telegram", "kind": "pronostico", "phaseAtPublication": "vigente",
            "title": title, "valid": {"from": "2026-12-18T05:00:00Z", "until": until},
            "levelStatus": {"code": "pendiente"}}


def test_telegram_aviso_without_coen_bulletin_finds_its_number_by_dates_and_phenomenon():
    # Dos avisos (522 y 523) tienen las mismas fechas: decide el fenómeno que nombra el titular.
    coen = _coen(524, *D19)
    tg = _tg("Aviso del SENAMHI: del 18 al 20 de diciembre, se prevén lloviznas en la costa sur.")
    res = S.apply([coen, tg], _meta_server(SERVER))
    assert res["read"] == 2
    assert tg["severity"]["label"] == "Nivel 3"
    assert "N° 523-2026" in tg["severity"]["basis"]


def test_telegram_aviso_stays_pending_when_two_avisos_fit_or_none_does():
    coen = _coen(524, *D19)
    # Fenómenos sin palabra conocida (no descartan): 522 y 523 caben los dos, ninguno se elige.
    unknown = {n: ("99", days) for n, (_, days) in SERVER.items()}
    vague = _tg("Aviso del SENAMHI: del 18 al 20 de diciembre, se espera mal tiempo.")
    other = _tg("Aviso del SENAMHI: del 18 al 20 de diciembre, se prevén lloviznas.", until="2026-12-22T04:59:00Z")
    S.apply([coen, vague], _meta_server(unknown))
    S.apply([coen, other], _meta_server(SERVER))      # otro último día: ninguno
    assert "severity" not in vague
    assert "severity" not in other


def test_a_server_that_stops_answering_is_not_asked_again_in_the_run():
    calls: list[str] = []
    tg = _tg("Aviso del SENAMHI: del 18 al 20 de diciembre, se prevén lloviznas.")
    res = S.apply([_coen(522, *D18), _coen(524, *D19), tg], lambda u: calls.append(u))
    assert len(calls) == 1          # sin esto: un pedido por aviso y ~20 de la búsqueda, cada uno con su tiempo límite
    assert res["skipped"] == 2


def _fetcher(answer, monkeypatch):
    """El ``Fetcher`` del sitio, sin red ni esperas: ``answer(url)`` da la respuesta o lanza el error de httpx."""
    from enso import fetch

    monkeypatch.setattr(fetch.time, "sleep", lambda s: None)
    f = fetch.Fetcher(polite_delay=0)
    f.client = httpx.Client(transport=httpx.MockTransport(lambda req: answer(str(req.url))))
    return f


def _timeout(url):
    raise httpx.ConnectTimeout("sin respuesta")


XML = "<ServiceExceptionReport><ServiceException>viewparams</ServiceException></ServiceExceptionReport>"
#: Lo que un GeoServer en pie puede contestar a un mapa que no puede dar: cada caso es solo de ese mapa.
ANSWERED = {"excepción de GeoServer en XML": lambda u: httpx.Response(200, text=XML, headers={"content-type": "text/xml"}),
            "404": lambda u: httpx.Response(404, text="no existe"),
            "JSON sin filas legibles": lambda u: httpx.Response(200, json={"type": "FeatureCollection", "features": [{}]})}
NOT_ANSWERED = {"tiempo agotado": _timeout, "503": lambda u: httpx.Response(503), "429": lambda u: httpx.Response(429)}


def _run_with_bad_522(bad, monkeypatch) -> tuple[dict, dict, dict]:
    """Dos avisos: el mapa del 522 contesta ``bad`` y el del 528 es la captura real."""
    from enso.observatory import _idesep_get

    good = _get({(528, 1): _map(528)})

    def answer(url):
        return bad(url) if "qry:522_" in url else httpx.Response(200, content=good(url),
                                                                headers={"content-type": "application/json"})
    a522, a528 = _coen(522, *D18), _coen(528, *D19)
    return S.apply([a522, a528], _idesep_get(_fetcher(answer, monkeypatch))), a522, a528


@pytest.mark.parametrize("bad", ANSWERED.values(), ids=ANSWERED)
def test_an_unreadable_map_does_not_stop_the_other_avisos(bad, monkeypatch):
    # 24-12-2026: un solo mapa ilegible marcaba caído al servidor y todos los avisos siguientes quedaban sin nivel.
    res, a522, a528 = _run_with_bad_522(bad, monkeypatch)
    assert (res["read"], res["skipped"]) == (1, 1)
    assert a528["severity"]["label"] == "Nivel 2" and "severity" not in a522
    (why,) = res["problems"]
    assert "aviso 522-2026" in why and "no se pueden leer" in why and "no respondió" not in why


@pytest.mark.parametrize("bad", NOT_ANSWERED.values(), ids=NOT_ANSWERED)
def test_a_server_that_does_not_answer_stops_the_run_of_requests(bad, monkeypatch):
    res, _, a528 = _run_with_bad_522(bad, monkeypatch)
    assert (res["read"], res["skipped"]) == (0, 2) and "severity" not in a528
    assert "no respondió" in res["problems"][0]


def test_duplicate_bulletin_borrows_dates_and_uses_only_the_layer_of_its_first_day():
    dup = _bulletin(valid=None)
    old = _bulletin(valid={"from": "2026-12-17T18:00:00Z", "until": "2026-12-18T18:00:00Z"}, title=dup["title"].replace("252", "251"))
    assert S.fill_bulletin_dates([dup, _bulletin()]) == 1
    assert dup["valid"]["from"] == "2026-12-18T17:00:00Z"
    # El boletín que empieza el 17 no toma la capa del 18 (es el aviso siguiente), aunque su vigencia llegue al 18.
    assert S.short_term([old, _layer(3, ["240105"])]) == 0
    assert "detail" not in old


def test_avisos_without_a_scale_by_design_are_not_a_grey_map_fault():
    wave = {"kind": "pronostico", "phaseAtPublication": "vigente", "levelStatus": {"code": "sin-escala"}}
    assert sourcefeed.grey_map([wave] * 3 + _live(1, 0)) == (1, 4, {"pendiente": 1})
