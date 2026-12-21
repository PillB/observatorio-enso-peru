"""Tercera ronda de la auditoría de fuentes (14 dic 2026): lo que la investigación anterior no había visto.

* Las anomalías de alisios a 850 hPa de CPC están en base 1981–2010 (``Readme.index.shtml``) y el sitio las rotulaba
  1991–2020 sin cambiarlas: en 1991–2020 promedian hasta +1,11 m/s (Pacífico occidental, diciembre).
* El informe técnico N° 21-2026 copió el título del N° 20 («entre noviembre de 2026 y agosto de 2027») pero sus
  columnas empiezan en diciembre y terminan con «Verano»: el sitio publicaba las probabilidades corridas un mes y
  el verano como si fuera agosto (las sumas daban 100, así que ningún control lo veía).
* El comunicado N° 22-2026 dice la perspectiva costera con otras palabras («alcanzaría una intensidad superior a otros
  eventos extraordinarios»): no se leía y nada avisaba, porque el detector buscaba «evento» en singular.
* El ICEN del IGP se contrasta solo con Niño 1+2 OISST, y el Niño 3.4 de PSL con el de CPC dentro del Builder.

Los números esperados salen de los archivos reales, no del código bajo prueba."""

from __future__ import annotations

import gzip
import json
from datetime import date
from pathlib import Path

import pytest

from enso import drift
from enso import observatory as obs
from enso import reports as R
from enso.feeds import cpc, peru

SRC = Path(__file__).parent / "fixtures" / "sources"
REP = Path(__file__).parent / "fixtures" / "reports"


def _builder(**data) -> obs.Builder:
    acq = {sid: obs.Acquired(obs.SOURCE_BY_ID[sid], data=d, ok=True) for sid, d in data.items()}
    return obs.Builder(acq, obs.EventLog(), date(2026, 12, 14))


def _codes(b: obs.Builder) -> list[str]:
    return [e.code for e in b.log.events]


# --- Alisios: base 1981–2010 llevada a 1991–2020 -------------------------------------------------------------------

def _wpac() -> dict:
    return cpc.parse_year_matrix((SRC / "cpc-wpac850.txt").read_text(), lo=-30, hi=30, name="wpac850").data


def test_cpc_wind_anomaly_is_in_the_1981_2010_base():
    """El dato de partida: la anomalía de CPC promedia cero en 1981–2010, no en 1991–2020."""
    raw = _wpac()["anomaly"]
    assert drift.base_offsets(raw, (1981, 2010)) == []
    bad = dict(drift.base_offsets(raw, (1991, 2020)))
    assert bad[12] == pytest.approx(1.11, abs=0.01) and bad[11] == pytest.approx(0.98, abs=0.01)


def test_published_wind_anomaly_is_rebased_to_1991_2020():
    b = _builder(**{"cpc-wpac850": _wpac()})
    b._wind_series()
    s = b.series["wpac850_anom"]
    assert s["climatology"] == "1991–2020"
    assert drift.base_offsets(s["points"], (1991, 2020)) == []
    sep = next(p["value"] for p in s["points"] if p["period"] == "2026-09")
    # CPC: −5,3 m/s en base 1981–2010; la media de setiembre 1991–2020 de esa anomalía es +0,11.
    assert sep == pytest.approx(-5.41, abs=0.01)
    assert "CORe" in s["description"] and "1981–2010" in s["description"]
    b._verify_bases()
    assert "base-mismatch" not in _codes(b)


def test_a_series_whose_label_lies_about_its_base_is_flagged():
    b = _builder()
    raw = _wpac()["anomaly"]
    b.add_series("wpac850_anom", raw, label="Alisios", units="m_per_s", scope="basin", source="cpc-wpac850",
                 frequency="mensual", slo_days=50, description="", climatology="1991–2020", history_from="1979-01")
    b._verify_bases()
    ev = [e for e in b.log.events if e.code == "base-mismatch"]
    assert len(ev) == 1 and "mes 12: +1.11" in ev[0].message


@pytest.mark.parametrize("offset, flagged", [(0.15, False), (0.16, True)])
def test_base_tolerance_edge(offset, flagged):
    pts = [{"period": f"{y}-{m:02d}", "value": offset if m == 1 else 0.0} for y in range(1991, 2021) for m in range(1, 13)]
    assert bool(drift.base_offsets(pts, (1991, 2020))) is flagged


@pytest.mark.parametrize("years, judged", [(23, False), (24, True)])
def test_base_coverage_edge(years, judged):
    """Con menos del 80 % de los años de la base (24 de 30) el mes no se juzga."""
    pts = [{"period": f"{y}-01", "value": 1.0} for y in range(1991, 1991 + years)]
    assert bool(drift.base_offsets(pts, (1991, 2020))) is judged


# --- Probabilidades mensuales del informe técnico ------------------------------------------------------------------

def _tables(name: str):
    d = json.loads(gzip.open(REP / name, "rt", encoding="utf-8").read())
    return R.parse_probability_tables(R.Paged(d["pages"] if isinstance(d, dict) else d))


@pytest.fixture(scope="module")
def n21():
    tables, problems = _tables("informe-tecnico-enfen-ano-12-n21-al-27-noviembre-2026.pages.json.gz")
    return {t["region"]: t for t in tables}, problems


def test_informe_21_columns_follow_the_header_not_the_copied_title(n21):
    n34 = n21[0]["nino34"]
    assert (n34["months"][0], n34["months"][-1], len(n34["months"])) == ("2026-12", "2027-08", 9)
    # Fila «Cálida Muy Fuerte 92 78 46 22 5 1 0 0 0  54»: diciembre 92 %, agosto 0 %, verano 54 %.
    assert (n34["categories"]["calida_muy_fuerte"][0], n34["categories"]["calida_muy_fuerte"][-1]) == (92, 0)


def test_informe_21_summer_column(n21):
    assert n21[0]["nino34"]["summer"] == {"fria_fuerte": 0, "fria_moderada": 0, "fria_debil": 0, "neutro": 0,
                                          "calida_debil": 0, "calida_moderada": 9, "calida_fuerte": 37,
                                          "calida_muy_fuerte": 54}
    n12 = n21[0]["nino12"]
    assert (n12["summer"]["calida_extraordinaria"], n12["categories"]["calida_extraordinaria"][0]) == (70, 98)


def test_informe_21_title_header_mismatch_is_reported(n21):
    want = "nino34: el título dice 2026-11 a 2027-08 y el encabezado de la tabla, 2026-12 a 2027-08; se usan los meses del encabezado"
    assert want in n21[1]


def test_informe_20_mixed_case_summer_column_is_read():
    """«Verano» (no «VERANO»): antes se perdía y la tabla se leía bien solo porque tenía un mes más."""
    tables, problems = _tables("informe-tecnico-enfen-ano-12-n20-al-11-noviembre-2026.pages.json.gz")
    n34 = next(t for t in tables if t["region"] == "nino34")
    assert n34["months"][0] == "2026-11" and len(n34["months"]) == 10
    assert n34["summer"] is not None and sum(n34["summer"].values()) == 100
    assert problems == []


def test_header_split_over_several_lines_still_gives_the_title_months():
    """Informe N° 14-2025: «Diciembre (%) Enero (%) Febrero (%) …» partido en renglones."""
    tables, problems = _tables("informe-tecnico-enfen-ano-11-n14-al-16-de-diciembre-de-2025.pages.json.gz")
    assert {t["months"][0] for t in tables} == {"2025-12"} and {len(t["months"]) for t in tables} == {9}
    assert problems == []


# --- Comunicado N° 22-2026 ----------------------------------------------------------------------------------------

@pytest.fixture(scope="module")
def c22() -> str:
    return peru.pdf_text((REP / "comunicado-enfen-22-2026.pdf").read_bytes())


def test_c22_headline_over_two_lines_is_one_sentence(c22):
    s = peru.parse_enfen_communique(c22).data["summary"]
    assert s.startswith("La magnitud extraordinaria sin precedentes de El Niño Costero podría extenderse hasta marzo 2027. ")
    assert "podría." not in s and "EXTENDERSE" not in s


def test_c22_coastal_outlook_is_read(c22):
    out = {o["region"]: o for o in R.communique_outlook(c22, "Alerta de El Niño Costero")}
    assert (out["nino12"]["magnitude"], out["nino12"]["until"], out["nino12"]["then"]) == ("extraordinaria", "2027-03", "fuerte")
    assert "disminuya a una magnitud fuerte" in out["nino12"]["quote"]
    assert (out["nino34"]["magnitude"], out["nino34"]["until"], out["nino34"]["then"]) == ("muy_fuerte", "2027-01", None)
    assert R.outlook_unread(c22, list(out.values())) == []


def test_c22_coastal_sentence_alone_is_reported_unread(c22):
    """Si la perspectiva costera no se lee, el detector la ve («eventos», en plural)."""
    n34 = [o for o in R.communique_outlook(c22, "Alerta de El Niño Costero") if o["region"] == "nino34"]
    assert R.outlook_unread(c22, n34) == ["nino12"]


def test_summer_without_any_year_is_not_guessed():
    text = ("El Niño Costero (región Niño 1+2) durante el próximo verano alcanzaría una intensidad superior a otros "
            "eventos extraordinarios. Se espera que el evento disminuya a una magnitud fuerte entre abril y mayo.")
    (o,) = R.communique_outlook(text, "Alerta de El Niño Costero")
    assert (o["magnitude"], o["until"], o["then"]) == ("extraordinaria", None, "fuerte")


def test_next_sentence_about_another_region_is_not_borrowed():
    text = ("El Niño Costero (región Niño 1+2) mantendría una magnitud extraordinaria hasta marzo de 2027. "
            "El Niño en la región Niño 3.4 pasaría a moderada en mayo de 2027.")
    out = {o["region"]: o for o in R.communique_outlook(text, "Alerta de El Niño Costero")}
    assert out["nino12"]["then"] is None


# --- Contrastes entre fuentes dentro del Builder -------------------------------------------------------------------

def _icen_oisst(icen_sep: float, oi_sep: float = 4.69) -> obs.Builder:
    b = _builder()
    pts = lambda vals: [{"period": k, "value": v} for k, v in vals.items()]  # noqa: E731
    # OISST Niño 1+2 de sstoi.indices (14 dic 2026): agosto 4,08, setiembre 4,69, octubre 5,25 → media 4,673.
    b.add_series("nino12_oisst", pts({"2026-08": 4.08, "2026-09": oi_sep, "2026-10": 5.25}), label="OISST",
                 units="degC", scope="coastal", source="cpc-sstoi", frequency="mensual", slo_days=50, description="")
    b.add_series("icen", pts({"2026-08": 3.98, "2026-09": icen_sep}), label="ICEN", units="degC", scope="coastal",
                 source="igp-icen", frequency="mensual", slo_days=110, description="")
    b._corroborate_icen()
    return b


def test_oisst_values_in_the_test_match_the_fixture():
    oi = cpc.parse_nino_monthly((SRC / "cpc-sstoi-20261214.indices").read_text(), name="sstoi").data["anom"]["nino12"]
    got = {p["period"]: p["value"] for p in oi}
    assert (got["2026-08"], got["2026-09"], got["2026-10"]) == (4.08, 4.69, 5.25)


@pytest.mark.parametrize("icen, flagged", [(4.50, False), (5.67, False), (5.68, True), (3.68, False), (3.67, True)])
def test_icen_against_oisst_edges(icen, flagged):
    """4,50 es el ICEN real (−0,17 de OISST). El límite es 1,0 °C a cada lado de 4,6733."""
    assert ("icen-uncorroborated" in _codes(_icen_oisst(icen))) is flagged


def test_icen_against_oisst_exactly_at_the_limit_is_not_flagged():
    """OISST de setiembre 4,68 → media 4,67; ICEN 5,67 se aparta exactamente 1,0 °C."""
    assert "icen-uncorroborated" not in _codes(_icen_oisst(5.67, oi_sep=4.68))
    assert "icen-uncorroborated" in _codes(_icen_oisst(5.68, oi_sep=4.68))


def _nino34(**data) -> tuple[dict, obs.Builder]:
    b = _builder(**data)
    b._ersst_series()
    return {p["period"]: p["value"] for p in b.series["nino34"]["points"]}, b


def test_psl_nino34_that_breaks_from_cpc_follows_cpc_and_says_so():
    """PSL publicó octubre de 2026 en 2,72 (base 1981–2010) y CPC en 2,83, cuando cada mes los dos archivos difieren en
    una cantidad fija: el sitio publica el valor de CPC llevado a la base de PSL (con él calcula CPC el ONI y el RONI)
    y lo deja anotado sin abrir un aviso cada día (#188). Los demás meses no cambian."""
    psl = cpc.parse_psl_matrix((SRC / "psl-nina34-20261214.anom.data").read_text(), name="ersst6-nino34").data
    det = cpc.parse_monthly_anom((SRC / "cpc-detrend-nino34.txt").read_text(), name="nino34-detrend").data
    before, _ = _nino34(**{"psl-ersst6-nino34": psl})
    after, b = _nino34(**{"psl-ersst6-nino34": psl, "cpc-nino34-detrend": det})
    (ev,) = [e for e in b.log.events if e.code == "nino34-products-disagree"]
    assert "2026-10" in ev.message and ev.source == "psl-ersst6-nino34" and ev.severity == "info"
    assert "Se publica el valor de CPC" in ev.message
    # PSL (llevado a 1991–2020) − CPC en octubre: −0,05 °C habitual en 2016–2025, −0,19 °C en 2026.
    assert (before["2026-10"], after["2026-10"]) == (2.64, 2.78)
    after.pop("2026-10"), before.pop("2026-10")
    assert after == before


def test_build_series_flags_a_source_that_silently_changes_its_base():
    """Si CPC pasara el contenido de calor a 1991–2020 sin avisar, el sitio seguiría diciendo «1981–2010»."""
    heat = cpc.parse_heat_content((SRC / "cpc-heat-content.txt").read_text()).data
    assert "base-mismatch" not in _codes(_built(**{"cpc-heat": heat}))
    moved = {k: cpc.rebase_anomalies(v, (1991, 2020)) if isinstance(v, list) else v for k, v in heat.items()}
    ev = [e for e in _built(**{"cpc-heat": moved}).log.events if e.code == "base-mismatch"]
    assert ev and all(e.source == "cpc-heat" and "1981–2010" in e.message for e in ev)


def _built(**data) -> obs.Builder:
    b = _builder(**data)
    b.build_series()
    return b


def test_build_series_checks_the_real_icen_against_the_real_oisst():
    icen = peru.parse_icen_txt((SRC / "igp-icen-20261214.txt").read_text(encoding="utf-8")).data
    oi = cpc.parse_nino_monthly((SRC / "cpc-sstoi-20261214.indices").read_text(), name="sstoi").data
    assert icen[-1] == {"period": "2026-09", "value": 4.5}
    assert "icen-uncorroborated" not in _codes(_built(**{"igp-icen": icen, "cpc-sstoi": oi}))
    wrong = icen[:-1] + [{"period": "2026-09", "value": -4.5}]  # el signo perdido del ataque de la ronda 2
    assert "icen-uncorroborated" in _codes(_built(**{"igp-icen": wrong, "cpc-sstoi": oi}))
