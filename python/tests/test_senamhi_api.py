"""Avisos del SENAMHI desde su API de interoperabilidad (``enso.senamhi_api``).

La fijación son los ejemplos de la guía oficial de la API (``/management/catalog``), leída desde el Perú el
23-12-2026: dos avisos vigentes (niveles 3 y 4) y dos emitidos (2 y 3). La del servicio de la aplicación es su
respuesta real, bajada desde el Perú el 24-12-2026 (``servicio-avisos-20261224.json``, sin cambios)."""

from __future__ import annotations

import json
from datetime import date, datetime, timezone

import pytest

from conftest import FIX
from enso import observatory as obs
from enso import senamhi_api as A
from enso import sourcefeed

GUIDE = json.loads((FIX.parent / "senamhi" / "api-guia-20261223.json").read_text(encoding="utf-8"))
SERVICE = (FIX.parent / "senamhi" / "servicio-avisos-20261224.json").read_bytes()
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


def test_the_real_answer_of_the_apps_service_gives_each_warning_with_its_level_and_dates(monkeypatch):
    """Contra los avisos que el SENAMHI tenía vigentes ese día: el 534 naranja, los otros cuatro rojos."""
    monkeypatch.delenv(A.ENV, raising=False)
    table = sourcefeed.levels_table(_Relay({A.RELAY_URL: _Copy(SERVICE)}), obs.EventLog(), NOW)
    assert {a.num: a.level for a in table.avisos} == {534: "naranja", 533: "rojo", 532: "rojo", 531: "rojo",
                                                      530: "rojo"}
    a = table.by_id[29477]
    assert (a.year, a.issued, a.start, a.end) == (2026, date(2026, 12, 23), date(2026, 12, 24), date(2026, 12, 26))
    assert a.title == "INCREMENTO DE VIENTO EN LA COSTA CENTRO Y SUR" and not a.cancelled
    assert (table.shape.rows, table.shape.bad, table.shape.unknown) == (5, 0, {})


def test_the_copy_says_its_time_and_its_address_in_the_map_footer(monkeypatch):
    monkeypatch.delenv(A.ENV, raising=False)
    table = sourcefeed.levels_table(_Relay({A.RELAY_URL: _Copy(SERVICE)}), obs.EventLog(), NOW)
    assert table.copy_at == "2026-12-23T02:10:00+00:00"
    assert A.origin(table) == (A.RELAY_URL, "relay-peru")
    assert sourcefeed.levels_from(table)["url"] == A.RELAY_URL


def test_the_collector_downloads_the_address_that_the_run_reads():
    """El 24-12-2026 el recolector pedía dos rutas que no existen (404): la que se baja y la que se lee son una."""
    from tools import peru_collector
    asked = [u for u in peru_collector.SOURCES["senamhi"] if "servicios.senamhi" in u]
    assert asked == [A.RELAY_URL] and peru_collector.EXPECT[A.RELAY_URL] == "json"


def _service(**change) -> bytes:
    env = json.loads(SERVICE)
    env["data"] = [{**env["data"][0], **change}]
    return json.dumps(env).encode()


def test_a_cancelled_warning_of_the_service_keeps_that_mark():
    (a,) = A.parse([_service(cancelled=True)])
    assert a.cancelled


@pytest.mark.parametrize("change,unknown,bad", [
    ({"level": {"code": 1, "name": "Normal"}}, {}, 0),  # verde: no es aviso
    ({"level": {"code": 5, "name": "Otra"}}, {"level 5": 1}, 0),
    ({"level": {"name": "Fuerte"}}, {"level —": 1}, 0),
    ({"level": None}, {"level —": 1}, 0),
    ({"startDate": "jueves, 24 de diciembre de 2026"}, {}, 1),
    ({"endDate": None}, {}, 1),
])
def test_a_warning_of_the_service_that_cannot_be_read_is_counted_not_invented(change, unknown, bad):
    shape = A.Shape(form="api-peru")
    assert A.parse([_service(**change)], shape) == []
    assert (shape.unknown, shape.bad) == (unknown, bad)


def test_a_peru_copy_without_the_api_envelope_falls_back_to_the_page():
    """Si el servicio pide la sesión de la aplicación, la copia es otra cosa: no se usa y queda la página."""
    table, why = A.from_relay(_Relay({A.RELAY_URL: _Copy(b'{"message":"Unauthorized"}')}))
    assert table is None and "sin el sobre de la API" in why


def test_a_live_answer_with_no_warnings_is_kept_over_an_older_peru_copy(monkeypatch):
    """Hoy no hay avisos vigentes: eso es lo que vale, no los cinco de la copia del Perú de anoche."""
    empty = {"status": True, "message": "OK", "data": []}
    monkeypatch.setenv(A.ENV, "k")
    get, _ = _api({p: empty for p in A.PATHS})
    table = sourcefeed.levels_table(_Relay({A.RELAY_URL: _Copy(SERVICE)}), obs.EventLog(), NOW, get)
    assert table is not None and len(table) == 0 and A.origin(table)[1] == "direct"


def test_an_old_peru_copy_of_the_apps_service_is_flagged_stale(monkeypatch):
    """El recolector conserva 72 h lo último bueno: una copia de hace 48 h, en una copia del Perú de esta noche."""
    monkeypatch.delenv(A.ENV, raising=False)
    relay = _Relay({A.RELAY_URL: _Copy(SERVICE, "2026-12-21T02:10:00+00:00")})
    relay.age_hours = 2
    log = obs.EventLog()
    assert len(sourcefeed.levels_table(relay, log, datetime(2026, 12, 23, 3, tzinfo=timezone.utc))) == 5
    assert "senamhi-avisos-stale" in {e.code for e in log.events}


def test_an_unusable_copy_of_the_service_says_why_in_the_note_of_the_table(monkeypatch):
    """Si el SENAMHI vuelve a cambiar la ruta, la nota lo tiene que decir."""
    monkeypatch.delenv(A.ENV, raising=False)
    not_found = b'{"status":false,"message":"La ruta solicitada no existe","data":null}'  # lo que responde a un 404
    log = obs.EventLog()
    assert sourcefeed.levels_table(_Relay({A.RELAY_URL: _Copy(not_found)}), log, NOW) is None
    (note,) = log.events
    assert (note.code, note.severity) == ("senamhi-avisos-unread", "warning")
    assert "La ruta solicitada no existe" in note.message
