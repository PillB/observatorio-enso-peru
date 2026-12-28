"""Las notas en el esquema del equipo de prevención (news_equipo)."""

import csv
import io

import pytest

from conftest import FIX
from enso import news as N
from enso import news_equipo as NE
from enso.historico import esquema as E
from enso.historico.enso import EnsoCalendar
from enso.historico.territorio import territory


def _cal():
    return EnsoCalendar.from_files(FIX / "igp-icen.txt", FIX / "cpc-oni.txt")


def _item(**kw):
    base = {"id": "abc123", "first_seen": "2026-02-03T10:00:00+00:00", "published": "2026-02-03T09:00:00+00:00",
            "feed": "andina", "outlet": "Andina", "relevance": "impacto", "hazards": ["huaico"],
            "title": "Huaico en Chosica", "summary": "Un huaico bajó por la quebrada.", "link": "https://example.pe/n1",
            "geo": {"method": "texto", "places": [{"code": "150110", "level": "distrito", "name": "Lurigancho",
                                                    "confidence": 0.9, "method": "texto"}]}}
    return {**base, **kw}


def test_columns_start_with_the_teams_thirteen_in_order():
    assert NE.FIELDS[:13] == E.TEAM_COLUMNS


def test_a_located_hazard_note_becomes_a_row_with_the_team_columns():
    (r,) = NE.rows([_item()], territory(), _cal())
    assert r["Date"] == "2026-02-03" and r["DangerType"] == "Huayco/Alud"
    assert r["Ubigeo"] == "150110" and r["Distrito"] and r["Provincia"] and r["Departamento"] == "Lima"
    assert r["Fuente"] == "https://example.pe/n1" and r["Latitud"] and r["Longitud"]
    assert r["FechaTipo"] == "publicacion" and r["DuraciónEvento"] in ("", None)  # una nota no da la duración


def test_notes_without_a_climate_hazard_or_a_place_have_no_row():
    t, c = territory(), _cal()
    assert not NE.rows([_item(hazards=["sismo"])], t, c)
    assert not NE.rows([_item(hazards=["emergencia"])], t, c)
    assert not NE.rows([_item(geo={"places": []})], t, c)
    assert not NE.rows([_item(feed="firms", hazards=["incendio"])], t, c)


def test_one_row_per_place_and_duplicate_codes_are_dropped():
    places = [{"code": c, "level": "departamento", "name": c, "confidence": 0.9, "method": "campo"} for c in ("24", "20", "24")]
    rows = NE.rows([_item(geo={"method": "campo", "places": places})], territory(), _cal())
    assert [r["Ubigeo"] for r in rows] == ["24", "20"]
    assert {r["NivelUbigeo"] for r in rows} == {"departamento"}


def test_csv_is_safe_for_spreadsheets_and_keeps_ubigeo_as_text():
    out = NE.to_csv([_item(title="=HYPERLINK(1)", summary="")], territory(), _cal())
    assert out.startswith("﻿")
    (r,) = list(csv.DictReader(io.StringIO(out.lstrip("﻿"))))
    assert r["Descripción"].startswith("'=") and r["Ubigeo"] == "150110"


def _danger(**kw):
    (r,) = NE.rows([_item(**kw)], territory(), _cal())
    return r["DangerType"]


def test_notes_saved_before_the_hazards_field_get_it_from_their_text():
    item = _item(title="Huaico bloquea la carretera en Chosica", summary="")
    del item["hazards"]
    assert _danger(**{k: v for k, v in item.items() if k != "hazards"}) == "Huayco/Alud"


def test_specific_dangers_come_from_the_text_not_the_broad_tag():
    assert _danger(hazards=["huaico"], title="Deslizamiento de tierra bloquea la vía", summary="") == "Deslizamiento"
    assert _danger(hazards=["huaico"], title="Huaico y deslizamiento en Chosica", summary="") == "Huayco/Alud"
    assert _danger(hazards=["frio"], title="Granizada en Puno", summary="") == "Granizada"
    assert _danger(hazards=["frio"], title="Nevada cubre Tacna", summary="") == "Nevada"
    assert _danger(hazards=["frio"], title="Heladas en Cusco", summary="") == "Helada/Friaje"


@pytest.mark.parametrize("title, danger", [
    ("Carretera Central bloqueada por caída de rocas en Huarochirí tras lluvias", "Deslizamiento"),  # titular real
    ("Desprendimiento de piedras en la Costa Verde", "Deslizamiento"), ("Corrimiento de tierras en Puno", "Deslizamiento"),
    ("Desplazamiento de tierras en Puno", "Deslizamiento"), ("Deslave sepulta casas en Puno", "Deslizamiento"),
    ("Alud deja 61 muertos en San Gabán", "Huayco/Alud"), ("Caída de rocas y huaico en Matucana", "Huayco/Alud"),
    ("Incendio forestal en Cusco por la falta de lluvias", "Incendio forestal"),
    ("Falta de lluvias en Puno", "Sequias"),
    ("Quema de rastrojos en Puno", "Incendio forestal"), ("Incendio de pastos en Cusco", "Incendio forestal"),
])
def test_the_type_follows_what_the_note_says(title, danger):
    """Una roca que cae es un deslizamiento, no un huaico, como en el catálogo histórico; y en un incendio por falta de
    lluvias el hecho es el incendio."""
    assert _danger(hazards=N.hazards(title), title=title, summary="") == danger


@pytest.mark.parametrize("title", [
    "Incendio forestal en Cusco", "Incendio de pastizal en Cusco", "Incendio de pastos en Cusco", "Incendio de bosque en Cusco",
    "Quema agrícola en Puno", "Quema de pastizales en Puno", "Quema de pastos en Puno", "Quema de rastrojo en Puno",
    "Quema de bosques en Puno", "Wildfire in Cusco", "Forest fires in Cusco",
])
def test_every_wildfire_the_reader_keeps_reaches_the_team(title):
    """El lector (``FOREST_FIRE_RE``) y la tabla del equipo tienen que llamar forestal a los mismos incendios. Un «foco de
    calor» no entra en la tabla: es una detección del satélite, no un incendio reportado."""
    assert N.FOREST_FIRE_RE.search(title)
    assert _danger(hazards=["incendio"], title=title, summary="") == "Incendio forestal"
    assert NE._specific("incendio", NE.key("Focos de calor en Ucayali")) is None


def test_only_forest_fires_enter():
    assert not NE.rows([_item(hazards=["incendio"], title="Incendio destruye una vivienda en Comas", summary="")], territory(), _cal())
    assert _danger(hazards=["incendio"], title="Incendio forestal en Cusco", summary="") == "Incendio forestal"
