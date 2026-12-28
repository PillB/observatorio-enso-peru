"""Clasificaciones, señal GRD, eventos, SOI Troup y publicación completa."""

from __future__ import annotations

import json
import shutil
from datetime import date
from pathlib import Path

import pytest
import yaml

from conftest import FIX, ROOT, history, read
from enso import observatory as obs
from enso import signals as sig
from enso.feeds import cpc, peru


# ---------------------------------------------------------------------------
# ICEN (Nota Técnica ENFEN 01-2024)
# ---------------------------------------------------------------------------
@pytest.mark.parametrize("v,expected", [
    (-1.31, "Fría fuerte"), (-1.3, "Fría moderada"), (-1.11, "Fría moderada"), (-1.1, "Fría débil"),
    (-0.71, "Fría débil"), (-0.7, "Neutra"), (0.0, "Neutra"), (0.5, "Neutra"), (0.51, "Cálida débil"),
    (1.3, "Cálida débil"), (1.31, "Cálida moderada"), (2.1, "Cálida moderada"), (2.11, "Cálida fuerte"),
    (3.5, "Cálida fuerte"), (3.51, "Cálida extraordinaria"),
])
def test_icen_category_edges(v, expected):
    assert sig.icen_category(v)["short"] == expected


def test_icen_policy_document_matches_code():
    doc = yaml.safe_load((ROOT.parent / "config" / "threshold-policies" / "enfen-icen-2024.yaml").read_text(encoding="utf-8"))
    for c in doc["categories"]:
        for v in c["examples"]:
            assert sig.icen_category(v)["short"] == c["label"], (c["label"], v)


def test_events_match_enfen_record():
    """Backtest contra la lista oficial de eventos del IGP/ENFEN."""
    pts = peru.parse_icen_txt(read(FIX / "igp-icen.txt")).data
    ev = {e["start"][:4]: e for e in sig.icen_events(pts) if e["phase"] == "warm"}
    assert ev["1982"]["magnitude"] == "extraordinaria"
    assert ev["1997"]["magnitude"] == "extraordinaria" and ev["1997"]["months"] >= 15
    assert ev["2015"]["magnitude"] == "fuerte"
    assert ev["2017"]["magnitude"] == "moderada"
    assert ev["2023"]["magnitude"] == "fuerte"
    assert sum(e["ongoing"] for e in sig.icen_events(pts)) <= 1


def test_events_need_three_consecutive_months():
    pts = [{"period": f"2020-{m:02d}", "value": v} for m, v in zip(range(1, 7), [0.9, 0.9, 0.2, 0.9, 0.9, 0.9])]
    ev = sig.icen_events(pts)
    assert len(ev) == 1 and ev[0]["start"] == "2020-04" and ev[0]["months"] == 3


# ---------------------------------------------------------------------------
# Señal GRD
# ---------------------------------------------------------------------------
def grd(**inputs):
    return {s["id"]: s for s in sig.grd_signals({k: {"value": v, "period": "2026-09", "source": "t"} for k, v in inputs.items()})["signals"]}


def test_grd_transcription():
    s = grd(coastal_sst=0.0, basin_sst=1.2, soi_troup=-14.5)
    assert s["coastal_sst"]["level"] == "ok"
    assert s["basin_sst"]["level"] == "watch"
    assert s["soi_troup"]["level"] == "alert"
    assert grd(coastal_sst=2.7)["coastal_sst"]["level"] == "alert"
    assert grd(coastal_sst=1.3)["coastal_sst"]["level"] == "watch"


@pytest.mark.parametrize("v,level", [(2.0, "watch"), (2.1, "unclassified"), (2.11, "alert")])
def test_grd_coastal_red_is_strictly_above_2_1(v, level):
    """La imagen dice «Mayor a +2.1 °C» (como «> +1.5» en la cuenca y «Mayor +50 m» en la termoclina): +2,1 justo
    no es rojo, y la base que muestra el sitio («rojo > +2,1 °C») dice lo mismo que la regla."""
    s = grd(coastal_sst=v)["coastal_sst"]
    assert s["level"] == level
    assert "rojo > +2,1" in s["basis"]


@pytest.mark.parametrize("key,v", [("coastal_sst", 1.0), ("coastal_sst", 2.05), ("coastal_sst", -0.9),
                                   ("basin_sst", 0.8), ("basin_sst", -0.6), ("soi_troup", 9.0)])
def test_grd_gaps_are_never_green(key, v):
    s = grd(**{key: v})[key]
    assert s["level"] == "unclassified" and s["reason"]


def test_grd_stale_and_missing_have_no_colour():
    out = {s["id"]: s for s in sig.grd_signals({"coastal_sst": {"value": 3.0, "period": "2025-01", "stale": True}})["signals"]}
    assert out["coastal_sst"]["level"] == "na"
    assert out["d20_coastal"]["level"] == "na" and "D20" in out["d20_coastal"]["reason"]


def _winds(policy, **values):
    out = sig.grd_signals({k: {"value": v, "period": "2026-09", "source": "t"} for k, v in values.items()}, policy)
    return {s["id"]: s for s in out["signals"]}


@pytest.mark.parametrize("v,direction", [(3.0, "Este a oeste"), (0.0, "Este a oeste"), (-0.4, "Oeste a este"),
                                         (-9.0, "Oeste a este")])
def test_grd_wind_has_a_direction_but_no_colour_until_the_team_confirms_the_rule(v, direction):
    """La política del equipo GRD pide no automatizar la regla de vientos hasta confirmar región, nivel, duración y demás
    (y es un requisito P0 del propietario). Antes esta prueba exigía verde y rojo: el 25-12-2026, con El Niño en curso,
    el sitio pintaba de verde «rango normal» el dato oriental (+3,0 m/s). Se sigue viendo el dato y su dirección."""
    for key in ("wind_coastal", "wind_global"):
        s = grd(**{key: v})[key]
        assert s["value"] == v and s["direction"] == direction
        assert s["level"] == "unclassified" and s["label"] == sig.LABEL_UNCONFIRMED
        assert "región" in s["reason"] and "duración" in s["reason"] and "magnitud" in s["reason"]


def test_grd_wind_region_names_the_place_the_index_measures():
    # epac850 mide 135°O–120°O (cabecera del archivo del CPC), a más de 4000 km del Perú: no es «Niño Costero» a secas.
    s = grd(wind_coastal=3.0, wind_global=-1.2)
    assert "135°O–120°O" in s["wind_coastal"]["region"] and "175°O–140°O" in s["wind_global"]["region"]


def test_grd_policy_lists_every_point_the_wind_rule_needs():
    winds = sig.load_policy()["winds"]
    assert set(winds["confirmed"]) == set(sig.WIND_APPLIED) and len(sig.WIND_APPLIED) == 7


@pytest.mark.parametrize("automated,change,coloured", [
    (True, {}, True),                                     # el equipo confirmó lo que el código aplica: vuelve a pintar
    (False, {}, False),
    (None, {}, False),                                    # sin decisión escrita no hay color
    ("no", {}, False),                                    # un texto no es un sí
    *((True, {k: None}, False) for k in sig.WIND_APPLIED),              # falta un punto, cualquiera
    *((True, {k: "otra cosa"}, False) for k in sig.WIND_APPLIED),       # confirmado, pero el código no lo aplica
    (True, {"magnitud mínima": 2.0}, False),              # un número, como lo escribiría cualquiera en el YAML
])
def test_grd_wind_colour_needs_a_yes_and_the_seven_points_the_code_applies(automated, change, coloured):
    """Con ``automated: true`` y «anomalía», «superficie» y «2 m/s» confirmados, −0,1 m/s observados a 850 hPa salían
    rojos: seguir las instrucciones del archivo publicaba un color que el equipo no definió (revisión ARC)."""
    policy = sig.load_policy()
    policy["winds"].update(automated=automated, confirmed={**sig.WIND_APPLIED, **change})
    s = _winds(policy, wind_coastal=3.8, wind_global=-0.4)
    assert [s["wind_coastal"]["level"], s["wind_global"]["level"]] == (["ok", "alert"] if coloured else ["unclassified"] * 2)
    assert s["wind_global"]["basis"].startswith("Regla: " if coloured else "Regla sin aplicar: ")
    if "otra cosa" in change.values():
        assert "aún no sabe aplicar" in s["wind_global"]["reason"] and "otra cosa" in s["wind_global"]["reason"]


def test_grd_wind_without_the_list_of_points_has_no_colour():
    policy = sig.load_policy()
    policy["winds"] = {"automated": True}  # una política vieja, o la sección escrita a medias
    assert _winds(policy, wind_global=-0.4)["wind_global"]["level"] == "unclassified"


def test_grd_says_it_is_a_draft_and_which_choices_are_the_observatorys():
    """El asistente muestra solo este aviso y los niveles: sin él, un color de una tabla en borrador parecía firme."""
    policy = sig.load_policy()
    assert policy["approval_status"] == "DRAFT" and "borrador" in sig.grd_signals({}, policy)["disclaimer"]
    policy["approval_status"] = "APPROVED"
    assert "borrador" not in sig.grd_signals({}, policy)["disclaimer"]
    s = grd(coastal_sst=2.7, soi_troup=-14.5)
    assert "pendiente de confirmación" in s["coastal_sst"]["reason"] and "pendiente de confirmación" in s["soi_troup"]["reason"]
    assert "Costero" not in s["soi_troup"]["region"]  # la política pide no crear un «SOI costero»


def test_grd_wind_without_data_or_stale_says_so_before_the_pending_rule():
    s = grd()["wind_coastal"]
    assert (s["level"], s["direction"]) == ("na", None)
    old = sig.grd_signals({"wind_coastal": {"value": 3.0, "period": "2025-01", "stale": True}})["signals"]
    s = next(x for x in old if x["id"] == "wind_coastal")
    assert s["level"] == "na" and "vigencia" in s["reason"]


# ---------------------------------------------------------------------------
# SOI en escala Troup frente a la Oficina de Meteorología de Australia
# ---------------------------------------------------------------------------
def _bom(text):
    """SOI de 30 días de BoM (``inicio,fin,valor``): se toman las ventanas que
    cubren exactamente un mes calendario, equivalentes al SOI mensual."""
    import calendar

    out = {}
    for line in text.splitlines():
        x = line.strip().split(",")
        if len(x) != 3 or not x[0].isdigit():
            continue
        s, e, v = x
        if s[6:] == "01" and s[:6] == e[:6] and int(e[6:]) == calendar.monthrange(int(e[:4]), int(e[4:6]))[1]:
            out[f"{e[:4]}-{e[4:6]}"] = float(v)
    return out


@pytest.fixture(scope="module")
def troup_and_bom():
    """El SOI Troup propio y el de BoM, en los meses que tienen los dos."""
    t = cpc.parse_year_matrix(read(FIX / "cpc-tahiti.txt"), lo=-50, hi=1100, name="tahiti").data
    d = cpc.parse_year_matrix(read(FIX / "cpc-darwin.txt"), lo=-50, hi=1100, name="darwin").data
    tp = t.get("original") or next(iter(t.values()))
    dp = d.get("original") or next(iter(d.values()))
    ours = {p["period"]: p["value"] for p in obs.troup_soi(tp, dp)}
    bom = {}
    for path in history("bom-soi"):
        bom.update(_bom(read(path)))
    return ours, bom, sorted(set(ours) & set(bom))


def test_troup_soi_agrees_with_bom_archive(troup_and_bom):
    ours, bom, common = troup_and_bom
    assert len(common) >= 40
    diffs = [abs(ours[k] - bom[k]) for k in common]
    same_sign = sum((ours[k] < 0) == (bom[k] < 0) for k in common if abs(bom[k]) > 7) / max(1, sum(abs(bom[k]) > 7 for k in common))
    assert sum(diffs) / len(diffs) < 1.2, "SOI Troup difiere demasiado del de BoM"
    assert same_sign > 0.95, "las fases ±7 deben coincidir con BoM"


def test_troup_soi_has_the_phase_of_bom_in_62_of_64_months(troup_and_bom):
    """docs/metodologia.md decía que la fase «coincide», sin más; en los otros dos meses el valor cae al borde del corte."""
    ours, bom, common = troup_and_bom
    phase = lambda v: (v > 7) - (v < -7)  # noqa: E731
    assert (len(common), [k for k in common if phase(ours[k]) != phase(bom[k])]) == (64, ["2008-04", "2012-04"])


# ---------------------------------------------------------------------------
# Publicación completa sin red
# ---------------------------------------------------------------------------
@pytest.fixture(scope="module")
def pub(tmp_path_factory):
    out = tmp_path_factory.mktemp("pub") / "data"
    res = obs.run(out, None, fixtures=FIX)
    return out, res


def test_publication_is_coherent(pub):
    out, res = pub
    ids = {json.loads(p.read_text(encoding="utf-8"))["publicationId"] for p in out.rglob("*.json")
           if "archive/sources" not in p.as_posix()}  # copias de terceros, tal como se bajaron
    assert ids == {res["publicationId"]}
    man = json.loads((out / "manifest.json").read_text(encoding="utf-8"))
    for f in man["files"]:
        assert (out / f).exists(), f


def test_publication_contents(pub):
    out, _ = pub
    d = json.loads((out / "dashboard.json").read_text(encoding="utf-8"))
    assert d["official"]["noaa"]["status"]
    for k in ("icen", "roni", "nino12_oisst", "nino34_oisst", "soi_troup", "cpac850", "heat_180w100w"):
        assert d["series"][k]["latest"]["value"] is not None, k
    assert d["series"]["icen"]["latest"]["category"]["short"] == sig.icen_category(d["series"]["icen"]["latest"]["value"])["short"]
    assert len(d["grd"]["signals"]) == 7
    assert any(e["ongoing"] for e in d["events"])
    assert d["weekly"]["nino12"]["latest"]["date"] >= "2026-10-01"
    # No hay campos inventados ni archivos sintéticos del prototipo.
    # ERSSTv6 alimenta Niño 1+2 y 3.4 mensuales; no se publica un ICEN estimado
    # con él porque difiere del oficial hasta 0,7 °C.
    assert d["series"]["nino12"]["source"] == "psl-ersst6-nino12"
    assert "icen_calc" not in d["series"]
    for legacy in ("all-series.json", "latest-grid.json", "forecasts.json", "regional-impact.json"):
        assert not (out / legacy).exists()


def test_stale_official_status_is_flagged(pub):
    """El último PDF disponible en fixtures es anterior al listado: no puede mostrarse como vigente."""
    out, _ = pub
    e = json.loads((out / "dashboard.json").read_text(encoding="utf-8"))["official"]["enfen"]
    assert e["stale"] is True


def test_csv_formula_injection():
    assert obs.csv_safe("=HYPERLINK(1)") == "'=HYPERLINK(1)"
    assert obs.csv_safe("@SUM(A1)") == "'@SUM(A1)"
    assert obs.csv_safe(-1.5) == "-1.5"
    assert obs.csv_safe("+2.3") == "+2.3"


def test_csv_outputs(pub):
    out, _ = pub
    head = (out / "csv" / "icen.csv").read_text(encoding="utf-8").splitlines()[0]
    assert head == "periodo,valor,unidad,serie,fuente,publicacion"
    assert (out / "csv" / "semanal-regiones-nino.csv").exists()


def test_failed_source_keeps_last_valid_value(pub, tmp_path):
    """Si una fuente falla, se conserva el último dato de la publicación anterior y se registra."""
    prev, _ = pub
    fx = tmp_path / "fx"
    shutil.copytree(FIX, fx, ignore=shutil.ignore_patterns("history"))
    (fx / "igp-icen.txt").unlink()
    idx = json.loads((fx / "index.json").read_text(encoding="utf-8"))
    idx["entries"] = [e for e in idx["entries"] if e.get("file") != "igp-icen.txt"]
    (fx / "index.json").write_text(json.dumps(idx), encoding="utf-8")
    out = tmp_path / "data"
    obs.run(out, str(prev), fixtures=fx)
    d = json.loads((out / "dashboard.json").read_text(encoding="utf-8"))
    assert d["series"]["icen"]["latest"]["carried"] is True
    rep = json.loads((out / "run-report.json").read_text(encoding="utf-8"))
    codes = {(e["source"], e["code"]) for e in rep["events"]}
    assert ("igp-icen", "unreachable") in codes and ("igp-icen", "carried-forward") in codes


def test_format_drift_is_detected(pub, tmp_path):
    prev, _ = pub
    s = json.loads((prev / "sources" / "cpc-roni.json").read_text(encoding="utf-8"))
    s["fingerprint"] = "otra-huella"
    p2 = tmp_path / "prev"
    shutil.copytree(prev, p2)
    (p2 / "sources" / "cpc-roni.json").write_text(json.dumps(s), encoding="utf-8")
    out = tmp_path / "data"
    obs.run(out, str(p2), fixtures=FIX)
    rep = json.loads((out / "run-report.json").read_text(encoding="utf-8"))
    assert any(e["source"] == "cpc-roni" and e["code"] == "format-drift" for e in rep["events"])


def test_a_different_url_of_the_same_source_is_not_format_drift(pub, tmp_path):
    """La huella anterior la dio otra URL de la fuente (como la API de WordPress del ENFEN frente a su listado):
    otro formato, no un cambio de formato."""
    prev, _ = pub
    s = json.loads((prev / "sources" / "cpc-roni.json").read_text(encoding="utf-8"))
    s["fingerprint"], s["url"] = "otra-huella", "https://www.cpc.ncep.noaa.gov/otra-url-de-la-fuente"
    del s["fingerprintUrl"]  # como una publicación de antes de «fingerprintUrl»: vale «url»
    p2 = tmp_path / "prev"
    shutil.copytree(prev, p2)
    (p2 / "sources" / "cpc-roni.json").write_text(json.dumps(s), encoding="utf-8")
    out = tmp_path / "data"
    obs.run(out, str(p2), fixtures=FIX)
    rep = json.loads((out / "run-report.json").read_text(encoding="utf-8"))
    assert not any(e["source"] == "cpc-roni" and e["code"] == "format-drift" for e in rep["events"])
    sources = json.loads((out / "sources.json").read_text(encoding="utf-8"))["sources"]
    roni = next(h for h in sources if h["id"] == "cpc-roni")
    assert roni["formatDrift"] is False


def _without_fixture(tmp_path: Path, sid: str) -> Path:
    """Copia de las capturas sin la de ``sid`` (ni las históricas): esa fuente no responde."""
    src = next(s for s in obs.SOURCES if s.id == sid)
    fx = tmp_path / "fx"
    shutil.copytree(FIX, fx, ignore=shutil.ignore_patterns("history"))
    (fx / src.fixture).unlink()
    idx = json.loads((fx / "index.json").read_text(encoding="utf-8"))
    idx["entries"] = [e for e in idx["entries"] if e.get("file") != src.fixture]
    (fx / "index.json").write_text(json.dumps(idx), encoding="utf-8")
    return fx


def test_a_carried_day_keeps_the_url_that_gave_the_fingerprint(pub, tmp_path):
    """Revisión (#29): un día en que la fuente se arrastraba guardaba «url» vacía, y al día siguiente cualquier URL se
    comparaba con la huella vieja. Ahora «fingerprintUrl» guarda la URL que dio la huella: A (huella 1), un día
    arrastrado, B (huella 2) no es un cambio de formato; la misma URL con otra huella sí."""
    prev, _ = pub
    roni = next(s for s in obs.SOURCES if s.id == "cpc-roni")
    s = json.loads((prev / "sources" / "cpc-roni.json").read_text(encoding="utf-8"))
    s["fingerprint"], s["url"], s["fingerprintUrl"] = "huella-1", "https://cpc.example/A", "https://cpc.example/A"
    p1 = tmp_path / "run1"
    shutil.copytree(prev, p1)
    (p1 / "sources" / "cpc-roni.json").write_text(json.dumps(s), encoding="utf-8")
    p2 = tmp_path / "run2" / "data"
    obs.run(p2, str(p1), fixtures=_without_fixture(tmp_path, "cpc-roni"))
    carried = json.loads((p2 / "sources" / "cpc-roni.json").read_text(encoding="utf-8"))
    assert carried["carried"] is True and carried["url"] == ""  # «url» sigue diciendo que hoy no respondió
    assert carried["fingerprint"] == "huella-1" and carried["fingerprintUrl"] == "https://cpc.example/A"
    out = tmp_path / "run3" / "data"
    obs.run(out, str(p2), fixtures=FIX)  # responde roni.urls[0] (B), con su huella
    rep = json.loads((out / "run-report.json").read_text(encoding="utf-8"))
    assert not any(e["source"] == "cpc-roni" and e["code"] == "format-drift" for e in rep["events"])
    health = next(h for h in json.loads((out / "sources.json").read_text(encoding="utf-8"))["sources"] if h["id"] == "cpc-roni")
    assert health["formatDrift"] is False
    assert json.loads((out / "sources" / "cpc-roni.json").read_text(encoding="utf-8"))["fingerprintUrl"] == roni.urls[0]
    # Si la huella 1 la hubiera dado B, el cambio se avisa igual después del día arrastrado.
    carried["fingerprintUrl"] = roni.urls[0]
    (p2 / "sources" / "cpc-roni.json").write_text(json.dumps(carried), encoding="utf-8")
    out = tmp_path / "run3b" / "data"
    obs.run(out, str(p2), fixtures=FIX)
    rep = json.loads((out / "run-report.json").read_text(encoding="utf-8"))
    assert any(e["source"] == "cpc-roni" and e["code"] == "format-drift" and "huella-1" in e["message"]
               for e in rep["events"])


def test_a_communique_copy_that_could_not_be_carried_is_reported_once(pub, tmp_path):
    """Revisión: si el PDF archivado del comunicado vigente no se pudo arrastrar, su ruta seguía en
    sources/enfen-comunicados.json y cada corrida siguiente lo buscaba en un sitio que ya no lo tenía:
    «archive-carry-failed» se repetía hasta el próximo comunicado, diciendo que la anterior sí lo tenía."""
    prev, _ = pub
    p1 = tmp_path / "prev"
    shutil.copytree(prev, p1)
    rel = json.loads((p1 / "sources" / "enfen-comunicados.json").read_text(encoding="utf-8"))["data"]["latest"]["archive"]
    assert rel and (p1 / rel).exists()
    (p1 / rel).unlink()
    runs = []
    for k, base in enumerate((p1, None)):
        out = tmp_path / f"run{k}" / "data"
        obs.run(out, str(base or runs[-1]), fixtures=FIX)
        rep = json.loads((out / "run-report.json").read_text(encoding="utf-8"))
        runs.append(out)
        ev = [e for e in rep["events"] if e["code"] == "archive-carry-failed" and e["source"] == "enfen-comunicados"]
        assert len(ev) == (1 if k == 0 else 0), (k, ev)
    saved = json.loads((runs[0] / "sources" / "enfen-comunicados.json").read_text(encoding="utf-8"))["data"]["latest"]
    assert saved["archive"] is None and saved["id"]  # el comunicado sigue; solo su copia se perdió


def test_an_archived_copy_that_cannot_be_read_again_is_reported(pub, tmp_path):
    """Revisión: si la copia archivada que listaba la publicación anterior ya no se podía leer, el enlace se perdía
    sin aviso. Sigue sin publicarse (no hay archivo que servir), pero queda «archive-carry-failed» con su ruta."""
    prev, _ = pub
    p1 = tmp_path / "prev"
    shutil.copytree(prev, p1)
    rel = json.loads((p1 / "sources" / "cpc-roni.json").read_text(encoding="utf-8"))["archive"]["file"]
    (p1 / rel).unlink()
    out = tmp_path / "data"
    obs.run(out, str(p1), fixtures=_without_fixture(tmp_path, "cpc-roni"))
    rep = json.loads((out / "run-report.json").read_text(encoding="utf-8"))
    ev = [e for e in rep["events"] if e["code"] == "archive-carry-failed"]
    assert [(e["source"], e["severity"]) for e in ev] == [("cpc-roni", "warning")] and rel in ev[0]["message"]
    d = json.loads((out / "dashboard.json").read_text(encoding="utf-8"))
    assert d["sources"]["cpc-roni"]["archive"] is None and not (out / rel).exists()
    assert d["series"]["roni"]["latest"]["carried"] is True  # el dato sí se arrastra


def _parts_index(d: Path) -> dict:
    return json.loads((d / "news" / "partes.json").read_text(encoding="utf-8"))["files"]


def _same_parts(out: Path, prev: Path) -> None:
    """El histórico y sus CSV, en partes (enso.partes): las mismas partes, byte a byte, y ningún archivo entero."""
    idx_out, idx_prev = _parts_index(out), _parts_index(prev)
    assert idx_out == idx_prev and set(idx_out) >= {"news/items.jsonl", "news/items.csv"}
    paths = [e["path"] for f in idx_out.values() for e in f["parts"]]
    assert paths
    for p in paths:
        assert (out / p).read_bytes() == (prev / p).read_bytes(), p
    assert not (out / "news" / "items.jsonl").exists() and not (out / "news" / "items.csv").exists()


def test_a_run_without_news_serves_the_previous_news(pub, tmp_path):
    """Si las noticias no se leyeron (aquí, con --only), la publicación no se cae y sirve las anteriores:
    la siguiente corrida encuentra el histórico donde siempre."""
    prev, _ = pub
    out = tmp_path / "data"
    obs.run(out, str(prev), fixtures=FIX, only=["cpc-roni"])
    _same_parts(out, prev)
    stamp = ("schema", "publicationId", "generatedAt")
    for name in ("geo/overrides.json", "geo/items.json"):
        a, b = (json.loads((d / name).read_text(encoding="utf-8")) for d in (out, prev))
        assert {k: v for k, v in a.items() if k not in stamp} == {k: v for k, v in b.items() if k not in stamp}, name
    # El estado de los feeds dice de cuándo es y que esta corrida no agregó notas.
    feeds, before = (json.loads((d / "news" / "feeds.json").read_text(encoding="utf-8")) for d in (out, prev))
    assert feeds["carriedFrom"] == before["generatedAt"] and feeds["history"]["added"] == 0
    assert feeds["feeds"] == before["feeds"] and feeds["history"]["items"] == before["history"]["items"]
    # Los grupos enlazan a páginas del archivo que existen; la respuesta cruda de aquel día no se sirve.
    clusters = json.loads((out / "news" / "clusters.json").read_text(encoding="utf-8"))["clusters"]
    links = [link for c in clusters for link in c["links"]]
    assert links and not any("snapshot" in link for link in links)
    assert all((out / link["archive"].split("#")[0]).exists() for link in links if link.get("archive"))
    d = json.loads((out / "dashboard.json").read_text(encoding="utf-8"))
    assert d["news"]["items"] == json.loads((prev / "dashboard.json").read_text(encoding="utf-8"))["news"]["items"]
    man = json.loads((out / "manifest.json").read_text(encoding="utf-8"))
    assert {"news/partes.json", "news/partes/items-001.jsonl", "news/partes/items-001.csv"} <= set(man["files"])


def test_a_run_whose_news_failed_keeps_the_last_alerts_and_says_no_source_was_read(pub, tmp_path, monkeypatch):
    """Si leer las noticias falla, las alertas son las últimas conocidas y cada fuente de alertas figura
    como no leída (sin avisos no es sin peligro). Dos corridas así seguidas dicen de cuándo son las noticias."""
    prev, _ = pub

    def boom(*a, **kw):
        raise RuntimeError("simulado")

    monkeypatch.setattr(obs, "acquire_news", boom)
    out = tmp_path / "data"
    obs.run(out, str(prev), fixtures=FIX)
    groups = {g["id"]: g for g in json.loads((out / "feed.json").read_text(encoding="utf-8"))["groups"]}
    before = {g["id"]: g for g in json.loads((prev / "feed.json").read_text(encoding="utf-8"))["groups"]}
    assert groups["alertas"]["items"] and len(groups["alertas"]["items"]) == len(before["alertas"]["items"])
    assert groups["alertas"]["sources"] and not any(s["ok"] for s in groups["alertas"]["sources"])
    for it in groups["alertas"]["items"]:
        assert (out / it["archive"].split("#")[0]).exists()
    first = json.loads((out / "news" / "feeds.json").read_text(encoding="utf-8"))["carriedFrom"]
    again = tmp_path / "data2"
    obs.run(again, str(out), fixtures=FIX)
    assert json.loads((again / "news" / "feeds.json").read_text(encoding="utf-8"))["carriedFrom"] == first


def test_the_last_alerts_keep_their_place_corrections(pub, tmp_path, monkeypatch):
    """Revisión: en una corrida sin noticias las alertas salían del JSONL tal como se guardó, sin la ubicación
    rehecha ni las correcciones de la consola: un aviso corregido volvía a su lugar automático."""
    import shutil

    prev, _ = pub
    alert = next(g for g in json.loads((prev / "feed.json").read_text(encoding="utf-8"))["groups"]
                 if g["id"] == "alertas")["items"][0]
    fix = tmp_path / "fix"
    shutil.copytree(FIX, fix)

    def correct(**who):
        (fix / "geo-overrides.json").write_text(json.dumps({"overrides": [
            {"id": alert["id"].removeprefix("alert-"), "action": "set", "places": ["200101"], "rev": 1, **who}]}), encoding="utf-8")

    correct(admin=True)
    out = tmp_path / "data"
    obs.run(out, str(prev), fixtures=fix)

    def where(d):
        g = next(g for g in json.loads((d / "feed.json").read_text(encoding="utf-8"))["groups"] if g["id"] == "alertas")
        return next(i for i in g["items"] if i["id"] == alert["id"])["where"]

    assert where(out) == ["Piura (Piura)"] != alert["where"]
    # La misma corrección de una cuenta que solo revisa no mueve un aviso oficial, y la corrida lo dice.
    correct()
    held = tmp_path / "retenida"
    obs.run(held, str(prev), fixtures=fix)
    assert where(held) == alert["where"]
    codes = [e.get("code") for e in json.loads((held / "run-report.json").read_text(encoding="utf-8"))["events"]]
    assert "override-held-warning" in codes
    correct(admin=True)

    def boom(*a, **kw):
        raise RuntimeError("simulado")

    monkeypatch.setattr(obs, "acquire_news", boom)
    # Una corrida con capturas no le pide nada a la consola, aunque el entorno tenga su dirección.
    monkeypatch.setenv("GEO_OVERRIDES_URL", "http://127.0.0.1:9/api/geo/overrides")
    again = tmp_path / "data2"
    obs.run(again, str(out), fixtures=fix)
    assert where(again) == ["Piura (Piura)"]
    report = json.loads((again / "run-report.json").read_text(encoding="utf-8"))
    assert not any(e.get("code", "").startswith("overrides-") for e in report.get("events", []))


def test_a_failure_while_looking_for_the_latest_communique_does_not_stop_the_publication(pub, tmp_path, monkeypatch):
    prev, _ = pub

    def boom(*a, **kw):
        raise ValueError("simulado")

    monkeypatch.setattr(obs, "enfen_latest", boom)
    out = tmp_path / "data"
    obs.run(out, str(prev), fixtures=FIX)
    report = json.loads((out / "run-report.json").read_text(encoding="utf-8"))
    assert (out / "dashboard.json").exists()
    assert any(e.get("code") == "latest-exception" for e in report.get("events", []))


def test_the_enfen_communique_is_looked_up_before_the_other_official_sources(pub, tmp_path, monkeypatch):
    """Revisión 7: el tiempo de las fuentes oficiales es uno solo y el ENFEN se pedía al final: un día malo de NOAA
    (lento, 503 o 429) lo agotaba y el comunicado publicado ese día no se leía. Ahora se pide primero (con la
    búsqueda del último comunicado justo después), luego el ICEN y la Discussion; la publicación no cambia de orden."""
    prev, _ = pub
    order = []
    real_acquire, real_latest = obs.acquire, obs.enfen_latest
    monkeypatch.setattr(obs, "acquire", lambda src, *a, **k: order.append(src.id) or real_acquire(src, *a, **k))
    monkeypatch.setattr(obs, "enfen_latest", lambda *a, **k: order.append("latest") or real_latest(*a, **k))
    out = tmp_path / "data"
    obs.run(out, str(prev), fixtures=FIX)
    assert order[:4] == ["enfen-comunicados", "latest", "igp-icen", "cpc-ensodisc"]
    assert sorted(order[4:]) == sorted(s.id for s in obs.SOURCES if s.id not in obs.OFFICIAL_FIRST)
    reg = json.loads((out / "sources.json").read_text(encoding="utf-8"))
    ids = [s["id"] for s in reg["sources"]]
    assert ids == [s.id for s in obs.SOURCES if s.id in ids]


def test_raw_archive_skips_fixtures(tmp_path):
    a = obs.Acquired(obs.SOURCE_BY_ID["cpc-roni"], raw=b"datos", channel="direct", sha256="ab" * 32)
    b = obs.Acquired(obs.SOURCE_BY_ID["cpc-oni"], raw=b"datos", channel="fixture", sha256="cd" * 32)
    assert obs.archive_raw(tmp_path, {"cpc-roni": a, "cpc-oni": b}, date(2026, 10, 20)) == 1
    assert obs.archive_raw(tmp_path, {"cpc-roni": a}, date(2026, 10, 21)) == 0


def test_second_thursday():
    assert obs.second_thursday_after("2026-10-08", date(2026, 10, 20)) == "2026-11-12"


def test_archive_fallback_uses_existing_copy_when_save_fails():
    """Sin DNS hacia la fuente: se usa la copia del archivo (consulta CDX
    codificada) y, si pedir una copia nueva falla, se conserva la existente."""
    import httpx

    from enso.fetch import Fetcher

    seen = []

    def handler(req):
        u = str(req.url)
        seen.append(u)
        if "enfen.imarpe.gob.pe" in req.url.host:
            raise httpx.ConnectError("Temporary failure in name resolution")
        if "/cdx/" in u:
            return httpx.Response(200, json=[["urlkey", "timestamp", "original"],
                                             ["x", "20261014125242", "https://enfen.imarpe.gob.pe/comunicados/"]])
        if "/save/" in u:
            return httpx.Response(523)
        return httpx.Response(200, text="<html>listado</html>")

    f = Fetcher(retries=1, polite_delay=0, allow_save=True)
    f.client = httpx.Client(transport=httpx.MockTransport(handler))
    r = f.get(["https://enfen.imarpe.gob.pe/wp-json/wp/v2/posts?per_page=10&search=comunicado"], save=True)
    assert r.channel == "archive" and r.archived_at.startswith("2026-10-14")
    assert any("url=https%3A%2F%2Fenfen.imarpe.gob.pe%2Fwp-json%2Fwp%2Fv2%2Fposts%3Fper_page%3D10%26search%3Dcomunicado" in u for u in seen)
    assert any("/save/" in u for u in seen)


def test_every_link_has_an_archived_copy_on_the_site(pub):
    """Cada dato y noticia enlaza a una copia servida por el propio sitio, que existe."""
    out, _ = pub
    idx = json.loads((out / "archive" / "index.json").read_text(encoding="utf-8"))
    listed = {f["path"] for f in idx["files"]}
    for f in idx["files"]:
        assert (out / f["path"]).exists(), f
        assert f["path"].rsplit(".", 1)[-1] in {"pdf", "json", "csv", "txt", "html"}, f
    d = json.loads((out / "dashboard.json").read_text(encoding="utf-8"))
    assert d["official"]["enfen"]["archive"].endswith(".pdf")
    assert (out / d["official"]["enfen"]["archive"]).read_bytes()[:5] == b"%PDF-"
    assert d["official"]["noaa"]["archive"] in listed
    for sid, m in d["sources"].items():
        assert m["live"].startswith("http"), sid
        assert m["archive"] in listed, sid
    feed = json.loads((out / "feed.json").read_text(encoding="utf-8"))
    for g in feed["groups"]:
        for it in g["items"]:
            if it.get("url"):
                page, _, anchor = it.get("archive", "").partition("#")
                assert page in listed, it["id"]
                if anchor:  # las alertas enlazan a su entrada en la página del día del archivo de noticias
                    assert f'id="{anchor}"' in (out / page).read_text(encoding="utf-8")
                if it.get("snapshot"):
                    assert it["snapshot"] in listed
    alerts = next(g for g in feed["groups"] if g["id"] == "alertas")["items"]
    assert alerts and feed["groups"][0]["id"] == "alertas"
    assert any(it.get("snapshot") for it in alerts)
    clusters = json.loads((out / "news" / "clusters.json").read_text(encoding="utf-8"))["clusters"]
    assert clusters
    for c in clusters:
        for link in c["links"]:
            page, anchor = link["archive"].split("#")
            assert page in listed
            assert f'id="{anchor}"' in (out / page).read_text(encoding="utf-8")
            if link.get("snapshot"):
                assert link["snapshot"] in listed
    assert all("raw.githubusercontent" not in p and "data-archive" not in p for p in listed)
    # La validación de la publicación ignora las copias de terceros, pero no el índice.
    assert idx["publicationId"] == d["publicationId"]
