"""Perspectiva del comunicado oficial ENFEN N° 21-2026 (30 nov 2026, PDF real archivado por el sitio).

Su oración de Niño 1+2 dice: «El Niño costero (región Niño 1+2) se extendería hasta julio de 2027, con una magnitud
extraordinaria hasta febrero del mismo año, para luego cambiar a fuerte hasta mayo». El lector exigía un año de
cuatro cifras después del mes y solo conocía «disminuir/reducir/bajar a»: publicó la perspectiva con ``until`` y
``then`` vacíos y sin ningún aviso (``outlookUnread`` falso), cuando el comunicado sí daba los dos."""

from __future__ import annotations

from pathlib import Path

import pytest

from enso import reports as R
from enso.feeds import peru

REP = Path(__file__).parent / "fixtures" / "reports"
C21 = peru.pdf_text((REP / "comunicado-enfen-21-2026.pdf").read_bytes())


def test_communique_21_outlook_reads_until_and_then():
    out = {o["region"]: o for o in R.communique_outlook(C21, "Alerta de El Niño Costero")}
    # «hasta febrero del mismo año»: el año es el de «hasta julio de 2027», antes en la misma oración.
    assert out["nino12"]["magnitude"] == "extraordinaria" and out["nino12"]["until"] == "2027-02"
    assert out["nino12"]["then"] == "fuerte"  # «para luego cambiar a fuerte»
    assert out["nino34"]["magnitude"] == "muy_fuerte" and out["nino34"]["until"] == "2027-02"
    assert out["nino34"]["then"] is None  # «declinación … condición neutra»: no es una magnitud
    assert R.outlook_unread(C21, list(out.values())) == []


def test_a_month_without_year_is_not_guessed_and_is_loud():
    """«hasta mayo» sin año ni «del mismo año»: no se adivina el año, y la región queda como no leída (aviso), en
    vez de publicarse sin fecha en silencio."""
    t = ("En la región Niño 1+2 se espera que El Niño costero continúe hasta julio de 2027, con una magnitud fuerte "
         "hasta mayo, para luego disminuir a moderada.")
    out = R.communique_outlook(t, "Alerta de El Niño Costero")
    assert out[0]["until"] is None and out[0]["then"] == "moderada"
    assert R.outlook_unread(t, out) == ["nino12"]


@pytest.mark.parametrize("phrase, until", [
    ("hasta febrero del mismo año", "2027-02"),
    ("hasta febrero de ese año", "2027-02"),
    ("hasta febrero de ese mismo año", "2027-02"),
    ("hasta febrero de 2028", "2028-02"),  # un año escrito gana al de antes
    ("hasta fines de febrero del mismo año", "2027-02"),
])
def test_same_year_wordings(phrase, until):
    t = f"El Niño costero (región Niño 1+2) se extendería hasta julio de 2027, con una magnitud extraordinaria {phrase}."
    out = R.communique_outlook(t, "Alerta de El Niño Costero")
    assert out[0]["until"] == until
    assert R.outlook_unread(t, out) == []


def test_year_after_the_magnitude_is_not_used_for_same_year():
    """El año se toma de lo que va antes de la magnitud, no de una fecha posterior de la misma oración."""
    t = ("En la región Niño 1+2 se espera una magnitud fuerte hasta marzo del mismo año, y luego condiciones neutras "
         "hasta julio de 2027.")
    out = R.communique_outlook(t, "Alerta de El Niño Costero")
    assert out[0]["until"] is None
    assert R.outlook_unread(t, out) == ["nino12"]


def _informe(name: str):
    import gzip
    import json
    d = json.loads(gzip.open(REP / name, "rt", encoding="utf-8").read())
    return R.parse_informe(d["pages"], d["source"])


def test_informe_of_27_november_with_a_repeated_cover_number_is_flagged():
    """El informe del 27 nov 2026 (dirección «…-ano-12-n21») lleva en la portada «AÑO 12 N° 20», el número del
    informe del 11 nov. Se publica el de la portada, se guarda el de la dirección y se avisa."""
    ext = _informe("informe-tecnico-enfen-ano-12-n21-al-27-noviembre-2026.pages.json.gz")
    assert (ext.data["number"], ext.data["numberUrl"], ext.data["dataTo"]) == (20, 21, "2026-11-27")
    codes = [i for i in ext.issues if i.code == "informe-number-mismatch"]
    assert [c.severity for c in codes] == ["warning"]
    assert all(n in codes[0].message for n in ("N° 20", "N° 21"))
    assert R.informe_summary(ext)["numberUrl"] == 21


def test_informe_whose_cover_and_address_agree_is_not_flagged():
    ext = _informe("informe-tecnico-enfen-ano-12-n20-al-11-noviembre-2026.pages.json.gz")
    assert ext.data["number"] == 20 and "numberUrl" not in ext.data
    assert not [i for i in ext.issues if i.code == "informe-number-mismatch"]
