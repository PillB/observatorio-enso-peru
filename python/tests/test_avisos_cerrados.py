"""Días de un aviso que el SENAMHI canceló o reemplazó por los de otro aviso (``pub`` de sus mapas: ``avisos_cerrados``).

La lista es la real del 27-12-2026 a las 21:00 (Lima), con los avisos 535 a 542. El 541, «(ACTUALIZACIÓN DEL AVISO 540)», reemplazó
los días 28 y 29 del 540, y su primer día siguió publicado: ``PUB`` y los niveles son los que el GeoServer daba el 28-12-2026.
El dibujo de los mapas de prueba es un cuadrado en Piura."""

from __future__ import annotations

import copy
import json
from dataclasses import replace
from datetime import datetime, timedelta, timezone

import pytest

from enso import avisos_cerrados as C
from enso import boletin as B
from enso import observatory as O
from enso import senamhi_api as A
from enso import senamhi_idesep as I
from enso import sourcefeed as SF
from enso.senamhi_avisos import Shape, Table
from test_avisos_directos import SENAMHI, _direct
from test_avisos_mapas import SQUARE, _maps, _Prev, _server

SUNDAY = datetime(2026, 12, 27, 23, tzinfo=timezone.utc)  # 27 de diciembre, 6 p. m. en Lima: el primer día del 540
MONDAY = SUNDAY + timedelta(hours=15)
#: Aviso → el ``pub`` y el nivel más alto de cada día, desde su primero.
REAL = {540: (27, [(3, 3), (5, 4), (5, 4)]), 541: (28, [(3, 4), (3, 4)])}
#: El GeoServer responde también los códigos que no conocemos y los que faltan.
OPEN = [1, 3, "3", 2, 6, None]
AREQUIPA = {"type": "Polygon", "coordinates": [[[-72.3, -16.6], [-71.3, -16.6], [-71.3, -15.6], [-72.3, -15.6], [-72.3, -16.6]]]}


def _table(*nums: int) -> Table:
    body = (SENAMHI / "servicio-avisos-20261228.json").read_bytes()
    return Table([a for a in A.parse([body]) if a.num in nums], "2026-12-28T02:00:18+00:00", body, Shape(form="api-peru"))


def _days(num: int, first: int, days: list[tuple], where: dict = SQUARE, **props) -> dict[str, dict]:
    """Los mapas del aviso, un día por cada (``pub``, nivel)."""
    out = _maps(num, first, len(days), **props)
    for data, (pub, level) in zip(out.values(), days):
        data["features"] = [{**data["features"][0], "geometry": where}]
        data["features"][0]["properties"].update(pub=pub, nivel=f"Nivel {level}")
    return out


def _540(*states) -> dict[str, dict]:
    """Los mapas del 540, en rojo, con el estado de cada día."""
    return _days(540, 27, [(pub, 4) for pub in states])


#: Un 541 con los mismos tres días, leído de sus mapas: reemplaza al 540.
NEW = _days(541, 27, [(3, 4)] * 3)


def _real() -> list[dict]:
    return [_days(n, *v) for n, v in REAL.items()]


def _painted(row: dict) -> list[int]:
    """Los días de diciembre que el aviso pinta en el mapa."""
    return [datetime.fromisoformat(z["from"]).day for z in (row.get("detail") or {}).get("zones") or []]


def _seen(rows: list[dict], now: datetime) -> dict[str, str]:
    """Aviso → cómo lo da el boletín."""
    return {e["key"][-3:]: e["phase"] for e in B.events({"groups": [{"id": "alertas", "items": copy.deepcopy(rows)}]}, now)[0]}


def _deps(rows: list[dict], now: datetime) -> dict[str, list[str]]:
    """Aviso → los departamentos a los que el boletín les habla de él."""
    items = copy.deepcopy(rows)
    SF.places_from_zones(items, now)
    return {e["key"][-3:]: e["deps"] for e in B.events({"groups": [{"id": "alertas", "items": items}]}, now)[0]}


def _run(table, get, messages=(), prev=None, now=SUNDAY, before=None):
    rows, log = SF.alerts(list(messages), now, table, before), O.EventLog()
    O._log_idesep(I.apply(rows, get, O._new_on_maps(table, now, prev or _Prev(), log), now), log)
    return rows, log


def _unseen(log) -> list[str]:
    """Lo que se anotó de días reemplazados por un aviso que no se ve."""
    return [e.message for e in log.events if e.code == "idesep-replaced-unseen"]


def _before(rows: list[dict]) -> dict:
    """La publicación anterior."""
    return {"groups": [{"id": "alertas", "items": json.loads(json.dumps(rows))}]}


def _next(server, rows: list[dict], news=(), now: datetime = SUNDAY):
    """La corrida siguiente, que no pudo leer la lista."""
    return _run(None, server, news, _Prev(_before(rows)), now, _before(rows))


def _message(num: int, days: str) -> dict:
    """Un boletín del COEN de un aviso, con sus días."""
    title = f"Aviso meteorológico N° {num} del SENAMHI: precipitaciones en la costa norte y sierra (vigencia: del {days} de diciembre)"
    return {"id": f"c{num}", "feed": "indeci-coen-boletines", "title": title, "summary": "", "hazards": ["lluvias"],
            "link": f"https://x.pe/{num}", "published": "2026-12-26T12:00:00+00:00", "first_seen": "2026-12-26T12:00:00+00:00"}


def test_the_days_that_another_warning_replaced_are_painted_by_the_other_one():
    rows, log = _run(_table(540, 541), _server(*_real()), now=SUNDAY)
    rows = _direct(rows)
    assert _unseen(log) == [] and {n: _painted(r) for n, r in rows.items()} == {540: [27], 541: [28, 29]}
    old, new = rows[540], rows[541]
    assert (old["valid"]["from"], old["valid"]["until"]) == ("2026-12-27T05:00:00Z", "2026-12-28T04:59:59Z")
    assert (new["valid"]["from"], new["valid"]["until"]) == ("2026-12-28T05:00:00Z", "2026-12-30T04:59:00Z")  # las horas de la lista
    assert old["text"].startswith("El SENAMHI reemplazó este aviso por otro para el 28 de diciembre y el 29 de diciembre. Leído de")
    assert new["text"].startswith("Leído de") and "levelConflict" not in old


@pytest.mark.parametrize("now,events", [(SUNDAY, {"540": "vigente", "541": "proxima"}), (MONDAY, {"540": "reemplazado", "541": "vigente"})])
def test_a_warning_rules_until_the_last_day_that_was_not_replaced(now, events):
    """Desde el lunes es uno reemplazado, y no uno vencido: su lista decía que regía hasta el 29."""
    rows = _run(_table(540, 541), _server(*_real()), now=now)[0]
    assert _seen(rows, now) == events
    assert _direct(rows)[540]["text"].startswith("El SENAMHI reemplazó este aviso por otro para el 28 de diciembre y el 29 de diciembre. Leído")


def test_a_day_that_ends_the_warning_today_is_told_as_a_cancellation():
    """El lunes, en rojo, el SENAMHI cancela lo que quedaba: el Boletín solo decía «Piura baja de rojo a sin avisos»."""
    def doc(prev: dict | None, *states: int) -> dict:
        items = _run(_table(538, 540), _server(_540(*states)), now=MONDAY)[0]
        SF.places_from_zones(items, MONDAY)
        return B.build({"groups": [{"id": "alertas", "items": items}]}, {}, {}, MONDAY, *([prev] if prev else []))

    first = doc(None, 3, 3, 3)
    ended = doc(first, 3, 4, 4)
    (line,) = [c for c in ended["changes"] if c.get("key") == "senamhi-aviso-2026-540"]
    assert (line["rule"], line["tier"], line["deps"]) == ("aviso-cancelado", "inmediata", ["20"])
    # Si vuelve a publicarlo se dice, y no sigue saliendo «Cancelado». No va al momento salvo que suba un departamento.
    (line,) = doc(ended, 3, 3, 3)["changes"]
    assert (line["rule"], line["tier"], line["folded"]) == ("aviso-nuevo", "inmediata", ["20"])
    assert line["text"].startswith("Vuelve a regir el aviso rojo del SENAMHI: ")
    ended["state"]["deps"] = first["state"]["deps"]  # con otro aviso igual de alto, el departamento no se movió
    assert [c["tier"] for c in doc(ended, 3, 3, 3)["changes"]] == ["resumen"]


@pytest.mark.parametrize("listed", [(538, 540), (538, 539)])
def test_a_warning_left_only_with_days_without_zones_is_closed(listed):
    """Sin zonas, el sitio pintaba los 19 departamentos de su título en rojo por un día en que el SENAMHI no avisa de nada."""
    served = _server(_days(540, 27, [(3, 1), (4, 4), (4, 4)]))
    rows = _run(_table(*listed), served, now=SUNDAY)[0]
    assert _seen(rows, SUNDAY)["540"] == "cancelado" and _deps(rows, SUNDAY)["540"] == ["20"]
    assert _direct(rows)[540]["text"].startswith("El SENAMHI canceló este aviso para el 28 de diciembre y el 29 de diciembre. Leído")


@pytest.mark.parametrize("pub", OPEN)
def test_a_state_that_is_not_cancelled_or_replaced_never_takes_a_day_away(pub):
    row = _direct(_run(_table(540), _server(_days(540, 27, [(pub, 4)] * 3)), now=SUNDAY)[0])[540]
    assert _painted(row) == [27, 28, 29] and row["valid"]["until"] == "2026-12-30T04:59:00Z" and row["text"].startswith("Leído")


@pytest.mark.parametrize("states,painted,first,last", [
    ([4, 3, 3], [28, 29], "2026-12-28T05:00:00Z", "2026-12-30T04:59:00Z"),
    ([3, 4, 3], [27, 29], "2026-12-27T05:00:00Z", "2026-12-30T04:59:00Z"),
    ([3, 3, 4], [27, 28], "2026-12-27T05:00:00Z", "2026-12-29T04:59:59Z"),
])
def test_each_day_is_closed_on_its_own(states, painted, first, last):
    row = _direct(_run(_table(540), _server(_days(540, 27, [(p, 4) for p in states])), now=SUNDAY)[0])[540]
    assert (_painted(row), row["valid"]["from"], row["valid"]["until"]) == (painted, first, last)
    assert row["text"].startswith("El SENAMHI canceló este aviso para el 2")


def test_a_map_with_an_old_drawing_and_its_correction_paints_only_the_correction():
    """Dos estados en el mismo día: el dibujo reemplazado (rojo) y el que quedó (naranja)."""
    maps = _days(540, 27, [(3, 3)])
    feats = maps["qry:540_1_2026&"]["features"]
    feats.append({**feats[0], "properties": {**feats[0]["properties"], "pub": 5, "nivel": "Nivel 4"}})
    row = _direct(_run(_table(540), _server(maps), now=SUNDAY)[0])[540]
    assert [list(z["levels"]) for z in row["detail"]["zones"]] == [["2"]] and row["text"].startswith("Leído")
    found = _direct(_run(_table(538, 539), _server(maps), now=SUNDAY)[0])[540]  # sin la lista, el nivel sale de los mapas
    assert found["severity"]["label"] == "Naranja" and "levelConflict" not in found


@pytest.mark.parametrize("listed", [(538, 540), (538, 539)])  # de la lista, o solo de sus mapas
@pytest.mark.parametrize("pub,phase,text", [(4, "cancelado", "El SENAMHI canceló este aviso. Leído"),
                                            (5, "reemplazado", "El SENAMHI reemplazó este aviso por otro. Leído")])
def test_a_warning_closed_whole_is_told_where_it_was_painted(pub, phase, text, listed):
    """Sin sus zonas, la cancelación iba a los departamentos de su título («costa norte y sierra») o, sin título, a todo el país."""
    rows = _run(_table(*listed), _server(_540(pub, pub, pub), NEW), now=SUNDAY)[0]
    assert _direct(rows)[540]["text"].startswith(text) and _direct(rows)[540]["phaseAtPublication"] == "vigente"
    assert _seen(rows, SUNDAY)["540"] == phase and _deps(rows, SUNDAY)["540"] == ["20"]


def test_what_the_list_says_was_cancelled_stays_cancelled_and_is_said_once():
    table = Table([replace(a, cancelled=a.num == 540) for a in _table(538, 540).avisos], "2026-12-28T02:00:18+00:00")
    for states in ((4, 4, 4), (5, 5, 5), (3, 5, 5)):
        rows, log = _run(table, _server(_540(*states), NEW), now=SUNDAY)
        assert _direct(rows)[540]["text"].count("El SENAMHI ") == 1 and _seen(rows, SUNDAY)["540"] == "cancelado"
        assert _deps(rows, SUNDAY)["540"] == ["20"] and _unseen(log) == []


@pytest.mark.parametrize("pub,change", [
    (4, ("aviso-cancelado", "inmediata", "Cancelado: Aviso meteorológico N° 540 del SENAMHI: ")),
    (5, ("aviso-reemplazado", "resumen", "Reemplazado por otro aviso: Aviso meteorológico N° 540 del SENAMHI: "))])
def test_the_bulletin_says_once_that_a_warning_was_closed(pub, change):
    """Uno reemplazado no va al momento ni dice «cancelado»: el peligro sigue, y el aviso nuevo tiene su propia línea."""
    def doc(state: int, prev: dict | None = None) -> dict:
        items = _run(_table(538, 540), _server(_540(state, state, state), NEW), now=SUNDAY)[0]
        SF.places_from_zones(items, SUNDAY)
        return B.build({"groups": [{"id": "alertas", "items": items}]}, {}, {}, SUNDAY, *([prev] if prev else []))

    before = doc(3)
    closed = doc(pub, before)
    mine = [c for c in closed["changes"] if c.get("key") == "senamhi-aviso-2026-540"]
    assert [(c["rule"], c["tier"], c["deps"]) for c in mine] == [(*change[:2], ["20"])] and mine[0]["text"].startswith(change[2])
    assert doc(pub, closed)["edition"] == closed["edition"] == before["edition"] + 1


@pytest.mark.parametrize("pub", [4, 5])
def test_a_closed_warning_counts_nowhere_in_the_bulletin(pub):
    """Conserva sus zonas para saber a quién decírselo: ni el nivel de un departamento, ni los plazos, ni el titular las usan."""
    items = _direct(_run(_table(538, 540), _server(_540(pub, pub, pub), NEW), now=SUNDAY)[0])
    assert _painted(items[540]) == [27, 28, 29]
    doc, none = (B.build({"groups": [{"id": "alertas", "items": rows}]}, {}, {}, SUNDAY) for rows in ([items[540]], []))
    differ = {k for k in doc if doc[k] != none[k]}
    assert differ <= {"events", "state", "stateHash"} and [e["phase"] for e in doc["events"]] == ["cancelado" if pub == 4 else "reemplazado"]


# ---------------------------------------------------------------------------
# Un día reemplazado se quita cuando ya se ve el aviso que lo reemplaza
# ---------------------------------------------------------------------------
@pytest.mark.parametrize("others", [
    _server(_540(3, 5, 5)),                                                                    # aún no está en los mapas
    _server(_540(3, 5, 5), NEW, down_at="541_1_2026"),                                         # sus mapas no se leyeron
    _server(_540(3, 5, 5), _days(542, 27, [(3, 4)] * 3, AREQUIPA)),                            # otro, en otra zona: el 542 real
    _server(_540(3, 5, 5), _days(541, 27, [(3, 4)] * 3, cod_fen=10)),                          # otro, de viento
    _server(_540(3, 5, 5), _days(541, 30, [(3, 4)] * 2)),                                      # otros días
])
def test_a_replaced_day_stays_while_the_new_warning_is_not_seen(others):
    """El 28 y el 29 no los pintaba nadie, y no quedaba dicho en ningún registro."""
    rows, log = _run(_table(538, 540), others, now=SUNDAY)
    row = _direct(rows)[540]
    assert _painted(row) == [27, 28, 29] and row["valid"]["until"] == "2026-12-30T04:59:00Z" and row["text"].startswith("Leído")
    assert _unseen(log)


def test_a_replaced_day_whose_own_drawing_was_not_read_stays_too():
    """Sin su dibujo no se sabe qué distritos deja: rige en los departamentos que nombra."""
    maps = _server(_540(3, 5, 5), NEW)
    rows, log = _run(_table(538, 540), lambda url: b"<error/>" if "qry:540_" in url and ",geom" in url else maps(url))
    assert _direct(rows)[540]["valid"]["until"] == "2026-12-30T04:59:00Z" and _unseen(log)


def test_the_record_says_which_days_wait_for_the_new_warning():
    log = _run(_table(538, 540), _server(_540(3, 5, 5)), now=SUNDAY)[1]
    (said,) = _unseen(log)
    assert "reemplazó el mapa 2 del aviso 540-2026, el mapa 3 del aviso 540-2026 por otro" in said
    for days, now in (("27 al 28", SUNDAY), ("27 al 27", MONDAY)):  # una vez, aunque un mensaje también lo cite
        assert _unseen(_run(None, _server(_540(3, 5, 5)), [_message(540, days)], now=now)[1]) == [said]


def test_a_cancelled_day_goes_even_if_a_replaced_one_waits():
    row = _direct(_run(_table(538, 540), _server(_540(3, 5, 4)))[0])[540]
    assert _painted(row) == [27, 28] and row["valid"]["until"] == "2026-12-29T04:59:59Z"
    assert row["text"].startswith("El SENAMHI canceló este aviso para el 29 de diciembre. Leído")


def test_the_new_warning_is_seen_through_a_message_or_the_previous_publication():
    """Sin la lista, el 541 lo trae el COEN; y si sus mapas no se leen en una corrida, sigue el de la publicación anterior."""
    rows, log = _run(None, _server(_540(3, 5, 5), NEW), [_message(540, "27 al 29"), _message(541, "27 al 29")])
    assert [r["source"] for r in rows] == ["news-indeci-coen-boletines"] * 2 and not _unseen(log)
    assert sorted(map(_painted, rows)) == [[27], [27, 28, 29]]
    first = _run(_table(540, 541), _server(*_real()))[0]
    real = _server(*_real())
    again, log = _next(lambda url: b"<error/>" if "qry:541_" in url else real(url), first)
    assert {n: _painted(r) for n, r in _direct(again).items()} == {540: [27], 541: [28, 29]} and not _unseen(log)


@pytest.mark.parametrize("covered,shut", [(4, True), (2, True), (1, False), (0, False)])
def test_the_new_warning_covers_at_least_half_of_the_districts(covered, shut):
    """Medido en los avisos 331 a 542: el que reemplaza cubre del 80 al 100 %, y los demás de ese día, 3 % o menos."""
    codes, at = ["200101", "200104", "200105", "200107"], datetime(2026, 12, 28, 5, tzinfo=timezone.utc)
    row = lambda c: {"title": "Precipitaciones", "detail": {"zones": [{"from": "2026-12-28T05:00:00Z", "levels": {"3": c}}]}}  # noqa: E731
    day = {"k": 2, "fen": "1", "closed": "replaced", "ranks": [3], "unread": [], "from": at, "until": at + timedelta(days=1)}
    other = row(codes[:covered] + ["040101", "040102", "040103", "040104"])
    assert C._is_shut(row(codes), (2026, 540), day, [((2026, 541), other)], SUNDAY) is shut
    assert C._is_shut(row(codes), (2026, 540), day, [((2027, 1), other)], SUNDAY) is shut  # la numeración vuelve a 1 cada año
    assert not C._is_shut(row(codes), (2026, 540), day, [((2026, 539), other), ((2026, 540), other)], SUNDAY)  # ni uno anterior ni él mismo


def test_a_new_warning_that_was_replaced_or_cancelled_in_turn():
    """Lo que vale es lo último que dijo el SENAMHI de esos días."""
    painted = lambda *maps: {n: _painted(r) for n, r in _direct(_run(_table(540, 541), _server(*maps), now=SUNDAY)[0]).items()}  # noqa: E731
    second = _days(541, 28, [(5, 4), (5, 4)])
    assert painted(_540(3, 5, 5), second, _days(542, 28, [(3, 4)] * 2)) == {540: [27], 541: [28, 29], 542: [28, 29]}
    assert _seen(_run(_table(540, 541), _server(_540(3, 5, 5), second, _days(542, 28, [(3, 4)] * 2)), now=SUNDAY)[0], SUNDAY) == {
        "540": "vigente", "541": "reemplazado", "542": "proxima"}
    assert painted(_540(3, 5, 5), second) == {540: [27], 541: [28, 29]}  # el tercero aún no se ve
    assert painted(_540(3, 5, 5), _days(541, 28, [(3, 4), (4, 4)])) == {540: [27], 541: [28]}


@pytest.mark.parametrize("states,now", [([(5, 4), (3, 4), (3, 4)], MONDAY), ([(3, 4), (3, 4), (5, 1)], SUNDAY)])
def test_a_replaced_day_that_is_over_or_has_no_zones_waits_for_nobody(states, now):
    rows, log = _run(_table(538, 540), _server(_days(540, 27, states)), now=now)
    assert _unseen(log) == [] and _direct(rows)[540]["text"].startswith("El SENAMHI reemplazó")


def test_a_day_whose_level_was_not_understood_is_not_a_day_without_zones():
    """Un nivel que no está en la escala no se pinta, pero es un aviso: el SENAMHI no lo canceló entero."""
    rows, log = _run(_table(538, 540), _server(_days(540, 27, [(4, 4), (3, 9)])), now=SUNDAY)
    assert _seen(rows, SUNDAY)["540"] == "proxima"
    _, log = _run(_table(538, 540), _server(_days(540, 27, [(3, 4), (5, 9)])), now=SUNDAY)
    assert _unseen(log) != []


@pytest.mark.parametrize("states,phase", [((3, 5, 5), "vigente"), ((4, 3, 3), "proxima")])
def test_the_entry_says_its_phase_without_the_closed_days(states, phase):
    rows = _run(_table(538, 540), _server(_540(*states), NEW), now=SUNDAY)[0]
    assert _direct(rows)[540]["phaseAtPublication"] == phase


def test_the_two_ways_of_closing_a_day_are_told_apart():
    rows = _run(_table(538, 540), _server(_540(4, 3, 5), NEW), now=SUNDAY)[0]
    assert _painted(_direct(rows)[540]) == [28] and _direct(rows)[540]["text"].startswith(
        "El SENAMHI reemplazó este aviso por otro para el 29 de diciembre. El SENAMHI canceló este aviso para el 27 de diciembre. Leído")
    rows = _run(_table(538, 540), _server(_540(4, 5, 5), NEW), now=SUNDAY)[0]  # cerrado entero, de las dos maneras
    assert _painted(_direct(rows)[540]) == [27, 28, 29] and _direct(rows)[540]["text"].startswith(
        "El SENAMHI reemplazó este aviso por otro para el 28 de diciembre y el 29 de diciembre. El SENAMHI canceló este aviso para el 27 de")


@pytest.mark.parametrize("states,now,phase", [
    ([5, 5, 5], SUNDAY, "reemplazado"), ([4, 4, 4], SUNDAY, "cancelado"),  # ya se había podido ver: se dice
    ([3, 5, 5], SUNDAY, "vigente"), ([3, 5, 5], MONDAY, "reemplazado"), ([5, 5, 5], MONDAY + timedelta(days=2), None),
])
def test_a_warning_found_on_its_maps_is_not_in_force_on_its_closed_days(states, now, phase):
    rows = _run(_table(538, 539), _server(_540(*states), NEW), now=now)[0]
    assert _seen(rows, now).get("540") == phase


@pytest.mark.parametrize("states,phase", [([3, 5, 5], "vigente"), ([5, 5, 5], "reemplazado"), ([3, 3, 3], "vigente")])
def test_a_message_of_a_closed_warning_is_one_entry_with_the_same_days(states, phase):
    """Sin la lista, el boletín del COEN trae el aviso: no sale además el de sus mapas."""
    rows = _run(None, _server(_540(*states), NEW), [_message(540, "27 al 29")], now=SUNDAY)[0]
    assert len(rows) == 2 and _seen(rows, SUNDAY) == {"540": phase, "541": "vigente"}


@pytest.mark.parametrize("days,states,seen", [
    ("27 al 28", [3, 3, 4], ("vigente", "2026-12-29T04:59")), ("27 al 27", [3, 3, 4], ("vigente", "2026-12-28T04:59")),
    ("27 al 28", [3, 4, 4], ("vigente", "2026-12-28T04:59")), ("27 al 27", [4, 3, 3], ("cancelado", "2026-12-28T04:59")),
])
def test_a_message_never_gets_days_it_does_not_say(days, states, seen):
    """El del 27, que se canceló, no pasa a regir el 28 porque el aviso siga: el 28 lo dicen los mapas."""
    served, news = _server(_540(*states)), [_message(540, days)]
    (own,) = rows = SF.alerts(news, SUNDAY)
    I.apply(rows, served, None, SUNDAY)
    assert (B.phase(own, SUNDAY), own["valid"]["until"][:16]) == seen
    if seen[0] == "cancelado":  # con su número, el mapa y el Boletín saben de cuál es
        assert own["aviso"] == {"num": 540, "year": 2026, "cancelled": True, "replaced": False}
    assert len(_run(None, served, news, now=SUNDAY)[0]) == 1  # con los de los mapas, sigue siendo una entrada


def test_a_message_whose_days_are_over_is_not_a_cancelled_one():
    """El que solo decía «27 al 27» terminó por su cuenta: el 28 y el 29 que se cancelaron no son suyos."""
    rows = SF.alerts([_message(540, "27 al 27")], MONDAY)
    I.apply(rows, _server(_540(3, 4, 4)), None, MONDAY)
    assert B.phase(rows[0], MONDAY) == "vencida" and "aviso" not in rows[0]


def test_the_hour_of_the_list_stays_if_its_day_does():
    """El 534, de viento, empezó a las 10 a. m.: la lista da la hora, y el mapa solo el día."""
    at = datetime(2026, 12, 27, 15, tzinfo=timezone.utc)
    table = Table([replace(a, start_at=at) for a in _table(540).avisos], "2026-12-28T02:00:18+00:00")
    row = lambda *states: _direct(_run(table, _server(_540(*states)), now=SUNDAY)[0])[540]  # noqa: E731
    assert (row(3, 3, 4)["valid"]["from"], _painted(row(3, 3, 4))) == ("2026-12-27T15:00:00Z", [27, 28])
    assert (row(4, 3, 3)["valid"]["from"], _painted(row(4, 3, 3))) == ("2026-12-28T05:00:00Z", [28, 29])


def test_the_text_of_an_institution_is_not_rewritten():
    news = {**_message(540, "27 al 29"), "summary": "Texto del COEN."}
    (row,) = _run(None, _server(_540(3, 4, 4)), [news], now=SUNDAY)[0]
    assert (row["text"], row["valid"]["until"]) == ("Texto del COEN.", "2026-12-28T04:59:59Z")


# ---------------------------------------------------------------------------
# Las corridas que no pudieron leer la lista conservan la publicación anterior
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("listed", [(540, 541), (538, 539)])
def test_without_the_list_the_next_run_keeps_the_same_days_and_says_it_once(listed):
    first = _run(_table(*listed), _server(*_real()), now=SUNDAY)[0]
    told = lambda rows: {n: (r["valid"], r["text"], _painted(r), r["phaseAtPublication"]) for n, r in _direct(rows).items()}  # noqa: E731
    for server in (_server(*_real()), _server(down_at="qry"), _server(*_real(), down_at="geom")):  # todo, nada, o sin los dibujos
        again, log = _next(server, first)
        assert told(again) == told(first) and not _unseen(log)


def test_a_message_with_all_the_days_repeats_the_warning_that_lost_some():
    """El boletín del COEN decía «del 27 al 29», y salía aparte, en «Nivel pendiente», vigente hasta el 29."""
    first = _run(_table(540, 541), _server(*_real()), now=SUNDAY)[0]
    rows = _next(_server(*_real()), first, [_message(540, "27 al 29")])[0]
    assert sorted(_direct(rows)) == [540, 541] and len(rows) == 2
    assert [c["id"] for c in _direct(rows)[540]["copies"]] == ["alert-c540"] and _direct(rows)[540]["valid"]["until"] == "2026-12-28T04:59:59Z"


@pytest.mark.parametrize("states,days", [((3, 5, 5), [27]), ((4, 3, 3), [28, 29])])
@pytest.mark.parametrize("listed", [(538, 540), (538, 539)])
def test_each_run_starts_again_from_what_senamhi_said(listed, states, days):
    first = _run(_table(*listed), _server(_540(*states), NEW), now=SUNDAY)[0]
    whole = _run(_table(*listed), _server(_540(3, 3, 3), NEW), now=SUNDAY)[0]
    pick = lambda rows: {k: _direct(rows)[540].get(k) for k in ("valid", "text", "aviso", "phaseAtPublication", "original")}  # noqa: E731
    open_again = _next(_server(_540(3, 3, 3), NEW), first)[0]
    assert pick(open_again) == pick(whole) and _painted(_direct(open_again)[540]) == [27, 28, 29]
    cancelled = _next(_server(_540(4, 4, 4), NEW), first)[0]
    assert _seen(cancelled, SUNDAY)["540"] == "cancelado" and _direct(cancelled)[540]["text"].count("El SENAMHI ") == 1
    back = _next(_server(_540(*states), NEW), cancelled)[0]
    assert pick(back) == pick(first) and _painted(_direct(back)[540]) == days


@pytest.mark.parametrize("broken", ["x", {}, {"text": 5}, {"valid": 5}, {"valid": {"from": "x"}}, {"aviso": {}}, {"aviso": 5}, {"closed": 5}])
def test_a_previous_publication_that_cannot_be_read_does_not_stop_the_run(broken):
    """Con ``original`` dañado, el aviso queda con los días que tenía, y los dibujos que no se leen no lo cambian."""
    first = _run(_table(540, 541), _server(*_real()), now=SUNDAY)[0]
    row = _direct(first)[540]
    row["original"] = {**row["original"], **broken} if broken and broken != "x" else broken
    for server in (_server(*_real()), _server(*_real(), down_at="geom")):
        rows = _direct(_next(server, first)[0])
        assert _painted(rows[540]) == [27] and _painted(rows[541]) == [28, 29] and rows[540]["valid"] == row["valid"]
        assert rows[540]["text"] == row["text"] and rows[540]["aviso"] == row["aviso"]


def test_without_the_list_a_warning_keeps_its_messages_after_its_last_day():
    """El lunes, sin la lista, el 540 ya no regía ningún día y se soltaba: su copia de Telegram salía aparte, vigente hasta el 29, y
    si el SENAMHI volvía a publicar esos días el aviso no estaba."""
    first = _run(_table(540, 541), _server(*_real()), [_message(540, "27 al 29")], now=SUNDAY)[0]
    title = _direct(first)[540]["title"]
    monday = _next(_server(*_real()), first, [_message(540, "27 al 29")], MONDAY)[0]
    assert len(monday) == 2 and _seen(monday, MONDAY) == {"540": "reemplazado", "541": "vigente"}
    assert _direct(monday)[540]["title"] == title and len(_direct(monday)[540]["copies"]) == 1
    back = _direct(_next(_server(_540(3, 3, 3), _days(541, *REAL[541])), first, now=MONDAY)[0])[540]
    assert (_painted(back), back["phaseAtPublication"], back["title"]) == ([27, 28, 29], "vigente", title)
    down = _direct(_next(_server(down_at="qry"), first, now=MONDAY)[0])[540]
    assert (down["valid"], down["phaseAtPublication"]) == (_direct(first)[540]["valid"], "vencida")


def test_a_telegram_message_is_matched_with_all_the_days_of_a_warning():
    """«Del 28 al 29» es el 541, y no el 540 al que solo le quedaban esos días; y «del 27 al 29» sigue siendo el 540."""
    row = {"id": "o", "source": SF.DIRECT, "kind": "pronostico", "title": "Aviso meteorológico N° 540 del SENAMHI: precipitaciones en la costa norte",
           "aviso": {"num": 540, "year": 2026}, "valid": {"from": "2026-12-28T05:00:00Z", "until": "2026-12-30T04:59:00Z"},
           "original": {"valid": {"from": "2026-12-27T05:00:00Z", "until": "2026-12-30T04:59:00Z"}}}
    says = lambda first: {"id": f"t{first}", "source": "news-senamhi-telegram", "kind": "pronostico",  # noqa: E731
                          "title": f"Aviso del SENAMHI: del {first} al 29 de diciembre, se esperan precipitaciones en la costa norte",
                          "valid": {"from": f"2026-12-{first}T05:00:00Z", "until": "2026-12-30T04:59:00Z"}}
    assert I.borrow_numbers([row, says(27), says(28)]) == {"t27": 540}


def test_the_request_asks_for_the_state_of_each_map_and_nothing_else_new():
    asked = I.map_url(540, 2026, 2, geometry=False).split("propertyName=")[1].split("&")[0]
    assert asked.split(",") == ["nro_aviso", "nro_mapa", "nivel", "fecha_emi", "fech_ini", "fech_fin", "cod_fen", "pub"]


def test_a_message_of_another_warning_does_not_take_the_number_of_one_that_lost_days():
    """«Del 28 al 29» no es el 540, del 27 al 29, aunque solo le queden esos días."""
    maps = [I._map_meta(k + 1, d["features"]) for k, d in enumerate(_540(4, 3, 3).values())]
    span = lambda a, b: {"from": f"2026-12-{a}T05:00:00Z", "until": f"2026-12-{b + 1}T04:59:00Z"}  # noqa: E731
    assert [I.same_days(maps, span(*d)) for d in ((27, 29), (28, 29))] == [True, False]


def test_the_state_is_read_at_the_hour_of_the_publication(monkeypatch):
    """Con la hora del reloj, el 540 salía «vencido» en una publicación de cuando aún regía."""
    rows, server = SF.alerts([], SUNDAY, _table(540, 541)), _server(*_real())
    monkeypatch.setattr(O, "_idesep_get", lambda fetcher: server)
    O.zone_levels({"groups": [{"id": "alertas", "items": rows}]}, object(), O.EventLog(), None, SUNDAY)
    assert _direct(rows)[540]["phaseAtPublication"] == "vigente" and _painted(_direct(rows)[540]) == [27]


def test_the_list_of_that_night_has_the_eight_warnings_senamhi_showed():
    table = _table(*range(500, 600))
    assert sorted(a.num for a in table.avisos) == list(range(535, 543))
    assert next(a.title for a in table.avisos if a.num == 541).endswith("(ACTUALIZACIÓN DEL AVISO 540)")
    assert {r["aviso"]["num"] for r in SF.direct_avisos(table, SUNDAY)} == set(range(535, 543))
