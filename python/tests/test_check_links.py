"""Enlaces de documentación y «fuente en vivo» (``tools.check_links``) y los que se corrigieron el 22 de diciembre de 2026.

La página de documentación de PSL para Niño 1+2 y Niño 3.4 respondía HTTP 200 con «Page Not Found» y la portada de
``feeds.bbci.co.uk`` responde 404. Las respuestas de prueba son reales: la lista de índices climáticos de PSL y la
página «Algo anda mal» de RPP, archivadas el 22 de diciembre.
"""

from __future__ import annotations

import re
from pathlib import Path

import httpx
import pytest

from enso import registry
from enso.observatory import PSL_DOCS, SOURCE_BY_ID
from tools import check_links as C

FIX = Path(__file__).parent / "fixtures" / "sources"
PSL_LIST = (FIX / "psl-climateindices-list-20261222.html").read_bytes()
RPP_404 = (FIX / "rpp-404-20261222.html").read_bytes()


@pytest.mark.parametrize("sid, anchor, data", [
    ("psl-ersst6-nino12", "Nina12", "/data/correlation/nina1.anom.data"),
    ("psl-ersst6-nino34", "Nina34", "/data/correlation/nina34.anom.data"),
])
def test_psl_docs_point_to_the_row_of_the_file_that_is_read(sid, anchor, data):
    s = SOURCE_BY_ID[sid]
    assert s.docs == f"{PSL_DOCS}#{anchor}"
    assert s.urls[0].endswith(data)  # documenta el mismo archivo que se lee
    html = PSL_LIST.decode("utf-8")
    # El ancla existe en la página y su fila enlaza ese archivo (la fila va antes del ancla, en la misma <tr>).
    row = next(r for r in re.findall(r"<tr>.*?</tr>", html, re.S) if f'name="{anchor}"' in r)
    assert f'href="{data}"' in row
    assert C.judge(s.docs, 200, PSL_LIST) == ("ok", "HTTP 200")


@pytest.mark.parametrize("sid, home", [
    ("news-bbc-mundo", "https://www.bbc.com/mundo"),                                 # feeds.bbci.co.uk/ da 404
    ("news-un-news-clima", "https://news.un.org/es/news/topic/climate-change"),     # news.un.org/ da 404 (Actions)
    ("news-rpp-piura", "https://rpp.pe/peru/piura"),                                 # la sección, no Google Noticias
])
def test_home_is_a_page_for_people_not_the_feed_server_root(sid, home):
    assert next(e["home"] for e in registry.build(reach={})["sources"] if e["id"] == sid) == home


@pytest.mark.parametrize("status, body, verdict", [
    (404, b"<html><title>404</title></html>", "roto"),
    (410, b"", "roto"),
    (200, RPP_404, "soft-404"),                     # «Algo anda mal, esta página no se encuentra disponible»
    (200, b"<html><head><title>Error - Page Not Found: NOAA Physical Sciences Laboratory</title></head></html>",
     "soft-404"),                                   # lo que el navegador muestra en DS/NINO12/
    (200, b"<html><title>Inicio</title><h1>P\xc3\xa1gina no encontrada</h1></html>", "soft-404"),
    (200, b"<html><title>Noticias</title><h1>Lluvias en Piura</h1></html>", "ok"),
    # Una nota que habla de algo «no encontrado» en el cuerpo (no en el título ni el h1) no es una página rota.
    (200, b"<html><title>Rescate</title><p>el cuerpo no fue encontrado</p></html>", "ok"),
    # https://www.cpc.ncep.noaa.gov/products/analysis_monitoring/ensostuff/ONI_v5.php, leída el 28-12-2026.
    (200, b"<html><title>Climate Prediction Center - ONI</title><p>This page has moved. The Oceanic Ni&ntilde;o Index "
          b"(ONI) table based on ERSST version 6 is available at:</p></html>", "soft-404"),
    (200, b"<html><title>Mar</title><p>The warm pool has moved east; this page has the data.</p></html>", "ok"),
    (503, b"<html>Service Unavailable</html>", "5xx"),
    (403, b"<html><title>Just a moment...</title><script>window._cf_chl_opt={}</script></html>", "bloqueo"),
])
def test_judge(status, body, verdict):
    assert C.judge("https://ejemplo.pe/", status, body)[0] == verdict


def test_no_answer_is_not_reported_as_fine_nor_as_broken():
    assert C.judge("https://ejemplo.pe/", None, b"", "ConnectTimeout: timed out")[0] == "sin-respuesta"


def test_docs_page_that_does_not_name_its_file_is_a_soft_404():
    """La página de PSL se arma en el navegador: su «Page Not Found» no está en el HTML. Se exige que nombre el archivo."""
    url = f"{PSL_DOCS}#Nina12"
    gone = PSL_LIST.replace(b"/data/correlation/nina1.anom.data", b"/data/correlation/otro.data")
    verdict, detail = C.judge(url, 200, gone)
    assert verdict == "soft-404" and "nina1.anom.data" in detail


def test_report_exit_codes(capsys):
    ok = {"a": {"verdict": "ok", "detail": "", "sources": ["x"]}}
    bad = {"b": {"verdict": "soft-404", "detail": "d", "sources": ["psl-ersst6-nino12"]}}
    unknown = {"c": {"verdict": "sin-respuesta", "detail": "", "sources": ["y"]}}
    assert C.report(ok | unknown) == 0
    assert C.report(ok | bad) == 1
    assert "psl-ersst6-nino12" in capsys.readouterr().out
    assert C.report(unknown) == 2  # nada respondió: no se pudo comprobar


def test_every_link_the_site_shows_is_checked():
    urls = C.links()
    assert f"{PSL_DOCS}#Nina12" in urls and "https://www.bbc.com/mundo" in urls
    assert "https://psl.noaa.gov/data/timeseries/month/DS/NINO12/" not in urls


@pytest.mark.parametrize("path, home_status, verdict", [
    ("/es/news/topic/climate-change", 404, "404-general"),  # news.un.org desde GitHub: 404 a todo
    ("/es/news/topic/climate-change", 200, "roto"),
    ("/", 404, "roto"),
])
def test_a_server_that_answers_404_to_everything_is_not_a_broken_link(path, home_status, verdict):
    """La página del clima de la ONU abre bien desde otras redes; el servidor le da 404 a GitHub, portada incluida."""
    def answer(req):
        return httpx.Response(home_status if req.url.path == "/" else 404, text="<title>x</title>" + "x" * 600)

    with httpx.Client(transport=httpx.MockTransport(answer)) as client:
        got = C.check("https://news.un.org" + path, client)[0]
    assert got == verdict and (C.report({"u": {"verdict": got, "detail": "", "sources": []}, "ok": {
        "verdict": "ok", "detail": "", "sources": []}}) == 1) is (verdict == "roto")


def test_las_fuentes_de_los_desvios_tambien_se_comprueban():
    """La página donde se leyó un desvío es lo único con que alguien puede comprobarlo antes de salir."""
    lista = {"mapaOficial": "https://a.pe/mapa",
             "fuentes": {"uno": {"url": "https://b.pe/1"}, "dos": {"url": "https://a.pe/mapa"}}}
    assert C.de_desvios(lista) == {"https://a.pe/mapa": ["desvios:mapaOficial", "desvios:dos"],
                                   "https://b.pe/1": ["desvios:uno"]}
    publicadas = {s for quienes in C.links().values() for s in quienes if s.startswith("desvios:")}
    assert len(publicadas) > 50 and "desvios:mapaOficial" in publicadas


def test_un_enlace_roto_dice_en_que_archivo_se_corrige(capsys):
    roto = {"verdict": "roto", "detail": "HTTP 404"}
    assert C.report({"https://b.pe/1": {**roto, "sources": ["desvios:uno"]},
                     "https://c.pe/": {**roto, "sources": ["psl", "desvios:dos"]}}) == 1
    de_desvio, de_ambos = capsys.readouterr().out.splitlines()[:2]
    assert "desvios.json" in de_desvio and "observatory.py" not in de_desvio
    assert "observatory.py" in de_ambos
