"""Mi zona cuenta en cada departamento los avisos que lo tocan, y ninguno más (``mi_zona_regla``)."""

from __future__ import annotations

import gzip
import json
import subprocess
from datetime import datetime, timedelta, timezone

import mi_zona_regla as R
import pytest
from conftest import FIX
from test_geo_console import JS, _need_node

MAPA = FIX.parent / "alertas-mapa"
#: La publicación del 27-12-2026 a las 21:20 (hora de Lima), solo sus avisos y los campos que deciden dónde y cuándo rigen.
ALERTS = json.loads(gzip.decompress((MAPA / "alertas-2026-12-28.json.gz").read_bytes()))["groups"][0]["items"]
NOW = datetime(2026, 12, 28, 2, 40, tzinfo=timezone.utc)
#: SENAMHI, precipitaciones para 24 horas, nivel 4: su texto nombra siete departamentos y su mapa llega a diez.
RAIN = "alert-824f0a59dff28e81"


def _site(tmp_path, alerts: list[dict], times: list[datetime]) -> list[dict]:
    (tmp_path / "in.json").write_text(json.dumps({"alerts": alerts, "times": [t.isoformat() for t in times]}), encoding="utf-8")
    r = subprocess.run([_need_node(), str(JS / "mi-zona-cuenta.mjs"), str(tmp_path / "in.json")], capture_output=True, text=True, timeout=120)
    assert r.returncode == 0, r.stderr[-2000:]
    return json.loads(r.stdout)


def test_each_department_has_the_alerts_that_touch_it_and_no_other(tmp_path):
    """En los 25, de un día antes a tres después: a cada hora terminan unos mapas y empiezan otros."""
    times = [NOW + timedelta(hours=h) for h in (-24, 0, 12, 24, 48, 72)]
    want = [{f"{n:02d}": R.count(ALERTS, f"{n:02d}", t) for n in range(1, 26)} for t in times]
    assert _site(tmp_path, ALERTS, times) == want
    assert (want[1]["20"], want[1]["01"], want[1]["09"]) == (30, 9, 8)  # Piura, Amazonas y Huancavelica, contados en la lista


@pytest.mark.parametrize("dep,at,here", [
    ("24", NOW, True),  # Tumbes: solo está en el mapa
    ("20", NOW, True),  # Piura: en los dos
    ("15", NOW, False),  # Lima: en ninguno
    ("24", NOW + timedelta(hours=16), False),  # el mapa ya terminó
])
def test_an_alert_with_a_map_is_counted_where_its_map_reaches(tmp_path, dep, at, here):
    """El 28-12-2026 la prueba del Resumen contaba solo los lugares del texto: con un aviso que llega a Piura por su mapa, el
    sitio daba 25 y ella 24, y el sitio no se actualizó en toda la mañana."""
    rain = next(a for a in ALERTS if a["id"] == RAIN)
    assert (_site(tmp_path, [rain], [at])[0][dep], R.count([rain], dep, at)) == (int(here), int(here))


def test_a_department_counted_by_mistake_does_not_pass(tmp_path):
    """El mismo aviso con un distrito de Lima en su mapa: el sitio lo cuenta en Lima, y la cuenta de la publicación no."""
    rain = next(a for a in ALERTS if a["id"] == RAIN)
    day = rain["detail"]["zones"][0]
    wrong = {**rain, "detail": {"zones": [{**day, "levels": {**day["levels"], "3": [*day["levels"]["3"], "150101"]}}]}}
    others = [a for a in ALERTS if a is not rain]
    assert _site(tmp_path, [*others, wrong], [NOW])[0]["15"] == R.count(ALERTS, "15", NOW) + 1


def test_the_same_warning_from_two_sources_is_one_and_a_message_that_cites_it_is_another(tmp_path):
    listed = next(a for a in ALERTS if (a.get("aviso") or {}).get("num") == 540)
    by_map = {**listed, "id": "b", "source": "news-indeci-coen", "institution": "INDECI", "aviso": None,
              "severity": {**listed["severity"], "basis": "nivel más alto de los 3 mapas del aviso N° 540-2026"}}
    live = {**listed, "id": "c", "kind": "en-curso", "date": NOW.isoformat(), "source": "news-senamhi-telegram",
            "severity": None}
    assert (_site(tmp_path, [listed, by_map, live], [NOW])[0]["20"], R.count([listed, by_map, live], "20", NOW)) == (2, 2)
