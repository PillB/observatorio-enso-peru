"""Nivel de los avisos meteorológicos del SENAMHI desde su tabla (enso.senamhi_avisos).

La tabla es un extracto real de ``?p=aviso-meteorologico`` (copia del recolector del Perú del 21 de
octubre de 2026); los mensajes, los del canal de Telegram y del COEN de los mismos días.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import replace
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Optional

import pytest

from enso import archive
from enso import observatory as obs
from enso import senamhi_api as API
from enso import senamhi_avisos as SA
from enso import severity as SV
from enso import sourcefeed
from enso.fetch import Relay, Response
from enso.hazardparse import parse_coen, parse_telegram

FIX = Path(__file__).parent / "fixtures" / "sources"
NOW = datetime(2026, 10, 21, 20, 40, tzinfo=timezone.utc)
TABLE = (FIX / "senamhi-aviso-meteorologico.html").read_bytes()


@pytest.fixture(scope="module")
def table() -> SA.Table:
    return SA.Table(SA.parse(TABLE))


@pytest.fixture(scope="module")
def telegram() -> list[dict]:
    return parse_telegram((FIX / "news-senamhi-telegram.html").read_bytes()).items


def test_table_rows_carry_number_dates_and_level(table):
    assert len(table) == 24
    a = table.by_id[29296]
    assert (a.year, a.num, a.level, a.issued, a.start, a.end) == (2026, 429, "rojo", date(2026, 10, 20),
                                                                  date(2026, 10, 22), date(2026, 10, 24))
    assert a.title == "PRECIPITACIONES EN LA COSTA CENTRO Y SUR" and not a.cancelled
    assert a.url.endswith("a=2026&b=29296&c=00&d=SENA")
    assert table.by_id[29290].cancelled  # «(AVISO CANCELADO)»: lo reemplazó la actualización N° 426
    assert table.by_num[(2021, 3)][0].level == "amarillo"  # «003»: el número vuelve a 1 cada año
    assert {a.level for a in table.avisos} <= {"amarillo", "naranja", "rojo"}


def test_every_telegram_warning_gets_the_level_of_its_row(table, telegram):
    avisos = [i for i in telegram if i["title"].startswith("Aviso del SENAMHI")]
    assessed = [SV.assess("senamhi-telegram", i["title"], i["summary"], i["published"], NOW, table) for i in avisos]
    got = {a["aviso"]["num"]: a["severity"]["label"] for a in assessed}
    assert len(got) == len(avisos)
    assert got[429] == "Rojo" and got[428] == "Naranja" and got[427] == "Rojo" and got[422] == "Amarillo"
    a = SV.assess("senamhi-telegram", avisos[0]["title"], avisos[0]["summary"], avisos[0]["published"], NOW, table)
    assert a["severity"]["scale"] == "senamhi-colores" and a["severity"]["rank"] == 3
    assert a["severity"]["basis"] == "nivel del aviso N° 429 en la tabla de avisos del SENAMHI"
    # Las fechas del texto («del 22 al 24 de octubre») se conservan: coinciden con la tabla.
    assert a["valid"]["from"] == "2026-10-22T05:00:00Z" and "source" not in a["valid"] and a["phaseAtPublication"] == "proxima"


def test_without_the_table_or_an_unknown_aviso_nothing_is_invented(table, telegram):
    i = next(i for i in telegram if "29296" in i["summary"])
    assert SV.assess("senamhi-telegram", i["title"], i["summary"], i["published"], NOW)["severity"] is None
    newer = i["summary"].replace("29296", "29399")  # emitido después de la última copia de la tabla
    a = SV.assess("senamhi-telegram", i["title"], newer, i["published"], NOW, table)
    assert a["severity"] is None and "aviso" not in a


def test_a_message_without_link_matches_on_dates_and_words(table, telegram):
    i = next(i for i in telegram if "29295" in i["summary"])  # nevadas en la sierra sur, del 22 al 24
    plain = i["summary"].split(" Detalle en el sitio")[0]
    a = SV.assess("senamhi-telegram", i["title"], plain, i["published"], NOW, table)
    assert a["aviso"]["num"] == 428 and a["severity"]["label"] == "Naranja"
    # Las mismas palabras con otras fechas no son ese aviso.
    other = i["title"].replace("del 22 al 24", "del 23 al 25")
    assert SV.assess("senamhi-telegram", other, plain, i["published"], NOW, table)["severity"] is None


@pytest.mark.parametrize("extra", ["", " Hay aviso rojo vigente."])
def test_a_current_report_does_not_take_the_level_of_the_aviso_it_cites(table, telegram, extra):
    """El nivel de un aviso es el más alto de su mapa, no el del lugar del mensaje: el 9-11-2026 una lluvia en Canta pintó de
    rojo la provincia de Lima. El aviso citado sale aparte, con el nivel de cada lugar."""
    i = next(i for i in telegram if i["title"].startswith("SENAMHI, en este momento") and "29257" in i["summary"])
    a = SV.assess("senamhi-telegram", i["title"], i["summary"] + extra, i["published"], NOW, table)
    assert a["kind"] == "en-curso" and a["aviso"]["num"] and a["severity"] is None and a["levelStatus"]["code"] == "sin-escala"
    assert a["valid"] is None  # la vigencia del aviso no es la del mensaje


RED = SA.Aviso(id=1, year=2026, num=538, title="LLUVIA EN LA COSTA CENTRO Y SUR", issued=date(2026, 12, 24), start=date(2026, 12, 25),
               end=date(2026, 12, 26), level="rojo")
CAMANA = "SENAMHI, en este momento: se registran lluvias en el valle de Camaná, Arequipa."


REMINDER = "Recuerda que está vigente el aviso de precipitaciones en la costa centro y sur, nivel rojo para la costa sur."


def _color_named(table, title: str = CAMANA, feed: str = "senamhi-telegram", published: str = "2026-12-25T19:15:32Z",
                 summary: str = REMINDER) -> Optional[str]:
    """El nivel del mensaje del 25-12-2026, que nombra el color de un aviso de toda la costa sur y no enlaza ninguno."""
    a = SV.assess(feed, title, summary, published, NOW, table)
    assert a.get("aviso") is None
    return (a["severity"] or {}).get("label")


@pytest.mark.parametrize("changes,label", [
    ({}, None), ({"level": "naranja"}, "Rojo"), ({"current": False}, "Rojo"), ({"cancelled": True}, "Rojo"),
    ({"end": date(2026, 12, 24)}, "Rojo"), ({"start": date(2026, 12, 26)}, "Rojo"),
    ({"title": "INCREMENTO DE TEMPERATURA DIURNA EN LA COSTA CENTRO Y SUR"}, "Rojo"), ({"title": "LLUVIA EN LA SELVA NORTE"}, "Rojo")])
def test_a_current_report_keeps_the_color_it_names_only_if_that_warning_is_not_listed(changes, label):
    """Si ese aviso no está en la lista, no sale por su lado, y ese color es lo único que avisa del peligro."""
    assert _color_named(SA.Table([replace(RED, **changes)])) == label
    assert _color_named(None) == _color_named(SA.Table([])) == "Rojo"


def test_the_hazard_of_a_current_report_can_be_named_only_in_its_title():
    heat = replace(RED, title="INCREMENTO DE TEMPERATURA DIURNA EN LA COSTA CENTRO Y SUR")
    assert _color_named(SA.Table([heat]), summary="Está vigente el aviso, nivel rojo para la costa sur.") == "Rojo"


def test_the_real_list_of_that_day_has_the_warning_the_message_names():
    """Ese día había cuatro avisos rojos en curso; el mensaje habla del 532, precipitaciones en la costa centro y sur."""
    rows = SA.Table(API.parse([(Path(__file__).parent / "fixtures" / "senamhi" / "servicio-avisos-20261225.json").read_bytes()]))
    assert _color_named(rows) is None
    assert _color_named(SA.Table([a for a in rows.avisos if a.num != 532])) == "Rojo"


def test_a_current_report_with_an_unreadable_date_is_read_as_of_today():
    today = replace(RED, start=date(2026, 10, 20), end=date(2026, 10, 21))
    assert _color_named(SA.Table([today]), published="sin fecha") is None


def test_the_day_of_a_current_report_is_the_one_in_lima():
    """A las 22:00 del 26 en Lima el aviso rige, y en UTC ya es 27."""
    assert _color_named(SA.Table([RED]), published="2026-12-27T03:00:00Z") is None
    assert _color_named(SA.Table([RED]), published="2026-12-27T06:00:00Z") == "Rojo"


@pytest.mark.parametrize("feed,title,kind", [
    ("senamhi-telegram", "Aviso de lluvias en la selva norte", "pronostico"),
    ("indeci-coen-boletines", "Aviso hidrológico N° 12 del SENAMHI: río Ocoña", "en-curso")])
def test_only_a_current_report_loses_the_color_it_names(feed, title, kind):
    """Un aviso que no está en la lista, o el de un río, no pierde su nivel porque otro del mismo color esté en curso."""
    assert SV.kind_of(feed, title) == kind and _color_named(SA.Table([RED]), title, feed) == "Rojo"


def test_coen_repost_matches_number_and_year(table):
    coen = parse_coen((FIX / "news-indeci-coen.xml").read_bytes(), "https://portal.indeci.gob.pe/emergencias/feed/")
    i = next(i for i in coen.items if i["title"].startswith("Aviso meteorológico N° 429"))
    a = SV.assess("indeci-coen", i["title"], i["summary"], i["published"], NOW, table)
    assert a["severity"]["label"] == "Rojo" and a["aviso"] == {
        "num": 429, "year": 2026, "url": SA.DETAIL.format(year=2026, id=29296), "cancelled": False}
    # Es un pronóstico, no un reporte de daños, y su texto da las fechas («desde el jueves 22 al domingo 24»).
    assert a["kind"] == "pronostico" and a["phaseAtPublication"] == "proxima"
    assert a["valid"] == {"from": "2026-10-22T05:00:00Z", "until": "2026-10-25T04:59:00Z",
                          "basis": "fechas que indica el aviso"}
    # Sin fechas en el texto, la vigencia sale de la tabla, marcada como tal.
    bare = i["title"].split(" (vigencia")[0]
    a = SV.assess("indeci-coen", bare, "Difundido por el COEN del INDECI.", i["published"], NOW, table)
    assert a["valid"] == {"from": "2026-10-22T05:00:00Z", "until": "2026-10-25T04:59:00Z", "source": "tabla",
                          "basis": "inicio y fin del aviso N° 429 en la tabla de avisos del SENAMHI"}
    assert SV.kind_of("indeci-coen", "Aviso hidrológico N° 1655 del SENAMHI: río Nanay") == "en-curso"
    # Un N° 429 de otro año no es este aviso.
    assert SV.assess("indeci-coen", i["title"], i["summary"], "2027-10-21T01:39:50Z", NOW, table)["severity"] is None


def _relay(tmp_path: Path, body: bytes, copied_hours_ago: float = 0, collected_hours_ago: float = 0) -> Relay:
    """Una copia del recolector del Perú con la tabla bajada hace ``copied_hours_ago`` (la última buena, que el
    recolector arrastra si esa noche no la pudo bajar) en una recolección de hace ``collected_hours_ago``."""
    (tmp_path / "files").mkdir(parents=True)
    (tmp_path / "files" / "76ad3aed9d48ed62.html").write_bytes(body)
    at = NOW.isoformat(timespec="seconds")
    now = datetime.now(timezone.utc)
    (tmp_path / "index.json").write_text(json.dumps({
        "schema": "enso-relay/1", "collected_at": (now - timedelta(hours=collected_hours_ago)).isoformat(timespec="seconds"),
        "entries": [{"url": SA.URL, "status": 200, "file": "files/76ad3aed9d48ed62.html", "content_type": "text/html",
                     "sha256": hashlib.sha256(body).hexdigest(),
                     "fetched_at": (now - timedelta(hours=copied_hours_ago)).isoformat(),
                     "group": "senamhi", "at": at}]}), encoding="utf-8")
    return Relay(tmp_path)


def test_feed_alerts_read_the_table_from_the_peru_relay(tmp_path, telegram):
    t = SA.from_relay(_relay(tmp_path, TABLE))
    assert t is not None and len(t) == 24
    items = [dict(i, id=f"tg{n}", feed="senamhi-telegram", first_seen=i["published"], hazards=["lluvias"])
             for n, i in enumerate(telegram)]
    out = sourcefeed.alerts(items, NOW, t)
    warnings = [a for a in out if a["title"].startswith("Aviso del SENAMHI")]
    assert warnings and all(a["severity"] and a["severity"]["scale"] == "senamhi-colores" for a in warnings)


def test_no_relay_or_a_broken_copy_leaves_texts_as_they_are(tmp_path):
    assert SA.from_relay(None) is None
    assert SA.from_relay(_relay(tmp_path, b"<html><body>Mantenimiento</body></html>")) is None

    class Broken:
        def get(self, url, accept=()):
            raise OSError("disco")

    assert SA.from_relay(Broken()) is None
    ok = type("R", (), {"get": lambda self, url, accept=(): Response(url, TABLE, "relay-peru", 200)})()
    assert len(SA.from_relay(ok)) == 24


def test_load_says_why_there_is_no_table(tmp_path):
    assert SA.load(None) == (None, "")  # sin copia del Perú: de eso avisa observatory.load_relay
    t, why = SA.load(_relay(tmp_path / "ok", TABLE))
    assert len(t) == 24 and why == "" and t.body == TABLE and t.age_hours() < 1
    assert "filas de avisos" in SA.load(_relay(tmp_path / "m", b"<html><body>Mantenimiento</body></html>"))[1]
    assert "no la trae" in SA.load(type("R", (), {"get": lambda self, url, accept=(): None})())[1]

    class Broken:
        def get(self, url, accept=()):
            raise OSError("disco")

    assert SA.load(Broken()) == (None, "no se pudo leer la copia (OSError: disco)")


def _codes(relay) -> tuple[object, list[str]]:
    log = obs.EventLog()
    t = sourcefeed.levels_table(relay, log)
    return t, [e.code for e in log.events]


def test_a_missing_or_old_table_is_logged_so_grey_warnings_do_not_go_unnoticed(tmp_path):
    """Sin la tabla, los avisos del SENAMHI se pintan «sin nivel»: eso no puede pasar sin que nadie se entere."""
    t, codes = _codes(_relay(tmp_path / "ok", TABLE))
    assert len(t) == 24 and codes == []
    t, codes = _codes(_relay(tmp_path / "maint", b"<html><body>Mantenimiento</body></html>"))
    assert t is None and codes == ["senamhi-avisos-unread"]
    # La recolección de anoche no la pudo bajar y arrastró la de hace dos días: se usa, pero se avisa.
    t, codes = _codes(_relay(tmp_path / "old", TABLE, copied_hours_ago=50))
    assert len(t) == 24 and codes == ["senamhi-avisos-stale"]
    # Si toda la copia del Perú es vieja, ya avisa «relay-stale»: no se repite por la tabla.
    assert _codes(_relay(tmp_path / "stale", b"<html></html>", 50, 50))[1] == []
    assert _codes(None) == (None, [])


def test_without_any_list_the_incident_says_which_warnings_are_missing(tmp_path):
    """Desde el 17-12-2026 la página es la aplicación del observatorio del SENAMHI, sin filas (#193), y la lista llega
    del servicio de esa aplicación. Sin ninguna de las dos, el nivel sale del GeoServer, pero un aviso que ni Telegram
    ni el COEN difunden no se ve (el rojo 537, 25-12-2026): es una incidencia, no una nota."""
    log = obs.EventLog()
    sourcefeed.levels_table(_relay(tmp_path / "app", b"<html><body><app-root></app-root></body></html>"), log)
    (ev,) = log.events
    assert ev.code == "senamhi-avisos-unread" and ev.severity == "warning" and "no se ven en el sitio" in ev.message


def _pronosticos(items: list[dict]) -> list[dict]:
    """Sin los mensajes «en este momento…», que citan un aviso y no llevan su nivel."""
    return [i for i in items if i["kind"] == "pronostico"]


def test_the_level_links_the_aviso_and_the_published_copy_of_the_table(tmp_path, telegram):
    t = SA.from_relay(_relay(tmp_path / "relay", TABLE))
    items = [dict(i, id=f"tg{n}", feed="senamhi-telegram", first_seen=i["published"], hazards=["lluvias"])
             for n, i in enumerate(telegram)]
    feed = sourcefeed.build({}, {}, None, {}, news_items=items, now=NOW, avisos=t)
    g = next(g for g in feed["groups"] if g["id"] == "alertas")
    assert g["levelsFrom"] == {"source": "senamhi-avisos", "institution": "SENAMHI", "url": SA.URL,
                               "copyAt": t.copy_at, "avisos": 24}
    rated = [i for i in _pronosticos(g["items"]) if i.get("aviso")]
    assert rated and all(i["severity"]["basisUrl"] == i["aviso"]["url"] for i in rated)

    w = archive.Writer(tmp_path / "pub")
    rel = obs.archive_levels(w, feed, t)
    assert rel == archive.source_path("senamhi-avisos", TABLE, "text/html", SA.URL) and rel.endswith(".txt")
    assert (tmp_path / "pub" / rel).read_bytes() == TABLE
    assert w.files[rel]["channel"] == "relay-peru" and w.files[rel]["retrievedAt"] == t.copy_at
    assert g["levelsFrom"]["archive"] == rel and all(i["severity"]["basisArchive"] == rel for i in rated)
    # Sin tabla, ni pie ni copia.
    bare = sourcefeed.build({}, {}, None, {}, news_items=items, now=NOW, avisos=None)
    assert "levelsFrom" not in next(g for g in bare["groups"] if g["id"] == "alertas")
    assert obs.archive_levels(archive.Writer(tmp_path / "pub2"), bare, None) is None


# ---------------------------------------------------------------------------
# Forma del 29 de noviembre de 2026: la tabla llega vacía y las filas vienen en un script (AVMET_FILAS)
# ---------------------------------------------------------------------------
#: La página real tal como la bajó el recolector del Perú el 2026-11-30 02:00 UTC (data-peru, files/0a36df5f77cf0e42).
SCRIPT_TABLE = (FIX / "senamhi-aviso-meteorologico-20261129.html").read_bytes()
SCRIPT_NOW = datetime(2026, 11, 30, 2, 15, tzinfo=timezone.utc)


def test_script_form_reads_every_row_with_the_scale_the_page_declares():
    """Verdad independiente: la tabla HTML que la misma página servía el 27 de noviembre (columna «Nivel» escrita,
    p. ej. 482 «AMARILLO», 481 «ROJO», 474 «NARANJA») y el PDF del COEN del aviso 492 (vigencia del 1 al 2 de diciembre).
    En la copia completa de ese día, los 958 avisos que están en las dos formas coinciden en nivel, fechas y título."""
    shape = SA.Shape()
    t = SA.Table(SA.parse(SCRIPT_TABLE, shape))
    assert (shape.form, shape.rows, shape.unknown, shape.bad) == ("script", 961, {}, 0)
    assert len(t) == 961 and t.partial() == ""
    a = t.by_num[(2026, 492)][0]
    assert (a.id, a.level, a.issued, a.start, a.end, a.cancelled, a.current) == (
        29423, "amarillo", date(2026, 11, 29), date(2026, 12, 1), date(2026, 12, 2), False, True)
    assert a.title == "INCREMENTO DE VIENTO EN LA COSTA CENTRO Y SUR"
    assert [t.by_num[(2026, n)][0].level for n in (482, 481, 474, 491, 490)] == [
        "amarillo", "rojo", "naranja", "naranja", "rojo"]
    assert t.by_num[(2026, 455)][0].cancelled  # «PRECIPITACIONES EN LA SIERRA SUR (AVISO CANCELADO)»


def test_script_form_links_past_avisos_to_their_detail_page():
    """Un aviso que ya no está vigente enlaza la página de detalle (como la página nueva); uno vigente, la de vigentes."""
    t = SA.Table(SA.parse(SCRIPT_TABLE))
    assert t.by_num[(2026, 482)][0].url.endswith("?p=aviso-meteorologico-detalle&a=2026&b=29382&c=00&d=SENA")
    assert t.by_num[(2026, 492)][0].url.endswith("?p=aviso-meteorologico-vigente&a=2026&b=29423&c=00&d=SENA")


def test_script_form_agrees_with_the_html_form_on_the_rows_both_carry():
    """Las dos formas de la página, a un mes de distancia: las filas de octubre de 2026 del extracto HTML del 21 de
    octubre son las mismas en la forma con script (id, número, nivel, fechas, título y cancelación)."""
    old = SA.Table(SA.parse(TABLE))
    new = SA.Table(SA.parse(SCRIPT_TABLE))
    both = [i for i in old.by_id if i in new.by_id]
    assert len(both) == 22  # las 24 del extracto menos las dos de 2021, que la forma nueva ya no lista
    for i in both:
        o, n = old.by_id[i], new.by_id[i]
        assert (o.year, o.num, o.level, o.issued, o.start, o.end, o.title, o.cancelled) == (
            n.year, n.num, n.level, n.issued, n.start, n.end, n.title, n.cancelled), i


def test_script_form_takes_the_level_from_avmet_niveles_not_from_its_code():
    """Si la página cambia qué código es cada color, el nivel sigue a la escala de la página."""
    swapped = SCRIPT_TABLE.replace(b'"2":{"bg":"#ffff00","fg":"#000000","etiqueta":"AMARILLO"}',
                                   b'"2":{"bg":"#ff0000","fg":"#ffffff","etiqueta":"ROJO"}')
    assert swapped != SCRIPT_TABLE
    t = SA.Table(SA.parse(swapped))
    assert t.by_num[(2026, 492)][0].level == "rojo" and t.by_num[(2026, 491)][0].level == "naranja"


def test_script_form_with_a_new_level_word_is_loud_and_keeps_the_rest(tmp_path):
    renamed = SCRIPT_TABLE.replace(b'"etiqueta":"NARANJA"', b'"etiqueta":"ANARANJADO"')
    t, codes = _codes_at(_relay(tmp_path / "vocab", renamed))
    assert len(t) == 961 - 538 and codes == ["senamhi-avisos-partial"]
    assert "538 con el nivel «ANARANJADO»" in t.partial()
    # «NIVEL 1» es la etiqueta de la página para «sin aviso»: se omite sin avisar.
    level1 = SCRIPT_TABLE.replace(b'"PRECIPITACIONES EN LA COSTA NORTE Y SIERRA",490,"2026-11-28","2026-11-30","2026-12-02",72,4]',
                                  b'"PRECIPITACIONES EN LA COSTA NORTE Y SIERRA",490,"2026-11-28","2026-11-30","2026-12-02",72,1]')
    assert level1 != SCRIPT_TABLE
    t, codes = _codes_at(_relay(tmp_path / "n1", level1))
    assert len(t) == 960 and codes == [] and (2026, 490) not in t.by_num


@pytest.mark.parametrize("mutation, says", [
    ((b"var AVMET_FILAS", b"var AVMET_DATOS"), "otra variable de script (AVMET_DATOS)"),
    ((b"var AVMET_NIVELES", b"var AVMET_ESCALA"), "no AVMET_NIVELES"),
    ((b'var AVMET_FILAS = [["e","29423",2026', b'var AVMET_FILAS = [["e",29423,"2026"'), "1 con campos"),
    ((b'var AVMET_FILAS = [', b'var AVMET_FILAS = {'), "AVMET_FILAS no es una lista JSON"),
])
def test_script_form_drift_says_what_changed(tmp_path, mutation, says):
    body = SCRIPT_TABLE.replace(*mutation)
    assert body != SCRIPT_TABLE
    t, why = SA.load(_relay(tmp_path, body))
    msg = why or t.partial()
    assert says in msg, msg


def test_the_coen_492_wind_aviso_gets_its_level_from_the_script_form(tmp_path):
    """El caso de la incidencia del 30 de noviembre: el aviso 492 del COEN quedó «Nivel no leído» porque la tabla
    del SENAMHI había cambiado de forma. Con la forma nueva leída, el nivel es el de la tabla: AMARILLO."""
    t = SA.from_relay(_relay(tmp_path, SCRIPT_TABLE))
    title = "Aviso meteorológico N° 492 del SENAMHI: incremento de la velocidad del viento en la costa centro y sur"
    a = SV.assess("indeci-coen", title, "Difundido por el COEN del INDECI.", "2026-11-29T20:00:00Z", SCRIPT_NOW, t)
    assert a["severity"]["label"] == "Amarillo" and a["aviso"]["num"] == 492 and "levelStatus" not in a


def _codes_at(relay) -> tuple[object, list[str]]:
    log = obs.EventLog()
    t = sourcefeed.levels_table(relay, log, now=datetime.now(timezone.utc))
    return t, [e.code for e in log.events]


def test_script_form_does_not_depend_on_how_the_line_ends():
    """Minificado (sin salto de línea tras «;») o con «];» dentro de un título: el literal se lee igual."""
    mini = SCRIPT_TABLE.replace(b"]];\n", b"]];", 1).replace(b"LLUVIA EN LA SELVA\",491", b"LLUVIA EN LA SELVA];\",491", 1)
    assert mini != SCRIPT_TABLE
    t = SA.Table(SA.parse(mini))
    assert len(t) == 961 and t.by_num[(2026, 491)][0].title == "LLUVIA EN LA SELVA];"
