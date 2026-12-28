"""El texto de un aviso oficial que no entra completo termina en una oración o en una palabra entera, y lo dice.

Hasta diciembre de 2026 se cortaba en 600 caracteres (el resumen del ENFEN, en 700 o 500) a media palabra: el aviso 41-26 de la
DHN acababa en «c) Litoral Sur (Zona al sur de San Juan de», el boletín 432 del COEN no nombraba ningún departamento y los
boletines de tsunami acababan en «se comunica q». Las muestras son respuestas reales; lo esperado se leyó de ellas a mano o
con expresiones de esta prueba, no con el lector."""
from __future__ import annotations

import gzip
import json
import re
from datetime import datetime, timezone
from pathlib import Path

import pytest

from enso import boletin, documentos as D, feedparse as F, news as N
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
        assert e["summary"] and "sigue en la fuente" not in e["summary"], num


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
    assert not [i["title"] for i in _leer(DHN_TODOS, "dhn-avisos") if re.search(r"<|a\. Oleaje Ligero", i["summary"])]


NIVELES = ["ligero", "moderado", "fuerte", "muy fuerte"]


def _niveles_de_la_pagina(aviso: str) -> dict[str, str]:
    """El nivel más alto que nombra el texto entre «a) Litoral Norte», «b) Litoral Centro», «c) Litoral Sur» y «2. Estos»."""
    partes = re.search(r"a[).] Litoral Norte (.+?) b[).] Litoral Centro (.+?) c[).] Litoral Sur (.+?) 2\. ", aviso).groups()
    dichos = {k: [n for n in NIVELES if re.search(rf"\b{n}\b", v)] for k, v in zip(("norte", "centro", "sur"), partes)}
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


def test_el_boletin_de_tsunami_llega_hasta_decir_si_hay_tsunami():
    """Los 213 se cortaban antes: «… se comunica que este evento INFORMACIÓN - NO GENERA TSUNAMI EN LITORAL PERUANO»."""
    items = _leer("news-dhn-tsunamis.html", "dhn-tsunamis")
    con_estado = [i for i in items if ": " in i["title"]]
    assert len(con_estado) >= 205
    for i in con_estado:
        estado = i["title"].rsplit(": ", 1)[1]
        assert estado.lower() in i["summary"].lower(), i["title"]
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
PUBLICADOS = {("41-26", "oleaje"): "9bfbad630aebb0f7", ("42-26", "oleaje"): "d229ae711ff08b1a", ("22-26", "viento"): "198ed57b64fb7aa5"}


@pytest.mark.parametrize("aviso", PUBLICADOS)
def test_un_aviso_ya_publicado_no_sale_como_nuevo_por_su_texto(aviso):
    e = _aviso(*aviso)
    assert N.item_id(e["link"], e["title"]) == PUBLICADOS[aviso]
    f = N.FEED_BY_ID["dhn-avisos"]
    nuevo = N._entry_item(f, e, N._status(f, NOW), NOW.isoformat(), NOW.isoformat(), "")
    viejo = dict(nuevo, summary=e["summary"][60:560])
    assert N.new_lines([viejo], [nuevo]) == []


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
