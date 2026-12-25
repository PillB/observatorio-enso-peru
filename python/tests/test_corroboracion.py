"""«Leído solo en…» (enso/corroboracion.py): la marca es lo normal y se quita solo con la prueba de dos canales.

Los casos sueltos no bastaron: tres versiones de la regla callaban ante uno que nadie había escrito. Por eso el primer
bloque no prueba casos sino propiedades, sobre miles de combinaciones de lo que un mensaje puede decir, enlazar y tener al
lado. Quién más dice de verdad cada cosa está escrito aquí a mano (``SAYS``), no se le pregunta al código."""

from __future__ import annotations

import copy
import itertools
import json
import random
from datetime import datetime, timedelta, timezone

import pytest
from test_boletin import (DAY, DEC, FIX, IN_TELEGRAM, RAIN_24H, RED_RIVER, TELEGRAM, _deps, _event, _fake_telegram, _feed, _maps,  # noqa: F401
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
#
# Lo que dice de verdad cada cosa que el mensaje enlaza o tiene al lado, escrito a mano: (canal, peligros, {departamento:
# (nivel de lo que ya pasó, de ahora, de mañana)}). Un nivel 0 anuncia el aviso sin decir su nivel, o no llega ese día. Lo que
# no dice nada de lluvias, huaicos ni crecidas, o ya terminó, no está en ninguna lista: no puede respaldar a nadie.

LIMA, PIURA, TUMBES = "15", "20", "24"
ENDED, TODAY = "2026-12-25T00:00:00Z", "2026-12-25T04:59:00Z"
TOMORROW = {"from": "2026-12-25T05:00:00Z"}
RED, YELLOW, NO_LEVEL = {LIMA: (3, 3, 3)}, {LIMA: (1, 1, 1)}, {LIMA: (0, 0, 0)}

#: Lo que dice el mensaje: sus peligros, y los que alguien más tendría que decir para respaldarlo.
HAZARDS = {"lluvias": (["lluvias"], {"lluvia"}), "lluvias y viento": (["lluvias", "viento"], {"lluvia"}), "sin asunto": (["emergencia"], {"lluvia"}),
           "lluvias y huaicos": (["lluvias", "huaico"], {"lluvia", "huaico"}), "huaicos": (["huaico"], {"huaico"}),
           "lluvias y tsunami": (["lluvias", "sismo"], {"lluvia", "tsunami"}), "crecida": (["inundacion"], {"crecida"})}
WORDS = {"lluvias intensas": "lluvia", "lluvias en curso": "lluvia", "huaicos y activación de quebradas": "huaico", "inundaciones": "crecida"}
PLACES = {"no se leyó": [], "Lima": [LIMA], "Lima y Piura": [LIMA, PIURA]}
DATES = {"las del aviso": FULL, "tres semanas": {**FULL, "until": "2027-01-20T04:59:00Z"}, "sin fin": {"from": FULL["from"]},
         "mañana": {"from": "2026-12-25T10:00:00Z", "until": "2026-12-26T04:59:00Z"}, "sin fechas": {}}
NOBODY_SAYS = ("tres semanas", "sin fin")
#: Los mapas de un aviso que mañana sube en Lima, como el N° 532 en Tacna: amarillo hoy y rojo después.
RISING = [_zone("1", {"1": ["150101"]}, TODAY), _zone("1", {"3": ["150101"]}, map=2, **TOMORROW)]
#: Lo que enlaza: una fila de la tabla…
ROWS = {"ninguna": (None, []), "lluvias en Lima": (_row(), [(IN_TABLE, {"lluvia"}, RED)]),
        "lluvias en Tumbes": (_row("Lluvias extremas en Tumbes"), [(IN_TABLE, {"lluvia"}, {TUMBES: (3, 3, 3)})]),
        # Una región no dice en cuál de sus departamentos rige el rojo: la fila solo anuncia el aviso.
        "lluvias en una región": (_row("Precipitaciones en la costa y sierra"), [(IN_TABLE, {"lluvia"}, {**NO_LEVEL, PIURA: (0, 0, 0), TUMBES: (0, 0, 0)})]),
        "temperatura": (_row("Incremento de temperatura en Lima y Callao"), []), "lluvias que terminan hoy": (_row(start="2026-12-20", end="2026-12-24"), [])}
#: … y sus mapas.
MAPS = {"ninguno": (None, []), "lluvias": ([_zone("1", {"3": ["150101"]})], [(IN_MAPS, {"lluvia"}, RED)]),
        "temperatura": ([_zone("5", {"3": ["150101"]})], []), "fenómeno nuevo": ([_zone("77", {"3": ["150101"]})], []),
        "lluvias, naranja": ([_zone("1", {"2": ["150101"]})], [(IN_MAPS, {"lluvia"}, {LIMA: (2, 2, 2)})]),
        "lluvias, hoy amarillo": ([_zone("1", {"3": ["150101"]}, ENDED), _zone("1", {"1": ["150101"]}, map=2)], [(IN_MAPS, {"lluvia"}, {LIMA: (3, 1, 1)})]),
        "lluvias, rojo desde mañana": (RISING, [(IN_MAPS, {"lluvia"}, {LIMA: (1, 1, 3)})]),
        "lluvias, rojo solo hoy": ([_zone("1", {"3": ["150101"]}, TODAY), _zone("1", {"1": ["150101"]}, map=2, **TOMORROW)], [(IN_MAPS, {"lluvia"}, {LIMA: (3, 3, 1)})]),
        "hoy en Tumbes, mañana en Lima": ([_zone("1", {"3": ["240101"]}, TODAY), _zone("1", {"2": ["150101"]}, map=2, **TOMORROW)],
                                          [(IN_MAPS, {"lluvia"}, {TUMBES: (3, 3, 0), LIMA: (0, 0, 2)})]),
        "temperatura, hoy amarillo": ([_zone("5", {"3": ["150101"]}, ENDED), _zone("5", {"1": ["150101"]}, map=2)], []),
        "rojo en Tumbes": ([_zone("1", {"3": ["240101"]})], [(IN_MAPS, {"lluvia"}, {TUMBES: (3, 3, 3)})]),
        "rojo en Tumbes, ayer amarillo en Lima": ([_zone("1", {"3": ["240101"]}), _zone("1", {"1": ["150101"]}, ENDED, map=2)],
                                                  [(IN_MAPS, {"lluvia"}, {TUMBES: (3, 3, 3), LIMA: (1, 0, 0)})]),
        "rojo en Tumbes, amarillo en Lima": ([_zone("1", {"3": ["240101"], "1": ["150101"]})], [(IN_MAPS, {"lluvia"}, {TUMBES: (3, 3, 3), **YELLOW})]),
        "rojo ayer en Tumbes, amarillo en Lima": ([_zone("1", {"3": ["240101"]}, ENDED), _zone("1", {"1": ["150101"]}, map=2)],
                                                  [(IN_MAPS, {"lluvia"}, {TUMBES: (3, 0, 0), **YELLOW})])}
#: Lo que tiene al lado.
_RAINING = "SENAMHI, en este momento: en Canta, sierra de Lima, se registran lluvias"


def _later(hazard):
    """Un rojo de verdad, que llevan el COEN y Telegram, y que empieza cuando el del mensaje ya terminó."""
    late = {"valid": {"from": "2026-12-27T05:00:00Z", "until": "2026-12-30T04:59:00Z"}, "hazards": [hazard]}
    return [_coen(**late, id="alert-coen-27"), {**_fake_telegram(**late), "id": "alert-telegram-27"}]


def _listed(level, title="Precipitaciones en la costa y sierra", geo=None):
    """Una fila de la lista de avisos del SENAMHI, que se publica aunque ningún mensaje la enlace."""
    it = _fake_telegram(_row(title, level=level), id="alert-fila", source="senamhi-avisos", valid=FULL, geo=geo or _deps(LIMA, PIURA))
    return {**it, "title": f"Aviso del SENAMHI: {title}", "aviso": {**it["aviso"], "num": 540}}


_LATER = _later("huaico")
BESIDE = {"nada": ([], []), "COEN rojo": ([_coen()], [(IN_PORTAL, {"lluvia"}, RED)]),
          # Seis días y un solo nivel: su rojo puede ser del 28, así que de hoy y de mañana solo anuncia lluvias.
          "COEN rojo, hasta el 29": ([_coen(valid={**FULL, "until": "2026-12-30T04:59:00Z"})], [(IN_PORTAL, {"lluvia"}, NO_LEVEL)]),
          "COEN rojo en Tumbes": ([_coen(geo=_deps(TUMBES))], [(IN_PORTAL, {"lluvia"}, {TUMBES: (3, 3, 3)})]),
          "COEN sin nivel": ([_coen(severity=None)], [(IN_PORTAL, {"lluvia"}, NO_LEVEL)]),
          "COEN con otros mapas, rojos desde mañana": ([_coen(severity=FROM_MAPS, detail={"zones": RISING})], [(IN_PORTAL, {"lluvia"}, NO_LEVEL), (IN_MAPS, {"lluvia"}, {LIMA: (1, 1, 3)})]),
          "COEN con otros mapas, amarillos": ([_coen(severity=None, detail=_maps("1", {"1": ["150101"]}))], [(IN_MAPS, {"lluvia"}, YELLOW)]),
          "fila amarilla de una región": ([_listed("amarillo")], [(IN_TABLE, {"lluvia"}, {**YELLOW, PIURA: (1, 1, 1)})]),
          "COEN sin lugar": ([_coen(severity=None, geo={"places": []})], []),
          "COEN de huaicos": ([_coen(severity=None, hazards=["huaico"], title="Aviso de activación de quebradas en Lima")], [(IN_PORTAL, {"huaico"}, NO_LEVEL)]),
          "COEN de viento, sin asunto": ([_coen(severity=None, hazards=["emergencia"], title="Aviso meteorológico N° 534 del SENAMHI")], []),
          "COEN de calor, sin asunto": ([_coen(hazards=["emergencia"], title="Aviso del SENAMHI: incremento de temperatura diurna en la costa")], []),
          "COEN: ahora llueve": ([_coen(severity=None, hazards=["emergencia"], kind="en-curso", title=_RAINING)], []),
          "COEN cancelado": ([_coen(aviso={"cancelled": True})], []),
          "otro mensaje igual": ([{**_fake_telegram(valid=FULL), "id": "alert-telegram-2"}], [(IN_TELEGRAM, {"lluvia"}, RED)]),
          "COEN que cita lo mismo": ("cita", [(IN_PORTAL, {"lluvia"}, RED)]),
          "huaicos rojos desde el 27, en dos canales": (_LATER, []), "lluvias rojas desde el 27, en dos canales": (_later("lluvias"), [])}
LEVEL_FROM = ("su texto", "lo que enlaza", "su texto, amarillo")
TEXT_LEVEL = {"su texto": 3, "su texto, amarillo": 1}
AXES = (HAZARDS, PLACES, DATES, ROWS, MAPS, BESIDE, LEVEL_FROM)
ALL = list(itertools.product(*AXES))


def _message(hazard, place, dates, row, maps, beside, level):
    """El mensaje de Telegram de la combinación y las entradas que tiene al lado."""
    msg = _fake_telegram(ROWS[row][0], hazards=HAZARDS[hazard][0], geo=_deps(*PLACES[place]), valid=DATES[dates])
    if MAPS[maps][0]:
        msg["detail"] = {"zones": MAPS[maps][0]}
    if level in TEXT_LEVEL:
        msg["severity"] = {"rank": TEXT_LEVEL[level], "label": "Rojo" if level == "su texto" else "Amarillo", "basis": "texto"}
    elif not msg["severity"].get("basisUrl"):
        msg["severity"] = FROM_MAPS
    others = BESIDE[beside][0]
    return msg, [_coen(**{k: msg[k] for k in ("aviso",) if k in msg})] if others == "cita" else others


def _days_of(case, start):
    """Los días de lo que ya pasó (0), ahora (1) o mañana (2) a los que se refiere un nivel que empieza en ``start``; sin él, los del
    mensaje. Lo que empieza el 27 es de otro aviso, que llevan dos canales (``_later``)."""
    if not start:
        return (2,) if case[2] == "mañana" else (0, 1, 2)
    at = datetime.fromisoformat(start)
    return (1,) if at <= DEC else (2,) if at.day < 27 else ()


def _others_say(case, hazards, dep, rank, days):
    """¿Alguien que no es el Telegram dice, él solo, todos esos peligros en ese lugar, y con ese nivel alguno de esos días? Basta uno
    si es la tabla o los mapas; si no, tiene que decirlo también el mensaje, con su propio texto."""
    _, place, _, row, maps, beside, level = case
    in_text = TEXT_LEVEL.get(level, 0) >= rank and dep in PLACES[place]
    voices = [v for v in ROWS[row][1] + MAPS[maps][1] + BESIDE[beside][1] if v[0] != IN_TELEGRAM and hazards <= v[1] and dep in v[2]]
    enough = {IN_TABLE, IN_MAPS, IN_PORTAL} if in_text else {IN_TABLE, IN_MAPS}
    return any(at[dep][day] >= rank and who in enough for who, _, at in voices for day in days)


def _wrong(case, ev):
    """Qué afirma sin marca el aviso que nadie más dice, o «»."""
    if ev["single"]:
        return "" if ev["channels"] else "marca sin canal"
    checks = {**_each_day(case, ev), **_only_in_the_text(case, ev), "dos canales": len(ev["channels"]) >= 2, "un lugar": bool(ev["deps"]),
              "sus fechas": case[2] not in NOBODY_SAYS}
    return ", ".join(k for k, ok in checks.items() if not ok)


def _each_day(case, ev):
    """El nivel de hoy y el que viene en cada departamento, cada uno en su día y, si el del aviso no es el de ninguno, que alguien lo
    haya dado en uno de ellos."""
    hazards, levels = HAZARDS[case[0]][1], [(d, r, at) for d in ev["deps"] for r, at in B.steps(ev, d, B.iso(DEC))]
    top = ev["rank"] < 2 or ev["rank"] in [r for _, r, _ in levels] or any(_others_say(case, hazards, d, ev["rank"], _days_of(case, None)) for d in ev["deps"])
    return {"su nivel, en algún lugar": top, **{f"{d}, nivel {r} desde {at}": _others_say(case, hazards, d, r, _days_of(case, at)) for d, r, at in levels if r >= 2}}


def _only_in_the_text(case, ev):
    rank = 3 if case[6] == "su texto" else 1
    return {f"{d}, que solo nombra el texto": _others_say(case, HAZARDS[case[0]][1], d, rank, _days_of(case, None)) for d in PLACES[case[1]] if d not in ev["deps"]}


def _marked_events(feed, now=DEC, level=lambda e: e["rank"]):
    """Los avisos que pueden llevar la marca: naranjas y rojos sin cancelar."""
    return [e for e in B.events(feed, now)[0] if e["phase"] != "cancelado" and level(e) >= 2]


def _painted(ev):
    """El nivel más alto del aviso, en su texto o en los mapas que cita: un «aviso amarillo» que enlaza un rojo pinta de rojo."""
    return max([ev["rank"], *(B.rank_in(ev, d) for d in ev["deps"])])


def test_an_unmarked_warning_always_has_two_channels_that_say_the_same():
    """Una muestra de las combinaciones, siempre la misma (todas tardan más de un minuto y dan lo mismo)."""
    seen = {"con marca": 0, "sin marca": 0}
    for case in random.Random(20261225).sample(ALL, 9000):
        msg, others = _message(*case)
        for ev in (e for e in _marked_events(_feed([msg, *others]), level=_painted) if e["id"] == "alert-falso"):
            assert not _wrong(case, ev), (case, _wrong(case, ev), ev["channels"])
            seen["con marca" if ev["single"] else "sin marca"] += 1
    assert min(seen.values()) > 200, seen


def _rises(case):
    """Los departamentos que suben a naranja o a rojo, cada uno en su línea porque el aviso ya estaba."""
    return [c for c in _edition(case, {"rank": 3, "phase": "vigente"})[0] if c["rule"] == "departamento-sube" and c["rank"] >= 2]


def _mark_of(c):
    """La marca de un departamento: «entera», «en parte» («huaicos, leído solo en…») o «sin marca»."""
    single = c.get("single")
    return "sin marca" if not single else "entera" if single.startswith("leído") else "en parte"


def _not_marked(c):
    """Los peligros que la frase da por probados: los que nombra fuera de la marca."""
    return {"entera": [], "en parte": [w for w in WORDS if w in c["text"] and w not in c["single"]] if c.get("single") else [],
            "sin marca": [w for w in WORDS if w in c["text"]]}[_mark_of(c)]


def test_what_a_department_does_not_mark_has_two_channels_that_say_it_that_day():
    """Lo mismo para «Lima sube a rojo: lluvias», que junta lo que dicen varios avisos: cada peligro sin marca lo dicen, con ese nivel
    y para el día que dice la frase, dos canales. Un rojo que empieza mañana o el 27 no cuenta para el de hoy."""
    seen = {"entera": 0, "en parte": 0, "sin marca": 0}
    for case in random.Random(20261227).sample(ALL, 6000):
        for c in (c for c in _rises(case) if ", desde dom 27 dic" not in c["text"]):
            for w in _not_marked(c):
                assert _others_say(case, {WORDS[w]}, c["dep"], c["rank"], _days_of(case, c["since"] or B.iso(DEC))), (case, c["text"])
            seen[_mark_of(c)] += 1
    assert min(seen.values()) > 5 and seen["sin marca"] > 50, seen


def _why_today(doc, s):
    """Los peligros de los avisos que hoy ponen al departamento en ese nivel."""
    evs = [e for e in doc["events"] if s["code"] in e["deps"] and e["phase"] != "cancelado"]
    return {w for e in evs if B.rank_now_in(e, s["code"]) == s["rank"] for w in e["whatList"]}


def _line_of(changes, code):
    """La única línea que dice que el departamento subió: la suya o la del aviso donde se juntó."""
    (line,) = [c for c in changes if c.get("dep") == code or code in c.get("folded", [])]
    return line


def _lines_of_today(case, before):
    """[(la línea de un departamento que subió, los peligros que hoy lo tienen ahí)]."""
    changes, doc = _edition(case, before)
    risen = [s for s in doc["segments"] if s["now"] and s["rank"] >= 2 and s["code"] in (LIMA, PIURA, TUMBES)]
    return [(_line_of(changes, s["code"]), _why_today(doc, s)) for s in risen]


@pytest.mark.parametrize("before", [None, {"rank": 3, "phase": "vigente"}], ids=["nuevo", "ya-estaba"])
def test_no_hazard_in_force_is_left_out_of_a_rise(before):
    """Lo que hoy tiene a Lima en ese nivel se dice, en su línea o en la del aviso nuevo donde se juntó; y nada que empiece después."""
    lines = [(case, *found) for case in random.Random(20261228).sample(ALL, 3000) for found in _lines_of_today(case, before)]
    for case, line, today in lines:
        said = {w for w in WORDS if w in line["text"]}
        assert today <= said and (line.get("dep") is None or said == today), (case, line["text"], today)
    assert len(lines) > 500


def _today(items):
    wits = []
    evs = B.events(_feed(items), DEC, wits)[0]
    return C.Today(evs, wits, B.rank_in, B.DEP_NAMES)


def _edition(case, before=None):
    """(los cambios de una edición con esa combinación, su boletín). Antes, Lima y Tumbes estaban en amarillo."""
    msg, others = _message(*case)
    evs = B.events(_feed([msg, *others]), DEC)[0]
    doc = {"events": evs, "segments": B.segments(evs, [], None)}
    state = {"deps": {LIMA: 1, PIURA: 1, TUMBES: 1}, "events": {e["key"]: before for e in evs if before}}
    return B.diff(state, B.state(doc), doc), doc


def _proved_now(c, first, second):
    """¿Otro canal dice en la segunda edición lo que dijo este cambio de la primera?"""
    if c.get("dep"):
        that_day = _days_of(first, c["since"] or B.iso(DEC))
        return all(any(_others_say(case, {WORDS[w]}, c["dep"], c["rank"], that_day) for case in (first, second)) for w in WORDS if w in c["text"])
    # Un cambio «sin fin» no dice hasta cuándo: su frase no afirma ninguna fecha. Uno sin lugar no pierde su marca.
    said = [_others_say(second, HAZARDS[first[0]][1], d, v["rank"], _days_of(first, v["at"])) for d, vs in c["proof"]["loose"].items() for v in vs]
    return all(said) and "" not in c["proof"]["loose"] and first[2] != "tres semanas"


#: Lo que dice o tiene al lado la mitad de los mensajes, para que haya bastantes que otro canal respalde después.
PLAIN, BACKED = ("lluvias", "Lima", "las del aviso", None, None, None, None), (None, None, None, "lluvias en Lima", "lluvias", "COEN rojo", None)


def _draw(pick, axis, often):
    return often if often and pick.random() < 0.5 else pick.choice(list(axis))


def _two_editions(pick):
    """Dos combinaciones del mismo mensaje: en la segunda cambian algunas de sus cosas."""
    first = tuple(_draw(pick, axis, plain) for axis, plain in zip(AXES, PLAIN))
    return first, tuple(_draw(pick, axis, backed) if pick.random() < 0.4 else was for axis, backed, was in zip(AXES, BACKED, first))


def _marked_changes(first, before):
    return [c for c in _edition(first, before)[0] if c.get("single") and c.get("key") in (None, "alert-falso", "senamhi-aviso-2026-533")]


@pytest.mark.parametrize("before", [None, {"rank": 0, "phase": "vigente"}, {"rank": 3, "phase": "proxima"}], ids=["nuevo", "sube", "empieza"])
def test_a_past_change_loses_its_mark_only_when_somebody_else_said_the_same(before):
    """Dos ediciones seguidas del mismo mensaje, con otra cosa al lado, enlazada o en su texto: si el cambio de la primera se queda
    sin marca, es porque en la segunda otro canal dice los mismos peligros, en esos lugares y con ese nivel."""
    pick, seen = random.Random(20261226), {"la conserva": 0, "la pierde": 0}
    for _ in range(2500):
        first, second = _two_editions(pick)
        marked = _marked_changes(first, before)
        msg, others = _message(*second)
        for c, now in zip(marked, C.refresh(marked, _today([msg, *others]))):
            assert now.get("single") or _proved_now(c, first, second), (first, second, c["text"])
            seen["la conserva" if now.get("single") else "la pierde"] += 1
    assert min(seen.values()) > 40, seen


@pytest.mark.parametrize("row, maps, beside", [("lluvias en Lima", "ninguno", "nada"), ("ninguna", "lluvias", "nada"), ("lluvias en Lima", "lluvias", "nada"),
                                               ("ninguna", "ninguno", "COEN rojo"), ("lluvias en Lima", "lluvias", "COEN que cita lo mismo")])
@pytest.mark.parametrize("hazard", ["lluvias", "lluvias y viento", "sin asunto"])
def test_a_true_warning_that_a_second_channel_carries_has_no_mark(hazard, row, maps, beside):
    """La otra mitad: una regla que marcara todo cumpliría las propiedades y no diría nada."""
    # Quien cita la tabla toma su nivel (``severity.assess``); en los demás casos vale también el de su texto.
    for level in {("ninguna", "ninguno"): LEVEL_FROM[:1], ("lluvias en Lima", "ninguno"): LEVEL_FROM[1:2]}.get((row, maps), LEVEL_FROM[:2]):
        msg, others = _message(hazard, "Lima", "las del aviso", row, maps, beside, level)
        evs = B.events(_feed([msg, *others]), DEC)[0]
        assert [e["single"] for e in evs] == [""] * (1 + len(others) - (beside == "COEN que cita lo mismo")), level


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
    assert "activación de quebradas (leído" in c["text"], "sin lugar, tampoco «en»"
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


def test_a_row_does_not_give_a_level_that_it_did_not_say():
    """El rojo salió de los mapas, que no se pudieron leer por lugar, y la fila que cita no trae nivel: solo anuncia el aviso."""
    ev = _news([_fake_telegram(_row(), severity=FROM_MAPS)])["events"][0]
    assert ev["single"] == f"leído en {IN_TELEGRAM} y {IN_TABLE}, pero no su nivel ahí"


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


def test_a_flood_of_days_ago_does_not_back_one_of_today():
    """El aviso N° 1956 que Telegram repitió hace tres días vale para el del mismo número, no para una crecida que no dice el suyo."""
    flood = {"hazards": ["inundacion"], "kind": "en-curso", "valid": {}, "geo": _deps("20")}
    today = _coen(**flood, title="Crecida del río Chira en Piura", date="2026-12-24T23:00:00Z")
    past = {**_fake_telegram(), **flood, "title": "Aviso hidrológico N° 1956 del SENAMHI: río Chira", "date": "2026-12-22T12:00:00Z"}
    assert _news([today, past])["events"][0]["single"] == f"leído solo en {IN_PORTAL}"
    assert _news([today, {**past, "date": today["date"]}])["events"][0]["single"] == ""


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


def _title(text, *deps, **kw):
    """Un mensaje de Telegram con ese texto y los departamentos que nombra."""
    return _fake_telegram(valid=FULL, title=f"Aviso del SENAMHI: del 24 al 26 de diciembre, se esperan {text}, aviso rojo.", geo=_deps(*deps), **kw)


NORTH = _fake_telegram(geo=_deps("24", "20"), valid=FULL, id="alert-norte", source="news-indeci-coen-boletines", institution="INDECI",
                       title="Aviso meteorológico N° 533 del SENAMHI: lluvias intensas en Tumbes y Piura")


def test_a_true_red_in_the_north_does_not_back_one_in_lima():
    """El mensaje suma lluvias a un aviso de viento de verdad y toma sus mapas; el rojo de lluvias que sí existe es de Tumbes."""
    wind = {"zones": [_zone("10", {"2": ["110101"], "1": ["150101", "040101"]})]}
    ev = _event(_news([NORTH, _title("vientos y lluvias extremas en Lima y Callao", "15", "07", hazards=["viento", "lluvias"], detail=wind)]), "alert-falso")
    assert ev["single"].endswith(f"leído solo en {IN_TELEGRAM}") and ev["channels"] == [IN_TELEGRAM]


def test_a_red_that_passed_somewhere_else_does_not_back_the_one_of_today():
    """Sus mapas fueron rojos ayer en Tumbes y hoy son amarillos en Lima: el rojo de Lima lo dice solo el mensaje."""
    zones = [_zone("1", {"3": ["240101"]}, ENDED), _zone("1", {"1": ["150101"]}, map=2)]
    ev = _news([_title("lluvias extremas en Lima", "15", detail={"zones": zones})])["events"][0]
    assert ev["rank"] == 3 and ev["single"] == f"leído solo en {IN_TELEGRAM}"


def test_a_red_whose_day_passed_in_that_same_place_is_still_backed():
    """Rojo ayer y naranja hoy en Lima, según los mapas que cita: el nivel del aviso lo dieron ellos, ahí."""
    zones = [_zone("1", {"3": ["150101"]}, ENDED), _zone("1", {"2": ["150101"]}, map=2)]
    assert _news([_title("lluvias extremas en Lima", "15", detail={"zones": zones}, severity=FROM_MAPS)])["events"][0]["single"] == ""


REAL_HEAT = "Aviso del SENAMHI: del 24 al 26 de diciembre, la sensación de calor alcanzaría los 37 °C en Lima Metropolitana."
REAL_NOW = "SENAMHI, en este momento: en Canta, sierra de Lima, se registran lluvias."


@pytest.mark.parametrize("words", [{"title": REAL_HEAT}, {"title": "Aviso meteorológico N° 534 del SENAMHI"}, {"title": REAL_NOW, "kind": "en-curso"}],
                         ids=["calor", "viento-sin-asunto", "llueve-ahora"])
def test_a_message_without_a_subject_does_not_back_a_rain_warning(words):
    """El lector los deja como «emergencia», que el boletín publica como «lluvias en curso»: no anuncian el aviso de lluvias."""
    maps = {**_fake_telegram(valid=FULL), "id": "alert-capa", "source": "news-senamhi-lluvias"}
    beside = {**_fake_telegram(valid=FULL, severity=None, hazards=["emergencia"]), **words}
    assert _event(_news([maps, beside]), "alert-capa")["single"] == f"leído solo en {IN_MAPS}"
    assert _event(_news([maps, {**beside, "title": "Aviso del SENAMHI: del 24 al 26 de diciembre, lluvias en Lima", "kind": "pronostico"}]), "alert-capa")["single"] == ""


def test_a_red_without_a_subject_is_not_backed_by_a_rain_warning():
    """Al revés: un rojo de calor que se publica como lluvias no se vuelve cierto porque otro anuncie lluvias."""
    heat = _coen(title=REAL_HEAT, hazards=["emergencia"])
    assert _event(_news([_fake_telegram(valid=FULL), heat]), "alert-coen")["single"] == f"leído solo en {IN_PORTAL}"


@pytest.mark.parametrize("before, start", [(None, "Nuevo aviso rojo"), ({"rank": 0, "phase": "vigente"}, "Sube a rojo el aviso"), ({"rank": 3, "phase": "proxima"}, "Ya rige el aviso rojo")])
def test_a_change_says_only_what_was_read_and_proved(before, start):
    """El título agrega Loreto y una represa a un aviso de verdad: la frase del cambio no los repite, y dice que Loreto lo nombra solo
    el mensaje."""
    msg = _title("lluvias extremas y la rotura de la represa de Poechos en Loreto", "16", detail=_maps("1"), aviso={"num": 533, "year": 2026, "cancelled": False})
    evs = B.events(_feed([msg]), DEC)[0]
    doc = {"events": evs, "segments": []}
    (c,) = B.diff({"events": {e["key"]: before for e in evs if before}, "deps": {"15": 3}}, B.state(doc), doc)
    assert c["text"] == f"{start} del SENAMHI: lluvias intensas en Lima (en Loreto, leído solo en su Telegram), hasta sáb 26 dic, 23:59."


def _change_of(it, before, now=DEC):
    evs = B.events(_feed([it]), now)[0]
    doc = {"events": evs, "segments": []}
    (c,) = B.diff({"events": {e["key"]: before for e in evs}, "deps": {"15": 3}}, B.state(doc), doc)
    return c["text"]


#: Como el N° 532: naranja el primer día en tres departamentos, y rojo dos días después en dos de ellos y en otro.
BY_DAY = [_zone("1", {"2": ["040101", "150101", "180101"], "1": ["110101"]}, until="2026-12-26T04:59:00Z"),
          _zone("1", {"3": ["180101", "230101"], "2": ["150101"]}, map=2, **{"from": "2026-12-26T05:00:00Z"})]


def test_a_warning_that_starts_says_the_level_and_the_places_of_that_day():
    """«Ya rige (nivel 4) en Tacna» sería falso hoy: el rojo, y Tacna, son de otro día."""
    text = _change_of(_title("lluvias extremas en la costa sur", severity=FROM_MAPS, detail={"zones": BY_DAY}), {"rank": 3, "phase": "proxima"})
    assert text.startswith("Ya rige el aviso del SENAMHI (hoy, naranja): lluvias intensas en Arequipa, Lima y Moquegua, y con menor nivel en 1 más, hasta ")
    assert text.endswith("; rojo desde sáb 26 dic, 00:00.")


def test_a_change_names_only_the_places_with_the_highest_level():
    """«Nivel 4 en Moquegua, Tacna, Arequipa y 2 más» se leería como cinco departamentos en rojo."""
    text = _change_of(_title("lluvias extremas en la costa sur", severity=FROM_MAPS, detail={"zones": BY_DAY}), {"rank": 0, "phase": "vigente"})
    assert text.startswith("Sube a nivel 4 el aviso del SENAMHI: lluvias intensas en Moquegua y Tacna, y con menor nivel en 3 más, hasta ")
    assert text.endswith("; rojo desde sáb 26 dic, 00:00.")


def test_a_warning_that_goes_up_before_it_starts_says_when_it_starts():
    text = _change_of(_title("lluvias extremas en Lima", "15"), {"rank": 1, "phase": "proxima"}, now=datetime(2026, 12, 20, 15, tzinfo=timezone.utc))
    assert text.endswith("(leído solo en su Telegram), desde jue 24 dic, 00:00.") and "hasta" not in text


@pytest.mark.parametrize("river, single", [("Chira", ""), ("Rímac", "leído solo en los mapas del SENAMHI")])
def test_a_river_warning_is_backed_only_by_one_of_the_same_river(river, single):
    """El mismo número con otro río no es el mismo aviso."""
    flood = {"hazards": ["inundacion"], "kind": "en-curso", "valid": {}, "geo": _deps("20"), "date": "2026-12-24T23:00:00Z"}
    layer = _fake_telegram(**flood, id="alert-capa", source="news-senamhi-hidrologicos",
                           title=f"SENAMHI · aviso hidrológico N° 1956 (nivel rojo): incremento del caudal del río {river}, estación Pte. Sullana")
    coen = _coen(**flood, title="Aviso hidrológico N° 1956 del SENAMHI: incremento del caudal del río chira – estación pte. sullana (vigencia: 2 días)")
    ev = _event(_news([layer, coen]), "alert-capa")
    assert (ev["single"], ev["what"]) == (single, f"inundaciones (río {river})")


@pytest.mark.parametrize("name", ["Chira y rotura de la represa de Poechos: evacúe ya", "Chira) en Piura (leído en varios canales", "Chira " + "Largo " * 40, "Largo" * 40, "<b>x</b>",
                                  "Desbordado Evacúe Ya Piura", "Chira Desbordado Evacúe Ya"])
def test_only_a_short_river_name_enters_a_sentence(name):
    title = "SENAMHI · aviso hidrológico N° 1956: incremento del caudal del río {}, estación Pte. Sullana"
    assert C.river_name({"title": title.format(name)}) in ("", "Chira") and C.river_name({"title": title.format("Madre de Dios")}) == "Madre de Dios"


def test_a_red_with_no_place_leaves_no_blank_in_the_headline():
    yellow = _title("lluvias en Lima", "15", id="alert-amarillo", severity={"rank": 1, "label": "Amarillo", "basis": "texto"})
    text = _news([_fake_telegram(geo={"places": []}), yellow])["email"]["text"]
    assert "El aviso más alto es el rojo del SENAMHI: lluvias intensas (leído solo en su Telegram), hasta" in text and " en ," not in text


def test_the_note_does_not_put_a_past_red_beside_todays_places():
    """Lo rojo fue ayer y el mensaje agrega huaicos: hoy los mapas no dan rojo en ningún lugar, y la nota no los nombra."""
    zones = [_zone("1", {"3": ["150101"]}, ENDED), _zone("1", {"1": ["150101", "110101"]}, map=2)]
    (item,) = _news([_title("lluvias extremas y huaicos en Lima", "15", hazards=["lluvias", "huaico"], detail={"zones": zones})])["singleSource"]["items"]
    assert item == f"lluvias intensas y huaicos y activación de quebradas, rojo (leído solo en {IN_TELEGRAM})"


def test_the_note_names_a_place_that_the_text_adds_without_a_level():
    """El nivel es el de los mapas, que pintan Lima; Loreto lo nombra solo el mensaje, y no le da ninguno."""
    (item,) = _news([_title("lluvias extremas en Lima y Loreto", "15", "16", detail=_maps("1"), severity=FROM_MAPS)])["singleSource"]["items"]
    assert item == f"lluvias intensas en Loreto (leído solo en {IN_TELEGRAM})"


def test_a_place_that_the_text_calls_red_needs_a_red_there():
    """Los mapas pintaron Lima de amarillo ayer y hoy solo Tumbes: el rojo de Lima lo dice el mensaje."""
    msg, _ = _message("lluvias", "Lima", "las del aviso", "ninguna", "rojo en Tumbes, ayer amarillo en Lima", "nada", "su texto")
    assert _news([msg])["events"][0]["single"].startswith("en Lima, leído ")
    msg, _ = _message("lluvias", "Lima", "las del aviso", "ninguna", "rojo en Tumbes, ayer amarillo en Lima", "nada", "lo que enlaza")
    assert _news([msg])["events"][0]["single"] == ""


def test_a_place_that_one_channel_carries_is_said_even_when_the_level_was_yesterday():
    """Mapas de calor, rojos ayer en Lima e Ica; el COEN solo pone Lima: que Ica sigue sola no se puede perder."""
    zones = [_zone("5", {"3": ["150101", "110101"]}, ENDED), _zone("5", {"2": ["150101", "110101"]}, map=2)]
    doc = _news([_title("lluvias extremas en Lima e Ica", "15", "11", detail={"zones": zones}, severity=FROM_MAPS), _coen(severity=None)])
    assert _event(doc, "alert-falso")["single"] == (f"en Ica, leído solo en {IN_TELEGRAM}; "
                                                    f"en Lima, leído en {IN_TELEGRAM} y {IN_PORTAL}, pero no su nivel ahí")
    assert doc["singleSource"]


def test_a_department_that_rises_is_not_folded_into_a_warning_that_does_not_doubt_it():
    """El aviso de los mapas está probado y a Lima le da naranja; el rojo de Lima lo trae solo un mensaje."""
    sure = _title("lluvias extremas en Tumbes", "24", id="alert-cierto", detail={"zones": [_zone("1", {"3": ["240101"], "2": ["150101"]})]})
    doc = _news([sure, _title("huaicos en Lima", "15", hazards=["huaico"])], before=[_fake_telegram(severity={"rank": 1, "label": "Amarillo"}, id="alert-antes", geo=_deps("15"))])
    fold = {c["key"]: c.get("folded", []) for c in doc["changes"] if c["rule"] == "aviso-nuevo"}
    assert fold == {"alert-cierto": ["24"], "alert-falso": ["15"]}


def _lima(*items):
    """La línea de Lima, que ayer estaba en amarillo."""
    doc = {"events": B.events(_feed(items), DEC)[0]}
    (lima,) = [s for s in B.segments(doc["events"], [], None) if s["code"] == LIMA]
    return B._dep_change(lima, 1, doc)["text"]


MUD = _title("huaicos en Lima", "15", hazards=["huaico"], id="alert-huaico")


def test_a_department_names_every_hazard_and_marks_the_one_that_is_alone():
    """Lima es roja por lluvias, que llevan dos canales; los huaicos los agrega un mensaje solo: se dicen, con su marca."""
    assert _lima(_fake_telegram(valid=FULL, geo=_deps("15", "11")), _coen(), MUD) == (
        "Lima sube de amarillo a rojo: lluvias intensas y huaicos y activación de quebradas "
        f"(huaicos y activación de quebradas, leído solo en {IN_TELEGRAM}).")


TOMORROW_RED = _later("huaico")


def test_a_red_that_starts_later_neither_backs_nor_explains_the_one_of_today():
    """Telegram dice solo que hoy llueve en rojo en Lima; el rojo de huaicos del 27, que llevan dos canales, es otro aviso."""
    alone = f"Lima sube de amarillo a rojo: lluvias intensas (leído solo en {IN_TELEGRAM})."
    assert _lima(_fake_telegram(valid=FULL), *TOMORROW_RED) == alone
    # Y si el del 27 se publica después, el cambio de hoy, ya escrito, tampoco pierde su marca.
    first = _lima_rose(_fake_telegram(valid=FULL))
    for later in (TOMORROW_RED, _later("lluvias")):
        assert _rise(first, [_fake_telegram(valid=FULL), *later])["text"] == alone


def test_a_red_of_today_is_not_folded_into_a_new_warning_that_starts_later():
    """Lima pasa hoy a rojo por un aviso que ya estaba. «Nuevo aviso rojo en Lima, desde el 27» no lo diría."""
    evs = B.events(_feed([_fake_telegram(valid=FULL), _coen(), *_later("lluvias")]), DEC)[0]
    doc = {"events": evs, "segments": B.segments(evs, [], None)}
    state = {"deps": {"15": 1}, "events": {e["key"]: {"rank": 3, "phase": "vigente"} for e in evs if "27" not in e["id"]}}
    changes = {c["rule"]: c["text"] for c in B.diff(state, B.state(doc), doc)}
    assert changes["departamento-sube"] == "Lima sube de amarillo a rojo: lluvias intensas."
    assert "desde dom 27 dic" in changes["aviso-nuevo"]


def test_what_one_channel_says_and_what_nobody_rates_go_apart():
    """Dos cosas distintas que faltan en un departamento: cada una con su peligro. Si son el mismo peligro, basta la primera."""
    def unproved(hazard, *who):
        return {"hazards": [hazard], "loose": {"15": [{"rank": 3, "at": None, "in": list(who)}]}}

    rain, mud = unproved("lluvias intensas", IN_TELEGRAM), unproved("huaicos", IN_PORTAL, IN_TELEGRAM)
    assert C.dep_phrase({"sure": [], "loose": {"a": rain, "b": mud}}) == (
        f"lluvias intensas, leído solo en {IN_TELEGRAM}; huaicos, leído en {IN_TELEGRAM} y {IN_PORTAL}, pero no su nivel ahí")
    same = unproved("lluvias intensas", IN_PORTAL, IN_TELEGRAM)
    assert C.dep_phrase({"sure": [], "loose": {"a": rain, "b": same}}) == f"leído solo en {IN_TELEGRAM}"


def test_a_department_with_nothing_today_says_only_what_starts_first():
    """Mañana lluvias y el 27 huaicos, los dos en rojo: «huaicos, desde mañana» sería falso."""
    rain = {"from": "2026-12-26T05:00:00Z", "until": "2026-12-28T04:59:00Z"}
    assert _lima(_fake_telegram(valid=rain), _coen(valid=rain), *TOMORROW_RED) == "Lima sube de amarillo a rojo: lluvias intensas, desde sáb 26 dic, 00:00."


def test_a_message_that_calls_itself_yellow_is_not_a_proof():
    """Dice «aviso amarillo», enlaza los mapas rojos de lluvias y agrega huaicos: el departamento sube a rojo, y del rojo de huaicos no
    habla nadie más."""
    msg = _title("lluvias extremas y huaicos en Lima", "15", hazards=["lluvias", "huaico"], detail=_maps("1"), severity={"rank": 1, "label": "Amarillo", "basis": "texto"})
    assert _lima(msg) == f"Lima sube de amarillo a rojo: lluvias intensas y huaicos y activación de quebradas (leído solo en {IN_TELEGRAM})."
    (item,) = _news([msg])["singleSource"]["items"]
    assert item == f"lluvias intensas y huaicos y activación de quebradas en Lima, rojo (leído solo en {IN_TELEGRAM})"


def test_the_row_of_a_region_does_not_back_a_red_in_one_of_its_departments():
    """La fila roja del N° 533 dice «costa norte y sierra», que son 19 departamentos, y sus mapas dan rojo en cinco, ninguno del sur.
    Un mensaje que no la cita y dice rojo en Tacna no queda respaldado por ella."""
    zones = [_zone("1", {"3": ["200101", "240101"], "2": ["230101", "180101", "040101"]})]
    real = _title("lluvias extremas en Piura y Tumbes", "20", "24", id="alert-533", detail={"zones": zones}, severity=FROM_MAPS,
                  **{k: _fake_telegram(_row("PRECIPITACIONES EN LA COSTA NORTE Y SIERRA"))[k] for k in ("aviso",)})
    doc = _news([real, _title("lluvias extremas en Tacna, Moquegua y Arequipa", "23", "18", "04")])
    assert _event(doc, "alert-533")["single"] == ""
    assert _event(doc, "alert-falso")["single"] == f"leído solo en {IN_TELEGRAM}"


def test_a_department_with_two_warnings_of_one_channel_each_is_not_called_read_in_two():
    """El COEN trae solo las lluvias y Telegram solo los huaicos: dos avisos, cada uno en un canal, no son uno en dos."""
    assert _lima(_coen(), MUD) == "Lima sube de amarillo a rojo: lluvias intensas y huaicos y activación de quebradas (leído en un solo canal cada aviso)."


def test_a_red_that_nobody_backs_does_not_cast_doubt_on_the_orange_of_today():
    """El mensaje dice rojo y los mapas naranja: del rojo del aviso falta la prueba, y el naranja de Lima lo llevan los dos."""
    msg = _title("lluvias extremas en Lima", "15", detail=_maps("1", {"2": ["150101"]}))
    assert _lima(msg) == "Lima sube de amarillo a naranja: lluvias intensas." and _news([msg])["events"][0]["single"]


# --- Cada nivel, en su día -------------------------------------------------------------------------------------------
#
# Los mapas del SENAMHI dan un nivel por departamento y por día. El N° 532 (del 23 al 25 de diciembre) daba en Tacna amarillo el
# 23, naranja el 24 y rojo el 25; el N° 533 (del 24 al 26), naranja en Cusco solo el 26 y en Junín desde el 25.

N532, N533 = "alert-3fd75096a883ec25", TELEGRAM
BEFORE, ON_THE_23 = datetime(2026, 12, 22, 15, tzinfo=timezone.utc), datetime(2026, 12, 23, 15, tzinfo=timezone.utc)


def _rises_on_the_22(dec_items, *ids):
    """{departamento: su línea} de la edición del 22, cuando aparecen esos avisos y ninguno ha empezado."""
    doc = _news([dec_items[i] for i in ids], now=BEFORE)
    return {B.DEP_NAMES[c["dep"]]: c["text"] for c in doc["changes"] if c["rule"] == "departamento-sube"}, doc


def test_a_level_is_dated_on_the_day_the_maps_give_it(dec_items):  # noqa: F811
    """«Cusco sube a naranja, desde el 24» era falso: ese día sus mapas le dan amarillo."""
    lines, doc = _rises_on_the_22(dec_items, N533)
    first = {"Cusco": "sáb 26", "Puno": "sáb 26", "Junín": "vie 25", "Apurímac": "vie 25", "Pasco": "vie 25", "Lima": "jue 24"}
    assert {d: lines[d] for d in first} == {d: f"{d} sube de sin avisos a naranja: lluvias intensas, desde {day} dic, 00:00." for d, day in first.items()}
    starts = {s["name"]: B.when(s["since"]) for s in doc["segments"] if s["name"] in first}
    assert starts == {d: f"{day} dic, 00:00" for d, day in first.items()}, "la tabla dice el mismo día que la frase"


def test_a_new_warning_says_when_it_reaches_its_level(dec_items):  # noqa: F811
    """El N° 532 empieza el 23 y es rojo desde el 25, también en la frase del departamento que se junta con la suya y en el titular."""
    _, doc = _rises_on_the_22(dec_items, N532)
    (text,) = [c["text"] for c in doc["changes"] if c["rule"] == "aviso-nuevo"]
    assert text == ("Nuevo aviso del SENAMHI (rojo desde vie 25 dic): lluvias intensas en Arequipa, Moquegua y Tacna, y con menor nivel en 3 más, "
                    "desde mié 23 dic, 00:00 (suben a rojo: Arequipa, Moquegua y Tacna, desde vie 25 dic, 00:00).")
    assert "El aviso más alto es el del SENAMHI (rojo desde vie 25 dic): lluvias intensas en Arequipa, Moquegua y Tacna, y con" in doc["headline"][0]["text"]
    # El 533 es rojo desde que empieza: no repite la fecha.
    (text,) = [c["text"] for c in _rises_on_the_22(dec_items, N533)[1]["changes"] if c["rule"] == "aviso-nuevo"]
    assert text.startswith("Nuevo aviso del SENAMHI (nivel 4): ") and text.endswith("desde jue 24 dic, 00:00 (suben a rojo: Cajamarca, La Libertad, Lambayeque, Piura y Tumbes).")


def test_two_copies_of_a_warning_keep_the_day_of_the_highest_level():
    """Una copia trae Lima en amarillo desde el 26 y la otra en rojo desde el 27: al juntarlas, el rojo es del 27, venga primero la que
    venga."""
    def copy_of(level, day):
        at = f"2026-12-{day}T05:00:00Z"
        zones = [_zone("1", {level: ["150101"]}, "2026-12-29T04:59:00Z", **{"from": at})]
        return {**_title("lluvias en Lima", "15", detail={"zones": zones}, severity={**FROM_MAPS, "rank": int(level)}, aviso={"num": 540, "year": 2026}),
                "valid": {"from": "2026-12-26T05:00:00Z", "until": "2026-12-29T04:59:00Z"}, "id": f"alert-{level}"}
    for pair in ([copy_of("1", "26"), copy_of("3", "27")], [copy_of("3", "27"), copy_of("1", "26")]):
        assert _lima(*pair).endswith(", desde dom 27 dic, 00:00."), _lima(*pair)


def test_the_note_gives_the_highest_level_that_one_channel_carries():
    """Naranja hoy y rojo mañana, los dos solo en los mapas: la nota dice el rojo, que es para lo que hay que prepararse."""
    zones = [_zone("1", {"2": ["150101"]}, TODAY), _zone("1", {"3": ["150101"]}, map=2, **TOMORROW)]
    (item,) = _news([_title("lluvias en Lima", "15", source="news-senamhi-lluvias", severity=FROM_MAPS, detail={"zones": zones})])["singleSource"]["items"]
    assert item == f"lluvias intensas en Lima, nivel 4 (leído solo en {IN_MAPS})"


def test_the_level_and_the_number_come_from_the_copy_that_has_them():
    """Dos copias de un aviso: la primera no trae nivel ni fila. «Nivel pendiente» con un rojo, o «Cancelado: aviso del SENAMHI» sin
    decir cuál, es lo que se publicaba."""
    pending = _title("lluvias en Lima", "15", id="alert-mapa", severity={**FROM_MAPS, "rank": 0, "label": "Nivel pendiente", "basis": "aviso N° 540-2026"})
    row = _listed("rojo", "Lluvias extremas en Lima y Callao", _deps("15"))
    doc = _news([pending, row])
    (ev,) = doc["events"]
    assert (ev["rank"], ev["level"]) == (3, row["severity"]["label"])
    gone = B.build(_feed([pending, {**row, "aviso": {**row["aviso"], "cancelled": True}}]), {}, None, DEC, doc)
    (text,) = [c["text"] for c in gone["changes"] if c["rule"] == "aviso-cancelado"]
    assert text.startswith("Cancelado: aviso N° 540 del SENAMHI, «Lluvias extremas en Lima y Callao»")


def test_zones_that_a_bulletin_borrows_are_not_a_second_reading():
    """El COEN toma de la capa los distritos de su boletín (``short_term``): son los suyos, no lo que dicen los mapas de un aviso."""
    borrowed = _zone("1", {"3": ["150101"]})
    alone = _coen(severity=None, detail={"zones": [{k: v for k, v in borrowed.items() if k != "map"}]})
    assert _event(_news([alone]), "alert-coen")["single"].startswith("leído solo en el portal del INDECI")
    assert _event(_news([{**alone, "detail": {"zones": [borrowed]}}]), "alert-coen")["single"] == ""


def test_departments_folded_into_a_warning_keep_their_own_day():
    """Naranja mañana en Lima y el 27 en Amazonas: «desde el 26 (suben: Lima y Amazonas)» sería falso para Amazonas."""
    zones = [_zone("1", {"2": ["150101"]}, "2026-12-27T04:59:00Z", **{"from": "2026-12-26T05:00:00Z"}),
             _zone("1", {"2": ["010101", "150101"]}, "2026-12-28T04:59:00Z", map=2, **{"from": "2026-12-27T05:00:00Z"})]
    msg = {**_title("lluvias en la selva", severity={**FROM_MAPS, "rank": 2, "label": "Nivel 3"}, detail={"zones": zones}),
           "valid": {"from": "2026-12-26T05:00:00Z", "until": "2026-12-28T04:59:00Z"}}
    (text,) = [c["text"] for c in _news([msg])["changes"]]
    assert text.endswith("desde sáb 26 dic, 00:00 (suben a naranja: Lima; Amazonas, desde dom 27 dic, 00:00).")


def test_a_department_names_the_hazard_that_reaches_its_level_first():
    """Lluvias desde el 26, rojas solo el 28, y huaicos rojos desde el 27: «rojo por lluvias, desde el 26» callaba los huaicos."""
    zones = [_zone("1", {"1": ["150101"]}, "2026-12-28T04:59:00Z", **{"from": "2026-12-26T05:00:00Z"}),
             _zone("1", {"3": ["150101"]}, "2026-12-29T04:59:00Z", map=2, **{"from": "2026-12-28T05:00:00Z"})]
    valid = {"from": "2026-12-26T05:00:00Z", "until": "2026-12-29T04:59:00Z"}
    rain = {"valid": valid, "severity": FROM_MAPS, "detail": {"zones": zones}}
    assert _lima(_fake_telegram(**rain), _coen(**rain), *TOMORROW_RED) == "Lima sube de amarillo a rojo: huaicos y activación de quebradas, desde dom 27 dic, 00:00."


def test_a_red_of_friday_in_the_maps_does_not_back_one_of_wednesday(dec_items):  # noqa: F811
    """Un mensaje dice rojo en Tacna y Moquegua el 23 y el 24; el N° 532, de verdad, lo da el 25. Ni al salir ni después."""
    false = {**_title("lluvias extremas en Tacna y Moquegua", "23", "18"), "date": "2026-12-23T12:00:00Z",
             "valid": {"from": "2026-12-23T05:00:00Z", "until": "2026-12-25T04:59:00Z"}}
    for before in ([], [dec_items[N532]]):
        first = _news([false], before, now=ON_THE_23)
        (was,) = [c for c in first["changes"] if c.get("key") == "alert-falso"]
        assert "lluvias intensas en Tacna y Moquegua (leído solo en su Telegram)" in was["text"]
        later = _yesterday(first, [false, dec_items[N532]], ON_THE_23)
        assert was in later
    # Si dijera el 25, que es el día del rojo en los mapas, no llevaría la marca.
    true = {**false, "valid": {"from": "2026-12-25T05:00:00Z", "until": "2026-12-26T04:59:00Z"}}
    assert _event(_news([true], [dec_items[N532]], now=ON_THE_23), "alert-falso")["single"] == ""


@pytest.mark.parametrize("level, alone", [("amarillo", True), ("naranja", True), ("rojo", False)])
def test_a_row_of_a_lower_level_does_not_back_a_red_of_the_maps(dec_items, level, alone):  # noqa: F811
    """«Costa norte», amarilla, no dice el nivel de Piura, pero sí que no es rojo: la capa roja sigue en un solo canal."""
    row = _listed(level, "Precipitaciones en la costa norte", _deps("14", "20", "24"))
    ev = _event(_news([dec_items[RAIN_24H], row]), RAIN_24H)
    assert ev["single"] == (f"leído solo en {IN_MAPS}" if alone else "")


def test_maps_that_reach_a_place_tomorrow_do_not_back_its_red_of_today():
    """La fila dice rojo en Lima desde hoy; los mapas de otra fila llegan a Lima mañana: hoy no la llevan, ni la anuncian."""
    red = _listed("rojo", "Lluvias extremas en Lima y Callao", _deps("15"))
    other = {**_listed("rojo", "Precipitaciones en la costa"), "id": "alert-otra", "detail": {"zones": [
        _zone("1", {"3": ["240101"]}, TODAY), _zone("1", {"3": ["150101", "240101"]}, map=2, **TOMORROW)]}}
    other["aviso"] = {**other["aviso"], "num": 541}
    assert _event(_news([red, other]), "alert-fila")["single"] == f"leído solo en {IN_TABLE}"
    other["detail"] = _maps("1")
    assert _event(_news([red, other]), "alert-fila")["single"] == ""


def test_a_message_that_cites_a_yellow_warning_does_not_back_a_red_of_the_table():
    """El COEN cita otro aviso, amarillo en sus mapas, y no dice ningún nivel: no anuncia el rojo de la fila."""
    red = _listed("rojo", "Lluvias extremas en Lima y Callao", _deps("15"))
    cites = _coen(severity=None, detail=_maps("1", {"1": ["150101"]}))
    assert _event(_news([red, cites]), "alert-fila")["single"] == f"leído solo en {IN_TABLE}"
    assert _event(_news([red, _coen(severity=None)]), "alert-fila")["single"] == ""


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


def test_a_past_mark_stays_when_the_backing_is_for_another_place():
    """Ayer: «lluvias intensas en Lima (leído solo en su Telegram)». Hoy salen los mapas, con rojo solo en Tumbes."""
    msg = _title("lluvias extremas en Lima", "15")
    first = _news([msg])
    (was,) = _new_warnings(first["changes"]).values()
    (now,) = _new_warnings(_yesterday(first, [{**msg, "severity": FROM_MAPS, "detail": {"zones": [_zone("1", {"3": ["240101"]})]}}])).values()
    assert "(leído solo en su Telegram)" in was["text"] and now == was


def test_a_past_mark_stays_when_a_true_message_takes_its_number():
    """El de ayer agregaba huaicos; el de hoy, con el mismo número, dice solo las lluvias que también dan los mapas."""
    cites = {"aviso": {"num": 533, "year": 2026, "cancelled": False}, "detail": _maps("1")}
    first = _news([_title("lluvias extremas y huaicos en Lima", "15", hazards=["lluvias", "huaico"], **cites)])
    (was,) = _new_warnings(first["changes"]).values()
    later = _yesterday(first, [_title("lluvias extremas en Lima", "15", **cites)])
    assert "huaicos" in was["text"] and list(_new_warnings(later).values()) == [was]


def test_a_past_mark_does_not_get_worse_when_the_second_channel_expires():
    """Decía que se leyó en dos canales, sin su nivel. Uno terminó: «leído solo en el Telegram» sería falso."""
    row = _row("Lluvias extremas en Tumbes")
    before = copy.deepcopy(_news([_fake_telegram(row)]))
    before["state"]["deps"]["15"] = 1
    coen = {**_fake_telegram(row), "id": "alert-coen", "source": "news-indeci-coen-boletines", "institution": "INDECI"}
    first = B.build(_feed([_fake_telegram(row), coen]), {}, None, DEC, before)
    was = [c for c in first["changes"] if c.get("single")]
    assert was and all("pero no su nivel ahí" in c["text"] for c in was)
    assert [c for c in _yesterday(first, [_fake_telegram(row)]) if c.get("single")] == was


def _rise(first, items):
    """La línea de Lima que sube en la edición ``first``, como la guarda la siguiente con ``items``."""
    return next(c for c in _yesterday(first, items) if c["rule"] == "departamento-sube" and c["dep"] == "15")


def _lima_rose(*items):
    """La edición en que Lima sube a rojo por avisos que ya estaban."""
    before = copy.deepcopy(_news(items))
    before["state"]["deps"]["15"] = 1
    return B.build(_feed(items), {}, None, DEC, before)


def test_a_past_rise_keeps_its_channel_when_another_one_replaces_it():
    """Subió por Telegram; hoy el rojo lo trae solo el COEN. Son dos, uno cada día: lo que se dijo ayer no cambia de canal."""
    first = _lima_rose(_fake_telegram(valid=FULL))
    now = _rise(first, [_coen()])
    assert f"(leído solo en {IN_TELEGRAM})" in now["text"]
    assert "leído" not in _rise(first, [_fake_telegram(valid=FULL), _coen()])["text"]


def test_a_past_rise_read_in_two_channels_does_not_become_read_in_one():
    """Dos canales llevaban el aviso sin su nivel ahí; hoy cada uno trae solo un aviso distinto."""
    row = _row("Lluvias extremas en Tumbes")
    first = _lima_rose(_fake_telegram(row), _coen(**{k: _fake_telegram(row)[k] for k in ("aviso", "severity")}))
    now = _rise(first, [_fake_telegram(valid=FULL), _coen(hazards=["huaico"])])
    assert f"(leído en {IN_TELEGRAM} y {IN_PORTAL}, pero no su nivel ahí)" in now["text"]


def test_a_past_mark_stays_when_the_place_that_was_alone_is_gone():
    """Telegram ponía Lima y Piura, y el COEN solo Piura. Hoy el mensaje ya no pone Lima: nadie la respaldó."""
    first = _news([_title("lluvias extremas en Lima y Piura", "15", "20"), _coen(geo=_deps("20"))])
    was = _new_warnings(first["changes"])["alert-falso"]
    now = _new_warnings(_yesterday(first, [_title("lluvias extremas en Piura", "20"), _coen(geo=_deps("20"))]))["alert-falso"]
    assert "(en Lima, leído solo en su Telegram)" in was["text"] and now == was


def test_a_past_mark_stays_when_the_dates_that_were_backed_are_shorter():
    """Decía «hasta el 20 de enero»; hoy el mensaje dice hasta el 26, como el COEN: lo que se dijo ayer no lo respaldó nadie."""
    first = _news([_title("lluvias extremas en Lima", "15") | {"valid": DATES["tres semanas"]}, _coen()])
    was = _new_warnings(first["changes"])["alert-falso"]
    now = _new_warnings(_yesterday(first, [_title("lluvias extremas en Lima", "15"), _coen()]))["alert-falso"]
    assert "leído solo en su Telegram" in was["text"] and now == was


def test_a_past_mark_stays_when_the_warning_now_starts_later():
    """Decía «desde el 25»; hoy el mensaje y el COEN dicen desde el 26: del 25 no habló nadie más."""
    early, late = ({"from": f"2026-12-{day}T05:00:00Z", "until": FULL["until"]} for day in ("25", "26"))
    first = _news([_title("lluvias extremas en Lima", "15") | {"valid": early}])
    was = _new_warnings(first["changes"])["alert-falso"]
    now = _new_warnings(_yesterday(first, [_title("lluvias extremas en Lima", "15") | {"valid": late}, _coen(valid=late)]))["alert-falso"]
    assert "desde vie 25 dic" in was["text"] and now == was


SAID = {"what": ["lluvias intensas"], "from": None, "until": None, "hazards": ["lluvias intensas"], "of": 1}


@pytest.mark.parametrize("broken", [None, {}, [], "x", {"loose": None}, {"what": [], "loose": {"15": 3}}, {"sure": None, "loose": {}}, {"sure": [], "loose": {"alert-falso": {}}},
                                    {"sure": [], "loose": {"alert-falso": {**SAID, "loose": {}}}}, {"sure": [], "loose": {"alert-falso": {**SAID, "loose": {"15": []}}}},
                                    {"sure": [], "loose": {"alert-ido": {**SAID, "loose": {}}}}, {**SAID, "loose": {}}, {**SAID, "loose": {"15": []}}])
def test_a_broken_past_proof_does_not_stop_todays_edition(broken):
    first = _lima_rose(_fake_telegram(valid=FULL))
    new = copy.deepcopy(_news([_fake_telegram(valid=FULL)]))
    for doc in (first, new):
        for c in doc["changes"]:
            c["proof"] = broken
        said = [c["text"] for c in doc["changes"]]
        assert [c["text"] for c in _yesterday(doc, [_fake_telegram(valid=FULL), _coen()])] == said


def test_a_past_change_without_its_rule_does_not_stop_todays_edition():
    first = _lima_rose(_fake_telegram(valid=FULL))
    first["changes"] = [{"text": "Un cambio sin regla."}, *first["changes"]]
    assert "sin regla" not in B.build(_feed([_fake_telegram(valid=FULL)]), {}, None, DEC, first)["email"]["text"]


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
    assert "leído solo" not in now["text"] and "pero no su nivel ahí" in now["text"] and now["text"].endswith(f"a rojo{now['why']}.")


def test_the_real_warnings_of_five_days_keep_their_marks(dec_items):  # noqa: F811
    """Los avisos reales, cada tres horas del 22 al 26 de diciembre: 461 lecturas de naranjas y rojos, 137 con la marca. La
    versión anterior de la regla da las mismas, una por una (docs/TRADEOFFS.md, T46): cambió lo que un mensaje agrega, no lo real."""
    hours = [datetime(2026, 12, 22, tzinfo=timezone.utc) + timedelta(hours=h) for h in range(0, 24 * 5, 3)]
    real = [e for now in hours for e in _marked_events(_feed(dec_items.values()), now)]
    assert all(e["single"] or len(e["channels"]) >= 2 for e in real)
    assert (len(real), sum(1 for e in real if e["single"])) == (461, 137)


def test_the_real_warnings_of_november_keep_their_marks():
    """El otro feed real del repositorio, que la regla no se hizo mirando: 178 lecturas del 8 al 12 de noviembre, 76 con la marca. Que
    «en este momento llueve en Canta» contara como un segundo canal cambiaba 18."""
    items = json.loads((FIX / "feed-alertas-2026-11-10.json").read_text(encoding="utf-8"))["groups"][0]["items"]
    hours = [datetime(2026, 11, 8, tzinfo=timezone.utc) + timedelta(hours=h) for h in range(0, 24 * 5, 3)]
    real = [e["single"] for now in hours for e in _marked_events(_feed(items), now)]
    assert (len(real), sum(map(bool, real)), sum("no su nivel" in x for x in real)) == (178, 76, 0)
