"""El comunicado y el informe del ENFEN se releen cuando cambia el lector (22 de diciembre de 2026).

Un comunicado ya leído no se volvía a leer: ``_enfen_latest`` reutilizaba la lectura publicada mientras no hubiera
uno más nuevo. El N° 22-2026 (14 dic) se leyó con el lector de ese día, que cortaba el titular en dos renglones
(«podría. EXTENDERSE HASTA MARZO 2027») y no leía «intensidad superior a otros eventos extraordinarios»; el lector se
corrigió el mismo 14 de diciembre, pero el sitio siguió publicando la lectura vieja (sin la perspectiva de Niño 1+2)
hasta el 22. Ahora cada lectura lleva la huella del lector (``reports.reader_version``) y una lectura con otra huella
se rehace desde su copia archivada.

La lectura publicada el 22 de diciembre está en ``fixtures/reports/enfen-publicado-20261222.json`` tal como salió del
sitio; el PDF es el del comunicado (sha256 3e76cc0b…, el mismo nombre que su copia archivada).
"""

from __future__ import annotations

import json
from datetime import date
from pathlib import Path

import pytest

from enso import observatory as O
from enso import reports

FIX = Path(__file__).parent / "fixtures" / "reports"
PDF22 = (FIX / "comunicado-enfen-22-2026.pdf").read_bytes()
PDF21 = (FIX / "comunicado-enfen-21-2026.pdf").read_bytes()
PUBLISHED = json.loads((FIX / "enfen-publicado-20261222.json").read_text(encoding="utf-8"))


class _Log:
    def __init__(self):
        self.events = []

    def add(self, severity, source, stage, code, message):
        self.events.append((severity, source, stage, code, message))

    def codes(self):
        return [e[3] for e in self.events]


class _Prev:
    """La publicación anterior: sus copias archivadas por ruta (y cuántas se pidieron)."""

    def __init__(self, files: dict):
        self.files, self.asked = files, []

    def get_bytes(self, rel):
        self.asked.append(rel)
        return self.files.get(rel)


def test_the_published_reading_has_both_defects():
    """La lectura publicada el 22 de diciembre tiene los dos defectos (si no, la prueba siguiente no prueba nada)."""
    stale = PUBLISHED["latest"]
    assert "podría. EXTENDERSE" in stale["summary"]
    assert [o["region"] for o in stale["outlook"]] == ["nino34"]
    assert "reader" not in stale


def test_published_n22_is_reread_with_todays_reader():
    stale = PUBLISHED["latest"]
    log = _Log()
    prev = _Prev({stale["archive"]: PDF22})
    new = O._reread_communique(stale, prev, None, log)
    assert prev.asked == [stale["archive"]]
    # Lo que dice el PDF (página 1): «LA MAGNITUD EXTRAORDINARIA SIN PRECEDENTES DE EL NIÑO COSTERO PODRÍA /
    # EXTENDERSE HASTA MARZO 2027» y «… alcanzaría una intensidad superior a otros eventos extraordinarios².
    # Se espera que el evento disminuya a una magnitud fuerte entre abril y mayo …».
    assert new["summary"].startswith("La magnitud extraordinaria sin precedentes de El Niño Costero podría extenderse "
                                     "hasta marzo 2027.")
    by = {o["region"]: (o["magnitude"], o["until"], o["then"]) for o in new["outlook"]}
    assert by == {"nino12": ("extraordinaria", "2027-03", "fuerte"), "nino34": ("muy_fuerte", "2027-01", None)}
    # De dónde y cuándo llegó el PDF no cambia con la relectura.
    kept = ("source", "channel", "archived_at", "archive")
    assert [new[k] for k in kept] == [stale[k] for k in kept]
    assert (new["reader"], new["number"], new["year"]) == (reports.reader_version(), 22, 2026)
    assert log.codes() == ["communique-reread"]


def test_reading_with_todays_reader_is_not_reread():
    current = {**PUBLISHED["latest"], "reader": reports.reader_version()}
    prev = _Prev({current["archive"]: PDF22})
    log = _Log()
    assert O._reread_communique(current, prev, None, log) is current
    assert prev.asked == [] and log.events == []


@pytest.mark.parametrize("files, why", [
    ({}, "no se pudo leer"),                                              # la copia ya no está en el sitio
    ({"x": b""}, "no se pudo leer"),
    ("html", "no es un PDF"),                                             # el sitio respondió otra cosa
    ("n21", "es el comunicado 21-2026"),                                  # otro comunicado detrás de la ruta
])
def test_reread_that_cannot_be_done_keeps_the_reading_and_warns(files, why):
    stale = PUBLISHED["latest"]
    if files == "html":
        files = {stale["archive"]: b"<!doctype html><title>Pagina no encontrada</title>"}
    elif files == "n21":
        files = {stale["archive"]: PDF21}
    log = _Log()
    assert O._reread_communique(stale, _Prev(files), None, log) is stale
    assert log.codes() == ["communique-reread-failed"] and log.events[0][0] == "warning"
    assert why in log.events[0][4] and "22-2026" in log.events[0][4]


def test_wordpress_reading_without_archive_is_left_alone():
    """La entrada de WordPress se lee de nuevo en cada corrida y no tiene PDF archivado: no hay qué releer ni que
    avisar."""
    wp = {k: v for k, v in PUBLISHED["latest"].items() if k != "archive"}
    log = _Log()
    assert O._reread_communique(wp, _Prev({}), None, log) is wp and log.events == []


def test_enfen_latest_rereads_the_reused_communique(monkeypatch):
    """Por la entrada de la corrida (``enfen_latest``), no solo por la función: el comunicado reutilizado sale releído."""
    stale = PUBLISHED["latest"]

    def fake(acq, *a, **k):
        acq.data = {"listing": [], "latest": stale}

    monkeypatch.setattr(O, "_enfen_latest", fake)
    acq = O.Acquired(O.SOURCE_BY_ID["enfen-comunicados"])
    log = _Log()
    O.enfen_latest(acq, None, None, _Prev({stale["archive"]: PDF22}), log, date(2026, 12, 22))
    assert {o["region"] for o in acq.data["latest"]["outlook"]} == {"nino12", "nino34"}


def test_reader_version_follows_pypdf(monkeypatch):
    """El texto lo saca pypdf: otra versión puede dar otro texto (espacios, llamadas de nota), así que cambia la huella."""
    import pypdf

    before = reports.reader_version()
    reports.reader_version.cache_clear()
    monkeypatch.setattr(pypdf, "__version__", pypdf.__version__ + ".post1")
    try:
        assert reports.reader_version() != before
    finally:
        reports.reader_version.cache_clear()


# --- Llamadas de nota separadas por un espacio --------------------------------------------------------------------

def test_note_call_after_a_space_is_removed_from_the_n22_outlook():
    """«mantendría una magnitud muy fuerte³ hasta enero de 2027»: el 3 es la llamada a la nota 3 (la página del RONI
    de la NOAA), no parte de la oración. pypdf 7 la da pegada («fuerte3 ⏎hasta») y pypdf 6 separada («fuerte 3 ⏎hasta»,
    así se publicó el 22 de diciembre): las dos formas dan la misma cita."""
    from enso.feeds import peru

    text = peru.pdf_text(PDF22)
    spaced = text.replace("muy fuerte3 \nhasta", "muy fuerte 3 \nhasta")
    assert spaced != text or "muy fuerte 3 \nhasta" in text  # una de las dos formas está en el texto
    for t in (text, spaced):
        quote = {o["region"]: o for o in reports.communique_outlook(t)}["nino34"]["quote"]
        assert "muy fuerte hasta enero de 2027" in quote and "fuerte 3" not in quote and "fuerte3" not in quote


@pytest.mark.parametrize("text, expected", [
    # Solo los números que el documento usa como nota.
    ("una magnitud muy fuerte 3 \nhasta enero\n3 https://cpc.ncep.noaa.gov/x\n",
     "una magnitud muy fuerte\nhasta enero\n3 https://cpc.ncep.noaa.gov/x\n"),
    # Sin notas al pie, nada se toca.
    ("una magnitud muy fuerte 3 \nhasta enero\n", "una magnitud muy fuerte 3 \nhasta enero\n"),
    # Un número que no es una nota (la nota es la 4) se queda: «hasta el 31⏎de marzo».
    ("vigente hasta el 31\nde marzo\n4 https://enfen.imarpe.gob.pe/x\n",
     "vigente hasta el 31\nde marzo\n4 https://enfen.imarpe.gob.pe/x\n"),
    # Tras un número o un signo (no una palabra), tampoco: «región Niño 1+2⏎».
    ("región Niño 1+2\nfrente a\n2 https://x.org\n", "región Niño 1+2\nfrente a\n2 https://x.org\n"),
])
def test_strip_note_calls_only_touches_real_notes(text, expected):
    assert reports.strip_note_calls(text) == expected


# --- Informe técnico ----------------------------------------------------------------------------------------------

def _n21_pages():
    import gzip

    return json.loads(gzip.decompress(
        (FIX / "informe-tecnico-enfen-ano-12-n21-al-27-noviembre-2026.pages.json.gz").read_bytes()))["pages"]


def _informe(**kw):
    base = {"number": 21, "url": "https://enfen.imarpe.gob.pe/download/informe-tecnico-21/", "method": "deterministic",
            "icenProvisional": {"period": "2026-10", "icen": 9.99}, "lastOfficial": None, "probabilities": [],
            "seasonal": [], "thermocline": None, "issues": [], "retrievedAt": "2026-11-28T02:00:00+00:00",
            "channel": "mirror", "communique": "21-2026", "pages": 80,
            "archive": "archive/sources/enfen-comunicados/abc.pdf"}
    return {**base, **kw}


LATEST21 = {"id": "21-2026", "number": 21, "year": 2026, "issued": "2026-11-28"}


def test_reused_informe_from_an_older_reader_is_reread(monkeypatch):
    monkeypatch.setattr(reports, "pdf_pages", lambda body: _n21_pages())
    prev = _informe()
    log = _Log()
    out = reports._reuse_informe(prev, {prev["archive"]: b"%PDF-1.7 ..."}.get, log, date(2026, 12, 1), None)
    assert out["reader"] == reports.reader_version()
    # Del informe N° 21, página 27: «Oct-26 5.00 Cálida Extraordinaria 2.08 …» (ICEN temporal de octubre), no el 9.99
    # de la lectura anterior inventada para la prueba.
    assert out["icenProvisional"]["period"] == "2026-10" and out["icenProvisional"]["icen"] == 5.0
    for k in ("url", "retrievedAt", "channel", "communique", "archive"):
        assert out[k] == prev[k]
    assert "informe-reread" in log.codes()


def test_reused_informe_is_reread_through_acquire_informe(monkeypatch):
    """Por ``acquire_informe``: el informe del mismo comunicado, ya leído, se relee si su lector es otro."""
    monkeypatch.setattr(reports, "pdf_pages", lambda body: _n21_pages())
    prev = _informe()
    out = reports.acquire_informe(LATEST21, None, prev, _Log(), date(2026, 12, 1),
                                  prev_bytes={prev["archive"]: b"%PDF-1.7"}.get)
    assert out["reader"] == reports.reader_version() and out["icenProvisional"]["icen"] == 5.0


def test_informe_reused_by_a_newer_communique_is_reread(monkeypatch):
    """Un comunicado nuevo que cita el mismo informe lo reutiliza (``trusted``) aunque su fecha de corte sea de dos
    semanas antes: la relectura no lo descarta como «de otro comunicado» (eso se comprobó al leerlo la primera vez)."""
    monkeypatch.setattr(reports, "pdf_pages", lambda body: _n21_pages())
    prev = _informe()
    latest22 = {"id": "22-2026", "number": 22, "year": 2026, "issued": "2026-12-14", "informe_url": prev["url"]}
    log = _Log()
    out = reports.acquire_informe(latest22, None, prev, log, date(2026, 12, 15), prev_bytes={prev["archive"]: b"%PDF-"}.get)
    assert (out["reader"], out["communique"], out["icenProvisional"]["icen"]) == (reports.reader_version(), "22-2026", 5.0)
    assert "informe-other-communique" not in log.codes()


@pytest.mark.parametrize("prev, files, code", [
    (_informe(carried=True), {}, None),                                    # arrastrado: nada que releer
    (_informe(reader="x"), {}, "informe-reread-failed"),                   # la copia no está
    (_informe(), {"archive/sources/enfen-comunicados/abc.pdf": b"<html>"}, "informe-reread-failed"),
])
def test_informe_that_cannot_be_reread_is_kept(prev, files, code):
    log = _Log()
    out = reports._reuse_informe(prev, files.get, log, date(2026, 12, 1), None)
    assert out is prev
    assert log.codes() == ([code] if code else [])


def test_informe_reread_with_nothing_valid_is_kept(monkeypatch):
    monkeypatch.setattr(reports, "pdf_pages", lambda body: ["Informe técnico sin tablas"] * 3)
    prev = _informe()
    log = _Log()
    assert reports._reuse_informe(prev, {prev["archive"]: b"%PDF-1"}.get, log, date(2026, 12, 1), None) is prev
    assert log.codes() == ["informe-reread-failed"]
