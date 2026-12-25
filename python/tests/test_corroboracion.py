"""«Leído solo en…» (enso/corroboracion.py): la marca es lo normal y se quita solo con la prueba de dos canales.

Los casos sueltos no bastaron: tres versiones de la regla callaban ante uno que nadie había escrito. Por eso el primer
bloque no prueba casos sino propiedades, sobre miles de combinaciones de lo que un mensaje puede decir, enlazar y tener al
lado. Quién más dice de verdad cada cosa está escrito aquí a mano (``SAYS``), no se le pregunta al código."""

from __future__ import annotations

import copy
import itertools
import random
from datetime import datetime, timedelta, timezone

import pytest
from test_boletin import (DAY, DEC, IN_TELEGRAM, RAIN_24H, RED_RIVER, TELEGRAM, _deps, _event, _fake_telegram, _feed, _maps,  # noqa: F401
                          _new_warnings, _news, _row, _titled, dec_items)

from enso import boletin as B
from enso import corroboracion as C
from enso.senamhi_idesep import PAGE

IN_PORTAL, IN_MAPS, IN_TABLE = "el portal del INDECI", "los mapas del SENAMHI", "la tabla de avisos del SENAMHI"
FULL = {"from": "2026-12-24T05:00:00Z", "until": "2026-12-27T04:59:00Z"}
FROM_MAPS = {"rank": 3, "label": "Nivel 4", "basis": "nivel del mapa del aviso", "basisUrl": PAGE}


def _coen(**kw):
    return {**_fake_telegram(valid=FULL), "id": "alert-coen", "source": "news-indeci-coen-boletines", "institution": "INDECI", **kw}


def _zone(fen, levels, until=FULL["until"], **kw):
    return {"from": FULL["from"], "until": until, "map": 1, "fen": fen, "levels": levels, **kw}


# --- Propiedades ----------------------------------------------------------------------------------------------------

#: Lo que dice el mensaje: sus peligros, y los que alguien más tendría que decir para respaldarlo.
HAZARDS = {"lluvias": (["lluvias"], {"lluvia"}), "lluvias y viento": (["lluvias", "viento"], {"lluvia"}), "sin asunto": (["emergencia"], {"lluvia"}),
           "lluvias y huaicos": (["lluvias", "huaico"], {"lluvia", "huaico"}), "huaicos": (["huaico"], {"huaico"}),
           "lluvias y tsunami": (["lluvias", "sismo"], {"lluvia", "tsunami"}), "crecida": (["inundacion"], {"crecida"})}
PLACES = {"no se leyó": {"places": []}, "Lima": _deps("15"), "Lima y Piura": _deps("15", "20")}
DATES = {"las del aviso": FULL, "tres semanas": {**FULL, "until": "2027-01-20T04:59:00Z"}, "sin fin": {"from": FULL["from"]},
         "mañana": {"from": "2026-12-25T10:00:00Z", "until": "2026-12-26T04:59:00Z"}, "sin fechas": {}}
#: Lo que enlaza (una fila de la tabla y sus mapas) o tiene al lado, con lo que cada cosa dice de verdad.
ROWS = {"ninguna": (None, set()), "lluvias en Lima": (_row(), {"lluvia"}), "lluvias en Tumbes": (_row("Lluvias extremas en Tumbes"), {"lluvia"}),
        "temperatura": (_row("Incremento de temperatura en Lima y Callao"), set()),
        "lluvias que terminan hoy": (_row(start="2026-12-20", end="2026-12-24"), set())}
MAPS = {"ninguno": (None, set()), "lluvias": ([_zone("1", {"3": ["150101"]})], {"lluvia"}), "temperatura": ([_zone("5", {"3": ["150101"]})], set()),
        "lluvias, naranja": ([_zone("1", {"2": ["150101"]})], {"lluvia"}), "fenómeno nuevo": ([_zone("77", {"3": ["150101"]})], set()),
        "lluvias, hoy amarillo": ([_zone("1", {"3": ["150101"]}, "2026-12-25T00:00:00Z"), _zone("1", {"1": ["150101"]}, map=2)], {"lluvia"}),
        "temperatura, hoy amarillo": ([_zone("5", {"3": ["150101"]}, "2026-12-25T00:00:00Z"), _zone("5", {"1": ["150101"]}, map=2)], set())}
BESIDE = {"nada": ([], set()), "COEN rojo": ([_coen()], {"lluvia"}), "COEN sin nivel": ([_coen(severity=None)], {"lluvia"}),
          "COEN sin lugar": ([_coen(severity=None, geo={"places": []})], {"lluvia"}),
          "COEN de huaicos": ([_coen(severity=None, hazards=["huaico"], title="Aviso de activación de quebradas en Lima")], {"huaico"}),
          "COEN cancelado": ([_coen(aviso={"cancelled": True})], set()),
          "otro mensaje igual": ([{**_fake_telegram(valid=FULL), "id": "alert-telegram-2"}], set()), "COEN que cita lo mismo": ("cita", {"lluvia"})}
LEVEL_FROM = ("su texto", "lo que enlaza")
ALL = list(itertools.product(HAZARDS, PLACES, DATES, ROWS, MAPS, BESIDE, LEVEL_FROM))


def _message(hazard, place, dates, row, maps, beside, level):
    """El mensaje de Telegram de la combinación y las entradas que tiene al lado."""
    msg = _fake_telegram(ROWS[row][0], hazards=HAZARDS[hazard][0], geo=PLACES[place], valid=DATES[dates])
    if MAPS[maps][0]:
        msg["detail"] = {"zones": MAPS[maps][0]}
    if level == "su texto":
        msg["severity"] = {"rank": 3, "label": "Rojo", "basis": "texto"}
    elif not msg["severity"].get("basisUrl"):
        msg["severity"] = FROM_MAPS
    others = BESIDE[beside][0]
    return msg, [_coen(**{k: msg[k] for k in ("aviso",) if k in msg})] if others == "cita" else others


def _wrong(case, ev):
    """Qué propiedad incumple la marca del aviso, o «»."""
    if ev["single"]:
        return "" if ev["channels"] else "marca sin canal"
    if len(ev["channels"]) < 2 or not ev["deps"]:
        return "sin marca, sin dos canales o sin lugar"
    if any(C.dep_phrase([ev], d, B.rank_in(ev, d), B.rank_in) for d in ev["deps"]):
        return "sin marca, y un departamento la lleva"
    return "" if _said_elsewhere(*case) else "sin marca, y nadie más dice sus peligros o sus fechas"


def _said_elsewhere(hazard, _place, dates, row, maps, beside, _level):
    """¿Alguien más dice, él solo, todos los peligros del mensaje? Tres semanas, o sin fin, no lo dice nadie."""
    return dates not in ("tres semanas", "sin fin") and any(HAZARDS[hazard][1] <= x for x in (ROWS[row][1], MAPS[maps][1], BESIDE[beside][1]))


def _marked_events(feed, now=DEC):
    """Los avisos que pueden llevar la marca: naranjas y rojos sin cancelar."""
    return [e for e in B.events(feed, now)[0] if e["phase"] != "cancelado" and e["rank"] >= 2]


def test_an_unmarked_warning_always_has_two_channels_that_say_the_same():
    """8 000 de las 58 800 combinaciones, siempre las mismas (las 58 800 tardan 17 segundos y dan lo mismo)."""
    seen = {"con marca": 0, "sin marca": 0}
    for case in random.Random(20261225).sample(ALL, 8000):
        msg, others = _message(*case)
        for ev in (e for e in _marked_events(_feed([msg, *others])) if e["id"] == "alert-falso"):
            assert not _wrong(case, ev), (case, _wrong(case, ev), ev["single"], ev["channels"])
            seen["con marca" if ev["single"] else "sin marca"] += 1
    assert min(seen.values()) > 300, seen


@pytest.mark.parametrize("row, maps, beside", [("lluvias en Lima", "ninguno", "nada"), ("ninguna", "lluvias", "nada"), ("lluvias en Lima", "lluvias", "nada"),
                                               ("ninguna", "ninguno", "COEN rojo"), ("lluvias en Lima", "lluvias", "COEN que cita lo mismo")])
@pytest.mark.parametrize("hazard", ["lluvias", "lluvias y viento", "sin asunto"])
def test_a_true_warning_that_a_second_channel_carries_has_no_mark(hazard, row, maps, beside):
    """La otra mitad: una regla que marcara todo cumpliría las propiedades y no diría nada."""
    for level in LEVEL_FROM[: 2 if (row, maps) != ("ninguna", "ninguno") else 1]:
        msg, others = _message(hazard, "Lima", "las del aviso", row, maps, beside, level)
        assert [e["single"] for e in B.events(_feed([msg, *others]), DEC)[0]] == [""] * (1 + len(others) - (beside == "COEN que cita lo mismo"))


# --- Los casos que encontró la revisión -------------------------------------------------------------------------------

WHOLE_COUNTRY = {"geo": {"places": []}, "title": "Aviso del SENAMHI: del 25 al 27 de diciembre, se esperan lluvias extremas y huaicos en todo el país, aviso rojo.",
                 "hazards": ["lluvias", "huaico"]}


@pytest.mark.parametrize("row", [_row("Incremento de temperatura en la selva"), _row("Incremento de viento en la costa"), None])
def test_a_red_with_no_place_and_a_borrowed_level_is_marked(row):
    """El nivel sale de una fila que habla de otra cosa y el texto no nombra lugares: nadie más lo dice, y el correo lo dice."""
    doc = _news([_fake_telegram(row, **WHOLE_COUNTRY)])
    ev = doc["events"][0]
    assert ev["deps"] == [] and ev["single"] == f"leído solo en {IN_TELEGRAM}"
    (c,) = _new_warnings(doc["changes"]).values()
    assert c["tier"] == "inmediata" and "(leído solo en su Telegram)" in c["text"] and doc["singleSource"]["items"]


def test_a_red_whose_linked_maps_are_yellow_today_is_marked():
    """Enlaza un aviso de viento que ya bajó: ningún departamento es naranja o rojo hoy, y el rojo del mensaje sigue solo."""
    msg, _ = _message("lluvias", "Lima", "las del aviso", "ninguna", "temperatura, hoy amarillo", "nada", "lo que enlaza")
    ev = _news([msg])["events"][0]
    assert ev["rank"] == 3 and set(ev["depRanks"].values()) == {1} and ev["single"] == f"leído solo en {IN_TELEGRAM}"


def test_a_true_warning_with_no_place_says_what_is_missing():
    """Dos canales dicen el mismo peligro, fechas y nivel, y ninguno dice de qué lugar habla el mensaje."""
    ev = _news([_fake_telegram(_row(), geo={"places": []})])["events"][0]
    assert ev["single"] == f"leído en {IN_TELEGRAM} y {IN_TABLE}, pero no en qué lugares" and not C.only_one(ev["single"])


@pytest.mark.parametrize("more", ["sismo", "volcan", "incendio"])
def test_a_hazard_the_bulletin_does_not_follow_also_needs_backing(more):
    """«Lluvias extremas y un tsunami en Lima» que enlaza la lluvia de verdad: del tsunami no habla nadie más."""
    true = _news([_fake_telegram(_row(), detail=_maps("1"))])["events"][0]
    false = _news([_fake_telegram(_row(), detail=_maps("1"), hazards=["lluvias", more])])["events"][0]
    assert (true["single"], false["single"]) == ("", f"leído solo en {IN_TELEGRAM}")


def test_the_bulletin_without_a_subject_is_backed_by_the_maps_and_the_table(dec_items):  # noqa: F811
    """El COEN publicó «Aviso meteorológico N° 533», sin decir de qué: son las lluvias de los mapas y de la tabla."""
    coen = dec_items["alert-e4adb01082092111"]
    assert coen["hazards"] == ["emergencia"] and B.hazard_words(coen["hazards"], coen["title"]) == ["lluvias en curso"]
    # La copia es de antes de que se leyeran sus mapas: son los mismos que ya tenía el mensaje de Telegram del N° 533.
    read = {**coen, "phaseAtPublication": "vigente", "valid": FULL, **{k: dec_items[TELEGRAM][k] for k in ("severity", "detail")}}
    ev = _event(_news([read]), coen["id"])
    assert ev["rank"] == 3 and len(ev["deps"]) > 5 and ev["single"] == "" and ev["channels"] == [IN_PORTAL, IN_MAPS]


def test_a_river_warning_whose_place_was_not_read_is_marked(dec_items):  # noqa: F811
    doc = _news([{**dec_items[RED_RIVER], "geo": {"places": []}, "detail": {}}])
    assert doc["events"][0]["deps"] == [] and doc["events"][0]["single"] == f"leído solo en {IN_MAPS}" and doc["singleSource"]


def test_a_place_nobody_rates_is_said_beside_the_one_a_single_channel_carries():
    """Telegram pone Lima e Ica, el COEN pone Lima, y los dos citan una fila de Tumbes: no se puede callar lo de Lima."""
    row = _row("Lluvias extremas en Tumbes")
    coen = {**_fake_telegram(row), "id": "alert-coen", "source": "news-indeci-coen-boletines", "institution": "INDECI"}
    ev = _news([_fake_telegram(row, geo=_deps("15", "11")), coen])["events"][0]
    assert ev["single"] == f"en Ica, leído solo en {IN_TELEGRAM}; en Lima, leído en {IN_TELEGRAM} y {IN_PORTAL}, pero no su nivel ahí"


def test_when_the_outlines_fail_the_phrase_does_not_say_the_maps_lack_the_level():
    """El nivel salió de los mapas y no se pudo leer dónde: la frase dice qué falta, no que los mapas digan otra cosa."""
    aviso = {"num": 533, "year": 2026}
    items = [_fake_telegram(severity=FROM_MAPS, valid=FULL, aviso=aviso), _coen(severity=FROM_MAPS, aviso=aviso)]
    assert _news(items)["events"][0]["single"] == f"leído en {IN_TELEGRAM} y {IN_PORTAL}, pero no su nivel ahí"


def test_the_note_gives_red_and_orange_places_apart():
    """Rojo en Lima y naranja en Ica, los dos solo en Telegram: «en Lima e Ica, rojo» sería un nivel que nadie dio."""
    zones = [_zone("1", {"3": ["150101"], "2": ["110101"]})]
    doc = _news([_fake_telegram(severity=FROM_MAPS, hazards=["lluvias", "huaico"], detail={"zones": zones})])
    (item,) = doc["singleSource"]["items"]
    assert "en Lima, nivel 4, y en Ica, naranja (leído solo en" in item


@pytest.mark.parametrize("beside", [[], [_coen(severity=None, geo={"places": []}, aviso={"cancelled": True})]], ids=["solo", "con-un-cancelado"])
def test_the_note_does_not_quote_the_warning_it_doubts_nor_a_cancelled_one(beside):
    text = _news([_fake_telegram(geo={"places": []}), *beside])["singleSource"]["text"]
    assert "También hay" not in text
    text = _news([_fake_telegram(), _coen(severity=None, geo={"places": []})])["singleSource"]["text"]
    assert "También hay «" in text


# --- El cambio de ayer, con la marca de hoy --------------------------------------------------------------------------

def _yesterday(first, items, now=DEC):
    """El primer cambio de la edición ``first`` como lo guarda la siguiente, con ``items`` en la publicación."""
    later = B.build(_feed(items), {}, None, now, first)
    return next(r["changes"] for r in later["recent"] if r["edition"] == first["edition"])


def test_a_past_warning_keeps_its_mark_when_nobody_backed_it():
    """Bajó a amarillo, llegó a su último día o se canceló: la marca de ayer no se quita, porque nadie lo confirmó."""
    fake = _fake_telegram(detail=_maps("1"), severity=FROM_MAPS, hazards=["lluvias", "huaico"])
    first = _news([fake])
    (was,) = _new_warnings(first["changes"]).values()
    assert "(leído solo en su Telegram)" in was["text"]
    yellow = {**fake, "severity": {**FROM_MAPS, "rank": 1}, "detail": _maps("1", {"1": ["150101"]})}
    for after in (yellow, {**fake, "detail": _maps("1", {"1": ["150101"]})}, {**fake, "aviso": {"cancelled": True}}):
        (now,) = _new_warnings(_yesterday(first, [after])).values()
        assert now["text"] == was["text"] and now["single"] == was["single"], after["severity"]


def test_a_past_rise_of_a_department_takes_the_phrase_of_today():
    """Subió solo por Telegram; hoy el COEN también lo cita, y ninguno dice el nivel ahí: ya no es «leído solo en»."""
    row = _row("Lluvias extremas en Tumbes")
    before = copy.deepcopy(_news([_fake_telegram(row)]))
    before["state"]["deps"]["15"] = 1
    first = B.build(_feed([_fake_telegram(row)]), {}, None, DEC, before)
    rise = next(c for c in first["changes"] if c["rule"] == "departamento-sube")
    assert f"(leído solo en {IN_TELEGRAM})" in rise["text"]
    coen = {**_fake_telegram(row), "id": "alert-coen", "source": "news-indeci-coen-boletines", "institution": "INDECI"}
    now = next(c for c in _yesterday(first, [_fake_telegram(row), coen]) if c["rule"] == "departamento-sube")
    assert "leído solo" not in now["text"] and "pero no su nivel ahí" in now["text"]


def test_the_real_warnings_of_five_days_keep_their_marks(dec_items):  # noqa: F811
    """Los avisos reales, cada tres horas del 22 al 26 de diciembre: 461 lecturas de naranjas y rojos, 137 con la marca. La
    versión anterior de la regla da las mismas, una por una (docs/TRADEOFFS.md, T46): cambió lo que un mensaje agrega, no lo real."""
    hours = [datetime(2026, 12, 22, tzinfo=timezone.utc) + timedelta(hours=h) for h in range(0, 24 * 5, 3)]
    real = [e for now in hours for e in _marked_events(_feed(dec_items.values()), now)]
    assert all(e["single"] or len(e["channels"]) >= 2 for e in real)
    assert (len(real), sum(1 for e in real if e["single"])) == (461, 137)
