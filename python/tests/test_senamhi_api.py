"""Avisos del SENAMHI desde su API de interoperabilidad (``enso.senamhi_api``).

La fijación son los ejemplos de la guía oficial de la API (``/management/catalog``), leída desde el Perú el
23-12-2026: dos avisos vigentes (niveles 3 y 4) y dos emitidos (2 y 3)."""

from __future__ import annotations

import json
from datetime import date, datetime, timezone

import pytest

from conftest import FIX
from enso import observatory as obs
from enso import senamhi_api as A
from enso import sourcefeed

GUIDE = json.loads((FIX.parent / "senamhi" / "api-guia-20261223.json").read_text(encoding="utf-8"))
NOW = datetime(2026, 10, 14, 15, tzinfo=timezone.utc)


def _api(responses: dict):
    calls = []

    def get(url, headers):
        calls.append((url, headers.get("apikey")))
        r = responses[url.removeprefix(A.BASE)]
        return (r, b"") if isinstance(r, int) else (200, json.dumps(r).encode())
    return get, calls


GOOD = {"/weather-warnings/active": GUIDE["ww-active"], "/weather-warnings/issued": GUIDE["ww-issued"]}


def test_the_guide_examples_give_four_warnings_with_their_level_and_dates():
    get, calls = _api(GOOD)
    table, why = A.load(get, key="k", now=NOW)
    assert why == ""
    assert calls == [(A.BASE + p, "k") for p in A.PATHS]
    by_num = {a.num: a for a in table.avisos}
    assert {n: a.level for n, a in by_num.items()} == {413: "naranja", 412: "rojo", 416: "amarillo", 415: "naranja"}


def test_one_warning_keeps_its_number_dates_title_and_the_raw_answer():
    get, _ = _api(GOOD)
    table, _ = A.load(get, key="k", now=NOW)
    a = table.by_id[29259]
    assert (a.num, a.year, a.level, a.start, a.end) == (413, 2026, "naranja", date(2026, 10, 14), date(2026, 10, 15))
    assert a.title.startswith("Incremento de viento en la sierra sur")
    assert table.shape.form == "api"
    assert table.copy_at.startswith("2026-10-14T15:00")
    assert json.loads(table.body)[0] == GUIDE["ww-active"]  # la respuesta tal cual, para el archivo del sitio


def test_without_a_key_nothing_is_requested():
    get, calls = _api(GOOD)
    assert A.load(get, key="") == (None, "") and calls == []


@pytest.mark.parametrize("resp,expect", [
    ({"/weather-warnings/active": 401}, "HTTP 401 (falta la clave o no existe)"),
    ({"/weather-warnings/active": 503}, "HTTP 503"),
    ({"/weather-warnings/active": {"status": False, "message": "x", "data": None}}, "sin el sobre de la API"),
])
def test_a_failing_api_says_why(resp, expect):
    get, _ = _api({**GOOD, **resp})
    table, why = A.load(get, key="k", now=NOW)
    assert table is None and expect in why


def test_green_levels_are_not_warnings_and_an_unknown_level_is_counted():
    items = [{**GUIDE["ww-active"]["data"][0], "id": 1, "level": "1"},
             {**GUIDE["ww-active"]["data"][0], "id": 2, "level": "7"},
             {**GUIDE["ww-active"]["data"][0], "id": 3, "number": None}]
    shape = A.Shape(form="api")
    assert A.parse([json.dumps({"status": True, "data": items}).encode()], shape) == []
    assert shape.rows == 3 and shape.unknown == {"level 7": 1} and shape.bad == 1


def test_levels_table_prefers_the_api_and_says_so_in_the_map_footer(monkeypatch):
    get, _ = _api(GOOD)
    log = obs.EventLog()
    monkeypatch.setenv(A.ENV, "k")
    table = sourcefeed.levels_table(None, log, NOW, get=get)
    assert len(table) == 4 and not [e for e in log.events if e.severity != "info"]
    assert sourcefeed.levels_from(table)["url"] == A.BASE + "/weather-warnings/active"


def test_a_failing_api_warns_and_falls_back_to_the_peru_copy(monkeypatch):
    get, _ = _api({**GOOD, "/weather-warnings/active": 401})
    monkeypatch.setenv(A.ENV, "k")
    log = obs.EventLog()
    assert sourcefeed.levels_table(None, log, NOW, get=get) is None
    ev = [e for e in log.events if e.code == "senamhi-api-unread"]
    assert len(ev) == 1 and ev[0].severity == "warning" and "HTTP 401" in ev[0].message


class _Copy:
    def __init__(self, body, at="2026-12-23T02:10:00+00:00"):
        self.body, self.archived_at = body, at


class _Relay:
    def __init__(self, pages):
        self.pages = pages

    def get(self, url, accept=()):
        return self.pages.get(url)


def test_the_peru_copy_of_the_apps_service_gives_the_table_when_there_is_no_key(monkeypatch):
    monkeypatch.delenv(A.ENV, raising=False)
    relay = _Relay({A.RELAY_URLS[0]: _Copy(json.dumps(GUIDE["ww-active"]).encode()),
                    A.RELAY_URLS[1]: _Copy(json.dumps(GUIDE["ww-issued"]).encode())})
    table = sourcefeed.levels_table(relay, obs.EventLog(), NOW)
    assert len(table) == 4 and table.copy_at == "2026-12-23T02:10:00+00:00"
    assert A.origin(table) == (A.RELAY_URLS[0], "relay-peru")
    assert sourcefeed.levels_from(table)["url"] == A.RELAY_URLS[0]


def test_a_peru_copy_without_the_api_envelope_falls_back_to_the_page(monkeypatch):
    """Si el servicio pide la sesión de la aplicación, la copia es otra cosa: no se usa y queda la página."""
    monkeypatch.delenv(A.ENV, raising=False)
    relay = _Relay({u: _Copy(b'{"message":"Unauthorized"}') for u in A.RELAY_URLS})
    table, why = A.from_relay(relay)
    assert table is None and "sin el sobre de la API" in why


def test_a_live_answer_with_no_warnings_is_kept_over_an_older_peru_copy(monkeypatch):
    """Hoy no hay avisos vigentes: eso es lo que vale, no los cuatro de la copia del Perú de anoche."""
    empty = {"status": True, "message": "OK", "data": []}
    relay = _Relay({A.RELAY_URLS[0]: _Copy(json.dumps(GUIDE["ww-active"]).encode()),
                    A.RELAY_URLS[1]: _Copy(json.dumps(GUIDE["ww-issued"]).encode())})
    monkeypatch.setenv(A.ENV, "k")
    get, _ = _api({p: empty for p in A.PATHS})
    table = sourcefeed.levels_table(relay, obs.EventLog(), NOW, get)
    assert table is not None and len(table) == 0 and A.origin(table)[1] == "direct"


def test_an_old_peru_copy_of_the_apps_service_is_flagged_stale(monkeypatch):
    """El recolector conserva 72 h lo último bueno: una copia de hace 48 h, en una copia del Perú de esta noche."""
    monkeypatch.delenv(A.ENV, raising=False)
    old = "2026-12-21T02:10:00+00:00"
    relay = _Relay({A.RELAY_URLS[0]: _Copy(json.dumps(GUIDE["ww-active"]).encode(), old),
                    A.RELAY_URLS[1]: _Copy(json.dumps(GUIDE["ww-issued"]).encode(), old)})
    relay.age_hours = 2
    log = obs.EventLog()
    assert len(sourcefeed.levels_table(relay, log, datetime(2026, 12, 23, 3, tzinfo=timezone.utc))) == 4
    assert "senamhi-avisos-stale" in {e.code for e in log.events}


def test_an_unusable_copy_of_the_service_says_why_in_the_note_of_the_table(monkeypatch):
    """Las rutas del servicio son una suposición hasta la primera copia: si no sirven, la nota lo tiene que decir."""
    monkeypatch.delenv(A.ENV, raising=False)
    not_found = b'{"status":false,"message":"La ruta solicitada no existe","data":null}'  # lo que responde a un 404
    log = obs.EventLog()
    assert sourcefeed.levels_table(_Relay({u: _Copy(not_found) for u in A.RELAY_URLS}), log, NOW) is None
    (note,) = log.events
    assert (note.code, note.severity) == ("senamhi-avisos-unread", "info")
    assert "La ruta solicitada no existe" in note.message


def test_the_copy_is_as_old_as_the_older_of_its_two_answers(monkeypatch):
    monkeypatch.delenv(A.ENV, raising=False)
    old = "2026-12-21T02:10:00+00:00"
    relay = _Relay({A.RELAY_URLS[0]: _Copy(json.dumps(GUIDE["ww-active"]).encode()),
                    A.RELAY_URLS[1]: _Copy(json.dumps(GUIDE["ww-issued"]).encode(), old)})
    assert A.from_relay(relay)[0].copy_at == old
