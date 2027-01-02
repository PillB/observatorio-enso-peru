"""El ``robots.txt`` de un servidor del Estado peruano (``.gob.pe``, ``.mil.pe``) no decide si se pide una página.

Es una regla del propietario (26 de octubre de 2026, repetida el 25 de diciembre; ``AGENT.md`` §8), y estas pruebas están
para que nadie la revierta sin darse cuenta:

* ``PUERTAS`` y ``PUERTAS_FIJAS``: cada función que lee un ``robots.txt`` antes de pedir algo al Estado, contra un
  servidor que lo prohíbe todo o que no lo entrega (``NEGATIVAS``). Tiene que pedir la página igual.
* ``PROGRAMAS``: los programas enteros piden lo mismo con un ``robots.txt`` en contra que sin ninguno.
* ``LEEN_ROBOTS``: cuántas veces trata cada función con ``robots.txt``. Una mención nueva hace fallar la prueba, en
  cualquier archivo de código del repositorio, hasta que se anote aquí, con su puerta si le pide algo al Estado.

Una verificación antirobots sí detiene el pedido, y el ``Crawl-delay`` es una pausa, nunca un «no»."""

from __future__ import annotations

import argparse
import ast
import contextlib
import json
import os
import re
import threading
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

import httpx
import pytest
from conftest import ROOT
from test_cenepred_escenario import _list as lista_cenepred

from enso import cenepred_escenario, observatory, reach, registry, senamhi_copia
from enso.fetch import Fetcher
from enso.reach import Robots
from enso.tablero import externo
from tools import (build_aguas, build_capas_mapa, build_escenario_distritos, build_historico, build_limites, build_lugares,
                   build_rios_tablero, capture_sources, collector_check, peru_collector, probe_feeds, probe_sources, scrape_ladder,
                   vigila_fuentes)

REPO = ROOT.parent
GOB = "https://files.minsa.gob.pe/s/abc/download"
MIL = "https://www.dhn.mil.pe/avisos"
AJENA = "https://example.org/archivo"
NO = "User-agent: *\nDisallow: /\n"  # el de files.minsa.gob.pe, leído el 25 de diciembre de 2026
#: Lo que responde el servidor inventado: una lista con un elemento, para que los programas pidan también la página 1.
UNA = {"count": 1, "features": [{"type": "Feature", "attributes": {}, "properties": {}, "geometry": None}]}


def _estado(url) -> bool:
    """Si es un servidor del Estado, sin usar ``reach.public_peru``: si alguien recorta esa lista, esto lo nota."""
    return (httpx.URL(url).host or "").endswith((".gob.pe", ".mil.pe"))


class Servidor:
    """Todos los servidores responden lo mismo: ``robots()`` en ``/robots.txt`` y una página en lo demás. ``ajeno``: el
    robots.txt de los que no son del Estado, si es otro."""

    def __init__(self, robots, ajeno=None):
        self.robots, self.ajeno, self.pedidos, self.horas, self.reloj = robots, ajeno or robots, [], [], 0.0
        self.pagina = UNA

    def __call__(self, req: httpx.Request) -> httpx.Response:
        url = str(req.url)
        if req.url.path == "/robots.txt":
            r = (self.robots if _estado(url) else self.ajeno)()
            if isinstance(r, Exception):
                raise r
            return r
        self.pedidos.append(url)
        self.horas.append(self.reloj)
        if req.url.path == "/salta-al-estado":
            return httpx.Response(302, headers={"location": GOB})
        if url == cenepred_escenario.LIST_URL:
            return httpx.Response(200, content=lista_cenepred())
        return httpx.Response(200, json=self.pagina)

    def duerme(self, s: float) -> None:
        self.reloj += s


@pytest.fixture
def servidor(monkeypatch):
    """Pone un ``Servidor`` en lugar de internet, también para quien crea su propio cliente. Las pausas no se esperan."""
    real = httpx.Client

    def pon(robots, ajeno=None) -> tuple[Servidor, httpx.Client]:
        s = Servidor(robots, ajeno)
        monkeypatch.setattr(reach.time, "sleep", s.duerme)
        monkeypatch.setattr(httpx, "Client", lambda **kw: real(**{**kw, "transport": httpx.MockTransport(s)}))
        return s, real(transport=httpx.MockTransport(s))
    return pon


def _texto(robots: str):
    return lambda: httpx.Response(200, text=robots)


def _corrida(url, **kw):
    f = Fetcher(retries=1, polite_delay=0, allow_archive=False, robots=True, **kw)
    return f.get([url])


def _captura(c, url, tmp):
    with pytest.MonkeyPatch.context() as mp:
        mp.setattr(capture_sources, "_with_news", lambda: {"x": url})
        capture_sources.capture_current(c, tmp, [], Robots(c))


#: Las funciones que leen un robots.txt antes de pedir: ``(cliente, url, carpeta)``.
PUERTAS = {
    "corrida diaria": lambda c, url, tmp: _corrida(url),
    "corrida diaria, sin medir": lambda c, url, tmp: _corrida(url, plan={url: ["actions"]}, robots_known={url: "unknown"}),
    "recolector del Perú": lambda c, url, tmp: peru_collector.fetch(peru_collector.Session(c), url),
    "revisión del recolector": lambda c, url, tmp: collector_check._probe(url, None, Robots(c)) if not
    collector_check._robots_verdicts([url], Robots(c)) else None,
    "sonda semanal": lambda c, url, tmp: probe_sources.probe([url], "github-actions", expect={}),
    "sonda de feeds": lambda c, url, tmp: probe_feeds.Probe().get(url),
    "captura de respuestas": lambda c, url, tmp: _captura(c, url, tmp),
    "escalera de extracción": lambda c, url, tmp: scrape_ladder.run([{"id": "x", "url": url, "expect": "z"}], tmp, False, c),
    "vigilancia de fuentes": lambda c, url, tmp: vigila_fuentes.pide(c, Robots(c), url, {}),
}
#: Las que solo le piden a una dirección fija del Estado, y cuántos pedidos distintos hacen.
PUERTAS_FIJAS = {
    "aguas (IDEP)": (lambda c, tmp: build_aguas.download(c, pause=0), 2 * len(build_aguas.LAYERS)),
    "manzanas en riesgo (CENEPRED)": (lambda c, tmp: build_capas_mapa.download_blocks(c, tmp), len(build_capas_mapa.BLOCK_LAYERS)),
    "escenario por distrito (CENEPRED)": (lambda c, tmp: build_escenario_distritos.download(c, tmp, "102"), 2),
    "límites (INDECI)": (lambda c, tmp: build_limites._download_indeci(c), len(build_limites.INDECI_LAYERS)),
    "lugares (IDEP)": (lambda c, tmp: build_lugares.download(c, pause=0), 2 * len(build_lugares.LAYERS)),
    "ríos del Tablero (IDEP)": (lambda c, tmp: build_rios_tablero.descarga(c, tmp), 2 * len(build_rios_tablero.CAPAS)),  # la cuenta y la página
    "API con clave (SENAMHI)": (lambda c, tmp: senamhi_copia.copia(c, Robots(c), "inventada1", espera=lambda s: None),
                                len(senamhi_copia.RUTAS)),
    "lista de GLP (OSINERGMIN)": (lambda c, tmp: peru_collector._baja_glp(peru_collector.Session(c))({}, False, peru_collector.glp_red.Medida()), 1),
}
APACHE = "<h1>Forbidden</h1><p>You don't have permission to access /robots.txt on this server.</p>"
NEGATIVAS = {
    "prohíbe todo a todos": _texto(NO),
    "nos prohíbe por nombre": _texto("User-agent: Observatorio-ENSO-Peru\nDisallow: /\n"),
    "prohíbe y pide una pausa": _texto(NO + "Crawl-delay: 600\n"),
    "pide una pausa muy larga": _texto("User-agent: *\nCrawl-delay: 600\n"),
    "da un 401": lambda: httpx.Response(401, text="Login"),
    "da un 403": lambda: httpx.Response(403, text="Forbidden"),
    "da el 403 de Apache": lambda: httpx.Response(403, text=APACHE),
    "da un 429": lambda: httpx.Response(429, text="Too Many Requests"),
    "da un 503": lambda: httpx.Response(503),
    "no responde": lambda: httpx.ConnectTimeout("sin respuesta"),
    "certificado inválido": lambda: httpx.ConnectError("[SSL: CERTIFICATE_VERIFY_FAILED] certificate verify failed"),
}
con_todas = pytest.mark.parametrize("no", NEGATIVAS.values(), ids=NEGATIVAS)


def _verificacion() -> httpx.Response:
    return httpx.Response(403, text="<html>Just a moment...</html>", headers={"cf-mitigated": "challenge"})


def _abre(puerta, *a) -> str:
    """Lo que pase después del pedido no importa aquí (la respuesta inventada no es la que cada programa espera), pero
    se devuelve para el mensaje de la prueba."""
    try:
        puerta(*a)
    except (Exception, SystemExit) as exc:  # noqa: BLE001
        return f"{type(exc).__name__}: {exc}"
    return "terminó"


@con_todas
@pytest.mark.parametrize("url", [GOB, MIL], ids=["gob.pe", "mil.pe"])
@pytest.mark.parametrize("puerta", PUERTAS.values(), ids=PUERTAS)
def test_al_estado_se_le_pide_aunque_su_robots_diga_que_no(servidor, tmp_path, puerta, url, no):
    s, c = servidor(no)
    fin = _abre(puerta, c, url, tmp_path)
    assert url in s.pedidos, fin


@con_todas
@pytest.mark.parametrize("puerta, pedidos", PUERTAS_FIJAS.values(), ids=PUERTAS_FIJAS)
def test_las_descargas_del_estado_no_se_detienen_por_robots(servidor, tmp_path, puerta, pedidos, no):
    s, c = servidor(no)
    fin = _abre(puerta, c, tmp_path)
    assert len(set(s.pedidos)) == pedidos and all(map(_estado, s.pedidos)), fin


@con_todas
@pytest.mark.parametrize("canales", [["actions", "n8n"], ["peru-server"]], ids=["actions", "peru-server"])
def test_la_corrida_diaria_pide_lo_que_el_registro_da_por_permitido(servidor, no, canales):
    """Aparte de ``PUERTAS``: lo que el registro ya midió como permitido no se vuelve a leer, tampoco en un ajeno."""
    s, _ = servidor(no)
    fin = _abre(lambda: _corrida(GOB, plan={GOB: canales}, robots_known={GOB: "allowed"}))
    assert GOB in s.pedidos, fin


@con_todas
def test_la_serie_historica_no_se_detiene_por_robots(servidor, tmp_path, no):
    s, _ = servidor(no)
    build_historico.fetch({"id": "x", "url": GOB, "archivo": "x.json"}, tmp_path, False, False)
    assert s.pedidos == [GOB]


@con_todas
def test_del_estado_se_le_pide_una_copia_al_internet_archive(servidor, no):
    servidor(no)
    assert Fetcher(robots=True)._may_save(GOB) is True


@pytest.mark.parametrize("desde", ["www.gob.pe", "example.org"])
@pytest.mark.parametrize("puerta", PUERTAS.values(), ids=PUERTAS)
def test_una_redireccion_al_estado_se_sigue(servidor, tmp_path, puerta, desde):
    """También desde un servidor ajeno, que permite todo; el del Estado, al que lleva, lo prohíbe todo."""
    s, c = servidor(_texto(NO), ajeno=lambda: httpx.Response(404))
    salta = f"https://{desde}/salta-al-estado"
    fin = _abre(puerta, c, salta, tmp_path)
    assert s.pedidos[:2] == [salta, GOB], fin


@pytest.mark.parametrize("host", ["gob.pe", "www.gob.pe", "cdn.www.gob.pe", "repositorio.imarpe.gob.pe", "www.munilima.gob.pe",
                                  "www.dhn.mil.pe"])
def test_todo_servidor_del_estado_cuenta(host):
    assert reach.public_peru(f"https://{host}/x") and reach.public_peru(f"https://{host.upper()}:443/x")


@pytest.mark.parametrize("puerta", PUERTAS.values(), ids=PUERTAS)
def test_una_verificacion_y_un_servidor_ajeno_si_detienen(servidor, tmp_path, puerta):
    """El otro lado de la regla: sin esto, las pruebas de arriba pasarían también si nadie leyera ``robots.txt``."""
    s, c = servidor(_verificacion)
    _abre(puerta, c, GOB, tmp_path)
    assert s.pedidos == []
    s, c = servidor(_texto(NO))
    _abre(puerta, c, AJENA, tmp_path)
    assert s.pedidos == []


@pytest.mark.parametrize("cuerpo", ["<title>Just a moment...</title>", APACHE + "Reference&#32;&#35;18.2d3c"],
                         ids=["Cloudflare", "Akamai"])
@pytest.mark.parametrize("puerta, _", PUERTAS_FIJAS.values(), ids=PUERTAS_FIJAS)
def test_una_verificacion_detiene_las_descargas_del_estado(servidor, tmp_path, puerta, _, cuerpo):
    s, c = servidor(lambda: httpx.Response(403, text=cuerpo))
    _abre(puerta, c, tmp_path)
    assert s.pedidos == []


@pytest.mark.parametrize("puerta, pedidos", PUERTAS_FIJAS.values(), ids=PUERTAS_FIJAS)
def test_las_descargas_del_estado_esperan_su_crawl_delay(servidor, monkeypatch, tmp_path, puerta, pedidos):
    s, c = servidor(_texto(NO + "Crawl-delay: 7\n"))
    monkeypatch.setattr(reach.time, "monotonic", lambda: s.reloj)
    _abre(puerta, c, tmp_path)
    assert len(s.horas) == pedidos and all(b - a >= 7 for a, b in zip(s.horas, s.horas[1:]))


# --- Los programas enteros: piden lo mismo al Estado con un robots.txt en contra que sin ninguno --------------------

def _noticias(tmp):
    f = Fetcher(retries=1, polite_delay=0, robots=True)
    observatory.acquire_news(f, None, observatory.PreviousPublication(str(tmp), f), observatory.EventLog(),
                             datetime(2026, 12, 25, tzinfo=timezone.utc), None)


def _tablero(tmp):  # con la hora fija: la dirección de la Defensoría la lleva, y las dos corridas se comparan
    externo.corre(argparse.Namespace(out=tmp / "x.json", corte=None, ahora="2026-12-25T00:00:00Z", estado=None, lento=None,
                                     reporte=None, fixtures=None, modo="real"))


PROGRAMAS = {
    "noticias": (_noticias, 20),
    "recolector del Perú": (lambda tmp: peru_collector.collect(tmp / "copia"), 40),
    "revisión del recolector": (lambda tmp: collector_check.check_sources({}), 25),
    "Tablero": (_tablero, 5),
}


@pytest.mark.parametrize("no", [NEGATIVAS[k] for k in ("prohíbe todo a todos", "da un 503")], ids=["prohíbe todo", "da un 503"])
@pytest.mark.parametrize("programa, minimo", PROGRAMAS.values(), ids=PROGRAMAS)
def test_un_programa_entero_le_pide_lo_mismo_al_estado(servidor, monkeypatch, tmp_path, programa, minimo, no):
    monkeypatch.delenv("GITHUB_TOKEN", raising=False)
    pide = {}
    for nombre, robots in (("sin", lambda: httpx.Response(404)), ("no", no)):
        s, _ = servidor(robots)
        s.pagina = {"features": []}  # sin elementos: nadie sigue pidiendo páginas
        programa(tmp_path / nombre)
        pide[nombre] = {u for u in s.pedidos if _estado(u)}
    assert len(pide["sin"]) >= minimo
    assert pide["sin"] - pide["no"] == set()


# --- El navegador de la escalera -------------------------------------------------------------------------------------

class Navegador:
    """Un Chromium de mentira: al abrir la página detiene cada pedido de ``carga`` como la sesión ``Fetch`` del de
    verdad, y anota cuáles siguieron."""

    def __init__(self, carga):
        self.carga, self.siguen, self.oye = carga, [], None

    def new_browser_cdp_session(self):
        return self

    def new_context(self, **kw):
        return self

    new_page = new_context

    def on(self, evento, f):
        if evento == "Fetch.requestPaused":
            self.oye = f

    def send(self, orden, datos=None):
        if orden == "Fetch.continueRequest":
            self.siguen.append(datos["requestId"])

    def goto(self, url, **kw):
        for u, tipo in self.carga if url != "about:blank" else ():
            self.oye({"requestId": u, "request": {"url": u}, "resourceType": tipo})

    def content(self):
        return "<html>hola</html>"

    def __getattr__(self, nombre):  # lo demás (cerrar, esperar, rutas) no cambia qué se pide
        return lambda *a, **kw: None


CARGA = [(GOB, "Document"), ("https://www.gob.pe/app.js", "Script"), ("https://www.gob.pe/datos.json", "XHR"), (AJENA, "Script")]


def _navega(robots, sub) -> list[str]:
    n = Navegador(CARGA)
    scrape_ladder.browser_step(n, GOB, "z", robots, sub)
    return n.siguen


@con_todas
def test_el_navegador_de_la_escalera_tampoco_se_detiene(servidor, no):
    _, c = servidor(no, ajeno=_texto(NO))
    assert _navega(Robots(c), Robots(c)) == [u for u, _ in CARGA if _estado(u)]


def test_el_navegador_se_detiene_ante_una_verificacion(servidor):
    _, c = servidor(_verificacion, ajeno=lambda: httpx.Response(404))
    assert _navega(Robots(c), Robots(c)) == [AJENA]


@pytest.mark.parametrize("plazo", ["un robots.txt lento", "sin tiempo"])
def test_el_navegador_no_espera_un_robots_lento_del_estado(servidor, monkeypatch, plazo):
    listo = threading.Event()
    _, c = servidor(lambda: listo.wait(5) and httpx.Response(404))
    monkeypatch.setattr(scrape_ladder, "SUB_ROBOTS_TIMEOUT_S", 0.05)
    monkeypatch.setattr(scrape_ladder, "SUB_ROBOTS_BUDGET_S", 20.0 if plazo != "sin tiempo" else 0.0)
    try:
        assert _navega(Robots(c), Robots(c)) == [u for u, _ in CARGA if _estado(u)]
    finally:
        listo.set()


def test_el_navegador_espera_el_crawl_delay_del_estado(servidor, monkeypatch):
    s, c = servidor(_texto(NO + "Crawl-delay: 7\n"))
    monkeypatch.setattr(reach.time, "monotonic", lambda: s.reloj)
    assert len(_navega(Robots(c), None)) == 3 and s.reloj == 7  # dos pedidos a www.gob.pe, uno a files.minsa.gob.pe


# --- El registro de fuentes: de ahí sacan n8n, la corrida diaria y el recolector qué pedir ---------------------------

def _por_url(reg: dict) -> dict[str, dict]:
    return {u: r for s in reg["sources"] for u, r in s["by_url"].items()}


def _en_contra(cuando: str) -> dict:
    r = {"class": "robots", "at": cuando, "robots": "disallowed", "detail": "robots.txt no permite la ruta"}
    return {"actions": {"github-actions": {**r, "vantage": "github-actions"}}, "n8n": {"n8n": {**r, "vantage": "n8n"}},
            "peru": {"peru-server": {**r, "vantage": "peru-server"}}}


@pytest.fixture(scope="module")
def registros() -> tuple[dict, dict]:
    """El registro sin mediciones, y con un ``robots.txt`` en contra de cada URL, leído desde las tres redes."""
    limpio = registry.build(reach={})
    return limpio, registry.build(reach={u: _en_contra("2026-12-25T07:00:00+00:00") for u in _por_url(limpio)})


def test_el_recolector_pide_todo_lo_que_el_registro_le_deja_del_estado():
    reg = json.loads((REPO / "registry" / "sources.json").read_text(encoding="utf-8"))
    suyas = {u for u, r in _por_url(reg).items() if _estado(u) and "peru-server" in r["channels"] and "{" not in u}
    plan = {u for urls in peru_collector.plan(reg)[0].values() for u in urls}
    assert len(suyas) > 5 and suyas - plan == set()


def test_el_recolector_pide_una_fuente_del_estado_que_no_estaba_en_el_registro():
    por_url = {u: {"status": "open", "robots": "allowed", "channels": ["peru-server"]} for u in (GOB, MIL)}
    otra = {"sources": [{"id": "x", "group": "x", "url": GOB, "alt_urls": [MIL], "channels": ["peru-server"], "by_url": por_url}]}
    assert peru_collector.plan(otra)[0]["x"] == [GOB, MIL]


def test_ninguna_fuente_historica_del_estado_queda_a_mano_por_su_robots():
    fuentes = json.loads((REPO / "data" / "historico" / "fuentes.json").read_text(encoding="utf-8"))
    fuentes = [f for f in fuentes.get("fuentes", fuentes) if _estado(f["url"])]
    assert len(fuentes) > 5 and [f["id"] for f in fuentes if "robots" in str(f.get("manual"))] == []


def _del_estado(reg: dict) -> dict[str, tuple]:
    return {u: (r["status"], r["robots"], r["channels"]) for u, r in _por_url(reg).items() if _estado(u)}


def test_medir_un_robots_en_contra_no_quita_del_registro_una_fuente_del_estado(registros):
    limpio, medido = registros
    assert len(_del_estado(limpio)) > 50 and {r[1] for r in _del_estado(limpio).values()} == {"allowed"}
    assert _del_estado(medido) == _del_estado(limpio)
    assert any(r["status"] == "robots-disallowed" for r in _por_url(medido).values())  # las ajenas sí se cierran


def test_ni_el_recolector_ni_la_sonda_cierran_una_fuente_del_estado(registros):
    limpio, medido = registros
    cerradas = peru_collector.robots_disallowed(medido) | set(registry.restrictions(limpio, medido))
    assert cerradas and not [u for u in cerradas if _estado(u)]


def test_el_registro_publicado_no_deja_fuera_a_nadie_del_estado_por_su_robots():
    """Salvo una redirección a un servidor ajeno que la prohíbe: ahí decide el ajeno (``hop`` de la medición)."""
    reg = json.loads((REPO / "registry" / "sources.json").read_text(encoding="utf-8"))
    medido = json.loads((REPO / "registry" / "reachability.json").read_text(encoding="utf-8"))["urls"]

    def salta_fuera(u: str) -> bool:
        recs = [r for g in (medido.get(u) or {}).values() for r in g.values()]
        return any(r.get("hop") and not _estado(r["hop"]) for r in recs)
    fuera = [u for u, r in _por_url(reg).items() if _estado(u) and "disallowed" in f"{r['status']} {r['robots']}"]
    assert [u for u in fuera if not salta_fuera(u)] == []


# --- Quién trata con robots.txt ---------------------------------------------------------------------------------------

#: Cuántas veces nombra cada función algo de ``robots.txt`` (los comentarios y los mensajes no cuentan). Si sube, alguien
#: agregó una revisión: que use ``Robots.allowed`` y no pueda detener un pedido al Estado.
LEEN_ROBOTS = {
    "enso/catalogo.py": "_unread_feed:1",
    "enso/causas.py": "-:7 _firme:1 _en_ninguno:2 de_intento:1",  # solo nombra la causa de lo que ya respondió: no pide nada
    "enso/fetch.py": "-:3 Fetcher.__init__:9 Fetcher._archive_skip:1 Fetcher._get:3 Fetcher._may_save:3 "
                     "Fetcher._request:5 Fetcher._robots_rule:7 Fetcher._robots_skip:3 Fetcher.get:2",
    "enso/nombre.py": "-:1",  # los nombres con que se busca nuestro grupo
    "enso/observatory.py": "_fetch_godas:4 acquire_news:10 run:4",
    "enso/reach.py": "-:2 _planes_robots:1 RobotRules.__init__:2 RobotRules.allowed:1 Robots:1 Robots.__init__:2 Robots._read:2 "
                     "RobotsHop:1 _robots_challenge:1 get_checked:6",
    "enso/registry.py": "-:3 _counted.exempt:1 _hop:1 _published.rec:1 _recent:1 build:7 channels_for:1 "
                        "geoblock:2 restrictions:6 robots_verdict:9 robots_verdict.read_before:3 url_robots:4 "
                        "validate:9",
    "enso/senamhi_copia.py": "-:2 copia:3 pedidor:2 pedidor.pide:4",
    "tools/build_aguas.py": "-:1 download:5",
    "tools/build_capas_mapa.py": "-:1 download_blocks:4",
    "tools/build_escenario_distritos.py": "-:1 download:2 download.get:2",
    "tools/build_historico.py": "-:1 fetch:2 robots_check:7",
    "tools/build_limites.py": "-:1 _download:2 _download.get:2 _download_indeci:4",
    "tools/build_lugares.py": "-:1 download:5",
    "tools/build_rios_tablero.py": "-:1 _pide:3 _baja_capa:4 descarga:4",
    "tools/build_registry.py": "main:5",
    "tools/build_ubigeo.py": "-:1 _download:5",
    "tools/capture_sources.py": "-:1 _archive:6 _get:5 capture_current:10 capture_history:7 main:4",
    "tools/collector_check.py": "_probe:3 _robots_verdicts:7 _robots_verdicts.one:2 check_sources:5 "
                                "check_sources.one:1",
    "tools/cosecha_historico.py": "host:1",
    "tools/godas_d20_climatology.py": "-:1 _refused:3 fetch_month:7 main:6",
    "tools/peru_collector.py": "-:1 Session.__init__:4 _baja_glp.baja:3 carry_forward:1 collect:8 fetch:12 robots_disallowed:2 "
                               "senamhi_con_clave:1 url_info:1",
    "tools/prepare_site.py": "-:1",
    "tools/probe_feeds.py": "-:1 Probe.__init__:2 Probe.get:2",
    "tools/probe_sources.py": "-:4 _not_requested:9 _put:9 from_n8n_index:5 from_n8n_report:5 from_peru_index:4 "
                              "from_vantage_file:1 probe:3 probe.one:12",
    "tools/registry_restrict.py": "_asks_more:2 _looser:6 _rank:2 _relaxed:2",
    "tools/senamhi_clave.py": "-:1 prueba:1",
    "tools/scrape_ladder.py": "-:3 _ShortTimeout.get:1 browser_step:14 browser_step.allowed:9 "
                              "browser_step.paced:3 http_step:7 run:24",
    "tools/vigila_fuentes.py": "-:2 pide:7 una_ronda:3",
}
#: Fuera de ``python/enso`` y ``python/tools``: cuántas líneas lo nombran. n8n sigue la misma regla (la prueba
#: ``n8n/test/lib.test.mjs``); lo demás son avisos y mensajes.
LEEN_ROBOTS_FUERA = {
    ".github/scripts/registry-pr.cjs": 2,
    ".github/workflows/probe-sources.yml": 4,
    "functions/_lib/boletin-subs.js": 1,
    "n8n/build.mjs": 3,
    "n8n/lib/relay.js": 7,
    "n8n/lib/robots.js": 14,
    "n8n/nodes/analizar.js": 8,
    "n8n/nodes/fuentes.js": 8,
    "n8n/nodes/informe.js": 5,
    "n8n/nodes/segunda.js": 4,
}
_TRATA = re.compile(r"(?<!anti)robots|disallow|can_fetch|robotparser|protego|reppy", re.I)


def _nombres(n: ast.AST) -> list[str]:
    if isinstance(n, ast.Constant):
        v = n.value.decode("latin-1") if isinstance(n.value, bytes) else n.value
        return [v] if isinstance(v, str) and " " not in v.strip() else []
    return [str(getattr(n, k)) for k in ("id", "attr", "arg", "name", "module") if getattr(n, k, None)]


def _no_cuenta(padre: ast.AST, n: ast.AST) -> bool:
    """La documentación de una función, y ``Fetcher(robots=True)``, que pide con la regla tal cual."""
    if isinstance(n, ast.keyword):
        return n.arg == "robots" and getattr(n.value, "value", None) is True
    return isinstance(padre, ast.Expr) and isinstance(n, ast.Constant)


def _quien_trata(codigo: str) -> Counter:
    """Cuántas veces nombra a ``robots.txt`` cada función de ``codigo``; ``-`` es lo que está fuera de una función."""
    out: Counter = Counter()

    def baja(n: ast.AST, dentro: str) -> None:
        for h in ast.iter_child_nodes(n):
            if _no_cuenta(n, h):
                continue
            es_def = isinstance(h, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef))
            aqui = f"{dentro}.{h.name}".lstrip(".") if es_def else dentro
            if any(map(_TRATA.search, _nombres(h))) or getattr(h, "attr", "") == "overridden":
                out[aqui or "-"] += 1
            baja(h, aqui)
    baja(ast.parse(codigo), "")
    return out


def _aviso(donde) -> str:
    return (f"{donde}: aquí hay un trato nuevo con robots.txt. En los servidores del Estado peruano no decide (AGENT.md §8, "
            "regla del propietario). Usa enso.reach.Robots.allowed tal cual y anota la cuenta en LEEN_ROBOTS, con su "
            "prueba en PUERTAS si le pide algo al Estado.")


def _compara(hay: dict[str, Counter], anotado: dict[str, Counter]) -> None:
    nuevas = {f: dict(q - anotado.get(f, Counter())) for f, q in hay.items() if q - anotado.get(f, Counter())}
    assert not nuevas, _aviso(nuevas)
    assert anotado == hay  # y lo que ya no existe se quita de la lista


#: Lo que no es código propio, o no le pide nada a nadie: las pruebas, lo generado (``n8n/dist`` sale de ``n8n/lib``) y el
#: sitio, que corre en el navegador del visitante y no puede leer el robots.txt de otro servidor.
_APARTE = {"node_modules", "__pycache__", "tests", "test", "test-results", "dist", "public"}
_CODIGO = {".py", ".js", ".mjs", ".cjs", ".ts", ".sh", ".ps1", ".yml", ".yaml", ".command", ".bat", ".cmd", ""}
_FUERA = re.compile(r"(?<!anti)(?<!x-)robots|disallow(?!edtools)|robotRules|publicPeru|overridden|can_fetch", re.I)


def _archivos(raiz: Path = REPO):
    for carpeta, hijas, nombres in os.walk(raiz):
        # Una carpeta oculta la deja una herramienta (Hypothesis guarda ahí las palabras del código); de las del repositorio, solo
        # ``.github`` lo es.
        hijas[:] = sorted(h for h in hijas if h not in _APARTE and (h[0] != "." or h == ".github"))
        for n in sorted(nombres):
            p = Path(carpeta, n)
            if p.suffix in _CODIGO and p.is_file():
                yield p.relative_to(raiz).as_posix(), p.read_text(encoding="utf-8", errors="replace")


def _lineas_que_tratan(texto: str) -> int:
    return sum(bool(_FUERA.search(x)) for x in texto.splitlines() if not x.lstrip().startswith(("#", "//", "*", "/*")))


@pytest.mark.proceso
def test_nadie_mas_trata_con_robots():
    hay = {f: q for f, texto in _archivos() if f.endswith(".py") and (q := _quien_trata(texto))}
    _compara(hay, {f"python/{f}": Counter({n: int(k) for n, k in (x.rsplit(":", 1) for x in q.split())})
                   for f, q in LEEN_ROBOTS.items()})


@pytest.mark.proceso
def test_nadie_mas_trata_con_robots_fuera_de_python():
    hay = {f: n for f, texto in _archivos() if not f.endswith(".py") and (n := _lineas_que_tratan(texto))}
    _compara({"": Counter(hay)}, {"": Counter(LEEN_ROBOTS_FUERA)})


@pytest.mark.parametrize("codigo", [
    "import urllib.robotparser",
    "from urllib import robotparser as rp",
    "def f(c, u):\n    return c.get(u + '/robots.txt')",
    "def f(r, u):\n    return r.can_fetch('*', u)",
    "class A:\n    def f(self, r, u):\n        return r.overridden(u)",
    "def f(e):\n    return e['status'] == 'robots-disallowed'",
    "def f(e):\n    return b'Disallow:' in e",
])
def test_la_lista_nota_una_revision_nueva(codigo):
    assert sum(_quien_trata(codigo).values()) == 1


@pytest.mark.parametrize("ruta", ["scripts/bajar.py", "n8n/tools/x.mjs", "n8n/build.mjs", "docs/x.sh", "collector/x.cmd",
                                  ".github/workflows/x.yml", "collector/instalar"])
def test_la_lista_mira_todo_el_repositorio(tmp_path, ruta):
    linea = "x = c.get(u + '/robots.txt')\n"
    for r in (ruta, f"node_modules/{ruta}", f"public/{ruta}", f"python/.hypothesis/{ruta}"):
        (tmp_path / r).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / r).write_text(linea, encoding="utf-8")
    hay = dict(_archivos(tmp_path))
    assert list(hay) == [ruta] and _lineas_que_tratan(hay[ruta]) == 1 and _quien_trata(hay[ruta])


def test_la_lista_no_cuenta_comentarios_mensajes_ni_quien_pide_con_la_regla():
    assert not _quien_trata("f = Fetcher(timeout=30, robots=True)") and _quien_trata("f = Fetcher(robots=mio)")
    assert not _quien_trata('"""robots.txt"""\n# robots.txt\ndef f():\n    """robots.txt"""\n    return "su robots.txt no deja"')
    assert not _lineas_que_tratan("# robots.txt\n  // Disallow: /\n")
