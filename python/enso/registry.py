"""Registro único de fuentes: qué se descarga, cómo y por qué canal.

Es la fuente de verdad que leen el pipeline (GitHub Actions), el recolector
del Perú (``servidor-peru``) y el flujo de n8n. Se genera con
``python -m tools.build_registry`` en ``registry/sources.json`` a partir de:

* los feeds de noticias (``news.FEEDS``), las fuentes oficiales
  (``observatory.SOURCES``) y las páginas que se recolectan desde el Perú;
* las mediciones de alcance (``registry/reachability.json``): desde dónde
  responde cada URL, por red: los ejecutores de GitHub Actions, el servidor de
  n8n (ambos en EE. UU.) y el servidor del Perú.

Regla de canales, por URL: una URL va por ``peru-server`` si y solo si está
geobloqueada (no responde desde ninguna red de EE. UU. y sí desde el Perú, o
no responde desde EE. UU. por bloqueo y aún no hay medición desde el Perú).
Las demás van por ``actions`` (la actualización diaria) y ``n8n`` (canal
alternativo); si una de las dos redes se midió y no responde mientras la otra
sí, solo por la que responde (p. ej. un servidor que corta a n8n en AWS y
atiende a Actions). ``by_url`` guarda el estado y los canales de cada URL (la
principal y sus réplicas) y ``channels`` es la unión: el portal del ENFEN no
resuelve desde Azure ni desde AWS y se pide desde el Perú, mientras que su
réplica en la DHN responde a Actions. ``geoblocked`` es verdadero si alguna URL
de la fuente necesita el servidor del Perú. Por red cuenta la medición más
reciente que respondió; en la de Actions, la de la sonda semanal
(``github-actions``) si la hay, y una medición de más de ``STALE_DAYS`` no
cuenta si su red tiene otra más reciente. Una fuente con ``n8n: false`` no va
nunca por n8n (ver sus ``notes``).

Método de acceso, de lo más simple a lo más complejo (``tier``):
  1 ``api`` / ``feed`` / ``download`` — interfaz, feed o archivo publicado;
  2 ``html`` — página HTML leída con expresiones regulares;
  3 ``hidden-api`` — el JSON que la propia página consulta (wp-json, ArcGIS…);
  4 ``browser`` — navegador sin pantalla (Playwright), solo si no hay otra vía;
  5 ``hosted`` — servicio externo de rastreo (Firecrawl…), último recurso.
Nunca se evaden CAPTCHAs ni verificaciones antirobots: una fuente así se
marca ``challenge`` y se lee desde el Perú, si allí responde, o de otra fuente.
Si el robots.txt del servidor prohíbe la ruta, la fuente queda sin canales
(``robots-disallowed``) hasta que la institución lo permita o publique otra vía.
Excepción, decidida el 21 de octubre de 2026: los feeds de noticias (Google
Noticias, Noticias ONU, Sin Rodeos; ``READER_HOSTS``) se leen como lo hace un
lector de feeds, solo desde Actions y como mucho una vez al día
(``by_url[url]["reader"]``, ``READER_MIN_HOURS``); robots.txt sigue rigiendo
todo lo demás, otros feeds incluidos, y el rastreo.
``by_url[url]["robots"]`` dice lo que se sabe de su robots.txt: ``allowed``
(alguien lo leyó y permite la ruta, o no existe), ``disallowed`` o ``unknown``
(nadie pudo leerlo: n8n y el pipeline lo leen antes de pedirla). Si
una medición no pudo leerlo, vale la última lectura de esa red que permitía la
ruta, hasta ``STALE_DAYS`` (``robots_read``; RFC 9309 §2.4), y un robots.txt en
contra que nadie volvió a leer en ``STALE_DAYS`` deja de contar.
Excepción, decidida el 26 de octubre de 2026: en los servidores de entidades
públicas del Perú (``.gob.pe``, ``.mil.pe``: ``reach.public_peru``) robots.txt
no decide qué se pide (``robots`` es ``allowed``, salvo que en lugar del
robots.txt llegue una verificación antirobots); su ``Crawl-delay`` se respeta.
``by_url[url]["hop"]``: el destino de una redirección que la medición no siguió
porque su robots.txt no respondió; quien pida la URL lee el robots.txt de ese
destino, no solo el de la URL (n8n lo lee en vez del de la URL), y ``robots``
no queda ``allowed`` (ninguna lectura de la URL cubre la de su destino). De lo
medido desde el Perú no se guarda un destino que solo existe en esa red (T167).
Cuenta la más reciente de hasta ``STALE_DAYS``, si después nadie alcanzó la URL.

El registro no guarda la hora, el tiempo ni el tamaño de cada medición (siguen
en ``reachability.json``): solo cambia cuando cambia el alcance.
"""

from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Optional
from urllib.parse import urlencode, urlparse

from . import candidatas
from .reach import public_peru

SCHEMA = "enso-source-registry/1"
REACH_SCHEMA = "enso-reachability/2"  # /2: mediciones por red y punto de medición
ROOT = Path(__file__).resolve().parents[2]
REGISTRY = ROOT / "registry" / "sources.json"
REACHABILITY = ROOT / "registry" / "reachability.json"

METHODS = {"api": 1, "feed": 1, "download": 1, "html": 2, "hidden-api": 3, "browser": 4, "hosted": 5}
EXPECT = {"rss", "html", "pdf", "json", "text", "csv", "zip"}
CHANNELS = ("actions", "n8n", "peru-server")
#: Clases de resultado de una medición (el mismo clasificador en Actions, n8n y el Perú).
CLASSES = {"ok", "http-403", "http-4xx", "http-5xx", "timeout", "connect", "dns", "tls", "challenge", "empty", "robots"}
#: Clases que, desde EE. UU., indican bloqueo y no caída (el servidor existe pero no atiende a la nube).
BLOCK_CLASSES = {"http-403", "timeout", "connect", "challenge", "dns"}
#: Un feed de noticias que su robots.txt no permite se pide como un lector de feeds: solo desde Actions y
#: no antes de estas horas desde la última lectura buena (decisión del 21 de octubre de 2026).
READER_MIN_HOURS = 20
READER_CHANNELS = ["actions"]
#: Los servicios de esa decisión. Otro feed que su robots.txt no permite queda sin canales, como toda fuente:
#: la excepción no crece sola cuando la sonda semanal encuentra un robots.txt nuevo en contra.
READER_HOSTS = frozenset({"news.google.com", "news.un.org", "sinrodeoscajamarca.com"})
#: Lo que se sabe del robots.txt de cada URL (``by_url[url]["robots"]``).
ROBOTS = ("allowed", "disallowed", "unknown")
#: Una medición de más de estos días no cuenta si su red tiene otra más reciente: un punto de medición que dejó de
#: medir (n8n-actions-azure, una prueba desde otra nube) no fija el estado para siempre.
STALE_DAYS = 45


@dataclass
class Entry:
    id: str
    group: str  # institución o medio (slug)
    name: str
    institution: str
    url: str  # exactamente lo que pide el pipeline (el recolector empareja por URL)
    expect: str  # rss | html | pdf | json | text | csv
    method: str  # ver METHODS
    kind: str  # feed | dataset | page | document-list | scraper
    home: str = ""  # página para personas (el enlace «fuente en vivo»)
    alt_urls: list[str] = field(default_factory=list)
    alt_expect: list[str] = field(default_factory=list)  # lo que devuelve cada URL de alt_urls, en el mismo orden
    hazards: list[str] = field(default_factory=list)
    interval_minutes: int = 1440
    parser: str = ""  # «módulo:función» que interpreta la respuesta (en Actions)
    scraper: Optional[str] = None  # «módulo:función» para recorridos de varios pasos
    needs_browser: bool = False
    #: Documentos enlazados desde un listado: {"pattern": regex, "max": n}; con "template" (p. ej.
    #: ".../{1}_tabla.zip"), el enlace se arma con el primer grupo del patrón, y con "order": "desc" se toman primero
    #: los de número mayor (n8n: nodo «Segunda pasada»; servidor del Perú: ``peru_collector.follow_links``).
    follow: Optional[dict] = None
    department: Optional[str] = None
    archive: bool = True  # se publica la copia descargada como respaldo
    notes: str = ""
    reader: bool = False  # feed de noticias: si robots.txt lo prohíbe, se lee como un lector de feeds
    #: Canales a los que se limita la fuente. Una fuente con lector propio en el pipeline (``Source.fetch``, como
    #: GODAS: pide por rangos archivos GRIB mensuales) solo se lee desde Actions; n8n copiaría un listado inútil.
    only_channels: Optional[list[str]] = None
    n8n: bool = True  # False: n8n no la pide nunca (el motivo va en notes)
    #: Crawl-delay conocido del servidor (s): va en ``by_url`` para que n8n espere entre pedidos aunque no lea su
    #: robots.txt (``n8n/lib/robots.js#pacing``; los enlaces de ``follow`` heredan el de su página).
    crawl_delay: Optional[float] = None


def _slug(text: str) -> str:
    import unicodedata

    text = "".join(c for c in unicodedata.normalize("NFKD", text) if not unicodedata.combining(c))
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")[:40]


def _feed_home(f, host: str) -> str:
    """La página para personas de un feed: la suya (``Feed.home``) o la portada de su servidor."""
    return f.home or f"https://{host}/"


def _feed_entries() -> list[Entry]:
    from . import news

    out = []
    for f in news.FEEDS:
        host = urlparse(f.url).netloc
        expect, method = ADAPTER_KIND.get(f.adapter, ("rss", "feed"))
        parser = "enso.feedparse:parse" if f.adapter in ("feed", "gobpe") else "enso.hazardparse:parse"
        out.append(Entry(
            id=f"news-{f.id}", group=_slug(f.name.split("·")[0]) or host, name=f.name,
            institution=f.name.split("·")[0].strip(), url=f.url, expect=expect,
            # La otra copia del mismo aviso (``news.Feed.alt``): los recolectores también la miden y la llevan.
            alt_urls=list(f.alt), alt_expect=[expect for _ in f.alt],
            method=method, kind="feed", home=_feed_home(f, host),
            hazards=list(f.covers) or (["enso"] if f.scope == "general" else []), interval_minutes=1440,
            parser=parser + (f" (adapter={f.adapter})" if f.adapter != "feed" else ""), department=f.department,
            notes=f"tipo de medio: {f.kind}; alcance: {f.scope}",
            reader=f.adapter == "feed" and not f.covers and host in READER_HOSTS))
    return out


#: Qué devuelve cada lector de ``news`` (``expect``) y cómo se accede (``method``).
ADAPTER_KIND = {"feed": ("rss", "feed"), "indeci-coen": ("rss", "feed"), "gobpe": ("html", "html"),
                "dhn": ("html", "html"), "dhn-avisos": ("html", "html"), "cenvul": ("html", "html"), "telegram": ("html", "html"),
                "geojson": ("json", "api"), "arcgis": ("json", "api"), "ptwc-text": ("text", "download"),
                "firms": ("csv", "download")}


def _kind_of(url: str) -> tuple[str, str]:
    """Qué devuelve la URL (``expect``) y cómo se lee (``method``), según su forma."""
    path = urlparse(url).path.lower()
    if "wp-json" in url:
        return "json", "api"
    if path.endswith((".txt", ".for", ".data", ".ascii", ".indices")) or re.search(r"/indices/[a-z0-9]+$", path):
        return "text", "download"
    if path.endswith(".pdf"):
        return "pdf", "download"
    if path.endswith(".csv"):
        return "csv", "download"
    return "html", "html"


def _source_entries() -> list[Entry]:
    from .observatory import SOURCES

    out = []
    for s in SOURCES:
        url = s.urls[0]
        expect, method = _kind_of(url)
        follow = None
        if s.id == "enfen-comunicados":
            follow = {"pattern": r"https?://[^\"'\s]+\.pdf", "max": 8}
        out.append(Entry(
            id=s.id, group=_slug(s.institution.split("/")[0]), name=s.product, institution=s.institution,
            url=url, alt_urls=list(s.urls[1:]), alt_expect=[_kind_of(u)[0] for u in s.urls[1:]],
            expect=expect, method=method, kind="dataset",
            home=s.docs or url, hazards=["enso"], interval_minutes=1440, parser=f"enso.observatory:{s.id}",
            follow=follow, only_channels=["actions"] if s.fetch else None))
    return out


#: Páginas del recolector del Perú que el pipeline ya lee: lector, peligros y para qué.
_COLLECTOR_READERS = {
    "https://www.senamhi.gob.pe/?p=aviso-meteorologico": (
        "enso.senamhi_avisos:parse", ["lluvias"],
        "se archiva desde el Perú; da el nivel (amarillo, naranja o rojo) y el inicio y fin a los avisos "
        "meteorológicos del SENAMHI que llegan por Telegram y por el COEN (copia de hasta 7 días)"),
    "https://servicios.senamhi.gob.pe/api/risks/weather-warnings": (
        "enso.senamhi_api:from_relay", ["lluvias"],
        "se archiva desde el Perú; la lista de avisos meteorológicos vigentes del SENAMHI con su nivel, inicio y fin"),
}


def _report_entries() -> list[Entry]:
    """Los documentos del ENFEN que lee ``enso.reports`` (el listado de informes técnicos y su réplica en la DHN) y
    las búsquedas del repositorio del IMARPE (``feeds.imarpe_repo``): así la sonda mide su alcance y lee su robots.txt,
    y el pipeline sabe por dónde pedirlas."""
    from . import reports
    from .feeds import gobpe_enfen as gob
    from .feeds import imarpe_bsobp as bsobp
    from .feeds import imarpe_repo as repo

    return [
        Entry(id="enfen-informes", group="enfen", name="Informes técnicos del ENFEN (listado)", institution="ENFEN",
              url=reports.INFORMES_PAGE, alt_urls=[reports.DHN_INFORMES_PAGE], alt_expect=["html"], expect="html",
              method="html", kind="document-list", home=reports.INFORMES_PAGE, hazards=["enso"],
              parser="enso.reports:informe_entries (réplica de la DHN: dhn_entries)"),
        Entry(id="gobpe-senamhi-enfen", group="senamhi",
              name="gob.pe: comunicados e informes técnicos del ENFEN que publica el SENAMHI", institution="SENAMHI",
              url=gob.LISTING_URL, expect="rss", method="feed", kind="document-list",
              home="https://www.gob.pe/institucion/senamhi/colecciones/1308-comunicados-enfen", hazards=["enso"],
              parser="enso.feeds.gobpe_enfen:parse_listing",
              notes="el PDF de cada ítem está en cdn.www.gob.pe (robots.txt solo prohíbe /admin/); ruta directa "
                    "desde Actions cuando la DHN pide verificación humana"),
        Entry(id="imarpe-repositorio-enfen", group="imarpe",
              name="Repositorio del IMARPE: comunicados e informes técnicos del ENFEN", institution="IMARPE",
              url=repo.listing_urls()[0], alt_urls=repo.listing_urls()[1:], alt_expect=["json"],
              expect="json", method="api", kind="document-list", home=repo.BASE, hazards=["enso"],
              parser="enso.feeds.imarpe_repo:communiques (y informes)", n8n=False,
              notes=_REPO_NO_N8N),
        Entry(id="imarpe-repositorio-bsobp", group="imarpe",
              name="Repositorio del IMARPE: boletín semanal oceanográfico (BS-OBP)", institution="IMARPE",
              url=repo.search_url(bsobp.QUERY, bsobp.LIST_SIZE), expect="json", method="api", kind="document-list",
              home=repo.BASE, hazards=["enso"], parser="enso.feeds.imarpe_bsobp:acquire", n8n=False,
              notes=_REPO_NO_N8N),
    ]


def _escenario_entries() -> list[Entry]:
    """La lista de escenarios de riesgo por lluvias del SIGRID (CENEPRED) y, por su regla ``follow``, el ZIP con la
    tabla por distrito de los de número más alto: la actualización diaria la pide directo y usa las copias de n8n y
    del Perú si el SIGRID no le responde (``enso.cenepred_escenario``)."""
    from . import cenepred_escenario as CE

    return [Entry(id="cenepred-sigrid-escenarios", group="cenepred",
                  name="SIGRID: escenarios de riesgo por lluvias, pronóstico trimestral (lista y tablas por distrito)",
                  institution="CENEPRED", url=CE.LIST_URL, expect="json", method="hidden-api", kind="document-list",
                  home=CE.PAGE, hazards=["lluvias", "huaico", "inundacion"], parser="enso.cenepred_escenario:acquire",
                  follow=dict(CE.FOLLOW), crawl_delay=CE.CRAWL_DELAY_S,
                  notes="la tabla de cada escenario es un ZIP con dos libros de Excel; robots.txt prohíbe "
                        "/sigridv3/storage/ y se pide igual por ser una entidad pública del Perú, con su Crawl-delay")]


#: Daños por emergencia (EDAN) en la capa del INDECI, sumados por su servidor desde el 1 de junio de 2026: cuántas hay, la fecha
#: de la última y sus totales. La copia de noviembre no traía daños después de mayo: esto dice si volvió a estar al día.
_SINPAD_CAPA = "https://geosinpad.indeci.gob.pe/indeci/rest/services/Emergencias/EMERGENCIAS_SINPAD/MapServer/0"
_SINPAD_SUMAS = [("count", "IDE_SINPAD", "n"), ("max", "FECHA", "ultima"),
                 *(("sum", c, c.lower()) for c in ("SFALLE", "SDESA", "SLESI", "SDAMNI", "SAFECTA"))]
SINPAD_DANOS = f"{_SINPAD_CAPA}/query?" + urlencode({
    "where": "FECHA >= timestamp '2026-06-01 00:00:00'", "f": "json",
    "outStatistics": json.dumps([{"statisticType": t, "onStatisticField": c, "outStatisticFieldName": n}
                                 for t, c, n in _SINPAD_SUMAS], separators=(",", ":"))})


def _sinpad_entries() -> list[Entry]:
    """El servidor no responde fuera del Perú. El recolector de allá la mide en su corrida siguiente y, cuando el sondeo del
    lunes confirma que está geobloqueada, la baja cada noche."""
    return [Entry(id="indeci-sinpad-danos", group="indeci-sinpad", name="SINPAD: daños de las emergencias desde junio de 2026",
                  institution="INDECI", url=SINPAD_DANOS, expect="json", method="api", kind="dataset", home=_SINPAD_CAPA,
                  notes="para saber si la capa está al día antes de usarla en el tablero; aún sin intérprete en el pipeline")]


def _vias_entries() -> list[Entry]:
    """Los puntos de los mapas viales de Provías Nacional y del MTC. Sus servidores no responden fuera del Perú: como el SINPAD, los
    mide el recolector de allá y, cuando el sondeo lo confirma, los baja cada noche sin que haya que actualizar ese equipo."""
    from . import vias_puntos as V

    return [Entry(id=id_, group="vias", name=name, institution=inst, url=url, expect="json", method="hidden-api", kind="dataset",
                  home=V.PAGINAS[url], notes=f"{notes}; la lee enso.vias_puntos, aún sin mostrarse en el tablero")
            for id_, inst, name, url, notes in (
                ("provias-emergencias-viales", "Provías Nacional", "Emergencias en las vías nacionales: lugar, kilómetro y estado del paso",
                 V.PROVIAS, "la lista que carga su mapa; no trae el código de la vía"),
                ("mtc-eventos-viales", "MTC", "Eventos en las vías: lugar y estado", V.MTC,
                 "la lista que carga su mapa; no trae fecha ni vía, y el detalle de cada evento no se pide porque trae nombres y correos"))]


def _clinicas_entries() -> list[Entry]:
    """Los recursos de salud que publica SUSALUD, con las camas de cada clínica. Su portal no responde fuera del Perú: igual que los mapas viales, lo
    mide el recolector de allá y, cuando el sondeo lo confirma, lo baja cada noche sin que haya que actualizar ese equipo."""
    from .tablero import ext_clinicas as C

    return [Entry(id=f"susalud-recursos-{anio}", group="susalud", name=f"Recursos de salud por establecimiento, {anio}: consultorios, camas y personal",
                  institution="SUSALUD", url=url, expect="html", method="html", kind="document-list", home=url, follow=dict(C.SIGUE),
                  notes="una página por año y un archivo por mes: se toma el último, y lo lee enso.tablero.ext_clinicas")
            for anio, url in C.PAGINAS.items()]


#: Servidores con archivos de desastres pasados (pestaña «Memoria de desastres») que no responden fuera del Perú:
#: se registran sin intérprete ni copia publicada para que el recolector del Perú los mida (``probe_targets``) y se
#: sepa a cuáles conviene escribirles un script de cosecha (``tools/build_historico.py``). Se quitan cuando exista.
#: El 31 de diciembre de 2026 cambiaron cuatro direcciones que ya no servían: el portal anterior del INDECI, el catálogo de la BNP, el SPIJ
#: y Reconstrucción con Cambios (cerrada; sus publicaciones siguen en gob.pe). El repositorio de la BNP salió: su nombre no existe y no se
#: halló otro. La BVPAD tampoco existe hoy, y se sigue midiendo porque gob.pe todavía la ofrece.
_MEMORIA_HOSTS = (
    ("archive", "Internet Archive", "Wayback Machine: índice de notas de 1997-98",
     "https://web.archive.org/cdx/search/cdx?url=elcomercio.com.pe/*&from=1997&to=1998&limit=5&output=json", "json"),
    ("commoncrawl", "Common Crawl", "Common Crawl: índice de colecciones", "https://index.commoncrawl.org/collinfo.json",
     "json"),
    ("bnp", "BNP", "Biblioteca digital de la BNP", "https://bibliotecadigital.bnp.gob.pe/", "html"),
    ("bnp", "BNP", "Catálogo de la BNP", "https://www.bnp.gob.pe/colecciones/catalogo/", "html"),
    ("indeci", "INDECI", "INDECI: compendios estadísticos e informes de emergencia desde 2003",
     "https://portal.indeci.gob.pe/direccion-politicas-y-planes/compendios-estadisticos/edicion-multimedia-de-compendios-estadisticos/2003-2/",
     "html"),
    ("indeci", "INDECI", "Biblioteca virtual de prevención y atención de desastres (BVPAD)",
     "https://bvpad.indeci.gob.pe/", "html"),
    ("ana", "ANA", "Repositorio de la ANA", "https://repositorio.ana.gob.pe/", "html"),
    ("senamhi", "SENAMHI", "Repositorio del SENAMHI", "https://repositorio.senamhi.gob.pe/", "html"),
    ("minjus", "MINJUS", "SPIJ: decretos de emergencia 2000-2012", "https://spijweb.minjus.gob.pe/", "html"),
    ("contraloria", "Contraloría", "Contraloría: informes de control de la reconstrucción",
     "https://apps.contraloria.gob.pe/", "html"),
    ("arcc", "ARCC", "Reconstrucción con Cambios: informes y publicaciones",
     "https://www.gob.pe/institucion/rcc/informes-publicaciones", "html"),
    ("midagri", "MIDAGRI", "SIEA: daños agrarios por evento", "https://siea.midagri.gob.pe/portal/", "html"),
    ("irtp", "IRTP", "TV Perú: notas", "https://www.tvperu.gob.pe/", "html"),
    ("irtp", "IRTP", "Radio Nacional: notas", "https://www.radionacional.gob.pe/", "html"),
    ("pucp", "PUCP", "Tesis PUCP (prensa de 1925, 1983 y 1998)", "https://tesis.pucp.edu.pe/", "html"),
    ("unsa", "UNSA", "Repositorio de la UNSA", "https://repositorio.unsa.edu.pe/", "html"),
)


def _memoria_entries() -> list[Entry]:
    """Los servidores de ``_MEMORIA_HOSTS``: sin intérprete (el pipeline no los lee) ni copia publicada, ni por n8n."""
    return [Entry(id=f"memoria-{group}-{_slug(urlparse(url).netloc + urlparse(url).path)}", group=group, name=name,
                  institution=inst, url=url, expect=expect, method="api" if expect == "json" else "html",
                  kind="dataset" if expect == "json" else "page", home=url, hazards=[], archive=False, n8n=False,
                  notes="solo se mide desde el Perú, para la memoria de desastres; se quita cuando haya "
                        "script de cosecha (tools/build_historico.py)")
            for group, inst, name, url, expect in _MEMORIA_HOSTS]


#: Por qué n8n no pide las búsquedas del repositorio del IMARPE.
_REPO_NO_N8N = ("n8n no la pide: el servidor no envía el intermedio de Sectigo y n8n no verifica su certificado "
                "sin NODE_EXTRA_CA_CERTS (python/enso/data/ca-intermedios.pem)")


def _collector_entries(known: set[str]) -> list[Entry]:
    """Páginas que el recolector del Perú ya baja: casi todas solo se archivan; las de ``_COLLECTOR_READERS``
    ya las lee el pipeline."""
    try:
        from tools import peru_collector
    except ImportError:
        return []
    out = []
    ids: set[str] = set()
    for group, urls in peru_collector.SOURCES.items():
        for url in urls:
            if url in known:
                continue
            p = urlparse(url)
            name = (p.path.strip("/") or p.netloc) + (f"?{p.query}" if p.query else "")
            expect = getattr(peru_collector, "EXPECT", {}).get(url, "html")  # JSON y XML de servicios GIS
            sid = f"{group}-{_slug(name) or 'portada'}"
            if sid in ids:  # dos pedidos al mismo servicio solo difieren después de los 40 caracteres del slug
                sid += "-" + hashlib.sha1(url.encode()).hexdigest()[:6]
            ids.add(sid)
            parser, hazards, notes = _COLLECTOR_READERS.get(
                url, (None, [], "se archiva desde el Perú; aún sin intérprete en el pipeline"))
            out.append(Entry(
                id=sid, group=group, name=f"{group.upper()}: {name}",
                institution=group.upper(), url=url, expect=expect,
                method="html" if expect == "html" else "api" if expect == "json" else "download",
                kind="page" if expect == "html" else "dataset", home=url,
                hazards=hazards, notes=notes, **({"parser": parser} if parser else {})))
    return out


# --- Alcance medido --------------------------------------------------------------

#: Puntos de medición agrupados por red: los ejecutores de GitHub Actions (Azure, EE. UU.), el servidor de
#: n8n (nube de EE. UU.) y el servidor del Perú. «No responde a GitHub» no es lo mismo que «geobloqueado».
VANTAGE_GROUPS = ("actions", "n8n", "peru")


def vantage_group(vantage: str) -> str:
    v = (vantage or "").lower()
    if v.startswith("peru"):
        return "peru"
    if v.startswith(("github-actions", "n8n-actions", "actions")):
        return "actions"  # n8n corriendo en un ejecutor de Actions mide la misma red
    if v.startswith("n8n"):
        return "n8n"
    return "actions"


def _groups(entry: dict) -> dict[str, dict[str, dict]]:
    """Mediciones de una URL como {grupo: {vantage: registro}}; acepta también la forma antigua {"us": r, "peru": r}."""
    out: dict[str, dict[str, dict]] = {}
    for k, v in (entry or {}).items():
        if not isinstance(v, dict):
            continue
        if "class" in v:  # forma antigua: un registro por lado
            g = "peru" if k == "peru" else vantage_group(v.get("vantage") or k)
            out.setdefault(g, {})[v.get("vantage") or k] = v
        elif k in VANTAGE_GROUPS:
            out.setdefault(k, {}).update({vk: vr for vk, vr in v.items() if isinstance(vr, dict)})
    return out


def load_reachability(path: Path = REACHABILITY) -> dict:
    """Mediciones por URL: {url: {"actions" | "n8n" | "peru": {vantage: registro}}} (vacío si no hay archivo)."""
    if not path.exists():
        return {}
    data = json.loads(path.read_text(encoding="utf-8"))
    return {u: _groups(e) for u, e in data.get("urls", {}).items()}


def _best(recs: dict[str, dict]) -> Optional[dict]:
    """La medición que cuenta en un grupo: la más reciente que respondió, o la más reciente."""
    rs = list((recs or {}).values())
    ok = [r for r in rs if r.get("class") == "ok"]
    return max(ok or rs, key=lambda r: r.get("at") or "") if rs else None


def unmeasured(rec: dict) -> bool:
    """«aborted» de n8n es su nodo HTTP cortando la petición, no la red: desde el mismo ejecutor curl y Node
    reciben 200 en segundos. No cuenta como medición (ni a favor ni en contra)."""
    return (rec.get("class") == "timeout" and rec.get("detail") == "aborted"
            and str(rec.get("vantage") or "").lower().startswith("n8n"))


def record_at(rec: dict) -> Optional[datetime]:
    """Cuándo se tomó una medición (``at``), o ``None`` si no lo dice."""
    try:
        t = datetime.fromisoformat(str(rec.get("at") or "").replace("Z", "+00:00"))
    except ValueError:
        return None
    return t if t.tzinfo else t.replace(tzinfo=timezone.utc)


def newest_at(reach: dict) -> Optional[datetime]:
    """La medición más reciente de ``reach`` (como lo devuelve ``load_reachability``)."""
    return max((t for e in reach.values() for rs in _groups(e).values() for r in rs.values() if (t := record_at(r))),
               default=None)


def _recent(recs: dict[str, dict], now: Optional[datetime]) -> dict[str, dict]:
    """Las mediciones de un grupo sin las de más de ``STALE_DAYS`` antes de ``now``, salvo la más reciente.

    Un robots.txt en contra (clase ``robots``) de más de ``STALE_DAYS`` no cuenta aunque sea la más reciente: quien
    lo leyó ya no pide la URL (queda sin canales) y, si el servidor la vuelve a permitir, nadie lo sabría. Sin esa
    medición la URL vuelve a medirse (``unknown``: se lee su robots.txt antes de pedirla)."""
    if now is None:
        return recs
    cutoff = now - timedelta(days=STALE_DAYS)
    recs = {v: r for v, r in recs.items() if r.get("class") != "robots" or (record_at(r) or cutoff) >= cutoff}
    if len(recs) < 2:
        return recs
    oldest = datetime.min.replace(tzinfo=timezone.utc)
    newest = max(recs.values(), key=lambda r: record_at(r) or oldest)
    return {v: r for v, r in recs.items() if r is newest or (record_at(r) or cutoff) >= cutoff}


def _counted(url: str, reach: dict, now: Optional[datetime]) -> dict[str, dict[str, dict]]:
    """Las mediciones de ``url`` que cuentan, por grupo: sin las que no miden la red (``unmeasured``) y, con ``now``,
    sin las de más de ``STALE_DAYS`` si su red tiene otra más reciente (``_recent``)."""
    # En una entidad pública del Perú (``reach.public_peru``) un robots.txt en contra no cuenta: se pide igual. Si
    # lo prohibido es un salto de una redirección (``hop``), cuenta el servidor de ese salto, no el de la URL.
    def exempt(r: dict) -> bool:
        return r.get("class") == "robots" and public_peru(r.get("hop") or url)
    return {g: kept for g, rs in _groups(reach.get(url) or {}).items()
            if (kept := _recent({v: r for v, r in rs.items() if not unmeasured(r) and not exempt(r)}, now))}


def _hop(url: str, reach: dict, now: Optional[datetime]) -> Optional[str]:
    """El destino de la redirección más reciente que una medición no siguió porque su robots.txt no respondió: de
    hasta ``STALE_DAYS`` antes de ``now``, y solo si ninguna medición posterior, de cualquier red, alcanzó la URL
    (clase ``ok``). Sin esto, la de un grupo que ya no vuelve a medirla (el Perú, si la URL se abre) quedaría para
    siempre."""
    oldest = datetime.min.replace(tzinfo=timezone.utc)
    recs = [r for rs in _counted(url, reach, now).values() for r in rs.values()]
    ok = max((record_at(r) or oldest for r in recs if r.get("class") == "ok"), default=None)
    cutoff = now - timedelta(days=STALE_DAYS) if now else None
    hops = [r for r in recs if r.get("hop") and r.get("robots") == "unreachable"
            and (cutoff is None or (record_at(r) or oldest) >= cutoff) and (ok is None or (record_at(r) or oldest) > ok)]
    return max(hops, key=lambda r: record_at(r) or oldest)["hop"] if hops else None


def geoblock(url: str, reach: dict, now: Optional[datetime] = None) -> dict:
    """Estado de geobloqueo de una URL a partir de lo medido desde cada red (EE. UU.: Actions y n8n; Perú).

    En la red de Actions cuenta la medición del propio pipeline (``github-actions``) si la hay: n8n corriendo en un
    ejecutor de Actions mide la misma red con otro cliente, y su respuesta de otro día no tapa una verificación de
    hoy. Con ``now``, las mediciones de más de ``STALE_DAYS`` no cuentan si su red tiene otra más reciente."""
    groups = _counted(url, reach, now)
    act = (groups.get("actions") or {}).get("github-actions") or _best(groups.get("actions"))
    n8n, pe = _best(groups.get("n8n")), _best(groups.get("peru"))
    us_recs = [r for r in (act, n8n) if r]
    us = max([r for r in us_recs if r.get("class") == "ok"] or us_recs, key=lambda r: r.get("at") or "") if us_recs else None
    open_from = [g for g, r in zip(VANTAGE_GROUPS, (act, n8n, pe)) if r and r.get("class") == "ok"]
    every = [r for g in groups.values() for r in g.values()]
    out = {"status": "unknown", "measured_at": max((r.get("at") for r in every if r.get("at")), default=None),
           "from": sorted({r.get("vantage") or g for g, rs in groups.items() for r in rs.values()}),
           "open_from": open_from, "us": us, "peru": pe, "actions": act, "n8n": n8n}
    if any(r.get("class") == "robots" for r in every):
        out["status"] = "robots-disallowed"  # el servidor pide no automatizar esta ruta: no la pide nadie
    elif any(g in open_from for g in ("actions", "n8n")):
        out["status"] = "open"
    elif us_recs and pe and pe.get("class") == "ok":
        out["status"] = "geoblocked"
    elif us_recs and pe:
        out["status"] = "down"  # no responde ni desde EE. UU. ni desde el Perú
    elif us_recs and all(r.get("class") in BLOCK_CLASSES for r in us_recs):
        out["status"] = "suspected-geoblock"
    elif us_recs:
        out["status"] = "down"
    return out


def robots_verdict(url: str, reach: dict, now: Optional[datetime] = None) -> str:
    """Lo que se sabe del robots.txt de ``url``: ``disallowed`` si alguna medición lo encontró en contra;
    ``allowed`` si alguien lo leyó y permite la ruta (o no existe: un 4xx) o si el recolector del Perú la pidió (lo
    lee antes de cada pedido); ``unknown`` si nadie pudo leerlo (n8n y el pipeline lo leen antes de pedirla). Cuentan las mismas mediciones que
    en ``geoblock`` (con ``now``, sin las viejas): ``disallowed`` va con el estado ``robots-disallowed``."""
    recs = [(g, r) for g, rs in _counted(url, reach, now).items() for r in rs.values()]
    # Entidad pública del Perú: su robots.txt no decide (``reach.PUBLIC_PERU_SUFFIXES``), salvo que en su lugar
    # haya llegado una verificación antirobots, que nunca se evade: entonces se sigue la regla de siempre.
    if public_peru(url) and not any(r.get("class") == "robots" or (
            r.get("class") == "challenge" and r.get("robots") == "unreachable") for _, r in recs):
        return "allowed"
    if any(r.get("class") == "robots" for _, r in recs):
        return "disallowed"
    cutoff = now - timedelta(days=STALE_DAYS) if now else None

    def read_before(r: dict) -> bool:
        """La última lectura de esa red que permitía la ruta (``robots_read``, de ``probe_sources._put``), si esta
        vez robots.txt no respondió o no se leyó: vale hasta ``STALE_DAYS`` (RFC 9309 §2.4)."""
        seen = r.get("robots_read") if isinstance(r.get("robots_read"), dict) else {}
        t = record_at(seen)
        return seen.get("robots") in ("allowed", "absent") and (cutoff is None or (t is not None and t >= cutoff))

    if any(r.get("robots") in ("allowed", "absent") or read_before(r) or (
            g == "peru" and r.get("class") in CLASSES and r.get("robots") not in ("unreachable", "disallowed")
            and not str(r.get("detail") or "").startswith("robots.txt")) for g, r in recs):
        return "allowed"
    return "unknown"


def channels_for(status: str, open_from: Optional[list[str]] = None, measured: Optional[list[str]] = None,
                 n8n: bool = True) -> list[str]:
    """Quién la recolecta: ``peru-server`` si y solo si está (o parece) geobloqueada; ninguno si robots.txt lo
    prohíbe; si no, Actions y n8n, salvo el que se midió y no responde mientras el otro sí. Con ``n8n`` falso
    (la fuente no va por n8n), Actions."""
    if status == "robots-disallowed":
        return []
    if status in ("geoblocked", "suspected-geoblock"):
        return ["peru-server"]
    out = ["actions", "n8n"]
    if status == "open" and open_from is not None:
        measured = measured or []
        out = [c for c in ("actions", "n8n") if c in open_from or c not in measured]
    return out if n8n else [c for c in out if c != "n8n"] or ["actions"]


def _published(g: dict) -> dict:
    """El estado de la URL principal tal como queda en el registro: sin la hora, el tiempo ni el tamaño de cada
    medición, que cambian cada semana aunque el alcance no cambie (siguen en reachability.json). Así el registro, y
    los flujos de n8n que lo incluyen, solo cambian cuando cambia el alcance."""
    def rec(r: Optional[dict]) -> Optional[dict]:
        return {k: r[k] for k in ("class", "http", "robots") if r.get(k) is not None} if r else None

    return {"status": g["status"], "from": g["from"], "open_from": g["open_from"],
            **{k: rec(g[k]) for k in ("us", "peru", "actions", "n8n")}}


def build(reach: Optional[dict] = None, now: Optional[datetime] = None) -> dict:
    """El registro. La antigüedad de las mediciones (``STALE_DAYS``) se cuenta desde ``now`` o, sin él, desde la
    medición más reciente (no el reloj): así el registro no cambia solo con el paso de los días."""
    reach = load_reachability() if reach is None else reach
    ref = now or newest_at(reach)
    entries = _feed_entries() + _source_entries() + _report_entries() + _escenario_entries() + _sinpad_entries()
    entries += _vias_entries() + _clinicas_entries() + _memoria_entries()
    known = {e.url for e in entries} | {u for e in entries for u in e.alt_urls}
    entries += _collector_entries(known)
    sources = []
    for e in entries:
        by_url = {}
        for u in [e.url, *e.alt_urls]:
            g = geoblock(u, reach, ref)
            by_url[u] = {"status": g["status"], "channels": channels_for(
                g["status"], g["open_from"], [k for k in ("actions", "n8n") if g.get(k)], n8n=e.n8n),
                "robots": robots_verdict(u, reach, ref)}
            hop = _hop(u, reach, ref)
            if hop:
                by_url[u]["hop"] = hop
                if by_url[u]["robots"] == "allowed":
                    # La lectura del robots.txt de la URL (otra red, el recolector del Perú) no cubre el de su destino.
                    by_url[u]["robots"] = "unknown"
            if e.crawl_delay:
                by_url[u]["crawl_delay"] = e.crawl_delay
            if e.reader and g["status"] == "robots-disallowed":
                by_url[u].update(channels=list(READER_CHANNELS), reader=True)
            if e.only_channels is not None and g["status"] != "robots-disallowed":
                by_url[u]["channels"] = [c for c in by_url[u]["channels"] if c in e.only_channels] or list(e.only_channels)
        d = {k: v for k, v in e.__dict__.items()
             if (v not in (None, [], "") or k in ("hazards", "alt_urls")) and k not in ("reader", "only_channels", "n8n", "crawl_delay")}
        if not e.n8n:
            d["n8n"] = False
        d["tier"] = METHODS[e.method]
        d["geoblock"] = _published(geoblock(e.url, reach, ref))  # la URL principal
        d["channels"] = [c for c in CHANNELS if any(c in r["channels"] for r in by_url.values())]
        d["geoblocked"] = True if "peru-server" in d["channels"] else (
            False if all(r["status"] == "open" for r in by_url.values()) else None)
        d["by_url"] = by_url
        sources.append(d)
    now = now or datetime.now(timezone.utc)
    return {"schema": SCHEMA, "generated_at": now.isoformat(timespec="seconds"),
            "rules": {"peru-server": "si y solo si geoblocked es true (alguna URL geobloqueada; ver by_url)",
                      "robots": "sin canales si robots.txt prohíbe la URL, salvo los feeds de noticias con "
                                f"reader: solo {'+'.join(READER_CHANNELS)}, como mucho cada {READER_MIN_HOURS} h; "
                                "by_url robots unknown (nadie pudo leer su robots.txt): n8n y el pipeline lo leen antes "
                                "de pedirla; by_url hop: destino de una redirección cuyo robots.txt no respondió "
                                "(robots queda unknown), y quien pida la URL lee también el de ese destino",
                      "n8n": "una fuente con n8n false no va por n8n (ver notes)",
                      "tiers": METHODS, "channels": list(CHANNELS)},
            # Fuera del registro, pero se miden igual: si una abre, se ve (registry/candidatas.json).
            "candidatas": candidatas.publicadas(),
            "sources": sources}


def _load(reg: Optional[dict]) -> Optional[dict]:
    """``reg`` o ``registry/sources.json``; ``None`` si no hay registro válido."""
    if reg is None:
        try:
            reg = json.loads(REGISTRY.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return None
    return reg if isinstance(reg, dict) and reg.get("schema") == SCHEMA else None


def url_channels(reg: Optional[dict] = None) -> dict[str, list[str]]:
    """Canales de cada URL del registro (la principal y sus réplicas): qué recolector la pide.

    Lo usa el pipeline en GitHub Actions: una URL que Actions no alcanza se lee primero de las copias
    del Perú o de n8n, y una que robots.txt prohíbe (sin canales) no se pide. Vacío si no hay registro."""
    reg = _load(reg)
    if reg is None:
        return {}
    out: dict[str, list[str]] = {}
    for s in reg.get("sources") or []:
        by_url = s.get("by_url") or {s.get("url"): {"channels": s.get("channels") or []}}
        for u, r in by_url.items():
            if isinstance(u, str) and isinstance(r, dict):
                out[u] = list(r.get("channels") or [])
    return out


def reader_urls(reg: Optional[dict] = None) -> set[str]:
    """Feeds que robots.txt no permite y se leen como un lector de feeds (como mucho cada READER_MIN_HOURS)."""
    reg = _load(reg)
    if reg is None:
        return set()
    return {u for s in reg.get("sources") or [] for u, r in (s.get("by_url") or {}).items()
            if isinstance(r, dict) and r.get("reader")}


def url_robots(reg: Optional[dict] = None) -> dict[str, str]:
    """Lo que se sabe del robots.txt de cada URL del registro (``allowed``, ``disallowed`` o ``unknown``).

    Lo usa el pipeline: una URL ``unknown`` se lee primero de las copias y, antes de pedirla, se lee su robots.txt;
    con ``allowed`` vale como copia guardada si en la corrida robots.txt no responde. Vacío si no hay registro (o
    es de antes de este dato)."""
    reg = _load(reg)
    if reg is None:
        return {}
    return {u: r["robots"] for s in reg.get("sources") or [] for u, r in (s.get("by_url") or {}).items()
            if isinstance(u, str) and isinstance(r, dict) and r.get("robots") in ROBOTS}


def restrictions(old: Optional[dict], new: dict) -> dict[str, list[str]]:
    """Las URL que ``new`` restringe por robots.txt respecto de ``old``, con los motivos: robots.txt la prohíbe
    (``robots-disallowed``), nadie pudo leerlo (``unknown``) o redirige a un destino cuyo robots.txt no respondió
    (``hop`` nuevo). Una URL que ``old`` no tenía no cuenta: nadie la pedía.

    Las usa la sonda semanal (``tools.registry_restrict``): llegan a la rama principal aunque el registro medido no
    pase las pruebas, porque n8n pide sin leer robots.txt lo que el registro de esa rama da por permitido."""
    def urls(reg: Optional[dict]) -> dict[str, dict]:
        return {u: r for s in (reg or {}).get("sources") or [] for u, r in (s.get("by_url") or {}).items()
                if isinstance(u, str) and isinstance(r, dict)}

    before, out = urls(old), {}
    for u, r in urls(new).items():
        b = before.get(u)
        if b is None:
            continue
        why = []
        if r.get("status") == "robots-disallowed" and b.get("status") != "robots-disallowed":
            why.append("robots.txt no permite la ruta")
        if r.get("robots") == "unknown" and b.get("robots") not in ("unknown", "disallowed"):
            why.append("nadie pudo leer su robots.txt")
        if r.get("hop") and r["hop"] != b.get("hop") and b.get("status") != "robots-disallowed":
            # Sobre una que robots.txt ya prohibía (nadie la pedía), un salto nuevo no quita pedidos.
            why.append(f"redirige a {r['hop']}, cuyo robots.txt no respondió")
        if why:
            out[u] = why
    return out


def validate(reg: dict) -> list[str]:
    """Problemas del registro (vacío si está bien)."""
    errs = []
    if reg.get("schema") != SCHEMA:
        errs.append(f"schema distinto de {SCHEMA}")
    ids, urls = set(), set()
    for s in reg.get("sources", []):
        sid = s.get("id", "?")
        for k in ("id", "group", "name", "url", "expect", "method", "channels", "geoblock"):
            if k not in s:
                errs.append(f"{sid}: falta {k}")
        if sid in ids:
            errs.append(f"{sid}: id repetido")
        ids.add(sid)
        if s.get("url") in urls:
            errs.append(f"{sid}: URL repetida {s.get('url')}")
        urls.add(s.get("url"))
        if s.get("expect") not in EXPECT:
            errs.append(f"{sid}: expect «{s.get('expect')}» no válido")
        if s.get("method") not in METHODS or s.get("tier") != METHODS.get(s.get("method")):
            errs.append(f"{sid}: método o nivel no válido")
        by_url = s.get("by_url") or {s.get("url"): {"status": (s.get("geoblock") or {}).get("status"),
                                                   "channels": s.get("channels", [])}}
        for u, r in by_url.items():
            robots = r.get("status") == "robots-disallowed"
            reader = bool(r.get("reader"))
            if reader and not (robots and s.get("kind") == "feed" and r.get("channels") == READER_CHANNELS
                               and urlparse(u).netloc in READER_HOSTS):
                errs.append(f"{sid}: «reader» solo para un feed de {sorted(READER_HOSTS)} que robots.txt prohíbe, "
                            f"y solo por {READER_CHANNELS}")
            elif not set(r.get("channels", [])) <= set(CHANNELS) or (not r.get("channels")) != (robots and not reader):
                errs.append(f"{sid}: canales no válidos para {u} (vacíos solo si robots.txt prohíbe la ruta)")
            if ("peru-server" in r.get("channels", [])) != (r.get("status") in ("geoblocked", "suspected-geoblock")):
                errs.append(f"{sid}: peru-server debe usarse si y solo si {u} está geobloqueada")
            if s.get("by_url") and (r.get("robots") not in ROBOTS or (r.get("robots") == "disallowed") != robots):
                errs.append(f"{sid}: robots no válido para {u} (disallowed si y solo si robots.txt prohíbe la ruta)")
            if "hop" in r and not str(r["hop"]).startswith(("http://", "https://")):
                errs.append(f"{sid}: hop no válido para {u}")
            if s.get("n8n") is False and "n8n" in r.get("channels", []):
                errs.append(f"{sid}: {u} no va por n8n (la fuente dice n8n: false)")
        if set(by_url) != {s.get("url"), *s.get("alt_urls", [])}:
            errs.append(f"{sid}: by_url no corresponde a url y alt_urls")
        union = [c for c in CHANNELS if any(c in r.get("channels", []) for r in by_url.values())]
        if s.get("channels") != union:
            errs.append(f"{sid}: channels debe ser la unión de los canales de cada URL")
        if ("peru-server" in s.get("channels", [])) != (s.get("geoblocked") is True):
            errs.append(f"{sid}: peru-server debe usarse si y solo si la fuente está geobloqueada")
        if s.get("alt_expect") and (len(s["alt_expect"]) != len(s.get("alt_urls", []))
                                    or not set(s["alt_expect"]) <= EXPECT):
            errs.append(f"{sid}: alt_expect no corresponde a alt_urls")
        if not str(s.get("url", "")).startswith(("http://", "https://")):
            errs.append(f"{sid}: URL no válida")
    return errs
