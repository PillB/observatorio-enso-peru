"""Avisar cuando n8n corre una versión de los flujos distinta de la del repositorio (enso/n8n_flujos.py, n8n/build.mjs)."""

from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

import pytest

from enso import n8n_flujos as F
from enso.observatory import EventLog

WANT = {F.COLLECTOR: "aaaaaaaaaa", F.BULLETIN: "bbbbbbbbbb"}


def relay(version):
    return SimpleNamespace(collector={"kind": "n8n", "version": version})


def opened(relay_=None, flow=None, want=WANT):
    log = EventLog()
    F.check(log, relay_, flow, want)
    return {e.source: e for e in log.events}


def test_the_repository_publishes_the_version_of_every_flow():
    want = F.expected()
    assert set(WANT) <= set(want) == {p.stem for p in F.VERSIONS.parent.glob("*.json")}
    for name, version in want.items():
        flow = json.loads((F.VERSIONS.parent / f"{name}.json").read_text(encoding="utf-8"))
        assert flow["meta"]["ensoVersion"] == version
    said = (F.VERSIONS.parent / f"{F.COLLECTOR}.json").read_text(encoding="utf-8")
    assert f"version: '{want[F.COLLECTOR]}'" in said, "lo que el recolector anota en data-n8n"


def test_a_missing_or_damaged_list_says_nothing(tmp_path):
    assert F.expected(tmp_path / "no.txt") == {}
    (tmp_path / "mal.txt").write_text("<<<<<<< HEAD\nuno dos tres\n", encoding="utf-8")
    assert F.expected(tmp_path / "mal.txt") == {}


def test_a_flow_that_runs_another_version_opens_an_incident():
    got = opened(relay("fcd00c11ad"), {"version": "bbbbbbbbbb"})
    assert set(got) == {F.COLLECTOR} and (got[F.COLLECTOR].severity, got[F.COLLECTOR].code) == ("warning", "n8n-flow-old")
    assert "fcd00c11ad" in got[F.COLLECTOR].message and "aaaaaaaaaa" in got[F.COLLECTOR].message
    assert set(opened(relay("aaaaaaaaaa"), {"version": "x"})) == {F.BULLETIN}


def test_a_flow_that_does_not_say_its_version_is_older_than_this_check():
    assert "sin número" in opened(None, {"version": ""})[F.BULLETIN].message
    assert F.COLLECTOR in opened(relay(None))


def test_nothing_is_said_without_evidence():
    """Sin la rama, sin respuesta del sitio o sin el archivo del repositorio no se sabe qué corre."""
    assert opened() == {} and opened(relay("aaaaaaaaaa"), {"version": "bbbbbbbbbb"}) == {}
    assert opened(relay("otra"), {"version": "otra"}, want={}) == {}


def test_a_bulletin_flow_that_stopped_reading_the_list_opens_an_incident():
    """Con la versión correcta y el flujo desactivado, nadie recibe avisos y el sitio seguía diciendo que todo iba bien."""
    now = datetime(2026, 12, 27, 12, tzinfo=timezone.utc)

    def codes(seen):
        log = EventLog()
        F.check(log, None, {"version": "bbbbbbbbbb", "visto": seen}, WANT, now)
        return [(e.source, e.severity, e.code) for e in log.events]

    quiet = [(F.BULLETIN, "warning", "n8n-bulletin-quiet")]
    assert codes("2026-12-26T11:59:00.000Z") == quiet and codes((now - timedelta(days=9)).isoformat()) == quiet
    for fine in ("2026-12-26T12:01:00.000Z", "2026-12-27T11:30:00+00:00", None, "", "ayer", 5, "2026-12-01T00:00:00"):
        assert codes(fine) == [], fine


class Client:
    def __init__(self, status=200, body=None, fails=None):
        self.answer, self.fails, self.asked = SimpleNamespace(status_code=status, json=lambda: body), fails, []

    def get(self, url, **_):
        self.asked.append(url)
        if self.fails:
            raise self.fails
        return self.answer


@pytest.mark.parametrize("client, flow", [
    (Client(body={"ok": True, "flujo": {"version": "bbbbbbbbbb", "visto": "2026-12-25"}}), {"version": "bbbbbbbbbb", "visto": "2026-12-25"}),
    (Client(body={"ok": True}), None), (Client(503, {"flujo": {"version": "x"}}), None), (Client(body=["no"]), None),
    (Client(body={"flujo": "x"}), None), (Client(fails=OSError("sin red")), None)])
def test_a_site_that_does_not_answer_is_not_an_old_flow(client, flow, monkeypatch):
    monkeypatch.setenv(F.STATUS_URL_ENV, "https://sitio/api/boletin/estado")
    assert F.bulletin_flow(client) == flow and client.asked == ["https://sitio/api/boletin/estado"]


def test_without_an_address_or_a_network_nothing_is_asked(monkeypatch):
    monkeypatch.delenv(F.STATUS_URL_ENV, raising=False)
    client = Client(body={"flujo": {"version": "x"}})
    assert F.bulletin_flow(client) is None and client.asked == [] and F.bulletin_flow(None, "https://x") is None


def test_each_run_checks_both_flows_and_asks_the_site_only_with_a_network(monkeypatch):
    monkeypatch.setenv(F.STATUS_URL_ENV, "https://sitio/api/boletin/estado")
    monkeypatch.setattr(F, "expected", lambda: WANT)
    for live, sources in ((True, {F.COLLECTOR, F.BULLETIN}), (False, {F.COLLECTOR})):
        log, client = EventLog(), Client(body={"flujo": {"version": "vieja"}})
        F.watch(log, relay("vieja"), SimpleNamespace(client=client), live)
        assert {e.source for e in log.events} == sources and len(client.asked) == int(live)


def test_a_whole_run_reports_the_version_noted_in_data_n8n(tmp_path):
    from enso import observatory as obs

    relay_dir = tmp_path / "n8n"
    relay_dir.mkdir()
    (relay_dir / "index.json").write_text(json.dumps({"schema": "enso-relay/1", "collected_at": "2026-12-24T03:52:45+00:00",
                                                      "collector": {"kind": "n8n", "version": "fcd00c11ad"}, "entries": []}), encoding="utf-8")
    obs.run(tmp_path / "out", None, offline=True, only=["cpc-sstoi"], n8n_dir=relay_dir)
    events = json.loads((tmp_path / "out" / "run-report.json").read_text(encoding="utf-8"))["events"]
    assert [e["source"] for e in events if e["code"] == "n8n-flow-old"] == [F.COLLECTOR]
