"""Un peligro escrito de otra forma sigue siendo ese peligro («huayco», «alud», «lluvia torrencial», «se activó la
quebrada»), y un lugar o una frase hecha que usa la misma palabra no lo es."""

from __future__ import annotations

import json
import re
import time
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
    ("Avalancha en el estadio deja tres heridos", "huaico"),
    ("Avalancha de Hinchas de Alianza en Matute", "huaico"),
    ("Avalancha en un concierto deja tres heridos", "huaico"),
    ("Avalancha y estampida en una discoteca", "huaico"),
    ("Aumenta el caudal electoral de la oposición", "inundacion"),
    ("Aumento de caudal electoral en las encuestas", "inundacion"),
    ("Aumento de la temperatura mundial bate marcas", "calor"),
    ("Aumento de temperatura corporal: cuándo ir al médico", "calor"),
    ("Aumento de la temperatura en el mar de Piura", "calor"),
    ("Aumento de la temperatura superficial del océano", "calor"),
    ("Incremento de la temperatura marina en Paita", "calor"),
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
    ("Quema de rastrojos en Puno", "Quema de rastrojo en Puno"),
    ("Reactivación de quebradas en Chosica", "Se reactivan las quebradas en Chosica"),
    ("Viento huracanado en Ica", "Vientos huracanados en Ica"),
    ("Incremento de la temperatura media en la costa", "Aumento de la temperatura promedio en la costa"),
    ("Alud en los Andes", "Avalancha en los Andes"),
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


@pytest.mark.parametrize("place", [
    "barrio Huayco", "sector Huayco", "localidad de Huayco", "anexo Huayco", "caserío Huayco", "centro poblado Huayco",
    "asentamiento humano Huayco", "A.H. Huayco", "AA.HH. Huayco", "urbanización Huayco", "Urb. Huayco", "comunidad de Huayco",
    "santuario del Huayco", "mercado Huayco", "parque Huayco", "plaza Huayco", "puente Huayco", "calle Huayco", "avenida Huayco",
    "Av. Huayco", "jirón Huayco", "Jr. Huayco", "sector de Huerta huayco", "El Huayco Bajo",
])
def test_a_place_called_huayco_is_not_an_event(place):
    assert N.hazards(f"Inauguran obra en {place}, en San Martín") == []


def test_the_official_fire_report_of_a_hamlet_called_huayco_is_only_a_fire():
    """Reporte del COEN N.° 15370: el sector se llama Huerta huayco, y el boletín lo contaba como quebrada activada."""
    assert N.hazards("Incendio forestal en el distrito de Limatambo (Cusco)",
                     "Se produjo un incendio forestal en el sector de Huerta huayco, comunidad de Pampaconga") == ["incendio"]


@pytest.mark.parametrize("title, summary", [  # frases inventadas: la palabra que va antes no es parte de un nombre
    ("Destruye puente huaico en Chosica", ""), ("Bloquea avenida huaico en Chosica", ""),
    ("Once Muertos Por El Huaico En Chosica", ""), ("Limpian la calle del huaico en Chosica", ""),
    ("Emergencia en Chosica, El Huaico sepultó viviendas", ""),
    ("Se cae el puente", "Huaico arrastró la estructura en Matucana"),
    ("Aíslan sector Matucana huaico y lluvias", ""),
])
def test_a_real_huaico_next_to_a_place_word_is_still_a_huaico(title, summary):
    assert "huaico" in N.hazards(title, summary)


def test_a_flooded_market_is_a_flood():
    assert "inundacion" in N.hazards("Lluvias inundan el mercado de Piura")


def test_a_warmer_sea_is_el_nino_and_not_a_heat_wave():
    assert N.hazards("Incremento de la temperatura del mar en Paita") == ["enso"]
    assert N.hazards("Aumento de temperaturas del agua del mar en Paita") == ["enso"]


@pytest.mark.parametrize("piece", ["quebrada ", "río a ", "aviso del senamhi: ", "sector de Aa ", "alud a ", "avalancha ", "aumento de "])
def test_a_hostile_text_does_not_stall_the_reader(piece):
    """Un canal roto o ajeno no puede atascar la lectura: 100 000 letras, muy por debajo de lo que tardaría un patrón que retrocede."""
    start = time.perf_counter()
    N.hazards(piece * (100_000 // len(piece)))
    assert time.perf_counter() - start < 5
