"""Boletín de eventos de El Niño (enso/boletin.py) con la publicación real del 10 de noviembre de 2026."""

from __future__ import annotations

import copy
import csv
import io
import json
import re
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import pytest

from enso import boletin as B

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


def test_email_is_self_contained_and_escapes_text(doc):
    h = doc["email"]["html"]
    assert "<script" not in h.lower() and "<svg" not in h.lower() and "<img" not in h.lower()
    assert h.count('role="img"') == 1  # el mosaico
    assert all(f">{a}<" in h for a in B.ABBR.values())
    assert "<!--cambios-->" in h and "#/boletin" in h and "wa.me/?text=" in h
    evil = copy.deepcopy(doc)
    evil["headline"][0]["text"] = '<img src=x onerror=alert(1)>'
    assert "<img src=x" not in B.email_html(evil, "https://x/")
    assert doc["email"]["subject"].startswith("Boletín El Niño N° 1: ")
    assert "Tumbes" in doc["email"]["text"] and "data/boletin-compartir.html?n=1" in doc["whatsapp"]
    assert len(doc["whatsapp"]) < 1000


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


def test_links_from_sources_are_http_only_and_dates_are_iso():
    d = B.build(_item(url="javascript:alert(1)", document="data:text/html,x"), {}, None, NOW)
    assert d["events"][0]["url"] is None
    assert "javascript:" not in json.dumps(d)
    d = B.build(_item(valid={"from": "2026-11-10 14:00:00+00:00", "until": "2026-11-10T20:00:00Z"}), {}, None, NOW)
    assert d["events"][0]["from"] == "2026-11-10T14:00:00+00:00"  # Safari no entiende la fecha con espacio


def test_csv_cells_never_start_a_formula():
    d = B.build(_item(title="=HYPERLINK(\"http://x\")", institution="+SENAMHI", geo={"places": [
        {"code": "2401", "level": "provincia", "name": "@Tumbes", "confidence": 0.9}]}), {}, None, NOW)
    for text in (B.csv_events(d), B.csv_segments(d)):
        for row in csv.reader(io.StringIO(text)):
            assert not any(re.match(r"^[=+\-@\t\r]", c) for c in row if not re.match(r"^-?\d", c)), row


def test_quick_reading_fields(doc):
    assert doc["summary"].startswith("19 departamentos en rojo") and "ENFEN" in doc["summary"]
    assert [w["id"] for w in doc["timeline"]] == ["ahora", "24h", "72h", "despues"]
    assert {g["rank"] for g in doc["guidance"]} == {3, 2, 1, -1} and doc["guidanceSource"]
    p = next(x for x in doc["enso"]["probabilities"] if x["region"] == "nino12")
    assert p["other"] == round(sum(x["pct"] for x in p["all"]) - sum(x["pct"] for x in p["summer"]), 1)
    assert doc["enso"]["enfen"]["step"] == 2 and doc["enso"]["enfen"]["phase"] == "nino"
    # «… y Tumbes y otros» era un error de redacción.
    assert not re.search(r" y [A-ZÁÉÍÓÚ][a-záéíóú]+ y otros", " ".join(h["text"] for h in doc["headline"]))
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
    evil = dict(d, summary='"><script>alert(1)</script>')
    page = I.share_page(evil, "https://x.pe/")
    assert "<script>" not in page and 'property="og:image" content="https://x.pe/data/boletin.png?n=' in page
    assert f'og:url" content="https://x.pe/data/boletin-compartir.html?n={d["edition"]}"' in page
    assert 'http-equiv="refresh"' in page and "#/boletin" in page
    assert I._plain("Ñuñoa «Alerta» · N°") == "NUNOA ALERTA · N°"


def _inputs_for_share():
    import json as _json

    fix = Path(__file__).parent / "fixtures" / "boletin"
    rd = lambda n: _json.loads((fix / n).read_text(encoding="utf-8"))  # noqa: E731
    off = rd("oficial-2026-11-10.json")
    return rd("feed-alertas-2026-11-10.json"), off["official"], rd("escenario-distritos-2026-11-10.json")


def test_atom_feed_carries_the_map_of_the_current_edition(doc):
    x = B.atom_feed(doc, "https://x.pe/")
    assert x.count('rel="enclosure" type="image/png"') == 1 and "data/boletin.png?n=1" in x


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
    return {"id": "n", "source": {"INDECI": "news-indeci-coen", "SENAMHI": "news-senamhi-lluvias"}.get(institution, "news-dhn-avisos"),
            "institution": institution, "kind": "pronostico", "title": title, "hazards": ["lluvias"],
            "date": "2026-11-10T10:00:00Z", "severity": {"rank": rank, "label": label},
            "valid": {"from": "2026-11-10T05:00:00Z", "until": "2026-11-12T04:59:00Z"},
            "geo": {"places": [{"code": "24", "level": "departamento"}]}}


@pytest.mark.parametrize("institution,title,label,rank,start", [
    # Títulos de la publicación del 30 de noviembre de 2026.
    ("INDECI", "Aviso meteorológico N° 490 del SENAMHI: precipitaciones en la costa norte y sierra", "Rojo", 3,
     "Nuevo aviso rojo del SENAMHI, difundido por el INDECI: lluvias intensas en Tumbes (leído solo en el portal del INDECI), "),
    ("SENAMHI", "SENAMHI · aviso de precipitaciones para 24 horas, nivel 4: Piura, Cajamarca y Tumbes", "Nivel 4", 3,
     "Nuevo aviso del SENAMHI (nivel 4): lluvias intensas en Tumbes (leído solo en sus mapas), "),
    ("INDECI", "Aviso de corto plazo ante lluvias intensas (boletín N° 333 del COEN)", "Varios niveles", 2,
     "Nuevo aviso del INDECI (con zonas de distintos niveles): lluvias intensas en Tumbes (leído solo en su portal), "),
    ("DHN", "Aviso especial de oleaje N° 52: oleaje de ligera a fuerte intensidad", "Sin escala de niveles", 1,
     "Nuevo aviso de la DHN: "),
])
def test_new_aviso_names_who_issued_it_and_reads_as_a_sentence(institution, title, label, rank, start):
    """El nivel va en minúscula y como palabra de la frase; «Varios niveles» y las etiquetas que no son un nivel no
    se pegan a «aviso»; un aviso del SENAMHI difundido por el INDECI es del SENAMHI."""
    assert _new_aviso_text(_aviso(institution, title, label, rank)).startswith(start)


def test_headline_names_the_issuer_and_never_says_nivel_varios_niveles():
    it = _aviso("INDECI", "Aviso de corto plazo ante lluvias intensas (boletín N° 333 del COEN)", "Varios niveles", 2)
    brief = next(h for h in B.build({"groups": [{"id": "alertas", "items": [it]}]}, {}, None, NOW)["headline"]
                 if h["id"] == "avisos")["brief"]
    assert brief.startswith("El aviso más alto es el del INDECI (con zonas de distintos niveles): ")
    it = _aviso("INDECI", "Aviso meteorológico N° 490 del SENAMHI: precipitaciones", "Rojo", 3)
    brief = next(h for h in B.build({"groups": [{"id": "alertas", "items": [it]}]}, {}, None, NOW)["headline"]
                 if h["id"] == "avisos")["brief"]
    assert brief.startswith("El aviso más alto es el rojo del SENAMHI, difundido por el INDECI: ")


# --- En qué canal se leyó un aviso (enso/corroboracion.py), con las alertas reales del 24 de diciembre de 2026 -----

DEC = datetime(2026, 12, 25, 1, 26, tzinfo=timezone.utc)
MORNING = datetime(2026, 12, 24, 12, 0, tzinfo=timezone.utc)   # 07:00 en Lima: rigen los huaicos rojos y su boletín del COEN
RAIN_24H = "alert-f1c5d8705f3113b8"     # capa de lluvias, nivel 4: Piura, Lambayeque y Tumbes
RED_RIVER = "alert-f60ab2d52031084e"    # capa hidrológica, umbral rojo: río Chira (Piura), N° 1956
TELEGRAM = "alert-e1220b483f232412"     # Telegram; su nivel 4 sale de los mapas del SENAMHI
MUDSLIDES = "alert-49b900c0a3ce15fd"    # capa de quebradas, nivel 4
IN_TELEGRAM = "el Telegram del SENAMHI"
DAY = {"from": "2026-12-25T05:00:00Z", "until": "2026-12-26T04:59:00Z"}  # el 25: la capa termina al mediodía


@pytest.fixture(scope="module")
def dec_items():
    doc = json.loads((FIX / "feed-alertas-2026-12-24.json").read_text(encoding="utf-8"))
    items = {i["id"]: i for i in doc["groups"][0]["items"]}
    # Ese día la copia aún no guardaba el fenómeno de los mapas (``fen``). El de los avisos 532 a 534, leído del GeoServer el
    # 25: precipitaciones (1) y viento (10).
    for it in items.values():
        for z in (it.get("detail") or {}).get("zones") or []:
            if z.get("map"):
                z["fen"] = "10" if "viento" in it["title"].lower() else "1"
    return items


def _titled(items, text):
    (it,) = [i for i in items.values() if text in i["title"]]
    return it


def _feed(items):
    return {"groups": [{"id": "alertas", "items": list(items)}]}


def _news(items, before=(), now=DEC):
    """La edición que sigue a una con ``before`` cuando aparecen ``items``."""
    prev = B.build(_feed(before) if before else _feed([]), {}, None, now)
    return B.build(_feed([*before, *items]), {}, None, now, prev)


def _event(doc, id_):
    return next(e for e in doc["events"] if e["id"] == id_)


def _deps(*codes):
    return {"places": [{"code": c, "level": "departamento", "confidence": 0.95} for c in codes]}


def _fake_telegram(row=None, **kw):
    """Un «aviso rojo» del canal de Telegram que ninguna otra fuente tiene. ``row``: la fila de la tabla que enlaza."""
    from enso.senamhi_avisos import Table
    from enso.severity import assess

    title = "Aviso del SENAMHI: del 24 al 26 de diciembre, se esperan lluvias extremas en Lima y Callao, aviso rojo."
    base = {"id": "alert-falso", "source": "news-senamhi-telegram", "institution": "SENAMHI", "title": title,
            "date": "2026-12-24T23:00:00Z", "url": "https://t.me/Senamhi_Peru/99999", "hazards": ["lluvias"], "geo": _deps("15"),
            **assess("senamhi-telegram", title, "(aviso meteorológico 29476)" if row else "", "2026-12-24T23:00:00Z", DEC,
                     Table([row]) if row else None)}
    return {**base, **kw}


def _maps(fen, levels=None, until="2026-12-27T04:59:00Z"):
    """Los mapas de un aviso como los deja ``senamhi_idesep``: rojo en Lima, con el código de su fenómeno."""
    return {"zones": [{"from": "2026-12-24T05:00:00Z", "until": until, "map": 1, "fen": fen, "levels": levels or {"3": ["150101"]}}]}


def _row(title="Lluvias extremas en Lima y Callao", start="2026-12-24", end="2026-12-26", level="rojo"):
    from enso.senamhi_avisos import Aviso

    day = datetime.fromisoformat
    return Aviso(29476, 2026, 533, title, day("2026-12-22").date(), day(start).date(), day(end).date(), level)


def test_a_red_warning_from_one_channel_goes_out_at_once_and_says_which(dec_items):
    """Un «aviso rojo» que solo trae el canal de Telegram. Sale igual, al momento, y dice dónde se leyó: en el cambio (de
    ahí salen el asunto y el cuerpo del correo), en el texto del correo y en las dos partes del de WhatsApp."""
    fake = _fake_telegram()
    assert fake["severity"]["rank"] == 3
    doc = _news([fake])
    (c,) = [c for c in doc["changes"] if c["rule"] == "aviso-nuevo"]
    assert (c["tier"], bool(doc["alert"]), c["single"]) == ("inmediata", True, "leído solo en su Telegram")
    # n8n corta el asunto a los 90 caracteres: caben el peligro, el lugar y la marca.
    assert "lluvias intensas en Lima (leído solo en su Telegram)" in c["text"][:89]
    assert "solo canal" not in B.build(_feed([dec_items[TELEGRAM]]), {}, None, DEC)["whatsapp"]


def test_the_email_and_whatsapp_say_which_channel():
    doc = _news([_fake_telegram()])
    for text in (doc["email"]["html"], doc["email"]["text"]):
        assert "Leído en un solo canal oficial: lluvias intensas en Lima, rojo (leído solo en el Telegram del SENAMHI)" in text
    changed, now = doc["whatsapp"].split("*Ahora:*")
    assert "leído solo en su Telegram" in changed and "Leído por ahora en un solo canal oficial: Lima." in now


def test_a_fake_warning_does_not_borrow_the_backing_of_a_real_one(dec_items):
    """Con la lluvia roja real de Piura vigente, un mensaje que «repite» el rojo de Piura y le suma Lima dice que lo de
    Lima se leyó solo ahí. Y la nota nombra Lima, no Piura, que sí llevan dos canales."""
    doc = _news([_fake_telegram(geo=_deps("20", "15"), valid=DAY)], [dec_items[RAIN_24H]])
    ev = _event(doc, "alert-falso")
    assert ev["alone"] == {"15": IN_TELEGRAM} and ev["single"] == f"en Lima, leído solo en {IN_TELEGRAM}"
    (item,) = [i for i in doc["singleSource"]["items"] if "Telegram" in i]
    assert item == f"lluvias intensas en Lima, rojo (leído solo en {IN_TELEGRAM})"


def test_one_feed_cannot_count_as_two_channels():
    """El canal es el feed que leyó la entrada: un enlace a otro sitio o el nombre de otra institución no lo cambian."""
    a = _fake_telegram()
    b = _fake_telegram(id="alert-falso-2", url="https://portal.indeci.gob.pe/x/", institution="INDECI")
    doc = _news([a, b])
    assert [(e["channels"], e["alone"]) for e in doc["events"]] == [([IN_TELEGRAM], {"15": IN_TELEGRAM})] * 2


@pytest.mark.parametrize("row", [
    _row("Lluvias extremas en Tumbes"),                                       # otro lugar
    _row("Incremento de viento en Lima y Callao"),                            # otro peligro, que el boletín no sigue
    _row("Oleaje anómalo en Lima y Callao"),                                  # otro peligro de El Niño
    _row(start="2026-11-20", end="2026-11-24"),                               # otras fechas, ya terminado
    _row(end="2026-12-24", start="2026-12-23"),                               # termina antes que lo que dice el mensaje
], ids=["lugar", "viento", "oleaje", "terminado", "termina-antes"])
def test_linking_a_real_red_warning_does_not_make_a_message_true(row):
    """Quien tome el canal puede enlazar un aviso rojo de verdad. El nivel del mensaje sale entonces de la tabla (si coinciden
    los días; si no, el enlace no vale), pero la tabla no dice eso de Lima en esas fechas: el aviso sigue leído solo en Telegram."""
    fake = _fake_telegram(row)
    linked = row.start <= date(2026, 12, 24) and row.end >= date(2026, 12, 26)
    assert fake["severity"]["basis"].startswith("nivel del aviso N° 533") == linked == ("aviso" in fake)
    ev = _event(_news([fake]), "alert-falso")
    assert ev["rank"] == 3 and ev["alone"] == {"15": IN_TELEGRAM}, ev
    # La corrida le pone además los mapas del aviso enlazado, que tampoco dicen eso (``fen``: viento, temperatura).
    if "viento" in row.title:
        for fen in ("10", "5", "99", ""):
            assert _event(_news([{**fake, "detail": _maps(fen)}]), "alert-falso")["alone"] == {"15": IN_TELEGRAM}, fen
    # Con un título del INDECI que cita el número, igual.
    coen = {**fake, "id": "alert-coen", "source": "news-indeci-coen", "institution": "INDECI"}
    assert _event(_news([coen]), "alert-coen")["alone"] == {"15": "el portal del INDECI"}


@pytest.mark.parametrize("more", [{}, {"hazards": ["lluvias", "huaico"]}, {"valid": {"from": "2026-12-24T05:00:00Z", "until": "2027-01-20T04:59:00Z"}}],
                         ids=["igual", "huaicos", "tres-semanas"])
@pytest.mark.parametrize("row", [None, _row()], ids=["sin-tabla", "con-tabla"])
def test_the_maps_vouch_only_for_their_own_hazard_and_dates(row, more):
    """Un mensaje que enlaza la lluvia roja de verdad, con sus mapas ya leídos: se respalda tal cual, y no si le suma huaicos o
    tres semanas. Que el portal del INDECI cite el mismo número tampoco respalda lo agregado."""
    fake = _fake_telegram(row, detail=_maps("1"), **more)
    coen = {**_fake_telegram(row, detail=_maps("1")), "id": "alert-coen", "source": "news-indeci-coen-boletines", "institution": "INDECI"}
    for items in ([fake], [fake, coen], [coen, fake]):
        ev = _event(_news(items), "alert-falso")
        assert ev["alone"] == ({"15": IN_TELEGRAM} if more else {}), ev
        assert bool(ev["single"]) is bool(more)


def test_maps_that_start_later_do_not_back_a_red_for_today():
    """El mensaje dice rojo desde hoy y los mapas que enlaza empiezan el 26: hoy lo dice él solo."""
    zones = [{**z, "from": "2026-12-26T17:00:00Z"} for z in _maps("1")["zones"]]
    assert _event(_news([_fake_telegram(detail={"zones": zones})]), "alert-falso")["alone"] == {"15": IN_TELEGRAM}


@pytest.mark.parametrize("title, single", [("Lluvias extremas en Lima y Callao", ""),
                                           ("Precipitaciones en la costa centro", f"leído en {IN_TELEGRAM} y la tabla de avisos del SENAMHI, pero no su nivel ahí")])
def test_the_table_backs_the_warning_it_lists(title, single):
    """El mismo mensaje con la fila que sí dice eso: son dos canales. Si la fila nombra una región, anuncia el aviso y no dice
    en cuál de sus departamentos rige ese nivel."""
    ev = _event(_news([_fake_telegram(_row(title))]), "alert-falso")
    assert ev["single"] == single and ev["channels"] == [IN_TELEGRAM, "la tabla de avisos del SENAMHI"]


@pytest.mark.parametrize("extra", [{"hazards": ["lluvias", "huaico"]},
                                   {"valid": {**DAY, "until": "2027-01-20T04:59:00Z"}}])
def test_what_a_message_adds_to_a_real_warning_is_only_its_own(dec_items, extra):
    """Un rojo de Piura como el de los mapas, pero que le suma huaicos o tres semanas: nadie más dice eso."""
    same = {"geo": _deps("20"), "valid": DAY}
    assert _event(_news([_fake_telegram(**same)], [dec_items[RAIN_24H]]), "alert-falso")["alone"] == {}
    assert _event(_news([_fake_telegram(**{**same, **extra})], [dec_items[RAIN_24H]]), "alert-falso")["alone"] == {"20": IN_TELEGRAM}


@pytest.mark.parametrize("until", ["2026-12-27T04:59:00Z", "2026-12-24T20:00:00Z"])
def test_maps_that_give_a_lower_level_do_not_back_the_red_of_the_text(until):
    """El mensaje dice rojo y los mapas del mismo aviso, naranja: el rojo es solo del mensaje, y la nota nombra ese canal.
    También cuando las zonas de los mapas ya terminaron y el nivel que queda es el del texto."""
    zones = [{"from": "2026-12-24T05:00:00Z", "until": until, "map": 1, "fen": "1", "levels": {"2": ["150101"]}}]
    ev = _news([_fake_telegram(detail={"zones": zones})])["events"][0]
    assert ev["rank"] == 3 and ev["single"] == f"leído solo en {IN_TELEGRAM}" and ev["channels"] == [IN_TELEGRAM], ev


def test_maps_whose_places_were_not_read_do_not_back_the_places_of_the_text(dec_items):
    """El nivel salió de los mapas, pero no se pudo leer en qué distritos rige: el lugar lo dice solo el mensaje."""
    from enso.senamhi_idesep import PAGE

    sev = dec_items[TELEGRAM]["severity"]
    assert sev["basisUrl"] == PAGE
    assert _news([_fake_telegram(severity=sev)])["events"][0]["alone"] == {"15": IN_TELEGRAM}
    ended = [{"from": "2026-12-24T05:00:00Z", "until": "2026-12-24T20:00:00Z", "map": 1, "levels": {"3": ["150101"]}}]
    assert _news([_fake_telegram(severity=sev, detail={"zones": ended})])["events"][0]["alone"] == {"15": IN_TELEGRAM}


def test_a_lower_warning_from_another_channel_does_not_back_a_red_one(dec_items):
    """Con un amarillo real de lluvias en Piura por la capa del SENAMHI, un rojo falso allí no queda respaldado."""
    layer = dec_items[RAIN_24H]
    yellow = {**layer, "severity": {**layer["severity"], "rank": 1}, "detail": {}}
    assert _event(_news([yellow, _fake_telegram(geo=_deps("20"))]), "alert-falso")["alone"] == {"20": IN_TELEGRAM}
    # El amarillo no lleva la marca: la nota es de los naranjas y rojos, los que mandan correo.
    alone = _news([yellow])
    assert alone["events"][0]["single"] == "" and alone["singleSource"] is None


@pytest.mark.parametrize("layer, bulletin", [
    (MUDSLIDES, "posible activación de quebradas (boletín N° 258 del COEN)"),
    ("alert-4842176e5e6b2957", "lluvias intensas (boletín N° 356 del COEN)"),
])
def test_the_coen_bulletin_backs_the_layer_of_the_same_warning(dec_items, layer, bulletin):
    """Los boletines de corto plazo del COEN traen provincias en varios niveles y ningún nivel único. Son el mismo aviso
    que la capa del SENAMHI: con los dos, un rojo por huaicos no puede decir que se leyó en un solo canal."""
    coen = _titled(dec_items, bulletin)
    assert not coen.get("severity") and _event(_news([dec_items[layer]], now=MORNING), layer)["alone"]
    ev = _event(_news([dec_items[layer], coen], now=MORNING), layer)
    assert ev["single"] == "" and "el portal del INDECI" in ev["channels"], ev


def test_a_bulletin_without_a_level_does_not_back_the_red_of_a_message(dec_items):
    """El COEN avisa de lluvias en Lima sin un nivel único casi todos los días: eso no respalda un rojo de Telegram."""
    coen = _titled(dec_items, "(boletín N° 357 del COEN)")
    assert "15" in {p["code"][:2] for p in coen["geo"]["places"]}
    fake = _fake_telegram(valid=coen["valid"])  # las mismas fechas: solo falta el nivel
    assert _event(_news([coen, fake]), "alert-falso")["alone"] == {"15": IN_TELEGRAM}


def test_a_level_borrowed_from_the_table_is_not_a_second_reading():
    """El portal dice rojo en su texto, y un mensaje de Telegram toma el rojo de una fila que habla de Tumbes: de Lima, el
    rojo lo dice solo el portal."""
    portal = _fake_telegram(id="alert-portal", source="news-indeci-avisos", institution="INDECI")
    borrowed = _fake_telegram(_row("Lluvias extremas en Tumbes"))
    assert borrowed["severity"]["basisUrl"] == borrowed["aviso"]["url"]
    assert _event(_news([portal, borrowed]), "alert-portal")["alone"] == {"15": "el portal del INDECI"}


def test_a_warning_read_from_the_list_has_been_read_only_there():
    """Un aviso que nadie difundió y que se lee de la lista del SENAMHI: su canal es la lista, no los mapas, y la fila de
    la que salió no lo respalda."""
    row = {**_fake_telegram(_row()), "id": "alert-lista", "source": "news-senamhi-avisos"}
    ev = _event(_news([row]), "alert-lista")
    assert (ev["channels"], ev["alone"]) == ([B.corroboracion.TABLE], {"15": B.corroboracion.TABLE})


def test_places_taken_from_the_maps_are_not_places_the_text_named():
    """Los departamentos que una entrada toma de las zonas del aviso (``zonas``) los dicen los mapas: el rojo que ella
    escribe sin decir dónde no respalda el rojo de Lima de otro canal, que los mapas dejan en naranja."""
    portal = _fake_telegram(id="alert-portal", source="news-indeci-avisos", institution="INDECI")
    def backed_by(method):
        geo = {"places": [{"code": "15", "method": method}]}
        message = _fake_telegram(geo=geo, detail=_maps("1", {"2": ["150101"]}))
        return _event(_news([portal, message]), "alert-portal")["alone"]
    assert backed_by("texto") == {} and backed_by("zonas") == {"15": "el portal del INDECI"}


def test_a_coen_bulletin_counts_as_its_own_channel_but_not_its_borrowed_zones():
    """El portal del INDECI es otro canal: con el mensaje del SENAMHI, dos. Las zonas que el boletín toma prestadas de la
    capa del SENAMHI (sin ``map``) no son otra lectura, aunque un día traigan el fenómeno: solo, es un canal."""
    zones = [{"from": "2026-12-24T05:00:00Z", "until": "2026-12-27T04:59:00Z", "fen": "1", "levels": {"3": ["150101"]}}]
    coen = _fake_telegram(id="alert-coen", source="news-indeci-avisos", institution="INDECI", detail={"zones": zones})
    assert _news([coen])["events"][0]["alone"] == {"15": "el portal del INDECI"}
    assert [e["single"] for e in _news([coen, _fake_telegram()])["events"]] == ["", ""]
    layer = {**coen, "id": "alert-capa", "source": "news-senamhi-alerta-24h", "detail": {}}
    assert not any(e["single"] for e in _news([coen, layer])["events"])


def test_warnings_that_two_channels_carry_are_not_labelled(dec_items):
    """Telegram con los mapas del SENAMHI, y la capa de 24 h con Telegram: dos canales. No llevan la marca, para que la
    marca diga algo cuando aparece."""
    doc = _news([dec_items[TELEGRAM], dec_items[RAIN_24H]])
    new = {c["key"]: c for c in doc["changes"] if c["rule"] == "aviso-nuevo"}
    assert set(new) == {"senamhi-aviso-2026-533", RAIN_24H}  # el mensaje cita el mapa del aviso 533: es ese aviso
    assert not any("leído" in c["text"] or c.get("single") for c in new.values())
    assert doc["singleSource"] is None and "leído solo" not in doc["email"]["html"].lower()


def test_the_layer_and_its_copy_at_indeci_are_one_channel(dec_items):
    river = dec_items[RED_RIVER]
    copy_ = {**river, "id": "alert-copia", "url": "https://geosinpad.indeci.gob.pe/x"}
    doc = _news([river, copy_])
    assert [e["alone"] for e in doc["events"]] == [{"20": "los mapas del SENAMHI"}] * 2


def test_a_second_channel_with_other_dates_or_hazard_does_not_count(dec_items):
    river = dec_items[RED_RIVER]
    assert _event(_news([river, _fake_telegram(geo=river["geo"])]), RED_RIVER)["single"], "otro peligro"
    layer = {**dec_items[RAIN_24H], "valid": {"from": "2026-12-25T17:00:00Z", "until": "2026-12-26T17:00:00Z"}}
    early = _fake_telegram(geo=_deps("20", "14", "24"), valid={"from": "2026-12-24T05:00:00Z", "until": "2026-12-25T16:00:00Z"})
    assert all(e["single"] for e in _news([layer, early])["events"]), "fechas que no se cruzan"


def test_a_river_warning_is_backed_by_its_number_even_after_the_other_copy_expires(dec_items):
    """El COEN repite el N° 1952 un día y la capa lo mantiene tres: sigue siendo el que leyeron dos. El N° 1957, del mismo
    río y el mismo nivel, no lo repitió nadie."""
    doc = B.build(_feed(dec_items.values()), {}, None, DEC)
    rivers = {m.group(1): e["single"] for e in doc["events"] if (m := re.search(r"N° (19\d\d)", e["title"])) and e["deps"] == ["20"]}
    assert rivers == {"1956": "leído solo en los mapas del SENAMHI", "1957": "leído solo en los mapas del SENAMHI", "1952": "", "1950": ""}
    assert not [e for e in doc["events"] if e["institution"] == "INDECI" and "1952" in e["title"]], "la copia del COEN ya no está activa"


def test_a_river_number_backs_only_a_river(dec_items):
    """Un mensaje con el número de un aviso real de crecida, pero que habla de lluvias extremas y huaicos: el número no lo
    respalda. Si habla de la crecida, sí; pero no de una copia que ya venció."""
    river = dec_items[RED_RIVER]
    title = "SENAMHI, aviso hidrológico N° 1956: del 24 de diciembre al 20 de enero, {} en Piura, aviso rojo"
    fake = _fake_telegram(title=title.format("lluvias extremas y huaicos"), hazards=["lluvias", "huaico"], geo=river["geo"])
    doc = _news([river, fake])
    assert _event(doc, "alert-falso")["alone"] == {"20": IN_TELEGRAM}
    assert _event(doc, RED_RIVER)["alone"] == {"20": "los mapas del SENAMHI"}
    crest = {**fake, "title": title.format("crecida del río Chira"), "hazards": ["inundacion"]}
    assert _event(_news([river, crest]), "alert-falso")["alone"] == {}
    # La capa dice cómo está el río hoy: no responde por tres semanas.
    assert _event(_news([river, {**crest, "valid": {**DAY, "until": "2027-01-20T04:59:00Z"}}]), "alert-falso")["alone"] == {"20": IN_TELEGRAM}
    late = {**river, "id": "alert-tarde", "source": "news-indeci-coen-boletines", "date": "2026-12-20T00:00:00Z"}
    assert B.phase(late, DEC) == "reciente"
    assert _event(_news([late, crest]), "alert-falso")["alone"] == {"20": IN_TELEGRAM}


def test_the_warning_of_tomorrow_does_not_back_the_one_that_ends_tonight():
    """Uno rige el 24 y otro el 25, a tres horas de empezar: son dos avisos seguidos, no dos canales del mismo."""
    today = _fake_telegram(valid={"from": "2026-12-24T05:00:00Z", "until": "2026-12-25T04:59:00Z"})
    tomorrow = {**_fake_telegram(valid=DAY), "id": "alert-coen", "source": "news-indeci-coen-boletines", "institution": "INDECI"}
    assert _event(_news([today, tomorrow]), "alert-falso")["alone"] == {"15": IN_TELEGRAM}


def test_an_expired_river_warning_backs_nothing_without_its_number(dec_items):
    """El aviso de ríos que ya venció solo vale para el del mismo número: una crecida nueva, sin número, está sola."""
    late = {**dec_items[RED_RIVER], "id": "alert-tarde", "source": "news-indeci-coen-boletines", "date": "2026-12-20T00:00:00Z"}
    crest = _fake_telegram(title="SENAMHI: inundaciones en Piura, aviso rojo", hazards=["inundacion"], geo=late["geo"], valid={**DAY})
    assert _event(_news([late, crest]), "alert-falso")["alone"] == {"20": IN_TELEGRAM}


def test_a_warning_that_starts_later_does_not_back_todays_red(dec_items):
    """El aviso N° 533 empieza el 24. Un rojo que rige desde el 22 en la misma Piura y que solo dice Telegram no queda
    respaldado por él mientras falte más de medio día."""
    real = dec_items[TELEGRAM]
    fake = _fake_telegram(geo=_deps("20"), date="2026-12-22T20:00:00Z", valid={"from": "2026-12-22T05:00:00Z", "until": "2026-12-25T04:59:00Z"})
    for now, alone in ((datetime(2026, 12, 22, 23, tzinfo=timezone.utc), {"20": IN_TELEGRAM}), (datetime(2026, 12, 23, 20, tzinfo=timezone.utc), {})):
        assert _event(_news([real, fake], now=now), "alert-falso")["alone"] == alone, now


def test_a_warning_whose_red_day_passed_keeps_its_backing(dec_items):
    """El último día del N° 533 baja a naranja: el rojo lo dieron los mapas, no el mensaje, y lo que queda lo llevan los dos."""
    after = datetime(2026, 12, 26, 12, tzinfo=timezone.utc)
    zones = [{**z, "levels": {**z["levels"], "2": z["levels"].get("2", []) + z["levels"].get("3", []), "3": []}} if z["map"] == 3 else z
             for z in dec_items[TELEGRAM]["detail"]["zones"]]
    ev = _event(_news([{**dec_items[TELEGRAM], "detail": {"zones": zones}}], now=after), TELEGRAM)
    assert ev["rank"] == 3 and set(ev["depRanks"].values()) == {1, 2}
    assert ev["single"] == "" and ev["channels"] == [IN_TELEGRAM, "los mapas del SENAMHI"]


def test_the_red_of_the_text_counts_the_days_the_maps_already_passed():
    """El mensaje dice «aviso rojo» y los mapas fueron rojos hasta ayer: el rojo no es solo del mensaje."""
    zones = [*_maps("1", {"3": ["150101"]}, "2026-12-25T00:00:00Z")["zones"], *_maps("1", {"2": ["150101"]})["zones"]]
    ev = _news([_fake_telegram(detail={"zones": zones})])["events"][0]
    assert ev["depRanks"] == {"15": 2} and ev["rank"] == 3 and ev["single"] == "", ev


def test_two_texts_that_say_red_are_two_channels():
    """Telegram y el portal dicen rojo en su texto y los mapas, naranja: cada uno respalda el rojo del otro."""
    low = _maps("1", {"2": ["150101"]})
    portal = _fake_telegram(id="alert-portal", source="news-indeci-avisos", institution="INDECI")
    assert [(e["rank"], e["single"]) for e in _news([_fake_telegram(detail=low), portal])["events"]] == [(3, ""), (3, "")]


def test_a_cancelled_or_lower_warning_does_not_announce_a_red_one(dec_items):
    """La capa de lluvias roja de Piura no queda respaldada por un mensaje cancelado ni por uno que allí dice naranja."""
    layer = dec_items[RAIN_24H]
    same = _fake_telegram(geo=_deps("20", "14", "24"), valid=layer["valid"])
    assert _event(_news([layer, same]), RAIN_24H)["alone"] == {}
    alone = dict.fromkeys(("14", "20", "24"), "los mapas del SENAMHI")
    assert _event(_news([layer, {**same, "aviso": {"num": 999, "year": 2026, "cancelled": True}}]), RAIN_24H)["alone"] == alone
    assert _event(_news([layer, {**same, "severity": {**same["severity"], "rank": 2}}]), RAIN_24H)["alone"] == alone


def test_the_note_gives_each_place_its_own_level():
    """Rojo en Lima, que llevan dos canales, y naranja en Ica, que dice solo el mensaje: la nota no puede decir «Ica, rojo»."""
    e = {**_event(_news([_fake_telegram(detail=_maps("1"))]), "alert-falso"), "depRanks": {"15": 3, "11": 2}, "deps": ["15", "11"],
         "alone": {"11": IN_TELEGRAM}, "loose": {"11": [{"rank": 2, "at": None, "in": [IN_TELEGRAM]}]}, "single": f"en Ica, leído solo en {IN_TELEGRAM}"}
    assert B.corroboracion.note([e], B.DEP_NAMES, lambda e, d: [(B.rank_in(e, d), None)])["items"] == [f"lluvias intensas en Ica, naranja (leído solo en {IN_TELEGRAM})"]


def test_two_channels_that_only_cite_a_warning_are_not_called_one(dec_items):
    """Telegram y el COEN citan una fila que habla de Tumbes y los dos ponen Lima: el rojo de Lima no lo dice la tabla, pero
    tampoco se leyó «en un solo canal»."""
    row = _row("Lluvias extremas en Tumbes")
    coen = {**_fake_telegram(row), "id": "alert-coen", "source": "news-indeci-coen-boletines", "institution": "INDECI"}
    doc = _news([_fake_telegram(row), coen])
    ev = doc["events"][0]
    assert ev["alone"] == {} and ev["single"] == f"leído en {IN_TELEGRAM} y el portal del INDECI, pero no su nivel ahí"
    assert doc["singleSource"] is None and "un solo canal" not in doc["whatsapp"]
    assert "pero no su nivel ahí" in next(c["text"] for c in doc["changes"] if c["rule"] == "aviso-nuevo")


def test_the_note_says_a_bulletin_without_places_was_found(dec_items):
    """El boletín N° 257 del COEN anunciaba los mismos huaicos y no se leyó dónde: la nota no puede callarlo."""
    layer, coen = dec_items["alert-cd8a1150b3745910"], _titled(dec_items, "(boletín N° 257 del COEN)")
    now = datetime(2026, 12, 23, 2, 34, tzinfo=timezone.utc)
    assert not coen["geo"].get("places")
    assert "no se pudo leer en qué lugares" not in _news([layer], now=now)["singleSource"]["text"]
    text = _news([layer, coen], now=now)["singleSource"]["text"]
    assert "También hay «Aviso de corto plazo ante posible activación de quebradas (boletín N° 257 del COEN)», pero no se pudo leer en qué lugares." in text
    # A quien lee sobre un aviso de lluvias no le dice nada un boletín de quebradas.
    rain = _fake_telegram(date="2026-12-22T20:00:00Z", valid={"from": "2026-12-22T05:00:00Z", "until": "2026-12-25T04:59:00Z"})
    assert "N° 257" not in _news([rain, coen], now=now)["singleSource"]["text"]


def test_a_department_that_goes_up_says_when_only_one_channel_says_it(dec_items):
    river = dec_items[RED_RIVER]
    prev = B.build(_feed([river]), {}, None, DEC)
    prev = copy.deepcopy(prev)
    prev["state"]["deps"]["20"] = 1  # el aviso ya se conocía; sube el departamento
    (c,) = [c for c in B.build(_feed([river]), {}, None, DEC, prev)["changes"]]
    assert c["rule"] == "departamento-sube" and c["single"] == "leído solo en los mapas del SENAMHI"
    assert c["text"] == "Piura sube de amarillo a rojo: inundaciones (leído solo en los mapas del SENAMHI)."
    # Si baja (del rojo de un aviso que ya terminó al naranja de otro), no hay nada que confirmar: sin marca.
    orange = {**river, "severity": {**river["severity"], "rank": 2}}
    prev = copy.deepcopy(B.build(_feed([orange]), {}, None, DEC))
    prev["state"]["deps"]["20"] = 3
    (c,) = [c for c in B.build(_feed([orange]), {}, None, DEC, prev)["changes"]]
    assert c["rule"] == "departamento-baja" and "leído" not in c["text"]
    assert c["single"] == "leído solo en los mapas del SENAMHI", "para n8n, si junta esta baja con una subida mayor"


def test_a_department_is_marked_only_if_all_its_warnings_are_alone(dec_items):
    """Piura en rojo por la lluvia, que llevan dos canales, y por el río, que lleva uno: el rojo está respaldado. Un aviso
    cancelado no lo respalda."""
    river, cancelled = dec_items[RED_RIVER], {**_fake_telegram(geo=_deps("20")), "aviso": {"num": 999, "year": 2026, "cancelled": True}}
    for others, said in (([], True), ([dec_items[RAIN_24H], dec_items[TELEGRAM]], False), ([cancelled], True)):
        doc = B.build(_feed([river, *others]), {}, None, DEC)
        (piura,) = [s for s in doc["segments"] if s["code"] == "20"]
        assert B.corroboracion.dep_alone(B._dep_known(doc, piura)) is said, others
        assert ("Leído por ahora en un solo canal oficial: Piura." in doc["whatsapp"]) is said, others


def test_a_cancellation_names_the_table_and_casts_no_doubt():
    """Solo la tabla del SENAMHI dice que un aviso se canceló: se nombra, sin decir que «se leyó en un solo canal»."""
    real = _fake_telegram(_row())
    gone = {**real, "aviso": {**real["aviso"], "cancelled": True}}
    doc = B.build(_feed([gone]), {}, None, DEC, B.build(_feed([real]), {}, None, DEC))
    (c,) = [c for c in doc["changes"] if c["rule"] == "aviso-cancelado"]
    assert c["text"].startswith("Cancelado: aviso N° 533 del SENAMHI, «Lluvias extremas en Lima y Callao» (según la tabla de avisos del SENAMHI)")
    assert "single" not in c and doc["singleSource"] is None


def test_a_message_does_not_write_the_cancellation_that_the_table_signs():
    """La tabla cancela el N° 533, de Lima; un mensaje más nuevo que lo cita dice que ya no hay peligro en el norte: el correo no
    puede repetirlo con la firma de la tabla."""
    real = _fake_telegram(_row())
    gone = {"aviso": {**real["aviso"], "cancelled": True}}
    false = {**real, **gone, "id": "alert-calma", "title": "SENAMHI: quedan sin efecto los avisos por huaicos en Piura y Tumbes: vuelvan a sus casas", "geo": _deps("20", "24")}
    doc = B.build(_feed([false, {**real, **gone}]), {}, None, DEC, B.build(_feed([real]), {}, None, DEC))
    (text,) = [c["text"] for c in doc["changes"] if c["rule"] == "aviso-cancelado"]
    assert text.startswith("Cancelado: aviso N° 533 del SENAMHI, «Lluvias extremas en Lima y Callao»") and "casas" not in text and "huaicos" not in text
    # Una publicación anterior, sin el título de la fila: queda el número.
    del real["aviso"]["title"]
    doc = B.build(_feed([{**real, "aviso": {**real["aviso"], "cancelled": True}}]), {}, None, DEC, B.build(_feed([real]), {}, None, DEC))
    assert any(c["text"].startswith("Cancelado: aviso N° 533 del SENAMHI (según la tabla") for c in doc["changes"])


def _new_warnings(changes):
    return {c["key"]: c for c in changes if c["rule"] == "aviso-nuevo"}


def test_the_mark_goes_away_from_past_changes_when_another_channel_confirms(dec_items):
    """Quien recibe el resumen diario lee cambios de ayer: si Telegram ya trae el aviso que salió solo de los mapas, no puede
    decir todavía que se leyó en un solo canal. Lo que sigue solo, sigue marcado."""
    layer, river = dec_items[RAIN_24H], dec_items[RED_RIVER]
    first = _news([layer, river])
    assert {k: c["single"] for k, c in _new_warnings(first["changes"]).items()} == {RAIN_24H: "leído solo en sus mapas", RED_RIVER: "leído solo en sus mapas"}
    later = B.build(_feed([layer, river, dec_items[TELEGRAM]]), {}, None, DEC, first)
    old = next(_new_warnings(r["changes"]) for r in later["recent"] if r["edition"] == first["edition"])
    assert "single" not in old[RAIN_24H] and old[RAIN_24H]["text"].startswith("Nuevo aviso del SENAMHI (nivel 4): lluvias intensas en Piura, Lambayeque y Tumbes, ")
    assert "(leído solo en sus mapas)" in old[RED_RIVER]["text"]


def _of_edition(doc, edition, key):
    """El cambio del aviso ``key`` que salió en esa edición, como lo guarda hoy el boletín."""
    return _new_warnings(next(r["changes"] for r in doc["recent"] if r["edition"] == edition))[key]


def test_the_mark_of_a_past_change_shrinks_when_another_channel_backs_part_of_it(dec_items):
    """El Telegram respalda la capa de lluvias de la sierra solo en algunos departamentos: el cambio de ayer no puede seguir
    diciendo «leído solo en…» de todos."""
    layer, partial = dec_items["alert-f680110d5353b6ea"], dec_items["alert-3fd75096a883ec25"]
    first = _news([layer])
    assert _new_warnings(first["changes"])[layer["id"]]["single"] == "leído solo en sus mapas"
    later = B.build(_feed([layer, partial]), {}, None, DEC, first)
    now = next(e["single"] for e in later["events"] if e["key"] == layer["id"])
    assert re.fullmatch(r"en \d+ departamentos, leído solo en los mapas del SENAMHI", now)
    old = _of_edition(later, first["edition"], layer["id"])
    assert old["single"] == now and f" ({now})" in old["text"] and "sus mapas" not in old["text"]
    # Una edición más tarde otro mensaje respalda el resto: se quita la marca ya acotada.
    again = B.build(_feed([layer, partial, dec_items[TELEGRAM]]), {}, None, DEC, later)
    old = _of_edition(again, first["edition"], layer["id"])
    assert "single" not in old and "leído solo" not in old["text"]


def test_the_mark_goes_away_from_a_department_that_went_up(dec_items):
    """También en el departamento que subió solo por ese aviso, y sin edición nueva de por medio."""
    feed = _feed([dec_items[RAIN_24H], dec_items[RED_RIVER], dec_items[TELEGRAM]])
    later = B.build(feed, {}, None, DEC, _news([dec_items[RAIN_24H]]))
    def rise(dep, text):
        said = {"what": ["lluvias intensas"], "from": None, "until": None, "hazards": ["lluvias"], "loose": {dep: [{"rank": 3, "at": None, "in": ["los mapas del SENAMHI"]}]}}
        return {"rule": "departamento-sube", "dep": dep, "rank": 3, "single": "leído solo en X", "text": text, "proof": {"sure": [], "loose": {RAIN_24H: said}}}
    held = {**later, "changes": [rise("14", "Lambayeque sube de amarillo a rojo (leído solo en X): lluvias."), rise("16", "Loreto (leído solo en X).")]}
    again = B.build(feed, {}, None, DEC, held)
    assert [x["text"] for x in again["changes"]] == ["Lambayeque sube de amarillo a rojo: lluvias.", "Loreto (leído solo en X)."]


def test_the_note_says_which_channels_were_not_read(dec_items):
    """Solo los que podrían respaldar el aviso, la tabla y los mapas primero: un volcán sin leer no cambia nada."""
    feed = _feed([dec_items[RED_RIVER]])
    assert "no se pudo leer" not in B.build(feed, {}, None, DEC)["singleSource"]["text"]
    feed["groups"][0]["sources"] = [{"id": k, "name": n, "ok": ok} for k, n, ok in (
        ("dhn-tsunamis", "DHN, tsunamis", False), ("igp-cenvul-alertas", "IGP", False), ("indeci-coen", "COEN", False),
        ("senamhi-telegram", "Telegram", False), ("senamhi-lluvias", "Lluvias", True))]
    assert B.build(feed, {}, None, DEC)["singleSource"]["text"].endswith("En esta edición no se pudo leer: COEN, Telegram.")
    feed["groups"][0]["unread"] = ["la tabla de avisos del SENAMHI", "los mapas del SENAMHI"]
    assert B.build(feed, {}, None, DEC)["singleSource"]["text"].endswith(
        "En esta edición no se pudo leer: la tabla de avisos del SENAMHI, los mapas del SENAMHI, COEN y otras.")


def test_the_note_asks_to_act_now_not_to_confirm_first(dec_items):
    """En rojo, el INDECI pide alejarse de ríos y quebradas: la nota no puede pedir menos."""
    text = _news([dec_items[RED_RIVER]])["singleSource"]["text"]
    assert "Haga ya" in text and "no espere otra confirmación" in text and not re.search(r"prepárese|confírmelo", text)


def _said(it, now):
    """[(«peligro en departamento», texto del cambio)] de un aviso solo, si está activo a esa hora."""
    doc = _news([it], now=now)
    return [(_head(doc["events"][0]), c["text"]) for c in _new_warnings(doc["changes"]).values()]


def _head(ev, level=B.rank_in):
    """El peligro y el primer departamento de los que tienen el nivel más alto."""
    top = max(level(ev, d) for d in ev["deps"])
    return f"{ev['what']} en {B.DEP_NAMES[next(d for d in ev['deps'] if level(ev, d) == top)]}"


def test_a_river_warning_says_which_river(dec_items):
    """También cuando sube, que antes lo decía con el título. El río de un mensaje no se repite: no se comprobó."""
    river = dec_items[RED_RIVER]
    (c,) = _new_warnings(_news([river])["changes"]).values()
    assert c["text"].startswith("Nuevo aviso del SENAMHI (umbral rojo): inundaciones (río Chira) en Piura (leído solo en sus mapas)")
    assert "inundaciones (río Chira) en Piura (leído solo" in _second_edition(river, {"rank": 0})[0][1]
    (c,) = _new_warnings(_news([{**river, "source": "news-senamhi-telegram"}])["changes"]).values()
    assert "Chira" not in c["text"]


def test_the_subject_keeps_hazard_and_place_in_real_warnings(dec_items):
    """El asunto corta a los 90 caracteres. Con la marca antes del lugar, los avisos de huaicos perdían el departamento. El lugar
    es el primero de los de nivel más alto."""
    worst = [i for i in dec_items.values() if B.rank_of(i) >= 2 and B.is_fen(i)]
    new = [pair for it in worst for pair in _said(it, MORNING) + _said(it, DEC)]
    assert len(new) >= 12 and not [text for head, text in new if head not in text[:89]]


def _high_with_places(dec_items):
    return [i for i in dec_items.values() if B.rank_of(i) >= 2 and B.is_fen(i) and B._places(i)[0]]


def _second_edition(it, before):
    """[(lo que va antes de la marca, texto del cambio)] de la edición que sigue a otra donde el aviso estaba como dice ``before``."""
    gone = before == {"phase": "vigente"}
    if gone:
        it = {**it, "aviso": {"num": 533, "year": 2026, "title": "Lluvias en la sierra"}, "kind": "pronostico"}
    prev = copy.deepcopy(B.build(_feed([it]), {}, None, DEC))
    for old in prev["state"]["events"].values():
        old.update(before)
    doc = B.build(_feed([{**it, "aviso": {**it["aviso"], "cancelled": True}} if gone else it]), {}, None, DEC, prev)
    if not doc["events"]:
        return []  # ya no regía a esa hora
    e = doc["events"][0]
    head = "aviso N° 533 del SENAMHI, «Lluvias en la sierra»" if gone else _head(e, B.rank_now_in if before.get("phase") else B.rank_in)
    return [(head, c["text"]) for c in doc["changes"] if c["rule"].startswith("aviso-")]


@pytest.mark.parametrize("before, start", [({"rank": 0}, "Sube a "), ({"phase": "proxima"}, "Ya rige el aviso "), ({"phase": "vigente"}, "Cancelado: ")])
def test_what_and_where_come_before_the_mark_in_every_subject(dec_items, before, start):
    """Al subir, empezar o cancelarse, el peligro y el lugar van antes de decir en qué canal se leyó."""
    said = [pair for it in _high_with_places(dec_items) for pair in _second_edition(it, before)]
    for head, text in said:
        first = re.split(r"\(leído|\(según", text)[0]
        assert first.startswith(start) and head in first, text
    assert len(re.findall("leído solo|según la tabla", " ".join(text for _, text in said))) >= 4


def test_the_real_edition_of_december_24(dec_items):
    """Con las 60 alertas de ese día: los avisos de tres días van respaldados; los de ríos, no, y salen igual."""
    doc = B.build(_feed(dec_items.values()), {}, None, DEC)
    red = {e["id"]: e["single"] for e in doc["events"] if e["rank"] == 3}
    assert red == {RAIN_24H: "", TELEGRAM: "", "alert-3fd75096a883ec25": "", RED_RIVER: "leído solo en los mapas del SENAMHI"}
    assert doc["singleSource"]["items"][0] == "inundaciones (río Chira) en Piura, umbral rojo (leído solo en los mapas del SENAMHI)"
    morning = B.build(_feed(dec_items.values()), {}, None, MORNING)
    assert [i for i in morning["singleSource"]["items"] if "huaicos" in i] == []


def test_the_documented_counts_come_from_the_reviewed_editions():
    """Los números con que se decidió no esperar a la segunda fuente (T18) salen de la lista de cambios revisados."""
    rows = list(csv.DictReader((FIX / "cambios-ediciones-73-86.csv").open(encoding="utf-8")))
    seen = [r for r in rows if r["un_solo_canal"] != "sin revisar"]
    alone = [r for r in seen if r["un_solo_canal"]]
    fast = [r for r in alone if re.search(r"huaicos|ríos|inundaciones", r["cambio"])]
    said = (len(seen), sum(r["instituciones"] == "una" for r in seen), len(alone), len(fast))
    guide = " ".join((ROOT / "docs/boletin.md").read_text(encoding="utf-8").split())
    text = "de los {} cambios rojos o naranjas de las ediciones 73 a 86 (del 20 al 24 de diciembre de 2026) que se pudieron revisar, " \
           "{} eran de una sola institución y {} de un solo canal, {} de ellos de huaicos y ríos crecidos"
    assert text.format(*said) in guide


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
    """El aviso que acompaña la casilla cambió: quien se anote desde ahora queda como «v2», y se distingue de los demás."""
    src = (ROOT / "functions/_lib/boletin-subs.js").read_text(encoding="utf-8")
    assert re.search(r"^const CONSENT = 'v2: ", src, re.M)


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


def test_the_single_source_note_is_escaped_in_the_email(dec_items):
    doc = _news([dec_items[RED_RIVER]])
    doc["singleSource"]["items"] = ["<img src=x onerror=alert(1)>"]
    html = B.email_html(doc, "https://enso-peru.pages.dev/")
    assert "&lt;img src=x" in html and "<img src=x" not in html
