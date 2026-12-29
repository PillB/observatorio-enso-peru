"""El nivel es el del lugar y el del momento, en todas las partes del boletín y del mapa.

La vuelta de pruebas del 25 de diciembre de 2026 encontró el mismo error en ocho sitios: usar el nivel más alto de un
aviso, que puede ser el de otro departamento o el de otro día, como el nivel de un lugar. Con el aviso real N° 533 del
SENAMHI (rojo en cinco departamentos el 24, en tres el 25 y en dos el 26) la línea de tiempo pintaba de rojo
diecinueve y «hasta cuándo» era el fin de todo el aviso. Aquí el nivel esperado se cuenta aparte, leyendo las zonas distrito por distrito, sin usar ``zonas`` ni
``plazos``, y se compara en cada instante en que algo cambia."""

from __future__ import annotations

import copy
import json
import re
import subprocess
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

from enso import boletin as B
from enso import hazardparse, plazos, senamhi_idesep

HERE = Path(__file__).parent
AVISOS = json.loads((HERE / "fixtures" / "alertas-mapa" / "avisos-rojos-2026-12-24.json").read_text(encoding="utf-8"))
#: La edición N° 87: jueves 24 a las 22:29 de Lima, noventa minutos antes de que cambien los niveles.
CORTE = datetime(2026, 12, 25, 3, 29, 16, tzinfo=timezone.utc)
MEDIANOCHE = datetime(2026, 12, 25, 5, 0, tzinfo=timezone.utc)
AVISO = "senamhi-aviso-2026-533"


def _feed(items: list[dict]) -> dict:
    return {"groups": [{"id": "alertas", "items": copy.deepcopy(items)}]}


def _utc(s: str) -> datetime:
    return datetime.fromisoformat(s.replace("Z", "+00:00"))


def _expected(items: list[dict], t: datetime) -> dict[str, int]:
    """El nivel de cada departamento a la hora ``t``, contado a mano: por zonas, el más alto de sus distritos en los días
    que corren; sin zonas, el del aviso si rige."""
    best: dict[str, int] = {}
    for it in (i for i in items if t <= _end(i)):
        # La estación de un río trae en «zones» nombres de lugares, no días con niveles.
        zones = [z for z in (it.get("detail") or {}).get("zones") or [] if isinstance(z, dict)]
        for dep, rank in _by_zones(zones, t) if zones else _whole(it):
            best[dep] = max(best.get(dep, 0), rank)
    return best


def _by_zones(zones: list[dict], t: datetime) -> list[tuple[str, int]]:
    today = [z["levels"] for z in zones if _utc(z["from"]) <= t <= _utc(z["until"])]
    return [(d[:2], int(rank)) for levels in today for rank, districts in levels.items() for d in districts]


def _whole(it: dict) -> list[tuple[str, int]]:
    return [(p["code"][:2], it["severity"]["rank"]) for p in it["geo"]["places"]]


def _end(it: dict) -> datetime:
    until = (it.get("valid") or {}).get("until")
    return _utc(until) if until else _utc(it["date"]) + timedelta(hours=it.get("currentHours") or 24)


@pytest.fixture(scope="module")
def doc():
    return B.build(_feed(AVISOS), None, None, CORTE)


def _by_code(doc: dict) -> dict[str, dict]:
    return {s["code"]: s for s in doc["segments"]}


def _at(doc: dict, when: datetime) -> list[dict]:
    """Los departamentos a la hora ``when`` según el corte y sus momentos (lo que hace ``alMomento`` de boletin.js)."""
    past = [m for m in doc["moments"] if _utc(m["at"]) <= when]
    over = {s["code"]: s for s in past[-1]["segments"]} if past else {}
    return [{**s, **over.get(s["code"], {})} for s in doc["segments"]]


def test_the_real_warning_is_red_in_five_departments_then_three_then_two():
    """Lo que dice el SENAMHI, contado de sus zonas: la base de las demás comparaciones."""
    red = lambda t: _red(_expected(AVISOS[:1], t))  # noqa: E731
    assert red(CORTE) == ["06", "13", "14", "20", "24"]
    assert red(MEDIANOCHE) == ["14", "20", "24"]
    assert red(MEDIANOCHE + timedelta(days=1)) == ["20", "24"]


def _rated(rows: list[dict]) -> dict[str, int]:
    return {s["code"]: s["rank"] for s in rows if s["rank"] > 0}


def _red(ranks: dict[str, int]) -> list[str]:
    return sorted(d for d, r in ranks.items() if r == 3)


def test_every_part_of_the_bulletin_gives_each_department_its_own_level(doc):
    want = _expected(AVISOS, CORTE)
    assert _rated(doc["segments"]) == want
    now = next(w for w in doc["timeline"] if w["id"] == "ahora")
    assert _rated(now["deps"]) == want and len(now["deps"]) == len(want)
    assert [doc["counts"][k] for k in ("rojo", "naranja", "amarillo")] == [list(want.values()).count(r) for r in (3, 2, 1)]


def test_the_first_warning_of_a_row_is_the_one_that_gives_the_colour(doc):
    for s in doc["segments"]:
        # El primer aviso de la fila es el que da el color, con el nivel que tiene aquí.
        assert s["eventRanks"] == sorted(s["eventRanks"], reverse=True) and len(s["eventRanks"]) == len(s["events"])
        assert (s["eventRanks"] or [-1])[0] == s["rank"]


def test_each_window_has_the_highest_level_of_its_hours(doc):
    """Contra el nivel de cada media hora del plazo, contado de las zonas."""
    spans = {"24h": (0, 24), "72h": (24, 72)}
    for w in doc["timeline"]:
        if w["id"] not in spans:
            continue
        a, b = spans[w["id"]]
        best: dict[str, int] = {}
        for k in range(1, (b - a) * 2 + 1):
            for d, r in _expected(AVISOS[:1], CORTE + timedelta(hours=a, minutes=30 * k)).items():
                best[d] = max(best.get(d, 0), r)
        assert {d["code"]: d["rank"] for d in w["deps"]} == best, w["id"]


def test_a_warning_without_zones_has_its_level_in_every_window_it_touches():
    """Sintético. Lima: naranja de hoy hasta dentro de 30 horas, amarillo a la vez y rojo desde dentro de 80. Piura: un
    río en rojo sin fecha de fin, que solo cuenta ahora, y uno que empieza en 30 horas y tampoco dice cuándo termina."""
    at = lambda h: h if h is None else (CORTE + timedelta(hours=h)).isoformat()  # noqa: E731
    ev = lambda dep, rank, a, b: {"deps": [dep], "rank": rank, "from": at(a), "until": at(b), "zoneDays": [],  # noqa: E731
                                  "phase": "proxima" if (a or 0) > 0 else "vigente"}
    got = B.timeline([ev("15", 2, -5, 30), ev("15", 1, -5, 30), ev("15", 3, 80, 90),
                      ev("20", 3, None, None), ev("20", 1, 30, None)], CORTE)
    assert {w["id"]: {d["code"]: d["rank"] for d in w["deps"]} for w in got} == {
        "ahora": {"15": 2, "20": 3}, "24h": {"15": 2}, "72h": {"15": 2, "20": 1}, "despues": {"15": 3}}


def test_the_hours_at_which_something_changes():
    """El inicio, el segundo siguiente al fin y nada más allá del plazo pedido."""
    at = lambda h: CORTE + timedelta(hours=h)  # noqa: E731
    items = [{"valid": {"from": at(5).isoformat(), "until": at(10).isoformat()}}, {"valid": {"from": at(-5).isoformat(), "until": at(80).isoformat()}}]
    assert plazos.transitions(items, CORTE, 72) == [at(5), at(10) + timedelta(seconds=1)]


def test_until_is_the_end_of_that_level_in_that_department():
    """Un minuto antes de «hasta» el departamento sigue en su nivel; un minuto después, ya no."""
    items = AVISOS[:1]
    doc = B.build(_feed(items), None, None, CORTE)
    rated = [s for s in doc["segments"] if s["rank"] > 0]
    assert len(rated) == 19
    for s in rated:
        end = _utc(s["until"])
        assert _expected(items, end - timedelta(minutes=1)).get(s["code"]) == s["rank"], s["name"]
        assert _expected(items, end + timedelta(minutes=1)).get(s["code"], 0) != s["rank"], s["name"]
    # El caso que se publicó mal: Cajamarca era roja hasta el 24, y el boletín decía «hasta sáb 26 dic, 23:59».
    assert B.when(_by_code(doc)["06"]["until"]) == "jue 24 dic, 23:59"
    assert B.when(_by_code(doc)["14"]["until"]) == "vie 25 dic, 23:59"
    assert B.when(_by_code(doc)["24"]["until"]) == "sáb 26 dic, 23:59"


def test_no_end_is_given_when_one_warning_of_that_level_does_not_say_when_it_ends(doc):
    """El río Chira está en rojo sin fecha de fin: Piura no se da por terminada con el fin del aviso de lluvias."""
    chira = next(i for i in AVISOS if i["kind"] == "en-curso")
    assert chira["severity"]["rank"] == 3 and not (chira.get("valid") or {}).get("until")
    assert _by_code(doc)["20"]["until"] is None and "hasta" not in B._when_seg(_by_code(doc)["20"])


def test_a_warning_whose_map_days_are_over_gives_no_level_to_any_place():
    """Los mapas dan nivel solo al 24 (rojo en Piura, amarillo en Lima) y la vigencia sigue hasta el 26: el 25 no hay
    zona de aviso en ninguno. El boletín y el mapa pintaban Lima de rojo, el nivel de otro lugar y de otro día."""
    it = {**AVISOS[0], "geo": {"places": [{"code": c, "level": "departamento"} for c in ("15", "20")]},
          "detail": {"zones": [{"from": "2026-12-24T05:00:00Z", "until": "2026-12-25T04:59:59Z",
                                "levels": {"3": ["200101"], "1": ["150101"]}}]}}
    level = lambda d: {s["code"]: s["rank"] for s in d["segments"] if s["code"] in ("15", "20")}  # noqa: E731
    doc, after = (B.build(_feed([it]), None, None, t) for t in (CORTE, MEDIANOCHE))
    assert level(doc) == {"20": 3, "15": 1} and level(after) == {"20": 0, "15": 0}
    assert (after["events"][0]["rank"], after["events"][0]["level"]) == (0, "Sin nivel")
    assert doc["moments"][0]["counts"]["rojo"] == 0


def test_the_level_of_a_warning_falls_only_if_its_maps_had_given_it():
    """Rojo el 24 y naranja el 25: desde el 25 el aviso es naranja. Pero si la institución dice «rojo» y ninguno de sus
    mapas lo da ningún día, no bajó nada: queda su palabra, y cada departamento, con el nivel de su zona."""
    def built(first: str, now: datetime) -> tuple[int, int]:
        day = lambda d, r: {"from": f"2026-12-{d}T05:00:00Z", "until": f"2026-12-{d + 1}T04:59:59Z", "levels": {r: ["200101"]}}  # noqa: E731
        it = {**AVISOS[0], "geo": {"places": [{"code": "20", "level": "departamento"}]},
              "detail": {"zones": [day(24, first), day(25, "2")]}}
        doc = B.build(_feed([it]), None, None, now)
        return doc["events"][0]["rank"], _by_code(doc)["20"]["rank"]

    assert (built("3", CORTE), built("3", MEDIANOCHE)) == ((3, 3), (2, 2))
    assert (built("2", CORTE), built("2", MEDIANOCHE)) == ((3, 2), (3, 2))


def test_moments_give_at_each_hour_what_a_new_edition_would_give(doc):
    """La edición de las 23:37 ya trae los niveles de después de medianoche: en cada momento, lo mismo que armaría una
    edición nueva a esa hora. Donde ya no queda ningún aviso se guarda lo último, marcado como vencido."""
    ats = [m["at"] for m in doc["moments"]]
    assert _utc(ats[0]) == MEDIANOCHE and ats == sorted(ats)
    for m, late in ((m, late) for m in doc["moments"] for late in (0, 7)):
        _same_as_a_new_edition(m, _at(doc, _utc(m["at"]) + timedelta(minutes=late)), _utc(m["at"]) + timedelta(minutes=late))


def _same_as_a_new_edition(m: dict, rows: list[dict], t: datetime):
    want = _expected(AVISOS, t)
    live = [s for s in rows if not s.get("ended")]
    assert _rated(live) == want, t
    assert (m["counts"]["rojo"], m["counts"]["vencidos"]) == (len(_red(want)), len(rows) - len(live))
    fresh = B.build(_feed(AVISOS), None, None, t)
    assert m["timeline"] == fresh["timeline"]
    # Los que siguen con avisos van primero, en el mismo orden y con lo mismo que en una edición nueva.
    order = sorted(rows, key=lambda s: s["position"])
    assert [s["position"] for s in order] == list(range(1, 26))
    assert _written(order[:len(want)]) == _written(fresh["segments"][:len(want)]), t


def _written(rows: list[dict]) -> list[list]:
    return [[s[k] for k in ("code", "since", "until", "events", "eventRanks", "places")] for s in rows]


def _made(num: int, dep: str, rank: int, hours: int, days: list[dict] | None = None) -> dict:
    """Un aviso sintético del SENAMHI, vigente desde ayer y por ``hours`` horas más; ``days``: sus días por zonas."""
    v = {"from": (CORTE - timedelta(hours=20)).isoformat(), "until": (CORTE + timedelta(hours=hours)).isoformat()}
    return {**AVISOS[0], "id": f"sintetico-{num}", "aviso": {"num": num, "year": 2026}, "valid": v, "severity": {**AVISOS[0]["severity"], "rank": rank}, "geo": {"places": [{"code": dep, "level": "departamento"}]},
            "detail": {"zones": [{**v, **z} for z in days or []]}}


def test_a_live_yellow_goes_before_a_red_that_ended():
    """Sintético: el rojo de Piura termina en 10 horas y el amarillo de Lima sigue. Después, Lima va primero."""
    doc = B.build(_feed([_made(901, "20", 3, 10), _made(902, "15", 1, 40)]), None, None, CORTE)
    order = lambda t: [s["code"] for s in sorted(_at(doc, t), key=lambda s: s["position"])][:2]  # noqa: E731
    assert (order(CORTE), order(CORTE + timedelta(hours=11))) == (["20", "15"], ["15", "20"])


def test_the_warnings_of_a_row_go_by_their_level_there():
    """Sintético: uno rojo en Piura y amarillo en Lima, y otro naranja en Lima. En la fila de Lima va primero el naranja."""
    doc = B.build(_feed([_made(901, "20", 3, 30, [{"levels": {"3": ["200101"], "1": ["150101"]}}]), _made(902, "15", 2, 30)]), None, None, CORTE)
    lima = _by_code(doc)["15"]
    assert (lima["events"], lima["eventRanks"]) == (["senamhi-aviso-2026-902", "senamhi-aviso-2026-901"], [2, 1])


def test_a_red_that_comes_back_ends_when_the_second_one_ends():
    """Sintético: rojo el 24, naranja el 25 y rojo el 26. El 26, el boletín del 24 dice hasta el fin del 26."""
    day = lambda d, r: {"from": f"2026-12-{d}T05:00:00Z", "until": f"2026-12-{d + 1}T04:59:59Z", "levels": {r: ["200101"]}}  # noqa: E731
    doc = B.build(_feed([_made(901, "20", 3, 49, [day(24, "3"), day(25, "2"), day(26, "3")])]), None, None, CORTE)
    ends = [next(s for s in _at(doc, MEDIANOCHE + timedelta(days=d)) if s["code"] == "20") for d in (0, 1)]
    assert [(s["label"], B.when(s["until"])) for s in ends] == [("Naranja", "vie 25 dic, 23:59"), ("Rojo", "sáb 26 dic, 23:59")]


def test_no_text_says_there_are_no_warnings_when_nobody_looked_again(doc):
    """Con todos los avisos vencidos y sin una edición nueva, el Boletín no puede decir «ningún departamento tiene
    avisos» ni «ninguna institución tiene hoy un aviso»: lo que sabe es que falta la próxima actualización."""
    last = doc["moments"][-1]
    n = last["counts"]["vencidos"]
    assert n == sum(s["rank"] >= 0 for s in doc["segments"]) and not last["timeline"][0]["deps"]
    news = next(x for x in last["headline"] if x["id"] == "avisos")["text"]
    for text in (last["summary"], news, last["whatsapp"]):
        assert f"En {n} departamentos los avisos de esta edición ya vencieron" in text and "ning" not in text.lower(), text


def test_a_moment_with_some_warnings_ended_says_both_things(doc):
    part = next(m for m in doc["moments"] if m["counts"]["vencidos"] and m["counts"]["rojo"])
    assert re.match(r"\d+ departamentos? en rojo.* En \d+ departamentos más los avisos de esta edición ya vencieron", part["summary"])
    # En el corte no venció ninguno; y sin avisos, con las fuentes leídas, sí se dice que no hay.
    assert "vencieron" not in doc["summary"] + doc["whatsapp"]
    assert "Ningún departamento tiene avisos" in B.build(_feed([]), None, None, CORTE)["summary"]


def test_after_midnight_the_shared_text_has_the_new_levels(doc):
    after = {s["code"]: s["label"] for s in _at(doc, MEDIANOCHE)}
    assert (after["06"], after["14"]) == ("Naranja", "Rojo")
    assert "5 en rojo" in doc["whatsapp"] and "3 en rojo" in doc["moments"][0]["whatsapp"]
    assert doc["summary"].startswith("5 departamentos en rojo, 8 en naranja y 6 en amarillo con avisos oficiales por lluvias intensas")
    assert "inundaciones" in doc["summary"]


def test_a_department_whose_warnings_all_ended_is_not_shown_as_safe(doc):
    """Vencido el último aviso y sin una edición nueva nadie sabe si salió otro: no pasa a verde «sin avisos»."""
    was = [s["code"] for s in doc["segments"] if s["rank"] >= 0]
    last = sorted(_at(doc, CORTE + timedelta(hours=71, minutes=59)), key=lambda s: s["position"])
    # Van después de los que tienen avisos (a esa hora, ninguno) y antes de los que no tenían.
    state = [(bool(s.get("ended")), s["rank"] >= 0) for s in last]
    assert state == [(True, True)] * len(was) + [(False, False)] * (len(B.DEP_NAMES) - len(was)) and was
    assert sorted(s["code"] for s in last[:len(was)]) == sorted(was)


def test_a_drawn_warning_covers_only_the_districts_of_its_drawing():
    """Un aviso de una capa con su dibujo (24 horas) cubre lo que el dibujo toca, no todo el departamento que nombra."""
    ring = [[-80.2, -6.2], [-79.6, -6.2], [-79.6, -5.8], [-80.2, -5.8], [-80.2, -6.2]]
    v = {"from": "2026-12-24T17:00:00Z", "until": "2026-12-25T17:00:00Z"}
    a = {"kind": "pronostico", "phaseAtPublication": "vigente", "severity": {"rank": 3}, "valid": v,
         "geo": {"places": [{"code": "14", "level": "departamento"}]}, "detail": {"shapes": [{"rings": [ring]}]}}
    past = {**copy.deepcopy(a), "phaseAtPublication": "vencida"}
    assert senamhi_idesep.drawn_zones([a, past]) == 1 and "zones" not in past["detail"]
    zone = a["detail"]["zones"][0]
    assert (zone["from"], zone["until"]) == (v["from"], v["until"]) and list(zone["levels"]) == ["3"]
    # Olmos (140307) está bajo el dibujo; Chiclayo (140101), a 60 km al sur, no.
    assert "140307" in zone["levels"]["3"] and "140101" not in zone["levels"]["3"]
    assert senamhi_idesep.drawn_zones([a]) == 0  # ya tiene zonas


def _count(a: dict, deps: tuple[str, ...]) -> list[int]:
    """Cuántos distritos de cada departamento quedan en las zonas en rojo de un aviso dibujado."""
    red = a["detail"]["zones"][0]["levels"]["3"]
    return [sum(c.startswith(d) for c in red) for d in deps]


def test_a_named_department_never_drops_out_of_a_drawn_warning():
    """La capa real de peligro de incendios nombra cinco departamentos con peligro extremo. El dibujo no llega al 5 % de
    ningún distrito de Ica (11) ni de Tacna (23): al tomar los distritos del dibujo, los dos se quedaban sin aviso."""
    it = hazardparse.parse_arcgis((HERE / "fixtures" / "sources" / "news-senamhi-incendios.json").read_bytes(), "https://x.pe/").items[0]
    a = _drawn(it["ubigeo"], it["shapes"])
    assert "extremo" in it["title"] and sorted(it["ubigeo"]) == ["04", "11", "15", "18", "23"]
    assert {c[:2] for c in senamhi_idesep._layer_levels([a])} == {"04", "15", "18"}
    senamhi_idesep.drawn_zones([a])
    # Con los distritos que el dibujo toca, no con el departamento entero.
    assert 0 not in _count(a, ("04", "15", "18")) and _count(a, ("11", "23")) == [1, 1]


def test_a_named_department_that_the_drawing_does_not_touch_stays_whole():
    """Sintético: el aviso nombra Tumbes y su dibujo está en Lambayeque. Tumbes queda con sus 13 distritos, como sin zonas."""
    ring = [[-80.2, -6.2], [-79.6, -6.2], [-79.6, -5.8], [-80.2, -5.8], [-80.2, -6.2]]
    far = _drawn(["14", "24"], [{"rings": [ring]}])
    senamhi_idesep.drawn_zones([far])
    assert _count(far, ("24", "10")) == [13, 0]


def _drawn(deps: list[str], shapes: list[dict]) -> dict:
    return {"kind": "pronostico", "phaseAtPublication": "vigente", "severity": {"rank": 3},
            "valid": {"from": "2026-12-24T17:00:00Z", "until": "2026-12-25T17:00:00Z"},
            "geo": {"places": [{"code": c, "level": "departamento"} for c in deps]}, "detail": {"shapes": shapes}}


@pytest.mark.parametrize("empty", [{}, {"2": []}])
def test_a_day_whose_map_covers_no_district_does_not_bring_back_yesterdays_level(empty):
    """Rojo el 24 en Piura; el mapa del 25 existe y no llega a cubrir ningún distrito. El 25 el aviso no da nivel a nadie:
    ni el Boletín ni la página vuelven al nivel del aviso entero en todos los departamentos que nombra."""
    day = lambda d, levels: {"from": f"2026-12-{d}T05:00:00Z", "until": f"2026-12-{d + 1}T04:59:59Z", "levels": levels}  # noqa: E731
    it = _made(901, "20", 3, 40, [day(24, {"3": ["200101"]}), day(25, empty)])
    assert plazos.days_over(it, MEDIANOCHE) and not plazos.days_over(it, CORTE)
    assert [_by_code(B.build(_feed([it]), None, None, t))["20"]["rank"] for t in (CORTE, MEDIANOCHE)] == [3, 0]
    js = "import('./public/assets/js/lib/zones.js').then(m => console.log(JSON.stringify(m.sinMapaHoy(%s, %d).severity)))"
    out = subprocess.run(["node", "-e", js % (json.dumps(it), MEDIANOCHE.timestamp() * 1000)], cwd=HERE.parents[1],
                         capture_output=True, text=True, timeout=60)
    assert out.stdout.strip() == "null", out.stderr


def _news(doc: dict) -> str:
    return next(x for x in doc["headline"] if x["id"] == "avisos")["text"]


def test_a_text_never_gives_a_warnings_level_to_a_place_that_does_not_have_it():
    """«Nuevo aviso (nivel 4): lluvias en Amazonas, Áncash y Apurímac»: eran los tres primeros por orden, y ninguno
    estaba en rojo. Los cinco en rojo del N° 533, cada grupo con el día en que su rojo termina, contados de las zonas."""
    before = B.build(_feed([]), None, None, CORTE - timedelta(hours=12))
    doc = B.build(_feed(AVISOS[:1]), None, None, CORTE, before)
    new = next(c["text"] for c in doc["changes"] if c["rule"] == "aviso-nuevo")
    want = ("en Cajamarca y La Libertad, hasta jue 24 dic, 23:59; en Lambayeque, hasta vie 25 dic, 23:59; "
            "en Piura y Tumbes, hasta sáb 26 dic, 23:59")
    assert want in new and want in _news(doc) and want in doc["whatsapp"]
    # Cada departamento en su grupo: el día que dice es el último en que las zonas lo tienen en rojo.
    for dep, end in (("06", 24), ("13", 24), ("14", 25), ("20", 26), ("24", 26)):
        noon = [d for d in (24, 25, 26) if _expected(AVISOS[:1], datetime(2026, 12, d, 17, tzinfo=timezone.utc)).get(dep) == 3]
        assert noon[-1] == end, dep


def test_a_level_that_the_maps_never_give_is_not_pinned_to_a_place():
    """Sintético: la institución dice rojo y sus mapas dan naranja en Piura. Y un aviso sin zonas, con todos sus lugares."""
    day = {"levels": {"2": ["200101"], "1": ["150101"]}}
    said = B.events(_feed([_made(901, "20", 3, 30, [day])]), CORTE)[0][0]
    assert said["rank"] == 3 and B.where_when(said, CORTE) == " en Piura, hasta sáb 26 dic, 04:29 (en sus mapas, naranja)"
    whole = {"deps": ["15", "20"], "rank": 3, "from": None, "until": None, "zoneDays": []}
    assert B.where_when(whole, CORTE) == " en Lima y Piura"
    assert B.where_when({**whole, "from": (CORTE + timedelta(hours=8)).isoformat()}, CORTE) == " en Lima y Piura, desde vie 25 dic, 06:29"


def test_the_shared_text_after_midnight_says_since_when_and_drops_what_no_longer_holds():
    """A las 00:00 el texto decía «Cajamarca sube a rojo» y debajo, con el título «Ahora», Cajamarca en naranja."""
    before = B.build(_feed([]), None, None, CORTE - timedelta(hours=12))
    doc = B.build(_feed(AVISOS), None, None, CORTE, before)
    first = doc["moments"][0]["whatsapp"]
    assert "*Qué cambió:*" in doc["whatsapp"] and "*Ahora:*" in doc["whatsapp"] and "Niveles desde" not in doc["whatsapp"]
    assert "Qué cambió" not in first and "*Ahora:*" not in first and "Cajamarca" not in first
    lines = first.split("\n")
    assert lines[lines.index("*Niveles desde el vie 25 dic, 00:00:*") + 1].startswith("Departamentos: 3 en rojo")


def test_the_counts_say_which_ones_have_not_started_and_the_text_says_what_is_coming():
    """Sintético: Lima amarillo hoy y rojo mañana; Tacna, nada hoy y rojo mañana. «2 en rojo» de hoy sería falso, y callar
    que Lima llega a rojo, también."""
    day = lambda d, levels: {"from": f"2026-12-{d}T05:00:00Z", "until": f"2026-12-{d + 1}T04:59:59Z", "levels": levels}  # noqa: E731
    doc = B.build(_feed([_made(901, "15", 3, 40, [day(24, {"1": ["150101"]}), day(25, {"3": ["150101", "230101"]})])]), None, None, CORTE)
    assert "Departamentos: 1 en rojo, 0 en naranja, 1 en amarillo (1 todavía no empieza)." in doc["whatsapp"]
    assert "Llega a rojo en los próximos días: Lima." in doc["whatsapp"] and "(1 todavía no empieza)." in doc["summary"]
    after = doc["moments"][0]
    assert "2 en rojo, 0 en naranja, 0 en amarillo." in after["whatsapp"] and "todavía" not in after["summary"] + after["whatsapp"]


def test_a_level_that_goes_on_the_next_day_ends_when_the_last_day_ends():
    day = lambda d, r: {"from": f"2026-12-{d}T05:00:00Z", "until": f"2026-12-{d + 1}T04:59:59Z", "deps": {"20": r}}  # noqa: E731
    ev = {"zoneDays": [day(24, 3), day(25, 3), day(26, 2), day(27, 3)], "rank": 3}
    now = datetime(2026, 12, 24, 12, tzinfo=timezone.utc)
    assert plazos.level_until(ev, "20", 3, now) == (True, _utc("2026-12-26T04:59:59Z"))
    assert plazos.level_until(ev, "20", 2, now) == (True, _utc("2026-12-27T04:59:59Z"))  # aún no empieza
    # Un rojo que ya terminó y vuelve: la fecha es la del que viene, no la del que pasó.
    assert plazos.level_until(ev, "20", 3, now + timedelta(days=2)) == (True, _utc("2026-12-28T04:59:59Z"))
    assert plazos.level_until(ev, "24", 3, now) == (False, None)
    assert plazos.level_until({"from": None, "until": None, "rank": 3}, "20", 3, now) == (False, None)


def _zoned_red(t: datetime) -> list[str]:
    """Los departamentos en rojo por un aviso por zonas, sin contar la estación de un río."""
    return _red(_expected([a for a in AVISOS if a["kind"] != "en-curso"], t))


def _sitio(tmp_path: Path, doc: dict, feed: dict, times: list[datetime]) -> list[dict]:
    """Lo que dan la página del Boletín y el mapa de alertas a cada hora (``js/nivel-del-lugar.mjs``)."""
    (tmp_path / "in.json").write_text(json.dumps({"doc": doc, "feed": feed, "times": [t.isoformat() for t in times]}), encoding="utf-8")
    r = subprocess.run(["node", str(HERE / "js" / "nivel-del-lugar.mjs"), str(tmp_path / "in.json")],
                       capture_output=True, text=True, timeout=120)
    assert r.returncode == 0, r.stderr[-2000:]
    return json.loads(r.stdout)


def test_site_and_map_agree_with_the_bulletin_at_every_moment(tmp_path, doc):
    """``alMomento`` (boletin.js) y el mapa de alertas (alertmap.js) dan a cada departamento el mismo nivel que esta
    cuenta, a cada hora: en la página, en el mapa, en los círculos de la versión B y en las cuencas."""
    times = [CORTE, *(_utc(m["at"]) for m in doc["moments"])]
    rows = _sitio(tmp_path, doc, _feed(AVISOS), times)
    assert len(rows) == len(times) >= 3
    for t, row in zip(times, rows):
        want = _expected(AVISOS, t)
        assert (row["boletin"], row["mapa"], row["circulos"]) == (want, want, want), t
        # Una cuenca no tiene un nivel mayor que el de sus distritos, y la roja tiene un distrito rojo.
        assert row["cuencas"] == row["distritosPorCuenca"], t
        # Versión B: el contorno no lleva color, pero cada departamento dice su nivel al lector de pantalla.
        assert (row["contornoConColor"], row["contornoDice"]) == (0, want), t
        # «Rojo» en el filtro: los departamentos, los círculos y las cuencas en rojo, y ninguno más.
        filtered = (row["filtroRojo"], row["circulosRojo"], row["cuencasRojo"])
        assert filtered == (_red(want), _zoned_red(t), _red(row["cuencas"])), t


def _day(d: int, levels: dict, **more) -> dict:
    return {"from": f"2026-12-{d}T05:00:00Z", "until": f"2026-12-{d + 1}T04:59:59Z", "levels": levels, **more}


def test_what_follows_the_level_of_today_is_said():
    """Sintético: rojo hoy y naranja mañana se leía «hasta jue 24 dic, 23:59», como si ahí terminara; y un rojo que vuelve
    dentro de dos días, igual. Si otro aviso continúa el mismo nivel, la fecha es la del último."""
    red, orange = {"3": ["200101"]}, {"2": ["200101"]}
    row = lambda *days: _by_code(B.build(_feed([_made(901 + i, "20", 3, 90, d) for i, d in enumerate(days)]), None, None, CORTE))["20"]  # noqa: E731
    said = lambda *days: B._when_seg(row(*days))  # noqa: E731
    assert said([_day(24, red), _day(25, orange)]) == "Ahora, hasta jue 24 dic, 23:59; después, naranja"
    assert said([_day(24, red), _day(25, orange), _day(26, red)]) == "Ahora, hasta jue 24 dic, 23:59; después, otra vez rojo"
    assert said([_day(24, red)], [_day(25, red)]) == "Ahora, hasta vie 25 dic, 23:59"
    # Si lo que viene es más alto, ya lo dicen las rayas y «llega a rojo»: no va dos veces.
    up = row([_day(24, orange), _day(25, red)])
    assert (up["rankLater"], up["rankThen"], up["labelThen"]) == (3, 0, None)
    # Y en la fila del texto para compartir, que no trae las rayas, se dice con la palabra; el naranja también.
    text = lambda *levels: B.build(_feed([_made(901, "20", 3, 90, [_day(24 + i, v) for i, v in enumerate(levels)])]), None, None, CORTE)["whatsapp"]  # noqa: E731
    assert "· ahora, hasta jue 24 dic, 23:59, luego naranja" in text({"1": ["200101"]}, orange)
    assert "Llega a naranja en los próximos días: Piura." in text({"1": ["200101"]}, orange)
    # Un aviso sin fecha de término: no se da una.
    open_end = {**_made(905, "20", 3, 90), "valid": {"from": "2026-12-24T05:00:00Z"}, "kind": "en-curso", "currentHours": 48, "date": CORTE.isoformat()}
    assert plazos.level_run([{"from": None, "until": None, "rank": 3, "phase": "vigente"}], "20", 3, CORTE) == (False, None, 0)
    assert "después" not in B._when_seg(_by_code(B.build(_feed([open_end]), None, None, CORTE))["20"])


def test_a_red_that_is_coming_is_never_told_as_going_down_or_as_calm():
    """Sintético: el rojo de Lima, anunciado para el 25 y el 26, tiene hoy amarillo. Decía «baja de rojo a amarillo» la
    víspera y el asunto del correo, «sin avisos rojos ni naranjas». Tampoco «amarillo hoy»: la edición de las 23:37 se
    lee en el resumen de las 07:00, con el rojo ya vigente."""
    red, yellow = {"3": ["150101"]}, {"1": ["150101"]}
    before = B.build(_feed([_made(901, "15", 3, 90, [_day(25, red)])]), None, None, CORTE - timedelta(hours=12))
    doc = B.build(_feed([_made(901, "15", 3, 90, [_day(24, yellow), _day(25, red)])]), None, None, CORTE, before)
    texts = " ".join(c["text"] for c in doc["changes"])
    assert "Lima: amarillo; llega a rojo desde vie 25 dic, 00:00." in texts and "baja" not in texts and "hoy" not in texts
    assert "1 llega a rojo en los próximos días" in B.subject(doc) and "sin avisos" not in B.subject(doc)
    assert "Llega a rojo en los próximos días: Lima." in doc["summary"]


def test_the_level_of_today_ends_where_a_higher_one_of_another_warning_starts():
    """El 27 de diciembre de 2026, Áncash tenía un amarillo hasta el lunes 28 a las 23:59 y el naranja de otro aviso desde ese lunes a
    las 00:00. El cambio decía «amarillo hasta lun 28 dic, 23:59; en los días siguientes llega a naranja», y la ficha, lo mismo."""
    yellow, orange = {"1": ["150101"]}, {"2": ["150101"]}
    long = _made(901, "15", 1, 90, [_day(24, yellow), _day(25, yellow), _day(26, yellow)])
    before = B.build(_feed([long, _made(903, "15", 3, -2)]), None, None, CORTE - timedelta(hours=12))
    doc = B.build(_feed([long, _made(902, "15", 2, 60, [_day(25, orange)])]), None, None, CORTE, before)
    lima = next(s for s in doc["segments"] if s["code"] == "15")
    assert (lima["label"], lima["labelLater"], lima["laterSince"], lima["until"]) == ("Amarillo", "Naranja", "2026-12-25T05:00:00+00:00", "2026-12-25T05:00:00+00:00")
    assert "Lima: amarillo; llega a naranja desde vie 25 dic, 00:00." in [c["text"] for c in doc["changes"]]
    # Desde las 00:00 del viernes manda el naranja, y después vuelve el amarillo.
    assert next(m for m in doc["moments"] if m["at"] == "2026-12-25T05:00:00+00:00")["segments"][0]["label"] == "Naranja"


def test_the_level_of_today_ends_at_the_first_higher_one_and_the_highest_is_announced():
    """Amarillo hoy, naranja el viernes y rojo el sábado, de tres avisos: «Ahora, hasta sáb 26» callaba el naranja del viernes."""
    zone = lambda rank, *days: [_day(d, {str(rank): ["150101"]}) for d in days]  # noqa: E731
    items = [_made(901, "15", 1, 90, zone(1, 24, 25, 26)), _made(902, "15", 2, 60, zone(2, 25)), _made(903, "15", 3, 90, zone(3, 26))]
    lima = _by_code(B.build(_feed(items), None, None, CORTE))["15"]
    assert (lima["until"], lima["laterSince"], lima["coming"]) == ("2026-12-25T05:00:00+00:00", "2026-12-26T05:00:00+00:00", "llega a rojo desde sáb 26 dic, 00:00")


def test_the_subject_says_the_red_that_is_coming_next_to_the_orange_of_today():
    red, yellow = {"3": ["150101"]}, {"1": ["150101"]}
    two = B.build(_feed([_made(901, "15", 3, 90, [_day(24, yellow), _day(25, red)]), _made(902, "20", 2, 30)]), None, None, CORTE)
    assert "0 en rojo, 1 en naranja; 1 llega a rojo en los próximos días · Piura naranja" in B.subject(two)


def test_a_moment_keeps_every_field_of_a_department(doc):
    """``coming`` y ``laterSince`` son nuevos: sin ellos en la lista, el sitio seguía diciendo a medianoche lo del corte."""
    fixed = {"code", "name", "scenario", "reports", "reportsOther", "reportsUndated", "reportTitles"}
    assert set(doc["segments"][0]) - fixed <= set(B._SEG_KEYS)


def test_a_department_without_warnings_has_nothing_coming(doc):
    """«Llega a sin avisos en los próximos días»: así salía cada uno en el archivo público."""
    assert {s["coming"] for s in doc["segments"] if s["rank"] < 0} == {None}


def test_a_level_in_force_does_not_say_when_it_started(doc):
    here = [s for s in doc["segments"] if s["rank"] >= 1 and s["now"] and not s["rankLater"]]
    assert here and {(s["since"], s["coming"]) for s in here} == {(None, None)}
    assert B._arrives(3, None) == "llega a rojo en los próximos días", "un aviso que no dice cuándo empieza"


def test_a_red_that_has_not_started_is_not_told_as_already_there():
    """Sintético: el amarillo de Lima ya terminó y su rojo empieza el 26. «Lima sube de amarillo a rojo» se leía como hoy."""
    red = {"3": ["150101"]}
    before = B.build(_feed([_made(902, "15", 1, -2), _made(901, "15", 3, 90, [_day(26, red)])]), None, None, CORTE - timedelta(hours=12))
    doc = B.build(_feed([_made(901, "15", 3, 90, [_day(26, red)])]), None, None, CORTE, before)
    texts = [c["text"] for c in doc["changes"]]
    assert any(t.startswith("Lima llega a rojo desde sáb 26 dic, 00:00: ") for t in texts), texts
    assert "1 en rojo, 0 en naranja (1 todavía no empieza) · Lima rojo desde sáb 26 dic, 00:00" in B.subject(doc)
    # Un aviso vigente sin nivel hoy, y uno rojo mañana: la frase de resumen dice los dos.
    both = B.build(_feed([_made(903, "15", 0, 30), _made(901, "15", 3, 90, [_day(25, red)])]), None, None, CORTE)
    assert "sin nivel para hoy. Llega a rojo en los próximos días: Lima." in both["summary"], both["summary"]


def test_a_calm_day_and_a_real_drop_are_still_told():
    calm = B.build(_feed([_made(901, "15", 1, 30)]), None, None, CORTE)
    assert B.subject(calm).endswith("sin avisos rojos ni naranjas") and "Llega" not in calm["summary"]
    # Si de verdad baja, lo dice.
    red_now = B.build(_feed([_made(901, "15", 3, 30)]), None, None, CORTE - timedelta(hours=2))
    down = B.build(_feed([_made(901, "15", 1, 30)]), None, None, CORTE, red_now)
    assert any("Lima baja de rojo a amarillo." in c["text"] for c in down["changes"])


def test_warnings_without_a_level_today_are_not_told_as_no_warnings():
    """«0 en rojo, 0 en naranja, 0 en amarillo» a secas se lee como que no hay avisos."""
    doc = B.build(_feed([_made(901, "15", 0, 30)]), None, None, CORTE)
    assert doc["counts"]["sinNivel"] == 1
    assert "0 en amarillo, 1 con avisos sin nivel." in doc["whatsapp"]
    assert "En 1 departamento hay avisos oficiales sin nivel para hoy." in doc["summary"]


def test_a_copy_without_maps_does_not_bring_yesterdays_red_back():
    """El N° 533 y la copia que difundió el INDECI, sin sus zonas: a las 00:00 del 25 el rojo de la copia, que es el del
    24, ponía de nuevo el nivel 4 en el aviso. Manda el que dice dónde y qué día, en cualquier orden."""
    copy_ = {**AVISOS[1], "detail": {}}
    saturday = datetime(2026, 12, 27, 12, tzinfo=timezone.utc)
    zones = [_day(24, {"3": ["200101"]}), _day(27, {"1": ["200101"]})]
    mine = {**AVISOS[0], "detail": {"zones": zones}, "valid": {**AVISOS[0]["valid"], "until": "2026-12-28T04:59:59Z"}}
    copy_ = {**copy_, "valid": mine["valid"], "geo": mine["geo"]}
    for items in ([mine, copy_], [copy_, mine]):
        evs = B.events(_feed(items), saturday)[0]
        assert [e["rank"] for e in evs] == [1], [e["key"] for e in evs]


def test_a_warning_whose_level_is_only_in_its_maps_goes_by_its_maps():
    """Un boletín del COEN con «Varios niveles» no trae uno propio: con zonas en rojo iba detrás de un amarillo, y su
    llegada se avisaba en el resumen del día siguiente."""
    varios = _made(901, "20", 0, 30, [{"levels": {"3": ["200101"]}}])
    doc = B.build(_feed([_made(902, "15", 1, 30), varios]), None, None, CORTE, B.build(_feed([]), None, None, CORTE - timedelta(hours=12)))
    assert "2026-901" in doc["events"][0]["key"]
    new = next(c for c in doc["changes"] if c["rule"] == "aviso-nuevo" and "2026-901" in c["key"])
    assert (new["tier"], new["rank"]) == ("inmediata", 3) and "(en sus mapas, rojo)" in new["text"]
    # También si el departamento ya estaba en rojo por otro aviso y no hay ningún «sube» que lo adelante.
    red = _made(903, "20", 3, 30)
    again = B.build(_feed([red, varios]), None, None, CORTE, B.build(_feed([red]), None, None, CORTE - timedelta(hours=2)))
    assert [c["tier"] for c in again["changes"] if c["rule"] == "aviso-nuevo"] == ["inmediata"]


def test_a_date_that_means_no_date_does_not_stop_the_bulletin():
    assert [plazos.moment(v) for v in ("9999-12-31T23:59:59Z", "0001-01-01T00:00:00Z", "x", None)] == [None] * 4
    odd = _made(901, "20", 3, 30, [{"levels": {"3": ["200101"]}, "until": "9999-12-31T23:59:59Z"}])
    odd["valid"] = {**odd["valid"], "until": "9999-12-31T23:59:59Z"}
    doc = B.build(_feed([odd, *AVISOS[:1]]), None, None, CORTE)
    assert _rated(doc["segments"])["24"] == 3
    # «Sin término» escrito como fecha: sigue vigente, también a los dos días de emitido, y no se le escribe un fin.
    old = {**_made(902, "15", 3, 30), "date": (CORTE - timedelta(hours=50)).isoformat()}
    old["valid"] = {**old["valid"], "until": "9999-12-31T00:00:00Z"}
    lima = _by_code(B.build(_feed([old]), None, None, CORTE))["15"]
    assert (lima["rank"], lima["until"], B._when_seg(lima)) == (3, None, "Ahora")


def test_a_level_in_force_without_a_known_end_does_not_take_the_end_of_the_next_one():
    t = lambda h: (CORTE + timedelta(hours=h)).isoformat()  # noqa: E731
    over, next_ = {"from": t(-9), "until": t(-1), "rank": 3}, {"from": t(40), "until": t(60), "rank": 3}
    assert plazos.level_run([over, next_], "20", 3, CORTE, running=True) == (False, None, 0)
    assert plazos.level_run([over, next_], "20", 3, CORTE) == (True, CORTE + timedelta(hours=60), 0)


def test_a_warning_with_no_end_date_is_never_given_one():
    """Un aviso «en curso» sin fin junto a otro que sí lo dice: el nivel sigue hasta que alguien lo termine. Y uno sin fin
    cuyos días de mapa ya pasaron no da su nivel a ningún lugar."""
    t = lambda h: (CORTE + timedelta(hours=h)).isoformat()  # noqa: E731
    ends, open_ = {"from": t(-5), "until": t(5), "rank": 3}, {"from": t(5), "until": None, "rank": 3}
    assert plazos.level_run([ends, open_], "20", 3, CORTE) == (False, None, 0)
    # El que empieza después de un hueco no alarga el de hoy: es lo que viene después.
    assert plazos.level_run([ends, {**open_, "from": t(9)}], "20", 3, CORTE) == (True, CORTE + timedelta(hours=5), 3)
    past = {"kind": "en-curso", "valid": {"from": t(-40)}, "detail": {"zones": [{"from": t(-40), "until": t(-20), "levels": {"3": ["200101"]}}]}}
    no_end = {"detail": {"zones": [{"from": t(-40), "levels": {"3": ["200101"]}}]}}
    assert [d["deps"] for d in plazos.zone_days(no_end, CORTE)] == [{"20": 3}] and not plazos.days_over(no_end, CORTE)
    assert plazos.days_over(past, CORTE) and not plazos.days_over(past, CORTE - timedelta(hours=30))


def _box(x: float, y: float, w: float) -> list[list[float]]:
    return [[x, y], [x + w, y], [x + w, y + w], [x, y + w], [x, y]]


def test_two_zones_that_overlap_do_not_erase_each_other_and_a_hole_stays_a_hole():
    from enso import zonas
    a, b, hole = _box(-78, -8, 2), _box(-77, -7.5, 2), _box(-77.5, -7.5, 0.5)
    assert zonas.covered([a, b]) == zonas.raster([a]) | zonas.raster([b])
    assert zonas.covered([hole, a]) == zonas.raster([a]) - zonas.raster([hole])
    assert zonas.covered([]) == set()
    # Un hueco que otra zona del mismo nivel cubre se pinta, y una isla dentro del hueco también.
    over, island = _box(-77.6, -7.6, 2), _box(-77.4, -7.4, 0.2)
    assert zonas.covered([a, over, hole]) == zonas.raster([a]) | zonas.raster([over])
    assert zonas.covered([a, hole, island]) == zonas.raster([a]) - zonas.raster([hole]) | zonas.raster([island])


def test_a_broken_drawing_leaves_the_other_warnings_with_theirs():
    from enso.observatory import EventLog, zone_levels
    good = {**AVISOS[0], "id": "bien", "phaseAtPublication": "vigente", "geo": {"places": [{"code": "10"}]},
            "detail": {"shapes": [{"rings": [_box(-77, -10, 1.5)]}]}}
    bad = {**good, "id": "roto", "detail": {"shapes": [{"rings": [[["x"], ["y"], ["z"]]]}]}}
    feed, log = _feed([bad, good]), EventLog()
    zone_levels(feed, None, log)
    items = feed["groups"][0]["items"]
    assert [bool(i["detail"].get("zones")) for i in items] == [False, True]
    # Una vez al leer su dibujo y otra al dárselo al boletín de corto plazo del COEN, que usa la misma capa.
    assert {e.code for e in log.events} == {"drawn-zones"}


def test_a_broken_layer_for_the_short_term_bulletins_does_not_stop_the_site(monkeypatch):
    from enso import observatory
    def broken(_items):
        raise TypeError("anillo")
    monkeypatch.setattr(senamhi_idesep, "short_term", broken)
    feed, log = _feed(AVISOS[:1]), observatory.EventLog()
    observatory.zone_levels(feed, None, log)
    assert [e.code for e in log.events] == ["drawn-zones"] and feed["groups"][0]["items"][0]["detail"]["zones"]
