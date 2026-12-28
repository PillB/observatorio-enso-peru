"""Un peligro escrito de otra forma sigue siendo ese peligro («huayco», «alud», «lluvia torrencial», «se activó la
quebrada»), y un lugar o una frase hecha que usa la misma palabra no lo es."""

from __future__ import annotations

import json
import re
from pathlib import Path

import pytest

from enso import news as N

REAL = json.loads((Path(__file__).parent / "fixtures" / "news-grafias" / "titulares.json").read_text(encoding="utf-8"))
#: Un medio de todo el país: solo guarda la nota si el peligro está en el titular.
GENERAL = N.Feed("general", "Medio", "peru", "https://medio.pe/rss", scope="general")


@pytest.mark.parametrize("case", REAL["trae"], ids=lambda c: c["titular"][:50])
def test_a_real_headline_carries_the_hazard_a_reader_sees(case):
    assert case["peligro"] in N.hazards(case["titular"])


@pytest.mark.parametrize("case", [c for c in REAL["trae"] if c["peligro"] != "sismo"], ids=lambda c: c["titular"][:50])
def test_a_national_outlet_keeps_the_note(case):
    """Los sismos de menos de 4 no entran, por otra regla: por eso su caso no está aquí."""
    assert N.relevance(GENERAL, case["titular"], "") == "impacto"


@pytest.mark.parametrize("case", REAL["no_trae"], ids=lambda c: c["titular"][:50])
def test_a_place_or_a_figure_of_speech_is_not_the_hazard(case):
    assert case["peligro"] not in N.hazards(case["titular"])


def test_a_neighbourhood_name_does_not_hide_a_real_hazard():
    """El barrio Huayco también se inunda, y ahí también cae un huaico."""
    assert "lluvias" in N.hazards("Vecinos del barrio Huayco en Tarapoto afectados por colapso de desagüe tras torrencial lluvia")
    assert "huaico" in N.hazards("Cae huayco en el barrio Huayco de Tarapoto")


@pytest.mark.parametrize("title, hazard", [  # frases inventadas
    ("Un alud de críticas recibió el ministro", "huaico"),
    ("Avalancha de turistas en Máncora por feriado largo", "huaico"),
    ("Suspenden actividades en la quebrada por obras", "huaico"),
    ("Más de 100 mil en riesgo junto al río Huaycoloro", "huaico"),
    ("Descargas eléctricas matan a dos obreros en Ate", "lluvias"),
    ("Artesanías dan vida al santuario del Huayco", "huaico"),
])
def test_words_that_look_like_a_hazard_and_are_not(title, hazard):
    assert hazard not in N.hazards(title)


@pytest.mark.parametrize("one, other", [  # la misma noticia escrita de dos formas: los mismos peligros
    ("Alud de San Gabán deja 61 muertos", "Alud de lodo deja 61 muertos"),
    ("Lluvia torrencial en Piura", "Lluvias torrenciales en Piura"),
    ("Intensa precipitación en Tumbes", "Intensas precipitaciones en Tumbes"),
    ("Viento fuerte en Ica", "Vientos fuertes en Ica"),
    ("Descenso de temperatura en Puno", "Descenso de temperaturas en Puno"),
    ("Incremento de temperatura en Loreto", "Incremento de las temperaturas en Loreto"),
    ("Se activó la quebrada Huaycoloro", "Activación de la quebrada Huaycoloro"),
    ("La quebrada San Carlos se activó", "Se activó la quebrada San Carlos"),
    ("El río Piura podría desbordarse", "El río Piura se desbordó"),
    ("Ceniza volcánica cae en Omate", "Cenizas volcánicas caen en Omate"),
    ("Caída de ceniza en Omate", "Caída de cenizas en Omate"),
    ("Un lahar baja hacia Omate", "Lahares bajan hacia Omate"),
    ("Cierre de puertos en el litoral norte", "Cierre de 87 puertos en el litoral norte"),
    ("Puertos cerrados en el litoral norte", "Olas anómalas en el litoral norte"),
    ("Escasez de agua en Ica", "Escasez hídrica en Ica"),
])
def test_two_spellings_of_the_same_news_have_the_same_hazards(one, other):
    found = N.hazards(one)
    assert found and found == N.hazards(other)


def test_i_and_y_are_the_same_word_in_every_archived_headline():
    """«Huaico» y «huayco» son la misma palabra: cambiar la letra no cambia los peligros de ningún titular archivado."""
    raw = (Path(__file__).parent / "fixtures" / "live-run" / "raw").glob("news-*/*.xml")
    titles = {t for p in raw for t in re.findall(r"<title>([^<]*)</title>", p.read_text(encoding="utf-8", errors="replace"))
              if re.search(r"huaico", t, re.I)}
    assert len(titles) > 50
    for t in titles:
        assert N.hazards(t.replace("uaico", "uayco").replace("UAICO", "UAYCO")) == N.hazards(t), t


@pytest.mark.parametrize("title, forest", [
    ("Incendio de pastizales arrasa 200 hectáreas en Cusco", True), ("Quema de pastos amenaza bosque en Áncash", True),
    ("Incendio en un almacén de Paruro", False),
])
def test_a_grass_fire_is_a_wildfire_and_a_warehouse_fire_is_not(title, forest):
    assert (N.relevance(GENERAL, title, "") == "impacto") is forest
