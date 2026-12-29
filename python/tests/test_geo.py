"""Ubicación de noticias y avisos: precisión sobre los conjuntos etiquetados a mano, coordenadas y correcciones."""

from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

from enso import geo_overrides as GO
from enso.geo import legacy_fields, locate_item
from enso.limites import locate
from tools import geo_eval

GOLD = Path(__file__).parent / "geo"


# --- Precisión (puerta de calidad) --------------------------------------------------------

@pytest.mark.parametrize("name", ["gold-noticias.jsonl", "holdout-noticias.jsonl", "review-tercera.jsonl"])
def test_precision_on_hand_labelled_news(name):
    """Notas reales etiquetadas a mano. Una nota mal ubicada es peor que una sin lugar: la puerta es la precisión.

    ``review-tercera`` revisa predicciones (su exhaustividad no es una medida independiente)."""
    m = geo_eval.evaluate(geo_eval.load([GOLD / name]), geo_eval.predict)
    assert m["items"] >= 100
    assert m["misplacedRate"] <= 0.02, m
    assert m["depPrecision"] >= 0.98, m
    assert m["finePrecision"] >= 0.97, m
    assert m["depRecall"] >= 0.9, m


# --- Texto ----------------------------------------------------------------------------------

@pytest.mark.parametrize("title,code,max_conf", [
    ("Sismo de magnitud 4.2 a 71 km al S de Camaná, Perú", "04", 0.55),
    ("Sismo de magnitud 5.2 a 18 km al SSE de Camaná, Perú", "04", 0.7),
    ("Sismo de 4.0 a 8 km al NE de Sullana", "2006", 0.7),
    ("Temblor frente a las costas de Pisco", "11", 0.7),
])
def test_distance_from_a_town_is_a_reference_not_the_place(title, code, max_conf):
    g = locate_item({"title": title})
    assert [p["code"] for p in g["places"]] == [code]
    assert g["places"][0]["confidence"] <= max_conf
    assert "referencia" in g["places"][0]["rule"]


@pytest.mark.parametrize("title,codes", [
    ("Sismo de magnitud 4.0. 20/10/2026 10:00 hora de Lima", []),
    ("Huaico en Kimbiri afecta viviendas", ["080907"]),
    ("Estación Lagarto (distrito de Raimondi, provincia de Atalaya, departamento de Ucayali)", ["250201"]),
    ("Perú busca esferas para almacenar GLP fuera de Lima", []),
    ("Extinguen incendios en los distritos de Uñón (Arequipa), Pallpata, Pampamarca y Ccatcca (Cusco). "
     "En los distritos de Pallpata, Pampamarca y Ccatcca, los comuneros", ["040412", "080805", "080506", "081205"]),
])
def test_reported_misplacements(title, codes):
    g = locate_item({"title": title}) or {}
    assert [p["code"] for p in g.get("places") or []] == codes


@pytest.mark.parametrize("title,codes", [
    # Mensajes del canal del SENAMHI del 9 y del 27-11-2026.
    ("SENAMHI, en este momento: en Canta, sierra de Lima, se registran lluvias que persistirán durante las próximas horas.", ["1504"]),
    ("Estas precipitaciones se presentan en las zonas de Canta y Matucana.", ["1504", "150701"]),
    # El departamento de Lima, y no la provincia, que es Lima Metropolitana.
    ("IGP instala radar en la sierra de Lima para anticipar El Niño", ["15"]),
    ("Lluvias en la región Lima dejan 57 quebradas activas", ["15"]),
    ("Los ríos Rímac, Mala y Cañete, en el departamento de Lima, crecen", ["15"]),
    ("Hay 93 puntos críticos en Lima provincias", ["15"]),
    ("Temblor en Mala, provincia de Cañete, región Lima", ["1505"]),
    ("Lluvias en la región Lima: llovizna anega calles de Huacho y Barranca", ["150801", "1502"]),
    ("Huaico en Canta, Lima", ["1504"]),
    ("Incendio en un almacén de Huaral, Lima", ["1506"]),
    ("Las lluvias afectaron a Iquitos, Putumayo y Requena, en Loreto", ["160101", "1608", "1605"]),
    ("Las lluvias afectaron a Iquitos, Putumayo y Requena", ["160101", "1608", "1605"]),
    # Los ríos de una enumeración no son los distritos del mismo nombre, aunque el primero no esté en el nomenclátor.
    ("Se registran lluvias intensas en las cuencas medias y altas de los ríos Chillón, Rímac y Lurín, en las zonas de Canta y Matucana.",
     ["1504", "150701"]),
    ("En Lima ya se limpiaron los ríos Chillón, Rímac y Lurín", ["1501"]),
    ("Defensa Civil inspeccionó puentes sobre los ríos Chamán, Jequetepeque, Chicama, Moche, Virú y Chao", ["13"]),
    # … salvo el Santa, que desemboca en el límite de La Libertad con Áncash.
    ("Inspeccionan puentes de La Libertad sobre los ríos Moche, Virú, Chao y Santa", ["13"]),
    ("Alertan por la crecida de los ríos Santa, Nepeña y Casma", ["02"]),
    ("La Libertad: crecida de los ríos Chao y Santa", ["13"]),
    ("Piura: alertan de crecidas en los ríos Chira, Piura y Tumbes", ["20", "24"]),
    # … y ubican la nota en su departamento, como «el río Piura»…
    ("Senamhi alerta del riesgo de desbordes de los ríos Chira, Piura y Tumbes por lluvias intensas", ["20", "24"]),
    ("DESBORDE DE LOS RÍOS RÍMAC Y LURÍN", ["15"]),
    ("Ríos Chira y Tumbes superan umbrales rojos de caudal", ["20", "24"]),
    ("CRECIDA DE RÍOS CHIRA Y TUMBES", ["20", "24"]),
    ("Los Ríos Chillón, Rímac y Lurín aumentan su caudal", ["15"]),
    # Ríos también es un apellido.
    ("Alcalde Juan Ríos Vega, Cusco en emergencia por huaicos", ["08"]),
    ("Alcalde Ríos Piura declara emergencia en Cusco", ["08"]),
    ("Los ríos Chillón, Rímac y Lurín superaron los valores normales", ["15"]),
    # «a 72 km al O de Chimbote, Santa – Áncash»: todos son la referencia, y no el lugar del sismo.
    ("Sismo de magnitud 3.6: referencia 72 km al O de Chimbote, Santa - Áncash", ["02"]),
    ("Epicentro(Mar) Referencia72 km al O de Chimbote, Santa – ÁncashProfundidad 41 km", ["02"]),
    # La provincia de la referencia se conserva si lo más preciso queda en otra…
    ("Temblor en Lima: IGP reporta sismo de 4.5 a 25 km al oeste de Mala, Cañete", ["1501", "1505"]),
    ("Sismo de 5 a 40 km al oeste de Atico, Caravelí. Se sintió en Camaná", ["0403", "0402"]),
    ("Sismo de 5 a 25 km al oeste de Mala, Cañete. Se sintió en Sullana", ["2006", "15"]),
    # La distancia pasa a la provincia y al departamento del primer nombre, y no a otro lugar que va después de la coma.
    ("A 35 km al este de Lima, Chosica amanece bajo el lodo tras un huaico", ["150118"]),
    ("Al sur de Ica, Nasca reporta huaicos", ["1103"]),
    ("Lluvias al norte de Lima, Huaral y Barranca", ["1506", "1502"]),
    ("Mar frente a Talara y Paita supera en 10 °C su temperatura habitual", ["20"]),
    ("Mar cálido frente a las costas de Talara y Paita", ["20"]),
    ("Huaico al este de Lima y Matucana queda aislada", ["150701"]),
    # … y no si solo da la distancia.
    ("Choque en Huaral, a 80 km de Lima", ["1506"]),
    ("Temblor en Camaná: sismo de 4.5 a 71 km al sur de Camaná, Arequipa", ["0402"]),
    # «Los distritos al norte de Lima Metropolitana» están en ella: no es una distancia.
    ("En Canta, sierra de Lima, se registran lluvias. Es probable que se desplacen hacia los distritos ubicados al norte de"
     " Lima Metropolitana.", ["1504", "1501"]),
    # En los demás lugares no se sabe si quedan dentro: se afirma el departamento.
    ("Lluvias en distritos al norte de Lima, como Huaral y Canta", ["1506"]),
    ("Alerta en los distritos al norte de Chimbote", ["02"]),
    ("Lluvia en los distritos ubicados al norte de Chosica", ["15"]),
    # El distrito Villa El Salvador no es el país.
    ("Presentan puntos críticos en Lima Metropolitana, como Ate y Villa El Salvador", ["150103", "150142"]),
    ("Terremoto en El Salvador deja daños en San Miguel", []),
    # La distancia vale para toda la lista, y «Lima» no estaba entre los lugares ya elegidos.
    ("Mar caliente frente a Piura, Lima e Ica", ["20", "15", "11"]),
    ("Sismo de 5.2 a 40 km al oeste del Callao, Lima. Se sintió en Ica y Áncash", ["15", "11", "02", "07"]),
    ("Sismo de 5.2 a 40 km al oeste de Lima. Se sintió en Ica y Áncash", ["15", "11", "02"]),
    # Tras un distrito de la capital, «Lima» sigue siendo su provincia, y apoya a los otros.
    ("Accidente en Chorrillos, Lima: hay heridos de Miraflores", ["150108", "150122"]),
    ("Garúa en Chaclacayo, Lima. Las lluvias llegaron a Miraflores, San Luis y Surco", ["150107", "150122", "150134", "150140"]),
    ("Incendio en Surco, Lima", ["150140"]),
    ("Serenos de San Isidro, Miraflores y San Borja, Lima", ["150122", "150130"]),
    ("Aprueban una obra en el distrito de Miraflores, provincia y departamento de Lima", ["150122"]),
    # En los demás departamentos, el nombre repetido sigue diciendo el departamento o el distrito.
    ("Lluvias intensas en los distritos Piura, Veintiséis de Octubre y Catacaos, de la provincia y departamento de Piura",
     ["200101", "200115", "200105"]),
    ("Lluvias en el departamento de Tumbes. Daños en el cabildo, en el distrito, provincia y departamento Tumbes", ["24"]),
    ("Lluvias en Huancayo, Lima", ["1201", "1501"]),
    ("Huaico en Canta, Lima. Garúa en Lima", ["1504", "1501"]),
    ("Serranías de Lima: lluvias", ["15"]),
    ("Huaicos en la sierra norte de Lima", ["15"]),
    ("Lluvias en la sierra central de Lima", ["15"]),
    ("Lluvias en la sierra centro de Lima", ["15"]),
    # Cada «Lima» se lee por separado: la sierra es el departamento y la garúa, la capital.
    ("Se registra llovizna en Lima. En Canta, sierra de Lima, llueve", ["1501", "1504"]),
    ("Lluvia en Lima inunda calles de Miraflores y Surco; huaicos en la sierra de Lima", ["150122", "150140"]),
    ("Huaico en Huarochirí, región Lima. Cortan el agua en Lima y Callao", ["1507", "1501", "0701"]),
    ("La gobernadora regional de Lima inauguró una obra en Huaral", ["1506"]),
    # «Grau» puede ser una persona, aunque después se nombre Apurímac.
    ("Libro sobre Grau se presenta en Apurímac", ["03"]),
    ("Piden la carretera hacia Grau y Cotabambas", ["0307", "0305"]),
    ("Lluvias en Rioja, región San Martín", ["2208"]),
    # La provincia, como antes.
    ("Lluvia ligera en Lima", ["1501"]),
    ("Lluvia ligera en Lima metropolitana", ["1501"]),
    ("Obras en el distrito de Pachacámac, provincia de Lima", ["150123"]),
    ("Lluvias en Huaral, Lima y Callao", ["1506", "1501", "0701"]),
    ("Lluvias en la región Lima Metropolitana", ["1501"]),
    # Luya Urco es un barrio de Chachapoyas, y no la provincia de Luya.
    ("¡PELIGRO EN LUYA URCO! Vecinos de Chachapoyas, en Amazonas, alertan sobre un árbol", ["0101"]),
    ("Obras de saneamiento en Luya, Amazonas", ["0105"]),
    # Una ciudad que es capital de provincia no es un homónimo, aunque la nota nombre otros departamentos.
    ("Emergencia por lluvias en Pucallpa, Piura y Tumbes", ["250101", "20", "24"]),
    ("Lluvias en Piura y Chimbote", ["20", "021801"]),
    # … y no si es una localidad: su nombre se repite (reporte 15589 del COEN, 6-11-2026).
    ("Incendio en la localidad de Sicuani, sector de Qala Qala, distrito de Ichuña, provincia de General Sánchez Cerro", ["180204"]),
    ("Lluvias en la localidad de Iquitos, distrito de Tambogrande, Piura", ["200114"]),
    ("Chimbote: trasladan a Lima a una niña con dengue", ["021801", "1501"]),
    ("Lluvias en Arequipa: colapsa un puente en Chaglla", ["04"]),
    ("Verónika Mendoza asume en Cusco. Para Mendoza, lo primero son las lluvias", ["08"]),
    ("Pausa por lluvias en Ica. En Pausa no hay clases", ["11"]),
    ("Lluvias en Ica: la ayuda llega del Ejército de Salvación", ["11"]),
    ("Huaico en Huánuco afecta a la comunidad de Puquio", ["10"]),
    ("Verónika Yauri asume en Piura. Para Yauri, lo primero son las lluvias", ["20"]),
    ("Inundación en Ucayali: rescatan a Nauta", ["25"]),
    ("Huaico en Áncash: rescatan a la familia de Juli", ["02"]),
    ("Lluvias en Puquio, Ayacucho", ["050601"]),
    # Un buque no es el puerto cuyo nombre lleva, y lo que sigue a la coma sí es un lugar.
    ("El B.A.P. Chimbote y el BAP Talara llevan ayuda a Tumbes", ["24"]),
    ("El BAP «Tacna» y el B. A. P. Pisco llevan ayuda a Tumbes", ["24"]),
    ("Llega el BAP Tacna y Piura recibe la ayuda", ["20"]),
    ("Los BAP Chimbote y Talara llevan ayuda a Tumbes", ["24"]),
    ("Los buques B.A.P. Tacna, Paita y Pisco llevan ayuda a Tumbes", ["24"]),
    ("Con el BAP Paita, Tumbes y Piura reciben ayuda", ["24", "20"]),
    # Un nombre que también es una palabra no basta con un vecino cualquiera: ni con otro igual, ni con uno de otra frase.
    ("Vecinos de Canta y Supe piden ayuda", []),
    ("Lluvias en Matucana. En Canta hay huaicos", ["150701"]),
    ("La cantante presenta «Canta y Baila» en Cusco", ["08"]),
    ("Choque en la avenida Canta Callao, en Los Olivos", ["150117"]),
])
def test_the_department_of_lima_is_not_its_province_and_canta_is_a_place(title, codes):
    g = locate_item({"title": title}) or {}
    assert [p["code"] for p in g.get("places") or []] == codes


def test_item_carries_confidence_method_and_evidence():
    g = locate_item({"title": "Huaico afecta viviendas en el distrito de Chaclacayo"})
    p = g["places"][0]
    assert (p["code"], p["level"], p["method"]) == ("150107", "distrito", "texto")
    assert 0.5 <= p["confidence"] <= 1 and "Chaclacayo" in p["evidence"]
    assert g["country"] == "PE" and g["scope"] == "local"
    legacy = legacy_fields(g)
    assert legacy["departments"] == ["15"] and legacy["places"][0]["code"] == "150107"


# --- Coordenadas ------------------------------------------------------------------------------

@pytest.mark.parametrize("lat,lon,acc,code", [
    (-13.5167, -71.9787, 0, "080101"),   # Plaza de Armas del Cusco
    (-13.5298, -71.9546, 0, "080108"),   # Wanchaq
    (-13.5320, -71.9675, 0, "0801"),     # a metros del límite Cusco–Wanchaq: solo la provincia
    (-3.7491, -73.2538, 0, "160101"),    # Iquitos
    (-14.1, -75.7, 8, "1101"),           # epicentro con 8 km de error: provincia de Ica
])
def test_points_fall_in_the_right_unit(lat, lon, acc, code):
    hit = locate(lat, lon, acc)
    assert hit and hit["code"] == code, hit


def test_offshore_lake_and_neighbours():
    sea = locate(-13.9, -76.6)
    assert sea["code"] == "11" and sea["offshore"] and "mar" in sea["note"]
    assert locate(-15.8, -69.6)["code"] == "21"          # lago Titicaca, lado peruano
    assert locate(-18.48, -70.31) is None                 # Arica (Chile)
    assert locate(-16.17, -69.09) is None                 # Copacabana (Bolivia)
    assert locate(-0.18, -78.47) is None                  # Quito
    assert locate(-12, -82.5) is None                     # mar abierto, lejos de la costa
    assert locate(float("nan"), -77) is None


@pytest.mark.parametrize("lat,lon,code", [
    (-9.0152, -75.7691, "250307"),   # Boquerón (Padre Abad), creado en 2021
    (-8.0549, -79.0152, "130112"),   # Alto Trujillo, Ley N° 31644 (2022)
    (-12.3159, -73.8603, "080918"),  # Unión Asháninka (La Convención)
    (-11.3, -74.4, "120604"),        # Mazamari, que los límites de 2020 unían con Pangoa
    (-12.0167, -76.9333, "150118"),  # Huachipa: centro poblado de Lurigancho, no un distrito
])
def test_districts_created_after_2020_have_their_own_polygon(lat, lon, code):
    hit = locate(lat, lon)
    assert hit["code"] == code and hit["confidence"] == 0.95, hit


def test_usgs_epicentre_coordinates_win_over_text():
    g = locate_item({"title": "Sismo de magnitud 4.4 a 34 km al SSO de Huacho, Perú", "coords": [[-11.406, -77.687, 10]]})
    assert g["places"][0]["code"] == "15" and g["places"][0]["method"] == "coordenadas"


# --- Correcciones de la consola --------------------------------------------------------------

def _items():
    return [
        {"id": "a" * 16, "title": "Lluvias en Sullana dejan damnificados", "summary": "", "feed": "", "region": "peru",
         "published": "2026-10-20T10:00:00+00:00", "first_seen": "2026-10-20T10:00:00+00:00"},
        {"id": "b" * 16, "title": "Gobierno declara emergencia", "summary": "", "feed": "", "region": "peru",
         "places": [{"code": "20", "level": "departamento", "name": "Piura"}], "departments": ["20"], "geoSource": "medio",
         "published": "2026-10-19T10:00:00+00:00", "first_seen": "2026-10-19T10:00:00+00:00"},
        {"id": "c" * 16, "title": "Reporte de emergencia", "summary": "", "feed": "", "region": "peru",
         "places": [{"code": "080101", "level": "distrito", "name": "Cusco"}], "departments": ["08"], "geoSource": "texto",
         "published": "2026-01-01T10:00:00+00:00", "first_seen": "2026-01-01T10:00:00+00:00"},
    ]


def test_relocate_keeps_old_text_places_but_not_the_outlet_guess():
    items = _items()
    GO.apply_all(items, [], {})
    a, b, c = items
    assert a["geo"]["places"][0]["code"].startswith("2006")
    assert not (b.get("geo") or {}).get("places"), "el departamento del medio no es evidencia"
    assert c["geo"]["places"][0]["code"] == "080101" and c["geo"]["method"] == "anterior"


def test_overrides_apply_latest_revision_and_validate():
    items = _items()
    ovs = GO.valid_overrides({"overrides": [
        {"id": "a" * 16, "action": "set", "places": ["150122"], "rev": 1, "at": "x"},
        {"id": "a" * 16, "action": "set", "places": ["200601", "20"], "rev": 2, "at": "y"},
        {"id": "b" * 16, "action": "foreign", "rev": 1},
        {"id": "c" * 16, "action": "set", "places": ["999999"], "rev": 1},
        {"id": "z" * 16, "action": "confirm", "rev": 1},
        {"id": "a" * 16, "action": "borrar", "rev": 9},
        "basura",
    ]})
    q = GO.apply_all(items, ovs, {})
    a, b, c = items
    assert [p["code"] for p in a["geo"]["places"]] == ["200601"]  # el departamento sobra junto al distrito
    assert a["geo"]["places"][0]["confidence"] == 1.0 and a["geo"]["review"]["rev"] == 2
    assert a["geoSource"] == "correccion" and a["departments"] == ["20"]
    assert b["geo"]["country"] is None and b["geo"]["scope"] == "internacional" and "places" not in b
    assert c["geo"]["method"] == "anterior", "un código inválido no borra la ubicación"
    assert q["overrides"] == {"applied": 2, "unknownItem": 1, "rejected": 1, "held": 0}


def test_confirm_keeps_what_the_reviewer_saw_when_the_tagger_changes():
    items = _items()
    GO.apply_all(items, [{"id": "a" * 16, "action": "confirm", "places": ["150122"], "rev": 1}], {})
    g = items[0]["geo"]
    assert [p["code"] for p in g["places"]] == ["150122"] and g["review"]["action"] == "confirm"


def test_confirm_and_none():
    items = _items()
    GO.apply_all(items, [{"id": "a" * 16, "action": "confirm", "rev": 1}, {"id": "c" * 16, "action": "none", "rev": 1}], {})
    assert all(p["confidence"] == 1.0 for p in items[0]["geo"]["places"])
    assert items[2]["geo"]["places"] == [] and items[2]["geo"]["scope"] == "nacional"


class _Log:
    def __init__(self):
        self.events = []

    def add(self, *a):
        self.events.append(a)


class _Prev:
    def get(self, name):
        return {"overrides": [{"id": "a" * 16, "action": "none", "rev": 3}]} if name == "geo/overrides.json" else None


class _Down:
    def get(self, *a, **k):
        raise OSError("sin red")


def test_overrides_fall_back_to_previous_publication_when_console_is_down():
    log = _Log()
    slept = []
    ovs, src = GO.fetch_overrides(_Down(), _Prev(), log, url="https://enso-peru.pages.dev/api/geo/overrides",
                                  sleep=slept.append)
    assert src == "publicacion-anterior" and ovs[0]["rev"] == 3
    assert log.events and log.events[0][3] == "overrides-down"
    assert len(slept) == GO.OVERRIDES_TRIES - 1, "se reintenta antes de rendirse, sin esperar tras el último"


def test_overrides_retry_a_passing_failure_and_respect_retry_after():
    """Un 503 de Cloudflare o un corte de red en la única lectura dejaba la publicación del día con las correcciones
    de ayer. Ahora se reintenta (la lectura es idempotente); un 4xx es definitivo."""
    import httpx

    url = "https://enso-peru.pages.dev/api/geo/overrides"
    body = {"overrides": [{"id": "b" * 16, "action": "set", "places": ["15"], "rev": 2}]}
    replies = iter([httpx.ConnectError("corte"), httpx.Response(503, headers={"retry-after": "7"}), httpx.Response(200, json=body)])

    def net(req):
        r = next(replies)
        if isinstance(r, Exception):
            raise r
        return r

    log, slept = _Log(), []
    with httpx.Client(transport=httpx.MockTransport(net)) as c:
        ovs, src = GO.fetch_overrides(c, _Prev(), log, url=url, sleep=slept.append)
    assert src == "consola" and ovs[0]["id"] == "b" * 16
    assert not log.events
    assert 1.5 <= slept[0] <= 3.0 and slept[1] == 7.0  # espera exponencial con azar, luego la que pidió el servidor
    asked = []
    with httpx.Client(transport=httpx.MockTransport(lambda req: asked.append(1) or httpx.Response(404))) as c:
        ovs, src = GO.fetch_overrides(c, _Prev(), log, url=url, sleep=slept.append)
    assert src == "publicacion-anterior" and len(asked) == 1, "un 404 no se reintenta"


def test_console_items_window():
    items = _items()
    GO.apply_all(items, [], {})
    out = GO.console_items(items, datetime(2026, 10, 21, tzinfo=timezone.utc), {})
    assert [i["id"][0] for i in out] == ["a", "b"]  # la de enero queda fuera de la ventana
    assert set(out[0]) >= {"id", "title", "link", "outlet", "published", "geo"}


# --- Correcciones sobre avisos oficiales: solo con la cuenta que administra ----------------------

RED_RAIN = "f1c5d8705f3113b8"       # SENAMHI, lluvias, nivel 4: Piura, Lambayeque y Tumbes
RED_RIVER = "f60ab2d52031084e"      # SENAMHI, aviso hidrológico rojo del río Chira (Amotape)
TELEGRAM = "e1220b483f232412"       # Aviso del SENAMHI por Telegram: su nivel llega después, de los mapas
TSUNAMI = "fede5e03f4fe2b72"        # DHN: información sobre un sismo y si genera tsunami
DAMAGE = "a8e521016e707fef"         # INDECI: reporte de daños en La Unión (Piura)
PRESS = "f92bb96f0ce52ca3"          # SENAMHI por Telegram: nota de prensa, no es un aviso
WARNINGS = (RED_RAIN, RED_RIVER, TELEGRAM, TSUNAMI)
NOW = datetime(2026, 12, 24, 20, tzinfo=timezone.utc)


def _published():
    """Entradas reales del 22 al 24 de diciembre de 2026, tal como las guardó la publicación."""
    text = (Path(__file__).parent / "fixtures" / "geo" / "avisos-oficiales.jsonl").read_text(encoding="utf-8")
    return [json.loads(line) for line in text.splitlines()]


def _codes(items):
    return {i["id"]: [p["code"] for p in (i.get("geo") or {}).get("places") or []] for i in items}


def _apply_to_published(overrides, log=None):
    from enso import news as N

    items = _published()
    q = GO.apply_all(items, GO.valid_overrides({"overrides": overrides}), N.FEED_BY_ID, log=log, now=NOW)
    return items, q


@pytest.mark.parametrize("action,places", [("none", []), ("foreign", []), ("set", ["150101"]), ("confirm", ["150101"])])
def test_a_reviewer_cannot_move_an_official_warning(action, places):
    """Con cualquiera de las cuatro acciones, los avisos oficiales quedan donde los ubicó la fuente, y el reporte de
    daños y la nota de prensa sí reciben la corrección."""
    before = _codes(_apply_to_published([])[0])
    assert (before[RED_RAIN], before[RED_RIVER]) == (["20", "14", "24"], ["200502"])
    ids = [*WARNINGS, DAMAGE, PRESS]
    items, q = _apply_to_published([{"id": i, "action": action, "places": places, "rev": 1} for i in ids])
    assert _codes(items) == {**before, DAMAGE: places, PRESS: places}
    assert (q["overrides"]["held"], q["overrides"]["applied"]) == (4, 2)
    assert {i["id"] for i in items if (i.get("geo") or {}).get("review")} == {DAMAGE, PRESS}


def test_the_admin_can_move_an_official_warning_and_it_opens_an_incident():
    log = _Log()
    items, q = _apply_to_published([{"id": RED_RIVER, "action": "set", "places": ["200501"], "rev": 1, "admin": True}], log)
    assert _codes(items)[RED_RIVER] == ["200501"] and q["overrides"] == {"applied": 1, "unknownItem": 0, "rejected": 0, "held": 0}
    (level, *_, code, text), = log.events
    assert (level, code) == ("warning", "override-moved-warning") and "río Chira" in text


@pytest.mark.parametrize("flag", [None, False, "true", 1, "admin"])
def test_only_a_literal_admin_mark_counts(flag):
    """Una marca ausente (una publicación anterior) o de otro tipo no da permiso."""
    items, q = _apply_to_published([{"id": RED_RAIN, "action": "none", "rev": 1, "admin": flag}])
    assert _codes(items)[RED_RAIN] == ["20", "14", "24"] and q["overrides"]["held"] == 1


def test_a_held_correction_opens_an_incident_without_naming_anyone():
    log = _Log()
    _apply_to_published([{"id": RED_RAIN, "action": "none", "rev": 1, "username": "revisor01", "admin": False}], log)
    (level, *_, code, text), = log.events
    assert (level, code) == ("warning", "override-held-warning")
    assert "nivel 4: Piura" in text and "revisor01" not in text and "solo valen las de la cuenta que administra" in text


def test_a_console_that_does_not_say_who_made_it_yet_blames_nobody():
    """La primera publicación con esta regla lee la consola anterior, que no manda la marca «admin»."""
    log = _Log()
    items, q = _apply_to_published([{"id": RED_RIVER, "action": "set", "places": ["200501"], "rev": 1}], log)
    assert _codes(items)[RED_RIVER] == ["200502"] and q["overrides"]["held"] == 1
    (*_, code, text), = log.events
    assert code == "override-held-warning" and "volver a correr la publicación" in text and "contraseña" not in text


@pytest.mark.parametrize("days,opens", [(6, True), (8, False)])
def test_the_incident_lasts_what_the_map_does(days, opens):
    from enso import news as N

    items, log = _published(), _Log()
    published = datetime(2026, 12, 24, 17, tzinfo=timezone.utc)  # la de RED_RAIN
    GO.apply_all(items, [{"id": RED_RAIN, "action": "none", "rev": 1, "admin": False}], N.FEED_BY_ID, log=log, now=published + timedelta(days=days))
    assert bool(log.events) is opens


def test_a_held_correction_does_not_survive_in_the_stored_place():
    """Una nota vieja, sin pista del lugar, conservaba el de la corrección aunque ya no se aplicara."""
    place = {"code": "150101", "level": "distrito", "method": "correccion", "confidence": 1.0}
    item = {"id": "a" * 16, "title": "Aviso", "feed": "senamhi-lluvias", "geo": {"country": "PE", "places": [place], "departments": ["15"]}}
    assert not (GO.relocate(item, {}) or {}).get("places")
    kept = {**item, "geo": {**item["geo"], "places": [{**place, "method": "texto"}]}}
    assert GO.relocate(kept, {})["places"][0]["code"] == "150101"


@pytest.mark.parametrize("feed,title,official", [
    ("dhn-tsunamis", "Sismo de magnitud 7.1 Mw frente a Ica: se intensifica vigilancia", True),
    ("indeci-coen", "Reporte de peligro inminente N° 100: probable huaico en el distrito de Culebras - Áncash", True),
    ("indeci-coen", "Reporte complementario N° 100: huaico en el distrito de Culebras - Áncash", False)])
def test_what_announces_a_hazard_is_official_even_without_a_level(feed, title, official):
    from enso import news as N
    from enso.severity import official_warning

    assert official_warning(N.FEED_BY_ID[feed], {"title": title}) is official


def test_the_incident_closes_when_the_warning_leaves_the_map_and_a_plain_confirmation_opens_none():
    from enso import news as N
    from enso.sourcefeed import ALERTS_DAYS

    items, log = _published(), _Log()
    later = NOW + timedelta(days=ALERTS_DAYS + 1)
    q = GO.apply_all(items, [{"id": RED_RAIN, "action": "none", "rev": 1}], N.FEED_BY_ID, log=log, now=later)
    assert q["overrides"]["held"] == 1 and not log.events, "se sigue sin aplicar, pero ya no avisa"
    _apply_to_published([{"id": RED_RAIN, "action": "confirm", "places": ["20", "14", "24"], "rev": 1, "admin": True}], log)
    assert not log.events, "confirmar el mismo lugar no mueve el aviso"


def test_the_console_learns_which_items_are_official_warnings():
    from enso import news as N

    items, _ = _apply_to_published([])
    listed = GO.console_items(items, NOW, N.FEED_BY_ID)
    assert {i["id"] for i in listed if i.get("official")} == set(WARNINGS)
    assert set(GO.official_ids(items, NOW, N.FEED_BY_ID)["ids"]) == set(WARNINGS)


def test_a_flood_of_news_does_not_take_a_warning_off_the_official_list(monkeypatch):
    """La lista de la consola se corta en ``CONSOLE_MAX`` notas: una semana con muchas noticias no llega a los siete días
    del mapa, y la API aceptaba de una cuenta revisora la corrección de un aviso rojo que había quedado fuera."""
    from enso import news as N

    items, _ = _apply_to_published([])
    news = [{"id": f"{i:016x}", "title": "Noticia", "feed": "andina", "published": NOW.isoformat()} for i in range(5)]
    monkeypatch.setattr(GO, "CONSOLE_MAX", 5)
    assert not [i for i in GO.console_items(items + news, NOW, N.FEED_BY_ID) if i.get("official")]
    assert set(GO.official_ids(news + items, NOW, N.FEED_BY_ID)["ids"]) == set(WARNINGS)
    assert GO.official_ids(items, NOW + timedelta(days=GO.CONSOLE_DAYS + 30), N.FEED_BY_ID)["ids"] == [], "lo viejo no se acumula"
