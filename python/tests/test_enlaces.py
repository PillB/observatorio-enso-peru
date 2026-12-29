"""Las direcciones que publica el observatorio: una página para personas y, aparte, el archivo de datos que se leyó.

El 28-12-2026, 34 avisos de ``feed.json``, 30 del boletín y 48 notas agrupadas llevaban a una respuesta de datos: quien
tocaba «aviso hidrológico N° 1956 (nivel rojo)» en su teléfono veía un archivo. Aquí se mira lo publicado, campo por campo.
"""

from __future__ import annotations

import json
import re
from datetime import datetime, timezone

import pytest

from conftest import FIX
from enso import archive as A
from enso import boletin as B
from enso import enlaces as L
from enso import news as N
from enso import sourcefeed as SF

NOW = datetime(2026, 10, 20, 23, 0, tzinfo=timezone.utc)
#: Lo que delata una consulta de datos, escrito aparte de la regla que se prueba.
CRUDO = re.compile(r"service=WFS|outputFormat=|/rest/services/|[?&]f=(geo)?json|\.(geo)?json(?:[?#]|$)", re.I)
WFS = "https://idesep.senamhi.gob.pe/geoserver/ows?service=WFS&version=1.0.0&request=GetFeature&outputFormat=json"


def _strings(obj, path=""):
    """(campo, texto) de todo lo que es una dirección en un documento publicado."""
    if isinstance(obj, dict):
        for k, v in obj.items():
            yield from _strings(v, f"{path}.{k}")
    elif isinstance(obj, list):
        for v in obj:
            yield from _strings(v, path)
    elif isinstance(obj, str) and "http" in obj:
        yield path, obj


@pytest.fixture(scope="module")
def corrida():
    """Una corrida con las capturas reales de los feeds: las notas, el estado de cada feed y lo publicado."""
    bodies = {f.id: (FIX / f.fixture).read_bytes() for f in N.FEEDS if (FIX / f.fixture).exists()}

    def fetch(url):
        fid = next(f.id for f in N.FEEDS if url in (f.url, *f.alt))
        return (200, bodies[fid], "", "") if fid in bodies else (503, b"", "", "HTTP 503")

    found, status, _ = N.collect(fetch, NOW)
    feed = SF.build({}, {}, None, {}, news_items=found, now=NOW, feed_status=status)
    return found, status, feed, N.cluster(found, NOW)


def _crudos(doc) -> set:
    """Los campos de un documento publicado que llevan a un archivo de datos."""
    return {campo for campo, texto in _strings(doc) if CRUDO.search(texto)}


def test_ningun_enlace_publicado_lleva_a_un_archivo_de_datos(corrida):
    """En todo lo publicado, una dirección de datos solo puede estar en ``dataUrl`` (o en la dirección que se lee de un
    feed, que lleva al lado su página)."""
    _, status, feed, groups = corrida
    boletin = B.build(feed, {}, None, NOW)
    assert _crudos(feed) == {".groups.items.dataUrl"}, "hay avisos leídos como datos, y solo ahí va su archivo"
    assert _crudos(groups) == {".links.dataUrl"}
    assert _crudos(boletin) <= {".events.dataUrl"}
    assert _crudos(status) == {".url"}
    assert not CRUDO.search(B.atom_feed(boletin, "https://sitio.pe/"))
    assert not CRUDO.search(boletin["email"]["html"])


@pytest.fixture(scope="module")
def leidas(corrida):
    """Lo que se leyó de cada nota, por su id en las notas y en los avisos."""
    return {x: i["link"] for i in corrida[0] for x in (i["id"], f"alert-{i['id']}")}


@pytest.fixture(scope="module")
def avisos(corrida, leidas):
    return [i for g in corrida[2]["groups"] for i in g["items"] if i["id"] in leidas]


def test_cada_aviso_sin_pagina_propia_guarda_lo_que_se_leyo_y_dice_de_quien_es_la_pagina(avisos, leidas):
    generales = [i for i in avisos if "urlOf" in i]
    assert len(generales) >= 3
    for i in generales:
        assert (i["urlOf"], i["dataUrl"]) == (L.INSTITUTION, leidas[i["id"]])
        assert re.match(r"https://(www|observatorio)\.senamhi\.gob\.pe/", i["url"]), i["url"]


def test_el_aviso_que_tiene_pagina_propia_queda_igual(avisos, leidas):
    propios = [i for i in avisos if "urlOf" not in i]
    assert len(propios) >= 3
    assert {i["id"]: i["url"] for i in propios} == {i["id"]: leidas[i["id"]] for i in propios}
    assert not [i for i in propios if "dataUrl" in i]


def test_cada_nota_agrupada_guarda_lo_que_se_leyo(corrida, leidas):
    links = [x for g in corrida[3] for x in g["links"]]
    assert {x["id"]: x.get("dataUrl", x["url"]) for x in links} == {x["id"]: leidas[x["id"]] for x in links}


@pytest.mark.parametrize("feed", N.FEEDS, ids=lambda f: f.id)
def test_todo_feed_tiene_una_pagina_para_personas(feed):
    page = L.home_page(feed)
    assert re.match(r"https?://[^/]+/", page) and not CRUDO.search(page), page
    if feed.adapter in ("arcgis", "firms"):
        assert "geoserver" not in page and "geosinpad" not in page, "la portada de un servidor de datos no dice nada"


DIA_VIEJO = datetime(2026, 11, 10, 15, 31, 50, tzinfo=timezone.utc)


@pytest.fixture(scope="module")
def vieja():
    """Una publicación de noviembre de 2026: sus avisos solo traen ``url``."""
    return json.loads((FIX.parent / "boletin" / "feed-alertas-2026-11-10.json").read_text(encoding="utf-8"))


def test_una_publicacion_anterior_sigue_sirviendo(vieja):
    """A los avisos arrastrados de una edición vieja el boletín les busca la página de su fuente."""
    assert _crudos(vieja["groups"][0]["items"]) == {".url"}, "esa edición abría archivos de datos"
    d = B.build(vieja, {}, None, DIA_VIEJO)
    assert _crudos(d) == {".events.dataUrl"}
    assert all(CRUDO.search(e["dataUrl"]) for e in d["events"] if "dataUrl" in e)


def test_un_reporte_de_danos_leido_de_una_capa_tampoco_lleva_al_archivo(vieja):
    reporte = {**next(i for i in vieja["groups"][0]["items"] if i["kind"] == "reporte"), "url": WFS}
    d = B.build({"groups": [{"id": "alertas", "items": [reporte]}]}, {}, None, DIA_VIEJO)
    assert len(d["reports"]) == 1
    assert _crudos(d["reports"]) == set()


def test_una_fuente_que_ya_no_esta_no_deja_el_archivo_como_pagina():
    got = L.of_item({"url": WFS, "source": "news-una-fuente-retirada"})
    assert got == {"url": "https://idesep.senamhi.gob.pe/", "urlOf": L.INSTITUTION, "dataUrl": WFS}
    assert L.of_item({"url": "https://medio.pe/nota", "source": "x"}) == {"url": "https://medio.pe/nota"}
    assert L.of_item({"title": "sin dirección"}) == {}


@pytest.mark.parametrize("url, data", [
    (WFS, True), ("https://x.pe/a.json", True), ("https://x.pe/a.geojson?v=1", True), ("https://x.pe/a.CSV", True),
    ("https://g.pe/rest/services/A/MapServer/2/query?where=1&f=json", True), ("https://x.pe/q?format=geojson", True),
    ("https://x.pe/nota", False), ("https://x.pe/informe.pdf", False), ("https://x.pe/?p=aviso-meteorologico", False),
    ("https://x.pe/que-es-un-json", False), ("https://x.pe/buscar?f=jsonrpc", False), ("", False), (None, False),
])
def test_que_direccion_es_de_datos(url, data):
    assert L.is_data(url) is data


def test_la_pagina_del_dia_nombra_el_archivo_de_datos():
    """``archive/news/<día>.html``, a donde lleva «Copia archivada»."""
    feed = next(f for f in N.FEEDS if f.adapter == "arcgis")
    nota = {"id": "a1", "title": "Aviso", "link": WFS, "feed": feed.id, "first_seen": "2026-10-20T10:00:00Z", "outlet": feed.name}
    page = A._day_html("2026-10-20", [nota], {feed.id: feed}, {}, set())
    links = re.findall(r'<a href="([^"]+)"[^>]*>([^<]+)</a>', page)
    assert any("senamhi.gob.pe/" in h and t.startswith("Página de la institución") for h, t in links), links
    for href, text in links:
        assert not CRUDO.search(href.replace("&amp;", "&")) or re.search("archivo", text, re.I), (href, text)


def test_la_pagina_del_dia_tolera_una_fuente_ya_retirada():
    """El archivo guarda notas de fuentes que ya no están en el catálogo: armar su página no puede detener la publicación."""
    nota = {"id": "a1", "title": "Aviso", "link": WFS, "feed": "retirada", "first_seen": "2026-10-20T10:00:00Z", "outlet": "Antes"}
    page = A._day_html("2026-10-20", [nota], {}, {}, set())
    assert "Página de la institución</a>" in page and "Datos de la fuente" in page


def test_el_correo_prefiere_el_aviso_que_tiene_pagina_propia():
    general = {"url": "https://www.senamhi.gob.pe/", "urlOf": L.INSTITUTION, "dataUrl": WFS}
    propia = {"url": "https://portal.indeci.gob.pe/aviso-12"}
    assert L.own_page_first([{"url": None}, general, propia]) is propia
    assert L.own_page_first([general]) is general and L.own_page_first([{"url": None}]) is None


@pytest.mark.parametrize("enlace", ["http://[abc/x", "http://[abc/x?service=wfs"])
def test_un_enlace_mal_formado_no_detiene_las_noticias(enlace):
    """Sintético: un corchete suelto en el enlace de un medio hacía fallar ``urlsplit``."""
    assert L.addresses(enlace, None) == {"url": enlace}
