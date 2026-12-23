"""El ICEN oficial que el informe técnico ya trae y el archivo del IGP todavía no.

El 22-12-2026 el informe técnico N° 22 daba el oficial de octubre (+5,08, p. 29) y el archivo del IGP seguía en
setiembre (+4,50): el sitio mostraba setiembre como el último oficial y avisaba ``late-icen``, sin decir que el ENFEN
ya había publicado octubre. Se publica aparte, con su cita, solo si es plausible, y la serie del IGP no se toca.
"""

from __future__ import annotations

import json
from datetime import date

import pytest

from conftest import FIX
from enso import observatory as obs

PUB = json.loads((FIX.parent / "reports" / "enfen-publicado-20261222.json").read_text(encoding="utf-8"))


def _builder(sep: float = 4.50, last_period: str = "2026-09", oisst: dict | None = None) -> obs.Builder:
    b = obs.Builder({}, obs.EventLog(), date(2026, 12, 23))
    pts = [{"period": "2026-08", "value": 3.98}, {"period": "2026-09", "value": sep}]
    if last_period == "2026-10":
        pts.append({"period": "2026-10", "value": 5.08})
    b.series["icen"] = {"points": pts, "latest": {"period": pts[-1]["period"], "value": pts[-1]["value"]}}
    if oisst:
        b.series["nino12_oisst"] = {"points": [{"period": k, "value": v} for k, v in oisst.items()]}
    return b


def _informe() -> dict:
    inf = dict(PUB["informe"])
    assert inf["lastOfficial"]["period"] == "2026-10" and inf["lastOfficial"]["icen"] == 5.08  # la fijación real
    return inf


def test_october_from_informe_22_is_published_beside_the_igp_series():
    b = _builder()
    b.informe(_informe())
    icen = b.series["icen"]
    got = icen["latest"]["informeOfficial"]
    assert (got["period"], got["value"], got["page"], got["informe"]) == ("2026-10", 5.08, 29, 22)
    assert got["quote"].startswith("Oct-26 5.08")
    assert got["category"]["short"]


def test_the_igp_series_is_untouched_and_the_run_says_where_october_came_from():
    b = _builder()
    b.informe(_informe())
    icen = b.series["icen"]
    assert [p["period"] for p in icen["points"]] == ["2026-08", "2026-09"]
    assert icen["latest"]["period"] == "2026-09"
    ev = [(e.severity, e.message) for e in b.log.events if e.code == "icen-from-informe"]
    assert [s for s, _ in ev] == ["info"]
    assert "N° 22" in ev[0][1]
    assert "2026-10" in ev[0][1]


def test_once_the_igp_has_the_month_the_informe_value_is_not_used():
    b = _builder(last_period="2026-10")
    b.informe(_informe())
    assert "informeOfficial" not in b.series["icen"]["latest"]
    assert not [e for e in b.log.events if e.code in ("icen-from-informe", "informe-icen-implausible")]


def test_a_jump_no_icen_month_ever_made_is_not_published():
    b = _builder(sep=3.70)  # +1,38 en un mes: más que el mayor salto de 1950–2026 (1,06)
    b.informe(_informe())
    assert "informeOfficial" not in b.series["icen"]["latest"]
    ev = [e for e in b.log.events if e.code == "informe-icen-implausible"]
    assert len(ev) == 1 and ev[0].severity == "warning" and "+1.38" in ev[0].message


def test_the_largest_plausible_jump_is_still_published():
    b = _builder(sep=round(5.08 - obs.ICEN_MONTHLY_STEP, 2))
    b.informe(_informe())
    assert b.series["icen"]["latest"]["informeOfficial"]["value"] == 5.08


def test_a_value_oisst_contradicts_is_not_published():
    b = _builder(oisst={"2026-09": 3.1, "2026-10": 3.5, "2026-11": 3.6})  # media 3,40: se aparta 1,68
    b.informe(_informe())
    assert "informeOfficial" not in b.series["icen"]["latest"]
    assert "OISST" in next(e for e in b.log.events if e.code == "informe-icen-implausible").message


def test_oisst_in_agreement_lets_it_through():
    b = _builder(oisst={"2026-09": 4.6, "2026-10": 5.0, "2026-11": 5.3})
    b.informe(_informe())
    assert b.series["icen"]["latest"]["informeOfficial"]["period"] == "2026-10"


def test_month_helpers_cross_the_year():
    assert obs._shift_month("2026-12", 1) == "2027-01" and obs._shift_month("2027-01", -1) == "2026-12"
    assert obs._months_between("2026-11", "2027-02") == 3


@pytest.mark.parametrize("code", sorted(obs.INFORME_INDEX_BLOCKERS))
def test_an_index_table_that_failed_validation_is_not_published(code):
    inf = _informe()
    inf["issues"] = [*inf.get("issues", []), {"severity": "error", "code": code, "message": "x"}]
    b = _builder()
    b.informe(inf)
    assert "informeOfficial" not in b.series["icen"]["latest"]


def test_an_error_in_another_section_does_not_hold_it_back():
    inf = _informe()
    inf["issues"] = [*inf.get("issues", []), {"severity": "error", "code": "informe-schema-thermocline", "message": "x"}]
    b = _builder()
    b.informe(inf)
    assert b.series["icen"]["latest"]["informeOfficial"]["value"] == 5.08
