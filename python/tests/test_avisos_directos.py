"""Avisos del SENAMHI publicados desde su propia lista, sin esperar a que Telegram o el COEN los difundan, y avisos
vigentes que el límite de la lista de alertas no puede sacar (``sourcefeed.alerts``).

El 25-12-2026 a las 03:58 UTC el sitio mostraba 2 de los 9 avisos meteorológicos del SENAMHI. Las fijaciones son de esa
corrida: la respuesta real del servicio de avisos (``servicio-avisos-20261225.json``, bajada desde el Perú a las 03:46
UTC) y las 118 entradas oficiales de los 7 días anteriores del histórico publicado (``historico-alertas-20261225.jsonl``,
``data/news/partes``; resúmenes cortados a 400 letras). Los niveles esperados se leyeron a mano en el GeoServer del
SENAMHI ese día (el nivel más alto de los mapas de cada aviso)."""

from __future__ import annotations

import json
from collections import Counter
from dataclasses import replace
from datetime import date, datetime, timedelta, timezone

import pytest

from conftest import FIX
from enso import archive
from enso import boletin as B
from enso import news as N
from enso import observatory as O
from enso import senamhi_api as A
from enso import senamhi_idesep as I
from enso import sourcefeed as SF
from enso.senamhi_avisos import Aviso, Table
from test_idesep import PROV, SENAMHI_528_M1, _get, _map

SENAMHI = FIX.parent / "senamhi"
NOW = datetime(2026, 12, 25, 3, 58, tzinfo=timezone.utc)
#: Número → nivel del SENAMHI (4 rojo, 3 naranja) de los avisos que tenía vigentes o emitidos en ese momento.
OFFICIAL = {530: "Rojo", 531: "Rojo", 532: "Rojo", 533: "Rojo", 534: "Naranja", 535: "Rojo", 536: "Rojo", 537: "Rojo",
            538: "Naranja"}


def _table() -> Table:
    body = (SENAMHI / "servicio-avisos-20261225.json").read_bytes()
    return Table(A.parse([body]), "2026-12-25T03:46:54+00:00", body)


def _history() -> list[dict]:
    lines = (SENAMHI / "historico-alertas-20261225.jsonl").read_text(encoding="utf-8").splitlines()
    return [json.loads(x) for x in lines]


def _numbers(rows: list[dict]) -> Counter:
    return Counter(r["aviso"]["num"] for r in rows if r.get("aviso") and r["kind"] == "pronostico")


def test_every_warning_in_force_at_senamhi_is_on_the_site_with_its_level():
    rows = SF.alerts(_history(), NOW, _table())
    assert {r["aviso"]["num"]: r["severity"]["label"] for r in rows if r.get("aviso")} == OFFICIAL


def _direct(rows: list[dict]) -> dict[int, dict]:
    return {r["aviso"]["num"]: r for r in rows if r["source"] == SF.DIRECT}


def test_only_the_warnings_nobody_repeated_come_from_senamhis_list():
    assert sorted(_direct(SF.alerts(_history(), NOW, _table()))) == [535, 536, 537, 538]  # Telegram y el COEN: 530 a 534


def test_a_direct_warning_says_what_senamhi_says():
    red = _direct(SF.alerts(_history(), NOW, _table()))[537]
    assert red["title"] == "Aviso meteorológico N° 537 del SENAMHI: precipitaciones en la costa centro y sur"
    assert red["date"] == "2026-12-24T23:02:00+00:00"  # emitido el 24/12/2026 a las 18:02 en Lima
    assert (red["valid"]["from"], red["valid"]["until"]) == ("2026-12-26T05:00:00Z", "2026-12-29T04:59:00Z")
    assert (red["phaseAtPublication"], red["hazards"]) == ("proxima", ["lluvias"])


def test_a_direct_warning_links_the_published_copy_of_the_list(tmp_path):
    """Sin página en el archivo de noticias, su copia archivada es la lista de la que se leyó."""
    feed = SF.build({}, {}, None, {}, news_items=_history(), now=NOW, avisos=_table())
    rel = O.archive_levels(archive.Writer(tmp_path), feed, _table())
    rows = O._alert_items(feed)
    assert (tmp_path / rel).read_bytes() == _table().body
    assert {r["archive"] for r in _direct(rows).values()} == {rel}
    assert all(r["archive"] != rel for r in rows if r["source"] != SF.DIRECT)


def test_when_telegram_repeats_it_later_the_direct_copy_goes_away():
    # La misma forma del mensaje real del aviso 534, con el enlace del 537 (id 29480 en la lista del SENAMHI).
    real = next(i for i in _history() if i["feed"] == "senamhi-telegram" and "29477" in i["summary"] + i["title"])
    msg = {**real, "id": "x537", "link": "https://t.me/Senamhi_Peru/99999", "published": "2026-12-25T03:00:00+00:00",
           "title": "Aviso del SENAMHI: del 26 al 28 de diciembre, se esperan precipitaciones en la costa centro y sur.",
           "summary": real["summary"].replace("29477", "29480")}
    rows = SF.alerts([msg, *_history()], NOW, _table())
    assert _numbers(rows)[537] == 1
    assert next(r for r in rows if r.get("aviso", {}).get("num") == 537)["source"] == "news-senamhi-telegram"


def test_a_message_that_only_cites_a_warning_does_not_hide_it():
    rows = [{"kind": "en-curso", "aviso": {"num": 537, "year": 2026}}, {"kind": "pronostico", "aviso": {"num": 537, "year": 2025}}]
    assert 537 in {r["aviso"]["num"] for r in SF.direct_avisos(_table(), rows, NOW)}
    rows.append({"kind": "pronostico", "aviso": {"num": 537, "year": 2026}})
    assert 537 not in {r["aviso"]["num"] for r in SF.direct_avisos(_table(), rows, NOW)}


@pytest.mark.parametrize("now,there", [
    (datetime(2026, 12, 29, 4, 59, tzinfo=timezone.utc), True),   # 28 de diciembre, 23:59 en Lima: último minuto
    (datetime(2026, 12, 29, 5, 0, tzinfo=timezone.utc), False),   # medianoche en Lima: terminó
])
def test_a_direct_warning_lasts_until_midnight_in_lima_of_its_last_day(now, there):
    assert (537 in {r["aviso"]["num"] for r in SF.direct_avisos(_table(), [], now)}) is there


def test_without_the_table_nothing_is_invented():
    assert SF.direct_avisos(None, [], NOW) == []


def test_a_page_that_says_the_warning_is_over_is_believed():
    a = replace(next(x for x in _table().avisos if x.num == 537), current=False)
    assert SF.direct_avisos(Table([a]), [], NOW) == []


def test_news_without_entries_still_publishes_senamhis_warnings():
    """Si la lectura de noticias falla y no hay histórico, los avisos de la lista del SENAMHI salen igual."""
    feed = SF.build({}, {}, None, {}, news_items=None, now=NOW, avisos=_table())
    (group,) = [g for g in feed["groups"] if g["id"] == "alertas"]
    assert {r["aviso"]["num"] for r in group["items"]} == set(OFFICIAL)


# ---------------------------------------------------------------------------
# El límite de la lista
# ---------------------------------------------------------------------------
def _report(k: int, now: datetime = NOW) -> dict:
    """Un reporte de daños del COEN, posterior a todo lo demás (sintético: solo importa su fecha y que ya ocurrió)."""
    at = (now - timedelta(minutes=k)).isoformat()
    return {"id": f"r{k}", "feed": "indeci-coen", "title": f"Lluvias intensas afectan viviendas en el distrito {k}",
            "summary": "", "link": f"https://portal.indeci.gob.pe/r/{k}", "published": at, "first_seen": at, "hazards": ["lluvias"]}


@pytest.mark.parametrize("now,phase", [
    (NOW, "vigente"),
    (datetime(2026, 12, 22, 23, 0, tzinfo=timezone.utc), "proxima"),  # 530 a 533, emitidos y sin empezar
])
def test_newer_damage_reports_never_push_out_a_warning_in_force(now, phase):
    then = [i for i in _history() if i["published"] <= now.isoformat()]
    crowd = [_report(k, now) for k in range(200)]
    live = [{r["id"] for r in SF.alerts(items, now, None) if r["phaseAtPublication"] == phase} for items in (then, crowd + then)]
    assert len(live[0]) >= 4 and live[1] == live[0]


def test_the_limit_still_holds_for_what_is_over_and_keeps_the_newest():
    rows = SF.alerts([_report(k) for k in range(200)] + _history(), NOW, None)
    assert len(rows) == SF.ALERTS_MAX
    over = [r["id"] for r in rows if r["phaseAtPublication"] == "ocurrido"]
    assert over == [f"alert-r{k}" for k in range(len(over))]


def test_the_limit_never_drops_warnings_even_if_they_alone_exceed_it():
    rows = [((k,), {"phaseAtPublication": "vigente"}) for k in range(SF.ALERTS_MAX + 5)] + [((99,), {"phaseAtPublication": "ocurrido"})]
    assert len(SF._fit(rows)) == SF.ALERTS_MAX + 5


# ---------------------------------------------------------------------------
# Hora de vigencia, zonas y boletín
# ---------------------------------------------------------------------------
def test_the_hour_a_warning_starts_is_the_one_senamhi_gives():
    # El aviso 534 (viento) empezó el 24 a las 10:00 en Lima, no a medianoche.
    (r,) = [x for x in SF.direct_avisos(_table(), [], NOW) if x["aviso"]["num"] == 534]
    assert r["valid"]["from"] == "2026-12-24T15:00:00Z"


@pytest.mark.parametrize("start,end,valid", [
    ("2026-12-26T00:00:00", "2026-12-28T23:59:59", ("2026-12-26T05:00:00Z", "2026-12-29T04:59:59Z")),
    ("2026-12-26", "2026-12-28", ("2026-12-26T05:00:00Z", "2026-12-29T04:59:00Z")),  # sin hora: días completos
])
def test_a_date_without_an_hour_covers_the_whole_last_day(start, end, valid):
    item = {"id": 1, "number": 9, "year": 2026, "title": "X", "level": "3", "startDate": start, "endDate": end}
    (a,) = A.parse([json.dumps({"status": True, "data": [item]}).encode()])
    (r,) = SF.direct_avisos(Table([a]), [], NOW)
    assert (r["valid"]["from"], r["valid"]["until"]) == valid


def test_a_direct_warning_gets_the_zones_of_its_own_map():
    a = Aviso(id=29471, year=2026, num=528, title="LLUVIA EN LA SELVA", issued=date(2026, 12, 17), start=date(2026, 12, 19),
              end=date(2026, 12, 19), level="amarillo")
    rows = SF.direct_avisos(Table([a]), [], datetime(2026, 12, 19, 12, tzinfo=timezone.utc))
    assert I.apply(rows, _get({(528, 1): _map(528)}))["read"] == 1
    assert {PROV[c[:4]] for c in rows[0]["detail"]["zones"][0]["levels"]["1"]} == SENAMHI_528_M1
    assert "levelConflict" not in rows[0]


def test_the_bulletin_counts_the_rain_warnings_once_and_leaves_heat_out():
    feed = {"groups": [{"id": "alertas", "items": SF.alerts(_history(), NOW, _table())}]}
    keys = Counter(e["key"] for e in B.events(feed, NOW)[0])
    assert {n: keys[f"senamhi-aviso-2026-{n}"] for n in OFFICIAL} == {
        530: 0, 531: 0, 532: 1, 533: 1, 534: 0, 535: 0, 536: 0, 537: 1, 538: 1}


def test_a_cancelled_warning_is_marked_not_painted():
    a = replace(next(x for x in _table().avisos if x.num == 537), cancelled=True)
    rows = SF.direct_avisos(Table([a]), [], NOW)
    (ev,) = B.events({"groups": [{"id": "alertas", "items": rows}]}, NOW)[0]
    assert ev["phase"] == "cancelado"


# ---------------------------------------------------------------------------
# «Lluvia en la selva»: titulares reales de los avisos 438, 491, 528 (COEN) y 528, 523, 534 (Telegram)
# ---------------------------------------------------------------------------
@pytest.mark.parametrize("title,rain", [
    ("Aviso meteorológico N° 491 del SENAMHI: lluvia en la selva (vigencia: desde el martes 01 al miércoles 02 de diciembre)", True),
    ("Aviso del SENAMHI: del 19 al 21 de diciembre, se esperan lluvias en la selva.", True),
    ("Aviso del SENAMHI: del 15 al 17 de diciembre, continuarán registrándose precipitaciones en la costa y la sierra norte y centro.", True),
    ("Aviso del SENAMHI: del 18 al 20 de diciembre, se prevén lloviznas en la costa sur.", False),
    ("Aviso del SENAMHI: del 24 al 26 de diciembre, se prevé el incremento de la velocidad del viento en la costa.", False),
    ("«No se esperan lluvias significativas» para la llegada del papa León XIV a Chiclayo, señala especialista del Senamhi", False),
])
def test_rain_warnings_are_read_as_rain(title, rain):
    assert ("lluvias" in N.hazards(title)) is rain
