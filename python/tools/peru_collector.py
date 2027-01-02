"""Recolector desde el Perú: descarga las fuentes peruanas que no responden
a servidores fuera del país y las publica en la rama ``data-peru``.

SENAMHI, ANA e IMARPE no responden a GitHub Actions (tiempo de espera o
HTTP 403) y el portal del ENFEN no resuelve desde allí. Este programa corre
en una máquina dentro del Perú (o en cualquier lugar donde esas fuentes sí
respondan), guarda cada respuesta original y la sube a la rama
``data-peru``. La actualización diaria la usa como canal «desde Perú»
(ver ``enso.fetch.Relay``) antes de recurrir al Internet Archive.

Uso:
  python -m tools.peru_collector --probe            # ¿qué responde desde esta máquina?
  python -m tools.peru_collector --once --push      # una recolección y subida
  python -m tools.peru_collector --daemon --push    # todos los días a las 21:00 (Lima)
  ... --dispatch                                    # y luego actualizar el sitio en el momento

La subida (y ``--dispatch``) usa un token de GitHub de grano fino con
permiso «Contents: read and write» solo sobre este repositorio, en la
variable ``GITHUB_TOKEN``.

Cada respuesta pasa por el mismo clasificador que usan Actions y n8n
(``enso.reach.classify``): una página de verificación antirobots, un
formato distinto del que espera el registro (``expect``) o un mensaje de error
que llega con HTTP 200 (``enso.error_con_200``) no se guarda. Si
una URL falla esta noche, se conserva su última copia buena de las 72 horas
anteriores, marcada ``carried`` (como hace n8n). Las URL del registro que
nadie midió desde el Perú se miden (sin guardarlas) para que el registro
sepa si están geobloqueadas o caídas.
"""

from __future__ import annotations

import argparse
import copy
import hashlib
import html
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from collections import Counter
from collections.abc import Callable, Iterable, Iterator
from datetime import date, datetime, timedelta, timezone
from itertools import chain
from pathlib import Path
from urllib.parse import urljoin, urlparse
from zoneinfo import ZoneInfo

import httpx

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from enso import causas, desvios_escritos, error_con_200, huella, senamhi_api, senamhi_copia, sinadef, zip_corrido  # noqa: E402
from enso.feeds import FormatChanged, peru  # noqa: E402
from enso.fetch import UA, Relay, ssl_context  # noqa: E402
from enso.observatory import (ENFEN_BASE, PROBE_AHEAD, PROBE_MAX_MISSES, _clean_wpdm,  # noqa: E402
                              _communique_urls, merge_enfen_listings)
# ``judge`` y ``detect`` son los de Actions, n8n y la revisión del equipo (``enso.reach``): un solo criterio.
from enso.reach import Robots, classify, detect, get_checked, judge  # noqa: E402,F401
from enso.red_publica import HIDDEN, only_public, public_hop  # noqa: E402
from enso.tablero import glp_equipo, glp_red  # noqa: E402

LIMA = ZoneInfo("America/Lima")
REPO = os.environ.get("ENSO_REPO", "PillB/observatorio-enso-peru")
BRANCH = os.environ.get("ENSO_RELAY_BRANCH", "data-peru")
MAX_BYTES = 8_000_000
#: El informe técnico del ENFEN pesa 10–17 MB; solo se guarda el de los dos últimos comunicados.
MAX_INFORME_BYTES = 20 * 1024 * 1024  # el mismo límite que la copia archivada (enso.archive.MAX_BYTES)
HEARTBEAT = "heartbeat.json"
#: Registro de fuentes (rama principal del repositorio; copia en el kit).
REGISTRY_PATH = "registry/sources.json"
REGISTRY_SCHEMA = "enso-source-registry/1"
PERU_CHANNEL = "peru-server"
MAX_REGISTRY_SOURCES = 200
MAX_FOLLOW = 20
#: Una URL que falla esta noche conserva su copia buena de hasta 72 horas
#: antes (la misma regla que n8n, n8n/lib/relay.js).
CARRY_HOURS = 72
#: Plazo para descargar: con todos los servidores caídos, la corrida termina
#: y sube el latido antes del vigilante de 45 minutos (collector_service).
COLLECT_BUDGET_MIN = 25.0
#: De ese plazo, lo más que se lleva el archivo del SINADEF: es el único grande y va al final.
SINADEF_S = 600
#: Lo más que se espera la lista de GLP (``glp``), después del SINADEF: el sitio la manda entera en unos minutos.
GLP_S = glp_equipo.ENTERO_S
#: Mediciones de URL del registro que nadie midió desde el Perú.
PROBE_STATUSES = {"unknown", "suspected-geoblock", "down"}
MAX_PROBES = 60
MAX_PROBES_PER_HOST = 10
PROBE_MIN_LEFT_S = 180
#: Un registro de respaldo más viejo que esto se avisa en el registro de la corrida.
REGISTRY_OLD_DAYS = 14
#: Lo que esta versión del kit sabe recolectar. Sube cuando el sitio pasa a necesitar algo que solo un kit
#: nuevo baja (una URL, un documento o un campo del índice); la actualización diaria compara este número con
#: ``enso.observatory.MIN_COLLECTOR_CONTRACT`` y avisa que hay que ejecutar ACTUALIZAR en el equipo.
#: 1: metas de documentos (``goals``) con su causa, la capa de avisos de 5 días de IDESEP, el ICEN por http y
#: la revisión de los robots.txt que prohibían.
#: 2: el repositorio del IMARPE (``imarpe_repository``: búsquedas, paquetes y PDF, que Actions no alcanza) y la
#: medición de las URL del registro con los certificados intermedios del kit.
#: 3: la lista de escenarios del SIGRID y el ZIP de los de número más alto (``follow`` con ``template``). La
#: actualización diaria no lo exigió: el SIGRID responde a Actions y la copia
#: del Perú es un respaldo; un kit anterior simplemente no la trae.
#: 4: la página y el PDF de cada publicación reciente del COEN (``coen_documents``): desde el 21-12-2026 el portal del
#: INDECI no responde fuera del Perú y sin ellos los avisos quedan sin departamentos, vigencia ni nivel (#217, #218).
#: 5: las muertes por mes y departamento, contadas en este equipo sobre el archivo del SINADEF (``sinadef_totals``).
#: 6: lo mismo, pero leyendo de verdad ese archivo: un kit 5 lo baja entero y no lo sabe leer (``zip_corrido._peso``).
#: 7: un mensaje de error que llega con HTTP 200 (ArcGIS, GeoServer) ya no se guarda como dato ni tapa la copia buena
#: (``enso.error_con_200``). La actualización diaria no lo exige: sus lectores ya descartan ese mensaje.
#: 8: el desvío que Provías escribe para cada vía nacional cortada (``desvios``). La actualización diaria no lo exige: ninguna página lo
#: muestra todavía.
#: 9: la lista de GLP de OSINERGMIN, contada en este equipo (``glp``). La actualización diaria no lo exige: sin ella la lee GitHub.
COLLECTOR_CONTRACT = 9

#: Publicaciones del COEN que se bajan por noche (dos pedidos cada una): las de sus dos feeds y las páginas anteriores,
#: avisos primero, sin las que la copia publicada ya tiene. El COEN publica unas 40 al día (20 a 24-12-2026).
MAX_COEN_ITEMS = 80
#: Cuánto se vuelve atrás en el feed de reportes del COEN. Su primera página trae unas 4 horas de un día con
#: emergencias y el equipo la copia una vez por noche: tres días cubren dos noches sin corrida. ENSO_COEN_BACK_HOURS
#: lo amplía en una corrida a mano, para recuperar un hueco más largo.
COEN_BACK_HOURS = 72
#: Un PDF de la copia anterior más nuevo que esto no se vuelve a bajar: ``carry_forward`` lo conserva esta noche
#: (CARRY_HOURS), con margen para que la corrida termine y suba.
COEN_HELD_HOURS = 60

#: Capa de avisos del GeoServer de IDESEP (SENAMHI) que se pide por WFS: los avisos y la lista de campos.
IDESEP_AVISOS = ("https://idesep.senamhi.gob.pe/geoserver/g_100_01/ows?service=WFS&version=1.0.0"
                 "&typeName=g_100_01:view_aviso_24horas_5dias_ultimos")
IDESEP_FEATURES = IDESEP_AVISOS + "&request=GetFeature&maxFeatures=1000&outputFormat=application/json"
IDESEP_SCHEMA = IDESEP_AVISOS + "&request=DescribeFeatureType"
SENAMHI_AVISOS = "https://servicios.senamhi.gob.pe/api/risks/weather-warnings"
#: ICEN oficial (IGP). Su https no responde ni desde el Perú; el http es el que lee la actualización diaria.
ICEN = "http://met.igp.gob.pe/datos/ICEN.txt"

#: Fuentes que se recolectan desde el Perú. Las URL deben coincidir con las
#: del catálogo del pipeline para que la actualización diaria las encuentre.
from enso import cenepred_escenario as _escenario  # noqa: E402

ESCENARIO_LIST = _escenario.LIST_URL
#: Reglas ``follow`` de las URL fijas de SOURCES (las del registro llegan con cada fuente).
FIXED_FOLLOW: dict[str, dict] = {ESCENARIO_LIST: _escenario.FOLLOW}

SOURCES: dict[str, list[str]] = {
    "enfen": [
        "https://enfen.imarpe.gob.pe/wp-json/wp/v2/posts?per_page=10&search=comunicado",
        "https://enfen.imarpe.gob.pe/comunicados/",
        # Réplica de la DHN: responde desde fuera, pero sus PDF piden una
        # verificación humana a servidores en la nube.
        "https://www.dhn.mil.pe/portal/comunicados-oficiales-enfen",
    ],
    # Copia propia del ICEN: si el IGP deja de responder a la nube, sigue llegando desde el Perú.
    "igp": [ICEN],
    "senamhi": [
        "https://www.senamhi.gob.pe/?p=fenomeno-el-nino",
        "https://www.senamhi.gob.pe/?p=aviso-meteorologico",
        "https://www.senamhi.gob.pe/?p=boletines",
        "https://www.senamhi.gob.pe/mapas/mapa-estaciones-2/",
        # Solo responden desde el Perú (docs/catalogo-fuentes.md): los avisos del
        # observatorio y el GeoServer de IDESEP (las mismas consultas que
        # tools/scrape_candidates.json).
        "https://observatorio.senamhi.gob.pe/gestion-riesgo-desastres/avisos-meteorologicos",
        "https://idesep.senamhi.gob.pe/geoserver/ows?service=WFS&version=2.0.0&request=GetCapabilities",
        # Avisos de los últimos 5 días (la capa nacional g_aviso:view_aviso llegó vacía el 21-10-2026 con
        # avisos vigentes) y sus campos, para saber si traen nivel y vigencia. El nivel oficial (AMARILLO,
        # NARANJA, ROJO) y las fechas de inicio y fin están en la tabla de ?p=aviso-meteorologico.
        IDESEP_FEATURES,
        IDESEP_SCHEMA,
        # El servicio de avisos de la aplicación del observatorio (sin clave, solo desde el Perú): los vigentes y los
        # emitidos en una lista, que la corrida diaria lee con ``enso.senamhi_api.from_relay`` (la misma URL).
        SENAMHI_AVISOS,
    ],
    # Copia propia de los feeds del COEN (las mismas URL que el registro): el 21-12-2026 dejaron de responder a
    # Actions y a n8n a la vez y el sitio se quedó sin emergencias del INDECI. La corrida diaria pide el feed directo
    # y, si no le responde, usa esta copia (``Fetcher.get``).
    "indeci-coen": [
        "https://portal.indeci.gob.pe/emergencias/feed/?paged=1",
        "https://portal.indeci.gob.pe/emergencias/feed/?s=boletin+informativo",
    ],
    "ana": [
        "https://snirh.ana.gob.pe/",
        "https://snirh.ana.gob.pe/onrh/",
    ],
    "imarpe": [
        "https://www.imarpe.gob.pe/",
        "https://www.imarpe.gob.pe/imarpe/index.php?id_seccion=I0178070000000000000000",
    ],
    "cenepred": [
        # SIGRID del CENEPRED (servicios ArcGIS; la carpeta FEN trae los escenarios de riesgo por El Niño).
        # sig.cenepred.gob.pe/arcgis_server respondía 404 desde el Perú y desde EE. UU. (25-10-2026). Desde
        # noviembre de 2026 /arcgis/ pide un token (499): queda como medición.
        "https://sigrid.cenepred.gob.pe/arcgis/rest/services?f=pjson",
        # Lista de escenarios de riesgo por lluvias (página pública de escenarios, sin inicio de sesión); la regla
        # ``follow`` (FIXED_FOLLOW) baja el ZIP con la tabla por distrito de los de número más alto. La actualización
        # diaria la pide directo y usa esta copia si el SIGRID no le responde (``enso.cenepred_escenario``).
        ESCENARIO_LIST,
    ],
}

#: Lo que devuelven las URL de ``SOURCES`` que no son páginas HTML (el
#: registro lo toma como ``expect`` en ``enso.registry._collector_entries``).
EXPECT: dict[str, str] = {
    "https://enfen.imarpe.gob.pe/wp-json/wp/v2/posts?per_page=10&search=comunicado": "json",
    "https://idesep.senamhi.gob.pe/geoserver/ows?service=WFS&version=2.0.0&request=GetCapabilities": "text",
    IDESEP_FEATURES: "json",
    SENAMHI_AVISOS: "json",
    IDESEP_SCHEMA: "text",  # esquema XML de la capa
    ICEN: "text",
    "https://sigrid.cenepred.gob.pe/arcgis/rest/services?f=pjson": "json",
    ESCENARIO_LIST: "json",
}


def log(msg: str) -> None:
    print(f"{datetime.now(LIMA):%Y-%m-%d %H:%M:%S} {msg}", flush=True)


# --- Registro de fuentes ---------------------------------------------------------

def _valid_registry(data: object) -> dict:
    return data if isinstance(data, dict) and data.get("schema") == REGISTRY_SCHEMA else {}


def _age_days(iso: object, now: datetime | None = None) -> int | None:
    try:
        when = datetime.fromisoformat(str(iso).replace("Z", "+00:00"))
    except ValueError:
        return None
    if when.tzinfo is None:
        when = when.replace(tzinfo=timezone.utc)
    return max(0, ((now or datetime.now(timezone.utc)) - when).days)


def registry_info(data: dict, origin: str, note: str = "") -> dict:
    """Qué registro se usó: origen, versión (``generated_at``), cuántas fuentes
    trae y cuántas son de este equipo. Va en index.json y en el latido."""
    info = {"origin": origin or "ninguno", "generated_at": data.get("generated_at"),
            "sources": len(data.get("sources") or []), "peru_server": len(peru_sources(data))}
    if data and origin != "github":
        info["age_days"] = _age_days(data.get("generated_at"))
    if note:
        info["note"] = note
    return info


def load_registry_info(token: str = "") -> tuple[dict, dict]:
    """El registro de fuentes y de dónde salió (``registry_info``). Primero el
    del repositorio en GitHub (con el token, así el equipo sigue los cambios
    sin reinstalar y funciona aunque el repositorio sea privado); si no, la
    copia del kit o del repositorio local, con el motivo en ``note``. Sin
    registro, se recolecta solo ``SOURCES``."""
    override = os.environ.get("ENSO_REGISTRY_FILE", "").strip()
    note = ""
    if override or os.environ.get("ENSO_RELAY_REMOTE"):
        pass  # pruebas, o un archivo fijo: no se consulta GitHub
    elif not token:
        note = "sin token: no se leyó el registro de GitHub"
    else:
        ref = os.environ.get("ENSO_REGISTRY_REF", "").strip()
        try:
            r = httpx.get(f"https://api.github.com/repos/{REPO}/contents/{REGISTRY_PATH}",
                          params={"ref": ref} if ref else None, timeout=30, follow_redirects=True,
                          headers={"Authorization": f"Bearer {token}", "Accept": "application/vnd.github.raw+json",
                                   "User-Agent": UA})
            data = _valid_registry(r.json()) if r.status_code == 200 else {}
            if data:
                return data, registry_info(data, "github")
            note = (f"GitHub respondió HTTP {r.status_code}" if r.status_code != 200 else
                    f"el registro de GitHub no es {REGISTRY_SCHEMA}")
        except (httpx.HTTPError, ValueError) as exc:
            note = f"GitHub no respondió ({type(exc).__name__})"
    # ENSO_REGISTRY_FILE fija el archivo (pruebas, o para no consultar GitHub).
    path, origin = ((Path(override), "archivo") if override else
                    (Path(__file__).resolve().parents[2] / REGISTRY_PATH, "kit"))  # la instalación o el repo
    try:
        data = _valid_registry(json.loads(path.read_text(encoding="utf-8")))
    except (OSError, ValueError):
        data = {}
    if not data:
        return {}, registry_info({}, "", f"{note}; sin copia local válida" if note else "sin copia local válida")
    return data, registry_info(data, origin, note)


def load_registry(token: str = "") -> tuple[dict, str]:
    """``load_registry_info`` con solo el origen («github», «kit», «archivo» o «»)."""
    data, info = load_registry_info(token)
    return data, (info["origin"] if data else "")


def describe_registry(info: dict) -> str:
    """Una línea para el registro de la corrida y la verificación."""
    origin = {"github": "GitHub", "kit": "copia del kit", "archivo": "archivo fijo"}.get(info.get("origin"), "ninguno")
    if info.get("origin") in (None, "", "ninguno"):
        text = "registro de fuentes: ninguno (solo las fuentes fijas)"
    else:
        text = (f"registro de fuentes: {origin}, versión {info.get('generated_at') or '?'}, "
                f"{info.get('sources', 0)} fuentes, {info.get('peru_server', 0)} para este equipo")
    if info.get("note"):
        text += f" ({info['note']})"
    return text


def peru_sources(registry: dict) -> list[dict]:
    """Entradas del registro para este equipo: canal «peru-server» (las geobloqueadas)."""
    out = []
    for src in registry.get("sources") or []:
        if not isinstance(src, dict) or PERU_CHANNEL not in (src.get("channels") or []):
            continue
        if str(src.get("url") or "").startswith(("https://", "http://")):
            out.append(src)
    return out[:MAX_REGISTRY_SOURCES]


def url_states(src: dict) -> dict[str, dict]:
    """Estado y canales de cada URL de una fuente del registro (``by_url``: la
    principal y sus réplicas, cada una con su canal). En un registro anterior,
    sin ``by_url``, todas tienen el estado y los canales de la fuente."""
    by_url = src.get("by_url")
    if isinstance(by_url, dict) and by_url:
        return {u: r for u, r in by_url.items() if isinstance(u, str) and isinstance(r, dict)}
    geo = src.get("geoblock") if isinstance(src.get("geoblock"), dict) else {}
    state = {"status": geo.get("status"), "channels": list(src.get("channels") or [])}
    return {u: state for u in [src.get("url"), *(src.get("alt_urls") or [])] if isinstance(u, str)}


def robots_disallowed(registry: dict) -> set[str]:
    """URL que el registro marca «robots-disallowed»: el robots.txt del servidor
    pedía no automatizarlas. Este equipo vuelve a leer ese robots.txt cada noche
    (``fetch`` lo consulta antes de cada URL) y pide la página solo si ahora lo
    permite: así un cambio del servidor llega al registro (``robots_recheck``)."""
    return {u for src in registry.get("sources") or [] if isinstance(src, dict)
            for u, st in url_states(src).items() if st.get("status") == "robots-disallowed"}


def plan(registry: dict) -> tuple[dict[str, list[str]], dict[str, dict]]:
    """Qué descargar: ``SOURCES`` más las URL del registro con el canal
    «peru-server» (las geobloqueadas: la principal o una réplica; por grupo, sin
    repetir URL), y las reglas ``follow`` de cada URL. Lo que robots.txt no
    permite no se pide: ``fetch`` lo comprueba esa misma noche."""
    groups = {g: list(urls) for g, urls in SOURCES.items()}
    known = {u for urls in groups.values() for u in urls}
    follow: dict[str, dict] = dict(FIXED_FOLLOW)
    for src in peru_sources(registry):
        if isinstance(src.get("follow"), dict):
            follow[src["url"]] = src["follow"]
        group = re.sub(r"[^a-z0-9-]+", "-", str(src.get("group") or src.get("id") or "registro").lower()).strip("-")
        for url, st in url_states(src).items():
            if url in known or PERU_CHANNEL not in (st.get("channels") or []) or "{" in url \
                    or not url.startswith(("https://", "http://")):
                continue
            groups.setdefault(group[:40] or "registro", []).append(url)
            known.add(url)
    return groups, follow


def guess_expect(url: str) -> str | None:
    """Lo que devuelve una URL que el registro no describe, por su forma (como
    ``enso.registry._kind_of``); ``None``: cualquier formato."""
    if url in EXPECT:
        return EXPECT[url]
    low = url.lower()
    if "wp-json" in low or re.search(r"[?&](f=(p?json|geojson)|outputformat=application/json)(&|$)", low):
        return "json"
    path = urlparse(low).path
    return "pdf" if path.endswith(".pdf") else "zip" if path.endswith(".zip") else None


def url_info(registry: dict) -> dict[str, dict]:
    """Por URL del registro: el formato esperado, la fuente a la que pertenece y,
    para la URL principal, las alternativas (``alt_urls`` y ``alt_expect``) que
    se prueban si la principal no sirve."""
    out: dict[str, dict] = {}
    for src in registry.get("sources") or []:
        if not isinstance(src, dict) or not isinstance(src.get("url"), str):
            continue
        sid, expect, states = str(src.get("id") or ""), src.get("expect"), url_states(src)
        alts = [u for u in src.get("alt_urls") or [] if isinstance(u, str)]
        alt_expect = src.get("alt_expect") if isinstance(src.get("alt_expect"), list) else []
        pairs = [(u, alt_expect[k] if k < len(alt_expect) else guess_expect(u)) for k, u in enumerate(alts)]
        # Como respaldo, solo las réplicas que nadie más alcanza (las que responden
        # a EE. UU. ya las bajan Actions o n8n) y que robots.txt permite.
        backup = [(u, e) for u, e in pairs if "{" not in u
                  and (states.get(u) or {}).get("status") not in ("open", "robots-disallowed")]
        out.setdefault(src["url"], {"expect": expect, "source": sid, "alts": backup})
        for u, e in pairs:
            out.setdefault(u, {"expect": e, "source": sid, "alts": []})
    return out


def candidatas(registry: dict) -> dict[str, str]:
    """URL → formato de las que no están en el registro y se miden igual (``enso.candidatas``): rechazaron un pedido y hay que ver si
    responden en el Perú."""
    return {c["url"]: str(c.get("expect") or "") for c in registry.get("candidatas") or []
            if isinstance(c, dict) and isinstance(c.get("url"), str)}


def _estados(registry: dict) -> list[dict]:
    """Lo que se sabe de cada URL: primero las candidatas, sin medir todavía, y después cada fuente del registro."""
    fuentes = [url_states(src) for src in registry.get("sources") or [] if isinstance(src, dict)]
    return [dict.fromkeys(candidatas(registry), {"status": "unknown"}), *fuentes]


def probe_targets(registry: dict, skip: set[str]) -> list[str]:
    """URL del registro sin medición útil desde el Perú (estado ``unknown``,
    ``suspected-geoblock`` o ``down``), y antes las candidatas, que esta corrida no pidió: se miden sin
    guardarlas, para que el registro sepa si están geobloqueadas (y las recolecte
    este equipo) o caídas. Hasta ``MAX_PROBES`` y ``MAX_PROBES_PER_HOST`` por servidor."""
    out: list[str] = []
    per_host: Counter = Counter()
    for estados in _estados(registry):
        for u, st in estados.items():
            if st.get("status") not in PROBE_STATUSES or not u.startswith(("https://", "http://")) \
                    or "{" in u or u in skip:
                continue
            host = urlparse(u).netloc.lower()
            if per_host[host] < MAX_PROBES_PER_HOST and u not in out:
                per_host[host] += 1
                out.append(u)
    return out[:MAX_PROBES]


def follow_links(client: httpx.Client | Session, page: dict, rule: dict, seen: set[str]) -> list[dict]:
    """Regla ``follow`` del registro: baja hasta ``max`` enlaces de la página
    que coinciden con ``pattern`` (p. ej. los PDF de un listado). Con
    ``template``, el enlace se arma con lo que captura el patrón (``{1}``: el
    primer grupo), como el ZIP de cada escenario del CENEPRED a partir de su
    número en la lista JSON; con ``order: "desc"``, primero los de número
    mayor (la lista del SIGRID no viene ordenada). Solo enlaces del mismo
    servidor que la página, como en n8n (nodo «Segunda pasada»)."""
    body = page.get("body") or b""
    if page.get("status") != 200 or not body:
        return []
    try:
        pattern = re.compile(str(rule.get("pattern") or ""))
        limit = max(0, min(int(rule.get("max") or 4), MAX_FOLLOW))
    except (re.error, TypeError, ValueError):
        return []
    if not pattern.pattern:
        return []
    template = rule.get("template") if isinstance(rule.get("template"), str) else None
    text = body.decode("utf-8", "replace").replace("\\/", "/")  # JSON escapa las barras
    found: list[str] = []
    for m in pattern.finditer(text):
        cap = m.group(1) if m.groups() else m.group(0)
        if template:
            if not re.fullmatch(r"[A-Za-z0-9._-]{1,64}", cap or ""):
                continue  # lo capturado va dentro de una URL: solo un número o un nombre simple
            cap = template.replace("{1}", cap)
        found.append(cap)
    if rule.get("order") == "desc":
        def num(u: str) -> int:
            d = re.findall(r"\d+", u)
            return int(d[-1]) if d else -1
        found = sorted(dict.fromkeys(found), key=num, reverse=True)
    host = urlparse(page["url"]).netloc.lower()
    links: list[str] = []
    for cap in found:
        if len(links) >= limit:
            break
        url = urljoin(page["url"], html.unescape(cap))
        if url.startswith(("https://", "http://")) and urlparse(url).netloc.lower() == host and url not in seen:
            seen.add(url)
            links.append(url)
    out = []
    for url in links:
        r = fetch(client, url, guess_expect(url))
        r["parent"] = page["url"]
        out.append(r)
    return out


def coen_items(fetched: dict[str, dict], held: set[str] = frozenset()) -> list[dict]:
    """Las publicaciones de los dos feeds del COEN de esta noche (y de sus páginas anteriores), con el lector del sitio (el titular decide qué PDF
    de la página es el suyo, así que tiene que ser el mismo): los avisos primero, luego lo más nuevo,
    sin las que ya están en la copia publicada (``held``)."""
    from enso import documentos

    items: dict[str, dict] = {}
    for url in [*SOURCES["indeci-coen"], *(documentos.feed_page(n) for n in range(2, documentos.MAX_FEED_PAGES + 1))]:
        for it in _coen_feed(fetched.get(url) or {}, url)[0]:
            if documentos._PAGE_RE.match(it.get("link") or ""):
                items.setdefault(it["link"], it)
    newest = sorted((i for link, i in items.items() if link not in held),
                    key=lambda i: str(i.get("published") or ""), reverse=True)
    if len(newest) > MAX_COEN_ITEMS:
        log(f"AVISO COEN: {len(newest)} publicaciones sin su PDF; esta noche se bajan {MAX_COEN_ITEMS}, los avisos primero")
    return sorted(newest, key=lambda i: not documentos.is_bulletin(i))[:MAX_COEN_ITEMS]


def _coen_feed(r: dict, url: str) -> tuple[list[dict], list[str]]:
    """Las publicaciones que interesan de una página bajada de un feed del COEN y las fechas de todas las que traía
    (nada, si no sirvió o no se pudo leer)."""
    from enso.hazardparse import parse_coen

    if r.get("class") != "ok" or not r.get("body"):
        return [], []
    try:
        parsed = parse_coen(r["body"], url)
        return parsed.items, parsed.dates
    except Exception as exc:  # noqa: BLE001 — un feed ilegible no detiene la recolección
        log(f"AVISO {url}: no se pudo leer el feed del COEN ({type(exc).__name__}: {exc})"[:300])
        return [], []


def _coen_back_hours() -> float:
    try:
        return float(os.environ.get("ENSO_COEN_BACK_HOURS") or COEN_BACK_HOURS)
    except ValueError:
        return COEN_BACK_HOURS


def _by_url(rs: Iterable[dict]) -> dict[str, dict]:
    return {r["url"]: r for r in rs}


def coen_pages(client: httpx.Client | Session, fetched: dict[str, dict]) -> list[dict]:
    """Las páginas anteriores del feed de reportes del COEN, hasta llegar a ``COEN_BACK_HOURS`` atrás, a la última
    página o a una que no sirva (el sitio las lee seguidas, hasta la primera que falte)."""
    from enso import documentos

    back = _coen_back_hours()
    out: list[dict] = []
    page = fetched.get(documentos.COEN_FEED) or {}
    for n in range(2, documentos.MAX_FEED_PAGES + 2):
        ages = [a for a in (_hours_since(d, datetime.now(timezone.utc))
                            for d in _coen_feed(page, page.get("url") or "")[1]) if a is not None]
        if not ages:
            log(f"AVISO COEN: la página {n - 1} del feed no trajo publicaciones: no se vuelve más atrás")
            break
        if max(ages) >= back:
            break
        if n > documentos.MAX_FEED_PAGES:
            log(f"AVISO COEN: {documentos.MAX_FEED_PAGES} páginas del feed solo llegan a {max(ages):.0f} h atrás, no a {back:.0f}")
            break
        page = fetch(client, documentos.feed_page(n), "rss")
        out.append(page)
    return out


def _coen_pdf_held(entry: dict, now: datetime) -> bool:
    age = _hours_since(entry.get("fetched_at"), now)
    return bool(entry.get("coen_page") and entry.get("status") == 200 and entry.get("file")
                and age is not None and age < COEN_HELD_HOURS)


def _published(token: str, path: str, ref: str | None = None) -> httpx.Response:
    """Un archivo de la copia ya publicada (rama data-peru) o de la rama ``ref``."""
    r = httpx.get(f"https://api.github.com/repos/{REPO}/contents/{path}", params={"ref": ref or BRANCH}, timeout=30, follow_redirects=True,
                  headers={"Authorization": f"Bearer {token}", "User-Agent": UA, "Accept": "application/vnd.github.raw+json"})
    r.raise_for_status()
    return r


def published_entries(token: str) -> list[dict]:
    """Lo que ya está en la copia publicada, para no bajarlo otra vez. Sin token, o si GitHub no responde, nada: se baja todo."""
    if not token or os.environ.get("ENSO_RELAY_REMOTE"):
        return []
    try:
        return [e for e in _published(token, "index.json").json()["entries"] if isinstance(e, dict)]
    except (httpx.HTTPError, ValueError, KeyError, TypeError) as exc:
        log(f"AVISO no se leyó la copia publicada ({type(exc).__name__}): se baja de nuevo lo que ya tiene")
        return []


def coen_held(entries: list[dict], now: datetime | None = None) -> set[str]:
    """Las publicaciones del COEN cuyo PDF ya está en la copia publicada y seguirá en la de esta noche."""
    return {e["coen_page"] for e in entries if _coen_pdf_held(e, now or datetime.now(timezone.utc))}


def _sinadef_entry(entries: list[dict], now: datetime) -> dict | None:
    for e in entries:
        if e.get("url") == sinadef.TOTALES and e.get("file") and e.get("last_modified") and e.get("counter") == CONTADOR:
            age = _hours_since(e.get("counted_at"), now)
            return e if age is not None and age < CARRY_HOURS else None
    return None


def sinadef_held(entries: list[dict], token: str, now: datetime | None = None) -> dict:
    """La cuenta del SINADEF que ya está publicada, si se hizo hace menos de ``CARRY_HOURS``: con el mismo archivo no se bajan otra
    vez sus 690 MB. Pasado ese tiempo se cuenta de nuevo, aunque el servidor diga que no cambió."""
    e = _sinadef_entry(entries, now or datetime.now(timezone.utc))
    if e is None:
        return {}
    body = _cuerpo_publicado(e, token, "la cuenta publicada del SINADEF", "se baja el archivo entero")
    return {"body": body, "last_modified": e["last_modified"], "counted_at": e["counted_at"]} if body else {}


def _cuerpo_publicado(e: dict, token: str, que: str, entonces: str) -> bytes:
    """Lo que la copia publicada guarda de la entrada ``e``, si llega y coincide con su huella."""
    try:
        body = _published(token, e["file"]).content
    except httpx.HTTPError as exc:
        log(f"AVISO no se leyó {que} ({type(exc).__name__}): {entonces}")
        return b""
    return body if hashlib.sha256(body).hexdigest() == e.get("sha256") else b""


def coen_documents(client: httpx.Client | Session, fetched: dict[str, dict], held: set[str] = frozenset()) -> list[dict]:
    """La página de cada publicación reciente del COEN y el PDF que enlaza, con las URL que pide la actualización
    diaria (``enso.documentos``): el portal del INDECI no responde fuera del Perú."""
    from enso import documentos

    out = []
    for it in coen_items(fetched, held):
        page = fetch(client, it["link"], "html")
        out.append(page)
        if page.get("class") != "ok" or not page.get("body"):
            continue
        pdf = documentos.pdf_link(page["body"].decode("utf-8", "replace"), it.get("title") or "")
        if pdf:
            out.append({**fetch(client, documentos.safe_url(pdf), "pdf", documentos.MAX_PDF_BYTES), "coen_page": it["link"]})
    return out


def _contador() -> str:
    """Con qué programa se hizo una cuenta. Si cambia, la que ya está publicada no vale, aunque el archivo sea el mismo."""
    return huella.de_programas(sinadef.__file__, zip_corrido.__file__)[:16]


CONTADOR = _contador()


class _Contador:
    """El cliente de siempre, para el archivo del SINADEF: cuenta las muertes mientras baja (``hecho``) y devuelve solo el principio
    de la respuesta, que basta para saber si es un ZIP o una página de error. El archivo pesa 690 MB. ``timeout`` vale por lectura:
    una descarga que llega de a poco no lo agota nunca, y a los 45 minutos el vigilante detendría la corrida antes de subir nada."""

    def __init__(self, client: httpx.Client, left: Callable[[], float], before: dict):
        self.client, self.left, self.before, self.hecho = client, left, before, {}
        self.cola = b""  # lo último que llegó en este intento: un ZIP entero acaba con su cierre, de 22 bytes

    def _partes(self, r: httpx.Response) -> Iterator[bytes]:
        for parte in r.iter_raw():
            self.hecho["downloaded"] = r.num_bytes_downloaded
            if self.left() < 0:
                raise sinadef.NoSeCuenta(f"se acabó el plazo con {r.num_bytes_downloaded // 1_000_000} MB bajados")
            if r.num_bytes_downloaded > sinadef.MAX_BYTES:
                raise sinadef.NoSeCuenta(f"la descarga pasa de {sinadef.MAX_BYTES // 1_000_000} MB")
            self.cola = (self.cola + parte[-22:])[-22:]
            yield parte

    def _se_acabo(self, r: httpx.Response) -> Iterator[bytes]:
        """Va después de lo último que llegó: solo se llega aquí si el lector del ZIP pide más. Si llegó entero, no se supo leer, y
        bajarlo otra vez daría lo mismo. Si no, se cortó, y ``fetch`` lo pide de nuevo."""
        if self.cola.startswith(zip_corrido.VACIO):
            raise sinadef.NoSeCuenta(f"llegaron sus {r.num_bytes_downloaded // 1_000_000} MB completos y no se supo leer el ZIP")
        raise httpx.RemoteProtocolError("la descarga se cortó antes de terminar", request=r.request)
        yield

    def get(self, url: str, headers: dict | None = None, **kw) -> httpx.Response:
        # Sin comprimir: descomprimido por ``httpx``, un pedazo chico puede volverse enorme antes de que se mire el plazo.
        with self.client.stream("GET", url, headers={**(headers or {}), "Accept-Encoding": "identity"}, **kw) as r:
            self.hecho, self.cola = {"status": r.status_code}, b""
            partes, inicio = self._partes(r), b""
            while len(inicio) < 65_536 and (parte := next(partes, b"")):
                inicio += parte
            if r.status_code == 200 and detect(inicio) == "zip":
                self.hecho["last_modified"] = r.headers.get("last-modified", "")
                self.hecho.update(self._igual() or self._cuenta(chain([inicio], partes, self._se_acabo(r))))
                inicio = inicio[:4]  # la firma: lo demás ya son líneas de personas
            suyas = [(k, v) for k, v in r.headers.raw if k.lower() not in (b"content-encoding", b"content-length",
                                                                          b"transfer-encoding")]
        return httpx.Response(r.status_code, headers=suyas, content=inicio, request=r.request)

    def _igual(self) -> dict:
        """La cuenta ya publicada, si es del mismo archivo: el servidor dice cuándo lo cambió antes de mandarlo."""
        same = self.hecho["last_modified"] and self.hecho["last_modified"] == self.before.get("last_modified")
        return {k: self.before[k] for k in ("body", "counted_at")} if same else {}

    @staticmethod
    def _cuenta(partes: Iterable[bytes]) -> dict:
        return {"body": json.dumps(sinadef.totales(partes), ensure_ascii=False).encode(), "counted_at": _now_iso()}


def sinadef_totals(session: Session, before: dict | None = None) -> list[dict]:
    """Muertes por mes y departamento, contadas aquí (``enso.sinadef``). Es la única fuente que no se guarda tal cual: su
    archivo trae una línea por persona fallecida, y la rama ``data-peru`` es pública. El archivo se cuenta mientras llega y se
    descarta; al índice va la cuenta, con su propia dirección. ``before``: la que ya está publicada (``sinadef_held``)."""
    mine = copy.copy(session)
    mine.deadline = time.monotonic() + min(SINADEF_S, session.left())
    mine.client = counter = _Contador(session.client, mine.left, before or {})
    r = {"status": None, "fetched_at": _now_iso(), "elapsed_s": 0.0}
    try:
        r = fetch(mine, sinadef.URL, "zip")
        if counter.hecho.get("body"):
            r.update(counter.hecho, detected="json", bytes=len(counter.hecho["body"]), counter=CONTADOR)
    except Exception as exc:  # noqa: BLE001 — un archivo que cambió o que no cabe no puede costar la copia de las demás fuentes
        why = exc if isinstance(exc, sinadef.NoSeCuenta) else type(exc).__name__
        r.update(counter.hecho, body=b"", **{"class": "empty", "error": f"no se pudo contar: {why}"[:200]})
    if r.get("error"):  # el texto de un error ajeno puede repetir lo que trae el archivo: hasta una línea entera
        r["error"] = sinadef.motivo(r)
    if r["status"] is None and "last_modified" in counter.hecho:  # ya estaba llegando el ZIP
        r["error"] = f"la descarga se cortó con {counter.hecho['downloaded'] // 1_000_000} MB bajados ({r['error']})"
    return [{**r, "url": sinadef.TOTALES}]


def desvios(session: Session, published: list[dict], token: str, fetched: dict[str, dict]) -> list[dict]:
    """El desvío que Provías escribe para cada vía cortada (``enso.desvios_escritos``). Como con el SINADEF, no se guarda lo que responde su
    servidor sino un resumen, con su propia dirección. Parte del ya publicado, para no perder lo leído de los cierres que siguen."""
    mine = copy.copy(session)
    mine.deadline = time.monotonic() + min(desvios_escritos.PLAZO_S, session.left())
    started = time.monotonic()
    r = {"url": desvios_escritos.RESUMEN, "status": None, "fetched_at": _now_iso(), "body": b""}
    try:
        e = next((e for e in published if e.get("url") == desvios_escritos.RESUMEN and e.get("file")), None)
        before = _cuerpo_publicado(e, token, "el resumen publicado de los desvíos", "se empieza de nuevo") if e else b""
        body = desvios_escritos.noche(lambda u: fetch(mine, u, "json"), before, fetched.get(desvios_escritos.PROVIAS),
                                      queda=mine.left, espera=time.sleep)
        r.update({"status": 200, "class": "ok", "detected": "json", "body": body, "bytes": len(body)})
    except Exception as exc:  # noqa: BLE001 — una lista que cambió no puede costar la copia de las demás fuentes
        why = exc if isinstance(exc, desvios_escritos.NoSeSabe) else type(exc).__name__
        r.update({"class": "empty", "error": f"no se leyeron los desvíos: {why}"[:200]})
    return [{**r, "elapsed_s": round(time.monotonic() - started, 1)}]


def con_desvios(session: Session, keep: Callable, meta: dict, published: list[dict], token: str, results: dict) -> None:
    """Los desvíos, si el registro trae la lista del mapa. Con quitarla de ahí se apagan sin actualizar este equipo."""
    if desvios_escritos.PROVIAS in meta:
        keep(desvios_escritos.GRUPO, desvios(session, published, token, _by_url(chain.from_iterable(results.values()))))


def _baja_glp(session: Session) -> Callable[[dict, bool, glp_red.Medida], glp_red.Lectura]:
    """El pedido de la nube (``glp_red``), sin pasar una verificación antirobots."""
    def baja(marca: dict, quieta: bool, medida: glp_red.Medida) -> glp_red.Lectura:
        if not session.robots:
            return glp_red.descarga(marca, quieta, medida=medida)
        if session.robots.allowed(glp_red.ARCHIVO) is not True:
            raise glp_red.NoLlego("negado", "en lugar de robots.txt hay una verificación antirobots")
        return glp_red.descarga(marca, quieta, medida=medida, turno=session.robots.pace)
    return baja


def glp(session: Session, token: str) -> list[dict]:
    """La lista de precios de GLP, contada aquí (``enso.tablero.glp_equipo``). Como con el SINADEF, lo que llega no se guarda ni sube: trae
    una línea por grifo, con su dueño. Apagada, o sin poder leer su interruptor en GitHub, no hay grupo."""
    def trae(rama: str, ruta: str) -> dict:
        if not token or os.environ.get("ENSO_RELAY_REMOTE"):
            raise LookupError("sin GitHub")
        return _published(token, ruta, rama).json()

    started = time.monotonic()
    r = {"url": glp_equipo.RESUMEN, "status": None, "fetched_at": _now_iso(), "body": b""}
    try:
        cuentas = glp_equipo.noche(Path(__file__).resolve().parents[2] / glp_equipo.MEMORIA, datetime.now(LIMA), trae, _baja_glp(session),
                                   min(GLP_S, session.left() - PROBE_MIN_LEFT_S))  # lo demás es para medir las fuentes, que va después
        body = json.dumps(cuentas, separators=(",", ":")).encode()
        r.update({"status": 200, "class": "ok", "detected": "json", "body": body, "bytes": len(body)})
    except glp_equipo.Apagada as exc:
        log(f"GLP: {exc}")
        return []
    except Exception as exc:  # noqa: BLE001 — una lista que cambió no puede costar la copia de las demás fuentes
        r.update({"class": "empty", "error": glp_equipo.error(exc)})
    return [{**r, "elapsed_s": round(time.monotonic() - started, 1)}]


def con_glp(session: Session, keep: Callable[[str, list[dict]], object], token: str) -> None:
    if rs := glp(session, token):
        keep(glp_equipo.GRUPO, rs)


def usable(entry: dict) -> bool:
    """Una entrada sirve si esta corrida la guardó en files/: el sitio
    (enso.fetch.Relay) ignora las demás, aunque hayan respondido 200 (vacías,
    antirobots o demasiado grandes). Las copias conservadas de noches
    anteriores (``carried``) no cuentan como respuesta de esta noche."""
    return entry.get("status") == 200 and bool(entry.get("file")) and not entry.get("carried")


# --- Descarga y control del contenido ----------------------------------------------

#: Extensión del archivo guardado según el formato detectado (las que acepta enso.fetch.Relay).
EXT = {"pdf": ".pdf", "json": ".json", "jsonfeed": ".json", "rss": ".xml", "atom": ".xml", "rdf": ".xml",
       "xml": ".xml", "text": ".txt", "zip": ".zip"}


class Session:
    """Una corrida: el cliente HTTP, el plazo y los servidores que no responden.

    Un servidor que no contesta (tiempo de espera, conexión, DNS, TLS) recibe
    un solo intento por URL desde su primer fallo y se omite tras el segundo.
    Pasado el plazo no se pide nada más. Así, con todas las fuentes caídas,
    la corrida termina y sube el latido antes del vigilante de 45 minutos.
    robots.txt se respeta (RFC 9309, ``enso.reach.Robots``): una ruta que
    prohíbe no se pide, y si robots.txt no responde (sin conexión, 5xx o una
    verificación antirobots en su lugar) no se pide nada a ese servidor. Lo
    mismo vale para cada salto de una redirección (``enso.reach.get_checked``)."""

    def __init__(self, client: httpx.Client, budget_s: float | None = None, robots: bool = True):
        self.client = client
        self.deadline = time.monotonic() + budget_s if budget_s is not None else None
        self.budget_s = budget_s
        self.down: Counter = Counter()
        self.robots = Robots(client) if robots else None

    def left(self) -> float:
        return float("inf") if self.deadline is None else self.deadline - time.monotonic()


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _elapsed(cls: str, started: float) -> float:
    """Lo que tardó un pedido fallido. De un nombre sin dirección no se dice: uno de la red local falla antes que uno que no existe."""
    return 0.0 if cls == "dns" else round(time.monotonic() - started, 1)


def _stopped_at(url: str, hop: str, cls: str, why: str) -> dict:
    """Lo que se publica de una redirección que no se siguió."""
    shown = public_hop(url, hop, cls)
    return {"hop": shown, "error": f"redirige a {shown} y no se pide: {why}"[:300]} if shown else {"error": HIDDEN}


def fetch(client: httpx.Client | Session, url: str, expect: str | None = None, max_bytes: int = MAX_BYTES) -> dict:
    s = client if isinstance(client, Session) else Session(client, robots=False)
    started = time.monotonic()
    host = urlparse(url).netloc.lower()
    out: dict = {"url": url, "status": None, "fetched_at": _now_iso(), "body": b""}
    if expect:
        out["expect"] = expect
    if s.left() <= 0:
        return {**out, "elapsed_s": 0.0, "skipped": "plazo",
                "error": f"no se pidió: la corrida pasó su plazo de {(s.budget_s or 0) / 60:.0f} min"}
    if s.down[host] >= 2:
        return {**out, "elapsed_s": 0.0, "skipped": "servidor",
                "error": "no se pidió: el servidor no respondió a las URL anteriores"}
    if s.robots is not None:
        allowed = s.robots.allowed(url)
        if allowed is False:
            return {**out, "elapsed_s": round(time.monotonic() - started, 1), "skipped": "robots",
                    "class": "robots", "error": "robots.txt no permite la ruta: no se pide"}
        if allowed is None:
            # RFC 9309 §2.3.1.4: robots.txt inalcanzable (sin conexión, 5xx o una verificación
            # antirobots en su lugar) equivale a «todo prohibido»: esta noche no se pide nada a
            # ese servidor. La clase del intento queda como medición desde el Perú.
            cls = s.robots.failure(url) or "connect"
            return {**out, "elapsed_s": _elapsed(cls, started), "skipped": "robots-sin-respuesta",
                    "class": cls, "error": f"robots.txt sin respuesta ({cls}): no se pide nada a este servidor"}
    err = ""
    attempts = 1 if s.down[host] else 3
    for attempt in range(attempts):
        try:
            # get_checked espera el Crawl-delay de una entidad pública del Perú antes de cada salto (``Robots.pace``).
            r, hop, verdict = get_checked(s.client, url, s.robots)
        except httpx.HTTPError as exc:
            err = f"{type(exc).__name__}: {exc}"[:200]
            if attempt + 1 < attempts and s.left() > 0:
                time.sleep(3 * (attempt + 1))
                continue
            break
        s.down.pop(host, None)
        if hop:
            # Cada salto de una redirección pasa por robots.txt, como la URL pedida: uno que prohíbe, o un
            # servidor cuyo robots.txt no responde, no se pide.
            cls = "robots" if verdict is False else (s.robots.failure(hop) or "connect")
            why = "robots.txt no lo permite" if verdict is False else f"su robots.txt no respondió ({cls})"
            return {**out, "status": r.status_code, "elapsed_s": _elapsed(cls, started),
                    "skipped": "robots" if verdict is False else "robots-sin-respuesta", "class": cls, **_stopped_at(url, hop, cls, why)}
        body = r.content
        ct = r.headers.get("content-type", "")
        cls, detected, why = judge(r.status_code, body, ct, expect, headers=r.headers)
        out.update({"status": r.status_code, "content_type": ct, "bytes": len(body), "class": cls,
                    "elapsed_s": round(time.monotonic() - started, 1), "fetched_at": _now_iso()})
        if detected != "empty":
            out["detected"] = detected
        if len(body) > max_bytes:
            out["error"] = f"más de {max_bytes // 1_000_000} MB: no se guarda"
        elif cls == "ok":
            out["body"] = body
            if detected == "json":
                out.update(feature_counts(body))
        elif why:
            out["error"] = why
        return out
    s.down[host] += 1
    cls = classify(None, b"", err)
    return {**out, "error": err, "class": cls, "fetched_at": _now_iso(), "elapsed_s": _elapsed(cls, started)}


def feature_counts(body: bytes) -> dict:
    """Una capa de un servidor GIS (GeoJSON de WFS o de ArcGIS): cuántos elementos trae y cuántos dice tener.
    Vacía puede ser normal (ningún aviso); con menos de los que tiene, quedó cortada por el límite del pedido."""
    try:
        data = error_con_200.lee_json(body)
    except ValueError:
        return {}
    if not isinstance(data, dict) or data.get("type") != "FeatureCollection" or not isinstance(data.get("features"), list):
        return {}
    out: dict = {"features": len(data["features"])}
    total = data.get("totalFeatures", data.get("numberMatched"))
    if isinstance(total, int) and not isinstance(total, bool):
        out["total"] = total
        if total > out["features"]:
            out["note"] = f"truncado: {out['features']} de {total}"
    return out


def _pdf_link(html: str, page_url: str) -> str | None:
    """Enlace al PDF en una página de descarga del portal: el mismo lector que la actualización diaria."""
    return peru.download_button(html, page_url)


def enfen_documents(client: httpx.Client | Session, pages: list[dict], today: date | None = None) -> list[dict]:
    """Del listado del ENFEN: el PDF del comunicado más reciente y del
    anterior, y los sondeos de los números siguientes que hace la
    actualización diaria (``enso.observatory._probe_communique``): hasta
    ``PROBE_AHEAD`` (6) números después del último del listado, y en enero el
    n.º 01 del año nuevo; ``PROBE_MAX_MISSES`` (dos) ausencias seguidas cortan.
    Cada número se busca como PDF en la réplica de la DHN y, si no está, por su
    página de descarga. Cuando una URL es una página de descarga, también baja
    el PDF que enlaza y lo registra con la URL de la página como alias, para
    que la actualización diaria lo encuentre con la misma URL que pide."""
    from enso import reports

    # El listado de informes técnicos (cuando el registro lo manda a este equipo) no es de comunicados: no se lee
    # como tal ni lleva la meta «comunicado», que diría «HTTP 200» si fallan los de comunicados; lo usa enfen_informes.
    informes = next((p for p in pages if p.get("url") == reports.INFORMES_PAGE), None)
    pages = [p for p in pages if p is not informes]
    # Todos los listados, no el primero que responde: la API de WordPress se quedó en el N° 13-2026 mientras
    # el listado del portal ya trae el 18 (el mismo cruce que hace la actualización diaria).
    listings = []
    for p in pages:
        if p.get("status") == 200 and p["body"]:
            try:
                text = p["body"].decode("utf-8", errors="replace")
                if text.lstrip().startswith("["):
                    listings.append([i for i in peru.parse_enfen_wp_posts(text).data if i.get("url")])
                else:
                    listings.append(peru.parse_enfen_listing(text).data)
            except (FormatChanged, ValueError):
                continue
    listing = merge_enfen_listings(*listings)
    oficial = [i for i in listing if i.get("kind", "oficial") == "oficial"]
    if not oficial:  # ningún listado respondió o se pudo leer: la meta queda declarada, con la causa de cada uno
        for p in pages:
            p["goal"] = "comunicado"
    newest = {_clean_wpdm(u) for u in _communique_urls(oficial[0])} if oficial else set()
    goal = f"comunicado {oficial[0]['number']:02d}-{oficial[0]['year']}" if oficial else None
    out: list[dict] = []
    got: dict[str, dict] = {}

    def take(url: str) -> bool:
        """Pide la URL (y el PDF que enlaza si es una página de descarga), una vez cada una. Dice si trajo un PDF
        o el enlace a uno: lo que el sondeo de la actualización diaria cuenta como hallado."""
        if url in got:
            return False
        r = got[url] = fetch(client, url, guess_expect(url))
        out.append(r)
        if url in newest:
            r["goal"] = goal
        body = r["body"]
        if r.get("status") == 200 and body and body[:5] != b"%PDF-":
            link = _pdf_link(body.decode("utf-8", "replace"), url)
            link = link and _clean_wpdm(link)
            if link and link != url:
                if link not in got:
                    got[link] = fetch(client, link, "pdf")
                    out.append(got[link])
                pdf = got[link]
                pdf["aliases"] = [*pdf.get("aliases", []), url]
                if url in newest:
                    pdf["goal"] = goal
            return bool(link)
        return r.get("class") == "ok" and body[:5] == b"%PDF-"

    for url in [_clean_wpdm(u) for i in oficial[:2] for u in _communique_urls(i)]:
        take(url)
    if oficial:
        y, n = oficial[0]["year"], oficial[0]["number"]
        today = today or datetime.now(LIMA).date()
        probes = [(today.year, 1)] if today.month == 1 and y < today.year else []
        probes += [(y, n + k) for k in range(1, PROBE_AHEAD + 1)]
        misses = 0
        for py, pn in probes:
            if misses >= PROBE_MAX_MISSES:
                break
            found = take(f"{peru.DHN_BASE}/Archivos/oceanografia/enfen/comunicado-oficial/{pn:02d}-{py}.pdf") or \
                take(f"{ENFEN_BASE}/download/comunicado-oficial-enfen-n-{pn:02d}-{py}/")
            misses = 0 if found else misses + 1
    if goal and not any(r.get("goal") == goal for r in out):  # el comunicado no trae URL que bajar
        out.append({"url": oficial[0].get("url") or "", "goal": goal, "status": None, "body": b"",
                    "error": "sin URL del PDF", "class": "empty", "elapsed_s": 0.0})
    out += enfen_informes(client, listing=informes)
    return out


def enfen_informes(client: httpx.Client | Session, keep: int = 2, listing: dict | None = None) -> list[dict]:
    """Listado de informes técnicos del ENFEN y los PDF de los ``keep`` más recientes, con la URL que cita el
    comunicado: el portal no responde fuera del Perú y la réplica de la DHN pide verificación humana.
    ``listing``: el listado ya pedido en el grupo del registro (que lo asigna a este equipo cuando Actions no lo
    alcanza), para no pedirlo dos veces; ya está en el índice, así que no se devuelve otra vez."""
    from enso import reports

    out = []
    if listing is None:
        listing = fetch(client, reports.INFORMES_PAGE, "html")
        out.append(listing)
    if listing.get("status") != 200 or not listing["body"]:
        listing["goal"] = "informe técnico"  # la meta queda declarada, con la causa de este intento
        return out
    entries = reports.informe_entries(listing["body"].decode("utf-8", "replace"))
    for k, e in enumerate(sorted(entries, key=lambda e: e.get("dataTo") or "", reverse=True)[:keep]):
        goal = f"informe técnico {e['n']:02d}-{e['year']}" if k == 0 else None
        r = fetch(client, e["url"], "pdf", max_bytes=MAX_INFORME_BYTES)
        r["goal"] = goal
        out.append(r)
        if r.get("status") == 200 and r["body"] and r["body"][:5] != b"%PDF-":
            link = _pdf_link(r["body"].decode("utf-8", "replace"), e["url"])
            if link and _clean_wpdm(link) != e["url"]:
                pdf = fetch(client, _clean_wpdm(link), "pdf", max_bytes=MAX_INFORME_BYTES)
                pdf["aliases"] = [e["url"]]
                pdf["goal"] = goal
                out.append(pdf)
    if not entries:
        out.append({"url": reports.INFORMES_PAGE, "goal": "informe técnico", "status": None, "body": b"",
                    "error": "el listado no trae informes", "class": "empty", "elapsed_s": 0.0})
    return out


def imarpe_repository(client: httpx.Client | Session, fetched: dict[str, dict], enfen_goals: set[str]) -> list[dict]:
    """Del repositorio del IMARPE (DSpace), lo que la actualización diaria le pide, con las mismas URL
    (``enso.feeds.imarpe_repo``), porque desde Actions no responde: sus búsquedas de comunicados, informes técnicos
    y boletines BS-OBP; los paquetes de archivos (``bundles``) de los ítems que lee; y el PDF ORIGINAL del
    comunicado y del informe técnico más recientes del repositorio y de los que son meta del ENFEN esta noche (por
    la búsqueda por número, como ``communique_pdf`` e ``informe_pdf``), y de cada boletín listado que el sitio
    puede no tener. Un PDF del repositorio con el número de una meta del ENFEN la cumple. ``fetched``: lo ya bajado
    esta noche, por URL (una búsqueda que el registro manda a este equipo no se pide dos veces)."""
    from enso.feeds import imarpe_bsobp
    from enso.feeds import imarpe_repo as repo

    out: list[dict] = []
    got = dict(fetched)

    def get(url: str, expect: str, max_bytes: int = MAX_BYTES) -> dict:
        if url not in got:
            got[url] = fetch(client, url, expect, max_bytes)
            out.append(got[url])
        return got[url]

    def parsed(r: dict, parser) -> list[dict]:
        if r.get("class") != "ok" or not r.get("body"):
            return []
        try:
            return parser(error_con_200.lee_json(r["body"]))
        except (ValueError, KeyError, TypeError, AttributeError):
            log(f"AVISO {r['url']}: el JSON no tiene la forma de DSpace (revisar enso/feeds/imarpe_repo.py)")
            return []

    def pdf(r: dict) -> bool:
        return r.get("detected") == "pdf" and bool(r.get("body"))

    def follow(search: str, ident, want: tuple[int, int], goal: str) -> None:
        """El primer PDF que se baja del ítem que es exactamente ``want``, en el orden de la actualización diaria."""
        for it in parsed(get(search, "json"), repo.parse_search):
            if ident(it["title"]) != want:
                continue
            for f in parsed(get(repo.bundles_url(it["uuid"]), "json"), repo.parse_bundles):
                r = get(f["url"], "pdf", MAX_INFORME_BYTES)
                if pdf(r):
                    if goal in enfen_goals:
                        r["goal"] = goal
                    return

    def numbers(prefix: str, items: list[dict], ident) -> list[tuple[int, int]]:
        """Los números que se siguen: las metas del ENFEN de esta noche y el más reciente del repositorio."""
        want = [(int(m.group(2)), int(m.group(1))) for g in sorted(enfen_goals)
                if (m := re.fullmatch(re.escape(prefix) + r" (\d+)-(\d{4})", g))]
        mine = [x for x in (ident(it["title"]) for it in items) if x]
        return list(dict.fromkeys(want + ([max(mine)] if mine else [])))

    communique_list, informe_list = repo.listing_urls()
    communiques = parsed(get(communique_list, "json"), repo.parse_search)
    informes = parsed(get(informe_list, "json"), repo.parse_search)
    weekly = parsed(get(repo.search_url(imarpe_bsobp.QUERY, imarpe_bsobp.LIST_SIZE), "json"), repo.parse_search)
    for y, n in numbers("comunicado", communiques, repo.communique_id):
        follow(repo.communique_search_url(y, n), repo.communique_id, (y, n), f"comunicado {n:02d}-{y}")
    # ``informes`` lee los paquetes de todos los informes listados (de ahí saca la URL del PDF y su fecha de corte).
    for it in informes:
        if repo.informe_id(it["title"]):
            get(repo.bundles_url(it["uuid"]), "json")
    for y, n in numbers("informe técnico", informes, repo.informe_id):
        follow(repo.informe_search_url(y, n), repo.informe_id, (y, n), f"informe técnico {n:02d}-{y}")
    # La actualización diaria lee del primer PDF los boletines que no tiene, hasta MAX_NEW por noche: tras una
    # pausa se pone al día en varias noches. Este equipo no sabe cuáles leyó; el historial del kit sí los tiene
    # (y el sitio no los vuelve a pedir), así que se bajan los listados que no están en él (hasta LIST_SIZE).
    read = {(b.get("year"), b.get("number")) for b in imarpe_bsobp.load_seed()}
    for it in imarpe_bsobp.bulletins(weekly):
        if (it["year"], it["number"]) in read:
            continue
        files = parsed(get(repo.bundles_url(it["uuid"]), "json"), repo.parse_bundles)
        if files:
            get(files[0]["url"], "pdf", MAX_INFORME_BYTES)
    return out


def goals(entries: list[dict]) -> dict[str, bool]:
    """Lo que la recolección debe lograr, más allá de cuántas URL respondieron: el PDF del comunicado más
    reciente y el del informe técnico más reciente. «enfen-docs 4/8» no dice si faltó justo uno de esos dos;
    esto sí, y la actualización diaria lo convierte en advertencia."""
    out: dict[str, bool] = {}
    for e in entries:
        if e.get("goal"):
            out[e["goal"]] = out.get(e["goal"], False) or (e.get("detected") == "pdf" and bool(e.get("file")))
    return out


def goal_detail(entries: list[dict]) -> dict[str, dict]:
    """Por qué se logró o no cada meta: la entrada que guardó el PDF o, si ninguna, el último intento (su clase,
    estado HTTP y motivo). Así el sitio distingue «el servidor rechazó al equipo» (antirobots, 403) de «no se
    intentó» (plazo, robots.txt) y de «demasiado grande»."""
    out: dict[str, dict] = {}
    for e in entries:
        g = e.get("goal")
        if not g or out.get(g, {}).get("saved"):
            continue
        out[g] = {"url": e.get("url"), "saved": e.get("detected") == "pdf" and bool(e.get("file")),
                  **{k: e[k] for k in ("class", "status", "error", "skipped", "bytes") if e.get(k) not in (None, "")}}
    return out


def _log_fetch(r: dict) -> None:
    note = r.get("error") or ("" if r.get("class") in (None, "ok") else r["class"])
    if not note and "features" in r:
        note = r.get("note") or f"{r['features']} elementos"
    status = "—" if r.get("status") is None else r["status"]  # no se pidió (robots.txt, plazo) o no respondió
    log(f"{status!s:>4} {r.get('bytes', 0):>9} B {r['elapsed_s']:>5}s {r['url']} {note}")


def probe_registry(registry: dict, skip: set[str], session: Session) -> dict[str, dict]:
    """Mide desde el Perú las URL de ``probe_targets`` (``tools.probe_sources``:
    el mismo clasificador y la misma lectura de robots.txt que en Actions).
    ``ENSO_PERU_PROBES=0`` lo desactiva."""
    targets = probe_targets(registry, skip) if os.environ.get("ENSO_PERU_PROBES", "1") != "0" else []
    if not targets:
        return {}
    if session.left() < PROBE_MIN_LEFT_S:
        log(f"no se miden {len(targets)} URL del registro: no queda tiempo en esta corrida")
        return {}
    try:
        from tools.probe_sources import probe
        got = probe(targets, "peru-server", timeout=20.0, tambien=candidatas(registry))
    except Exception as exc:  # una medición fallida no detiene la recolección
        log(f"AVISO no se pudieron medir las URL del registro: {type(exc).__name__}: {exc}"[:300])
        return {}
    for url, rec in got.items():
        log(f"medición {rec.get('class'):>9} {rec.get('http')!s:>4} {url}")
    counts = Counter(r.get("class") for r in got.values())
    log(f"mediciones desde el Perú: {len(got)} URL del registro ("
        + ", ".join(f"{k} {v}" for k, v in sorted(counts.items())) + ")")
    return got


def senamhi_con_clave(session: Session, keep: Callable[[str, list[dict]], object]) -> None:
    """La copia de la API del SENAMHI (``enso.senamhi_copia``). Sin clave en este equipo no hay grupo: el resumen no cuenta una
    fuente que nadie pidió."""
    if copia := senamhi_copia.copia(session.client, session.robots, os.environ.get(senamhi_api.ENV), session.left):
        keep(senamhi_copia.GRUPO, copia)


def collect(out: Path, *, budget_min: float | None = None) -> dict:
    """Descarga todo en ``out`` (index.json + files/). Devuelve el índice."""
    files = out / "files"
    files.mkdir(parents=True, exist_ok=True)
    entries = []
    token = os.environ.get("GITHUB_TOKEN", "").strip()
    registry, reg_info = load_registry_info(token)
    published = published_entries(token)
    groups, follow = plan(registry)
    meta = url_info(registry)
    log(describe_registry(reg_info))
    if reg_info.get("origin") != "github" and (reg_info.get("age_days") or 0) > REGISTRY_OLD_DAYS:
        log(f"AVISO el registro de fuentes usado tiene {reg_info['age_days']} días: "
            "actualizar el kit o revisar el acceso a GitHub")
    recheck = sorted(robots_disallowed(registry) & {u for urls in SOURCES.values() for u in urls})
    planned = {u for urls in groups.values() for u in urls}
    budget = budget_min
    if budget is None:
        try:
            budget = float(os.environ.get("ENSO_COLLECT_BUDGET_MIN") or COLLECT_BUDGET_MIN)
        except ValueError:
            budget = COLLECT_BUDGET_MIN
    with only_public(httpx.Client(timeout=40.0, follow_redirects=True, headers={"User-Agent": UA}, verify=ssl_context())) as client:
        session = Session(client, budget * 60)
        results: dict[str, list[dict]] = {}
        seen: set[str] = set()

        def get(group: str, url: str, expect: str | None, **extra: str) -> dict:
            seen.add(url)
            r = fetch(session, url, expect)
            if meta.get(url, {}).get("source"):
                r["source"] = meta[url]["source"]
            r.update(extra)
            results.setdefault(group, []).append(r)
            _log_fetch(r)
            return r

        def keep(group: str, rs: list[dict]) -> list[dict]:
            results[group] = rs
            for r in rs:
                _log_fetch(r)
                seen.add(r["url"])
            return rs

        for group, urls in groups.items():
            results.setdefault(group, [])
            for u in urls:
                if u in seen:
                    continue
                info = meta.get(u, {})
                if get(group, u, info.get("expect") or guess_expect(u)).get("class") == "ok":
                    continue
                # La URL principal no sirvió: sus alternativas del registro, en orden.
                for alt, alt_expect in info.get("alts", []):
                    if alt not in seen and alt not in planned and get(group, alt, alt_expect, alt_of=u).get("class") == "ok":
                        break
        docs = keep("enfen-docs", enfen_documents(session, results.get("enfen", [])))
        fetched = _by_url(chain.from_iterable(results.values()))
        keep("imarpe-repo", imarpe_repository(session, fetched, {d["goal"] for d in docs if d.get("goal")}))
        fetched.update(_by_url(keep("coen-paginas", coen_pages(session, fetched))))
        keep("coen-docs", coen_documents(session, fetched, coen_held(published)))
        linked =[d for rs in list(results.values()) for r in rs if r["url"] in follow
                  for d in follow_links(session, r, follow[r["url"]], seen)]
        for r in linked:
            _log_fetch(r)
        if linked:
            results["enlaces"] = linked
        senamhi_con_clave(session, keep)
        keep("minsa-defunciones", sinadef_totals(session, sinadef_held(published, token)))
        con_desvios(session, keep, meta, published, token, results)
        con_glp(session, keep, token)
        probes = probe_registry(registry, seen, session)
    for group, rs in results.items():
        for r in rs:
            body = r.pop("body", b"")
            if body and r.get("status") == 200 and r.get("class", "ok") == "ok":
                sha = hashlib.sha256(body).hexdigest()
                name = f"files/{sha[:16]}{EXT.get(r.get('detected', ''), '.html')}"
                (out / name).write_bytes(body)
                r.update({"file": name, "sha256": sha})
            elif r.get("status") == 200 and not r.get("error"):
                r["error"] = "respuesta vacía"
            r["group"] = group
            entries.append(r)
    skipped = Counter(e["skipped"] for e in entries if e.get("skipped"))
    if skipped.get("plazo") or skipped.get("servidor") or skipped.get("robots-sin-respuesta"):
        down = sorted({urlparse(e["url"]).netloc for e in entries if e.get("skipped") == "robots-sin-respuesta"})
        log(f"AVISO no se pidieron {skipped['plazo'] + skipped['servidor'] + skipped['robots-sin-respuesta']} URL: "
            f"{skipped['servidor']} de servidores que no respondían, {skipped['robots-sin-respuesta']} de servidores "
            f"cuyo robots.txt no respondió ({', '.join(down) or 'ninguno'}) y {skipped['plazo']} por el plazo "
            f"de {budget:.0f} min")
    met = goals(entries)
    for g, ok in met.items():
        if not ok:
            log(f"AVISO no se pudo guardar el PDF del {g}: revisar las líneas de enfen-docs de arriba")
    # El registro las daba por prohibidas: lo que dijo su robots.txt esta noche (se pidieron solo si lo permite).
    rechecked = {e["url"]: "prohibida" if e.get("class") == "robots" else
                 "sin respuesta" if e.get("skipped") == "robots-sin-respuesta" else "permitida"
                 for e in entries if e.get("url") in recheck and not e.get("alt_of")}
    for url, verdict in rechecked.items():
        log(f"robots.txt de {url} (el registro la daba por prohibida): {verdict}")
    index = {
        "schema": "enso-relay/1",
        "collected_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        # Sin el nombre del equipo: la rama es pública y suele llevar el de la persona que lo usa.
        "collector": {"tz": "America/Lima", "contract": COLLECTOR_CONTRACT},
        "registry": reg_info,
        "entries": entries,
        "summary": {g: f"{sum(1 for e in entries if e['group'] == g and usable(e))}/"
                       f"{sum(1 for e in entries if e['group'] == g)}" for g in results},
    }
    if met:
        index["goals"] = met
        index["goal_detail"] = goal_detail(entries)
    if rechecked:
        index["robots_recheck"] = rechecked
    if probes:
        index["probes"] = probes
    (out / "index.json").write_text(json.dumps(index, indent=1, ensure_ascii=False), encoding="utf-8")
    return index


def causa(e: dict) -> str:
    """Por qué no sirvió un pedido hecho aquí, de la lista de ``enso.causas``. Desde un solo lugar, un rechazo queda sin diagnóstico."""
    return causas.diagnostica(str(e.get("url") or ""), None, causas.de_intento(e))


def heartbeat(idx: dict, result: str) -> dict:
    """Latido de una corrida. Se sube siempre que GitHub responde, aunque
    ninguna fuente lo haga: así el sitio distingue «el recolector no corre»
    (latido viejo) de «las instituciones no responden ni desde el Perú»
    (latido reciente con ``result`` = ``sin-fuentes``). Dice también qué
    registro de fuentes se usó y qué midió desde el Perú."""
    entries = idx.get("entries") or []
    ok = sum(1 for e in entries if usable(e))
    hb = {
        "schema": "enso-relay-heartbeat/1",
        "at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "result": result,
        "reachable": f"{ok}/{len(entries)}",
        "summary": idx.get("summary") or {},
        "failures": [{**{k: e[k] for k in ("url", "status", "class", "error") if e.get(k) is not None}, "causa": causa(e)}
                     for e in entries if not usable(e) and not e.get("carried")][:40],
        "collector": idx.get("collector") or {},
        "registry": idx.get("registry") or {},
    }
    if idx.get("probes"):
        hb["probes"] = dict(sorted(Counter(r.get("class") for r in idx["probes"].values()).items()))
    return hb


def push_heartbeat(hb: dict, token: str) -> None:
    """Sube solo el latido y deja intacta la última copia buena."""
    with tempfile.TemporaryDirectory() as tmp:
        (Path(tmp) / HEARTBEAT).write_text(json.dumps(hb, indent=1, ensure_ascii=False), encoding="utf-8")
        push(Path(tmp), token, replace=False,
             message=f"relay: latido {hb['at']} ({hb['result']}, {hb['reachable']} fuentes)")


def _hours_since(iso: object, now: datetime) -> float | None:
    try:
        when = datetime.fromisoformat(str(iso).replace("Z", "+00:00"))
    except ValueError:
        return None
    if when.tzinfo is None:
        when = when.replace(tzinfo=timezone.utc)
    return (now - when).total_seconds() / 3600


def _copia_buena(previous: Path, p: dict) -> bytes | None:
    """Lo guardado en la rama para la entrada ``p``, o ``None`` si falta, no coincide con su huella o es un mensaje de
    error: un equipo sin actualizar pudo guardarlo anoche como si fuera la copia buena."""
    try:
        body = (previous / p["file"]).read_bytes()
    except OSError:
        return None
    if hashlib.sha256(body).hexdigest() != p["sha256"] or any(error_con_200.lee(body, str(p.get("detected") or ""))):
        return None
    return body


def carry_forward(snapshot: Path, previous: Path, now: datetime | None = None) -> int:
    """Conserva en ``snapshot`` las copias buenas de ``previous`` (la rama tal
    como está) de las URL que esta noche no sirvieron o no se pidieron, si son
    de menos de ``CARRY_HOURS`` (contadas desde su descarga original): la
    entrada anterior con su fecha, ``carried: true`` y lo que pasó esta noche
    en ``last_attempt``, como en n8n. No se conservan las URL que robots.txt
    no permite, ni las de una fuente que esta noche respondió por otra URL (el
    sitio pide primero la principal y tomaría la copia vieja). Actualiza
    index.json y el latido de ``snapshot`` y devuelve cuántas conservó.

    Solo corre cuando se sube una copia nueva. Si no respondió ninguna fuente,
    ``push_heartbeat`` deja la copia anterior intacta, con su ``collected_at``:
    el sitio la usa hasta 7 días y, pasadas 36 horas, abre el aviso
    «relay-sources-down» (con una copia nueva cada noche no se abriría nunca)."""
    try:
        old = json.loads((previous / "index.json").read_text(encoding="utf-8"))
        idx = json.loads((snapshot / "index.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return 0
    if not isinstance(old, dict) or old.get("schema") != "enso-relay/1" or not isinstance(old.get("entries"), list):
        return 0
    now = now or datetime.now(timezone.utc)
    entries = idx.get("entries") or []
    fresh = [e for e in entries if usable(e)]
    covered = {u for e in fresh for u in [e.get("url"), *(e.get("aliases") or [])]}
    fresh_sources = {e["source"] for e in fresh if e.get("source")}
    no_carry = set(idx.get("not_requested") or []) | {e.get("url") for e in entries if e.get("class") == "robots"}
    tonight = {e.get("url"): k for k, e in enumerate(entries)}
    extra: list[dict] = []
    kept = 0
    for p in old["entries"]:
        if not isinstance(p, dict) or p.get("status") != 200 or not p.get("sha256") \
                or not Relay.FILE_RE.match(str(p.get("file") or "")):
            continue
        url, aliases = p.get("url"), [a for a in p.get("aliases") or [] if isinstance(a, str)]
        k = tonight.get(url)
        now_e = entries[k] if k is not None else {}
        if not url or url in covered or url in no_carry or any(a in covered for a in aliases) \
                or (now_e.get("source") or p.get("source")) in fresh_sources:
            continue
        age = _hours_since(p.get("fetched_at"), now)
        if age is None or age > CARRY_HOURS:
            continue
        body = _copia_buena(previous, p)
        if body is None:
            continue
        dest = snapshot / p["file"]
        dest.parent.mkdir(parents=True, exist_ok=True)
        if not dest.exists():
            dest.write_bytes(body)
        kept += 1
        carried = {**p, "carried": True}
        if k is None:
            if not p.get("carried"):
                carried["last_attempt"] = {"note": "no se pidió esta noche"}
            extra.append(carried)
            continue
        carried["group"] = now_e.get("group", p.get("group"))
        carried["last_attempt"] = {key: now_e[field] for key, field in
                                   (("at", "fetched_at"), ("status", "status"), ("class", "class"), ("error", "error"))
                                   if now_e.get(field) is not None}
        entries[k] = carried
    if not kept:
        return 0
    idx["entries"] = entries + extra
    idx["carried"] = kept
    (snapshot / "index.json").write_text(json.dumps(idx, indent=1, ensure_ascii=False), encoding="utf-8")
    try:
        hb = json.loads((snapshot / HEARTBEAT).read_text(encoding="utf-8"))
        hb["carried"] = kept
        (snapshot / HEARTBEAT).write_text(json.dumps(hb, indent=1, ensure_ascii=False), encoding="utf-8")
    except (OSError, ValueError):
        pass
    return kept


def push(snapshot: Path, token: str, *, replace: bool = True, message: str = "") -> None:
    """Reemplaza el contenido de la rama ``data-peru`` con la nueva copia
    (el historial de git conserva las anteriores), más las copias buenas
    recientes de las URL que fallaron esta noche (``carry_forward``). Con
    ``replace=False`` solo agrega o reemplaza los archivos de ``snapshot``
    (el latido)."""
    remote = os.environ.get("ENSO_RELAY_REMOTE") or f"https://x-access-token:{token}@github.com/{REPO}.git"
    # Sin ayudantes de credenciales (guardarían el token en el llavero o en el
    # administrador de credenciales de Windows) ni ventanas que pidan clave:
    # en una tarea programada nadie las contestaría. Una subida trabada se corta.
    # Tampoco firma el commit: la firma sería la de la persona que usa el equipo, y pide su clave.
    base = ["git", "-c", "credential.helper=", "-c", "http.lowSpeedLimit=1000", "-c", "http.lowSpeedTime=60",
            "-c", "commit.gpgsign=false"]
    # El autor del commit va en el entorno: manda sobre el de la persona que usa el equipo (su .gitconfig o GIT_AUTHOR_*).
    who, mail = "enso-peru-collector", "enso-peru-collector@users.noreply.github.com"
    env = {**os.environ, "GIT_TERMINAL_PROMPT": "0", "GCM_INTERACTIVE": "never", "GIT_AUTHOR_NAME": who,
           "GIT_AUTHOR_EMAIL": mail, "GIT_COMMITTER_NAME": who, "GIT_COMMITTER_EMAIL": mail}
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp) / "repo"

        def git(*args: str, check: bool = True) -> subprocess.CompletedProcess:
            try:
                res = subprocess.run([*base, *args], cwd=work if work.exists() else tmp,
                                     capture_output=True, text=True, env=env, timeout=900)
            except subprocess.TimeoutExpired:
                raise RuntimeError(f"git {args[0]} falló: sin respuesta en 15 minutos") from None
            if check and res.returncode != 0:
                # No mostrar el token en los mensajes de error.
                raise RuntimeError(f"git {args[0]} falló: {res.stderr.replace(token, '***')[:400]}")
            return res

        ls = git("ls-remote", "--exit-code", "--heads", remote, BRANCH, check=False)
        if ls.returncode not in (0, 2):  # 2: la rama no existe todavía; otro código: red o permisos
            raise RuntimeError(f"git ls-remote falló: {ls.stderr.replace(token, '***')[:400]}")
        exists = ls.returncode == 0
        if exists:
            git("clone", "--depth", "1", "--branch", BRANCH, remote, str(work))
        else:
            work.mkdir()
            git("init", "-q", "-b", BRANCH)
            git("remote", "add", "origin", remote)
        carried = carry_forward(snapshot, work) if replace and exists else 0
        if carried:
            log(f"se conservan {carried} copias buenas de noches anteriores (URL que hoy fallaron o no se pidieron)")
        for p in work.iterdir() if replace else ():
            if p.name != ".git":
                shutil.rmtree(p) if p.is_dir() else p.unlink()
        shutil.copytree(snapshot, work, dirs_exist_ok=True)
        git("add", "-A")
        if git("diff", "--cached", "--quiet", check=False).returncode == 0:
            log("sin cambios respecto de la copia anterior")
            return
        if not message:
            idx = json.loads((snapshot / "index.json").read_text(encoding="utf-8"))
            message = (f"relay: fuentes peruanas {idx['collected_at']} ({idx['summary']}"
                       f"{f', {carried} conservadas' if carried else ''})")
        git("commit", "-q", "-m", message)
        git("push", "-q", "origin", f"HEAD:{BRANCH}")
        log(f"subido a {REPO}@{BRANCH}")


def dispatch(token: str) -> None:
    """Pide a GitHub la actualización del sitio ahora (evento «enso-refresh»)."""
    r = httpx.post(f"https://api.github.com/repos/{REPO}/dispatches",
                   headers={"Authorization": f"Bearer {token}", "Accept": "application/vnd.github+json"},
                   json={"event_type": "enso-refresh", "client_payload": {"from": "peru-collector"}}, timeout=30)
    if r.status_code != 204:
        raise RuntimeError(f"dispatch rechazado: HTTP {r.status_code} {r.text[:200]}")
    log("actualización del sitio solicitada")


def run_once(do_push: bool, keep: Path | None, do_dispatch: bool = False) -> int:
    with tempfile.TemporaryDirectory() as tmp:
        snap = Path(tmp) / "snapshot"
        idx = collect(snap)
        log(f"resumen: {idx['summary']}")
        if keep:
            shutil.copytree(snap, keep, dirs_exist_ok=True)
        ok = sum(1 for e in idx["entries"] if usable(e))
        token = os.environ.get("GITHUB_TOKEN", "").strip()
        if do_push and not token:
            log("falta GITHUB_TOKEN: no se sube nada")
            return 2
        if do_push and not ok:
            # Una copia vacía reemplazaría a la última buena en data-peru: solo el latido.
            log("ninguna fuente respondió: solo se sube el latido")
            try:
                push_heartbeat(heartbeat(idx, "sin-fuentes"), token)
            except (RuntimeError, OSError, subprocess.SubprocessError) as exc:
                log(f"tampoco se pudo subir el latido: {exc}")
            return 1
        if do_push:
            (snap / HEARTBEAT).write_text(json.dumps(heartbeat(idx, "ok"), indent=1, ensure_ascii=False),
                                          encoding="utf-8")
            push(snap, token)
            if do_dispatch:
                dispatch(token)
    return 0 if ok else 1


def next_run(at: str, now: datetime | None = None) -> datetime:
    h, m = (int(x) for x in at.split(":"))
    now = now or datetime.now(LIMA)
    target = now.replace(hour=h, minute=m, second=0, microsecond=0)
    return target if target > now else target + timedelta(days=1)


def probe() -> int:
    """Muestra qué fuentes responden desde esta máquina, sin subir nada."""
    registry, info = load_registry_info(os.environ.get("GITHUB_TOKEN", "").strip())
    print(describe_registry(info), flush=True)
    groups, _ = plan(registry)
    meta = url_info(registry)
    with only_public(httpx.Client(timeout=25.0, follow_redirects=True, headers={"User-Agent": UA}, verify=ssl_context())) as client:
        session = Session(client)
        ok = 0
        for group, urls in groups.items():
            for u in urls:
                r = fetch(session, u, meta.get(u, {}).get("expect") or guess_expect(u))
                good = r.get("class") == "ok"
                ok += good
                note = r.get("error") or ("" if good else r.get("class", ""))
                print(f"{'OK ' if good else 'NO '} {group:8} {r.get('status')!s:>4} {r.get('bytes', 0):>9} B "
                      f"{r['elapsed_s']:>5}s {u} {note}", flush=True)
    total = sum(len(v) for v in groups.values())
    print(f"\n{ok}/{total} fuentes responden desde esta máquina.")
    return 0 if ok else 1


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    mode = ap.add_mutually_exclusive_group(required=True)
    mode.add_argument("--probe", action="store_true", help="solo comprobar el acceso")
    mode.add_argument("--once", action="store_true", help="recolectar una vez")
    mode.add_argument("--daemon", action="store_true", help="recolectar todos los días a la hora --at")
    ap.add_argument("--push", action="store_true", help="subir a la rama data-peru (requiere GITHUB_TOKEN)")
    ap.add_argument("--dispatch", action="store_true",
                    default=os.environ.get("ENSO_DISPATCH") == "1",
                    help="tras subir, pedir la actualización del sitio en el momento")
    ap.add_argument("--at", default=os.environ.get("ENSO_COLLECT_AT", "21:00"), help="hora de Lima, HH:MM")
    ap.add_argument("--keep", type=Path, help="guardar también una copia local en esta carpeta")
    args = ap.parse_args(argv)
    if args.probe:
        return probe()
    if args.once:
        return run_once(args.push, args.keep, args.dispatch)
    while True:
        t = next_run(args.at)
        log(f"próxima recolección: {t:%Y-%m-%d %H:%M} (Lima)")
        time.sleep(max(1, (t - datetime.now(LIMA)).total_seconds()))
        try:
            run_once(args.push, args.keep, args.dispatch)
        except Exception as exc:  # seguir funcionando al día siguiente
            log(f"ERROR {type(exc).__name__}: {exc}")


if __name__ == "__main__":
    sys.exit(main())
