"""El texto de un aviso oficial que no entra completo termina en una oración o en una palabra entera, y lo dice.

Hasta diciembre de 2026 se cortaba en 600 caracteres (el resumen del ENFEN, en 700 o 500) a media palabra: el aviso 41-26 de la
DHN acababa en «c) Litoral Sur (Zona al sur de San Juan de», el boletín 432 del COEN no nombraba ningún departamento y los
boletines de tsunami acababan en «se comunica q». Las muestras son respuestas reales; lo esperado se leyó de ellas a mano o
con expresiones de esta prueba, no con el lector."""
from __future__ import annotations

import gzip
import json
import re
import time
from datetime import datetime, timezone
from pathlib import Path

import pytest

from enso import boletin, documentos as D, feedparse as F, geo_overrides as GO, hazardparse as H, news as N, sourcefeed, tsunami
from enso.feeds import peru

FIX = Path(__file__).parent / "fixtures"
SRC = FIX / "sources"
SIGUE = "… (sigue en la fuente)"
NOW = datetime(2026, 12, 28, 12, tzinfo=timezone.utc)
DHN_TODOS = "../dhn/avisos-especiales-2026-11-21.html.gz"
#: Muestra -> (feed, cuántos textos no entran completos)
OFICIALES = {DHN_TODOS: ("dhn-avisos", 500), "news-dhn-avisos.html": ("dhn-avisos", 29),
             "news-gobpe-indeci.xml": ("gobpe-indeci", 25), "news-gobpe-senamhi.xml": ("gobpe-senamhi", 25),
             "news-gobpe-igp.xml": ("gobpe-igp", 20), "news-gobpe-regionpiura.xml": ("gobpe-regionpiura", 25)}


def _bytes(nombre: str) -> bytes:
    body = (SRC / nombre).read_bytes()
    return gzip.decompress(body) if nombre.endswith(".gz") else body


def _leer(nombre: str, feed: str, body: bytes = b"") -> list[dict]:
    f = N.FEED_BY_ID[feed]
    return F.parse(body or _bytes(nombre), base_url=f.url, default_tz=F.LIMA, now=NOW, adapter=f.adapter,
                   max_bytes=f.max_bytes).items


def _aviso(num: str, kind: str = "oleaje") -> dict:
    return next(i for i in _leer(DHN_TODOS, "dhn-avisos") if f"de {kind} N° {num}:" in i["title"])


def _plano_con_enlaces(nombre: str) -> str:
    return re.sub(r"\s+", " ", F.text_of(_bytes(nombre)))


def _plano(texto: str) -> str:
    return F.clean_text(texto, 10 ** 8)


# ---------------------------------------------------------------------------
# Ningún texto oficial termina a media palabra
# ---------------------------------------------------------------------------
@pytest.mark.parametrize("nombre", OFICIALES)
def test_ningun_aviso_guardado_termina_a_media_palabra(nombre):
    feed, minimo = OFICIALES[nombre]
    pagina = _plano(F.text_of(_bytes(nombre)))
    textos = [i["summary"] for i in _leer(nombre, feed)]
    cortados = [t.removesuffix(SIGUE).rstrip() for t in textos if t.endswith(SIGUE)]
    assert len(cortados) >= minimo and max(map(len, textos)) <= 600 + len(f" {SIGUE}")
    for texto in cortados:
        # Lo que sigue en la página al último trozo publicado no es otra letra de la misma palabra.
        assert any(not c.isalnum() for c in re.findall(re.escape(texto[-60:]) + "(.)", pagina)), texto[-60:]


@pytest.fixture(scope="module")
def enfen() -> dict[str, dict]:
    out = {}
    for p in sorted((SRC / "history").glob("enfen-pdf-*.txt")):
        texto = peru.pdf_text(p.read_bytes())
        c = peru.parse_enfen_communique(texto).data
        out[c["id"]] = {**c, "texto": texto}
    return out


def test_el_resumen_del_enfen_no_se_corta_a_media_palabra_ni_calla_que_sigue(enfen):
    assert len(enfen) >= 12
    for num, c in enfen.items():
        dicho, fin = c["summary"].removesuffix(SIGUE).rstrip(), c["summary"].endswith(SIGUE)
        assert len(c["summary"]) <= 700 and (fin or dicho.endswith(".")), (num, dicho[-60:])
        assert re.search(re.escape(dicho[-40:]) + r"(?!\w)", _plano(c["texto"])), (num, dicho[-60:])
    # El 07-2024 acababa en «indica v»; el 14-2024, en «El pronóstico estacional»; el 13-2025, en la primera oración.
    assert enfen["07-2024"]["summary"].endswith("la probable presencia de La Niña en el Pacífico central. " + SIGUE)
    assert "las condiciones cálidas débiles son las más probables, persistiendo al menos hasta agosto de 2026" in enfen["13-2025"]["summary"]


def test_la_primera_oracion_del_enfen_que_toma_el_boletin_no_lleva_la_marca(enfen):
    for num, c in enfen.items():
        e = boletin.enso_block({"enfen": {"status": "No activo", "summary": c["summary"]}}, None)["enfen"]
        # Entera: el 05-2025 y otros dos salían cortados en 300 caracteres («manteniéndose así hast»).
        assert e["summary"].endswith(".") and c["summary"].startswith(e["summary"]) and "sigue en la fuente" not in e["summary"], num


@pytest.mark.parametrize("nombre, feed, viejo, tope", [
    ("news-indeci-coen.xml", "indeci-coen", "<description><![CDATA[", 623),
    ("news-indeci-coen-20261221.xml", "indeci-coen", "<description><![CDATA[", 623),
    ("news-senamhi-hidrologicos.json", "senamhi-hidrologicos", '"PELIGRO_NI":"', 623),
    ("news-senamhi-hidrologicos.json", "senamhi-hidrologicos", '"RECOMENDAC":"', 623)])
def test_un_texto_largo_se_corta_en_palabra_entera_y_lo_dice_en_cada_lector(nombre, feed, viejo, tope):
    """Las muestras de estos lectores son cortas: con el mismo formato y un texto largo, el corte viejo volvía sin que nada fallara."""
    largo = "La crecida afecta viviendas y chacras del distrito " * 30
    body = re.sub(r'("(?:PELIGRO_NI|RECOMENDAC)")\s*:\s*"', r'\1:"', _bytes(nombre).decode("utf-8"))
    assert viejo in body
    textos = [i["summary"] for i in _leer("", feed, body.replace(viejo, viejo + largo).encode())]
    cortados = [t for t in textos if SIGUE in t]
    assert len(cortados) >= len(textos) * 0.8 and max(map(len, textos)) <= tope
    for t in cortados:
        assert re.search(r"\b(La|crecida|afecta|viviendas|y|chacras|del|distrito)" + re.escape(SIGUE), t), t[-90:]


def test_un_peligro_largo_de_gdacs_se_corta_en_palabra_entera_y_lo_dice():
    largo = "The flood affects houses and farms " * 40
    alerta = {"type": "Feature", "properties": {"eventtype": "FL", "alertlevel": "Orange", "name": "Flood in Peru", "htmldescription": largo,
                                                "url": {"report": "https://www.gdacs.org/report.aspx?eventid=1"}, "fromdate": "2026-12-27T00:00:00"}}
    [t] = [i["summary"] for i in F.parse(json.dumps({"type": "FeatureCollection", "features": [alerta]}).encode(), adapter="geojson", now=NOW).items]
    assert re.search(r"\b(The|flood|affects|houses|and|farms)" + re.escape(SIGUE) + "$", t) and len(t) <= 623


def test_el_resumen_de_un_grupo_de_noticias_tampoco_termina_a_media_palabra():
    """La tarjeta de «Noticias › Perú» muestra la primera oración; si no la hay, cortaba en 280: «se informa sobre la ocurrenc»."""
    cortados = 0
    for nombre, (feed, _) in OFICIALES.items():
        f = N.FEED_BY_ID[feed]
        for e in _leer(nombre, feed)[:60]:
            dicho = N._first_sentence(e["summary"])
            assert dicho.endswith((SIGUE, ".", "!", "?", "…")) or dicho == e["summary"], (f.id, dicho[-60:])
            if dicho.endswith(SIGUE):
                cortados += 1
                assert re.match(r"\W|$", e["summary"][len(dicho.removesuffix(SIGUE).rstrip()):]), (f.id, dicho[-60:])
    assert cortados >= 10


# ---------------------------------------------------------------------------
# DHN: oleaje y tsunami
# ---------------------------------------------------------------------------
def test_el_aviso_41_26_dice_primero_hasta_donde_llega_el_oleaje_en_cada_tramo():
    # La página: norte «… intensificándose a fuerte en la noche …»; centro y sur «… incrementando a moderado …».
    assert _aviso("41-26")["summary"].startswith(
        "Nivel más alto del oleaje: fuerte en el litoral norte; moderado en el litoral centro y sur. a) Litoral Norte (Zona de")


def test_un_tramo_que_empieza_con_a_punto_no_es_la_leyenda_del_final():
    # El 01-26 dice «a. Litoral Norte …»; la leyenda, «a. Oleaje Ligero: …». Antes se quitaban las dos (357 de los 429 avisos).
    s = _aviso("01-26")["summary"]
    assert "a. Litoral Norte (Zona de Tumbes hasta Salaverry): Arribo de oleaje ligero del noroeste" in s
    # Escrito de otra forma tampoco: es el tramo que no se pudo leer.
    lineas = ["a. Zona Norte: oleaje fuerte.", "b.- Litoral Sur: normal.", "a. Oleaje Ligero: hasta 1 m.", "b) Oleaje Moderado: hasta 2 m."]
    assert H._dhn_summary(lineas) == "a. Zona Norte: oleaje fuerte. b.- Litoral Sur: normal."
    assert not [i["title"] for i in _leer(DHN_TODOS, "dhn-avisos") if re.search(r"<|a\. Oleaje Ligero", i["summary"])]


NIVELES = ["ligero", "moderado", "fuerte", "muy fuerte"]


def _niveles_de_la_pagina(aviso: str) -> dict[str, str]:
    """El nivel más alto que nombra el texto entre «a) Litoral Norte», «b) Litoral Centro», «c) Litoral Sur» y «2. Estos»."""
    partes = re.search(r"a[).] Litoral Norte (.+?) b[).] Litoral Centro (.+?) c[).] Litoral Sur (.+?) 2\. ", aviso).groups()
    dichos = {k: [n for n in NIVELES if re.search(rf"\b{n}\b|\b{n[:-1]}a intensidad", v)] for k, v in zip(("norte", "centro", "sur"), partes)}
    return {k: v[-1] for k, v in dichos.items() if v}


def _niveles_dichos(resumen: str) -> dict[str, str]:
    primera = resumen.split(". ", 1)[0].removeprefix("Nivel más alto del oleaje: ")
    pares = (parte.split(" en el litoral ") for parte in primera.split("; "))
    return {t: nivel for nivel, donde in pares for t in re.findall(r"norte|centro|sur", donde)}


def test_cada_aviso_de_oleaje_de_2026_da_el_nivel_de_cada_tramo_en_el_titulo_y_en_la_primera_oracion():
    """33 de los 49 avisos de 2026 ponen el centro en sub-tramos («? Al sur de Salaverry hasta Callao: …»), cada uno en su
    línea: el lector no los leía y el aviso no decía que Áncash, Lima y el Callao tenían oleaje."""
    pagina = _plano(F.text_of(_bytes(DHN_TODOS)))
    textos = re.findall(r"AVISO ESPECIAL DE OLEAJE NRO\.? (\d+) ?- ?26 (.*?)(?=AVISO ESPECIAL)", pagina)
    items = [i for i in _leer(DHN_TODOS, "dhn-avisos") if "oleaje" in i["categories"] and i["categories"][1].endswith("-26")]
    assert len(textos) == len(items) == 49
    for (num, texto), i in zip(textos, items):  # el listado va del más nuevo al más viejo (hay dos avisos 04-26)
        esperado = _niveles_de_la_pagina(texto)
        assert (i["categories"][1], _niveles_dichos(i["summary"])) == (f"aviso especial {num}-26", esperado)
        alto = max(esperado.values(), key=NIVELES.index)
        assert f"oleaje {alto} en el litoral" in i["title"], num
        assert ("Lima" in i["geo"][0]) == ("centro" in esperado), num


@pytest.mark.parametrize("num, fecha, dice", [
    # Leído de la página: «a. Litoral Norte y Centro (…): oleaje moderado … b. Litoral Sur (…): oleaje ligero … incrementando a moderado».
    ("03", "2025-01-11", "moderado en el litoral norte, centro y sur"),
    # Cada tramo ocupa varias líneas; antes decía «ligero en el litoral norte y sur», y la DHN anunciaba fuerte.
    ("23", "2023-05-13", "fuerte en el litoral centro y sur; moderado en el litoral norte"),
    ("29", "2021-06-14", "fuerte en el litoral centro; moderado en el litoral norte y sur"),
    # Los tres tramos en un rótulo, o en una línea.
    ("59", "2020-08-21", "ligero en el litoral norte, centro y sur"), ("20", "2021-05-06", "ligero en el litoral norte, centro y sur"),
    # «de moderada intensidad», «de ligera intensidad»: el 24-25 y el 39-25 decían «ligero»; el 45-25 callaba el sur y el 40-25, el norte.
    ("24-25", "2025-05-28", "moderado en el litoral norte, centro y sur"), ("39-25", "2025-08-25", "moderado en el litoral norte, centro y sur"),
    ("45-25", "2025-09-29", "ligero en el litoral norte, centro y sur"), ("40-25", "2025-08-29", "moderado en el litoral centro y sur; ligero en el litoral norte"),
    # «b. Litoral Sur: condiciones normales.»: no se le da un nivel.
    ("83", "2020-12-07", "ligero en el litoral norte y centro")])
def test_un_aviso_antiguo_no_calla_un_tramo_ni_le_da_un_nivel_menor(num, fecha, dice):
    [i] = [i for i in _leer(DHN_TODOS, "dhn-avisos") if f"de oleaje N° {num}:" in i["title"] and i["published"].startswith(fecha)]
    assert i["summary"].startswith(f"Nivel más alto del oleaje: {dice}. "), i["summary"][:160]


def test_si_no_se_reconoce_el_rotulo_de_un_tramo_no_se_dice_ningun_nivel():
    """El nivel del tramo sin rótulo quedaría a nombre del anterior: «fuerte en el litoral norte», que no lo tiene."""
    norte, centro, sur = ("a) Litoral Norte (Zona de Tumbes): oleaje ligero.", "b) Litoral Centro (Zona de Lima): oleaje fuerte.",
                          "c) Litoral Sur (Zona de Ilo): condiciones normales.")
    fin, leido = "2. Se recomienda cuidado.", {"norte": 0, "centro": 2}
    assert H._dhn_levels([norte, centro, sur, fin]) == H._dhn_levels([sur, centro, norte, fin]) == leido
    for otro in ("b) Litoral Centro (Zona de Lima) - oleaje fuerte.", "Litoral Centro (Zona de Lima) oleaje fuerte.", "Litoral Centro - oleaje fuerte.",
                 "Zona Centro: oleaje fuerte.", "b) Costa de Lima: oleaje fuerte.", "- Centro (Zona de Lima): oleaje fuerte.",
                 "LITORAL CENTRO (ZONA DE LIMA) OLEAJE FUERTE.", "b) Litoral Centro (Zona de Lima): persiste el oleaje anómalo."):
        assert H._dhn_levels([norte, otro, sur, fin]) is H._dhn_levels([otro, norte, sur, fin]) is None, otro
    # Dos tramos en un rótulo que se reconoce a medias.
    for otro in ("a) Litoral Norte (Zona de Tumbes) y Centro (Zona de Lima): oleaje fuerte.", "a) Litoral Norte/Centro (Zona de Tumbes): oleaje fuerte."):
        assert H._dhn_levels([otro, sur, fin]) is None, otro
    # Un tramo después de lo que parece el final, dos veces, o un aviso del que no se ve el final.
    for lineas in ([norte, centro, fin, sur], [norte, centro, sur, fin, "Zona Sur, desde el martes 8: oleaje muy fuerte."],
                   [norte, centro, sur, norte, fin], [norte, centro, sur]):
        assert H._dhn_levels(lineas) is None, lineas
    # Un punto de la lista que no es un tramo ni da un nivel (N° 03 de 2025) no estorba.
    assert H._dhn_levels([norte, centro, sur, "d. El horizonte predictivo de este aviso llega hasta el jueves 16.", fin]) == leido


def test_el_aviso_que_cierra_un_oleaje_dice_que_todo_esta_normal():
    """La leyenda de abajo nombra los cuatro niveles; no son del aviso. Uno «restablece»: también es un cierre."""
    cierres = [i for i in _leer(DHN_TODOS, "dhn-avisos") if "condiciones normales en todo el litoral" in i["title"]]
    assert [i["published"][:10] for i in cierres] == ["2024-06-10", "2024-05-31", "2024-05-24", "2024-05-13", "2024-05-04", "2024-04-24",
                                                      "2024-03-26", "2024-02-28", "2022-07-20"]
    # «Persiste el oleaje moderado … Se estima el restablecimiento de las condiciones normales»: no es un cierre.
    assert H._dhn_levels(["Persiste el oleaje moderado en el litoral sur.", "Se estiman condiciones normales en todo el litoral desde el lunes."]) is None
    # Ni lo es uno que anuncia un oleaje sin decir su nivel. La primera es la oración con que empezaron los N° 74, 76 y 80 de 2024.
    for dice in ("actualmente en todo el litoral se presentan condiciones normales; sin embargo, se espera la ocurrencia de oleajes anómalos del suroeste.",
                 "actualmente se presenta condiciones normales en todo el litoral. Se prevé el arribo de oleaje del suroeste.",
                 "actualmente se presenta condiciones normales en todo el litoral; sin embargo, se prevé que aumente la altura de las olas.",
                 "Persiste el oleaje anómalo. Se estima el restablecimiento de las condiciones normales en todo el litoral desde el lunes."):
        assert H._dhn_levels([dice, "Nota: Clasificación del estado de mar en la zona costera"]) is None, dice


@pytest.mark.parametrize("titulo, anuncia", [("condiciones normales en todo el litoral", False), ("oleaje fuerte en el litoral sur", True)])
def test_el_boletin_no_anuncia_un_oleaje_con_el_aviso_que_lo_cierra(titulo, anuncia):
    """«Nuevo aviso de la DHN: oleaje anómalo.» salía con el aviso que dice que todo volvió a lo normal, y contaba como vigente."""
    e = next(i for i in _leer(DHN_TODOS, "dhn-avisos") if titulo in i["title"])
    ahora = datetime(2026, 11, 21, 18, tzinfo=timezone.utc)
    f, e = N.FEED_BY_ID["dhn-avisos"], dict(e, title=e["title"].split(" (")[0], published="2026-11-21T12:00:00-05:00")
    filas = sourcefeed.alerts([N._entry_item(f, e, N._status(f, ahora), ahora.isoformat(), ahora.isoformat(), "")], ahora)
    assert [(a["source"], a["hazards"]) for a in filas] == [("news-dhn-avisos", ["oleaje"])]
    vacio = boletin.build({"groups": [{"id": "alertas", "items": []}]}, {}, None, ahora)
    doc = boletin.build({"groups": [{"id": "alertas", "items": filas}]}, {}, None, ahora, vacio)
    assert (len(doc["events"]), doc["counts"]["avisos"]) == (anuncia, anuncia)
    assert any("Nuevo aviso de la DHN: oleaje anómalo" in c["text"] for c in doc["changes"]) is anuncia


_SALTO = re.compile(r"<br\s*/?>")
#: Cambio de formato -> (cómo queda un aviso de la página, si el lector lo sigue entendiendo).
FORMATOS = {
    "en párrafos": (lambda c: _SALTO.sub("</p><p>", c), True),
    "en una lista": (lambda c: _SALTO.sub("</li><li>", c), True),
    "en mayúsculas": (lambda c: c.upper().replace('CLASS="ACCORDION-CONTENT">', 'class="accordion-content">'), True),
    "«muy fuerte» en dos líneas": (lambda c: c.replace("muy fuerte", "muy<br />\nfuerte"), True),
    "«oleaje normal» por «condiciones normales»": (lambda c: re.sub("condiciones normales", "oleaje normal", c, flags=re.I), True),
    "«de ligera intensidad»": (lambda c: re.sub(r"oleaje (liger|moderad)o", r"oleaje de \1a intensidad", c), True),
    "en plural": (lambda c: re.sub(r"oleaje (ligero|moderado|fuerte)", r"oleajes \1s", c), True),
    # «hasta el sábado / 2. Luego…» no es el punto 2 del aviso.
    "una fecha partida": (lambda c: re.sub(r"(lunes|martes|miércoles|jueves|viernes|sábado|domingo) \d+", r"\1<br />\n2.", c), True),
    "una fecha que termina en 2": (lambda c: re.sub(r"(lunes|martes|miércoles|jueves|viernes|sábado|domingo) \d+", r"\1 2.", c), True),
    "todo seguido": (lambda c: _SALTO.sub(" ", c), False),
    "sin los dos puntos": (lambda c: c.replace("):", ") -"), False),
    "sin los dos puntos del primero": (lambda c: c.replace("):", ") -", 1), False),
    "sin los dos puntos del último": (lambda c: ") -".join(c.rsplit("):", 1)), False),
    "«Zona Sur» por «Litoral Sur»": (lambda c: c.replace("Litoral Sur", "Zona Sur"), False),
    "«Zona al Sur de»": (lambda c: c.replace("Zona al sur de", "Zona al Sur de"), True),
    "«a.- Litoral Norte»": (lambda c: re.sub(r"\b([abc])[.)]\s*Litoral", r"\1.- Litoral", c), True),
    "«En el Litoral»": (lambda c: c.replace("Litoral Sur", "En el Litoral Sur"), True),
    "«- Costa Sur»": (lambda c: re.sub(r"(?:c[).]\s*)?Litoral Sur", "- Costa Sur", c), False),
    "«- Sur»": (lambda c: re.sub(r"(?:c[).]\s*)?Litoral Sur", "- Sur", c), False),
    "un tramo sin nivel": (lambda c: re.sub(r"(Litoral Sur[^:]*:).*?(?=<br />\s*2\.)", r"\1 persiste el oleaje anómalo del suroeste.", c, flags=re.S), False),
    # Así termina casi siempre el tramo: la palabra «normales» no dice que hoy lo esté.
    "un tramo sin nivel que volverá a lo normal": (
        lambda c: re.sub(r"(Litoral Sur[^:]*:).*?(?=<br />\s*2\.)",
                         r"\1 persiste el oleaje anómalo del suroeste, restableciéndose las condiciones normales desde la noche del jueves.", c, flags=re.S), False),
    "un tramo sin nivel, en plural, que bajará a ligero": (
        lambda c: re.sub(r"(Litoral Sur[^:]*:).*?(?=<br />\s*2\.)",
                         r"\1 persistencia de oleajes anómalos del suroeste, disminuyendo a ligero en la noche del jueves.", c, flags=re.S), False),
    "«oleaje anómalo de ligera intensidad»": (lambda c: re.sub(r"oleaje (liger|moderad)o", r"oleaje anómalo de \1a intensidad", c), True),
    "«oleaje anómalo» en vez del nivel": (lambda c: re.sub(r"oleaje (muy fuerte|ligero|moderado|fuerte)", "oleaje anómalo", c), False),
}
COSTA = {"Tumbes", "Piura", "Lambayeque", "La Libertad", "Áncash", "Lima", "Callao", "Ica", "Arequipa", "Moquegua", "Tacna"}


SEPARA = 'class="position-relative"'


def _oleajes(pagina: str) -> dict[str, dict]:
    """Los avisos de oleaje «NN-AA» de una página, por su enlace."""
    return {i["link"]: i for i in _leer("", "dhn-avisos", pagina.encode()) if re.search(r"oleaje N° \d+-\d+", i["title"])}


def _con_otro_formato(cambia) -> str:
    """La página con ``cambia`` aplicado al texto de cada aviso (no a su título)."""
    cabeza, *bloques = _bytes(DHN_TODOS).decode("utf-8").split(SEPARA)
    partes = [b.partition('class="accordion-content">') for b in bloques]
    return SEPARA.join([cabeza, *(antes + marca + cambia(texto) for antes, marca, texto in partes)])


def _niveles_o_nada(i: dict):
    return _niveles_dichos(i["summary"]) if i["summary"].startswith("Nivel más alto") else None


def _sin_nivel(son: dict[str, dict]) -> list[dict]:
    return [i for i in son.values() if _niveles_o_nada(i) is None]


def _niveles_distintos(niveles: dict, son: dict[str, dict]) -> list:
    return [(k, niveles[k], _niveles_o_nada(i)) for k, i in son.items() if _niveles_o_nada(i) not in (None, niveles[k])]


def _nombra_el_norte(i: dict) -> bool:
    return bool(re.search(r"Norte\b.{0,60}\(", i["summary"]))


def _toda_la_costa(i: dict) -> bool:
    return {d.removeprefix("departamento de ") for d in i["geo"][0].split(", ")} == COSTA and not re.search("ligero|moderado|fuerte", i["title"])


@pytest.mark.parametrize("cambio", FORMATOS)
def test_si_la_dhn_cambia_el_formato_el_nivel_sale_igual_o_no_sale(cambio):
    """Los 84 avisos «NN-AA» con cada cambio: nunca un tramo con un nivel menor ni uno que falta como si no tuviera oleaje. Y uno sin
    nivel sale para toda la costa, con lo que dice de los tres tramos: con un nivel que no se leía quedaba solo en Tumbes."""
    cambia, se_entiende = FORMATOS[cambio]
    eran, son = _oleajes(_con_otro_formato(lambda c: c)), _oleajes(_con_otro_formato(cambia))
    niveles = {k: _niveles_o_nada(i) for k, i in eran.items()}
    assert len(niveles) == len(son) == 84 and all(niveles.values())
    assert _niveles_distintos(niveles, son) == []
    sin_nivel = _sin_nivel(son)
    assert bool(sin_nivel) is not se_entiende
    assert all(map(_toda_la_costa, sin_nivel))
    if cambio != "todo seguido":  # sin líneas, un preámbulo largo no se distingue del pronóstico y puede ocupar todo el resumen
        assert all(map(_nombra_el_norte, sin_nivel))


@pytest.mark.parametrize("fin", ["hasta la noche del viernes.", "durante todo el día.", "hasta el sábado 2."])
def test_un_ultimo_tramo_normal_que_termina_en_un_dia_no_se_lleva_el_punto_2(fin):
    """El punto 2 dice «Estos oleajes…»: leído como parte del tramo sur, el aviso perdía todos los niveles."""
    assert H._dhn_levels(["a) Litoral Norte (Zona de Tumbes): oleaje ligero.", "b) Litoral Centro (Zona de Lima): oleaje moderado.",
                          f"c) Litoral Sur (Zona de Tacna): condiciones normales {fin}",
                          "2. Estos oleajes estarán presentes en las playas abiertas."]) == {"norte": 0, "centro": 1}


def test_una_lista_de_tramos_muy_larga_no_detiene_la_lectura():
    """El rótulo admitía cualquier cantidad de tramos y buscarlo costaba el cuadrado del texto: 60 kB, 11 segundos."""
    antes = time.process_time()
    H._dhn_levels(["Litoral Norte, " * 4000, "2. Se recomienda cuidado."])
    # Un aviso de viento con muchos paréntesis, muchos lugares o muchos vientos.
    for largo in ("(hasta " * 9000, "brisa fuerte (hasta 24 nudos) en el litoral norte" + " y en el litoral norte" * 3000 + " y",
                  "brisa fuerte (hasta 24 nudos) en mar abierto, " * 1500):
        H._dhn_viento(largo)
    assert time.process_time() - antes < 2


CENTRO_Y_SUR = "La Libertad, Áncash, Lima, Callao, Ica, Arequipa, Moquegua, Tacna"
DE_ZORRITOS_A_ILO = "Tumbes, Piura, Lambayeque, La Libertad, Áncash, Lima, Callao, Ica, Arequipa, Moquegua"
#: Leído a mano en la página: (N°, fecha) -> el titular (el viento más fuerte de la costa y el de mar abierto), la primera frase si hay
#: otros, y los departamentos.
VIENTOS = [
    # Decía 24 nudos, y quedaba solo en Moquegua.
    ("22-26", "2026-10-20", "brisa fuerte (hasta 24 nudos) entre Cerro Azul y Ático; brisa fuerte (hasta 27 nudos) en mar abierto",
     "brisa fuerte (hasta 24 nudos) entre Cerro Azul y Ático; brisa fresca (hasta 19 nudos) entre Zorritos y Cerro Azul y entre Atico e Ilo; "
     "brisa fuerte (hasta 27 nudos) en mar abierto. ", DE_ZORRITOS_A_ILO),
    ("15-26", "2026-08-16", "brisa fuerte (hasta 24 nudos) en el litoral centro y sur, principalmente entre Cerro Azul y San Juan de Marcona en el "
     "litoral centro y a lo largo del litoral sur; viento fuerte (hasta 28 nudos) en mar abierto", "", CENTRO_Y_SUR),
    # Decía 21, los del primer viento que nombra, y de ese no dice dónde: sale el más fuerte, sin lugar.
    ("19-25", "2025-08-18", "viento fuerte (hasta 28 nudos)", "", "Tumbes, Piura, Lambayeque, " + CENTRO_Y_SUR),
    ("51", "2024-07-26", "brisa fresca a fuerte (hasta 22 nudos) en el litoral centro y sur, principalmente entre Cerro Azul y Atico; "
     "brisa fresca a fuerte (hasta 22 nudos) en mar abierto", "", CENTRO_Y_SUR),
    ("31", "2024-05-24", "brisa fresca a brisa fuerte (hasta 20 nudos) en el litoral centro y sur, principalmente entre Cerro Azul y Atico; "
     "brisa fuerte (hasta 22 nudos) en mar abierto", "", CENTRO_Y_SUR),
    # Hasta 2023 no salía ninguna velocidad.
    ("80", "2022-09-23", "brisa fresca a fuerte (20 a 23 nudos) en el litoral centro y sur, principalmente entre Cerro Azul y Ático; "
     "brisa fuerte a viento fuerte (21 a 24 nudos) en mar abierto", "", CENTRO_Y_SUR),
    ("18", "2022-03-15", "brisa fresca a fuerte (20 a 24 nudos) en el litoral centro y sur, principalmente entre Cerro Azul e Ilo y en mar abierto", "", CENTRO_Y_SUR),
    ("39", "2020-06-02", "brisa fresca a fuerte (20 a 25 nudos) en el litoral centro y sur, principalmente entre Cerro Azul y Ático y en mar abierto", "", CENTRO_Y_SUR),
    # «(20 a 24 nudos) … con fluctuaciones de hasta 27 nudos»: decir 24 sería decir menos que la DHN.
    ("49", "2021-08-22", "", "", "Tumbes, Piura, Lambayeque, " + CENTRO_Y_SUR)]


def _departamentos(i: dict) -> str:
    return i["geo"][0].replace("departamento de ", "")


@pytest.mark.parametrize("num, fecha, dice, todos, donde", VIENTOS)
def test_un_aviso_de_viento_dice_el_mas_fuerte_y_toda_la_costa_que_toca(num, fecha, dice, todos, donde):
    [i] = [i for i in _leer(DHN_TODOS, "dhn-avisos") if i["categories"] == ["viento", f"aviso especial {num}"] and i["published"].startswith(fecha)]
    assert i["title"].split(" (válido")[0] == f"DHN · aviso especial de viento N° {num}" + (f": {dice}" if dice else "")
    assert i["summary"].startswith(f"Viento más fuerte: {todos}" if todos else ("A partir de", "Actualmente persiste", "Persistirá brisa fresca (hasta 21 nudos); "))
    assert _departamentos(i) == donde


def _nudos(texto: str) -> list[int]:
    return [int(n) for n in re.findall(r"(\d+) nudos", texto)]


def test_ningun_aviso_de_viento_guardado_dice_menos_nudos_que_la_dhn():
    """De los 147 guardados, 71 daban en el titular menos viento que el aviso, y 61 no daban ninguno."""
    pagina = {m.group(1): max(_nudos(m.group(2).split("Se recomienda")[0]), default=0)
              for m in re.finditer(r'pdf-aviso-especial/(\d+)"(.*?)(?=pdf-aviso-especial/|\Z)', _plano_con_enlaces(DHN_TODOS), re.S)}
    vientos = [i for i in _leer(DHN_TODOS, "dhn-avisos") if i["categories"][0] == "viento"]
    assert len(vientos) >= 140 and min(pagina[i["link"].rsplit("#", 1)[1]] for i in vientos) >= 19
    otros = [i["title"] for i in vientos if max(_nudos(i["title"]), default=0) != pagina[i["link"].rsplit("#", 1)[1]]]
    assert otros == ["DHN · aviso especial de viento N° 49"]  # el de 2021, que no dice ninguno


def test_los_avisos_de_viento_guardados_se_leen_enteros_salvo_dos():
    titulos = [i["title"] for i in _leer(DHN_TODOS, "dhn-avisos") if i["categories"][0] == "viento"]
    assert [t.split(":")[0][-5:] for t in titulos if not re.search(r"nudos\) (?:en|entre|a lo largo) ", t)] == ["19-25", "N° 49"]
    assert max(titulos, key=len).endswith(" del 2026)")  # el más largo no pierde el final de sus fechas


VIENTO = ("La Marina de Guerra del Perú informa que se presentará brisa fuerte (hasta 24 nudos) con dirección predominante del sur entre las "
          "localidades de Cerro Azul a Ático; mientras que, en mar abierto se presentará brisa fuerte (hasta 27 nudos). Asimismo, se presentará "
          "brisa fresca (hasta 19 nudos) entre las localidades de Zorritos a Cerro Azul, y Atico a Ilo. Se recomienda no salir a pescar.")


def test_el_titular_de_un_viento_empieza_por_la_costa():
    """El cuadro del mapa y las listas cortan el titular: con el mar abierto primero, 70 de los 71 de la página del 28 de
    diciembre no decían ahí el de la costa."""
    vientos = [i for i in _leer(DHN_TODOS, "dhn-avisos") if i["categories"][0] == "viento" and i["title"].count(" nudos)") > 1]
    assert len(vientos) >= 90 and [i["title"] for i in vientos if "en mar abierto; " in i["title"]] == []


#: Otras formas de escribir una velocidad, una racha sin su unidad y un viento sin su velocidad.
SIN_LEER = [("(hasta 27 nudos)", "de veintisiete nudos"), ("(hasta 24 nudos)", "(hasta 45 km/h)"), ("nudos", "kt"), ("brisa", "aire"),
            ("(hasta 19 nudos)", "(hasta 19 nudos, con ráfagas de 30 nudos)"), ("(hasta 19 nudos)", "(hasta 19 nudos) con ráfagas de hasta 30,"),
            ("(hasta 19 nudos)", "(hasta 19 nudos) (máximo 30)"),
            *(("(hasta 19 nudos)", f"(hasta 19 nudos) con {x},") for x in ("fluctuaciones de hasta 30", "picos de treinta nudos")),
            *(("Asimismo,", f"Asimismo, {x} entre las localidades de Paita a Talara;") for x in ("vientos", "brisa fresca")),
            *(("Atico a Ilo.", f"Atico a Ilo, {x}.") for x in ("incrementándose el viernes 25", "la cual se incrementará a fuerte el viernes 25", "y de 30 el viernes 25",
                                                               "con máximos de 80 k/h", "llegando a fuerza 7 en la escala Beaufort", "y cuarenta nudos la noche")),
            *(("no salir a pescar", x) for x in ("precaución ante ráfagas de hasta 40", "no salir con 40 nudos en mar abierto")),
            ("Atico a Ilo.", "Atico a Ilo. En Callao, 35 nudos en la noche."), ("Atico a Ilo.", "Atico a Ilo y el viernes 35."),
            *(("Atico a Ilo.", f"Atico a Ilo. {x}.") for x in ("Dicho oleaje tendrá ráfagas de 35", "Con el oleaje, llegarán a 35 el viernes 25")),
            ("Asimismo,", "Se recomienda precaución. Asimismo,"), ("brisa fuerte (hasta 27 nudos)", "brisa fuerte en Tacna (hasta 27 nudos)"),
            ("(hasta 27 nudos)", "de hasta 27 nudos"),
            ("(hasta 27 nudos)", "(hasta 27,5 nudos)"),
            ("(hasta 27 nudos)", "(hasta 27)"), ("(hasta 27 nudos)", "(hasta veintisiete nudos)"),
            *((de, a.format(x)) for x in ("50km/h", "50 kph", "50 kms/h", "50 km / h", "50 kilómetros por hora", "27 kts", "27kt", "27 nds", "14 m/s")
              for de, a in (("(hasta 27 nudos)", "(hasta {})"), ("(hasta 19 nudos)", "(hasta 19 nudos) con picos de {},")))]


@pytest.mark.parametrize("de, a", SIN_LEER)
def test_si_falta_leer_un_viento_no_se_dice_ninguno_y_sale_para_toda_la_costa(de, a):
    assert H._dhn_viento(VIENTO).missing == ""
    d = H._dhn_viento(VIENTO.replace(de, a))
    assert (d.what, d.lead, d.missing) == ("", "", "sin decir cuánto viento") and len(d.geo) == 11


@pytest.mark.parametrize("de, a", [("se presentará brisa fuerte (hasta 24", "del 23 al 25 de diciembre del 2026 se presentará brisa fuerte (hasta 24"),
                                   (" Se recomienda no salir a pescar.", " Esta Dirección continuará informando. Callao, 22 de diciembre de 2026"),
                                   ("La Marina", "AVISO ESPECIAL N° 18. La Marina"), ("se presentará brisa fuerte (hasta 24", "desde la noche del "
                                    "martes15 se presentará brisa fuerte (hasta 24"),
                                   ("La Marina", "Actualmente en todo el litoral persiste el oleaje ligero. La Marina")])
def test_una_fecha_el_rotulo_la_despedida_y_el_oleaje_no_son_un_viento_sin_leer(de, a):
    assert VIENTO.count(de) == 1 and H._dhn_viento(VIENTO.replace(de, a)) == H._dhn_viento(VIENTO)


def test_un_aviso_de_viento_sin_ninguna_velocidad_tambien_se_avisa():
    d = H._dhn_viento("Se presentarán vientos fuertes entre las localidades de Paita a Ilo.")
    assert (d.what, d.missing) == ("", "sin decir cuánto viento") and len(d.geo) == 11


ZORRITOS = "entre las localidades de Zorritos a Cerro Azul, y Atico a Ilo"
ATICO = "entre las localidades de Cerro Azul a Ático"
SUR = " con dirección predominante del sur"


@pytest.mark.parametrize("de, a", [
    ("Atico a Ilo", "Atico a Punta Coles"), (ZORRITOS, "en el litoral sur y frente a Paita"), (ZORRITOS, "desde Zorritos hasta Paita"),
    (ZORRITOS, "en el litoral sur y entre las localidades de Punta Capones a Paita"), (ZORRITOS, "entre las localidades de Paita, Talara y Zorritos"),
    (ZORRITOS, "al norte de Paita"), (ZORRITOS, "entre las localidades de Zorritos a Cerro Azul, y Punta Lomas a Punta Coles"),
    *((ZORRITOS, f"{ZORRITOS}, {x}") for x in ("así como en los departamentos de Tumbes y Piura", "extendiéndose a Tacna", "incluyendo Lobitos", "excepto Tacna")),
    ("Asimismo,", "Asimismo, en la región Tacna,"), (ZORRITOS, ""), (f"{ATICO};", f"{ATICO}; también en Chorrillos;"), (f"{ATICO};", f"{ATICO}, y en las zonas expuestas;"),
    (f"{ATICO};", f"{ATICO}, y mar adentro;"), ("informa que", "informa que en el litoral norte continúa la alerta;"),
    ("en mar abierto", "en alta mar"), ("en mar abierto se", "en mar abierto y en el litoral norte se"),
    ("(hasta 27 nudos)", "(hasta 27 nudos) entre las localidades de Zorritos a Paita"),
    ("se presentará brisa fuerte (hasta 24 nudos)", "entre las localidades de Zorritos a Paita se presentará brisa fuerte (hasta 24 nudos)")])
def test_si_un_lugar_no_se_entiende_entero_sale_el_viento_mas_fuerte_para_toda_la_costa(de, a):
    """Un lugar leído a medias se daba por leído: «frente a Paita» se perdía y nadie se enteraba."""
    assert VIENTO.count(de) == 1
    d = H._dhn_viento(VIENTO.replace(de, a))
    assert (d.what, d.lead, d.missing) == ("brisa fuerte (hasta 27 nudos)", "", "sin reconocer todos sus lugares") and len(d.geo) == 11


@pytest.mark.parametrize("de, a, dice, departamentos", [
    (ZORRITOS, "entre las localidades de Zorritos a Paita y Atico a Ilo", "entre Zorritos y Paita y entre Atico e Ilo", "Tumbes, Piura, Lima, Ica, Arequipa, Moquegua"),
    (ZORRITOS, "entre las localidades de Zorritos a Paita y entre las localidades de Ático a Ilo", "entre Zorritos y Paita y entre Ático e Ilo",
     "Tumbes, Piura, Lima, Ica, Arequipa, Moquegua"),
    (ZORRITOS, "en el litoral norte, centro, y sur", "en el litoral norte, centro, y sur", "Tumbes, Piura, Lambayeque, " + CENTRO_Y_SUR),
    (ZORRITOS, "en todo el litoral, principalmente en el litoral centro y sur", "en todo el litoral, principalmente en el litoral centro y sur",
     "Tumbes, Piura, Lambayeque, " + CENTRO_Y_SUR),
    (ZORRITOS, f"en todo el litoral, principalmente {ATICO}", "en todo el litoral, principalmente entre Cerro Azul y Ático",
     "Tumbes, Piura, Lambayeque, " + CENTRO_Y_SUR),
    (ZORRITOS, "en mar abierto y en el litoral sur", "en mar abierto y en el litoral sur", "Lima, Ica, Arequipa, Moquegua, Tacna")])
def test_un_viento_en_varios_lugares_los_dice_todos(de, a, dice, departamentos):
    d = H._dhn_viento(VIENTO.replace(de, a))
    assert f"brisa fresca (hasta 19 nudos) {dice}; brisa fuerte (hasta 27 nudos) en mar abierto. " in d.lead
    assert ", ".join(d.geo).replace("departamento de ", "") == departamentos and not d.missing


def test_el_mar_abierto_de_un_viento_no_se_queda_con_la_costa_del_siguiente():
    """«… y en mar abierto, y viento fuerte (…) entre Zorritos a Paita» daba el viento fuerte solo en mar abierto."""
    d = H._dhn_viento(f"Se presentará brisa fuerte (hasta 24 nudos){SUR} {ATICO} y en mar abierto, y viento fuerte (hasta 30 nudos) entre las "
                      "localidades de Zorritos a Paita.")
    assert d.what == ("viento fuerte (hasta 30 nudos) entre Zorritos y Paita; brisa fuerte (hasta 24 nudos) entre Cerro Azul y Ático y en mar "
                      "abierto") and not d.missing  # el más fuerte de mar abierto también es de una costa
    assert ", ".join(d.geo).replace("departamento de ", "") == "Tumbes, Piura, Lima, Ica, Arequipa"


@pytest.mark.parametrize("donde, departamentos", [
    ("entre las localidades de Ático a Cerro Azul", "Lima, Ica, Arequipa"),              # de sur a norte es el mismo tramo
    ("entre las localidades de Chancay y Pisco", "Lima, Callao, Ica"),                   # el Callao queda en medio de la costa de Lima
    ("en el litoral norte", "Tumbes, Piura, Lambayeque, La Libertad"), ("en todo el litoral norte", "Tumbes, Piura, Lambayeque, La Libertad"), ("en mar abierto", ""),
    ("en el litoral sur, principalmente entre las localidades de Cerro Azul y Ático", "Lima, Ica, Arequipa, Moquegua, Tacna")])
def test_un_viento_toca_los_departamentos_que_quedan_en_medio(donde, departamentos):
    d = H._dhn_viento(f"Se presentará brisa fuerte (hasta 24 nudos) {donde}.")
    assert ", ".join(d.geo).replace("departamento de ", "") == departamentos and not d.missing


def test_el_viento_de_mar_abierto_se_reconoce_antes_o_despues_de_su_velocidad():
    for dice in ("; mientras que, en mar abierto se presentará brisa fuerte (hasta 27 nudos)", " y en mar abierto brisa fuerte (hasta 27 nudos)",
                 " y en mar abierto presentará brisa fuerte (hasta 27 nudos)",
                 " y brisa fuerte (hasta 27 nudos) en mar abierto"):
        d = H._dhn_viento(VIENTO.replace("; mientras que, en mar abierto se presentará brisa fuerte (hasta 27 nudos)", dice))
        assert d.what == "brisa fuerte (hasta 24 nudos) entre Cerro Azul y Ático; brisa fuerte (hasta 27 nudos) en mar abierto", dice
        assert "; brisa fresca (hasta 19 nudos) entre Zorritos y Cerro Azul y entre Atico e Ilo; " in d.lead, dice


def test_el_boletin_de_tsunami_llega_hasta_decir_si_hay_tsunami():
    """Los 213 se cortaban antes: «… se comunica que este evento INFORMACIÓN - NO GENERA TSUNAMI EN LITORAL PERUANO»."""
    items = _leer("news-dhn-tsunamis.html", "dhn-tsunamis")
    con_estado = [i for i in items if ": " in i["title"]]
    assert len(con_estado) >= 205
    for i in con_estado:
        estado = i["title"].rsplit(": ", 1)[1]
        # Si la frase de la DHN no es la que decide, el titular dice lo que se leyó (``tsunami.DHN_LIBRE``): no está en el texto.
        assert estado in tsunami.DHN_LIBRE.values() or estado.lower() in i["summary"].lower(), i["title"]
        # Ni la página que viene después ni el cierre de cada boletín, que ``severity`` leería como «aún evalúa».
        assert not re.search(r"<|PDF|en constante vigilancia dicho evento", i["summary"]), i["title"]


def test_un_boletin_de_tsunami_por_un_sismo_de_otro_pais_sigue_siendo_del_peru():
    """El de Panamá del 9 de octubre de 2026 solo nombra al Perú en la fórmula con que empieza."""
    panama = next(i for i in _leer("news-dhn-tsunamis.html", "dhn-tsunamis") if "PANAMA, en tierra" in i["title"])
    f = N.FEED_BY_ID["dhn-tsunamis"]
    assert "SE INTENSIFICA VIGILANCIA" in panama["summary"]
    assert N._entry_item(f, panama, N._status(f, NOW), NOW.isoformat(), NOW.isoformat(), "") is not None


# ---------------------------------------------------------------------------
# COEN y Telegram: lo que otro lector vuelve a leer, y lo que va al final
# ---------------------------------------------------------------------------
DIFUNDE = "Difundido por el COEN del INDECI en su boletín informativo de aviso meteorológico."


def _coen(doc: dict, **k) -> dict:
    it = {"link": "L", "title": "Aviso meteorológico N° 432 del SENAMHI", "summary": DIFUNDE, "hazards": ["emergencia"], **k}
    D.apply([it], {"L": {"status": "ok", "pdf": "https://portal.indeci.gob.pe/x.pdf", **doc}})
    return it


def test_el_boletin_432_nombra_sus_departamentos_y_lo_mas_fuerte():
    s = _coen(D.read((FIX / "documentos/aviso-432.txt").read_text(encoding="utf-8")))["summary"]
    assert ("Amazonas, Áncash, Apurímac, Arequipa, Ayacucho, Cajamarca, Cusco, Huancavelica, Huánuco, Ica, Junín, La Libertad "
            "y 8 más.") in s
    assert ("en la costa norte se prevén lluvias de fuerte a extrema intensidad, principalmente en Tumbes y de moderada a "
            f"fuerte intensidad en la costa interior de Piura. {DIFUNDE}") in s


@pytest.mark.parametrize("num", [432, 435, 439, 440])
def test_los_boletines_guardados_del_coen_salen_completos(num):
    doc = D.read((FIX / f"documentos/aviso-{num}.txt").read_text(encoding="utf-8"))
    s = _coen(doc)["summary"]
    assert SIGUE not in s and s.endswith(f"{doc['body']} {DIFUNDE}") and doc["body"].endswith(".")


def test_un_parrafo_largo_del_coen_no_empuja_los_lugares_ni_quien_lo_difunde():
    largo = "Se prevén lluvias de moderada intensidad en la sierra. " * 60
    s = _coen({"num": 432, "what": "LLUVIAS", "codes": ["02", "15"], "body": largo.strip()})["summary"]
    assert "Áncash, Lima." in s and s.endswith(f"en la sierra. {SIGUE} {DIFUNDE}") and len(s) <= D.SUMMARY_MAX
    # Un reporte de emergencia: el hecho del RSS se recorta y los lugares del PDF quedan.
    r = _coen({"codes": ["020101"], "basis": "ubicación del reporte del COEN"}, title="Huaico en Huaraz", summary=largo)["summary"]
    assert r.endswith(f"en la sierra. {SIGUE} Según el PDF del COEN (ubicación del reporte del COEN): Huaraz.")


def test_la_vigencia_del_coen_se_lee_del_texto_completo_y_la_marca_no_llega_al_titulo():
    antes = "AVISO N°435: PRECIPITACIONES EN LA COSTA NORTE Y SIERRA"
    body = _bytes("news-indeci-coen-boletines.xml").decode("utf-8")
    assert antes in body
    relleno = "El COEN difunde el pronóstico del SENAMHI para la población y las autoridades. " * 9
    items = _leer("", "indeci-coen-boletines", body.replace(antes, relleno + antes).encode())
    assert [i["title"] for i in items if "N° 435" in i["title"]] == [
        "Aviso meteorológico N° 435 del SENAMHI: precipitaciones en la costa norte y sierra (extensión del aviso 432) "
        "(vigencia: lunes 26 de octubre)"]


def test_un_reporte_que_el_coen_recorta_en_su_feed_dice_que_sigue():
    # El feed trae «… Gullman), Castilla, Veintiséis […]»: el distrito es Veintiséis de Octubre.
    items = _leer("news-indeci-coen.xml", "indeci-coen")
    [reporte] = [i["summary"] for i in items if "N° 14625" in i["summary"]]
    assert reporte.endswith("Gullman), Castilla, Veintiséis…")


def test_un_reporte_del_coen_con_un_titular_de_otra_forma_tampoco_se_publica_entero():
    """Se publica tal como vino: sin el tope, un parte de 4000 letras salía completo en cada tarjeta."""
    body = _bytes("news-indeci-coen.xml").decode("utf-8")
    titular, texto = "REPORTE COMPLEMENTARIO N.° 14630 &#8211;", "<description><![CDATA["
    antes, despues = body.split(titular, 1)
    otro = "REPORTE DE SITUACIÓN:".join((antes, despues.replace(texto, texto + "Lluvias intensas en la sierra. " * 60, 1)))
    [s] = [i["summary"] for i in _leer("", "indeci-coen", otro.encode()) if i["title"].startswith("Reporte de situación")]
    assert s.startswith("Lluvias intensas") and s.endswith(SIGUE) and 560 < len(s) <= F.SUMMARY_MAX


def test_un_mensaje_largo_del_senamhi_conserva_donde_ver_el_detalle():
    body = _bytes("news-senamhi-telegram.html").decode("utf-8")
    largo = " ".join(f"Se prevén lluvias en la zona {n}." for n in range(40))
    items = _leer("", "senamhi-telegram", body.replace("Conoce más:", largo + " Conoce más:").encode())
    finales = [i["summary"] for i in items if SIGUE in i["summary"]]
    assert finales and all(s.endswith(f". {SIGUE} Más información en gob.pe.") for s in finales)


# ---------------------------------------------------------------------------
# Lo ya publicado con el texto viejo no sale como nuevo
# ---------------------------------------------------------------------------
#: ``id`` de la copia publicada el 21 de octubre de 2026, cuando el texto de estos avisos terminaba a media palabra.
PUBLICADOS = {("41-26", "oleaje"): "9bfbad630aebb0f7", ("42-26", "oleaje"): "d229ae711ff08b1a"}


@pytest.mark.parametrize("aviso", PUBLICADOS)
def test_un_aviso_ya_publicado_no_sale_como_nuevo_por_su_texto(aviso):
    e = _aviso(*aviso)
    assert N.item_id(e["link"], e["title"]) == PUBLICADOS[aviso]
    f = N.FEED_BY_ID["dhn-avisos"]
    nuevo = N._entry_item(f, e, N._status(f, NOW), NOW.isoformat(), NOW.isoformat(), "")
    viejo = dict(nuevo, summary=e["summary"][60:560])
    assert N.new_lines([viejo], [nuevo]) == []


def test_el_titular_corregido_de_un_viento_ya_publicado_reemplaza_al_anterior():
    """El 22-26 se publicó el 21 de octubre con 24 nudos, y daba 27 en mar abierto. Queda uno solo, el de hoy, con su fecha."""
    e, f = _aviso("22-26", "viento"), N.FEED_BY_ID["dhn-avisos"]
    hoy = N._entry_item(f, e, N._status(f, NOW), NOW.isoformat(), NOW.isoformat(), "")
    viejo = dict(hoy, id="198ed57b64fb7aa5", first_seen="2026-10-21T00:00:00+00:00",
                 title="DHN · aviso especial de viento N° 22-26: brisa fuerte (hasta 24 nudos) entre Cerro Azul y Ático (válido del 22 al 24 de octubre del 2026)")
    [linea] = N.new_lines([viejo], [hoy])
    assert linea["revises"] == viejo["id"] and linea["published"] == viejo["published"]
    [visto] = N.latest_versions([viejo, linea], [hoy])
    assert "hasta 27 nudos) en mar abierto" in visto["title"]
    # De Zorritos a Ilo, con lo que queda en medio: antes, solo Moquegua, por la última localidad que nombra el texto.
    assert set(visto["departments"]) == {"24", "20", "14", "13", "02", "15", "07", "11", "04", "18"}


def test_un_aviso_que_el_historico_guardo_cortado_muestra_el_texto_que_el_feed_trae_hoy():
    """Sin esto, los avisos vigentes el día del cambio seguían a media palabra hasta vencer. No es una noticia nueva."""
    e, f = _aviso("41-26"), N.FEED_BY_ID["dhn-avisos"]
    hoy = N._entry_item(f, e, N._status(f, NOW), NOW.isoformat(), NOW.isoformat(), "")
    viejo = dict(hoy, summary="a) Litoral Norte (Zona de Tumbes hasta Salaverry): Arr", hazards=[], first_seen="2026-10-20T00:00:00+00:00")
    otro = dict(viejo, id="otro", title="Otro aviso")
    items = [viejo, otro]
    assert N.new_lines(items, [hoy]) == [] and N.todays_texts(items, [hoy]) == 1
    assert (items[0]["summary"], items[0]["hazards"]) == (hoy["summary"], hoy["hazards"]) and hoy["hazards"]
    assert items[0]["first_seen"].startswith("2026-10-20") and items[1]["summary"].endswith("Arr")
    assert N.todays_texts(items, [dict(hoy, summary="")]) == 0  # un feed que hoy no trae texto no borra el que había


def test_un_aviso_que_el_historico_guardo_en_menos_departamentos_sale_hoy_en_todos():
    """El titular no cambia si el tramo que faltaba tiene un nivel menor: es la misma entrada, y se ubicaba con la pista guardada."""
    e, f = _aviso("42-26"), N.FEED_BY_ID["dhn-avisos"]
    hoy = N._entry_item(f, e, N._status(f, NOW), NOW.isoformat(), NOW.isoformat(), "")
    viejo = dict(hoy, geoHint=dict(hoy["geoHint"], geo=["departamento de Tumbes, departamento de Piura"]))
    assert GO.relocate(viejo, N.FEED_BY_ID)["departments"] == ["24", "20"]
    assert N.new_lines([viejo], [hoy]) == [] and N.todays_texts([viejo], [hoy]) == 1
    assert len(GO.relocate(viejo, N.FEED_BY_ID)["departments"]) == 11 and N.todays_texts([viejo], [hoy]) == 0
    # Una lectura sin ningún lugar no borra el que había (una capa del SENAMHI con el departamento vacío); el resto sí es de hoy.
    vacia = dict(hoy, summary="Otro texto", geoHint={"categories": ["oleaje"]})
    assert N.todays_texts([viejo], [vacia]) == 1 and viejo["geoHint"] == hoy["geoHint"] and viejo["summary"] == "Otro texto"
    assert N.todays_texts([viejo], [vacia]) == 0


def test_el_boletin_no_anuncia_un_cambio_porque_un_aviso_traiga_el_texto_nuevo():
    d = json.loads((FIX / "boletin/feed-alertas-2026-11-10.json").read_text(encoding="utf-8"))
    ahora = datetime(2026, 11, 10, 15, tzinfo=timezone.utc)
    antes = boletin.build(d, {}, None, ahora)
    assert antes["events"]
    for g in d["groups"]:
        for i in g["items"]:
            i["text"] = f"Nivel más alto del oleaje: fuerte en el litoral norte. {SIGUE}"
    despues = boletin.build(d, {}, None, ahora, antes)
    assert (despues["edition"], despues["changes"]) == (antes["edition"], antes["changes"])
