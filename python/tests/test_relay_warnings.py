"""Avisos de las copias de los recolectores: vencimiento del token y metas que no se guardaron, con su causa."""
from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone

import pytest

from enso import observatory as obs


def _relay(root, kind, expires, hb_expires=None):
    now = datetime.now(timezone.utc).isoformat(timespec="seconds")
    root.mkdir()
    collector = {"kind": kind, "host": kind, "token_expires_at": expires}
    (root / "index.json").write_text(json.dumps({
        "schema": "enso-relay/1", "collected_at": now, "collector": collector, "entries": []}), encoding="utf-8")
    if hb_expires is not None:
        (root / "heartbeat.json").write_text(json.dumps({
            "schema": "enso-relay-heartbeat/1", "at": now, "result": "ok", "reachable": "1/1",
            "collector": {**collector, "token_expires_at": hb_expires}}), encoding="utf-8")
    return root


def _days(n):
    return (datetime.now(timezone.utc) + timedelta(days=n)).isoformat(timespec="seconds")


def test_n8n_relay_warns_before_its_github_token_expires(tmp_path):
    for name, expires, warned in (("soon", _days(10), True), ("later", _days(200), False),
                                  ("none", None, False), ("bad", "pronto", False)):
        log = obs.EventLog()
        assert obs.load_n8n_relay(_relay(tmp_path / name, "n8n", expires), log) is not None
        ev = [e for e in log.events if e.code == "relay-token-expiring"]
        assert bool(ev) is warned, name
        if warned:
            assert ev[0].source == "relay-n8n" and ev[0].severity == "warning"
            assert "n8n" in ev[0].message and "docs/n8n.md" in ev[0].message


def test_a_fresh_n8n_heartbeat_has_the_newer_expiry(tmp_path):
    """El latido se sube en cada corrida; si trae un token renovado, ese manda sobre el del index anterior."""
    log = obs.EventLog()
    obs.load_n8n_relay(_relay(tmp_path / "renewed", "n8n", _days(5), hb_expires=_days(300)), log)
    assert "relay-token-expiring" not in [e.code for e in log.events]


def test_peru_relay_still_warns_with_its_own_instructions(tmp_path):
    log = obs.EventLog()
    obs.load_relay(_relay(tmp_path / "peru", "peru", _days(3)), log)
    ev = [e for e in log.events if e.code == "relay-token-expiring"]
    assert ev and ev[0].source == "relay-peru" and "INSTALAR" in ev[0].message


def test_goal_missed_says_why_the_collector_did_not_save_it(tmp_path):
    root = tmp_path / "relay"
    root.mkdir()
    (root / "index.json").write_text(json.dumps({
        "schema": "enso-relay/1", "collected_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "collector": {"host": "pc-lima"}, "entries": [],
        "goals": {"comunicado": True, "informe técnico": False, "boletín": False},
        "goal_detail": {
            "comunicado": {"url": "https://enfen.imarpe.gob.pe/x.pdf", "saved": True},
            "informe técnico": {"url": "https://enfen.imarpe.gob.pe/y.pdf", "saved": False, "class": "challenge",
                                "status": 403}}}), encoding="utf-8")
    log = obs.EventLog()
    obs.load_relay(root, log)
    ev, = [e for e in log.events if e.code == "relay-goal-missed"]
    assert "informe técnico (challenge, HTTP 403, enfen.imarpe.gob.pe)" in ev.message
    # Un kit anterior no manda goal_detail: la meta se nombra sola, como antes.
    assert "enfen.imarpe.gob.pe), boletín; revisar" in ev.message
    assert "comunicado" not in ev.message


@pytest.mark.parametrize("entrada, dice", [
    ({"file": "files/a.json", "horas": 35}, None), ({"file": "files/a.json", "horas": 37}, "no se pidió"),
    ({"file": "files/a.json", "horas": 37, "last_attempt": {"error": "ya no trae la columna FECHA"}}, "ya no trae la columna FECHA"),
    ({"horas": 1, "status": 403, "class": "http-403"}, "última: ninguna): HTTP 403"),
    ({"file": "files/a.json", "horas": 37, "last_attempt": {"status": 403, "class": "http-403"}}, "): HTTP 403."),
    (None, "última: ninguna): no se pidió")])
def test_si_el_equipo_del_peru_no_cuenta_las_muertes_mas_de_un_dia_se_abre_una_incidencia(tmp_path, entrada, dice):
    """Es la única fuente que se analiza en ese equipo: si falla, alguien tiene que ir. El tablero solo la muestra atrasada."""
    from enso import sinadef

    def avisos(contract=obs.MIN_COLLECTOR_CONTRACT, copia=1):
        hace = lambda h: (datetime.now(timezone.utc) - timedelta(hours=h)).isoformat(timespec="seconds")
        e = [{"url": sinadef.TOTALES, "status": 200, "fetched_at": hace(entrada["horas"]), **entrada}] if entrada else []
        (tmp_path / "index.json").write_text(json.dumps({"schema": "enso-relay/1", "collected_at": hace(copia), "entries": e,
                                                         "collector": {"contract": contract}}), encoding="utf-8")
        log = obs.EventLog()
        obs.load_relay(tmp_path, log)
        return [x for x in log.events if x.code == "relay-sinadef-missing"]
    assert [x.severity for x in avisos()] == ["warning"] * bool(dice) and all(dice in x.message for x in avisos())
    assert not avisos(contract=obs.MIN_COLLECTOR_CONTRACT - 1) and not avisos(copia=37), "de eso ya avisan relay-kit-outdated y relay-stale"


def test_la_incidencia_dice_que_el_minsa_se_nego_con_lo_que_de_verdad_escribe_el_recolector(tmp_path):
    """Una negativa es la falla que ese servidor ya dio fuera del Perú. El recolector la anota con su código y sin «error»."""
    import httpx

    from tools import peru_collector as pc

    niega = httpx.MockTransport(lambda req: httpx.Response(404 if req.url.path == "/robots.txt" else 403, content=iter([b"Forbidden"])))
    with httpx.Client(transport=niega) as cliente:
        [r] = pc.sinadef_totals(pc.Session(cliente, 60))
    assert not r.pop("body")
    ahora = datetime.now(timezone.utc).isoformat(timespec="seconds")
    (tmp_path / "index.json").write_text(json.dumps({"schema": "enso-relay/1", "collected_at": ahora, "entries": [r],
                                                     "collector": {"contract": obs.MIN_COLLECTOR_CONTRACT}}), encoding="utf-8")
    log = obs.EventLog()
    obs.load_relay(tmp_path, log)
    [aviso] = [x.message for x in log.events if x.code == "relay-sinadef-missing"]
    assert aviso.endswith("(última: ninguna): HTTP 403.")


@pytest.mark.parametrize("code, hours, kit", [
    ("relay-stale", 47, {"contract": 99}), ("relay-goal-missed", 1, {"contract": 99}),
    ("relay-kit-outdated", 1, {"kit": "2026.11.10-111027b", "contract": 0})])
def test_a_warning_never_repeats_the_name_an_old_kit_uploads(tmp_path, code, hours, kit):
    """Los kits de antes del 25-12-2026 suben el nombre del equipo, y cada aviso se publica: issue, correo y sitio."""
    at = (datetime.now(timezone.utc) - timedelta(hours=hours)).isoformat(timespec="seconds")
    collector = {"host": "MacBook-de-Zoraidina.local", **kit}
    (tmp_path / "index.json").write_text(json.dumps({
        "schema": "enso-relay/1", "collected_at": at, "collector": collector, "entries": [],
        "goals": {"comunicado": False}}), encoding="utf-8")
    (tmp_path / "heartbeat.json").write_text(json.dumps({
        "schema": "enso-relay-heartbeat/1", "at": at, "result": "ok", "collector": collector}), encoding="utf-8")
    log = obs.EventLog()
    obs.load_relay(tmp_path, log)
    assert code in [e.code for e in log.events]
    assert "zoraidina" not in json.dumps([e.as_dict() for e in log.events], ensure_ascii=False).lower()
    ev = next(e for e in log.events if e.code == code)
    assert "Perú" in ev.message  # sigue diciendo cuál de los recolectores hay que mirar
