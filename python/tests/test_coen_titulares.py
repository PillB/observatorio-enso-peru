"""Titulares del COEN con la forma de diciembre de 2026 (nombre del archivo), y el aviso cuando cambian otra vez.

Desde el 20 de diciembre de 2026 el feed de emergencias del INDECI titula con el nombre del archivo que sube el COEN:
«REPORTE COMPLEMENTARIO N.º 17665 – 20DIC2026 – GRANIZADA EN EL DISTRITO DE TUMAY HUARACA – APURÍMAC (2).pdf». El
lector esperaba «… – 20/10/2026 / COEN-INDECI / 21:00 HORAS …»: ningún titular se reescribía, los incendios urbanos
(que no son peligros naturales) llegaban al mapa de alertas y nada avisaba. ``fixtures/sources/
news-indeci-coen-20261221.xml`` es el feed tal como lo archivó el sitio el 21 de diciembre.
"""

from __future__ import annotations

import re
from datetime import datetime, timezone
from pathlib import Path

import pytest

from enso import hazardparse as H
from enso import observatory as O

FIX = Path(__file__).parent / "fixtures" / "sources"
FEED = (FIX / "news-indeci-coen-20261221.xml").read_bytes()
URL = "https://portal.indeci.gob.pe/emergencias/feed/?paged=1"


def _parse(body: bytes = FEED):
    return H.parse(body, URL, "indeci-coen")


def _rss(*titles: str) -> bytes:
    items = "".join(f"<item><title>{t}</title><link>https://portal.indeci.gob.pe/emergencias/r{k}/</link>"
                    f"<pubDate>Sun, 20 Dec 2026 2{k % 4}:00:00 +0000</pubDate><description>HECHOS: x</description></item>"
                    for k, t in enumerate(titles))
    return f"<?xml version='1.0'?><rss version='2.0'><channel><title>x</title>{items}</channel></rss>".encode()


def test_december_titles_are_rewritten():
    p = _parse()
    titles = [i["title"] for i in p.items]
    # Los 9 reportes del feed menos los 2 incendios urbanos (Ventanilla y San Juan de Lurigancho), uno por uno.
    assert [t for t in titles if not t.startswith("Aviso hidrológico")] == [
        "Granizada en el distrito de Tumay Huaraca (Apurímac)",
        "Granizada en el distrito de Matahuasi (Junín)",
        "Vientos fuertes en el distrito de Ricran (Junín)",
        "Incendio forestal en el distrito de Chincheros (Apurímac)",
        "Incendio forestal en el distrito de Lluta (Arequipa)",
        "Huaico en el distrito de Maca (Arequipa)",
        "Lluvias intensas en el distrito de Gregorio Pita (Cajamarca)",
    ]
    assert p.unread == []
    assert not [t for t in titles if re.search(r"\.pdf|\(\d\)", t, re.I)]


def test_december_report_label_has_the_date_read_from_the_compact_form():
    tumay = next(i for i in _parse().items if "Tumay Huaraca" in i["title"])
    # «N.º 17665 – 20DIC2026»; el «(2)» del archivo no es una actualización del reporte.
    assert tumay["summary"].startswith("Reporte complementario N° 17665 del COEN-INDECI, 20/12/2026. Ocurrió el "
                                       "28/11/2026 a las 20:00.")
    assert "actualización" not in tumay["summary"]


def test_urban_fires_in_the_new_form_are_not_published():
    p = _parse()
    assert not any("Ventanilla" in i["title"] or "Lurigancho" in i["title"] for i in p.items)
    assert any(r.startswith("2 reportes de emergencias no naturales") for r in p.repairs)


@pytest.mark.parametrize("compact, expected", [
    ("20DIC2026", "20/12/2026"), ("5ENE2027", "05/01/2027"), ("05SET2026", "05/09/2026"),
    ("05SEPT2026", "05/09/2026"), ("30NOV2026", "30/11/2026"),
    ("20XYZ2026", None), ("20DICIEMBRE2026", None), ("2026DIC20", None),
])
def test_compact_date(compact, expected):
    assert H._coen_compact_date(compact) == expected


def test_a_title_in_yet_another_form_is_published_clean_and_reported():
    p = _parse(_rss("REPORTE COMPLEMENTARIO N.º 17700 – 21XYZ2026 – HUAICO EN EL DISTRITO DE MACA – AREQUIPA (2).pdf",
                    "REPORTE COMPLEMENTARIO N.º 17701 :: INCENDIO URBANO EN EL DISTRITO DE ATE :: LIMA",
                    "INFORME DE EMERGENCIA N.º 2740 / 21-12-2026 / DERRAME DE PETRÓLEO EN EL DISTRITO DE TALARA – PIURA"))
    # El primero no se pudo leer (mes desconocido): sale con el titular limpio y queda en ``unread``.
    assert [i["title"] for i in p.items] == [
        "Reporte complementario n.º 17700 – 21xyz2026 – huaico en el distrito de maca – arequipa",
        "Reporte complementario n.º 17701 :: incendio urbano en el distrito de ate :: lima"]
    assert p.unread == [
        "REPORTE COMPLEMENTARIO N.º 17700 – 21XYZ2026 – HUAICO EN EL DISTRITO DE MACA – AREQUIPA",
        "REPORTE COMPLEMENTARIO N.º 17701 :: INCENDIO URBANO EN EL DISTRITO DE ATE :: LIMA"]
    # El derrame (un tramo entre «/») se reconoce como inducido por el hombre aunque el titular no se lea.
    assert any(r.startswith("1 reportes de emergencias no naturales") for r in p.repairs)


def test_old_form_still_reads_the_same():
    """La forma de octubre sigue igual (la de ``tests/test_hazards.py``), con su hora y su actualización."""
    p = _parse(_rss("REPORTE COMPLEMENTARIO N.° 14630 – 20/10/2026 / COEN-INDECI / 21:00 HORAS (Reporte N.° 5) "
                    "INCENDIO FORESTAL EN EL DISTRITO DE CURAHUASI – APURÍMAC"))
    assert [i["title"] for i in p.items] == ["Incendio forestal en el distrito de Curahuasi (Apurímac)"]
    assert p.items[0]["summary"].startswith(
        "Reporte complementario N° 14630 del COEN-INDECI, 20/10/2026 21:00 h (actualización N° 5).")
    assert p.unread == []


class _Log:
    def __init__(self):
        self.events = []

    def add(self, *a):
        self.events.append(a)


def test_unread_titles_reach_the_feed_status_and_open_an_issue():
    from enso import news as N

    body = _rss("REPORTE COMPLEMENTARIO N.º 17700 – 21XYZ2026 – HUAICO EN EL DISTRITO DE MACA – AREQUIPA (2).pdf")
    feed = N.FEED_BY_ID["indeci-coen"]
    now = datetime(2026, 12, 21, 12, tzinfo=timezone.utc)
    _, status, _ = N.collect(lambda url: (200, body, "application/rss+xml", ""), now, feeds=[feed])
    st = status[0]
    assert st["unreadTitles"] == 1 and "21XYZ2026" in st["unreadSample"][0]
    log = _Log()
    O._feed_status_events(st, feed, {}, now, log)
    warn = [e for e in log.events if e[3] == "feed-titles-unread"]
    assert len(warn) == 1 and warn[0][0] == "warning" and warn[0][1] == "news-indeci-coen"


def test_a_fully_read_feed_opens_no_issue():
    from enso import news as N

    feed = N.FEED_BY_ID["indeci-coen"]
    now = datetime(2026, 12, 21, 12, tzinfo=timezone.utc)
    _, status, _ = N.collect(lambda url: (200, FEED, "application/rss+xml", ""), now, feeds=[feed])
    assert "unreadTitles" not in status[0]
    log = _Log()
    O._feed_status_events(status[0], feed, {}, now, log)
    assert not [e for e in log.events if e[3] == "feed-titles-unread"]


def test_hand_typed_labels_of_23_december_are_read():
    """Titulares del 23-12-2026 tal como llegaron. El sitio publicaba «(reporte n°. 2) lluvias intensas…» y «Huaico
    en el distrito jesús – cajamarca», y un incendio urbano con «N°.» pasaba por peligro natural."""
    p = _parse(_rss(
        "REPORTE COMPLEMENTARIO N.° 17771 – 23/12/2026 / COEN-INDECI / 16:20 HORAS (Reporte N°. 2)  LLUVIAS INTENSAS "
        "EN EL DISTRITO DE NAMBALLE – CAJAMARCA",
        "INFORME DE EMERGENCIA N.º 2744 – 23/12/2026/ COEN – INDECI / 18:45 HORAS  (Informe N.º 1)  HUAICO EN EL "
        "DISTRITO JESÚS – CAJAMARCA",
        "REPORTE COMPLEMENTARIO N.° 17778 – 23/12/2026 / COEN-INDECI / 19:30 HORAS (Reporte N°. 1)  INCENDIO URBANO "
        "EN EL DISTRITO DE CURIMANÁ – UCAYALI",
        "BOLETÍN INFORMATIVO N°357 MONITOREO DE PELIGROS Y PERSPECTIVAS 23 DE DICIEMBRE DE 2026 15:00 h"))
    assert sorted(i["title"] for i in p.items) == ["Huaico en el distrito de Jesús (Cajamarca)",
                                                   "Lluvias intensas en el distrito de Namballe (Cajamarca)"]
    assert p.unread == []
    assert any("(actualización N° 2)" in i["summary"] for i in p.items)


def _collected(*titles: str, summary: str = "HECHOS: x") -> list[dict]:
    """Lo que el sitio guarda de un feed con estos titulares (lector, relevancia y lugar)."""
    from enso import news as N

    body = _rss(*titles).replace(b"HECHOS: x", summary.encode())
    now = datetime(2026, 12, 25, 12, tzinfo=timezone.utc)
    return N.collect(lambda url: (200, body, "", ""), now, feeds=[N.FEED_BY_ID["indeci-coen"]])[0]


def test_an_imminent_danger_report_is_read_and_says_it_has_not_happened():
    title = ("REPORTE DE PELIGRO INMINENTE N.º 0159 – 20/12/2026/ COEN – INDECI /06:35 HORAS (Reporte N.º 1) POR INUNDACION "
             "POR DESBORDE DE RÍO EN EL DISTRITO DE CULEBRAS – ÁNCASH")
    p = _parse(_rss(title, title.replace("INUNDACION POR DESBORDE DE RÍO", "DERRAME DE PETRÓLEO")))
    assert [i["title"] for i in p.items] == [
        "Peligro inminente por inundacion por desborde de río en el distrito de Culebras (Áncash)"]
    assert p.unread == []
    assert p.items[0]["summary"].startswith("Reporte de peligro inminente N° 0159 del COEN-INDECI, 20/12/2026 06:35 h")


def test_a_structure_that_collapsed_from_the_weather_is_a_natural_hazard():
    head = "REPORTE COMPLEMENTARIO N.° 17713 – 22/12/2026 / COEN – INDECI / 07:30 HORAS (Reporte N.° 1) "
    p = _parse(_rss(head + "COLAPSO DE ESTRUCTURA POR AGENTE CLIMÁTICO EN EL DISTRITO DE PUERTO BERMUDEZ – PASCO",
                    head + "COLAPSO DE ESTRUCTURA POR ACTIVIDAD HUMANA EN EL DISTRITO DE LIMA – LIMA",
                    head + "COLAPSO DE ESTRUCTURA EN EL DISTRITO DE LIMA – LIMA"))
    assert [i["title"] for i in p.items] == [
        "Colapso de estructura por agente climático en el distrito de Puerto Bermudez (Pasco)"]


def test_a_hydrological_bulletin_that_only_gives_its_number_is_kept():
    """Desde el 20-12-2026 el RSS trae solo el nombre del archivo: la relevancia se decidía antes de leer el PDF, que
    es donde está el río, y 20 avisos hidrológicos de cinco días se descartaban sin aviso."""
    items = _collected("BOLETÍN INFORMATIVO DE AVISO HIDROLÓGICO N°1950-2026 Del 24-12-2026.pdf")
    assert [i["title"] for i in items] == ["Aviso hidrológico difundido por el COEN (boletín N° 1950)"]
    assert items[0]["hazards"] == ["emergencia"]


def test_a_place_named_like_another_country_s_city_does_not_drop_a_coen_report():
    """El reporte 17776 (23-12-2026): Buenos Aires es un balneario de Trujillo."""
    items = _collected("REPORTE COMPLEMENTARIO N.º 17776 – 23/12/2026 / COEN-INDECI / 18:00 HORAS (Reporte N.° 3) OLEAJE ANÓMALO "
                       "EN EL DISTRITO DE VÍCTOR LARCO HERRERA – LA LIBERTAD",
                       summary="HECHOS: Se registraron oleajes anómalos en la localidad Buenos Aires, distrito de Víctor "
                               "Larco Herrera, provincia de Trujillo.")
    assert [[p["code"] for p in i["geo"]["places"]] for i in items] == [["130111"]]


def test_other_sources_that_name_a_foreign_city_are_still_dropped():
    from enso import news as N

    feed = next(f for f in N.FEEDS if f.region == "peru" and f.kind == "diario" and f.scope == "local")
    body = _rss("Fuertes lluvias e inundaciones en Buenos Aires dejan 3.000 evacuados")
    now = datetime(2026, 12, 25, 12, tzinfo=timezone.utc)
    assert N.collect(lambda url: (200, body, "", ""), now, feeds=[feed])[0] == []


#: Los cinco titulares de los 527 del 20 al 29 de diciembre de 2026 que no se leían enteros, tal como llegaron. Solo dos avisaban.
MAL_ESCRITOS = [
    ("RREPORTE COMPLEMENTARIO N.º 17813 – 24DIC2026 – HUAICO EN EL DISTRITO DE SAN GABÁN – PUNO",
     "Huaico en el distrito de San Gabán (Puno)", "Reporte complementario N° 17813 del COEN-INDECI, 24/12/2026"),
    ("REPORTE COMPLEMETARIO N.º 17940 – 28DIC2026 – COLAPSO DE ESTRUCTURA POR AGENTE CLIMÁTICO EN EL DISTRITO DE CHULUCANAS – PIURA",
     "Colapso de estructura por agente climático en el distrito de Chulucanas (Piura)", "Reporte complementario N° 17940 del COEN-INDECI, 28/12/2026"),
    ("REPORTE DE PELIGRO INMINENTE N.º 0161 – 28 DIC2026 – POR LLUVIAS INTENSAS EN EL DISTRITO DE SAN ANTONIO DE ANTAPARCO – HUANCAVELICA",
     "Peligro inminente por lluvias intensas en el distrito de San Antonio de Antaparco (Huancavelica)",
     "Reporte de peligro inminente N° 0161 del COEN-INDECI, 28/12/2026"),
    ("REPORTE COMPLEMENTARIO N.º 17977 – 29DIC2026 – LLUVIAS INTENSAS EL DISTRITO DE LOCUMBA – TACNA",
     "Lluvias intensas en el distrito de Locumba (Tacna)", "Reporte complementario N° 17977 del COEN-INDECI, 29/12/2026"),
    ("REPORTE COMPLEMENTARIO N.º 17900 – 27DIC2026 – VIENTOS FUERTES EN EL DISTRITO DE JUAN ESPINOZA MEDRANO -APURIMAC -",
     "Vientos fuertes en el distrito de Juan Espinoza Medrano (Apurímac)", "Reporte complementario N° 17900 del COEN-INDECI, 27/12/2026"),
]


@pytest.mark.parametrize("llego, titular, rotulo", MAL_ESCRITOS)
def test_un_error_de_tecleo_no_deja_el_titular_sin_leer(llego, titular, rotulo):
    p = _parse(_rss(llego))
    assert ([i["title"] for i in p.items], p.unread) == ([titular], [])
    assert p.items[0]["summary"].startswith(rotulo)


def test_un_incendio_urbano_con_el_rotulo_mal_escrito_tampoco_pasa_por_peligro_natural():
    assert _parse(_rss("REPORTE COMPLEMETARIO N.º 17941 – 28 DIC 2026 – INCENDIO URBANO EN EL DISTRITO DE ATE – LIMA")).items == []


@pytest.mark.parametrize("raro", ["RPORTE COMPLEMETARIO N.º 17942 – 28DIC2026 – HUAICO EN EL DISTRITO DE MACA – AREQUIPA",
                                  "PARTE DIARIO N.º 12 – 28DIC2026 – HUAICO EN EL DISTRITO DE MACA – AREQUIPA",
                                  "HUAICO EN EL DISTRITO DE MACA – AREQUIPA"])
def test_lo_que_no_se_reconoce_se_publica_y_siempre_avisa(raro):
    """Antes solo avisaba si empezaba con «REPORTE» o «INFORME DE EMERGENCIA»: el 17813 salió con su rótulo entero y sin aviso."""
    p = _parse(_rss(raro))
    assert len(p.items) == 1 and p.unread == [raro]
