"""«Todas las fuentes que usa el sitio» (Metodología) de verdad las trae todas.

El 24 de diciembre de 2026 la página mostraba 19 fuentes y el sitio usaba 283: las de avisos, noticias, documentos,
escenarios, Memoria y cartografía solo estaban en el código y en ``docs/``. La lista de abajo se compara con lo que el
código pide (las direcciones escritas en él), con el registro publicado y con los datos, no con ella misma."""

import ast
import csv
import io
import json
import re
from collections import Counter
from urllib.parse import urlsplit

import pytest

from conftest import ROOT as PY
from enso import catalogo as C
from enso import freshness, registry

REPO = PY.parent
JS = REPO / "public" / "assets" / "js"

#: Servidores escritos en el código que no son una fuente del sitio, con el motivo.
NOT_SOURCES = {
    "creativecommons.org": "la licencia que se cita junto a un conjunto de datos",
    "github.com": "código propio y descargas de herramientas",
    "alertasviales.sutran.gob.pe": "enlace para anotar a mano en el tablero: no se le pide nada (su API responde 403)",
    "enso-peru.pages.dev": "el propio sitio", "pillb.github.io": "el propio sitio",
    "developers.cloudflare.com": "documentación del hosting",
    "www.w3.org": "espacio de nombres XML", "purl.org": "espacio de nombres XML", "search.yahoo.com": "espacio de nombres XML",
    "rssnamespace.org": "espacio de nombres XML", "schemas.openxmlformats.org": "espacio de nombres XML",
    "jsonfeed": "expresión regular de un formato", "cdn": "expresión regular del servidor de documentos de gob.pe",
    "wa.me": "botón para compartir", "medio.pe": "ejemplo", "cdn.www.gob.pe": "los PDF de gob.pe, cuya página sí está en la lista",
    "api.figshare.com": "donde se mira si salió otra versión de PISCOt, cuya página sí está en la lista",
    "cmr.earthdata.nasa.gov": "el índice donde se mira en qué versión viene IMERG, cuya página sí está en la lista",
    "files.minsa.gob.pe": "el archivo del SINADEF, cuya ficha en datos abiertos sí está en la lista",
}


def _literals(path):
    """Los textos del código, sin las docstrings (que citan direcciones que no se piden)."""
    tree = ast.parse(path.read_text(encoding="utf-8"))
    docs = {id(n.value) for n in ast.walk(tree) if isinstance(n, ast.Expr)}
    return [n.value for n in ast.walk(tree) if isinstance(n, ast.Constant) and isinstance(n.value, str) and id(n) not in docs]


def hosts_in_code() -> dict[str, str]:
    out: dict[str, str] = {}
    for f in sorted((PY / "enso").rglob("*.py")):
        if f.name != "catalogo.py":  # la lista no se prueba con ella misma
            for text in _literals(f):
                for h in re.findall(r"https?://([a-zA-Z0-9.-]+)", text):
                    out.setdefault(h, f.relative_to(PY).as_posix())
    return out


@pytest.fixture(scope="module")
def rows():
    return C.entries()


def _hosts(rows, *keys) -> set[str]:
    return {urlsplit(r[k]).netloc for r in rows for k in keys if r.get(k)}


def test_every_server_the_code_asks_for_data_is_in_the_list(rows):
    shown = _hosts(rows, "url", "data").union(*(r.get("mirrors", []) for r in rows))
    # Los servicios de la Memoria (API, búsquedas) son los de data/historico/fuentes.json, que la lista enlaza por su página.
    api = _hosts(json.loads(C.HISTORICO.read_text(encoding="utf-8"))["fuentes"], "url", "pagina", "url_robots")
    measured_only = {urlsplit(h[3]).netloc for h in registry._MEMORIA_HOSTS}  # el recolector del Perú solo mide si responden
    # Los puntos de los mapas viales se bajan, pero el sitio aún no los muestra: al mostrarlos, esta línea sale y entran en FIJAS.
    measured_only |= {urlsplit(u).netloc for e in registry._vias_entries() for u in (e.url, e.home)}
    code = hosts_in_code()
    assert len(code) > 80 and "news.google.com" in code, "el lector de direcciones dejó de encontrarlas"
    missing = {h: f for h, f in code.items() if h not in shown | api | measured_only | set(NOT_SOURCES)}
    assert not missing, ("el código pide datos a estos servidores y Metodología no los muestra: agregarlos en enso/catalogo.py "
                         f"(FIJAS) o, si no son una fuente, en NOT_SOURCES con el motivo: {missing}")


def test_every_source_the_registry_reads_is_in_the_list(rows):
    ids = {r["id"] for r in rows}
    reg = json.loads((REPO / "registry" / "sources.json").read_text(encoding="utf-8"))["sources"]
    read = {s["id"].removeprefix("news-") for s in reg if s.get("parser")}
    assert len(read) > 180
    assert read <= ids, sorted(read - ids)
    # y lo que solo se archiva o se mide no se presenta como fuente del sitio
    assert not {s["id"] for s in reg if not s.get("parser")} & ids


def test_every_past_disaster_source_and_every_cited_study_is_in_the_list(rows):
    ids, urls = {r["id"] for r in rows}, {r["url"] for r in rows}
    memoria = json.loads(C.HISTORICO.read_text(encoding="utf-8"))["fuentes"]
    assert {f"memoria-{f['id']}" for f in memoria} <= ids
    refs = (JS / "historico-evidencia.js").read_text(encoding="utf-8").split("export const REFERENCES", 1)[1].split("];", 1)[0]
    cited = set(re.findall(r"'(https?://[^']+)'", refs))
    assert len(cited) >= 8 and cited <= urls, cited - urls


def _row_problem(r) -> str:
    empty = [k for k in ("name", "institution", "use", "license") if not r[k]]
    if empty:
        return f"sin {empty}"
    if r["group"] not in {g[0] for g in C.GROUPS} or not set(r["views"]) <= set(C.VIEWS):
        return "grupo o pestaña desconocida"
    if "github.com/PillB" in r["url"]:
        return "enlaza al repositorio (el sitio en Cloudflare no lo hace)"
    return "" if r["url"].startswith("http") or r["id"] == "memoria-curado" else "sin enlace"


def test_rows_are_complete_and_unique(rows):
    assert [i for i, n in Counter(r["id"] for r in rows).items() if n > 1] == []
    assert {r["id"]: _row_problem(r) for r in rows if _row_problem(r)} == {}


def test_the_views_of_each_index_are_the_ones_that_show_it():
    """Contra la vigencia por vista (``freshness.VIEWS``), que arma el recuadro «¿Qué tan reciente es cada dato?»."""
    from enso.observatory import SOURCES

    assert {s.id for s in SOURCES} == set(C.SOURCE_USE)
    dash = {"weekly": "cpc-wksst", "enfen": "enfen-comunicados", "noaa": "cpc-ensodisc", "icen": "igp-icen", "roni": "cpc-roni",
            "oni": "cpc-oni", "nino12": "psl-ersst6-nino12", "nino34": "psl-ersst6-nino34", "wpac850": "cpc-wpac850",
            "cpac850_anom": "cpc-cpac850", "epac850_anom": "cpc-epac850", "heat_180w100w": "cpc-heat",
            "nino12_oisst": "cpc-sstoi", "d20_coastal": "cpc-godas-d20", "soi_troup": "cpc-tahiti"}
    for view, items in freshness.VIEWS.items():
        for sid in {dash[i] for i in items if i in dash}:
            assert view in C.SOURCE_USE[sid][1], f"{sid} se ve en «{C.VIEWS[view]}» y la lista no lo dice"


def test_view_names_are_the_ones_of_the_menu():
    nav = re.search(r"const NAV = \[(.*?)\];", (JS / "sitio.js").read_text(encoding="utf-8"), re.S).group(1)
    names = {r: n for r, n in re.findall(r"\['([^']*)', '([^']*)', '[^']*'\]", nav)}
    # El Tablero es otra página: su nombre lo pone ``tabTablero``, no NAV.
    names["tablero"] = re.search(r"tabTablero = .*<span>([^<]+)</span></a>", (JS / "sitio.js").read_text(encoding="utf-8")).group(1)
    assert C.VIEWS == {k: names[k] for k in C.VIEWS}


def _short(institution: str) -> str:
    """«MTC, centro de emergencias» y «NOAA / NCEP» → «MTC» y «NOAA»."""
    return re.split(r"[,/]", institution)[0].strip()


def test_the_tablero_filter_lists_every_institution_it_reads(rows):
    """Contra los lectores del Tablero. Los titulares son las Noticias del sitio, y lo que se anota a mano no se lee."""
    from enso.tablero import externo

    read = {_short(f.institucion) for f, _ in externo.LECTORES if f.clase != "manual" and f.id not in ("titulares", "declaraciones")}
    assert len(read) >= 7
    assert read <= {_short(r["institution"]) for r in rows if "tablero" in r["views"]}


def test_no_source_of_the_tablero_is_left_out_of_its_filter(rows):
    shown = {r["id"] for r in rows if "tablero" in r["views"]}
    assert {r["id"] for r in rows if "tablero estratégico" in r["use"]} <= shown
    assert {"openstreetmap", "noaa-goes19-lluvia", "senamhi-geoserver-tablero"} <= shown


def test_the_bulletin_lists_its_own_sources_and_no_other(rows):
    """El Boletín cuenta lluvias, huaicos, inundaciones, oleaje y ríos: ni sismos, ni volcanes, ni focos de calor."""
    bol = {r["id"] for r in rows if "boletin" in r["views"]}
    assert {"enfen-comunicados", "enfen-informes", "cpc-ensodisc", "cenepred-sigrid-escenarios", "senamhi-lluvias",
            "senamhi-quebradas", "senamhi-hidrologicos", "senamhi-idesep-avisos", "indeci-coen", "dhn-avisos"} <= bol
    assert not bol & {"usgs-sismos", "igp-cenvul-alertas", "firms-focos", "ptwc-mensajes", "rpp", "cpc-oni"}


def test_metodologia_says_every_time_the_publication_is_scheduled():
    """La página decía solo «23:37» cuando el flujo ya corría también a mediodía. Las horas salen de los ``cron`` (UTC)."""
    flow = (REPO / ".github" / "workflows" / "observatory.yml").read_text(encoding="utf-8")
    crons = re.findall(r"- cron: '(\d+) (\d+) \* \* \*'", flow)
    assert crons
    page = (JS / "app.js").read_text(encoding="utf-8").split("VIEWS.metodologia = {", 1)[1].split("</ol>", 1)[0]
    lima = [f"{(int(h) - 5) % 24:02d}:{int(m):02d}" for m, h in crons]
    assert [t for t in lima if t not in page] == []


HEALTH = [{"id": "cpc-oni", "status": "ok", "channel": "direct", "retrievedAt": "2026-12-24T12:00:00Z"},
          {"id": "cpc-roni", "status": "ok", "channel": "relay-n8n", "retrievedAt": "2026-12-24T12:00:00Z",
           "archivedAt": "2026-12-23T03:50:00Z"},
          {"id": "enfen-comunicados", "status": "ok", "channel": "previous-publication"},
          {"id": "cpc-heat", "status": "archive", "channel": "archive"}, {"id": "cpc-soi", "status": "carried"},
          {"id": "igp-icen", "status": "failed", "channel": ""}]
FEEDS = [{"id": "rpp", "ok": True, "active": True, "checkedAt": "2026-12-24T12:01:29Z", "latest": "2026-12-24T11:00:00Z"},
         {"id": "ciifen", "ok": True, "active": False, "checkedAt": "2026-12-24T12:01:29Z", "latest": "2026-08-24T16:40:55Z"},
         {"id": "indeci-coen", "ok": True, "active": True, "channel": "relay-peru", "copyAt": "2026-12-24T02:01:01Z",
          "checkedAt": "2026-12-24T12:01:29Z"},
         {"id": "radio-nacional", "ok": False, "active": False, "checkedAt": "2026-12-24T02:13:27Z", "error": "HTTP 429"},
         {"id": "pachamama-radio", "ok": False, "active": False, "skipped": "robots"}]


def test_a_copy_or_a_kept_value_is_never_shown_as_a_live_answer():
    by = {r["id"]: r for r in C.build(HEALTH, ({"feeds": FEEDS}, {}), {})["sources"]}
    want = {"cpc-oni": "ok", "cpc-roni": "copy", "enfen-comunicados": "kept", "cpc-heat": "copy", "cpc-soi": "kept",
            "igp-icen": "down", "rpp": "ok", "ciifen": "quiet", "indeci-coen": "copy", "radio-nacional": "down",
            "pachamama-radio": "skip"}
    assert {k: by[k].get("state") for k in want} == want
    assert by["cpc-roni"]["retrievedAt"].startswith("2026-12-23"), "la fecha es la de la copia"
    assert by["indeci-coen"]["retrievedAt"].startswith("2026-12-24T02"), "la fecha es la de la copia"
    assert "retrievedAt" not in by["radio-nacional"], "lo que no respondió no se obtuvo"
    assert "state" not in by["natural-earth"] and "state" not in by["gestion"], "lo que nadie midió no lleva estado"


def _feed_states(feeds, **doc):
    return {r["id"]: r for r in C.build([], ({"feeds": feeds, **doc}, {}), {})["sources"]}


def test_a_feed_nobody_asked_is_not_shown_as_an_outage():
    base = {"ok": False, "active": False, "checkedAt": "2026-12-24T12:01:29Z"}
    by = _feed_states([{**base, "id": "rpp", "skipped": "reader-unknown"}, {**base, "id": "ciifen", "omitted": "deadline"},
                       {**base, "id": "radio-nacional", "error": "omitido: se agotó el tiempo"},
                       {**base, "id": "indeci-coen", "omitted": "host", "error": "omitido: el servidor no respondió"}])
    assert [by[i]["state"] for i in ("rpp", "ciifen", "radio-nacional")] == ["unasked"] * 3
    assert by["indeci-coen"]["state"] == "down", "su servidor sí falló en esta corrida"


@pytest.mark.parametrize("mark,doc", [({"carried": True}, {}), ({}, {"carriedFrom": "2026-12-23T12:30:00Z"})])
def test_a_reading_from_an_earlier_run_says_so(mark, doc):
    """El feed que se lee una vez al día (``carried``) y la corrida que no pudo leer noticias (``carriedFrom``)."""
    by = _feed_states([{**f, **mark} for f in FEEDS], **doc)
    assert by["rpp"]["state"] == by["ciifen"]["state"] == "earlier"
    assert by["rpp"]["retrievedAt"] == "2026-12-24T12:01:29Z", "la fecha es la de esa lectura"
    assert by["indeci-coen"]["state"] == "copy" and by["pachamama-radio"]["state"] == "skip"
    assert by["radio-nacional"]["state"] == "down" and by["radio-nacional"]["askedAt"] == "2026-12-24T02:13:27Z"


def test_documents_say_which_one_was_read():
    off = {"enfen": {"informe": {"number": 22, "retrievedAt": "2026-12-24T12:01:40Z"}}}
    bs = {"bulletins": [{"number": 51, "year": 2026, "issued": "2026-12-20"}, {"number": 50, "year": 2026}]}
    by = {r["id"]: r for r in C.build([], None, off, bs, {"scenario": {"id": "104", "from": "2026-12", "until": "2027-02"}})["sources"]}
    assert by["enfen-informes"]["read"] == "Informe N° 22"
    assert by["imarpe-repositorio-bsobp"]["read"] == "Boletín N° 51-2026"
    assert "104" in by["cenepred-sigrid-escenarios"]["read"]


class _Log:
    def __init__(self):
        self.codes = []

    def add(self, sev, src, stage, code, msg):
        self.codes.append((sev, code))


def test_the_list_is_published_as_json_and_csv_and_never_stops_the_publication(tmp_path):
    (tmp_path / "csv").mkdir()
    out, log = {}, _Log()
    C.publish(tmp_path, out.__setitem__, log, HEALTH, ({"feeds": FEEDS}, {}), {})
    doc = out["catalogo-fuentes.json"]
    table = list(csv.DictReader(io.StringIO((tmp_path / C.CSV_FILE).read_text(encoding="utf-8"))))
    assert doc["total"] == len(doc["sources"]) == len(table) == sum(g["count"] for g in doc["groups"])
    assert not log.codes
    bad = {}
    C.publish(tmp_path, bad.__setitem__, log, [{"sin": "id"}], None, {})
    assert bad == {} and log.codes == [("error", "catalogo-exception")]
