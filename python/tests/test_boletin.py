"""Boletín de eventos de El Niño (enso/boletin.py) con la publicación real del 10 de noviembre de 2026."""

from __future__ import annotations

import copy
import csv
import html
import io
import json
import re
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Optional

import pytest

from enso import boletin as B
from enso import observatory as O
from enso import severity as SV

FIX = Path(__file__).parent / "fixtures" / "boletin"
NOW = datetime(2026, 11, 10, 15, 31, 50, tzinfo=timezone.utc)


@pytest.fixture(scope="module")
def inputs():
    feed = json.loads((FIX / "feed-alertas-2026-11-10.json").read_text(encoding="utf-8"))
    off = json.loads((FIX / "oficial-2026-11-10.json").read_text(encoding="utf-8"))
    esc = json.loads((FIX / "escenario-distritos-2026-11-10.json").read_text(encoding="utf-8"))
    return feed, off, esc


@pytest.fixture(scope="module")
def doc(inputs):
    feed, off, esc = inputs
    return B.build(feed, off["official"], esc, NOW, None, off["freshness"])


def test_levels_are_the_institutions_and_never_invented(doc, inputs):
    feed = inputs[0]
    items = {i["id"]: i for i in feed["groups"][0]["items"]}
    for e in doc["events"]:
        src = items[e["id"]]
        assert e["rank"] == ((src.get("severity") or {}).get("rank") or 0)
        assert e["level"] == ((src.get("severity") or {}).get("label") or None)
    # Un departamento rojo tiene al menos un aviso rojo vigente o próximo que lo toca.
    by = {e["key"]: e for e in doc["events"]}
    for s in doc["segments"]:
        ranks = [by[k]["rank"] for k in s["events"]]
        assert s["rank"] == (max(ranks) if ranks else -1)


def test_only_el_nino_hazards_enter_and_the_rest_are_counted(doc):
    for e in doc["events"]:
        assert e["phase"] in ("vigente", "en-curso", "proxima", "cancelado")
        assert not {"sismo", "volcan", "incendio", "frio"} & set(e["hazards"])
    assert doc["counts"]["otrosAvisos"] >= 2  # el volcán Sabancaya y el peligro de incendios en Loreto
    assert not any("Sabancaya" in e["title"] for e in doc["events"])


def test_counts_add_up_to_25_departments(doc):
    c = doc["counts"]
    assert c["rojo"] + c["naranja"] + c["amarillo"] + c["sinNivel"] + c["verde"] == 25
    assert len(doc["segments"]) == 25
    assert [s["position"] for s in doc["segments"]] == list(range(1, 26))


def test_order_follows_the_published_rule(doc):
    segs = doc["segments"]
    key = lambda s: (-s["rank"], not s["now"], -s["eventsAtTop"], -s["eventsActive"], -s["reports"])
    assert [key(s) for s in segs] == sorted(key(s) for s in segs)
    # Tumbes y Piura, con aviso rojo, quebradas, oleaje y daños reportados, entre los tres primeros.
    top3 = [s["name"] for s in segs[:3]]
    assert "Tumbes" in top3 and "Piura" in top3


def test_enso_block_quotes_enfen_and_its_own_probabilities(doc):
    e = doc["enso"]["enfen"]
    assert e["status"] == "Alerta de El Niño Costero" and e["number"] == "19-2026"
    p = next(p for p in doc["enso"]["probabilities"] if p["region"] == "nino12")
    assert [(x["category"], x["pct"]) for x in p["summer"]] == [("calida_extraordinaria", 65), ("calida_fuerte", 30)]
    assert p["informe"] == 19 and p["page"] == 31
    assert "65 % de El Niño extraordinario" in doc["headline"][0]["text"]


def test_no_probability_without_a_valid_official_table(inputs):
    feed, off, esc = inputs
    o = copy.deepcopy(off)
    o["freshness"]["items"]["enfen-probabilities"]["state"] = "vencido"
    d = B.build(feed, o["official"], esc, NOW, None, o["freshness"])
    assert d["enso"]["probabilities"] == []
    assert "%" not in d["headline"][0]["text"]
    o["official"]["enfen"]["stale"] = True
    d = B.build(feed, o["official"], esc, NOW, None, o["freshness"])
    assert "ya debió salir" in d["headline"][0]["text"] and d["enso"]["outlook"] == []


def test_scenario_counts_match_cenepred_table(doc, inputs):
    esc = inputs[2]
    muy = sum(1 for row in esc["districts"].values() if min(r[0] for r in row if r) == 0)
    assert doc["scenario"]["muyAlto"] == muy
    assert doc["scenario"]["id"] == "102"


def test_duplicate_senamhi_aviso_relayed_by_indeci_counts_once():
    now = NOW
    base = {"kind": "pronostico", "hazards": ["lluvias"], "date": "2026-11-10T10:00:00Z",
            "valid": {"from": "2026-11-10T05:00:00Z", "until": "2026-11-12T04:59:00Z"},
            "aviso": {"num": 462, "year": 2026, "cancelled": False}}
    a = {**base, "id": "a", "institution": "INDECI", "title": "Aviso meteorológico N° 462 del SENAMHI",
         "severity": {"rank": 3, "label": "Rojo"}, "geo": {"places": [{"code": "24", "level": "departamento"}]}}
    b = {**base, "id": "b", "institution": "SENAMHI", "title": "SENAMHI: lluvias en la costa",
         "severity": {"rank": 3, "label": "Rojo"}, "geo": {"places": [{"code": "20", "level": "departamento"}]}}
    feed = {"groups": [{"id": "alertas", "items": [a, b]}]}
    d = B.build(feed, {}, None, now)
    assert len(d["events"]) == 1
    e = d["events"][0]
    assert e["institution"] == "SENAMHI" and e["alsoBy"] == ["INDECI"] and set(e["deps"]) == {"24", "20"}


def test_same_content_keeps_the_edition_and_a_change_makes_a_new_one(doc, inputs):
    feed, off, esc = inputs
    later = NOW + timedelta(minutes=30)
    same = B.build(feed, off["official"], esc, later, doc, off["freshness"])
    assert same["edition"] == doc["edition"] == 1 and same["editionAt"] == doc["editionAt"]
    assert not same["alert"] or same["changes"] == doc["changes"]
    prev = copy.deepcopy(doc)
    prev["state"]["deps"]["24"] = 1          # Tumbes estaba en amarillo
    prev["state"]["enfen"]["status"] = "Vigilancia de El Niño Costero"
    k = next(iter(prev["state"]["events"]))
    rank = prev["state"]["events"].pop(k)["rank"]
    new = B.build(feed, off["official"], esc, NOW, prev, off["freshness"])
    assert new["edition"] == 2 and new["alert"]
    rules = [c["rule"] for c in new["changes"]]
    assert "enfen-estado" in rules and "aviso-nuevo" in rules
    # Tumbes sube por su cuenta o dentro de la línea del aviso que lo explica, nunca dos veces.
    tumbes = [c for c in new["changes"] if c.get("dep") == "24" or "24" in c.get("folded", [])]
    assert len(tumbes) == 1 and tumbes[0]["tier"] == "inmediata"
    assert tumbes[0]["text"].startswith("Tumbes sube de amarillo a rojo") or "Tumbes" in tumbes[0]["text"]
    assert new["changes"][0]["tier"] == "inmediata"
    assert [r["edition"] for r in new["recent"]] == [2, 1]
    assert rank >= 0


def test_minor_changes_go_to_the_digest(inputs, doc):
    feed, off, esc = inputs
    prev = copy.deepcopy(doc)
    low = next(s for s in doc["segments"] if s["rank"] == 1)
    prev["state"]["deps"][low["code"]] = -1
    for k in low["events"]:
        prev["state"]["events"].pop(k, None)
    for code, r in list(prev["state"]["deps"].items()):
        if code != low["code"]:
            prev["state"]["deps"][code] = next(s["rank"] for s in doc["segments"] if s["code"] == code)
    new = B.build(feed, off["official"], esc, NOW, prev, off["freshness"])
    mine = [c for c in new["changes"] if c.get("dep") == low["code"] or low["code"] in c.get("folded", [])]
    assert mine and all(c["tier"] == "resumen" for c in mine)


@pytest.mark.parametrize("mark,rule", [("cancelled", "aviso-cancelado"), ("replaced", "aviso-reemplazado")])
def test_a_department_that_goes_down_today_and_up_tomorrow_is_not_only_going_down(mark, rule):
    """El aviso que reemplaza a otro suele empezar al día siguiente: «Cajamarca baja a amarillo» callaba el rojo que venía."""
    def aviso(num: int, rank: int, day: int, *places: str) -> dict:
        return {"id": f"a{num}", "institution": "SENAMHI", "kind": "pronostico", "title": f"SENAMHI: lluvias N° {num}", "hazards": ["lluvias"],
                "date": "2026-11-10T10:00:00Z", "severity": {"rank": rank, "label": "x"}, "aviso": {"num": num, "year": 2026},
                "valid": {"from": f"2026-11-{day}T05:00:00Z", "until": "2026-11-14T04:59:00Z"},
                "geo": {"places": [{"code": c, "level": "departamento"} for c in places]}}

    at, old, low = datetime(2026, 11, 10, 15, tzinfo=timezone.utc), aviso(5, 3, 10, "06", "24"), aviso(4, 1, 10, "06")
    feed = lambda *items: {"groups": [{"id": "alertas", "items": copy.deepcopy(list(items))}]}  # noqa: E731
    first = B.build(feed(old, low), {}, None, at)
    old["aviso"][mark] = True
    second = B.build(feed(old, low, aviso(6, 3, 11, "06")), {}, None, at, first)
    (line,) = [c for c in second["changes"] if c["rule"] == rule]
    assert sorted(line["folded"]) == ["06", "24"] and not [c for c in second["changes"] if c["rule"] == "departamento-baja"]
    assert line["text"].endswith("(Cajamarca baja a amarillo y llega a rojo desde mié 11 nov, 00:00; Tumbes baja a sin avisos).")


def _numerado(num: int, rank: int, desde: int, hasta: int = 2) -> dict:
    return {"id": f"a{num}", "institution": "SENAMHI", "kind": "pronostico", "title": f"Aviso meteorológico N° {num} del SENAMHI: lluvia",
            "hazards": ["lluvias"], "date": "2026-12-28T05:00:00Z", "severity": {"rank": rank, "label": "x"}, "aviso": {"num": num, "year": 2026},
            "valid": {"from": f"2026-12-{desde}T05:00:00Z", "until": f"2027-01-0{hasta}T04:59:59Z"},
            "geo": {"places": [{"code": "20" if rank == 3 else "16", "level": "departamento"}]}}


@pytest.mark.parametrize("luego, dice", [
    ([(543, 2, 29), (544, 3, 30)], []),  # así fue: los mismos dos avisos, con el número cambiado
    ([(545, 3, 30), (544, 2, 29)], ["aviso-nuevo"]),  # el 543 ya no está, y trae sus fechas: es otro
    ([(543, 3, 29), (544, 2, 30)], []),  # cambian los días y no el nivel: tampoco sube ninguno
    ([(543, 3, 30), (544, 3, 29)], ["aviso-sube"]),  # sube de verdad
    ([(543, 2, 30), (544, 3, 29)], ["aviso-sube"]),  # uno baja y el otro sube, cada uno en sus días
    ([(543, 2, 29, 3), (544, 3, 30, 3)], ["aviso-sube"]),  # con otro fin ya no es seguro que sea el mismo
    ([(543, 3, 30), (544, 3, 30)], ["aviso-sube"]),  # trae lo del otro, pero el otro sigue igual
    ([(544, 3, 30), (545, 2, 29)], ["aviso-sube", "aviso-nuevo"])])  # un número que no estaba siempre se anuncia
def test_dos_avisos_que_el_senamhi_cambia_de_numero_no_suben(luego, dice):
    at = datetime(2026, 12, 28, 21, tzinfo=timezone.utc)
    feed = lambda *avisos: {"groups": [{"id": "alertas", "items": [_numerado(*a) for a in avisos]}]}  # noqa: E731
    antes = json.loads(json.dumps(B.build(feed((543, 3, 30), (544, 2, 29)), {}, None, at)))
    doc = B.build(feed(*luego), {}, None, at + timedelta(minutes=40), antes)
    assert [c["rule"] for c in doc["changes"] if c.get("key")] == dice if dice else doc["edition"] == antes["edition"]


def test_un_aviso_igual_a_otro_reemplazado_no_vuelve_a_regir_en_cada_edicion():
    at = datetime(2026, 12, 28, 21, tzinfo=timezone.utc)
    viejo, nuevo = _numerado(540, 3, 29), _numerado(541, 3, 29)
    viejo = {**viejo, "aviso": {**viejo["aviso"], "replaced": True}}
    docs = [B.build({"groups": [{"id": "alertas", "items": [_numerado(540, 3, 29)]}]}, {}, None, at)]
    for horas in (1, 2, 3):
        docs.append(B.build({"groups": [{"id": "alertas", "items": copy.deepcopy([viejo, nuevo])}]}, {}, None, at + timedelta(hours=horas), docs[-1]))
    assert [d["edition"] for d in docs] == [1, 2, 2, 2]


def test_dos_avisos_de_los_mismos_dias_que_cruzan_su_nivel_si_cambian():
    """Con fechas iguales no hay cómo saber si cambió el número: el rojo de verdad se callaba."""
    at = datetime(2026, 12, 28, 21, tzinfo=timezone.utc)
    feed = lambda *avisos: {"groups": [{"id": "alertas", "items": [_numerado(*a) for a in avisos]}]}  # noqa: E731
    doc = B.build(feed((543, 2, 29), (544, 3, 29)), {}, None, at, B.build(feed((543, 3, 29), (544, 2, 29)), {}, None, at))
    assert [c["rule"] for c in doc["changes"] if c.get("key")] == ["aviso-sube"]


def test_un_rio_que_sube_mientras_otro_baja_se_dice():
    """Los avisos de ríos no traen fechas: sin mirarlo, el que sube se tomaba por el otro con el número cambiado."""
    at = datetime(2026, 12, 28, 21, tzinfo=timezone.utc)
    rio = lambda num, rank: {**_numerado(num, rank, 28), "kind": "en-curso", "valid": None, "hazards": ["inundacion"]}  # noqa: E731
    feed = lambda *rios: {"groups": [{"id": "alertas", "items": list(rios)}]}  # noqa: E731
    doc = B.build(feed(rio(1, 2), rio(2, 3)), {}, None, at, B.build(feed(rio(1, 3), rio(2, 2)), {}, None, at))
    assert "aviso-sube" in [c["rule"] for c in doc["changes"]]


def test_un_estado_sin_fechas_no_cambia_ningun_numero():
    """El publicado antes de esto no trae las fechas de cada aviso."""
    at = datetime(2026, 12, 28, 21, tzinfo=timezone.utc)
    antes = B.build({"groups": [{"id": "alertas", "items": [_numerado(543, 3, 30), _numerado(544, 2, 29)]}]}, {}, None, at)
    for e in antes["state"]["events"].values():
        del e["from"], e["until"]
    doc = B.build({"groups": [{"id": "alertas", "items": [_numerado(543, 2, 29), _numerado(544, 3, 30)]}]}, {}, None, at, antes)
    assert [c["rule"] for c in doc["changes"]] == ["aviso-sube"]


def test_cancelled_aviso_that_was_sent_is_announced():
    now = NOW
    it = {"id": "x", "institution": "SENAMHI", "kind": "pronostico", "title": "SENAMHI: lluvias, nivel 4",
          "hazards": ["lluvias"], "date": "2026-11-10T10:00:00Z", "severity": {"rank": 3, "label": "Nivel 4"},
          "valid": {"from": "2026-11-10T05:00:00Z", "until": "2026-11-12T04:59:00Z"},
          "aviso": {"num": 5, "year": 2026, "cancelled": False},
          "geo": {"places": [{"code": "24", "level": "departamento"}]}}
    feed = {"groups": [{"id": "alertas", "items": [it]}]}
    first = B.build(feed, {}, None, now)
    it2 = copy.deepcopy(it)
    it2["aviso"]["cancelled"] = True
    second = B.build({"groups": [{"id": "alertas", "items": [it2]}]}, {}, None, now, first)
    rules = {c["rule"]: c for c in second["changes"]}
    assert rules["aviso-cancelado"]["tier"] == "inmediata"
    # Tumbes baja a verde: dicho en la misma línea del aviso cancelado, no en otra.
    assert "departamento-baja" not in rules and rules["aviso-cancelado"]["folded"] == ["24"]
    assert "Tumbes baja a" in rules["aviso-cancelado"]["text"]
    assert second["counts"]["verde"] == 25


def test_upcoming_aviso_is_shown_as_expected_not_current():
    it = {"id": "p", "institution": "SENAMHI", "kind": "pronostico", "title": "SENAMHI · aviso de precipitaciones, nivel 3: Piura",
          "hazards": [], "date": "2026-11-10T10:00:00Z", "severity": {"rank": 2, "label": "Nivel 3"},
          "valid": {"from": "2026-11-11T05:00:00Z", "until": "2026-11-12T04:59:00Z"},
          "geo": {"places": [{"code": "20", "level": "departamento"}]}}
    d = B.build({"groups": [{"id": "alertas", "items": [it]}]}, {}, None, NOW)
    piura = d["segments"][0]
    assert piura["name"] == "Piura" and piura["rank"] == 2 and piura["now"] is False
    assert piura["since"] == "2026-11-11T05:00:00+00:00"  # fechas normalizadas a ISO 8601 con zona
    assert piura["hazards"] == ["lluvias intensas"]  # del título: «precipitaciones»
    assert d["counts"]["avisosProximos"] == 1
    assert "desde mié 11 nov, 00:00" in next(h for h in d["headline"] if h["id"] == "avisos")["text"]


def test_an_expected_aviso_that_starts_makes_a_new_edition():
    it = {"id": "p", "institution": "SENAMHI", "kind": "pronostico", "title": "SENAMHI · aviso de precipitaciones, nivel 3: Piura",
          "hazards": [], "date": "2026-11-10T10:00:00Z", "severity": {"rank": 2, "label": "Nivel 3"},
          "valid": {"from": "2026-11-11T05:00:00Z", "until": "2026-11-12T04:59:00Z"},
          "geo": {"places": [{"code": "20", "level": "departamento"}]}}
    feed = {"groups": [{"id": "alertas", "items": [it]}]}
    before = B.build(feed, {}, None, NOW)
    after = B.build(feed, {}, None, NOW + timedelta(hours=16), before)
    assert after["segments"][0]["now"] is True
    assert after["edition"] == before["edition"] + 1
    (c,) = after["changes"]
    assert c["rule"] == "aviso-empieza" and c["tier"] == "inmediata" and after["alert"] is True
    assert B.build(feed, {}, None, NOW + timedelta(hours=17), after)["edition"] == after["edition"]


def test_empty_feed_is_all_green_and_says_it_is_not_safety():
    d = B.build(None, None, None, NOW)
    assert d["counts"]["verde"] == 25 and d["edition"] == 1
    assert "no quiere decir que no haya peligro" in d["headline"][0]["text"].lower()


def _missing(text: str, *parts: str) -> list[str]:
    return [p for p in parts if p not in text]


def test_email_is_self_contained(doc):
    h, text = doc["email"]["html"], doc["email"]["text"]
    assert _missing(h.lower(), "<script", "<svg", "<img") == ["<script", "<svg", "<img"]
    assert h.count('role="img"') == 1  # el mosaico
    assert _missing(h, *(f">{a}<" for a in B.ABBR.values()), "<!--cambios-->", "#/boletin", "wa.me/?text=") == []
    assert doc["email"]["subject"].startswith("Boletín El Niño N° 1: ") and "Tumbes" in text
    assert "data/boletin-compartir.html?n=1" in doc["whatsapp"] and len(doc["whatsapp"]) < 1000


@pytest.mark.nucleo
def test_email_escapes_hostile_text(doc):
    evil = copy.deepcopy(doc)
    evil["headline"][0]["brief"] = '<img src=x onerror=alert(1)>'
    sent = B.email_html(evil, "https://x/")
    assert "<img src=x" not in sent and "&lt;img src=x onerror=alert(1)&gt;" in sent


def test_tile_map_has_every_department_once():
    assert sorted(B.TILES) == sorted(B.DEP_NAMES)
    assert len(set(B.TILES.values())) == 25


def test_csv_files_are_safe_for_spreadsheets(doc):
    rows = list(csv.DictReader(io.StringIO(B.csv_segments(doc))))
    assert len(rows) == 25 and rows[0]["posicion"] == "1"
    ev = list(csv.DictReader(io.StringIO(B.csv_events(doc))))
    assert len(ev) == len(doc["events"])
    assert not any(re.match(r"^[=+\-@]", r["titulo"]) for r in ev)


def test_rules_listed_in_the_bulletin_cover_every_rule_the_code_emits():
    src = Path(B.__file__).read_text(encoding="utf-8")
    emitted = set(re.findall(r'"rule": "([a-z-]+)"', src)) - {"inicial", "resumen", "duplicado"}
    listed = {r["rule"] for r in B.RULES}
    tier_digest = {"enfen-comunicado", "noaa-estado", "escenario-nuevo", "departamento-baja"}
    assert emitted - listed <= tier_digest  # las de resumen van juntas en la fila «resumen»


def test_pipeline_publishes_the_bulletin(tmp_path):
    from enso import observatory

    out = tmp_path / "data"
    observatory.run(out, None, fixtures=Path(__file__).parent / "fixtures" / "sources")
    b = json.loads((out / "boletin.json").read_text(encoding="utf-8"))
    dash = json.loads((out / "dashboard.json").read_text(encoding="utf-8"))
    assert b["publicationId"] == dash["publicationId"] and b["schema"] == B.SCHEMA
    assert (out / "boletin-correo.html").read_text(encoding="utf-8").startswith("<!doctype html>")
    assert (out / "csv" / "boletin-departamentos.csv").exists() and (out / "csv" / "boletin-avisos.csv").exists()
    man = json.loads((out / "manifest.json").read_text(encoding="utf-8"))
    assert "boletin.json" in man["files"] and "boletin-correo.html" in man["files"]
    assert (out / "boletin.xml").read_text(encoding="utf-8").startswith("<?xml")


# --- Revisión de noviembre de 2026 (docs/boletin-revision.md): prueba de estrés, correo adaptable, suscripción ------

def _item(**k):
    base = {"id": "x1", "institution": "SENAMHI", "kind": "pronostico", "title": "Lluvias", "date": "2026-11-10T15:00:00Z",
            "hazards": ["lluvias"], "severity": {"rank": 3, "label": "Nivel 4"},
            "valid": {"from": "2026-11-10T14:00:00Z", "until": "2026-11-10T20:00:00Z"},
            "geo": {"places": [{"code": "24", "level": "departamento", "name": "Tumbes", "confidence": 0.9}]},
            "url": "https://www.senamhi.gob.pe/"}
    base.update(k)
    return {"groups": [{"id": "alertas", "items": [base]}]}


@pytest.mark.parametrize("feed, official, esc, prev", [
    (None, None, None, None),
    ({"groups": None}, None, None, None),
    ({"groups": [{"id": "alertas", "items": [{"kind": None}, {"geo": {"places": [{"code": None}]}}, {"severity": {"rank": "3"}}]}]}, None, None, None),
    (_item(date="no", valid={"from": "x", "until": "2026-13-40"}), None, None, None),
    ({}, {"enfen": {"status": "Alerta"}}, None, None),
    ({}, {"enfen": {"status": "Alerta", "number": None, "issued": "2026"}}, None, None),
    ({}, None, None, {"schema": B.SCHEMA, "state": "x", "edition": "abc"}),
    ({}, None, None, {"schema": B.SCHEMA, "state": {"deps": {"24": "x"}, "events": []}, "edition": 3}),
    ({}, None, None, {"schema": B.SCHEMA, "state": {"deps": {"24": 3}}, "edition": "tres", "recent": "x"}),
    ({}, None, {"districts": {"240101": "x", "2401": [[None]], "999999": [[0]]}}, None),
    ({}, {"enfen": {"status": "A", "number": "1", "informe": {"probabilities": [{"region": "nino12", "summer": {"x": 5, "neutro": True, "calida_fuerte": 300}}]}}}, None, None),
])
def test_broken_inputs_never_take_the_bulletin_down(feed, official, esc, prev):
    """Lo que llegue roto (una fuente, el boletín anterior, el ENFEN) se descarta: nunca una excepción, que dejaría el
    sitio sin boletín (boletin-exception) y el correo sin enviar."""
    d = B.build(feed, official, esc, NOW, prev)
    assert d["edition"] >= 1 and len(d["segments"]) == 25
    assert "None" not in d["headline"][0]["text"] and "N° None" not in d["email"]["html"]
    B.csv_events(d), B.csv_segments(d), B.atom_feed(d, "https://x/")


@pytest.mark.nucleo
def test_links_from_sources_are_http_only_and_dates_are_iso():
    d = B.build(_item(url="javascript:alert(1)", document="data:text/html,x"), {}, None, NOW)
    assert d["events"][0]["url"] is None
    assert "javascript:" not in json.dumps(d)
    d = B.build(_item(valid={"from": "2026-11-10 14:00:00+00:00", "until": "2026-11-10T20:00:00Z"}), {}, None, NOW)
    assert d["events"][0]["from"] == "2026-11-10T14:00:00+00:00"  # Safari no entiende la fecha con espacio


@pytest.mark.nucleo
def test_csv_cells_never_start_a_formula():
    d = B.build(_item(title="=HYPERLINK(\"http://x\")", institution="+SENAMHI", geo={"places": [
        {"code": "2401", "level": "provincia", "name": "@Tumbes", "confidence": 0.9}]}), {}, None, NOW)
    for text in (B.csv_events(d), B.csv_segments(d)):
        for row in csv.reader(io.StringIO(text)):
            assert not any(re.match(r"^[=+\-@\t\r]", c) for c in row if not re.match(r"^-?\d", c)), row


def _en(codes, **kw):
    ub = json.loads((ROOT / "python" / "enso" / "data" / "ubigeo.json").read_text(encoding="utf-8"))
    name = {p["ubigeo"]: p["name"] for p in ub["provinces"]}
    return _item(geo={"places": [{"code": c, "level": "provincia", "name": name[c], "confidence": 0.9} for c in codes]}, **kw)


def _segmento(d: dict, code: str) -> dict:
    return next(s for s in d["segments"] if s["code"] == code)


def test_a_department_keeps_every_province_and_the_mail_says_how_many_it_leaves_out():
    """Áncash tiene 20 provincias (INEI). El 28-12-2026 las 20 tenían el mismo nivel y el boletín guardaba 6: la tabla
    nombraba 4, unidas con «y», como si las otras 16 estuvieran fuera del aviso."""
    veinte = [f"02{n:02d}" for n in range(1, 21)]
    d = B.build(_en(veinte), {}, None, NOW)
    seg = _segmento(d, "02")
    assert len(seg["places"]) == len(d["events"][0]["places"]) == 20 and {"Aija", "Santa", "Yungay"} <= set(seg["places"])
    assert "Huaraz, Aija, Antonio Raymondi, Asunción y 16 más" in d["email"]["html"]
    filas = {r["ubigeo"]: r for r in csv.DictReader(io.StringIO(B.csv_segments(d)))}
    assert len(filas["02"]["lugares"].split("; ")) == 20
    # Por mapas y no por nombres, el mismo caso: ninguna provincia se pierde antes de llegar a la fila.
    assert len(B.top_provinces({"zoneProvinces": dict.fromkeys(veinte, 1)}, "02", 1)) == 20


@pytest.mark.parametrize("lista, tope, texto", json.loads((Path(__file__).parent / "fixtures/listas.json").read_text(encoding="utf-8"))["casos"])
def test_a_cut_list_says_how_many_are_missing(lista, tope, texto):
    """Los mismos casos que ``js/lista.test.mjs``: el correo y la página escriben la lista igual."""
    assert B.join_es(lista, tope) == texto


def test_un_aviso_de_dos_departamentos_nombra_en_cada_fila_solo_sus_lugares():
    """La fila de Tumbes decía «Ayabaca, Huancabamba, Morropón, Piura y 3 más»: provincias de Piura, y una cuenta que no era la suya."""
    d = B.build(_en(["2001", "2002", "2003", "2401", "2403"]), {}, None, NOW)
    assert _segmento(d, "20")["places"] == ["Piura", "Ayabaca", "Huancabamba"]
    assert _segmento(d, "24")["places"] == ["Tumbes", "Zarumilla"]
    assert len(d["events"][0]["places"]) == 5 and not [k for k in d["events"][0] if k.startswith("_")]


def test_el_mismo_aviso_por_dos_vias_junta_los_lugares_de_cada_departamento():
    uno, otro = (_en(c)["groups"][0]["items"][0] for c in (["2001", "2401"], ["2002", "2001"]))
    feed = _en(["2001"])
    feed["groups"][0]["items"] = [uno, otro]  # el mismo ``id``
    d = B.build(feed, {}, None, NOW)
    assert len(d["events"]) == 1
    assert sorted(_segmento(d, "20")["places"]) == ["Ayabaca", "Piura"] and _segmento(d, "24")["places"] == ["Tumbes"]


def test_las_fuentes_que_no_respondieron_se_nombran_todas():
    feed = _en(["2001"])
    feed["groups"][0]["sources"] = [{"id": f"f{i:02d}", "name": f"Fuente {i:02d}", "ok": i == 0} for i in range(15)]
    assert B.build(feed, {}, None, NOW)["sources"] == {"ok": 1, "total": 15, "failed": [f"Fuente {i:02d}" for i in range(1, 15)]}


def test_every_damage_report_of_the_last_72_hours_reaches_the_page():
    """Con más de 30 reportes en el país, un departamento con reportes podía decir «Sin reportes de daños»."""
    feed = _en(["2001"])
    base = feed["groups"][0]["items"][0]
    feed["groups"][0]["items"] += [{**base, "id": f"r{i}", "kind": "reporte", "title": f"Lluvias intensas afectan viviendas, reporte {i}",
                                    "date": (NOW - timedelta(hours=i)).isoformat(), "occurred": (NOW - timedelta(hours=i + 1)).isoformat()}
                                   for i in range(35)]
    d = B.build(feed, {}, None, NOW)
    seg = next(s for s in d["segments"] if s["code"] == "20")
    assert seg["reports"] == 35 == sum("20" in r["deps"] for r in d["reports"])


def _danos(*hechos, now=NOW):
    """El Boletín con un reporte publicado hace una hora por cada hecho: (título, cuándo ocurrió o None)."""
    feed = _en(["2001"])
    base = feed["groups"][0]["items"][0]
    feed["groups"][0]["items"] = [{**base, "id": f"r{i}", "kind": "reporte", "title": t, "date": (now - timedelta(hours=1)).isoformat(),
                                   **({"occurred": at.isoformat()} if at else {})} for i, (t, at) in enumerate(hechos)]
    d = B.build(feed, {}, None, now)
    return d, next(s for s in d["segments"] if s["code"] == "20"), next((h["text"] for h in d["headline"] if h["id"] == "danos"), None)


def test_an_emergency_counts_by_when_it_happened_and_not_by_when_it_was_published():
    """El 28-12-2026 el INDECI publicó reportes de hechos de noviembre, y el Boletín los contaba como de las últimas 72 horas."""
    justo, antes = NOW - timedelta(hours=72), NOW - timedelta(hours=72, minutes=1)
    d, piura, text = _danos(("Lluvias de ayer", NOW - timedelta(hours=20)), ("Huaico justo a las 72 horas", justo), ("Huaico un minuto antes", antes),
                            ("Lluvias intensas de noviembre", NOW - timedelta(days=30)), ("Peligro inminente por lluvias intensas", None))
    assert (piura["reports"], piura["reportsOther"]) == (2, 3) == (d["counts"]["reportes72h"], d["counts"]["reportesOtros"])
    assert piura["reportTitles"] == ["Lluvias de ayer", "Huaico justo a las 72 horas"]
    assert text == ("El INDECI reportó 2 emergencias por lluvias, huaicos u oleaje ocurridas en las 72 horas anteriores al corte (Piura); "
                    "también publicó 2 reportes de hechos anteriores y 1 de peligro inminente.")
    assert sorted(r["fact"] for r in d["reports"]) == ["anterior", "anterior", "inminente", "reciente", "reciente"]  # ninguno se pierde


@pytest.mark.parametrize("occurred", [None, NOW + timedelta(days=30), NOW - timedelta(days=365, hours=2), NOW - timedelta(minutes=30)])
def test_a_date_that_cannot_be_is_unread_and_never_told_as_old(occurred):
    """Sin fecha, con una que no llega, con el año pasado escrito en enero o posterior al propio reporte: puede ser de hoy."""
    d, piura, text = _danos(("Lluvias intensas", occurred))
    assert (piura["reports"], piura["reportsOther"], d["reports"][0]["occurred"], d["reports"][0]["fact"]) == (0, 1, None, "sin-fecha")
    assert text == "El INDECI publicó 1 reporte sin fecha legible del hecho en las 72 horas anteriores al corte."


@pytest.mark.parametrize("days,fact", [(364, "anterior"), (365, "sin-fecha"), (367, "sin-fecha"), (368, "sin-fecha"), (396, "sin-fecha"), (397, "anterior")])
def test_only_a_date_a_year_back_is_taken_for_a_wrong_year(days, fact):
    """El INDECI publica hasta un mes después del hecho: el año equivocado suma 365 días a esa demora."""
    it = {"date": NOW.isoformat(), "occurred": (NOW - timedelta(days=days)).isoformat()}
    assert B._fact(it, NOW) == fact


def test_a_report_without_a_readable_date_opens_an_incident_and_an_imminent_danger_does_not():
    log = O.EventLog()
    O.warn_undated_reports(log, _danos(("Peligro inminente por lluvias intensas", None), ("Huaico de ayer", NOW - timedelta(hours=9)))[0])
    assert not log.events
    O.warn_undated_reports(log, _danos(*[(f"Huaico {i}", None) for i in range(7)])[0])
    assert [(e.code, e.severity) for e in log.events] == [("reporte-sin-fecha", "warning")]
    assert "7 de 7" in log.events[0].message and "y 2 más" in log.events[0].message


def test_an_imminent_danger_is_not_an_emergency_even_with_a_date():
    d, piura, _ = _danos(("Peligro inminente por lluvias intensas", NOW - timedelta(hours=9)))
    assert (piura["reports"], d["reports"][0]["fact"]) == (0, "inminente")


def test_a_zero_never_stands_alone_when_a_report_has_no_readable_date():
    """En la tabla, el correo y el CSV: un 0 se lee como calma, y ese reporte puede ser de hoy."""
    d, piura, _ = _danos(("Huaico", None), ("Lluvias de ayer", NOW - timedelta(days=10)))
    assert B.damage_count(piura) == "0 + 1 sin fecha" and B.damage_count({"reports": 4, "reportsUndated": 0}) == "4"
    row = next(r for r in csv.DictReader(io.StringIO(B.csv_segments(d))) if r["departamento"] == "Piura")
    assert (row["reportes_danos_72h"], row["reportes_sin_fecha"]) == ("0", "1")


def test_each_kind_of_report_is_told_in_singular_and_plural():
    say = lambda **n: B._others_text([{"fact": k.replace("_", "-")} for k, x in n.items() for _ in range(x)])  # noqa: E731
    assert say(anterior=1) == "1 reporte de un hecho anterior"
    assert say(inminente=1, sin_fecha=2) == "1 reporte de peligro inminente y 2 sin fecha legible del hecho"
    assert say(anterior=15, inminente=2, sin_fecha=1) == "15 reportes de hechos anteriores, 2 de peligro inminente y 1 sin fecha legible del hecho"
    assert say(inminente=2) == "2 reportes de peligro inminente" and say() == ""
    assert _danos(("Lluvias intensas", NOW - timedelta(hours=2)))[2] == \
        "El INDECI reportó 1 emergencia por lluvias, huaicos u oleaje ocurrida en las 72 horas anteriores al corte (Piura)."
    assert _danos()[2] is None


def test_the_sentence_names_only_where_the_emergencies_happened():
    text = B._damage_text([{"fact": "reciente", "deps": ["20"]}, {"fact": "anterior", "deps": ["02"]}])
    assert "(Piura)" in text and "Áncash" not in text


def test_old_reports_do_not_move_a_department_up():
    """El orden de los departamentos desempata con las emergencias ocurridas, no con los reportes publicados."""
    dep = {s["code"]: s for s in B.build(_en(["2001"]), {}, None, NOW)["segments"]}["20"]
    viejos, nuevo = {**dep, "name": "A", "reports": 0, "reportsOther": 9}, {**dep, "name": "B", "reports": 1, "reportsOther": 0}
    assert [r["name"] for r in B.in_order([viejos, nuevo])] == ["B", "A"]


def test_quick_reading_fields(doc):
    assert doc["summary"].startswith("19 departamentos en rojo") and "ENFEN" in doc["summary"]
    assert [w["id"] for w in doc["timeline"]] == ["ahora", "24h", "72h", "despues"]
    assert {g["rank"] for g in doc["guidance"]} == {3, 2, 1, -1} and doc["guidanceSource"]
    p = next(x for x in doc["enso"]["probabilities"] if x["region"] == "nino12")
    assert p["other"] == round(sum(x["pct"] for x in p["all"]) - sum(x["pct"] for x in p["summer"]), 1)
    assert doc["enso"]["enfen"]["step"] == 2 and doc["enso"]["enfen"]["phase"] == "nino"
    # «… y Tumbes y otros» era un error de redacción.
    assert not re.search(r" y [A-ZÁÉÍÓÚ][a-záéíóú]+ y (otros|\d+ más)", " ".join(h["text"] for h in doc["headline"]))
    seg = next(s for s in doc["segments"] if s["code"] == "15")
    assert set(seg["institutions"]) <= set(seg["institutionsAll"])


def test_changes_carry_their_departments_for_subscribers(inputs):
    feed, off, esc = inputs
    first = B.build(feed, off["official"], esc, NOW, None, off["freshness"])
    quiet = B.build({"groups": [{"id": "alertas", "items": []}]}, off["official"], esc, NOW, first, off["freshness"])
    assert quiet["edition"] == 2
    for c in quiet["changes"]:
        assert isinstance(c["deps"], list)
    assert any(c["deps"] for c in quiet["changes"])


def test_email_is_responsive_accessible_and_small(doc):
    h = doc["email"]["html"]
    # Gmail corta los correos de más de 102 KB.
    assert len(h.encode("utf-8")) < 90_000
    assert 'name="viewport"' in h and 'lang="es"' in h and 'name="color-scheme"' in h
    assert "<!--[if mso]>" in h  # ancho fijo para Outlook para Windows
    assert "<!--baja-->" in h and "<!--/baja-->" in h
    # Nada que los clientes de correo quiten o rompan: ni grid, ni flex, ni position, ni degradados, ni SVG.
    style = " ".join(re.findall(r'style="([^"]*)"', h))
    for bad in ("display:grid", "display:flex", "position:", "linear-gradient", "background-image"):
        assert bad not in style, bad
    # Una sola columna fluida: ninguna tabla de contenido con ancho fijo en píxeles mayor que 320.
    no_mso = re.sub(r"<!--\[if mso\]>.*?<!\[endif\]-->", "", h, flags=re.S)
    assert not [w for w in re.findall(r'width="(\d+)"', no_mso) if int(w) > 320]
    assert "max-width:600px" in h
    # El preencabezado no deja asomar el resto del correo.
    assert "&#847;&zwnj;&nbsp;" in h
    # Contraste: el verde del correo cumple 4,5:1 con texto blanco.
    def lum(hx):
        c = [int(hx[i:i + 2], 16) / 255 for i in (1, 3, 5)]
        c = [x / 12.92 if x <= 0.03928 else ((x + 0.055) / 1.055) ** 2.4 for x in c]
        return 0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2]
    for r in (3, -1):
        bg = B.LEVELS[r][2]
        assert (1.05) / (lum(bg) + 0.05) >= 4.5, bg


def test_whatsapp_says_how_many_more_and_that_it_is_not_official(doc):
    assert "y 18 departamentos más" in doc["whatsapp"] and "No es una alerta oficial" in doc["whatsapp"]


def test_atom_feed_is_valid_xml(doc):
    import xml.etree.ElementTree as ET

    root = ET.fromstring(B.atom_feed(doc, "https://enso-peru.pages.dev/"))
    ns = {"a": "http://www.w3.org/2005/Atom"}
    assert root.find("a:title", ns).text.startswith("Boletín")
    assert len(root.findall("a:entry", ns)) == len(doc["recent"])


def test_email_does_not_repeat_what_the_enfen_box_and_counters_say(doc):
    h = B.email_html(doc, "https://x/")
    pr = next((p for p in doc["enso"]["probabilities"] if p["region"] == "nino12"), None)
    if pr:
        assert "Para el verano, el ENFEN estima" not in h  # ya están las barras
    assert "Departamentos con avisos oficiales:" not in h  # ya están la frase y los contadores
    assert h.count("<!--detalle-->") == 2 and h.count("<!--enfen-->") == 1


def test_one_aviso_for_many_departments_is_one_line():
    it = {"id": "m", "institution": "SENAMHI", "kind": "pronostico", "title": "SENAMHI: lluvias, nivel 3",
          "hazards": ["lluvias"], "date": "2026-11-10T10:00:00Z", "severity": {"rank": 2, "label": "Nivel 3"},
          "valid": {"from": "2026-11-10T05:00:00Z", "until": "2026-11-12T04:59:00Z"}, "aviso": {"num": 7, "year": 2026},
          "geo": {"places": [{"code": c, "level": "departamento"} for c in ("20", "24", "14")]}}
    first = B.build({"groups": [{"id": "alertas", "items": []}]}, {}, None, NOW)
    second = B.build({"groups": [{"id": "alertas", "items": [it]}]}, {}, None, NOW, first)
    assert [c["rule"] for c in second["changes"]] == ["aviso-nuevo"]
    c = second["changes"][0]
    assert sorted(c["folded"]) == ["14", "20", "24"] and "suben a naranja" in c["text"] and c["key"]
    assert c["moves"] == {"14": [-1, 2], "20": [-1, 2], "24": [-1, 2]}


def test_whatsapp_leads_with_what_changed_and_links_the_preview(doc):
    d = copy.deepcopy(doc)
    d["changes"] = [{"rule": "aviso-nuevo", "tier": "inmediata", "text": f"Cambio {i}."} for i in range(5)]
    t = B.whatsapp_text(d, "https://x.pe/")
    assert t.index("*Qué cambió:*") < t.index("Departamentos:") and "• y 2 cambios más" in t
    assert t.rstrip().endswith(f"https://x.pe/data/boletin-compartir.html?n={d['edition']}")
    assert "*Qué cambió:*" not in B.whatsapp_text(doc, "https://x.pe/")  # la primera edición no tiene cambios


def test_share_image_and_page():
    import struct
    import zlib

    from enso import boletin_img as I

    d = B.build(*_inputs_for_share(), NOW)
    png = I.share_png(d)
    assert png[:8] == b"\x89PNG\r\n\x1a\n" and len(png) < 300_000
    w, h = struct.unpack(">II", png[16:24])
    assert (w, h) == (1200, 630)
    i = png.index(b"IDAT")
    n = struct.unpack(">I", png[i - 4:i])[0]
    assert len(zlib.decompress(png[i + 4:i + 4 + n])) == h * (1 + w * 3)
    # Los colores de los niveles están en la imagen (rojo del mosaico y de los contadores).
    raw = zlib.decompress(png[i + 4:i + 4 + n])
    assert bytes.fromhex(B.LEVELS[3][2][1:]) in raw
    page = I.share_page(d, "https://x.pe/")
    assert 'property="og:image" content="https://x.pe/data/boletin.png?n=' in page
    assert f'og:url" content="https://x.pe/data/boletin-compartir.html?n={d["edition"]}"' in page
    assert 'http-equiv="refresh"' in page and "#/boletin" in page
    assert I._plain("Ñuñoa «Alerta» · N°") == "NUNOA ALERTA · N°"


@pytest.mark.nucleo
def test_the_share_page_escapes_hostile_text():
    from enso import boletin_img as I

    page = I.share_page(dict(B.build(*_inputs_for_share(), NOW), summary='"><script>alert(1)</script>'), "https://x.pe/")
    assert "<script>" not in page and "&lt;script&gt;alert(1)" in page


def _inputs_for_share():
    import json as _json

    fix = Path(__file__).parent / "fixtures" / "boletin"
    rd = lambda n: _json.loads((fix / n).read_text(encoding="utf-8"))  # noqa: E731
    off = rd("oficial-2026-11-10.json")
    return rd("feed-alertas-2026-11-10.json"), off["official"], rd("escenario-distritos-2026-11-10.json")


def test_atom_feed_carries_the_map_of_the_current_edition(doc):
    x = B.atom_feed(doc, "https://x.pe/")
    assert x.count('rel="enclosure" type="image/png"') == 1 and "data/boletin.png?n=1" in x


@pytest.mark.nucleo
def test_subscription_api_with_node():
    import shutil
    import subprocess

    node = shutil.which("node")
    if not node:
        pytest.skip("node no está instalado")
    r = subprocess.run([node, "--test", str(Path(__file__).parent / "js" / "boletin-subs.test.mjs")], capture_output=True, text=True, timeout=300)
    assert r.returncode == 0, r.stdout[-4000:] + r.stderr[-2000:]
    assert re.search(r"# fail 0", r.stdout), r.stdout[-2000:]


def _new_aviso_text(it: dict) -> str:
    """El texto del cambio «aviso-nuevo» cuando ``it`` aparece en una edición que no lo tenía."""
    before = B.build({"groups": [{"id": "alertas", "items": []}]}, {}, None, NOW)
    after = B.build({"groups": [{"id": "alertas", "items": [it]}]}, {}, None, NOW, before)
    return next(c["text"] for c in after["changes"] if c["rule"] == "aviso-nuevo")


def _aviso(institution: str, title: str, label: str, rank: int) -> dict:
    return {"id": "n", "institution": institution, "kind": "pronostico", "title": title, "hazards": ["lluvias"],
            "date": "2026-11-10T10:00:00Z", "severity": {"rank": rank, "label": label},
            "valid": {"from": "2026-11-10T05:00:00Z", "until": "2026-11-12T04:59:00Z"},
            "geo": {"places": [{"code": "24", "level": "departamento"}]}}


@pytest.mark.parametrize("institution,title,label,rank,start", [
    # Títulos de la publicación del 30 de noviembre de 2026.
    ("INDECI", "Aviso meteorológico N° 490 del SENAMHI: precipitaciones en la costa norte y sierra", "Rojo", 3,
     "Nuevo aviso rojo del SENAMHI, difundido por el INDECI: "),
    ("SENAMHI", "SENAMHI · aviso de precipitaciones para 24 horas, nivel 4: Piura, Cajamarca y Tumbes", "Nivel 4", 3,
     "Nuevo aviso del SENAMHI (nivel 4): "),
    ("INDECI", "Aviso de corto plazo ante lluvias intensas (boletín N° 333 del COEN)", "Varios niveles", 2,
     "Nuevo aviso del INDECI (con zonas de distintos niveles): "),
    ("DHN", "Aviso especial de oleaje N° 52: oleaje de ligera a fuerte intensidad", "Sin escala de niveles", 1,
     "Nuevo aviso de la DHN: "),
])
def test_new_aviso_names_who_issued_it_and_reads_as_a_sentence(institution, title, label, rank, start):
    """El nivel va en minúscula y como palabra de la frase; «Varios niveles» y las etiquetas que no son un nivel no
    se pegan a «aviso»; un aviso del SENAMHI difundido por el INDECI es del SENAMHI."""
    assert _new_aviso_text(_aviso(institution, title, label, rank)).startswith(start)


N542 = "Aviso meteorológico N° 542 del SENAMHI: precipitaciones"
BY_LIST, BY_MAPS = " (nivel según la lista del SENAMHI)", " (nivel según los mapas del SENAMHI)"
TEXT = "color del aviso citado en su texto"


T18 = "docs/rondas/2026-12-28-por-que-canal-se-supo.md"
LAYER_TITLE = "SENAMHI · aviso hidrológico N° 1990 (nivel rojo): incremento del nivel del río Rímac, estación Chosica"


def _bases() -> dict[str, str]:
    """De dónde sale un nivel, con las palabras de quien lo escribe y no con una copia de ellas."""
    from types import SimpleNamespace

    from enso import senamhi_idesep, severity, sourcefeed

    aviso = SimpleNamespace(num=542, level="rojo", url="https://www.senamhi.gob.pe/")
    return {"texto": TEXT, "tabla": severity._table_level(aviso)["basis"],
            "un-mapa": senamhi_idesep._level(3, 542, 2026, 1)["basis"], "mapas": senamhi_idesep._level(3, 542, 2026, 3)["basis"],
            "capa": sourcefeed.hidro_levels([{"feed": "senamhi-hidrologicos", "title": LAYER_TITLE}])[1990]["basis"]}


BASES = _bases()


def _read(source: str, basis: str = "texto", *, rank: int = 3, num: int = 0, institution: str = "SENAMHI", **extra) -> dict:
    """Una entrada como la arma ``sourcefeed.alerts``: el feed que la leyó y de dónde salió su nivel."""
    it = _aviso(institution, N542, {3: "Rojo", 2: "Naranja", 1: "Amarillo"}[rank], rank)
    it["severity"]["basis"] = BASES[basis]
    return {**it, "id": source, "source": f"news-{source}", **({"aviso": {"num": num, "year": 2026}} if num else {}), **extra}


COEN = {"institution": "INDECI"}


@pytest.mark.parametrize("source,basis,extra,start,end", [
    ("senamhi-avisos", "tabla", {}, "del SENAMHI: ", ""),
    ("senamhi-avisos", "mapas", {"fromMaps": True}, "del SENAMHI: ", ""),
    ("senamhi-hidrologicos", "texto", {}, "del SENAMHI: ", ""),
    ("senamhi-telegram", "texto", {}, "del SENAMHI en Telegram: ", ""),
    ("senamhi-telegram", "tabla", {}, "del SENAMHI en Telegram: ", BY_LIST),
    ("senamhi-telegram", "un-mapa", {}, "del SENAMHI en Telegram: ", BY_MAPS),
    ("senamhi-telegram", "mapas", {}, "del SENAMHI en Telegram: ", BY_MAPS),
    ("senamhi-telegram", "texto", {"title": "Aviso rojo del ENFEN"}, "del ENFEN, difundido por el SENAMHI en Telegram: ", ""),
    ("senamhi-otro", "texto", {}, "del SENAMHI, en «senamhi-otro»: ", ""),
    ("indeci-coen", "texto", COEN, "del SENAMHI, difundido por el INDECI: ", ""),
    ("indeci-coen-boletines", "capa", COEN, "del SENAMHI, difundido por el INDECI: ", BY_MAPS),
    ("indeci-coen", "texto", {**COEN, "title": "Aviso de corto plazo del COEN"}, "del INDECI: ", ""),
    ("dhn-avisos", "texto", {"institution": "DHN", "title": "Aviso especial N° 52"}, "de la DHN: ", "")])
def test_a_red_read_outside_the_list_and_the_maps_says_where(source, basis, extra, start, end):
    """El correo sale al momento con lo que diga un solo canal: quien lo recibe tiene que saber cuál fue. Lo de siempre, la
    lista y los mapas del SENAMHI, no se repite en cada línea."""
    text = _new_aviso_text(_read(source, basis, **extra))
    assert text == f"Nuevo aviso rojo {start}lluvias intensas en Tumbes, hasta mié 11 nov, 23:59{end} (sube a rojo: Tumbes)."


def test_the_channel_leaves_the_hazard_and_the_place_in_the_subject(inputs):
    """El mensaje de Telegram del 9 de noviembre, si su nivel saliera de la lista, que es el origen más largo. n8n corta el
    asunto a los 90 caracteres (``subjectFor``, ``n8n/lib/boletin.js``), y el peligro y el lugar tienen que caber."""
    it = next(i for i in inputs[0]["groups"][0]["items"] if (i.get("title") or "").startswith("SENAMHI, en este momento: en Canta"))
    it = {**it, "severity": {**it["severity"], "basis": BASES["tabla"]}}
    now = datetime(2026, 11, 9, 21, 31, 50, tzinfo=timezone.utc)
    before = B.build({"groups": [{"id": "alertas", "items": []}]}, {}, None, now)
    after = B.build({"groups": [{"id": "alertas", "items": [it]}]}, {}, None, now, before)
    texts, said = [c["text"] for c in after["changes"]], "rojo del SENAMHI en Telegram: lluvias en curso en Lima" + BY_LIST
    assert texts == [f"Nuevo aviso {said} (sube a rojo: Lima)."]
    assert "en Lima" in texts[0][:89]
    # La lectura rápida, que encabeza la página y el correo completo, dice lo mismo.
    assert after["headline"][0]["brief"] == f"El aviso más alto es el {said.replace(' (', ', en curso (')}."


def _edition(before: dict, *rows: dict) -> dict:
    return B.build({"groups": [{"id": "alertas", "items": list(rows)}]}, {}, None, NOW, before)


@pytest.mark.parametrize("first,other,said", [
    (("senamhi-telegram", "texto"), _read("indeci-coen", num=542, **COEN), "(SENAMHI en Telegram) (nivel según el INDECI)"),
    (("senamhi-telegram", "texto"), _read("indeci-coen-boletines", num=542, **COEN), "(SENAMHI en Telegram) (nivel según el INDECI)"),
    (("senamhi-avisos", "tabla"), _read("indeci-coen", num=542, **COEN), "(SENAMHI) (nivel según el INDECI)"),
    (("senamhi-avisos", "tabla"), _read("senamhi-telegram", num=542), "(SENAMHI) (nivel según el Telegram del SENAMHI)"),
    (("senamhi-avisos", "tabla"), _read("senamhi-telegram", num=542, rank=2), None)])
def test_a_channel_that_raises_a_warning_is_named(first, other, said):
    """Un canal dice naranja y otro, rojo: el boletín muestra el más alto, y dice de quién es. Es una defensa: hoy
    ``severity.assess`` da a cada copia el nivel de la lista y, sin la lista, las copias no se juntan."""
    row = _read(*first, num=542, rank=2)
    changes = [c["text"] for c in _edition(_edition(_edition(None), row), row, other)["changes"] if c["rule"] == "aviso-sube"]
    assert changes == ([f"Sube a rojo: {N542} {said} (sube a rojo: Tumbes)."] if said else [])


def test_two_channels_with_the_same_level_leave_the_one_of_the_list():
    rows = [_read("indeci-coen", num=542, **COEN), _read("senamhi-avisos", "tabla", num=542)]
    texts = [c["text"] for c in _edition(_edition(None), *rows)["changes"] if c["rule"] == "aviso-nuevo"]
    assert len(texts) == 1 and texts[0].startswith("Nuevo aviso rojo del SENAMHI: ") and "nivel según" not in texts[0]


NO_PLACE = "lluvias intensas en departamentos que no se pudieron leer, hasta mié 11 nov, 23:59"


def _no_place(rank: int = 3, **extra) -> dict:
    """Un aviso que rige y no trae ningún lugar: el SENAMHI escribió «la sierra» y no hay mapas."""
    return {**_read("senamhi-avisos", "tabla", rank=rank, num=542 + rank, **extra), "id": f"p{rank}", "geo": {"scope": "nacional", "places": []}}


def _all_texts(doc: dict) -> dict[str, str]:
    """Lo que lee cada quien. En el correo HTML, sin las etiquetas ni la leyenda de colores."""
    page = " ".join([doc["summary"], *(x["text"] for x in doc["headline"]), *(x.get("brief") or "" for x in doc["headline"])])
    mail = re.sub(r"<[^>]+>|Verde: sin avisos[^.]*\.", " ", re.sub(r"(?s)<style.*?</style>", "", doc["email"]["html"]))
    return {"page": page, "whatsapp": doc["whatsapp"], "text": doc["email"]["text"], "html": re.sub(r"\s+", " ", mail)}


@pytest.mark.parametrize("rows", [[_no_place()], [_no_place(), _read("senamhi-telegram", num=7, rank=2)]])
def test_a_warning_whose_place_was_not_read_is_never_a_calm_day(rows):
    """Un aviso rojo sin un departamento legible salía al momento y, debajo, el correo decía «sin avisos rojos ni naranjas»,
    «Ningún departamento tiene avisos» y «Ninguna institución tiene hoy un aviso»."""
    doc = _edition(_edition(None), *rows)
    assert f"Nuevo aviso rojo del SENAMHI: {NO_PLACE}." in [c["text"] for c in doc["changes"]] and doc["alert"]
    for where, text in _all_texts(doc).items():
        assert NO_PLACE in text and f"Puede ser en el suyo: lea «{B.short(N542)}»." in text, where
        assert not re.search(r"(?i)ningún departamento|ninguna institución|sin avisos (rojos|relacionados)", text), where
    assert "un aviso rojo sin departamento legible" in doc["email"]["subject"] and "sin avisos" not in doc["email"]["subject"]


def test_the_highest_warning_without_a_place_is_named_and_the_rest_are_counted():
    texts = [_edition(None, *(_no_place(r) for r in ranks))["unplaced"] for ranks in ((2,), (2, 3), (1, 2, 3))]
    assert [t.split(":")[0] for t in texts] == ["Hay un aviso naranja del SENAMHI", *["Hay un aviso rojo del SENAMHI"] * 2]
    assert [re.findall(r"Hay (?:otro|\d+ más) en el mismo caso", t) for t in texts] == [[], ["Hay otro en el mismo caso"], ["Hay 2 más en el mismo caso"]]


def test_a_warning_with_places_or_already_over_leaves_no_note():
    over = {**_no_place(), "valid": {"from": "2026-11-08T05:00:00Z", "until": "2026-11-09T04:59:00Z"}}
    cancelled = {**_no_place(), "aviso": {"num": 545, "year": 2026, "cancelled": True}}
    for rows in ([_read("senamhi-avisos", num=542)], [over], [cancelled], []):
        doc = _edition(None, *rows)
        assert doc["unplaced"] == "" and "no se pudieron leer" not in " ".join(_all_texts(doc).values())
    assert "Ningún departamento tiene avisos" in doc["summary"] and "sin avisos rojos ni naranjas" in doc["email"]["subject"]


def test_a_warning_without_a_place_that_has_not_started_says_from_when():
    soon = {**_no_place(), "valid": {"from": "2026-11-11T05:00:00Z", "until": "2026-11-12T04:59:00Z"}}
    doc = _edition(None, soon)
    assert "que no se pudieron leer, desde mié 11 nov, 00:00. Puede" in doc["unplaced"]
    assert doc["email"]["subject"].endswith(": un aviso rojo sin departamento legible, que todavía no empieza")


def test_a_warning_whose_maps_are_over_is_still_named_and_says_why_it_has_no_place():
    """Sus mapas se leyeron: dieron un lugar hasta ayer y para hoy ninguno. No es verde: ni el lugar ni el nivel se saben."""
    row = {**_with_days(_no_place(), "3"), "valid": {"from": "2026-11-09T05:00:00Z", "until": "2026-11-12T04:59:00Z"}}
    doc = _edition(None, row)
    said = "aviso del SENAMHI: lluvias intensas (los mapas no dicen dónde ni con qué nivel), hasta mié 11 nov, 23:59."
    assert doc["events"][0]["deps"] == [] and doc["unplaced"].startswith(f"Hay un {said} Puede ser en el suyo") and _new_aviso_text(row) == f"Nuevo {said}"
    assert doc["email"]["subject"].endswith(": un aviso sin nivel ni lugar conocidos")
    assert "Sin avisos relacionados con El Niño" not in doc["email"]["html"]


def _unread(num: int = 542, dep: str = "24", code: str = "no-leido", **extra) -> dict:
    """El mismo aviso con la razón de ``severity.STATUS`` por la que no tiene nivel, en otro departamento."""
    row = copy.deepcopy(_read("senamhi-avisos", "tabla", num=num, **extra))
    row["geo"]["places"] = [{"code": dep, "name": B.DEP_NAMES[dep]}]
    return {**row, "id": f"u{num}", "title": row["title"].replace("542", str(num)), "severity": None, "levelStatus": SV._status(code)}


SOON = {"from": "2026-11-11T05:00:00Z", "until": "2026-11-12T04:59:00Z"}


@pytest.mark.parametrize("code", SV.STATUS)
def test_the_subject_is_not_calm_with_a_warning_whose_level_is_not_known(code):
    """«Sin avisos rojos ni naranjas» lo afirmaba de un aviso que podía ser rojo. Solo tres razones lo descartan."""
    calm = code in ("sin-escala", "no-aplica", "no-calculado")
    there, nowhere = _unread(code=code), {**_unread(code=code), "geo": {"scope": "nacional", "places": []}}
    assert _edition(None, there)["email"]["subject"].endswith(f": {B.CALM if calm else 'un aviso de nivel desconocido en Tumbes'}")
    assert _edition(None, nowhere)["email"]["subject"].endswith(f": {B.CALM if calm else 'un aviso sin nivel ni lugar conocidos'}")


def test_the_site_and_the_bulletin_agree_on_what_has_no_level():
    zona = (Path(__file__).parents[2] / "public" / "assets" / "js" / "lib" / "aviso-lugar.js").read_text(encoding="utf-8")
    assert set(re.findall(r"'([\w-]+)'", re.search(r"SIN_NIVEL = new Set\(\[(.*?)\]", zona)[1])) == SV.WITHOUT_LEVEL


@pytest.mark.parametrize("rows,said", [
    ([_unread(), _unread(543, "20")], "avisos de nivel desconocido en Tumbes y Piura"),
    ([_unread(valid=SOON)], "un aviso de nivel desconocido en Tumbes, que todavía no empieza"),
    ([_unread(valid=SOON), _no_place(3)], "un aviso de nivel desconocido en Tumbes, que todavía no empieza, y un aviso rojo sin departamento legible"),
    ([_unread(valid=SOON), _unread(543, "20", valid=SOON)], "avisos de nivel desconocido en Tumbes y Piura, que todavía no empiezan"),
    ([_unread(valid=SOON), _unread(543, "20")], "avisos de nivel desconocido en Piura y Tumbes"),  # primero el que ya rige
    # Con un naranja en otro lugar, «0 en rojo» tampoco se sabe.
    ([_read("senamhi-telegram", num=7, rank=2), _unread(543, "20")], "0 en rojo, 1 en naranja y un aviso de nivel desconocido en Piura · Tumbes naranja"),
    ([_read("senamhi-telegram", num=7, rank=2), _unread(543, "20"), _no_place(3)],
     "0 en rojo, 1 en naranja, un aviso de nivel desconocido en Piura y un aviso rojo sin departamento legible · Tumbes naranja"),
    ([_read("senamhi-telegram", num=7, rank=2), _unread()], "0 en rojo, 1 en naranja y un aviso de nivel desconocido en Tumbes · Tumbes naranja"),
    # Tumbes ya está en rojo: ese nivel no puede subirlo.
    ([_read("senamhi-telegram", num=7), _unread()], "1 en rojo, 0 en naranja · Tumbes rojo")])
def test_the_subject_names_where_the_level_is_not_known(rows, said):
    assert _edition(None, *rows)["email"]["subject"].endswith(f": {said}")


def test_a_cancelled_warning_whose_level_was_not_read_leaves_the_subject_calm():
    row = _read("senamhi-avisos", "tabla", num=542)
    gone = {**row, "aviso": {**row["aviso"], "cancelled": True}, "severity": None, "levelStatus": {"label": "Nivel no leído"}}
    doc = _edition(None, gone)
    assert [e["phase"] for e in doc["events"]] == ["cancelado"] and doc["email"]["subject"].endswith(f": {B.CALM}")


@pytest.mark.parametrize("label,levels,said", [
    ("Varios niveles, hasta amarillo", ("1", "1"), B.CALM), ("Varios niveles", ("1", "1"), B.CALM),
    ("Varios niveles, hasta naranja", ("1", "1", "2"), "1 llega a naranja en los próximos días")])
def test_a_level_that_the_maps_give_place_by_place_is_known(label, levels, said):
    """Un boletín del COEN con mapas (``senamhi_idesep``) dice el nivel de cada departamento: hoy, amarillo en Tumbes."""
    row = _with_days(_unread(code="multinivel"), *levels)
    row["levelStatus"]["label"] = label
    assert _edition(None, row)["email"]["subject"].endswith(f": {said}")


def test_a_day_without_warnings_names_the_departments_in_calm():
    assert "Sin avisos relacionados con El Niño: Amazonas" in _edition(None)["email"]["html"]


@pytest.mark.parametrize("rows,said", [
    ([_no_place(1)], "sin avisos rojos ni naranjas"),  # el asunto habla de naranjas y rojos, y no hay
    ([_no_place(3), _read("senamhi-telegram", num=7, rank=2)], "0 en rojo, 1 en naranja y un aviso rojo sin departamento legible · Tumbes naranja")])
def test_the_subject_adds_the_warning_without_a_place_to_the_rest(rows, said):
    assert _edition(None, *rows)["email"]["subject"].endswith(f": {said}")


def test_the_note_stays_when_all_the_others_are_over():
    """El de Tumbes termina el 11 y el que no tiene lugar sigue hasta el 12: la nota y «ya vencieron» se dicen las dos."""
    longer = {**_no_place(), "valid": {"from": "2026-11-10T05:00:00Z", "until": "2026-11-13T04:59:00Z"}}
    doc = _edition(None, longer, _read("senamhi-telegram", num=7, rank=2))
    text = next(x["text"] for x in doc["moments"][0]["headline"] if x["id"] == "avisos")
    assert "que no se pudieron leer, hasta jue 12 nov, 23:59" in text and "ya vencieron" in text


def test_a_warning_that_comes_back_after_being_cancelled_is_not_new():
    row = _read("senamhi-avisos", "tabla", num=542)
    gone = {**row, "aviso": {**row["aviso"], "cancelled": True}}
    (line,) = [c for c in _edition(_edition(_edition(None, row), gone), row)["changes"] if c["rule"] == "aviso-nuevo"]
    assert line["text"].startswith("Vuelve a regir el aviso rojo del SENAMHI: lluvias intensas en Tumbes")


def test_the_note_leaves_when_the_warning_ends():
    """La pestaña abierta usa el momento que ya pasó: el aviso termina el 11 y el del 12 no lo nombra."""
    moments = _edition(None, _no_place(), _read("senamhi-telegram", num=7, rank=2))["moments"]
    assert moments and moments[-1]["unplaced"] == "" and NO_PLACE not in moments[-1]["summary"] + moments[-1]["whatsapp"]


def _with_days(row: dict, *levels: str) -> dict:
    """La misma entrada con un mapa por día: el 9 de noviembre (que ya terminó), el 10 y los que sigan."""
    days = [{"from": f"2026-11-{9 + i:02d}T05:00:00Z", "until": f"2026-11-{10 + i:02d}T04:59:59Z", "levels": {lv: ["240101"]}}
            for i, lv in enumerate(levels)]
    return {**row, "detail": {"zones": days}, "valid": {**row["valid"], "from": days[0]["from"]}}


@pytest.mark.parametrize("source,start", [("senamhi-telegram", "naranja del SENAMHI en Telegram: "), ("senamhi-avisos", "naranja del SENAMHI: ")])
def test_a_level_that_the_maps_lower_is_not_put_in_the_mouth_of_the_message(source, start):
    """El mensaje dijo rojo y el mapa de hoy da naranja: ese naranja no lo dijo en Telegram. Tampoco en la lectura rápida."""
    row = _with_days(_read(source), "3", "2")
    for text, head in ((_new_aviso_text(row), "Nuevo aviso"), (_edition(None, row)["headline"][0]["brief"], "El aviso más alto es el")):
        assert text.startswith(f"{head} {start}") and (BY_MAPS in text) == (source == "senamhi-telegram"), text


def test_the_level_of_the_maps_wins_and_brings_its_origin():
    """Dos copias del mismo aviso, y solo una con mapas: manda la que los tiene (``_merge_level``)."""
    rows = [_read("senamhi-telegram", num=542), _with_days(_read("indeci-coen", "mapas", num=542, rank=2, **COEN), "2", "2")]
    texts = [c["text"] for c in _edition(_edition(None), *rows)["changes"] if c["rule"] == "aviso-nuevo"]
    assert len(texts) == 1 and texts[0].startswith("Nuevo aviso naranja del SENAMHI en Telegram: ") and BY_MAPS in texts[0]


def test_a_copy_with_maps_and_the_same_level_does_not_take_the_credit():
    rows = [_read("senamhi-avisos", "tabla", num=542), _with_days(_read("senamhi-telegram", num=542), "3", "3")]
    texts = [c["text"] for c in _edition(_edition(None), *rows)["changes"] if c["rule"] == "aviso-nuevo"]
    assert len(texts) == 1 and texts[0].startswith("Nuevo aviso rojo del SENAMHI: ") and "nivel según" not in texts[0]


def _merged_text(told: dict, mapped: dict) -> str:
    """El aviso nuevo de un mensaje de Telegram y de la copia del INDECI, con mapas, del mismo aviso; cada una con su nivel."""
    rows = {**_read("senamhi-telegram", num=542), "severity": told}, _with_days({**_read("indeci-coen", num=542, **COEN), "severity": mapped}, "3", "3")
    text, = [c["text"] for c in _edition(_edition(None), *rows)["changes"] if c["rule"] == "aviso-nuevo"]
    return text


def test_the_word_of_a_level_and_its_origin_come_from_the_same_copy():
    """El Telegram dice «rojo» y la copia del INDECI, con los mapas, «Nivel 4»: son el mismo nivel, y el Telegram no dijo ese número."""
    text = _merged_text({"rank": 3, "label": "Rojo", "basis": "color en el texto"}, {"rank": 3, "label": "Nivel 4", "basis": "color del aviso citado"})
    assert text.startswith("Nuevo aviso rojo del SENAMHI en Telegram: ") and "nivel" not in text.lower()


def test_without_a_level_the_copy_with_maps_says_more():
    text = _merged_text({"rank": 0, "label": "Nivel no leído"}, {"rank": 0, "label": "Varios niveles"})
    assert "(con zonas de distintos niveles)" in text and "no leído" not in text


def test_the_maps_that_paint_a_bulletin_of_the_coen_are_the_ones_of_the_senamhi():
    """Un boletín con varios niveles no trae uno propio: el rojo sale de la capa del SENAMHI, y se leía como del INDECI."""
    row = {**_with_days(_read("indeci-coen", **COEN), "3", "3"), "title": "Aviso de corto plazo del COEN",
           "severity": {"rank": 0, "label": "Varios niveles"}}
    assert "(en los mapas del SENAMHI, rojo)" in _new_aviso_text(row)


def _starts(row: dict) -> str:
    """La línea del día en que empieza un aviso que se esperaba para el 11."""
    soon = {**row, "valid": {"from": "2026-11-11T05:00:00Z", "until": "2026-11-12T04:59:00Z"}}
    return next(c["text"] for c in _edition(_edition(None, soon), row)["changes"] if c["rule"] == "aviso-empieza")


def test_a_warning_that_starts_says_its_level_its_place_and_where_it_was_read():
    """«Ya rige: Aviso meteorológico N° 541 del SENAMHI… (SENAMHI)» salía al momento sin decir si era rojo ni dónde."""
    assert _starts(_read("senamhi-telegram", "tabla")) == (
        f"Empieza el aviso rojo del SENAMHI en Telegram: lluvias intensas en Tumbes, hasta mié 11 nov, 23:59{BY_LIST}.")
    assert _starts(_no_place(2)) == f"Empieza el aviso naranja del SENAMHI: {NO_PLACE}."


def test_a_warning_that_starts_below_its_highest_level_says_todays_first():
    """Naranja hoy en Tumbes y rojo desde mañana en Piura: la línea nombraba solo Piura, donde todavía no empieza."""
    row = _with_days(_read("senamhi-avisos", "mapas"), "1", "2", "3")
    row["detail"]["zones"][2]["levels"] = {"2": ["240101"], "3": ["200101"]}
    row["valid"]["until"] = "2026-11-12T04:59:00Z"
    ahead = {**row, "valid": {**row["valid"], "from": "2026-11-11T05:00:00Z"}, "detail": {"zones": row["detail"]["zones"][2:]}}
    (line,) = [c for c in _edition(_edition(None, ahead), row)["changes"] if c["rule"] == "aviso-empieza"]
    assert line["text"].startswith("Empieza el aviso del SENAMHI: lluvias intensas, el mar 10 nov naranja en Tumbes; rojo en Piura, desde mié 11 nov, 00:00")
    assert line["tier"] == "inmediata"


@pytest.mark.parametrize("row", [_read("senamhi-telegram"), _read("indeci-coen-boletines", **COEN), _read("indeci-coen-boletines", rank=1, **COEN)])
def test_a_warning_that_starts_lower_says_who_gave_todays_level(row):
    row = _with_days(row, "1", "2", "3")
    if row["severity"]["rank"] == 1:  # el boletín del COEN que reúne zonas de distintos niveles
        row["severity"] = {**row["severity"], "rank": 0, "label": "Varios niveles"}
    row["detail"]["zones"][2]["levels"] = {"2": ["240101"], "3": ["200101"]}
    line = B._starting_line(_edition(None, row)["events"][0], NOW)
    assert "el mar 10 nov naranja en Tumbes; rojo en Piura" in line and line.endswith(f"{BY_MAPS}."), line


OFFICIAL = {"aviso-nuevo": "https://x.pe/aviso?a=1&b=2", "enfen-estado": "https://enfen.pe/22", "noaa-estado": "https://noaa.gov/x",
            "escenario-nuevo": "https://cenepred.pe/e"}


def _with_every_change() -> dict:
    """Una edición en que cambian un aviso, el ENFEN, la NOAA, el escenario del CENEPRED y dos departamentos."""
    def official(status: str, noaa: str) -> dict:
        return {"enfen": {"status": status, "number": 22, "documentUrl": OFFICIAL["enfen-estado"]},
                "noaa": {"status": noaa, "url": OFFICIAL["noaa-estado"]}}

    def scenario(n: int) -> dict:
        return {"scenario": {"id": n, "from": "2026-11", "until": "2027-01"}, "districts": {"240101": [[0, 1]]}, "url": OFFICIAL["escenario-nuevo"]}

    def feed(*rows: dict) -> dict:
        return {"groups": [{"id": "alertas", "items": list(rows)}]}

    old = {**_read("senamhi-avisos", "tabla", rank=2, num=9), "id": "viejo", "url": "https://x.pe/viejo",
           "geo": {"places": [{"code": "20", "level": "departamento"}]}}
    before = B.build(feed(old), official("Vigilancia", "a"), scenario(1), NOW)
    before["state"]["deps"]["20"] = 1  # Piura sube por un aviso que ya se había comunicado
    return B.build(feed(old, {**_read("senamhi-avisos", "tabla", num=542), "url": OFFICIAL["aviso-nuevo"]}),
                   official("Alerta", "b"), scenario(2), NOW, before)


def test_each_change_links_what_the_institution_published():
    """El correo decía «Nuevo aviso rojo del SENAMHI» y no había forma de abrir ese aviso."""
    doc = _with_every_change()
    links = {c["rule"]: c.get("url") for c in doc["changes"]}
    assert links == {**OFFICIAL, "departamento-sube": "https://x.pe/viejo"}
    for url in links.values():
        said = url.replace("&", "&amp;")
        assert f'<a href="{said}"' in doc["email"]["html"].split("<!--cambios-->")[1].split("<!--/cambios-->")[0]
        assert url in doc["email"]["text"] and html.escape(f'<a href="{said}">', quote=False) in B.atom_feed(doc, "https://o.pe")
    assert not [u for u in links.values() if u in doc["whatsapp"]]  # el primer enlace se llevaría la vista previa del mapa


def test_a_change_of_a_warning_links_that_warning_and_no_other():
    evs = [{"key": "a", "url": "https://x.pe/a"}, {"key": "b", "url": "https://x.pe/b"}]
    assert B._behind({"rule": "aviso-nuevo", "key": "b"}, evs) == evs[1:]


def test_a_department_links_the_highest_of_its_warnings_that_has_a_link():
    top = {**_read("senamhi-avisos", "tabla", num=542), "url": None}
    same, lower = ({**_read("senamhi-telegram", num=n, rank=r), "id": f"t{n}", "url": f"https://x.pe/{n}"} for n, r in ((7, 3), (8, 2)))
    assert _rise(top, same) == "https://x.pe/7"
    assert _rise(top, lower) is None  # el rojo no tiene enlace, y el del naranja no explica que suba a rojo


def _rise(*rows: dict) -> Optional[str]:
    """El enlace de «Tumbes sube…» cuando esos avisos ya se habían comunicado."""
    before = _edition(None, *rows)
    before["state"]["deps"]["24"] = 0
    (c,) = _edition(before, *rows)["changes"]
    assert c["rule"] == "departamento-sube"
    return c.get("url")


def test_a_department_that_rises_today_does_not_link_the_warning_of_tomorrow():
    today, soon = ({**_read("senamhi-telegram", num=n, rank=r), "id": f"t{n}", "url": f"https://x.pe/{n}"} for n, r in ((7, 1), (8, 3)))
    soon["valid"] = {"from": "2026-11-11T05:00:00Z", "until": "2026-11-12T04:59:00Z"}
    assert _rise(today, soon) == "https://x.pe/7"


def test_a_data_query_is_not_a_link_for_a_reader():
    """Los avisos de ríos y quebradas salen del GeoServer: su dirección abre un JSON, y a veces vacío."""
    raw = "https://idesep.senamhi.gob.pe/geoserver/ows?service=WFS&outputFormat=application/json&cql_filter=num_aviso%3D2025"
    doc = _edition(_edition(None), {**_read("senamhi-hidrologicos"), "url": raw})
    assert doc["events"][0]["dataUrl"] == raw and "url" not in doc["changes"][0]


def test_a_change_without_a_safe_link_goes_without_it():
    doc = _edition(_edition(None), {**_read("senamhi-avisos", "tabla", num=542), "url": "javascript:alert(1)"})
    assert "url" not in doc["changes"][0] and "javascript" not in json.dumps(doc)
    new = {"rule": "escenario-nuevo"}
    assert B._official_link(new, {**doc, "scenario": {"url": "javascript:alert(1)"}}) == {} == B._official_link({"rule": "otra"}, doc)
    doc["recent"][0]["changes"][0]["url"] = 'https://x.pe/" onclick="x'  # una edición anterior ya publicada
    assert "onclick" not in B.atom_feed(doc, "https://o.pe")


@pytest.mark.parametrize("words,said", [
    (["lluvias", "inundaciones"], "lluvias e inundaciones"), (["Lima", "Arequipa", "Ica"], "Lima, Arequipa e Ica"),
    (["huaicos", "hielo"], "huaicos y hielo"), (["Ica", "Lima"], "Ica y Lima"), (["viento", "Íllimo"], "viento e Íllimo")])
def test_and_changes_before_the_sound_i(words, said):
    assert B.join_es(words) == said


def test_a_warning_without_a_level_does_not_say_whose_level_it_is():
    row = {**_read("senamhi-telegram", "tabla"), "severity": {"rank": 0, "basis": BASES["tabla"]}}
    assert "nivel según" not in _new_aviso_text(row)


def test_every_senamhi_feed_has_a_name_for_the_reader():
    from enso.news import FEEDS

    from enso.sourcefeed import DIRECT

    feeds = {f.id for f in FEEDS if f.id.startswith("senamhi-")} | {DIRECT.removeprefix("news-")}
    assert len(feeds) == 6 and feeds == B.CHANNELS.keys()


def test_the_counts_behind_not_waiting_come_from_the_reviewed_changes():
    """Los números con que se decidió no esperar a un segundo canal (T18) salen de la lista de cambios revisados."""
    with (FIX / "cambios-ediciones-73-86.csv").open(encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    seen = [r["instituciones"] for r in rows if r["instituciones"]]
    text = f"de los {len(rows)} cambios inmediatos a naranja o rojo de las ediciones 73 a 86 (20 al 24 de diciembre) se pudieron " \
           f"revisar {len(seen)}, y {seen.count('una')} los decía una sola institución"
    assert text in (Path(__file__).resolve().parents[2] / T18).read_text(encoding="utf-8")


def _lost_places(start: str, hazard: str) -> int:
    """Con cuántos departamentos el asunto, cortado como lo corta n8n, queda sin el lugar."""
    cut = [(name, re.sub(r"\s+\S*$", "", f"{start}: {hazard} en {name}, hasta mié 11 nov"[:89])) for name in B.DEP_NAMES.values()]
    return sum(f" en {name}" not in subject for name, subject in cut)


def _lost_by_level(hazard: str, channel: str = " en Telegram") -> list[int]:
    starts = (f"rojo del SENAMHI{channel}", f"naranja del SENAMHI{channel}", f"del SENAMHI{channel} (nivel 4)")
    return [_lost_places(f"Nuevo aviso {start}", hazard) for start in starts]


def test_the_places_that_the_channel_pushes_out_of_the_subject_are_the_ones_we_say():
    """T18 dice con cuántos departamentos « en Telegram» quita el lugar del asunto. La regla del corte es la de n8n."""
    root = Path(__file__).resolve().parents[2]
    assert "if (lead.length > 90) lead = `${lead.slice(0, 89).replace(/\\s+\\S*$/, '')}…`;" in (root / "n8n/lib/boletin.js").read_text(encoding="utf-8")
    long, two = "huaicos y activación de quebradas", "lluvias intensas y caudal de ríos"
    assert _lost_by_level(long, "") == _lost_by_level("lluvias en curso") == _lost_by_level("lluvias intensas") == [0, 0, 0]
    red, orange, number = _lost_by_level(long)
    assert _lost_by_level(two) == [red, orange, number]
    said = f"con {red} de los {len(B.DEP_NAMES)} departamentos en un aviso rojo, con {orange} en uno naranja y con {number} en uno de nivel 3 o 4"
    assert said in (root / T18).read_text(encoding="utf-8")


def test_headline_names_the_issuer_and_never_says_nivel_varios_niveles():
    it = _aviso("INDECI", "Aviso de corto plazo ante lluvias intensas (boletín N° 333 del COEN)", "Varios niveles", 2)
    brief = next(h for h in B.build({"groups": [{"id": "alertas", "items": [it]}]}, {}, None, NOW)["headline"]
                 if h["id"] == "avisos")["brief"]
    assert brief.startswith("El aviso más alto es el del INDECI (con zonas de distintos niveles): ")
    it = _aviso("INDECI", "Aviso meteorológico N° 490 del SENAMHI: precipitaciones", "Rojo", 3)
    brief = next(h for h in B.build({"groups": [{"id": "alertas", "items": [it]}]}, {}, None, NOW)["headline"]
                 if h["id"] == "avisos")["brief"]
    assert brief.startswith("El aviso más alto es el rojo del SENAMHI, difundido por el INDECI: ")


# --- «Sus datos», junto al formulario: lo que dice contra lo que hacen la base y los flujos --------------

ROOT = Path(__file__).resolve().parents[2]


def _privacy_text():
    js = (ROOT / "public/assets/js/boletin.js").read_text(encoding="utf-8")
    return re.sub(r"<[^>]+>", " ", re.search(r'<h3 id="bol-privacy"[^>]*>(.*?)</div>', js, re.S).group(1))


def _senders(flow):
    nodes = json.loads((ROOT / "n8n/dist" / flow).read_text(encoding="utf-8"))["nodes"]
    return {n["type"].split(".")[-1].capitalize() for n in nodes if n["name"].startswith("Enviar por ")}


def test_the_privacy_text_names_everyone_who_handles_the_address():
    """Decía «No se comparte con nadie» mientras cada dirección pasaba por n8n y Gmail. Quien la maneja se saca de los
    flujos y de la función, no de una lista escrita aquí: si mañana manda otro servicio, la prueba falla."""
    text = _privacy_text()
    senders = [_senders(f) for f in ("enso-n8n-boletin.json", "enso-n8n-boletin-confirmar.json")]
    assert senders == [{"Gmail"}, {"Gmail"}]
    # La base D1 con las suscripciones, los flujos que las leen y quien manda el correo.
    assert not [who for who in {"Cloudflare", "n8n", "Estados Unidos"}.union(*senders) if who not in text]
    assert not re.search(r"no se comparte|con nadie", text, re.I)
    assert "salen del Perú" in text


def test_the_privacy_text_names_every_way_the_function_can_send():
    """La función puede mandar por el webhook de n8n o por otro servicio, según los secretos que tenga: cada vía que no sea
    n8n está en el texto, que la muestra cuando ``estado`` dice que es la que se usa."""
    src = (ROOT / "functions/_lib/boletin-subs.js").read_text(encoding="utf-8")
    ways = set(re.findall(r"\? '(\w+)'", re.search(r"^const mailer = .*$", src, re.M).group(0)))
    assert ways == {"resend", "webhook"}
    js = (ROOT / "public/assets/js/boletin.js").read_text(encoding="utf-8")
    assert not [w for w in ways - {"webhook"} if f"MAIL_VIA === '{w}'" not in js or w.capitalize() not in _privacy_text()]


def test_the_privacy_text_says_what_stays_after_leaving():
    """La baja borra la fila de la lista, no los correos que ya salieron ni el registro de n8n."""
    text = " ".join(_privacy_text().split())
    assert "no se borran con la baja" in text and "hasta que alguien los borre a mano" in text and "registro del servidor de envíos" in text


def test_the_accepted_text_changes_version_with_the_notice():
    """El aviso que acompaña la casilla cambió: la página nueva dice que mostró «v2», y se distingue de las demás."""
    js = (ROOT / "public/assets/js/boletin.js").read_text(encoding="utf-8")
    assert "acepto: true, aviso: 'v2'" in js and "copias de la lista" in _privacy_text()


def test_the_privacy_text_mentions_every_stored_column():
    """Cada columna con datos de la persona en ``boletin_subs`` tiene su palabra en el texto."""
    src = (ROOT / "functions/_lib/boletin-subs.js").read_text(encoding="utf-8")
    ddl = re.search(r"CREATE TABLE IF NOT EXISTS boletin_subs \((.*?)\)`", src, re.S).group(1)
    cols = {c.split()[0] for c in ddl.split(",")}
    said = {"email": "su correo", "freq": "frecuencia", "deps": "departamentos", "consent": "aceptación",
            "created_at": "cuándo se anotó", "confirmed_at": "confirmó", "updated_at": "cambió algo",
            "mail_day": "correos de confirmación", "mail_n": "correos de confirmación"}
    assert cols - {"id", "status"} == set(said), "columna nueva: dígalo en «Sus datos» y aquí"
    text = _privacy_text()
    assert not [c for c, w in said.items() if w not in text]
    assert "no muestra su dirección IP" in text


def _cambios(n: int) -> list[dict]:
    return [{"rule": "nuevo", "tier": "media", "text": f"Cambio {i} de la edición de ejemplo."} for i in range(1, n + 1)]


@pytest.mark.parametrize("salida", [B.email_text, B.email_html])
@pytest.mark.parametrize("n, faltan", [(8, []), (9, []), (10, ["Y 2 cambios más en el boletín"]), (12, ["Y 4 cambios más en el boletín"])])
def test_los_cambios_que_no_caben_se_cuentan_en_el_correo(doc, salida, n, faltan):
    """Con doce cambios, el correo listaba ocho y nada decía que hubiera más."""
    texto = salida(copy.deepcopy(doc) | {"changes": _cambios(n)}, "https://sitio.example")
    assert re.findall(r"Cambio (\d+) de", texto) == [str(i) for i in range(1, (n if n < 10 else 8) + 1)]
    assert re.findall(r"Y \d+ cambios? más en el boletín", texto) == faltan


def _imagen(n: int, renglones: int) -> tuple[list[str], int, int]:
    """Los renglones de la imagen con ``n`` cambios, cuántos dibuja y cuántos dice que faltan."""
    from enso import boletin_img

    lineas = boletin_img.change_lines(_cambios(n), renglones)
    return lineas, sum(x.startswith("- ") for x in lineas), sum(int(x.split()[1]) for x in lineas if x.startswith("Y "))


@pytest.mark.parametrize("renglones", range(1, 12))
@pytest.mark.parametrize("n", [1, 3, 4, 12])
def test_la_imagen_dibuja_cambios_enteros_y_cuenta_los_demas(renglones, n):
    """La imagen para compartir dibujaba tres cambios y callaba el resto. Quepan los que quepan, entre dibujados y contados
    salen todos."""
    lineas, dibujados, contados = _imagen(n, renglones)
    assert len(lineas) <= renglones and dibujados <= max(3, n * (n == 4))
    assert dibujados + contados == n, lineas


@pytest.mark.parametrize("n, dibuja, cuenta", [(3, 3, 0), (4, 4, 0), (5, 3, 2)])
def test_la_imagen_no_dice_que_falta_un_cambio_si_ese_cambio_cabe(n, dibuja, cuenta):
    assert _imagen(n, 20)[1:] == (dibuja, cuenta)


def test_la_frase_nombra_los_peligros_que_sobran_o_los_cuenta():
    segs = [{"rank": 3, "hazards": ["lluvias", "huaicos", "oleaje", "caudal"], "now": True}]
    cuenta = {"rojo": 1, "naranja": 0, "amarillo": 0, "sinNivel": 0}
    assert "por lluvias, huaicos, oleaje y caudal" in B._levels_text(segs, cuenta)
    segs[0]["hazards"] += ["viento"]
    assert "por lluvias, huaicos, oleaje y 2 más" in B._levels_text(segs, cuenta)


def _institution_page_on_top(d: dict) -> tuple[dict, str, str]:
    """Sintético: el aviso de nivel más alto solo tiene la página de su institución, y los menores una propia."""
    seg = next(s for s in d["segments"] if s["rank"] >= 0 and len(set(s["eventRanks"])) > 1)
    by_key = {e["key"]: e for e in d["events"]}
    for k, r in zip(seg["events"], seg["eventRanks"]):
        by_key[k].update(url="https://example.pe/menor", urlOf=None)
        if r == max(seg["eventRanks"]):
            by_key[k].update(url="https://example.pe/alto", urlOf=B.INSTITUTION)
    return seg, "https://example.pe/alto", "https://example.pe/menor"


def test_the_email_links_a_department_to_a_notice_at_the_level_it_shows(doc):
    d = json.loads(json.dumps(doc))
    seg, alto, menor = _institution_page_on_top(d)
    d["segments"] = [seg]
    h = B.email_html(d, "https://x/")
    assert alto in h and menor not in h


def test_the_events_csv_keeps_the_address_that_was_read(doc):
    d = json.loads(json.dumps(doc))
    d["events"][0]["dataUrl"] = "https://example.pe/wfs?service=WFS"
    rows = list(csv.DictReader(io.StringIO(B.csv_events(d))))
    assert rows[0]["datos"] == "https://example.pe/wfs?service=WFS" and rows[1]["datos"] == (d["events"][1].get("dataUrl") or "")


@pytest.mark.parametrize("first,then", [({"2": ["240101"]}, {"1": ["200101"]}), ({"1": ["240101"]}, {"2": ["200101"]})])
def test_a_warning_that_starts_gives_no_place_a_level_that_no_map_gives(first, then):
    """El aviso dice rojo y sus mapas llegan a naranja: «rojo en Tumbes (nivel según los mapas del SENAMHI)» era falso."""
    row = _read("senamhi-avisos")
    row["detail"] = {"zones": [{"from": "2026-11-10T05:00:00Z", "until": "2026-11-11T04:59:00Z", "levels": first},
                               {"from": "2026-11-11T05:00:00Z", "until": "2026-11-12T04:59:00Z", "levels": then}]}
    line = B._starting_line(_edition(None, row)["events"][0], NOW)
    assert line.startswith("Empieza el aviso rojo del SENAMHI: lluvias intensas en ") and "(en sus mapas, naranja)" in line, line
