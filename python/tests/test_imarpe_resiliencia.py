"""El repositorio del IMARPE no se da por alcanzable desde Actions aunque la sonda lo mida así.

Del 22 de octubre al 22 de diciembre de 2026 su API no respondió a GitHub Actions; el 22 de diciembre volvió a
responder y la sonda semanal le asignó las búsquedas a Actions (``["actions"]``, sin ``peru-server``). Si el
servidor vuelve a cortarse entre dos sondas, el sitio no puede quedarse sin comunicados, informes ni boletines:

* el recolector del Perú baja el repositorio todas las noches, lo asigne el registro a quien lo asigne
  (``peru_collector.imarpe_repository`` no depende del canal);
* la corrida diaria pide en vivo lo que el registro le da a Actions y, si no responde, lee esa copia del Perú
  (``Fetcher.get``), sin esperar a la sonda del lunes.
"""

from __future__ import annotations

from datetime import datetime, timezone

import httpx

from enso.feeds import imarpe_bsobp
from enso.feeds import imarpe_repo as R
from enso.fetch import Fetcher, Relay
from test_relay import _collect, _no_backoff, _no_registry, _peru_with_repository  # noqa: F401 (fijaciones)
from tools import peru_collector as pc


def _registry_on_actions() -> dict:
    """El registro que dejó la sonda del 22-12-2026: las búsquedas del repositorio, solo por Actions."""
    return {"schema": pc.REGISTRY_SCHEMA, "generated_at": datetime.now(timezone.utc).isoformat(), "sources": [
        {"id": f"imarpe-repositorio-{k}", "group": "imarpe-repositorio", "url": u, "expect": "json",
         "channels": ["actions"], "by_url": {u: {"status": "open", "channels": ["actions"]}}}
        for k, u in enumerate(R.listing_urls())]}


def test_the_peru_collector_keeps_the_repository_when_the_registry_gives_it_to_actions(tmp_path, monkeypatch):
    monkeypatch.setattr(imarpe_bsobp, "load_seed", lambda: [{"year": 2026, "number": 42}])
    idx = _collect(tmp_path, monkeypatch, _peru_with_repository, registry=_registry_on_actions())
    repo = [e for e in idx["entries"] if e["group"] == "imarpe-repo"]
    assert {e["url"] for e in repo} >= set(R.listing_urls())  # las búsquedas, aunque no sean de este equipo
    pdfs = {e["url"].split("/")[-2] for e in repo if e.get("detected") == "pdf"}
    assert {"c17", "c18", "i18"} <= pdfs and all(pc.usable(e) for e in repo)


def _fetcher(tmp_path, transport) -> Fetcher:
    f = Fetcher(retries=1, polite_delay=0, allow_archive=False, relay=Relay(tmp_path / "out"),
                plan={u: ["actions"] for u in R.listing_urls()})
    f.client = httpx.Client(transport=httpx.MockTransport(transport))
    return f


def test_the_daily_run_reads_the_peru_copy_when_the_repository_stops_answering_actions(tmp_path, monkeypatch):
    monkeypatch.setattr(imarpe_bsobp, "load_seed", lambda: [{"year": 2026, "number": 42}])
    _collect(tmp_path, monkeypatch, _peru_with_repository, registry=_registry_on_actions())
    asked = []

    def down(req):  # el corte del 22-10-2026, otra vez, con el registro diciendo «actions»
        asked.append(req.url.host)
        raise httpx.ConnectError("[Errno -2] Name or service not known")

    f = _fetcher(tmp_path, down)
    problems: list = []
    assert [c["id"] for c in R.communiques(f, problems=problems)] == ["18-2026", "17-2026"]
    got = R.communique_pdf(f, 2026, 18, problems)
    assert got is not None and got.channel == "relay-peru" and got.body.startswith(b"%PDF-1.7 c18 ")
    got = R.informe_pdf(f, 2026, 18, problems)
    assert got is not None and got.channel == "relay-peru"
    assert "repositorio.imarpe.gob.pe" in asked  # se intentó en vivo primero: Actions es su canal


def test_when_the_repository_answers_actions_the_live_answer_wins(tmp_path, monkeypatch):
    monkeypatch.setattr(imarpe_bsobp, "load_seed", lambda: [{"year": 2026, "number": 42}])
    _collect(tmp_path, monkeypatch, _peru_with_repository, registry=_registry_on_actions())
    f = _fetcher(tmp_path, _peru_with_repository)
    r = f.get([R.listing_urls()[0]], accept=("json",))
    assert r.channel == "direct"
