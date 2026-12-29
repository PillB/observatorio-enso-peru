"""Avisos del SENAMHI publicados desde su propia lista, sin esperar a que Telegram o el COEN los difundan, y avisos
vigentes que el límite de la lista de alertas no puede sacar (``sourcefeed.alerts``).

El 25-12-2026 a las 03:58 UTC el sitio mostraba 2 de los 9 avisos meteorológicos del SENAMHI. Las fijaciones son de esa
corrida: la respuesta real del servicio de avisos (``servicio-avisos-20261225.json``, bajada desde el Perú a las 03:46
UTC) y las 118 entradas oficiales de los 7 días anteriores del histórico publicado (``historico-alertas-20261225.jsonl``,
``data/news/partes``; resúmenes cortados a 400 letras). Los niveles esperados se leyeron a mano en el GeoServer del
SENAMHI ese día (el nivel más alto de los mapas de cada aviso)."""

from __future__ import annotations

import itertools
import json
from collections import Counter
from dataclasses import replace
from datetime import date, datetime, timedelta, timezone

import pytest

from conftest import FIX
from enso import archive
from enso import boletin as B
from enso import documentos as D
from enso import news as N
from enso import observatory as O
from enso import senamhi_api as A
from enso import senamhi_idesep as I
from enso import sourcefeed as SF
from enso.senamhi_avisos import Aviso, Shape, Table, repeats
from enso.severity import assess, severity
from test_idesep import PROV, SENAMHI_528_M1, _get, _map, _meta_server
from test_nivel_del_lugar import AVISOS, _at, _expected, _rated, _sitio, _utc

SENAMHI = FIX.parent / "senamhi"
NOW = datetime(2026, 12, 25, 3, 58, tzinfo=timezone.utc)
#: Número → nivel del SENAMHI (4 rojo, 3 naranja) de los avisos que tenía vigentes o emitidos en ese momento.
OFFICIAL = {530: "Rojo", 531: "Rojo", 532: "Rojo", 533: "Rojo", 534: "Naranja", 535: "Rojo", 536: "Rojo", 537: "Rojo",
            538: "Naranja"}


def _table() -> Table:
    body = (SENAMHI / "servicio-avisos-20261225.json").read_bytes()
    return Table(A.parse([body]), "2026-12-25T03:46:54+00:00", body, Shape(form="api-peru"))


def _history() -> list[dict]:
    lines = (SENAMHI / "historico-alertas-20261225.jsonl").read_text(encoding="utf-8").splitlines()
    return [json.loads(x) for x in lines]


def _numbers(rows: list[dict]) -> Counter:
    return Counter(r["aviso"]["num"] for r in rows if r.get("aviso") and r["kind"] == "pronostico")


def _message(days: str = "del 26 al 28", what: str = "continuarán las precipitaciones en la costa centro y sur",
             page: int = 29480, at: str = "2026-12-24T22:00:00+00:00") -> dict:
    """Un mensaje del canal del SENAMHI, con la forma de los reales; ``page``: el aviso que enlaza (29480 es el 537)."""
    return {"id": "m1", "feed": "senamhi-telegram", "hazards": N.hazards(what), "published": at, "first_seen": at,
            "link": "https://t.me/x/1", "title": f"Aviso del SENAMHI: {days} de diciembre, {what}.",
            "summary": f"Detalle en el sitio del SENAMHI (aviso meteorológico {page})."}


def _copied(rows: list[dict]) -> dict[int, list[str]]:
    """Número → quiénes lo repiten, de cada aviso de la lista del SENAMHI."""
    return {n: [c["name"].split(",")[0].split(" (")[0] for c in r.get("copies") or []] for n, r in _direct(rows).items()}


def test_every_warning_in_force_at_senamhi_is_on_the_site_with_its_level():
    rows = SF.alerts(_history(), NOW, _table())
    assert {r["aviso"]["num"]: r["severity"]["label"] for r in rows if r.get("aviso")} == OFFICIAL


def _direct(rows: list[dict]) -> dict[int, dict]:
    return {r["aviso"]["num"]: r for r in rows if r["source"] == SF.DIRECT}


PDF_533 = {"document": "https://portal.indeci.gob.pe/x.pdf", "geo": {"places": [{"code": "20", "name": "Piura", "level": "departamento"}]}}


def _apart(rows: list[dict]) -> list[dict]:
    """Las entradas que no son del SENAMHI."""
    return [r for r in rows if r["source"] != SF.DIRECT]


def _rows_with_the_pdf() -> list[dict]:
    """Las alertas de esa noche, con el PDF y un departamento en el boletín del COEN del aviso 533."""
    return SF.alerts([{**i, **(PDF_533 if "N° 533" in i["title"] else {})} for i in _history()], NOW, _table())


def test_every_warning_is_listed_once_from_senamhis_list_and_names_who_repeats_it():
    """El 25-12-2026 la lista de novedades mostraba del 530 al 534 dos veces: el mensaje del SENAMHI y la copia del INDECI."""
    rows = _rows_with_the_pdf()
    assert _numbers(rows) == dict.fromkeys(OFFICIAL, 1)
    tg, coen = "SENAMHI · canal oficial de Telegram", "INDECI · COEN"
    assert _copied(rows) == {**dict.fromkeys((530, 531, 532), [tg]), 533: [coen, tg], 534: [tg, coen],
                             **dict.fromkeys((535, 536, 537, 538), [])}
    also = {e["key"][-3:]: e["alsoBy"] for e in B.events({"groups": [{"id": "alertas", "items": rows}]}, NOW)[0]}
    assert (also["533"], also["532"]) == (["INDECI"], [])  # el mensaje del propio SENAMHI no es otra institución


def test_who_repeats_a_warning_is_linked_and_the_departments_of_the_bulletin_are_kept():
    red = _direct(_rows_with_the_pdf())[533]
    copy = red["copies"][0]
    assert set(copy) == {"name", "id", "institution", "title", "date", "url", "document", "archive", "hazards"}
    assert copy["document"] == PDF_533["document"] and copy["url"].startswith("https://") and copy["id"].startswith("alert-")
    # Sin los mapas, los departamentos que el COEN publica en ese PDF valen más que las regiones del titular.
    assert (red["where"], red["geo"]["via"]["document"]) == (["Piura"], PDF_533["document"])


def test_with_maps_the_places_of_a_listed_warning_are_its_zones_not_the_ones_of_the_bulletin():
    red = _direct(_rows_with_the_pdf())[533]
    red["detail"] = {"zones": [{"from": "2026-12-24T05:00:00Z", "until": "2026-12-27T04:59:59Z", "levels": {"3": ["240101"]}}]}
    SF.places_from_zones([red], NOW)
    assert (red["where"], red["geo"]["method"]) == (["Tumbes"], "zonas")


def test_a_direct_warning_says_what_senamhi_says():
    red = _direct(SF.alerts(_history(), NOW, _table()))[537]
    assert red["title"] == "Aviso meteorológico N° 537 del SENAMHI: precipitaciones en la costa centro y sur"
    assert red["date"] == "2026-12-24T23:02:00+00:00"  # emitido el 24/12/2026 a las 18:02 en Lima
    assert (red["valid"]["from"], red["valid"]["until"]) == ("2026-12-26T05:00:00Z", "2026-12-29T04:59:00Z")
    assert (red["phaseAtPublication"], red["hazards"]) == ("proxima", ["lluvias"])
    assert red["url"] == "https://observatorio.senamhi.gob.pe/gestion-riesgo-desastres/avisos-meteorologicos/29480"
    # La lista es una copia hecha desde el Perú: lo que el SENAMHI cambió después no está.
    assert (red["channel"], red["retrievedAt"]) == ("relay-peru", "2026-12-25T03:46:54+00:00")
    assert red["text"] == "Leído de la lista de avisos del SENAMHI, copiada el 24 de diciembre a las 22:46 (hora de Lima)."


def test_warnings_are_listed_by_date_not_at_the_end_of_the_list():
    """Al final de la lista, en un teléfono, el rojo 537 quedaba 60 entradas más abajo que un reporte del día 19."""
    rows = SF.alerts(_history(), NOW, _table())
    at = [datetime.fromisoformat(r["date"].replace("Z", "+00:00")) for r in rows]
    assert at == sorted(at, reverse=True) and rows[-1]["source"] != SF.DIRECT


def test_without_maps_the_places_are_the_regions_the_title_names():
    red = _direct(SF.alerts(_history(), NOW, _table()))[537]  # «costa centro y sur»
    assert red["geo"]["method"] == "region" and {"Lima", "Arequipa", "Tacna"} <= {p["name"] for p in red["geo"]["places"]}


def test_with_maps_the_places_are_the_zones_with_the_highest_level_first():
    """El 537 salía con «Áncash, Lima, Callao» al lado de «Rojo»; lo rojo estaba en Arequipa, Moquegua y Tacna."""
    red = _direct(SF.alerts(_history(), NOW, _table()))[537]
    red["detail"] = {"zones": [{"from": "2026-12-26T05:00:00Z", "until": "2026-12-27T04:59:59Z",
                                "levels": {"3": ["230101", "040101", "180101"], "2": ["110101"], "1": ["020101", "150101"]}}]}
    coen = {"kind": "pronostico", "detail": red["detail"], "geo": {"method": "documento", "places": [{"code": "15"}]}}
    SF.places_from_zones([red, coen], NOW)
    assert red["where"] == ["Arequipa", "Moquegua", "Tacna"]
    assert [p["code"] for p in red["geo"]["places"]] == ["04", "18", "23", "11", "02", "15"]
    assert coen["geo"]["places"] == [{"code": "15"}]  # los departamentos que publicó el COEN se quedan


def test_a_carried_warning_names_the_places_of_the_day_it_is_read():
    """Una corrida sin la lista conserva el aviso con los departamentos de ayer; los de un día que ya pasó salen."""
    red = _direct(SF.alerts(_history(), NOW, _table()))[537]
    red["detail"] = {"zones": [{"from": f"2026-12-{d}T05:00:00Z", "until": f"2026-12-{d + 1}T04:59:59Z",
                                "levels": {"3": [there]}} for d, there in ((26, "040101"), (27, "150101"))]}
    for day, where in ((26, ["Arequipa", "Lima"]), (27, ["Lima"])):
        SF.places_from_zones([red], datetime(2026, 12, day, 12, tzinfo=timezone.utc))
        assert red["where"] == where


def test_the_run_names_the_places_of_the_zones(tmp_path, monkeypatch):
    """Sin ese paso de la corrida el 537 vuelve a nombrar Áncash, Lima y Callao al lado de «Rojo»."""
    red = _direct(SF.alerts(_history(), NOW, _table()))[537]
    red["detail"] = {"zones": [{"from": None, "until": "2099-01-01T00:00:00Z", "levels": {"3": ["230101", "040101"]}}]}
    monkeypatch.setattr(SF, "build", lambda *a, **kw: {"groups": [{"id": "alertas", "items": [red]}]})
    O.run(tmp_path / "out", None, offline=True, only=["igp-icen"])
    feed = json.loads((tmp_path / "out" / "feed.json").read_text(encoding="utf-8"))
    assert [r["where"] for r in O._alert_items(feed)] == [["Arequipa", "Tacna"]]


@pytest.mark.parametrize("days,num", [
    ("del 26 al 28", 537), ("del 27 al 27", 537), ("del 28 al 28", 537),  # dentro de los días del aviso
    ("del 25 al 28", None), ("del 26 al 29", None), ("del 28 al 29", None),  # dice un día que el aviso no tiene
])
def test_a_link_counts_when_the_days_of_the_message_fit_the_warning(days, num):
    rows = SF.alerts([_message(days)], NOW, _table())
    assert [n for n, who in _copied(rows).items() if who] == ([num] if num else [])
    assert [r.get("aviso") for r in rows if r["source"] == "news-senamhi-telegram"] == ([] if num else [None])


def test_a_message_that_links_another_warning_does_not_take_its_number():
    """Los dos mensajes reales del 5-11-2026: el de la selva (del 8 al 9) enlazó la página del aviso 456. Con el número
    equivocado, la copia más nueva tapaba el 456, rojo y vigente. La lista de ese día está escrita a mano."""
    def msg(k: int, title: str) -> dict:
        at = f"2026-11-05T22:{k}:00+00:00"
        return {"id": f"m{k}", "feed": "senamhi-telegram", "title": f"Aviso del SENAMHI: {title}", "hazards": [], "published": at,
                "summary": "Detalle en el sitio del SENAMHI (aviso meteorológico 29353).", "link": f"https://t.me/x/{k}", "first_seen": at}

    a456 = Aviso(id=29353, year=2026, num=456, title="PRECIPITACIONES EN LA COSTA Y SIERRA", issued=date(2026, 11, 5),
                 start=date(2026, 11, 6), end=date(2026, 11, 8), level="rojo")
    a457 = Aviso(id=29354, year=2026, num=457, title="LLUVIA EN LA SELVA – DÉCIMO QUINTO FRIAJE", issued=date(2026, 11, 5),
                 start=date(2026, 11, 8), end=date(2026, 11, 9), level="amarillo")
    news = [msg(33, "del 6 al 8 de noviembre, continuarán las precipitaciones en la costa y sierra."),
            msg(46, "del 8 al 9 de noviembre, se esperan lluvias en la selva, asociadas al décimo quinto friaje del año.")]
    rows = SF.alerts(news, datetime(2026, 11, 6, 15, tzinfo=timezone.utc), Table([a456, a457]))
    assert {(r["aviso"]["num"], r["phaseAtPublication"], r["copies"][0]["id"]) for r in rows} == {
        (456, "vigente", "alert-m33"), (457, "proxima", "alert-m46")}


def test_a_direct_warning_links_the_published_copy_of_the_list(tmp_path):
    """Sin página en el archivo de noticias, su copia archivada es la lista de la que se leyó."""
    feed = SF.build({}, {}, None, {}, news_items=_history(), now=NOW, avisos=_table())
    rel = O.archive_levels(archive.Writer(tmp_path), feed, _table())
    rows = O._alert_items(feed)
    assert (tmp_path / rel).read_bytes() == _table().body
    assert {r["archive"] for r in _direct(rows).values()} == {rel}
    assert all(r["archive"] != rel for r in rows if r["source"] != SF.DIRECT)


@pytest.mark.parametrize("at", ["2026-12-24T22:00:00+00:00", "2026-12-25T03:50:00+00:00"])  # antes y después de la copia
@pytest.mark.parametrize("days,what,folded", [
    ("del 26 al 28", "continuarán las precipitaciones en la costa centro y sur", True),
    ("del 26 al 26", "se esperan precipitaciones ligeras en la costa, nivel amarillo", True),
    ("del 26 al 28", "se esperan precipitaciones en la selva norte", False),
    ("del 26 al 28", "se esperan precipitaciones en la costa norte", False),
    ("del 26 al 28", "se esperan precipitaciones en la costa y la sierra", False),
    ("del 26 al 30", "continuarán las precipitaciones en la costa centro y sur", False),
    ("del 28 al 28", "se esperan precipitaciones en la costa centro y sur", True),
    ("del 26 al 28", "se prevé el incremento de la velocidad del viento en la selva norte", False),
    ("del 24 al 25", "se esperan precipitaciones en la costa centro y sur", False),
    # Un día más, escrito de otra forma que «del… al…»: se metía en el aviso y el día de más no se leía en ningún lado.
    ("hasta el 31", "continuarán las precipitaciones en la costa centro y sur", False),
    ("desde el 26 hasta el 31", "se esperan precipitaciones en la costa centro y sur", False),
    ("el miércoles 30", "se esperan precipitaciones en la costa centro y sur", False),
    ("del 26 al 28 de diciembre, y de nuevo del 30 al 31", "precipitaciones en la costa centro y sur", False),
    ("del 26 al 28 de diciembre, y el 24 y 31", "precipitaciones en la costa centro y sur", False),
    ("hasta el jueves 31, y no el 28", "precipitaciones en la costa centro y sur", False),
    ("el 27", "se esperan precipitaciones en la costa centro y sur", True),
    ("el 27 y 28", "se esperan precipitaciones en la costa centro y sur", True),
    ("del 26 al 28", "se esperan precipitaciones en Loreto y Ucayali", False),
    ("del 26 al 28", "se esperan precipitaciones en Arequipa y Tacna", True),
])
def test_a_message_never_changes_what_senamhis_list_says(days, what, folded, at):
    """Con el enlace del 537: su entrada, su lugar en el boletín y los demás avisos quedan como sin ese mensaje."""
    def seen(news: list[dict]):
        rows = SF.alerts(news, NOW, _table())
        ev = {e["key"]: e for e in B.events({"groups": [{"id": "alertas", "items": rows}]}, NOW)[0]}
        return rows, {n: {k: v for k, v in r.items() if k != "copies"} for n, r in _direct(rows).items()}, ev["senamhi-aviso-2026-537"]

    rows, listed, event = seen([_message(days, what, at=at), *_history()])
    assert (listed, event) == seen(_history())[1:]
    assert ("alert-m1" in [c["id"] for c in _direct(rows)[537].get("copies") or []]) is folded
    # Si no es el aviso, el mensaje sale aparte, sin su número ni su nivel: puede ser otro peligro de verdad.
    assert [(r.get("aviso"), r.get("severity")) for r in rows if r["id"] == "alert-m1"] == ([] if folded else [(None, None)])


@pytest.mark.parametrize("listed,said,folded", [
    ("amarillo", "aviso rojo por precipitaciones", False), ("naranja", "alerta de nivel rojo por precipitaciones", False),
    ("rojo", "aviso rojo por precipitaciones", True), ("rojo", "aviso amarillo por precipitaciones", True),
    ("amarillo", "precipitaciones", True), ("amarillo", "precipitaciones cerca del mar Rojo", True),
    ("naranja", "el aviso pasa de nivel naranja a rojo por precipitaciones", False), ("naranja", "alertas rojas por precipitaciones", False),
    ("naranja", "el aviso baja de nivel rojo a naranja por precipitaciones", True),
])
def test_a_message_with_a_higher_colour_than_the_list_is_its_own_entry(listed, said, folded):
    """La lista es una copia de hace horas: si el SENAMHI subió el aviso y lo dijo en su canal, ese texto se lee."""
    table = Table([replace(a, level=listed) for a in _table().avisos if a.num == 537])
    rows = SF.alerts([_message(what=f"{said} en la costa centro y sur")], NOW, table)
    assert (len(rows) == 1) is folded and _direct(rows)[537]["severity"]["label"].lower() == listed


def test_a_cold_spell_whose_message_names_the_rain_is_in_the_bulletin():
    """«Vigésimo friaje en la selva» no dice lluvias; su mensaje sí. Con solo el título, el aviso rojo no salía en el Boletín."""
    table = Table([replace(a, title="VIGÉSIMO FRIAJE EN LA SELVA") for a in _table().avisos if a.num == 537])
    event = lambda *news: B.events(_alerts(*SF.alerts(list(news), NOW, table)), NOW)[0]  # noqa: E731
    (ev,) = event(_message(what="se esperan lluvias intensas en la selva, asociadas al vigésimo friaje"))
    assert (ev["key"], ev["level"], ev["what"], "17" in ev["deps"]) == ("senamhi-aviso-2026-537", "Rojo", "lluvias intensas", True)
    assert event() == []


@pytest.mark.parametrize("n,kept", [("Aviso meteorológico N° 535 del SENAMHI", 535), ("Aviso meteorológico N° 534 del SENAMHI", 534)])
def test_a_bare_bulletin_does_not_turn_a_heat_or_wind_warning_into_rain(n, kept):
    """Del titular a secas se lee «emergencia», que el Boletín dice «lluvias en curso»: anunciaba el calor del 535 como
    «Nuevo aviso rojo del SENAMHI: lluvias en curso». En el archivo hay 14 boletines así de 11 avisos."""
    coen = {"id": "c", "feed": "indeci-coen-boletines", "title": n, "summary": "", "hazards": N.hazards(n), "link": "https://x.pe/c",
            "published": NOW.isoformat(), "first_seen": NOW.isoformat()}
    rows = SF.alerts([coen], NOW, _table())
    assert coen["hazards"] == ["emergencia"] and _direct(rows)[kept]["copies"]
    assert f"senamhi-aviso-2026-{kept}" not in {e["key"] for e in B.events(_alerts(*rows), NOW)[0]}


@pytest.mark.parametrize("num,extra", [(432, "Ica"), (435, "San Martín"), (439, "Ayacucho")])
def test_the_departments_of_a_real_bulletin_are_kept_whole_even_beyond_the_regions(num, extra):
    """Los PDF reales nombran un departamento que las regiones, aproximadas, no traen: no por eso son de otro aviso."""
    doc = D.read((FIX.parent / "documentos" / f"aviso-{num}.txt").read_text(encoding="utf-8"))
    aviso = Aviso(id=1, year=2026, num=num, title=doc["what"], issued=NOW.date(), start=NOW.date(), end=NOW.date() + timedelta(2), level="rojo")
    places = [{"code": c, "name": c, "level": "departamento"} for c in doc["codes"]]
    title = f"Aviso meteorológico N° {num} del SENAMHI: {doc['what'].lower()}"
    coen = {"id": "c", "feed": "indeci-coen-boletines", "title": title, "summary": "", "hazards": [], "link": "https://x.pe/c",
            "document": "https://x.pe/c.pdf", "geo": {"places": places}, "published": NOW.isoformat(), "first_seen": NOW.isoformat()}
    assert [p["code"] for p in _direct(SF.alerts([coen], NOW, Table([aviso])))[num]["geo"]["places"]] == doc["codes"]
    assert aviso.repeated_by(f"{title}, también en {extra}", None) and not aviso.repeated_by(f"{title}, también en Tumbes y Loreto", None)


@pytest.mark.parametrize("more", [
    "Según el PDF del COEN (departamentos expuestos): Áncash, Lima, Ica, Arequipa, Huancavelica.", "Emitido el 24/12/2026.",
    "Es la extensión del aviso 529 del 21 de diciembre.", "Atención 24/7 de la Cruz Roja.", "Humedad hasta el 95 %.",
    "Amarillo: cuidado; naranja: peligro; rojo: peligro extremo.",
])
def test_the_rest_of_the_message_does_not_take_a_repeat_out_of_its_warning(more):
    """Con el texto entero, el boletín del mismo aviso quedaba aparte y el Boletín lo anunciaba como «Nuevo aviso»."""
    table = Table([replace(a, level="naranja") for a in _table().avisos if a.num == 537])
    msg = _message()
    assert len(SF.alerts([{**msg, "summary": f"{more} {msg['summary']}"}], NOW, table)) == 1


def test_a_warning_without_a_region_or_a_level_takes_what_its_messages_say():
    """Lo que la lista no dice no sirve para descartar: ni el lugar, ni el color, ni los departamentos del PDF."""
    a = replace(next(x for x in _table().avisos if x.num == 537), title="PRIMER FRIAJE", level="")
    assert a.repeated_by("Aviso del SENAMHI: aviso rojo, primer friaje en Loreto y Ucayali", None)
    assert replace(a, title="PRECIPITACIONES EN PIURA").repeated_by("Precipitaciones en Piura", None)
    coen = {"id": "c", "feed": "indeci-coen-boletines", "title": "Aviso meteorológico N° 537 del SENAMHI", "summary": "", "hazards": [],
            "link": "https://x.pe/c", "document": "https://x.pe/c.pdf", "published": NOW.isoformat(), "first_seen": NOW.isoformat(),
            "geo": {"places": [{"code": "16", "name": "Loreto", "level": "departamento"}]}}
    red = _direct(SF.alerts([coen], NOW, Table([replace(a, level="rojo")])))[537]
    assert red["where"] == ["Loreto"]
    assert not repeats("Aviso: lluvia", None, "Lluvia el 27 de diciembre", None)  # sin días que comparar, sale aparte


def test_a_bulletin_with_more_days_than_the_list_is_the_same_warning_when_the_list_ends():
    """El COEN difunde el 528 alargado al 20 y la lista, de anoche, lo termina el 19: el 20 lleva el nivel de sus mapas."""
    a = Aviso(id=29471, year=2026, num=528, title="LLUVIA EN LA SELVA", issued=date(2026, 12, 17), start=date(2026, 12, 19),
              end=date(2026, 12, 19), level="amarillo")
    coen = {"id": "c", "feed": "indeci-coen-boletines", "summary": "", "hazards": ["lluvias"], "link": "https://x.pe/c",
            "title": "Aviso meteorológico N° 528 del SENAMHI: lluvia en la selva (vigencia: desde el sábado 19 al domingo 20 de diciembre)",
            "published": "2026-12-18T12:00:00+00:00", "first_seen": "2026-12-18T12:00:00+00:00"}
    rows = SF.alerts([coen], datetime(2026, 12, 20, 15, tzinfo=timezone.utc), Table([a]))
    I.apply(rows, _get({(528, 1): _map(528)}))
    assert [(r["id"], r["severity"]["label"]) for r in rows] == [("alert-c", "Nivel 2")] and "otherAviso" not in rows[0]


@pytest.mark.parametrize("said,fits", [
    ("31/12", False), ("28/12/2026", True), ("30 dic", False), ("27 dic.", True), ("hasta el 31", False), ("hasta el 28", True),
    ("primero de enero", False), ("1º de enero", False), ("26 de noviembre", False), ("emitido el 24 de diciembre", True), ("emitido el 24/12/2026", True),
    ("de 15 a 20 mm", True), ("15 de cada 20", True), ("", True),
])
def test_a_date_in_any_form_has_to_be_a_day_of_the_warning(said, fits):
    a = next(x for x in _table().avisos if x.num == 537)
    assert a.repeated_by(f"Aviso del SENAMHI: precipitaciones en la costa centro y sur, {said}", None) is fits


@pytest.mark.parametrize("said,fits", [
    ("la selva norte, centro y sur", False), ("la selva norte y sur", False), ("la selva norte", False), ("la selva sur", True),
    ("la selva", True), ("la selva sur y la sierra", False),
])
def test_a_message_that_names_more_parts_of_a_region_is_not_a_repeat(said, fits):
    """El COEN decía «selva norte, centro y sur» de un aviso de la «selva sur»: Loreto y ocho más no salían en ningún lado."""
    a = replace(next(x for x in _table().avisos if x.num == 537), title="LLUVIA EN LA SELVA SUR")
    assert a.repeated_by(f"Aviso meteorológico N° 537 del SENAMHI: lluvia en {said}", None) is fits


@pytest.mark.parametrize("said,label,fits", [
    ("sube de nivel amarillo a nivel rojo", "Rojo", False), ("baja de alerta roja a alerta naranja", "Naranja", True),
    ("del nivel rojo al naranja", "Naranja", True), ("aviso rojo", "Rojo", False), ("baja de nivel naranja a verde", "Verde", True),
    # «El SENAMHI mantiene un aviso de nivel rojo para Tumbes» (canal, 4-12-2026) quedaba sin nivel.
    ("aviso de nivel rojo", "Rojo", False), ("aviso de nivel naranja", "Naranja", True),
    ("aviso nivel rojo", "Rojo", False), ("baja de aviso de nivel rojo a nivel naranja", "Naranja", True),
    # El color al que pasa, sin «de … a …»: «el aviso amarillo sube a rojo» se leía amarillo.
    ("el aviso de nivel rojo baja a nivel naranja", "Naranja", True), ("el aviso amarillo sube a rojo", "Rojo", False),
])
def test_a_message_that_changes_the_color_counts_the_new_one(said, label, fits):
    """«Baja de alerta roja a alerta naranja» se leía rojo: salía una segunda entrada, roja, del mismo aviso naranja."""
    a = replace(next(x for x in _table().avisos if x.num == 537), level="naranja")
    title = f"Aviso meteorológico N° 537 del SENAMHI: precipitaciones en la costa sur, {said}"
    assert severity("indeci-coen", title, "")["label"] == label and a.repeated_by(title, None) is fits


def test_the_days_of_a_warning_that_crosses_the_year():
    a = replace(next(x for x in _table().avisos if x.num == 537), start=date(2026, 12, 30), end=date(2027, 1, 2))
    said = [a.repeated_by(f"Precipitaciones en la costa sur el {d}", None) for d in ("30 de diciembre", "2 de enero", "3 de enero", "2 de diciembre")]
    assert said == [True, True, False, False]


@pytest.mark.parametrize("codes", [["16"], ["02", "09", "10", "12", "15", "19"]])
def test_a_bulletin_of_other_departments_does_not_move_a_listed_warning(codes):
    """Sin mapas, los departamentos del PDF valen si están en las regiones del título; con Loreto, el rojo 537 de la costa
    dejaba de salir en Arequipa, Moquegua y Tacna."""
    pdf = {"document": "https://portal.indeci.gob.pe/x.pdf", "geo": {"places": [{"code": c, "name": c, "level": "departamento"} for c in codes]}}
    coen = {"id": "c", "feed": "indeci-coen-boletines", "title": "Aviso meteorológico N° 537 del SENAMHI", "summary": "", "hazards": [],
            "link": "https://portal.indeci.gob.pe/x", "published": NOW.isoformat(), "first_seen": NOW.isoformat(), **pdf}
    red = _direct(SF.alerts([coen], NOW, _table()))[537]
    assert red["copies"] and {"Arequipa", "Moquegua", "Tacna"} <= {p["name"] for p in red["geo"]["places"]}


def test_a_message_about_what_is_happening_is_not_a_copy_of_the_warning_it_cites():
    live = {"kind": "en-curso", "phaseAtPublication": "en-curso", "aviso": {"num": 537, "year": 2026}, "id": "x"}
    official = SF.direct_avisos(_table(), NOW)
    assert SF.fold_copies(official, [live]) == [live] and "copies" not in _direct(official)[537]
    live |= {"title": "SENAMHI, en este momento: lluvia en Loreto", "hazards": ["lluvias"], "date": "2026-12-25T03:00:00Z",
             "geo": {"places": [{"code": "16", "name": "Loreto", "level": "departamento"}]}}
    evs = {e["key"]: e for e in B.events(_alerts(*official, live), NOW)[0]}
    assert evs["x"]["deps"] == ["16"] and "16" not in evs["senamhi-aviso-2026-537"]["deps"]  # el 537 es de la costa


@pytest.mark.parametrize("listed", [True, False])
@pytest.mark.parametrize("what,same", [("se esperan lluvias en la costa sur", True), ("se esperan lluvias en la selva", False)])
def test_a_message_recognised_only_by_the_map_is_the_same_warning_in_the_bulletin_if_it_fits(listed, what, same):
    """Sin enlace y con otras palabras que la lista, o sin la lista: su número sale del mapa del 537, y su clave también
    (``avisoKey`` hace lo mismo en el mapa del sitio)."""
    days = [(f"2026-12-{d}T05:00:00Z", f"2026-12-{d + 1}T04:59:59Z", "Nivel 4") for d in (26, 27, 28)]
    msg = {**_message(what=what), "summary": ""}
    only = Table([a for a in _table().avisos if a.num == 537], _table().copy_at)
    rows = SF.alerts([msg], NOW, *((only, None) if listed else (None, _feed(avisos=only))))
    I.apply(rows, _meta_server({537: ("2", days)}))
    evs = B.events(_alerts(*rows), NOW)[0]
    assert len(rows) == 2 and [(e["key"], e["level"]) for e in evs] == [
        ("senamhi-aviso-2026-537", "Rojo"), *([] if same else [("alert-m1", "Nivel pendiente")])]


@pytest.mark.parametrize("listed,said,same", [
    ("PRECIPITACIONES EN LA COSTA CENTRO Y SUR", "", True),  # algunos boletines del COEN no dicen más que el número
    ("PRECIPITACIONES EN LA COSTA CENTRO Y SUR", ": precipitaciones en la costa centro y sur", True),
    ("PRECIPITACIONES EN LA COSTA CENTRO Y SUR", ": incremento de viento en la costa", False),
    ("Lluvia en la selva - primer friaje", ": descenso de temperatura en la selva", True),
    ("LLOVIZNA EN LA COSTA CENTRO Y SUR", ": llovizna y vientos fuertes en la costa", True),  # la llovizna no es un peligro conocido
    ("PRIMER FRIAJE", ": primer friaje, en la selva", True),  # el aviso no dice dónde
    ("PRECIPITACIONES EN LA COSTA CENTRO Y SUR", ": precipitaciones en la sierra sur", False),
    ("PRECIPITACIONES EN LA COSTA CENTRO Y SUR", ": precipitaciones en la costa centro y sur (vigencia: del 20 al 23)", False),
])
def test_a_bulletin_with_the_number_of_a_warning_but_another_hazard_place_or_days_is_not_that_warning(listed, said, same):
    table = Table([replace(a, title=listed) for a in _table().avisos if a.num == 537])
    days = {"from": "2026-12-20T05:00:00Z", "until": "2026-12-24T04:59:00Z"} if "del 20 al 23" in said else None
    found = table.find("indeci-coen", f"Aviso meteorológico N° 537 del SENAMHI{said}", "", "2026-12-25T01:00:00+00:00", days)
    assert (found.num if found else None) == (537 if same else None)


@pytest.mark.parametrize("now,there", [
    (datetime(2026, 12, 29, 4, 59, tzinfo=timezone.utc), True),   # 28 de diciembre, 23:59 en Lima: último minuto
    (datetime(2026, 12, 29, 5, 0, tzinfo=timezone.utc), False),   # medianoche en Lima: terminó
])
def test_a_direct_warning_lasts_until_midnight_in_lima_of_its_last_day(now, there):
    assert (537 in {r["aviso"]["num"] for r in SF.direct_avisos(_table(), now)}) is there


def test_without_the_table_nothing_is_invented():
    assert SF.direct_avisos(None, NOW) == []


def _feed(**kw) -> dict:
    return SF.build({}, {}, None, {}, news_items=_history(), now=kw.pop("now", NOW), **kw)


def test_a_run_without_the_list_keeps_the_warnings_still_in_force_and_announces_no_drop():
    """El boletín decía «Tacna baja de rojo a sin avisos» con el aviso rojo vigente, si una corrida no leía la lista."""
    before, later = _feed(avisos=_table()), datetime(2026, 12, 27, 12, tzinfo=timezone.utc)
    after = _feed(unlisted=before, now=later)
    assert {n: r["phaseAtPublication"] for n, r in _direct(O._alert_items(after)).items()} == {
        535: "vigente", 536: "vigente", 537: "vigente", 538: "vigente"}
    first = B.build(_feed(avisos=_table(), now=later), None, None, later)
    assert B.build(after, None, None, later, previous=first)["edition"] == first["edition"]  # nada que anunciar
    lost = B.build(_feed(unlisted={}, now=later), None, None, later, previous=first)
    assert "Tacna baja de rojo a sin avisos." in [c["text"] for c in lost["changes"]]  # lo que decía sin conservarlos


def test_a_carried_warning_ends_when_it_ends_and_yields_to_a_newer_copy():
    before = _feed(avisos=_table())
    assert _direct(O._alert_items(_feed(unlisted=before, now=datetime(2026, 12, 31, 5, tzinfo=timezone.utc)))) == {}
    newer = Table([a for a in _table().avisos if a.num == 537])
    O._alert_items(before).append({**_direct(O._alert_items(before))[535], "aviso": {"num": 1}})  # sin año: se ignora
    assert sorted(r["aviso"]["num"] for r in SF.carried_avisos(before, NOW, newer)) == sorted(OFFICIAL.keys() - {537})


def test_without_the_list_a_carried_warning_still_recognises_the_messages_that_repeat_it():
    """Sin la lista los mensajes no traen número: salían aparte, y el mismo aviso figuraba dos y tres veces."""
    before = _feed(avisos=_table())
    kept = json.dumps(before)
    after = O._alert_items(_feed(unlisted=before))
    assert _copied(after) == _copied(O._alert_items(before)) and json.dumps(before) == kept
    assert [r["title"] for r in after if r["source"] != SF.DIRECT and r["title"].startswith("Aviso ") and "SENAMHI" in r["title"]
            and r["phaseAtPublication"] in SF.IN_FORCE and "hidrol" not in r["title"]] == []


def test_without_the_list_a_new_bulletin_that_names_a_carried_warning_goes_inside_it():
    before, bare = _feed(avisos=_table()), "Aviso meteorológico N° 537 del SENAMHI"
    rain = f"{bare}: precipitaciones en la costa centro y sur (vigencia: del"
    said = {"m1": bare, "m2": f"{bare}: lluvia en la selva", "m3": bare.replace("537", "540"),
            "m4": f"{rain} 26 al 28 de diciembre)", "m5": f"{rain} 26 al 30 de diciembre)"}
    news = [{**_message(), "id": k, "feed": "indeci-coen-boletines", "title": t, "summary": "", "link": f"https://x.pe/{k}"} for k, t in said.items()]
    rows = SF.alerts(news, NOW, None, before)
    assert {"alert-m1", "alert-m4"} <= {c["id"] for c in _direct(rows)[537]["copies"]}
    assert sorted(r["id"] for r in rows if r["source"] != SF.DIRECT) == ["alert-m2", "alert-m3", "alert-m5"]


@pytest.mark.parametrize("days,page,inside", [("del 26 al 28", 29480, True), ("del 26 al 30", 29480, False), ("del 26 al 28", 2948, False)])
def test_without_the_list_a_new_message_that_links_a_carried_warning_goes_inside_it(days, page, inside):
    """Quedaba aparte, sin nivel, y el Boletín anunciaba «Nuevo aviso del SENAMHI (nivel pendiente)»."""
    before = _feed(avisos=_table())
    rows = SF.alerts([_message(days, page=page)], NOW, None, before)
    assert ("alert-m1" in [c["id"] for c in _direct(rows)[537]["copies"]]) is inside
    assert ("alert-m1" in [r["id"] for r in rows]) is not inside


def test_a_message_with_the_number_of_another_warning_or_year_is_never_a_copy():
    """Una copia guardada del 537 que la lista ya numera 540, y el 537 de otro año: la numeración vuelve a 1 cada enero."""
    official = _direct(SF.direct_avisos(_table(), NOW))[537]
    official["copies"] = [{"id": "x", "name": "SENAMHI"}]
    row = lambda num, year: {"id": "x", "kind": "pronostico", "title": "t", "source": "news-senamhi-telegram", "institution": "SENAMHI",  # noqa: E731
                             "aviso": {"num": num, "year": year}}
    for r in (row(540, 2026), row(537, 2027)):
        assert SF.fold_copies([official], [r]) == [r]
    assert SF.fold_copies([official], [row(537, 2026)]) == []
    # Una copia sin institución no detiene el Boletín.
    assert B.also_by({"institution": "SENAMHI", "copies": [{"id": "x"}, {"institution": "INDECI"}]}) == ["INDECI"]


@pytest.mark.parametrize("copies", ["x", 5, True, {"id": "a"}, [None], [{}], [{"institution": "INDECI"}], [{"id": ["a"]}],
                                    [{"id": "a", "institution": ["INDECI"]}], [{"id": "a", "hazards": "lluvias"}],
                                    [{"id": "a", "hazards": [["lluvias"]]}]])
def test_a_broken_entry_of_the_previous_publication_never_stops_the_run(copies):
    before = _feed(avisos=_table())
    _direct(O._alert_items(before))[537]["copies"] = copies
    after = _feed(unlisted=before)
    assert set(_direct(O._alert_items(after))) == set(OFFICIAL) and B.build(after, None, None, NOW)["events"]
    assert _direct(O._alert_items(after))[537]["copies"] == []


def test_a_good_message_of_the_previous_publication_is_kept_whole():
    before = _feed(avisos=_table())
    kept = [r.get("copies") for r in (_direct(O._alert_items(f))[533] for f in (before, _feed(unlisted=before)))]
    assert kept[0] == kept[1] and len(kept[0]) == 2 and all(c["hazards"] for c in kept[0])


def test_a_previous_entry_without_dates_is_not_kept_because_nobody_knows_when_it_ends():
    before = _feed(avisos=_table())
    _direct(O._alert_items(before))[537]["valid"] = None
    assert set(_direct(O._alert_items(_feed(unlisted=before)))) == OFFICIAL.keys() - {537}


def _list_with(**fields) -> Table:
    """La lista del 25-12 con esos campos cambiados en el aviso 537."""
    env = json.loads(_table().body)
    env["data"] = [{**i, **(fields if i["number"] == 537 else {})} for i in env["data"]]
    body, shape = json.dumps(env).encode(), Shape(form="api-peru")
    return Table(A.parse([body], shape), "2026-12-27T03:46:54+00:00", body, shape)


@pytest.mark.parametrize("table,name,left", [
    (_list_with(activeEndDate="por definir"), "(incompleta)", {535, 536, 537, 538}),
    (Table([], "2026-12-27T03:46:54+00:00", b"", Shape(form="api-peru")), "(vacía)", {535, 536, 537, 538}),
    (_list_with(level="1"), None, {535, 536, 538}),  # la lista entera dice que ya no es aviso: se le cree
])
def test_an_unreadable_row_or_an_empty_list_does_not_end_a_red_warning(table, name, left):
    """Con una sola fila ilegible el rojo 537 desaparecía y el boletín decía «Arequipa baja de rojo a sin avisos»."""
    class Prev:
        def get(self, _name, carry=False):
            return _feed(avisos=_table())

    later = datetime(2026, 12, 27, 12, tzinfo=timezone.utc)
    feed = _feed(avisos=table, unlisted=O._feed_before_the_list(table, object(), Prev()), now=later)
    assert set(_direct(O._alert_items(feed))) == left
    log = O.EventLog()
    SF._partial_table(table, log)
    assert [e.code for e in log.events] == (["senamhi-avisos-partial"] if name else [])
    failed = B.build(feed, None, None, later)["sources"]["failed"]
    assert failed == ([f"SENAMHI · Lista de avisos meteorológicos {name}"] if name else [])


def test_an_incomplete_list_still_decides_about_the_warnings_it_does_bring():
    """El 538 terminó según la lista de hoy: la copia de ayer, que lo daba vigente hasta el 28, no lo trae de vuelta."""
    later = datetime(2026, 12, 27, 12, tzinfo=timezone.utc)
    table = _list_with(activeEndDate="por definir")
    table = Table([replace(a, end=date(2026, 12, 26), end_at=None) if a.num == 538 else a for a in table.avisos],
                  table.copy_at, table.body, table.shape)
    assert set(_direct(O._alert_items(_feed(avisos=table, unlisted=_feed(avisos=_table()), now=later)))) == {535, 536, 537}


@pytest.mark.parametrize("levels,live,kept", [(None, True, {"groups": []}), (None, False, None), (_table(), True, None)])
def test_the_previous_feed_is_only_used_when_a_live_run_lost_the_list(levels, live, kept):
    class Prev:
        def get(self, name, carry=False):
            return {"groups": []} if name == "feed.json" else None

    assert O._feed_before_the_list(levels, object() if live else None, Prev()) == kept


def test_a_list_that_was_not_read_is_named_among_the_sources_that_failed():
    """Sin la lista, el boletín decía «Arequipa baja de rojo…» y ninguna fuente figuraba como caída."""
    feed = _feed(unlisted={})
    (group,) = [g for g in feed["groups"] if g["id"] == "alertas"]
    assert [(s["name"], s["ok"]) for s in group["sources"]] == [("SENAMHI · Lista de avisos meteorológicos", False)]
    assert B.build(feed, None, None, NOW)["sources"]["failed"] == ["SENAMHI · Lista de avisos meteorológicos"]


def test_a_page_that_says_the_warning_is_over_is_believed():
    a = replace(next(x for x in _table().avisos if x.num == 537), current=False)
    assert SF.direct_avisos(Table([a]), NOW) == []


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
    lima = (now - timedelta(minutes=k, hours=5)).strftime("%d/%m/%Y a las %H:%M")
    return {"id": f"r{k}", "feed": "indeci-coen", "title": f"Lluvias intensas afectan viviendas en el distrito {k}",
            "summary": f"Ocurrió el {lima} h.", "link": f"https://portal.indeci.gob.pe/r/{k}", "published": at, "first_seen": at, "hazards": ["lluvias"]}


@pytest.mark.parametrize("now,phase,at_least", [
    (NOW, "vigente", 4),
    (datetime(2026, 12, 22, 23, 0, tzinfo=timezone.utc), "proxima", 4),  # 530 a 533, emitidos y sin empezar
    (NOW, "en-curso", 2),  # un río y un volcán en naranja
])
def test_newer_damage_reports_never_push_out_a_warning_in_force(now, phase, at_least):
    then = [i for i in _history() if i["published"] <= now.isoformat()]
    crowd = [_report(k, now) for k in range(200)]
    live = [{r["id"] for r in SF.alerts(items, now, None) if r["phaseAtPublication"] == phase} for items in (then, crowd + then)]
    assert len(live[0]) >= at_least and live[1] == live[0]


def test_newer_damage_reports_never_push_out_a_forecast_that_awaits_the_next():
    """El de quebradas terminó el 24 a las 12:00 de Lima y a las 22:58 no había otro: el Boletín debe saberlo (``boletin.lapsed``)."""
    ended = [{r["id"] for r in SF.alerts(items, NOW, None) if r["source"] == "news-senamhi-quebradas"}
             for items in (_history(), [_report(k) for k in range(200)] + _history())]
    assert len(ended[0]) >= 3 and ended[1] == ended[0]


def test_the_limit_still_holds_for_what_is_over_and_keeps_the_newest():
    old = NOW - timedelta(hours=SF.REPORT_HOURS, minutes=1)
    rows = SF.alerts([_report(k, old) for k in range(200)], NOW, None)
    assert [r["id"] for r in rows] == [f"alert-r{k}" for k in range(SF.ALERTS_MAX)]


def test_the_boletin_counts_every_damage_report_of_the_last_hours_and_not_the_ones_that_fit():
    """Con 203 reportes en 72 horas el Boletín decía 60, y las cuentas por departamento salían de esos 60."""
    at = [("20", "Piura"), ("13", "La Libertad")]
    crowd = [{**_report(20 * k), "geo": {"places": [{"code": at[k % 2][0], "level": "departamento", "name": at[k % 2][1], "confidence": 1}]}}
             for k in range(203)]  # uno cada 20 minutos: 68 horas
    doc = B.build({"groups": [{"id": "alertas", "items": SF.alerts(crowd + _history(), NOW, None)}]}, {}, None, NOW)
    said = {s["code"]: s["reports"] for s in doc["segments"]}
    own = [r for r in doc["reports"] if "/r/" in r["url"]]
    assert {r["fact"] for r in own} == {"reciente"}
    assert doc["counts"]["reportes72h"] + doc["counts"]["reportesOtros"] == len(doc["reports"])
    assert said["20"] >= 102 and said["13"] >= 101


def test_every_hazard_and_place_of_a_report_is_published():
    """Se publicaban tres: quien filtraba por el cuarto peligro no veía el reporte, y nada decía que faltaba."""
    hazards = ["lluvias", "huaico", "inundacion", "viento", "calor"]
    places = [{"code": c, "level": "departamento", "name": n} for c, n in (("02", "Áncash"), ("13", "La Libertad"), ("15", "Lima"), ("20", "Piura"))]
    [row] = SF.alerts([{**_report(1), "hazards": ["enso", *hazards, "emergencia"], "places": places}], NOW, None)
    assert row["hazards"] == hazards and row["where"] == ["Áncash", "La Libertad", "Lima", "Piura"]


def test_the_aftershocks_do_not_push_out_the_quake_that_caused_them():
    def quake(k, mag, hours):
        at = (NOW - timedelta(hours=hours)).isoformat()
        return {"id": f"q{k}", "feed": "usgs-sismos", "title": f"Sismo de magnitud {mag} a 40 km al SO de Camaná, Perú", "summary": "",
                "link": f"https://earthquake.usgs.gov/{k}", "published": at, "first_seen": at, "hazards": ["sismo"]}
    rows = SF.alerts([quake("mayor", "8.4", 120), quake("otro", "7.9", 121)] + [quake(k, "4.6", k) for k in range(100)], NOW, None)
    ids = [r["id"] for r in rows]
    assert len(ids) == SF.ALERTS_MAX and ids[-2:] == ["alert-q58", "alert-qmayor"]


def test_the_limit_never_drops_warnings_even_if_they_alone_exceed_it():
    rows = [((k,), {"phaseAtPublication": "vigente"}) for k in range(SF.ALERTS_MAX + 5)] + \
        [((k,), {"phaseAtPublication": "ocurrido"}) for k in range(100, 100 + 2 * SF.PAST_MIN)]
    phases = Counter(level["phaseAtPublication"] for _, level in SF._fit(rows))
    assert phases == {"vigente": SF.ALERTS_MAX + 5, "ocurrido": SF.PAST_MIN}  # y lo recién ocurrido no se queda sin lugar


# ---------------------------------------------------------------------------
# Hora de vigencia, zonas y boletín
# ---------------------------------------------------------------------------
def test_the_hour_a_warning_starts_is_the_one_senamhi_gives():
    # El aviso 534 (viento) empezó el 24 a las 10:00 en Lima, no a medianoche como se lee en sus mensajes («del 24 al 26»).
    rows = [x for x in SF.alerts(_history(), NOW, _table()) if (x.get("aviso") or {}).get("num") == 534]
    assert [r["valid"]["from"] for r in rows] == ["2026-12-24T15:00:00Z"] and len(rows[0]["copies"]) == 2


def test_a_warning_senamhi_extends_stays_in_force():
    """El COEN lo difundió hasta el 26; si la lista del SENAMHI lo alarga al 28, sigue vigente el 27."""
    later = [replace(a, end=date(2026, 12, 28), end_at=None) if a.num == 534 else a for a in _table().avisos]
    rows = SF.alerts(_history(), datetime(2026, 12, 27, 12, tzinfo=timezone.utc), Table(later))
    assert "vigente" in {r["phaseAtPublication"] for r in rows if (r.get("aviso") or {}).get("num") == 534}


@pytest.mark.parametrize("days,published", [
    ("del 23 al 27", "2026-12-25T15:00:00+00:00"),  # posterior a la copia: puede que el SENAMHI lo haya alargado
    ("del 23 al 27", "2026-12-24T15:00:00+00:00"), ("del 22 al 25", "2026-12-25T15:00:00+00:00"),
])
def test_a_message_that_says_more_than_the_list_is_its_own_entry(days, published):
    """Con el enlace del 532 (costa y sierra, del 23 al 25). Metido en el aviso, el día de más no se leía en ninguna parte; y si
    alargaba el aviso, un enlace equivocado movía el fin de un aviso rojo."""
    msg = _message(days, "continuarán las precipitaciones en la costa y la sierra", 29475, published)
    now = datetime(2026, 12, 25, 17, tzinfo=timezone.utc)
    rows = SF.alerts([msg], now, _table())
    assert _direct(rows) == _direct(SF.alerts([], now, _table()))
    (apart,) = _apart(rows)
    assert (apart["title"], apart["phaseAtPublication"], "aviso" in apart, apart["severity"]) == (msg["title"], "vigente", False, None)


@pytest.mark.parametrize("timed,start", [(True, "2026-12-26T05:00:00Z"), (False, "2026-12-28T05:00:00Z")])
def test_a_message_takes_the_dates_of_the_list_when_the_list_gives_the_hour(timed, start):
    """Lo que se lee de un mensaje de un aviso que ya terminó: su entrada de la lista ya no está."""
    a537 = next(a for a in _table().avisos if a.num == 537)
    table = Table([a537 if timed else replace(a537, start_at=None, end_at=None)])
    m = _message("del 28 al 28")
    read = assess("senamhi-telegram", m["title"], m["summary"], m["published"], NOW, table)
    assert (read["aviso"]["num"], read["valid"]["from"]) == (537, start)


def test_a_message_without_a_link_is_the_warning_of_its_days_among_those_with_the_same_words():
    a537 = next(a for a in _table().avisos if a.num == 537)
    last_week = replace(a537, id=1, num=500, start=date(2026, 12, 19), end=date(2026, 12, 21), start_at=None, end_at=None)
    m = {**_message(), "summary": ""}
    assert [n for n, who in _copied(SF.alerts([m], NOW, Table([last_week, a537]))).items() if who] == [537]


def test_a_message_that_lasts_longer_than_the_warning_is_still_there_when_the_warning_ends():
    msg = _message("del 23 al 27", "continuarán las precipitaciones en la costa y la sierra", 29475)
    rows = SF.alerts([msg], datetime(2026, 12, 27, 17, tzinfo=timezone.utc), _table())
    assert 532 not in _direct(rows) and [r["phaseAtPublication"] for r in _apart(rows)] == ["vigente"]


@pytest.mark.parametrize("coen", ["precipitaciones del 26 al 28 de diciembre", "precipitaciones del 20 al 23 de diciembre", None])
def test_a_warning_with_impossible_dates_stays_whatever_a_message_says(coen):
    """Con el fin antes del comienzo no se sabe cuándo termina: tomaba los días del mensaje, y uno ya pasado lo quitaba."""
    broken = Table([replace(a, start=a.end, end=a.start, start_at=None, end_at=None) for a in _table().avisos if a.num == 537],
                   _table().copy_at)
    news = [{**_message(), "feed": "indeci-coen", "title": f"Aviso meteorológico N° 537 del SENAMHI: {coen}"}] if coen else []
    red = _direct(SF.alerts(news, NOW, broken))[537]
    assert (red["valid"], red["phaseAtPublication"], "copies" in red) == (None, "vigente", False)
    # Mientras la lista lo tenga por vigente, lo está: el boletín y el mapa lo leen con las mismas horas.
    later = NOW + timedelta(days=3)
    red = _direct(SF.alerts(news, later, broken))[537]
    assert [red["phaseAtPublication"], B.phase(red, later), B.phase(red, later + timedelta(hours=26))] == ["vigente", "vigente", "vencida"]
    gone = Table([replace(broken.avisos[0], current=None)])  # la página no dice si sigue vigente: un día desde que se emitió
    assert 537 not in _direct(SF.alerts(news, later, gone))


def test_an_entry_without_a_number_never_takes_in_other_messages():
    odd, msg = {"id": "a", "aviso": {"num": 1}}, {"id": "b", "kind": "pronostico"}
    assert SF.fold_copies([odd], [msg]) == [msg] and odd == {"id": "a", "aviso": {"num": 1}}


def test_a_list_without_hours_takes_whole_days():
    days = Table([replace(a, start_at=None, end_at=None) for a in _table().avisos], _table().copy_at)
    assert _direct(SF.alerts([_message("del 26 al 27")], NOW, days))[537]["valid"]["until"][:10] == "2026-12-29"


FULL = ("2026-12-26T05:00:00Z", "2026-12-29T04:59:00Z")


@pytest.mark.parametrize("start,end,valid", [
    ("2026-12-26T00:00:00", "2026-12-28T23:59:59", ("2026-12-26T05:00:00Z", "2026-12-29T04:59:59Z")),
    ("2026-12-26", "2026-12-28", FULL),  # sin hora: días completos
    ("2026-12-26T00:00:00", "2026-12-28T00:00:00", FULL),  # la medianoche es un día sin hora
    ("26/12/2026 00:00 horas", "28/12/2026 23:59 hrs", FULL),
    ("26/12/2026 00:00 horas", "28/12/2026 23:59:59 horas", FULL),
    ("26/12/2026 00:00 horas", "28/12/2026 24:00 horas", FULL),
    ("26/12/2026 12:00 a. m.", "28/12/2026 11:59 p. m.", FULL),
    ("26/12/2026 12:00:00 a. m.", "28/12/2026 11:59:59 p. m.", FULL),
    ("2026-12-26 00:00 horas", "2026-12-28 23:59 horas", FULL),
    ("28/12/2026 18:00 horas", "28/12/2026 06:00 horas", ("2026-12-28T05:00:00Z", FULL[1])),  # termina antes de empezar
])
def test_a_date_without_an_hour_covers_the_whole_last_day(start, end, valid):
    item = {"id": 1, "number": 9, "year": 2026, "title": "X", "level": "3", "startDate": start, "endDate": end}
    (a,) = A.parse([json.dumps({"status": True, "data": [item]}).encode()])
    (r,) = SF.direct_avisos(Table([a]), NOW)
    assert (r["valid"]["from"], r["valid"]["until"]) == valid


@pytest.mark.parametrize("copied", ["0001-01-01T00:00:00Z", "9999-12-31T23:59:59-12:00", None])
def test_a_copy_without_a_real_date_is_published_without_it(copied):
    rows = SF.direct_avisos(Table(_table().avisos, copied, b"", Shape(form="api-peru")), NOW)
    assert {r["text"] for r in rows} == {"Leído de la lista de avisos del SENAMHI."} and "retrievedAt" not in rows[0]


@pytest.mark.parametrize("field,value,left", [
    ("id", float("inf"), 8),
    ("publishedDate", "0001-01-01T00:00:00Z", 9),  # emisión sin llenar: el aviso sale, con la fecha en que empieza
    ("activeEndDate", "31/12/9999 23:59 horas", 8),
    ("activeEndDate", "9999-12-31T23:59:59", 8),
])
def test_an_impossible_date_never_stops_the_publication(field, value, left):
    env = json.loads(_table().body)
    env["data"][0][field] = value
    body, shape = json.dumps(env).encode(), Shape(form="api-peru")
    rows = SF.direct_avisos(Table(A.parse([body], shape), None, body, shape), NOW)
    assert (len(rows), shape.bad) == (left, 9 - left)


def test_the_title_is_published_in_one_line_without_control_characters():
    env = json.loads(_table().body)
    env["data"] = [{**env["data"][0], "title": "LLUVIA\r\nBcc: x\u202e EN LA  SELVA" + "A" * 5000}]
    (a,) = A.parse([json.dumps(env).encode()])
    assert a.title.startswith("LLUVIA Bcc: x EN LA SELVA") and len(a.title) == A.TITLE_MAX


def test_a_direct_warning_gets_the_zones_of_its_own_map():
    a = Aviso(id=29471, year=2026, num=528, title="LLUVIA EN LA SELVA", issued=date(2026, 12, 17), start=date(2026, 12, 19),
              end=date(2026, 12, 19), level="amarillo")
    rows = SF.direct_avisos(Table([a]), datetime(2026, 12, 19, 12, tzinfo=timezone.utc))
    assert I.apply(rows, _get({(528, 1): _map(528)}))["read"] == 1
    assert {PROV[c[:4]] for c in rows[0]["detail"]["zones"][0]["levels"]["1"]} == SENAMHI_528_M1
    assert "levelConflict" not in rows[0]


def test_an_entry_that_stayed_outside_a_listed_warning_does_not_take_its_level():
    """El nivel de los mapas del 528 llegaba, por el número del titular, a un boletín que habla de otra cosa."""
    a = Aviso(id=29471, year=2026, num=528, title="LLUVIA EN LA SELVA", issued=date(2026, 12, 17), start=date(2026, 12, 19),
              end=date(2026, 12, 19), level="amarillo")
    (row,) = SF.direct_avisos(Table([a]), datetime(2026, 12, 19, 12, tzinfo=timezone.utc))
    other = {"id": "c", "source": "news-indeci-coen", "kind": "pronostico", "valid": row["valid"], "phaseAtPublication": "vigente",
             "title": "Aviso meteorológico N° 528 del SENAMHI: incremento de viento en la costa"}
    alone = dict(other)
    maps = _get({(528, 1): _map(528)})
    I.apply(rows := [other, row], maps)
    I.apply([alone], maps)
    assert ["severity" in r and "detail" in r for r in (*rows, alone)] == [False, True, True]  # sin la lista no hay con qué comparar
    now_happening = {**alone, "kind": "en-curso", "aviso": row["aviso"], "severity": None}
    I.apply([now_happening], maps)
    assert now_happening["severity"] is None  # «en este momento…» no es el aviso que cita


def test_a_bulletin_that_was_not_the_warning_does_not_become_it_when_the_warning_ends():
    """El 537 terminó el 28 y ya no está en la lista: el boletín de vientos con ese número no toma el nivel de sus mapas."""
    at = "2026-12-28T12:00:00+00:00"
    coen = {"id": "c", "feed": "indeci-coen-boletines", "summary": "", "hazards": ["vientos"], "link": "https://portal.indeci.gob.pe/x",
            "title": "Aviso meteorológico N° 537 del SENAMHI: incremento de viento en la selva (vigencia: del 26 al 31 de diciembre)",
            "published": at, "first_seen": at}
    rows = SF.alerts([coen], datetime(2026, 12, 29, 12, tzinfo=timezone.utc), _table())
    (row,) = [r for r in rows if r["id"] == "alert-c"]
    assert row["otherAviso"] is True and I.aviso_number(row) is None
    assert I.aviso_number({k: v for k, v in row.items() if k != "otherAviso"}) == 537


def test_a_warning_about_to_start_also_gets_its_zones():
    a = Aviso(id=29471, year=2026, num=528, title="LLUVIA EN LA SELVA", issued=date(2026, 12, 17), start=date(2026, 12, 19),
              end=date(2026, 12, 19), level="amarillo")
    rows = SF.direct_avisos(Table([a]), datetime(2026, 12, 18, 12, tzinfo=timezone.utc))
    I.apply(rows, _get({(528, 1): _map(528)}))
    assert rows[0]["phaseAtPublication"] == "proxima" and rows[0]["detail"]["zones"]


def test_the_bulletin_counts_the_rain_warnings_once_and_leaves_heat_out():
    feed = {"groups": [{"id": "alertas", "items": SF.alerts(_history(), NOW, _table())}]}
    keys = Counter(e["key"] for e in B.events(feed, NOW)[0])
    assert {n: keys[f"senamhi-aviso-2026-{n}"] for n in OFFICIAL} == {
        530: 0, 531: 0, 532: 1, 533: 1, 534: 0, 535: 0, 536: 0, 537: 1, 538: 1}


def test_a_cancelled_warning_is_marked_not_painted():
    a = replace(next(x for x in _table().avisos if x.num == 537), cancelled=True)
    rows = SF.direct_avisos(Table([a]), NOW)
    (ev,) = B.events({"groups": [{"id": "alertas", "items": rows}]}, NOW)[0]
    assert ev["phase"] == "cancelado" and rows[0]["text"].startswith("El SENAMHI canceló este aviso.")


@pytest.mark.parametrize("order", list(itertools.permutations(range(3))))
def test_the_bulletin_takes_the_hazard_and_the_dates_from_senamhis_list_whatever_comes_first(order):
    """La clave del mensaje sale del mapa del 537, y su texto habla de otra cosa."""
    red = _direct(SF.alerts(_history(), NOW, _table()))[537]
    msg = {**{k: v for k, v in red.items() if k != "aviso"}, "id": "alert-x", "source": "news-senamhi-telegram",
           "hazards": ["oleaje"], "title": "Aviso del SENAMHI: oleaje", "valid": {**red["valid"], "until": "2026-12-26T06:00:00Z"},
           "severity": {**red["severity"], "rank": 1, "label": "Nivel 2", "basis": "nivel del mapa del aviso N° 537-2026"}}
    indeci = {**msg, "id": "alert-y", "institution": "INDECI"}
    items = [red, msg, indeci]
    (ev,) = B.events({"groups": [{"id": "alertas", "items": [items[i] for i in order]}]}, NOW)[0]
    assert (ev["what"], ev["level"], ev["rank"], ev["until"][:16], ev["alsoBy"]) == (
        "lluvias intensas", "Rojo", 3, "2026-12-29T04:59", ["INDECI"])
    # Entre dos mensajes del SENAMHI, el primero de la lista, que es el más nuevo.
    (ev,) = B.events({"groups": [{"id": "alertas", "items": [msg, {**msg, "id": "alert-z", "hazards": ["lluvias"]}]}]}, NOW)[0]
    assert ev["what"] == "oleaje anómalo"


def _listed_533_and_its_messages() -> tuple[dict, list[dict]]:
    """El 533 de la lista, con las zonas de sus tres mapas, y los mensajes que lo repiten y no se metieron en él: el del
    SENAMHI y el del INDECI, sin mapas, con el nivel más alto para todo lugar que nombran y la vigencia de un día más."""
    red = _direct(SF.alerts(_history(), NOW, _table()))[533]
    red["detail"] = {"zones": AVISOS[0]["detail"]["zones"]}
    SF.places_from_zones([red], NOW)
    msg = {**{k: v for k, v in red.items() if k not in ("aviso", "detail", "copies")}, "id": "alert-x", "source": "news-senamhi-telegram",
           "geo": AVISOS[0]["geo"], "valid": {**red["valid"], "until": "2026-12-28T04:59:00Z"},
           "severity": {**red["severity"], "basis": "nivel del mapa del aviso N° 533-2026"}}
    return red, [msg, {**msg, "id": "alert-y", "institution": "INDECI", "source": "news-indeci-coen-boletines"}]


def _alerts(*rows: dict) -> dict:
    return {"groups": [{"id": "alertas", "items": list(rows)}]}


def _apart_from_who_repeats_it(doc: dict) -> tuple:
    """Lo que un mensaje que repite un aviso no debe cambiar del Boletín: el nivel y el fin en cada departamento, los plazos,
    los momentos y los datos del aviso."""
    return ([(s["code"], s["rank"], s["until"]) for s in doc["segments"]], doc["timeline"], [m["at"] for m in doc["moments"]],
            [{k: v for k, v in e.items() if k not in ("alsoBy", "places")} for e in doc["events"]])


def _by_hour(red: dict, times: list[datetime]) -> list[dict[str, int]]:
    """El nivel de cada departamento a cada hora, contado de las zonas del aviso 533."""
    want = [_expected([red], t) for t in times]
    assert [list(w.values()).count(3) for w in want] == [5, 3, 2]
    return want


@pytest.mark.parametrize("order", [(0,), (0, 1, 2), (1, 0, 2), (2, 1, 0)])
def test_a_message_that_repeats_a_warning_changes_no_level_of_any_place_at_any_hour(order, tmp_path):
    """El nivel por lugar y día y la entrada única, juntos: rojo en cinco departamentos el 24, en tres el 25 y en dos el 26,
    con o sin mensajes que lo repitan, en el Boletín, en sus plazos y en el mapa. Lo esperado se cuenta de las zonas."""
    red, messages = _listed_533_and_its_messages()
    feed = _alerts(*([red, *messages][i] for i in order))
    doc, alone = B.build(feed, None, None, NOW), B.build(_alerts(red), None, None, NOW)
    assert _apart_from_who_repeats_it(doc) == _apart_from_who_repeats_it(alone)
    # Mientras el aviso rige: pasada la vigencia queda lo último, atenuado (T64).
    times = [NOW, *(_utc(m["at"]) for m in alone["moments"])][:3]
    want = _by_hour(red, times)
    assert [_rated(_at(doc, t)) for t in times] == want
    assert [r["mapa"] for r in _sitio(tmp_path, doc, feed, times)] == want


def test_a_message_without_the_number_is_the_same_warning_in_the_bulletin():
    """Su nivel sale del mapa del aviso 537: la clave también (``avisoKey`` hace lo mismo en el mapa del sitio)."""
    rows = SF.alerts(_history(), NOW, _table())
    red = _direct(rows)[537]
    msg = {k: v for k, v in red.items() if k != "aviso"}
    msg.update(id="alert-x537", source="news-senamhi-telegram",
               severity={**red["severity"], "basis": "nivel más alto de los 3 mapas del aviso N° 537-2026 en el GeoServer"})
    keys = [e["key"] for e in B.events({"groups": [{"id": "alertas", "items": [red, msg]}]}, NOW)[0]]
    assert keys == ["senamhi-aviso-2026-537"]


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
    ("Aviso del SENAMHI: del 26 al 28 de diciembre, no se esperan lluvias en la costa.", False),
    ("Aviso del SENAMHI: del 26 al 28 de diciembre, disminuirán las lluvias en la selva.", False),
    ("Aviso del SENAMHI: del 8 al 9 de enero, cesarán las lluvias en la costa.", False),
    ("Aviso del SENAMHI: del 8 al 9 de enero, tiempo estable y sin lluvias en la costa.", False),
    ("Aviso del SENAMHI: del 8 al 9 de enero, no habrá lluvias en la costa.", False),
    ("Aviso del SENAMHI: del 8 al 9 de enero, ausencia de lluvias en la costa.", False),
    ("Aviso del SENAMHI: del 8 al 9 de enero, disminuirá la temperatura y se esperan lluvias en la selva.", True),
    ("Aviso del SENAMHI: del 8 al 9 de enero, no se descartan lluvias en la selva.", True),
])
def test_rain_warnings_are_read_as_rain(title, rain):
    assert ("lluvias" in N.hazards(title)) is rain
