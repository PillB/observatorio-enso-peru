"""Avisos del SENAMHI que ya tienen mapas y que la lista copiada anoche no trae (enso.avisos_mapas).

La lista es la real del 24-12-2026 a las 22:58 (Lima), con los avisos 530 a 538. Los mapas son los reales del 522 y del 528 con
el número, los días y la fecha de emisión cambiados: del 535 al 538 no hay una captura. Donde las zonas no importan, su dibujo
es un cuadrado en Piura, que se mide en un instante."""

from __future__ import annotations

import copy
import inspect
import json
from dataclasses import replace
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

import pytest

from enso import avisos_mapas as M
from enso import boletin as B
from enso import observatory as O
from enso import senamhi_idesep as I
from enso import sourcefeed as SF
from enso.senamhi_avisos import Shape, Table
from test_avisos_directos import NOW, PDF_533, _direct, _message, _table
from test_idesep import _map

SQUARE = {"type": "Polygon", "coordinates": [[[-80.7, -5.3], [-80.3, -5.3], [-80.3, -4.9], [-80.7, -4.9], [-80.7, -5.3]]]}
EMPTY = b'{"type":"FeatureCollection","totalFeatures":0,"features":[]}'


def _maps(num: int, first: int, days: int, like: int = 522, year: int = 2026, real: bool = False, **props) -> dict[str, dict]:
    """Los ``days`` mapas del aviso ``num`` desde el ``first`` de diciembre, con los niveles del aviso ``like`` (y sus zonas, si
    ``real``)."""
    out = {}
    for k in range(1, days + 1):
        data = copy.deepcopy(_map(like))
        start = datetime(2026, 12, 1, 5, tzinfo=timezone.utc) + timedelta(days=first + k - 2)
        for f in data["features"]:
            f["geometry"] = f["geometry"] if real else SQUARE
            f["properties"].update({"nro_aviso": num, "nro_mapa": k, "fecha_emi": "2026-12-25Z", "fech_ini": f"{start:%Y-%m-%dT%H:%M:%SZ}",
                                    "fech_fin": f"{start + timedelta(days=1, seconds=-1):%Y-%m-%dT%H:%M:%SZ}", **props})
        out[f"qry:{num}_{k}_{year}&"] = data
    return out


def _server(*served: dict[str, dict], asked: list | None = None, down_at: str = "nunca"):
    known = {k: json.dumps(v).encode() for s in served for k, v in s.items()}

    def get(url: str):
        if asked is not None:
            asked.append(url.split("viewparams=qry:")[1].split("&")[0])
        return None if down_at in url else next((body for key, body in known.items() if key in url), EMPTY)
    return get


def _last_night(upto: int = 534) -> Table:
    """La lista real, como si la copia fuera de antes de los avisos que siguen a ``upto``."""
    return Table([a for a in _table().avisos if a.num <= upto])


class _Prev:
    def __init__(self, feed=None):
        self.feed, self.asked = feed, 0

    def get(self, name, carry=False):
        self.asked += 1
        return self.feed if name == "feed.json" else None


def _run(table, get, messages=(), prev=None, now=NOW, before=None):
    rows, log = SF.alerts(list(messages), now, table, before), O.EventLog()
    I.apply(rows, get, O._new_on_maps(table, now, prev or _Prev(), log), now)
    return rows, log


def _new(rows: list[dict]) -> dict[int, dict]:
    return {n: r for n, r in _direct(rows).items() if r.get("fromMaps")}


def test_a_red_warning_issued_after_last_nights_list_is_on_the_site():
    rows, log = _run(_last_night(), _server(_maps(535, 26, 3), _maps(536, 27, 1, like=528)))
    new = _new(rows)
    assert {n: (r["severity"]["label"], r["phaseAtPublication"]) for n, r in new.items()} == {535: ("Rojo", "proxima"), 536: ("Amarillo", "proxima")}
    dates = [SF._instant(r["date"]) for r in rows]
    assert dates == sorted(dates, reverse=True)
    assert [e.code for e in log.events] == ["aviso-from-maps"] and "N° 535 (Rojo), N° 536 (Amarillo)" in log.events[0].message
    assert {r["date"] for r in new.values()} == {"2026-12-25T05:00:00+00:00"}  # la emisión, aunque uno empiece el 27


def test_the_entry_says_what_the_maps_say_and_that_it_came_from_them():
    red = _new(_run(_last_night(), _server(_maps(535, 26, 3)))[0])[535]
    assert (red["valid"]["from"], red["valid"]["until"]) == ("2026-12-26T05:00:00Z", "2026-12-29T04:59:59Z")
    assert red["title"] == "Aviso meteorológico N° 535 del SENAMHI: precipitaciones" and red["hazards"] == ["lluvias"]
    assert len(red["detail"]["zones"]) == 3 and "channel" not in red
    assert all("mapas" in t for t in (red["text"], red["severity"]["basis"], red["valid"]["basis"]))


def test_the_new_warning_reaches_the_bulletin_with_its_departments():
    rows, _ = _run(_last_night(), _server(_maps(535, 25, 1, real=True)))
    SF.places_from_zones(rows, NOW)
    events = {e["key"][-3:]: e for e in B.events({"groups": [{"id": "alertas", "items": rows}]}, NOW)[0]}
    assert "535" in events
    assert {"Piura", "Tumbes"} <= {p["name"] for p in _new(rows)[535]["geo"]["places"]}


def test_when_the_list_brings_it_the_warning_of_the_list_is_the_only_one():
    rows, log = _run(_table(), _server(_maps(537, 26, 3)))
    assert not _new(rows) and not log.events and len(rows) == len(_direct(rows)) == 9


def test_with_a_list_up_to_date_it_only_asks_for_the_next_three_numbers():
    asked = []
    _run(_table(), _server(asked=asked), [])
    assert [q for q in asked if q.split("_")[0] > "538"] == ["539_1_2026", "540_1_2026", "541_1_2026"]


def test_a_number_that_senamhi_skipped_does_not_hide_the_next_one():
    rows, _ = _run(_last_night(), _server(_maps(537, 26, 1)))
    assert set(_new(rows)) == {537}


@pytest.mark.parametrize("message", [
    {}, {"feed": "senamhi-telegram", "title": "Aviso del SENAMHI: del 26 al 28 de diciembre, se prevén precipitaciones en la costa centro y sur",
         "summary": "Detalle en su sitio."},
])
def test_a_warning_that_a_message_already_brings_is_not_repeated(message):
    """El mensaje trae el título y los mapas le dan el nivel: vale más que la entrada sin título."""
    msg = {**_message(), "feed": "indeci-coen", "title": "Aviso meteorológico N° 537 del SENAMHI: precipitaciones en la costa centro y sur "
           "(vigencia: del 26 al 28 de diciembre)", **message}
    rows, _ = _run(_last_night(), _server(_maps(537, 26, 3)), [msg])
    assert not _new(rows) and [r["severity"]["label"] for r in rows if r["source"] != SF.DIRECT] == ["Nivel 4"]


def test_a_message_that_says_the_warning_ended_does_not_hide_its_new_days():
    msg = {**_message(at="2026-12-23T12:00:00+00:00"), "feed": "indeci-coen",
           "title": "Aviso meteorológico N° 535 del SENAMHI: lluvia (vigencia: del 22 al 23 de diciembre)"}
    assert set(_new(_run(_last_night(), _server(_maps(535, 22, 6)), [msg])[0])) == {535}


def test_a_warning_that_ended_or_has_no_warning_level_is_not_published():
    rows, _ = _run(_last_night(), _server(_maps(535, 20, 2), _maps(536, 26, 1, nivel="Nivel 1"), _maps(537, 26, 1, fech_ini=None)))
    assert not _new(rows)


@pytest.mark.parametrize("odd", [
    {"fech_fin": "2026-12-20T04:59:59Z"}, {"fech_ini": "0001-01-01T00:00:00Z"}, {"fech_fin": "9999-12-31T23:59:59Z"},
    {"fech_ini": "2020-12-26T05:00:00Z", "fech_fin": "2020-12-27T05:00:00Z"}, {"cod_fen": ["1"]}, {"fecha_emi": 20261225},
    {"fecha_emi": "0001-01-01Z"}, {"nivel": None},
])
def test_an_odd_answer_never_touches_the_other_warnings(odd):
    """Una fecha imposible en el 535 dejaba sin zonas a todos los avisos de la lista."""
    rows, log = _run(_last_night(), _server(_maps(534, 24, 4), _maps(535, 26, 1, **odd), _maps(536, 26, 1)))
    assert _direct(rows)[534]["detail"]["zones"] and 536 in _new(rows)
    assert "aviso-from-maps-failed" not in [e.code for e in log.events]


def test_if_the_search_breaks_the_listed_warnings_stay_as_they_were(monkeypatch):
    monkeypatch.setattr(M, "add", lambda *a: 1 / 0)
    rows, log = _run(_last_night(), _server(_maps(534, 24, 4)))
    assert _direct(rows)[534]["detail"]["zones"] and [e.code for e in log.events] == ["aviso-from-maps-failed"]


@pytest.mark.parametrize("fen,hazards", [("1", ["lluvias"]), ("2", ["lluvias"]), ("3", []), ("5", []), ("10", ["viento"]), ("77", [])])
def test_only_rain_is_announced_as_rain(fen, hazards):
    """Un aviso rojo de viento salía en el Boletín como «lluvias en curso», y al llegar la lista «bajaba a sin avisos»."""
    row = _new(_run(_last_night(), _server(_maps(535, 26, 1, cod_fen=fen)))[0])[535]
    assert (row["hazards"], B.is_fen(row)) == (hazards, bool(hazards and hazards[0] == "lluvias"))


@pytest.mark.parametrize("title,hazards", [
    ("LLOVIZNA EN LA COSTA CENTRO Y SUR", []), ("LLUVIA Y LLOVIZNA EN LA COSTA", ["lluvias"]), ("TORMENTAS EN LA SIERRA", ["emergencia"]),
])
def test_a_listed_drizzle_is_not_rain_either(title, hazards):
    a = replace(next(x for x in _table().avisos if x.num == 537), title=title)
    assert _direct(SF.direct_avisos(Table([a]), NOW))[537]["hazards"] == hazards


def test_a_bulletin_without_dates_goes_inside_the_warning_of_the_maps():
    msg = {**_message(), "feed": "indeci-coen", "title": "Aviso meteorológico N° 535 del SENAMHI: precipitaciones en la costa norte", "summary": ""}
    rows, _ = _run(_last_night(), _server(_maps(535, 25, 3)), [msg])
    assert _new(rows)[535]["severity"]["label"] == "Rojo" and [c["title"] for c in _new(rows)[535]["copies"]] == [msg["title"]]
    assert all(r["source"] == SF.DIRECT for r in rows)


def test_without_the_list_a_kept_warning_is_read_again():
    """El aviso conservado era amarillo hasta el 26 y sus mapas ya son rojos hasta el 28."""
    first, _ = _run(_last_night(), _server(_maps(535, 26, 1, like=528)))
    before = {"groups": [{"id": "alertas", "items": first}]}
    rows, _ = _run(None, _server(_maps(535, 26, 3)), before=before)
    assert (_new(rows)[535]["severity"]["label"], _new(rows)[535]["valid"]["until"]) == ("Rojo", "2026-12-29T04:59:59Z")
    only = {"groups": [{"id": "alertas", "items": list(_new(first).values())}]}
    assert set(_new(_run(None, _server(down_at="qry:"), before=only)[0])) == {535}
    assert not _new(_run(None, _server(), before=only)[0])


def test_the_copy_of_the_list_is_not_given_as_its_source():
    row = dict(_new(_run(_last_night(), _server(_maps(535, 26, 1)))[0])[535])
    O._link_table_copy(row, "archive/sources/x.json")
    assert "archive" not in row and "basisArchive" not in row["severity"]


def test_an_unknown_phenomenon_says_it_has_no_title_yet():
    rows, _ = _run(_last_night(), _server(_maps(535, 26, 1, cod_fen="77", fecha_emi=None)))
    assert _new(rows)[535]["title"].endswith("aviso sin título todavía") and _new(rows)[535]["date"].startswith("2026-12-25")


def test_if_the_server_fails_the_ones_of_the_last_publication_stay():
    """Un aviso rojo no desaparece porque el GeoServer falle una hora."""
    first, _ = _run(_last_night(), _server(_maps(535, 26, 3)))
    before = {"groups": [{"id": "alertas", "items": first}]}
    rows, log = _run(_last_night(), _server(down_at="qry:"), prev=_Prev(before))
    assert _new(rows)[535]["severity"]["label"] == "Rojo" and _new(rows)[535]["detail"]["zones"]
    assert "aviso-from-maps" in [e.code for e in log.events] and len(_direct(rows)) == 6


def _unreadable(part: str, *served):
    """El servidor responde, pero lo que pide ``part`` llega como una página de error."""
    good = _server(*served)
    return lambda url: b"<ServiceExceptionReport/>" if part in url else good(url)


@pytest.mark.parametrize("part", ["qry:535_2", "propertyName=nro_aviso,nro_mapa,nivel,fecha_emi,fech_ini,fech_fin,cod_fen,pub,geom"])
def test_a_map_or_a_drawing_that_cannot_be_read_does_not_take_the_warning_or_its_places_away(part):
    maps = _maps(535, 26, 3)
    first, _ = _run(_last_night(), _server(maps))
    before = {"groups": [{"id": "alertas", "items": first}]}
    rows, _ = _run(_last_night(), _unreadable(part, maps), prev=_Prev(before))
    assert _new(rows)[535]["severity"]["label"] == "Rojo" and len(_new(rows)[535]["detail"]["zones"]) == 3


def test_a_new_warning_without_its_drawing_is_published_anyway():
    rows, _ = _run(_last_night(), _unreadable(",geom", _maps(535, 26, 3)))
    assert _new(rows)[535]["severity"]["label"] == "Rojo" and "detail" not in _new(rows)[535]


def test_what_was_kept_goes_away_when_it_should():
    first, _ = _run(_last_night(), _server(_maps(535, 26, 3)))
    before = {"groups": [{"id": "alertas", "items": first}]}
    gone, _ = _run(_last_night(), _server(), prev=(prev := _Prev(before)))
    assert not _new(gone) and prev.asked == 0
    # El servidor respondió y ya no está; la lista lo trae; terminó; o no se pudo leer la publicación anterior.
    listed, _ = _run(_table(), _server(down_at="qry:"), prev=_Prev(before))
    assert not _new(listed) and len(_direct(listed)) == 9
    late, _ = _run(_last_night(), _server(down_at="qry:"), prev=_Prev(before), now=NOW + timedelta(days=5))
    assert not _new(late)
    for unread in (None, ["no es un feed"]):
        assert not _new(_run(_last_night(), _server(down_at="qry:"), prev=_Prev(unread))[0])


def test_what_is_kept_is_only_what_nobody_else_brings():
    """Con el GeoServer caído: ni el que ya trae un mensaje, ni uno que la lista de hoy ya quitó."""
    first, _ = _run(_last_night(), _server(_maps(535, 26, 3)))
    msg = {**_message(), "feed": "indeci-coen", "title": "Aviso meteorológico N° 535 del SENAMHI: lluvia (vigencia: del 26 al 28 de diciembre)"}
    table = Table([a for a in _last_night().avisos if a.num != 533])
    rows, _ = _run(table, _server(down_at="qry:"), [msg], prev=_Prev({"groups": [{"id": "alertas", "items": first}]}))
    assert set(_direct(rows)) == {530, 531, 532, 534, 535} and len(rows) == 5  # el mensaje va dentro del que se conserva
    assert [c["id"] for c in _new(rows)[535]["copies"]] == ["alert-m1"]


def _feed(*items) -> dict:
    return {"groups": [{"id": "alertas", "items": list(items)}]}


def test_every_kept_warning_stays_however_many_fail():
    """La búsqueda se detiene tras tres números sin leer: del 538 al 540, rojos y ya publicados, desaparecían."""
    six = [_maps(n, 26, 1) for n in range(535, 541)]
    first, _ = _run(_last_night(), _server(*six))
    rows, _ = _run(_last_night(), _server(down_at="qry:"), prev=_Prev(_feed(*first)))
    assert set(_new(rows)) == set(range(535, 541))


def test_the_listed_warnings_are_read_before_looking_for_new_ones():
    get = _server(_maps(537, 26, 3), down_at="qry:539_")
    rows, _ = _run(_table(), get)
    assert len(_direct(rows)[537]["detail"]["zones"]) == 3


def test_a_warning_that_rose_to_red_is_red_even_if_a_drawing_fails():
    yellow, _ = _run(_last_night(), _server(_maps(535, 26, 3, like=528)))
    SF.places_from_zones(yellow, NOW)
    rows, _ = _run(_last_night(), _unreadable("qry:535_2_2026&propertyName=nro_aviso,nro_mapa,nivel,fecha_emi,fech_ini,fech_fin,cod_fen,pub,geom",
                                              _maps(535, 26, 3)), prev=_Prev(_feed(*yellow)))
    red = _new(rows)[535]
    assert red["severity"]["label"] == "Rojo" and "levelConflict" not in red
    assert "detail" not in red and [p["name"] for p in red["geo"]["places"]] == ["Piura"]  # sin zonas amarillas viejas


def test_the_messages_of_a_kept_warning_are_not_lost():
    msg = {**_message(), "feed": "indeci-coen", "title": "Aviso meteorológico N° 535 del SENAMHI: lluvia", "summary": ""}
    first, _ = _run(_last_night(), _server(_maps(535, 26, 3)), [msg])
    again, _ = _run(None, _server(_maps(535, 26, 3)), [msg], before=_feed(*first))
    assert [c["id"] for c in _new(again)[535]["copies"]] == ["alert-m1"]
    gone, _ = _run(None, _server(), [msg], before=_feed(*first))
    assert not _new(gone) and "alert-m1" in [r["id"] for r in gone]


def test_a_bulletin_with_other_days_does_not_hide_the_warning():
    """El COEN dice «del 26 al 28» y los mapas empiezan el 25: quedaba solo el boletín, sin nivel ni zonas."""
    msg = {**_message(), "feed": "indeci-coen", "title": "Aviso meteorológico N° 535 del SENAMHI: lluvia (vigencia: del 26 al 28 de diciembre)"}
    rows, _ = _run(_last_night(), _server(_maps(535, 25, 4)), [msg])
    assert _new(rows)[535]["severity"]["label"] == "Rojo" and len(_new(rows)[535]["copies"]) == 1


def test_the_dates_of_the_maps_have_to_be_possible():
    """Días de otro año, un mes de duración o una emisión muy anterior no son los de ese aviso."""
    long = _maps(535, 26, 1, fech_fin="2027-01-26T04:59:59Z")
    other = _maps(536, 26, 1, fech_ini="2025-12-26T05:00:00Z", fech_fin="2027-12-27T04:59:59Z")
    old = _maps(537, 27, 1, fecha_emi="2026-11-02Z")
    rows, _ = _run(_last_night(), _server(long, other, old))
    assert {n: r["date"][:10] for n, r in _new(rows).items()} == {537: "2026-12-26"}


def test_a_newer_message_stays_above_the_new_warnings():
    msg = {**_message(at="2026-12-25T13:00:00+00:00"), "feed": "indeci-coen", "title": "Aviso meteorológico N° 520 del SENAMHI: viento en la selva"}
    rows, _ = _run(_last_night(), _server(_maps(535, 26, 1)), [msg], now=NOW + timedelta(hours=10))
    assert rows[0]["id"] == "alert-m1"


def test_without_the_list_a_dated_bulletin_does_not_take_the_level_away():
    """El 535 conservado era rojo con sus zonas; con un boletín del mismo aviso quedaba solo el boletín, sin nivel."""
    msg = {**_message(), "feed": "indeci-coen", "title": "Aviso meteorológico N° 535 del SENAMHI: lluvia (vigencia: del 26 al 28 de diciembre)"}
    first, _ = _run(_last_night(), _server(_maps(535, 26, 3)))
    rows, _ = _run(None, _server(_maps(535, 26, 3)), [msg], before=_feed(*first))
    (red,) = [r for r in rows if I.aviso_number(r) == 535]
    assert red["severity"]["rank"] == 3 and len(red["detail"]["zones"]) == 3


def test_a_bulletin_that_ends_before_the_maps_does_not_shorten_the_warning():
    msg = {**_message(), "feed": "indeci-coen", "title": "Aviso meteorológico N° 535 del SENAMHI: lluvia (vigencia: del 26 al 27 de diciembre)"}
    rows, _ = _run(_last_night(), _server(_maps(535, 26, 4)), [msg])
    assert _new(rows)[535]["valid"]["until"].startswith("2026-12-30") and len(_new(rows)[535]["copies"]) == 1


def test_if_the_drawings_fail_when_the_bulletin_arrives_the_zones_stay():
    maps = _maps(535, 26, 3)
    msg = {**_message(), "feed": "indeci-coen", "title": "Aviso meteorológico N° 535 del SENAMHI: lluvia (vigencia: del 26 al 28 de diciembre)"}
    first, _ = _run(_last_night(), _server(maps))
    rows, _ = _run(_last_night(), _unreadable(",geom", maps), [msg], prev=_Prev(_feed(*first)))
    assert len(_new(rows)[535]["detail"]["zones"]) == 3 and len(_new(rows)[535]["copies"]) == 1


def test_without_a_drawing_the_departments_of_the_bulletin_say_where():
    msg = {**_message(), "feed": "indeci-coen", "title": "Aviso meteorológico N° 535 del SENAMHI: lluvia", "summary": "", **PDF_533}
    rows, _ = _run(_last_night(), _unreadable(",geom", _maps(535, 26, 3)), [msg])
    assert _new(rows)[535]["where"] == ["Piura"]


def test_the_drawings_of_ended_warnings_are_not_asked_for():
    ended = [_maps(n, 20, 2) for n in range(535, 560)]
    _run(_last_night(), _server(*ended, asked=(asked := [])))
    assert len(asked) <= 5 + 3 * M.MAX_NEW


def test_without_the_list_it_looks_around_the_last_number_someone_cited():
    """Sin la lista, el COEN trae el 536: el 535 y el 537 salen de sus mapas."""
    coen = {**_message(), "feed": "indeci-coen", "title": "Aviso meteorológico N° 536 del SENAMHI: lluvia (vigencia: del 26 al 28 de diciembre)"}
    get = _server(_maps(535, 26, 1), _maps(536, 26, 3), _maps(537, 26, 1))
    for table in (None, Table([])):
        assert set(_new(_run(table, get, [coen])[0])) == {535, 537}
    assert not _new(_run(None, get)[0])  # sin ningún número no hay por dónde empezar


def test_a_row_of_the_list_that_could_not_be_read_is_found_on_its_maps():
    broken = Table([a for a in _table().avisos if a.num != 537], shape=Shape(rows=9, bad=1))
    assert set(_new(_run(broken, _server(_maps(537, 26, 3)))[0])) == {537}


def test_a_canceled_warning_of_a_partial_list_does_not_come_back_from_its_maps():
    avisos = [replace(a, cancelled=True, current=False) if a.num == 536 else a for a in _table().avisos if a.num != 537]
    rows, _ = _run(Table(avisos, shape=Shape(rows=9, bad=1)), _server(_maps(536, 27, 4), _maps(537, 26, 3)))
    assert set(_new(rows)) == {537} and 536 not in _direct(rows)


def test_the_run_adds_them_to_the_feed_before_giving_places_and_levels():
    """``zone_levels`` pasa la búsqueda a ``senamhi_idesep.apply``, y la corrida se la da a ``zone_levels``."""
    served = _server(_maps(535, 26, 3))
    fetcher = SimpleNamespace(get=lambda urls, **_: SimpleNamespace(body=served(urls[0])))
    feed, log = {"groups": [{"id": "alertas", "items": SF.alerts([], NOW, _last_night())}]}, O.EventLog()
    O.zone_levels(feed, fetcher, log, O._new_on_maps(_last_night(), NOW, _Prev(), log))
    assert set(_new(feed["groups"][0]["items"])) == {535}
    run = inspect.getsource(O)
    assert "zone_levels(feed, _live_fetcher(fetcher, fixtures, offline), log, _new_on_maps(levels, feed_now, prev, log), feed_now)" in run


def test_in_january_the_numbers_start_again():
    now = datetime(2027, 1, 1, 15, tzinfo=timezone.utc)
    maps = _maps(1, 32, 3, year=2027, fecha_emi="2027-01-01Z")
    rows, _ = _run(_table(), _server(maps), now=now)
    assert {(r["aviso"]["year"], n) for n, r in _new(rows).items()} == {(2027, 1)}


def test_in_january_a_warning_of_december_does_not_hide_the_first_ones_nor_ask_for_more():
    now = datetime(2027, 1, 2, 15, tzinfo=timezone.utc)
    coen = {**_message(at="2027-01-01T03:00:00+00:00"), "feed": "indeci-coen",
            "title": "Aviso meteorológico N° 545 del SENAMHI: lluvia (vigencia: del 1 al 4 de enero)"}
    get = _server(_maps(1, 32, 4, year=2027), asked=(asked := []))
    assert set(_new(_run(None, get, [coen], now=now)[0])) == {1}
    assert {q.split("_")[0] for q in asked if q.endswith("2027")} <= {"1", "2", "3", "4", "545"}


def test_it_never_asks_without_end():
    every = {f"qry:{n}_{k}_2026&": m for n in range(535, 560) for k, m in enumerate(_maps(n, 26, 1).values(), 1)}
    assert len(_new(_run(_last_night(), _server(every))[0])) == M.MAX_NEW
