"""Orquestador de publicación del Observatorio ENSO Perú (v4).

Flujo de una corrida:
  1. Para cada fuente del catálogo: descargar (con canales alternativos),
     parsear con parsers tolerantes y validar.
  2. Si una fuente falla, reutilizar su último resultado válido de la
     publicación anterior (marcado como arrastrado, con su fecha real).
  3. Construir series, índices derivados, estados oficiales y la señal GRD.
  4. Escribir todos los artefactos en un directorio temporal, validar la
     coherencia y reemplazar la publicación de forma atómica.
  5. Registrar cada incidencia en ``run-report.json`` (severidad, fuente,
     etapa, huella) para que el flujo de CI abra o cierre issues.

Uso:
    python -m enso.observatory --out public/data \
        [--previous https://pillb.github.io/observatorio-enso-peru/data] \
        [--fixtures tests/fixtures/sources] [--offline]
"""

from __future__ import annotations

import argparse
import csv
import gzip
import hashlib
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from dataclasses import dataclass, field, replace
from datetime import date, datetime, timedelta, timezone
from functools import partial
from pathlib import Path
from typing import Any, Callable, Optional

from .feeds import BEYOND_RECORD, STEP_BEYOND, ZERO_FILL, FormatChanged, Parsed
from .feeds import cpc, godas, gobpe_enfen, imarpe_repo, peru
from . import archive
from . import catalogo
from . import causas
from . import correcciones
from . import n8n_flujos
from . import partes
from . import drift
from .declaraciones import declaraciones
from . import manual
from . import rios
from . import reports
from . import retiradas
from . import signals as sig

SCHEMA = "observatorio-enso/4"
PIPELINE_VERSION = "4.0.0"
REPO = Path(__file__).resolve().parents[2]
LIVE_DATA = "https://pillb.github.io/observatorio-enso-peru/data"


# ---------------------------------------------------------------------------
# Registro de incidencias
# ---------------------------------------------------------------------------
@dataclass
class Event:
    severity: str  # info | warning | error | critical
    source: str
    stage: str  # fetch | parse | validate | derive | publish
    code: str
    message: str

    @property
    def fingerprint(self) -> str:
        return hashlib.sha1(f"{self.source}|{self.stage}|{self.code}".encode()).hexdigest()[:10]

    def as_dict(self) -> dict:
        return {"severity": self.severity, "source": self.source, "stage": self.stage, "code": self.code,
                "message": self.message, "fingerprint": self.fingerprint}


class EventLog:
    def __init__(self) -> None:
        self.events: list[Event] = []

    def add(self, severity: str, source: str, stage: str, code: str, message: str) -> None:
        ev = Event(severity, source, stage, code, message[:2000])
        self.events.append(ev)
        print(f"[{severity.upper():8}] {source}/{stage}/{code}: {message[:300]}", file=sys.stderr)

    def worst(self) -> str:
        order = ["info", "warning", "error", "critical"]
        return max((e.severity for e in self.events), key=order.index, default="info")


# ---------------------------------------------------------------------------
# Catálogo de fuentes
# ---------------------------------------------------------------------------
@dataclass
class Source:
    id: str
    institution: str
    product: str
    urls: list[str]
    parse: Callable[[Any], Parsed]
    cadence_days: int  # cada cuánto publica la institución
    slo_days: int  # antigüedad máxima aceptable del último periodo observado
    layer: str  # rapid | index | official
    fixture: str
    binary: bool = False
    archive: bool = True
    save: bool = False
    docs: str = ""
    critical: bool = False
    accept: tuple = ()
    #: Descarga propia (varios pedidos) en lugar de ``fetcher.get(urls)``: recibe el fetcher y el registro de la
    #: fuente en la publicación anterior (o ``None``) y devuelve un ``Response``.
    fetch: Optional[Callable[[Any, Optional[dict]], Any]] = None


#: «−» (U+2212, el signo menos tipográfico) y el espacio duro (U+00A0) que deja un procesador de texto: sin esto, un
#: renglón con «−0.42» no se leía y la serie perdía ese mes en silencio (prueba de estrés del 14 dic 2026).
_TYPO = str.maketrans({"\u2212": "-", "\u00a0": " "})


def _txt(fn):
    return lambda resp: _read_table(fn, resp.text.translate(_TYPO))


def _shape(line: str) -> list[int]:
    """Cuántos decimales tiene cada número del renglón («2026  9  4.50» → [0, 0, 2])."""
    return [len(t.split(".")[1]) if "." in t else 0 for t in re.findall(r"-?\d+(?:\.\d*)?", line)]


def _cut_last_line(text: str) -> Optional[str]:
    """El último renglón si la descarga se cortó dentro de él: no termina en salto de línea y sus números no tienen la
    forma del renglón anterior («1.69» → «1.», «3.98» → «3.»). Un renglón final completo sin salto de línea se acepta."""
    if not text or text.endswith("\n"):
        return None
    lines = text.split("\n")
    if len(lines) < 2 or not _shape(lines[-1]):
        return None
    prev = next((l for l in reversed(lines[:-1]) if _shape(l)), "")
    a, b = _shape(lines[-1]), _shape(prev)
    return lines[-1] if a != b[: len(a)] or len(a) < len(b) else None


def _read_table(fn, text: str) -> Parsed:
    """Lee la tabla sin un último renglón cortado (``cut-last-line``): «1.» o «3.» se leían como 1,0 y 3,0 y se
    publicaban como el dato del mes (prueba de estrés del 14 dic 2026)."""
    cut = _cut_last_line(text)
    if cut is None:
        return fn(text)
    parsed = fn(text[: len(text) - len(cut)])
    events = parsed.meta.setdefault("events", [])
    events.append(
        ("parse", "cut-last-line", f"La respuesta termina en medio de un renglón («{cut.strip()[:60]}»): descarga "
                                   "cortada. Se leyó sin ese renglón; el dato más reciente puede faltar."))
    return parsed


def _utc_today() -> date:
    return datetime.now(timezone.utc).date()


#: Hora del Perú: UTC−5 todo el año (sin horario de verano desde 1994).
LIMA = timezone(timedelta(hours=-5), "America/Lima")


def run_date(started: datetime) -> date:
    """El día de la corrida en Lima, que es el de las fuentes peruanas y el de quien lee el sitio.

    La corrida diaria empieza a las 04:37 UTC (``observatory.yml``), las 23:37 del día anterior en Lima: con la fecha
    UTC, el sitio contaba cada noche un día de más (edades, atrasos) y el último día de cada mes daba por vencido el
    escenario del CENEPRED vigente hasta ese mes y pasaba al siguiente. El archivo crudo sigue nombrado por la fecha
    UTC (``archive_raw``), como las copias que ya tiene ``data-archive``."""
    return started.astimezone(LIMA).date()


def _fetch_godas(fetcher, previous: Optional[dict] = None, today: Optional[date] = None):
    """D20 de los meses de GODAS posteriores al histórico versionado (``enso/data/godas-d20.json``).

    Por cada mes pide solo los primeros ≈6,5 MB del GRIB mensual (temperatura de 5 a 303 m) y guarda el D20
    regional ya calculado: el cuerpo de la respuesta es ese JSON (con la lista de GRIB leídos en ``grib``), que es
    lo que se archiva y lo que usan las pruebas. No hay copia de n8n, del Perú ni del Internet Archive: los pedidos
    son por rangos de bytes de archivos de 30 MB.

    - Un mes que ya estaba en la publicación anterior (``previous``) y terminó hace más de 60 días no se vuelve a
      bajar: se pide un solo byte para confirmar que el archivo sigue ahí. Lo mismo el último mes del histórico,
      salvo los lunes, en que se baja entero por si CPC lo reprocesó.
    - Un 404 es normal para un mes que aún no se publica; para el último mes del histórico o uno que terminó hace
      más de ``godas.PUBLISH_LAG_DAYS`` días, es un archivo que falta.
    - Si ningún mes nuevo llega (servidor caído, bloqueado o lento), se publica el histórico con los meses de la
      publicación anterior, como dato conservado, y ``build_series`` deja el aviso. Solo un GRIB que llega y no se
      puede leer es un cambio de formato."""
    import httpx

    from .fetch import FetchError, Response, TooSlow
    from .reach import BAD_LOCATION, RobotsHop

    if fetcher.offline:
        raise FetchError("modo sin conexión", [])
    planned = fetcher.plan.get(godas.BASE + "/")
    if planned is not None and "actions" not in planned:
        raise FetchError("robots.txt no permite la ruta de GODAS" if not planned
                         else "el registro asigna GODAS a " + ", ".join(planned), [])
    # Los rangos de bytes no pasan por ``fetcher.get``: la misma regla de robots.txt que allí (sin medición de la
    # sonda, se lee en la corrida).
    skip = getattr(fetcher, "_robots_skip", lambda *a: None)(godas.BASE + "/", planned)
    if skip:
        raise FetchError(skip, [{"url": godas.BASE + "/", "error": skip}])
    today = today or _utc_today()
    history = godas.load_history()
    todo = godas.months_to_fetch(history, today)
    first = todo[0] if todo else None
    prev_months: dict[str, dict] = {}
    for key in godas.REGIONS:
        for p in ((previous or {}).get("data") or {}).get(key) or []:
            if isinstance(p, dict) and p.get("period") and p.get("d20") is not None:
                prev_months.setdefault(p["period"], {})[key] = {"d20": p["d20"], "outcrop": p.get("outcrop", 0.0)}
    start = f"{first[0]:04d}-{first[1]:02d}" if first else "9999"
    prev_months = {k: v for k, v in prev_months.items() if len(v) == len(godas.REGIONS) and k >= start}
    months, reused, grib, attempts = {}, [], [], []
    http_errors, decode_errors = {}, {}
    answered = 0  # respuestas 200/206 (también las de un byte): el servidor está
    for y, m in todo:
        k, u = f"{y:04d}-{m:02d}", godas.url(y, m)
        old = godas.month_end(y, m) + timedelta(days=60) < today
        probe = (k in prev_months and old) or ((y, m) == first and today.weekday() != 0)
        # Cada GRIB con su propia ruta, leída en la corrida (robots.txt podría prohibir los archivos y no el
        # directorio). La lectura de la sonda es la del directorio y no vale para el archivo: si robots.txt no
        # responde, no se pide ningún GRIB y se publican los meses de antes (barrido de robots.txt, 26 de octubre).
        skip = fetcher.skip_reason(u) or getattr(fetcher, "_robots_skip", lambda *a: None)(u, None)
        if skip:
            attempts.append({"url": u, "error": skip})
            http_errors[k] = skip
            continue
        host = fetcher._key(u)
        fetcher._wait_host(host)
        rng = "bytes=0-0" if probe else f"bytes=0-{godas.RANGE_BYTES - 1}"
        try:
            # Con el plazo por pedido y el de la corrida, como cualquier otro pedido de la corrida.
            r = fetcher._request(u, headers={"Range": rng})
        except (httpx.HTTPError, *BAD_LOCATION) as exc:  # también un Location que httpx no puede armar
            attempts.append({"url": u, "range": rng, "error": f"{type(exc).__name__}: {exc}"[:200]})
            if not isinstance(exc, RobotsHop):  # una redirección que no se siguió no es un fallo del servidor
                fetcher._down[host] = fetcher._down.get(host, 0) + (2 if isinstance(exc, TooSlow) else 1)
            http_errors[k] = f"{type(exc).__name__}: {exc}"[:200]
            continue
        attempts.append({"url": u, "range": rng, "status": r.status_code})
        fetcher._down[host] = 0
        if r.status_code == 404:
            if (y, m) == first or godas.month_end(y, m) + timedelta(days=godas.PUBLISH_LAG_DAYS) < today:
                http_errors[k] = "HTTP 404: el archivo no está (¿CPC lo movió o le cambió el nombre?)"
            continue
        if r.status_code not in (200, 206):
            http_errors[k] = f"HTTP {r.status_code}"
            continue
        answered += 1
        if probe:
            if k in prev_months:
                months[k] = prev_months[k]
                reused.append(k)
            continue
        try:
            months[k] = godas.regional_d20(godas.pot_records(r.content))
            grib.append(u)
        except FormatChanged as exc:
            decode_errors[k] = str(exc)
    errors = {**http_errors, **decode_errors}
    if decode_errors and not grib:
        raise FormatChanged("godas: ningún mes nuevo se pudo leer: " + "; ".join(f"{k}: {v}" for k, v in decode_errors.items()))
    unreached = bool(http_errors) and not answered
    if unreached:
        months = dict(prev_months)  # lo ya leído antes, sin pedirlo
    body = json.dumps({"months": months, "errors": errors, "unreached": unreached, "reused": reused, "grib": grib,
                       "behind": godas.months_behind(history, today)}, ensure_ascii=False, sort_keys=True).encode()
    return Response(godas.BASE + "/", body, "previous-publication" if unreached else "direct", 200,
                    "application/json", attempts=attempts)


def _parse_godas(resp) -> Parsed:
    try:
        body = json.loads(resp.text)
    except ValueError as exc:
        raise FormatChanged(f"godas: el resumen de los GRIB no es JSON ({exc})") from exc
    return godas.build_series(body, godas.load_history())


def _parse_enfen(resp) -> Parsed:
    """Listado de comunicados (HTML o WP JSON) → comunicado más reciente."""
    body = resp.text
    if body.lstrip().startswith("["):
        lst = peru.parse_enfen_wp_posts(body)
        listing = [{k: v for k, v in i.items() if k != "text"} for i in lst.data[:6]]
        if lst.data and "comunicado oficial" in lst.data[0]["text"].lower():
            try:
                c = peru.parse_enfen_communique(lst.data[0]["text"], source=lst.data[0]["url"])
            except FormatChanged:
                return Parsed({"listing": listing}, lst.fingerprint)
            warnings = c.warnings
            if not c.data.get("issued") and lst.data[0].get("date"):
                # La entrada de WordPress no repite la fecha en el texto: vale la de la entrada.
                c.data["issued"] = lst.data[0]["date"]
                warnings = [w for w in warnings if "fecha de emisión no encontrada" not in w]
            # «latest» es solo un candidato: enfen_latest lo compara con el listado del portal, que sigue
            # al día cuando el ENFEN deja de publicar el comunicado como entrada (2026: desde el N° 14).
            return Parsed({"listing": listing, "latest": c.data}, lst.fingerprint, warnings)
        return Parsed({"listing": listing}, lst.fingerprint)
    lst = peru.parse_enfen_listing(body)
    return Parsed({"listing": lst.data[:6]}, lst.fingerprint)


#: Documentación de los archivos de PSL: la lista de índices climáticos, cuya fila de cada región enlaza el mismo
#: archivo que se lee (``nina1.anom.data``) y dice de dónde sale. Antes eran las páginas de series de tiempo
#: ``/data/timeseries/month/DS/NINO12/`` y ``…/NINO34/``, que responden HTTP 200 con «Page Not Found» (el identificador
#: distingue mayúsculas: ``Nino12``; y esas páginas, ``Nino12_CPC``, describen otro producto, con base 1981–2010).
#: ``tools.check_links`` lo comprueba cada semana.
PSL_DOCS = "https://psl.noaa.gov/data/climateindices/list/"

SOURCES: list[Source] = [
    Source("cpc-wksst", "NOAA / CPC", "Índices semanales de TSM en regiones Niño (OISST v2.1, base 1991–2020)",
           ["https://www.cpc.ncep.noaa.gov/data/indices/wksst9120.for"], _txt(cpc.parse_weekly),
           7, 16, "rapid", "cpc-wksst9120.for", critical=True,
           docs="https://www.cpc.ncep.noaa.gov/data/indices/"),
    Source("cpc-sstoi", "NOAA / CPC", "Índices mensuales de TSM en regiones Niño (OISST v2.1, base 1991–2020)",
           ["https://www.cpc.ncep.noaa.gov/data/indices/sstoi.indices"], _txt(lambda t: cpc.parse_nino_monthly(t, name="sstoi")),
           31, 50, "index", "cpc-sstoi.indices", docs="https://www.cpc.ncep.noaa.gov/data/indices/"),
    Source("psl-ersst6-nino12", "NOAA / PSL", "Anomalía mensual de TSM Niño 1+2 (ERSSTv6)",
           ["https://psl.noaa.gov/data/correlation/nina1.anom.data"],
           _txt(lambda t: cpc.parse_psl_matrix(t, name="ersst6-nino12")), 31, 50, "index", "psl-nina1.anom.data",
           docs=PSL_DOCS + "#Nina12"),
    Source("psl-ersst6-nino34", "NOAA / PSL", "Anomalía mensual de TSM Niño 3.4 (ERSSTv6)",
           ["https://psl.noaa.gov/data/correlation/nina34.anom.data"],
           _txt(lambda t: cpc.parse_psl_matrix(t, name="ersst6-nino34")), 31, 50, "index", "psl-nina34.anom.data",
           docs=PSL_DOCS + "#Nina34"),
    Source("cpc-nino34-detrend", "NOAA / CPC", "Anomalía mensual de TSM Niño 3.4 (ERSSTv6, climatología del ONI)",
           ["https://www.cpc.ncep.noaa.gov/data/indices/detrend.nino34.ascii.txt"],
           _txt(lambda t: cpc.parse_monthly_anom(t, name="nino34-detrend")), 31, 50, "index", "cpc-detrend-nino34.txt",
           docs="https://www.cpc.ncep.noaa.gov/data/indices/"),
    Source("cpc-rnino34", "NOAA / CPC", "Anomalía mensual relativa de TSM Niño 3.4 (ERSSTv6, serie mensual del RONI)",
           ["https://www.cpc.ncep.noaa.gov/data/indices/Rnino34.ascii.txt"],
           _txt(lambda t: cpc.parse_monthly_anom(t, name="rnino34")), 31, 50, "index", "cpc-rnino34.txt",
           docs="https://www.cpc.ncep.noaa.gov/products/analysis_monitoring/enso/roni/"),
    Source("cpc-roni", "NOAA / CPC", "RONI — Índice Oceánico Relativo de El Niño (oficial)",
           ["https://www.cpc.ncep.noaa.gov/data/indices/RONI.ascii.txt"], _txt(lambda t: cpc.parse_seasonal(t, name="roni")),
           31, 80, "index", "cpc-roni.txt", critical=True,
           docs="https://www.cpc.ncep.noaa.gov/products/analysis_monitoring/enso/roni/"),
    Source("cpc-oni", "NOAA / CPC", "ONI — Índice Oceánico de El Niño (tradicional)",
           ["https://www.cpc.ncep.noaa.gov/data/indices/oni.ascii.txt"], _txt(lambda t: cpc.parse_seasonal(t, name="oni")),
           31, 80, "index", "cpc-oni.txt"),
    Source("cpc-soi", "NOAA / CPC", "Índice de Oscilación del Sur (Tahití − Darwin, estandarizado)",
           ["https://www.cpc.ncep.noaa.gov/data/indices/soi"],
           _txt(lambda t: cpc.parse_year_matrix(t, lo=-12, hi=12, name="soi")), 31, 50, "index", "cpc-soi.txt"),
    Source("cpc-tahiti", "NOAA / CPC", "Presión a nivel del mar en Tahití",
           ["https://www.cpc.ncep.noaa.gov/data/indices/tahiti"],
           _txt(lambda t: cpc.parse_year_matrix(t, lo=-50, hi=1100, name="tahiti")), 31, 50, "index", "cpc-tahiti.txt"),
    Source("cpc-darwin", "NOAA / CPC", "Presión a nivel del mar en Darwin",
           ["https://www.cpc.ncep.noaa.gov/data/indices/darwin"],
           _txt(lambda t: cpc.parse_year_matrix(t, lo=-50, hi=1100, name="darwin")), 31, 50, "index", "cpc-darwin.txt"),
    Source("cpc-wpac850", "NOAA / CPC", "Índice de vientos alisios a 850 hPa, Pacífico occidental (135°E–180°)",
           ["https://www.cpc.ncep.noaa.gov/data/indices/wpac850"],
           _txt(lambda t: cpc.parse_year_matrix(t, lo=-30, hi=30, name="wpac850")), 31, 50, "index", "cpc-wpac850.txt"),
    Source("cpc-cpac850", "NOAA / CPC", "Índice de vientos alisios a 850 hPa, Pacífico central (175°O–140°O)",
           ["https://www.cpc.ncep.noaa.gov/data/indices/cpac850"],
           _txt(lambda t: cpc.parse_year_matrix(t, lo=-30, hi=30, name="cpac850")), 31, 50, "index", "cpc-cpac850.txt"),
    Source("cpc-epac850", "NOAA / CPC", "Índice de vientos alisios a 850 hPa, Pacífico oriental (135°O–120°O)",
           ["https://www.cpc.ncep.noaa.gov/data/indices/epac850"],
           _txt(lambda t: cpc.parse_year_matrix(t, lo=-30, hi=30, name="epac850")), 31, 50, "index", "cpc-epac850.txt"),
    Source("cpc-heat", "NOAA / CPC", "Contenido de calor de los 300 m superiores en el Pacífico ecuatorial (GODAS)",
           ["https://www.cpc.ncep.noaa.gov/products/analysis_monitoring/ocean/index/heat_content_index.txt"],
           _txt(cpc.parse_heat_content), 31, 50, "index", "cpc-heat-content.txt",
           docs="https://www.cpc.ncep.noaa.gov/products/GODAS/"),
    Source("cpc-godas-d20", "NOAA / CPC", "Profundidad de la isoterma de 20 °C (D20) en Niño 1+2 y Niño 3.4, calculada de GODAS",
           [godas.BASE + "/"], _parse_godas, 31, 50, "index", "cpc-godas-d20.json", fetch=_fetch_godas,
           docs=godas.DOCS),
    Source("igp-icen", "ENFEN / IGP", "ICEN oficial (Nota Técnica ENFEN 01-2024)",
           ["http://met.igp.gob.pe/datos/ICEN.txt"],  # por https no responde desde ninguna red
           _txt(peru.parse_icen_txt), 31, 110, "index", "igp-icen.txt",
           docs="https://siofen.imarpe.gob.pe/nivel2/indice-costero-el-nino-icen"),
    Source("cpc-ensodisc", "NOAA / CPC", "ENSO Diagnostic Discussion (estado del sistema de alerta)",
           ["https://www.cpc.ncep.noaa.gov/products/analysis_monitoring/enso_advisory/ensodisc.shtml"],
           _txt(cpc.parse_enso_discussion), 31, 40, "official", "cpc-ensodisc.html", critical=True,
           docs="https://www.cpc.ncep.noaa.gov/products/analysis_monitoring/enso_advisory/ensodisc.shtml"),
    Source("enfen-comunicados", "ENFEN", "Comunicados oficiales del ENFEN (listado)",
           ["https://enfen.imarpe.gob.pe/wp-json/wp/v2/posts?per_page=10&search=comunicado",
            "https://enfen.imarpe.gob.pe/comunicados/",
            # Réplica oficial de la DHN (Marina de Guerra, miembro del ENFEN).
            "https://www.dhn.mil.pe/portal/comunicados-oficiales-enfen"],
           _parse_enfen, 14, 30, "official", "enfen-comunicados.html", save=True,
           docs="https://enfen.imarpe.gob.pe/comunicados/"),
]

SOURCE_BY_ID = {s.id: s for s in SOURCES}
#: Orden de pedido de las fuentes oficiales: estas primero (el último comunicado del ENFEN se busca en cuanto se
#: lee su listado), las demás después en el orden de SOURCES. La publicación sigue el orden de SOURCES.
OFFICIAL_FIRST = ("enfen-comunicados", "igp-icen", "cpc-ensodisc")


# ---------------------------------------------------------------------------
# Adquisición de una fuente con respaldo en la publicación anterior
# ---------------------------------------------------------------------------
@dataclass
class Acquired:
    source: Source
    data: Any = None
    ok: bool = False
    carried: bool = False  # dato reutilizado de una publicación anterior
    channel: str = ""
    url: str = ""
    retrieved_at: str = ""
    archived_at: Optional[str] = None
    sha256: str = ""
    fingerprint: str = ""
    previous_fingerprint: str = ""
    previous_url: str = ""  # URL que dio la huella anterior
    warnings: list = field(default_factory=list)
    error: str = ""
    attempts: list = field(default_factory=list)
    raw: bytes = b""
    documents: list = field(default_factory=list)  # otros archivos leídos (p. ej. el PDF del comunicado)
    #: La copia de n8n o del Perú es una que el recolector arrastró de una corrida anterior (``Response.carried``) y,
    #: si esta vez la pidió, qué respondió el servidor (``Response.upstream_down``).
    relay_carried: bool = False
    upstream_down: Optional[dict] = None

    @property
    def format_drift(self) -> bool:
        """Cambió la huella del formato respecto de la publicación anterior. Solo cuenta si la dio la misma URL:
        una fuente con varias URL (la API de WordPress del ENFEN y su listado del portal, por ejemplo) tiene
        una huella por formato, y que hoy responda otra de ellas no es un cambio de formato."""
        if not (self.ok and self.previous_fingerprint and self.previous_fingerprint != self.fingerprint):
            return False
        return not self.previous_url or self.previous_url == self.url


def _cache_bust(binary: bool, bust: bool) -> Optional[dict]:
    """``?t=`` para saltar la caché del CDN: siempre en texto; en bytes, solo si se pide (``bust``)."""
    return {"t": int(time.time())} if bust or not binary else None


class PreviousPublication:
    """Lee los artefactos de la publicación anterior (en vivo o local).

    ``state[nombre]`` dice qué pasó con cada archivo pedido: ``ok``, ``missing`` (no existe: 404 o no hay
    archivo; p. ej. la primera publicación en un hosting nuevo) o ``unreachable`` (el servidor falló, no
    respondió o el archivo no se pudo leer). No es lo mismo un sitio caído que uno que aún no tiene el archivo."""

    #: Intentos para lo que se arrastra (``sources/<id>.json``, copias archivadas): un 5xx suelto del sitio no
    #: debe dejar a una fuente caída sin su último dato ni al comunicado sin su copia archivada.
    TRIES = 3
    BACKOFF_S = 1.0
    #: Si un archivo arrastrado agota sus intentos sin una respuesta que sirva (no respondió, 5xx, 429), el sitio
    #: se da por caído: los siguientes arrastrados se piden una vez hasta que uno responda o pasen DOWN_S desde el
    #: último que falló. Así no se espera tres veces por cada uno, en el tiempo de las fuentes oficiales.
    DOWN_S = 120.0

    def __init__(self, base: Optional[str], fetcher=None, gone: retiradas.Withdrawn = retiradas.NONE):
        self.base = base.rstrip("/") if base else None
        #: Las notas retiradas: ningún histórico de la publicación anterior las trae de vuelta (``_joined``).
        self.gone = gone
        self.fetcher = fetcher
        self._cache: dict[str, Any] = {}
        self.state: dict[str, str] = {}
        #: Por qué un archivo en partes no se pudo reunir (para el mensaje de la incidencia).
        self.problems: dict[str, str] = {}
        self._down_at: Optional[float] = None

    @property
    def down(self) -> bool:
        """El sitio se da por caído para lo que se arrastra (ver DOWN_S)."""
        return self._down_at is not None and time.monotonic() - self._down_at < self.DOWN_S

    def _read(self, name: str, tries: int, backoff: float, binary: bool, carry: bool = False, bust: bool = False):
        """Lee ``name``; reintenta si el servidor falla o no responde (no si el archivo no existe).

        Solo lo arrastrado (``carry``) mira y cambia si el sitio está caído; lo demás (p. ej. el histórico de
        noticias) se pide siempre con sus intentos y no cuenta. ``bust``: en bytes, igual se salta la caché (las
        partes de ``enso.partes``, cuya última cambia cada día con el mismo nombre)."""
        if not self.base or (self.base.startswith("http") and self.fetcher is None):
            return None
        self.state[name] = "unreachable"
        for attempt in range(1 if carry and self.down else max(1, tries)):
            if attempt:
                time.sleep(backoff * attempt)
            try:
                if self.base.startswith("http"):
                    # El sitio publicado es el del propio observatorio: sus redirecciones se siguen sin más.
                    r = self.fetcher.client.get(f"{self.base}/{name}", params=_cache_bust(binary, bust),
                                                follow_redirects=True)
                    if r.status_code >= 500 or r.status_code == 429:
                        continue
                    status, body = r.status_code, (r.content if binary else r.text)
                else:
                    p = Path(self.base) / name
                    status = 200 if p.exists() else 404
                    body = (p.read_bytes() if binary else p.read_text(encoding="utf-8")) if status == 200 else None
            except Exception:
                continue
            if carry:
                self._down_at = None  # respondió
            if status == 200:
                self.state[name] = "ok"
                return body
            if status in (404, 410):
                self.state[name] = "missing"
            return None  # 404/410: no existe; 401/403…: existe o no, no se sabe (queda «unreachable»)
        if carry:
            self._down_at = time.monotonic()
        return None

    def get_text(self, name: str, tries: int = 1) -> Optional[str]:
        """Archivo de texto de la publicación anterior (p. ej. el histórico de noticias).

        Con ``tries`` > 1 se reintenta si el servidor falla o no responde (no si el archivo no existe). Los de
        ``partes.SEGMENTED`` se reúnen desde sus partes (``_joined``)."""
        if name in partes.SEGMENTED:
            return self._joined(name, tries)
        return self._read(name, tries, 5.0, binary=False)

    def get_bytes(self, name: str) -> Optional[bytes]:
        """Archivo binario arrastrado de la publicación anterior (p. ej. una copia archivada), con TRIES intentos."""
        if name in partes.SEGMENTED:
            text = self._joined(name, self.TRIES)
            return None if text is None else text.encode("utf-8")
        return self._read(name, self.TRIES, self.BACKOFF_S, binary=True, carry=True)

    def _joined(self, name: str, tries: int) -> Optional[str]:
        """Un archivo publicado en partes: el índice ``partes.INDEX`` y cada parte, comprobada contra él. Sin índice
        (404: una publicación de antes de las partes) se lee el archivo entero. Si el índice o una parte no se puede
        leer, ``state[name]`` queda «unreachable»: el que llama no lo toma por un histórico vacío o más corto."""
        if not self.base or (self.base.startswith("http") and self.fetcher is None):
            return None  # sin publicación anterior: como cualquier otro archivo, sin estado («missing» por omisión)
        index = self.get(partes.INDEX, tries=tries)
        if self.state.get(partes.INDEX) == "missing":
            return self.gone.published(name, self._read(name, tries, 5.0, binary=False))
        if not isinstance(index, dict):
            self.state[name] = "unreachable"
            return None
        if name not in (index.get("files") or {}):
            self.state[name] = "missing"
            return None
        text, why = partes.join(index, name, lambda path: self._read(path, tries, 5.0, binary=True, bust=True))
        self.state[name] = "ok" if text is not None else "unreachable"
        if why:
            self.problems[name] = why
        return self.gone.published(name, text)

    def get(self, name: str, tries: int = 1, carry: bool = False) -> Optional[Any]:
        """JSON de la publicación anterior (o None); ``state[name]`` dice por qué falta.

        Con ``carry`` (el último dato de una fuente, que se arrastra) se pide como get_bytes."""
        if not self.base:
            return None
        if name in self._cache:
            return self._cache[name]
        text = (self._read(name, self.TRIES, self.BACKOFF_S, binary=False, carry=True) if carry else
                self.get_text(name, tries=tries))
        val = None
        if text is not None:
            try:
                val = json.loads(text)
            except ValueError:
                self.state[name] = "unreachable"  # existe pero llegó roto: no es lo mismo que no tenerlo
        self._cache[name] = val  # también si falló: con el sitio caído no se espera dos veces por lo mismo
        return val


def _relay_fields(a: Acquired) -> dict:
    """Campos de la copia arrastrada por un recolector para sources.json, ``sources/<id>.json`` y el estado de
    actualización: nada si la copia es de su última corrida (así no cambia lo publicado de siempre)."""
    if not a.relay_carried:
        return {}
    return {"relayCarried": True, "copyAt": a.archived_at,
            **({"upstreamDown": a.upstream_down} if a.upstream_down else {})}


def relay_event(src: Source, resp, log: EventLog, now: Optional[datetime] = None) -> None:
    """Anota la copia de un recolector (n8n, Perú) con que se leyó la fuente: ``relay-channel`` (info) si es de su
    última corrida; ``relay-carried-copy`` (aviso) si el recolector la arrastró de una corrida anterior porque el
    servidor le falló, o si la copia arrastrada ya tiene más días que la cadencia de la fuente. Una copia arrastrada
    no es la fuente respondiendo: hasta 72 h (``carry_hours`` de n8n, ``CARRY_HOURS`` del Perú) el sitio la mostraría
    como «Vía n8n» sin más. Antes solo se veía en los feeds de avisos (``upstreamDown``, ``hazard-feed-down``).
    Es una incidencia por fuente, del canal; la antigüedad del dato la juzgan ``stale-*`` y ``late-*``."""
    who = {"relay-peru": "la copia recolectada desde el Perú", "relay-n8n": "la copia que bajó n8n"}.get(resp.channel)
    if not who:
        return
    now = now or datetime.now(timezone.utc)
    try:
        age_h = (now - datetime.fromisoformat(str(resp.archived_at).replace("Z", "+00:00"))).total_seconds() / 3600
    except (TypeError, ValueError):
        age_h = float("inf")
    down = resp.upstream_down if getattr(resp, "carried", False) else None
    old = getattr(resp, "carried", False) and age_h > src.cadence_days * 24
    if down or old:
        why = (f"en su último intento ({down.get('at') or 'sin fecha'}) el servidor respondió "
               f"{down.get('status') or down.get('verdict') or 'con error'}" if down else "esta vez no la pidió")
        age = "sin fecha" if age_h == float("inf") else f"{age_h / 24:.1f} días" if age_h >= 48 else f"{age_h:.0f} h"
        log.add("warning", src.id, "fetch", "relay-carried-copy",
                f"Ni el servidor ni el recolector dieron una copia nueva: se usó {who} del {resp.archived_at} ({age}), "
                f"que el recolector conserva de una corrida anterior; {why}. La fuente publica cada ~{src.cadence_days} "
                "días: un dato nuevo puede no estar aquí.")
        return
    kept = " (conservada de una corrida anterior: esta vez no se pidió)" if getattr(resp, "carried", False) else ""
    log.add("info", src.id, "fetch", "relay-channel",
            f"Fuente oficial no accesible desde el servidor; se usó {who} del {resp.archived_at}{kept}.")


def acquire(src: Source, fetcher, fixtures: Optional[Path], previous: PreviousPublication, log: EventLog) -> Acquired:
    from .fetch import FetchError, Response

    acq = Acquired(src)
    prev_name = f"sources/{src.id}.json"
    prev = previous.get(prev_name, carry=True)
    if prev:
        acq.previous_fingerprint = prev.get("fingerprint", "")
        # «fingerprintUrl»: la URL que dio la huella, también si la publicación anterior la arrastró («url» vacía).
        acq.previous_url = prev.get("fingerprintUrl") or prev.get("url") or ""
    resp = None
    try:
        if fixtures is not None:
            resp = _fixture_response(src, fixtures)
        else:
            resp = src.fetch(fetcher, prev) if src.fetch else fetcher.get(src.urls, archive=src.archive, save=src.save,
                                                                     accept=src.accept)
        acq.attempts = resp.attempts
        acq.raw = resp.body
        odd = None if src.binary else binary_body(resp.body)
        if odd:
            raise FormatChanged(odd)
        parsed = src.parse(resp)
        _drop_future(src, parsed, log)
        acq.data = parsed.data
        acq.ok = True
        acq.channel, acq.url = resp.channel, resp.url
        acq.retrieved_at, acq.archived_at, acq.sha256 = resp.retrieved_at, resp.archived_at, resp.sha256
        acq.fingerprint = parsed.fingerprint
        acq.warnings = parsed.warnings
        _log_parser_warnings(log, src.id, parsed.warnings)
        # Avisos del lector (meses no leídos, servidor sin respuesta con el histórico publicado, histórico viejo).
        for stage, code, msg in (parsed.meta or {}).get("events") or []:
            log.add("warning", src.id, stage, code, msg)
        _drift_events(src, prev, parsed, previous, prev_name, log)
        if acq.format_drift:
            log.add("warning", src.id, "parse", "format-drift",
                    f"Se detectó un cambio en el formato de la fuente (huella {acq.previous_fingerprint} → {parsed.fingerprint}). "
                    "El parseo siguió siendo válido; revisar que los valores sean coherentes.")
        acq.relay_carried, acq.upstream_down = bool(getattr(resp, "carried", False)), getattr(resp, "upstream_down", None)
        relay_event(src, resp, log)
        if resp.channel.startswith("archive"):
            log.add("warning", src.id, "fetch", "archive-channel",
                    f"Fuente oficial no accesible; se usó la copia del Internet Archive del {resp.archived_at}.")
    except FetchError as exc:
        acq.error = str(exc)
        acq.attempts = exc.attempts
        log.add("error" if src.critical else "warning", src.id, "fetch", "unreachable",
                f"{exc}. {causas.en_la_corrida(exc.attempts)} Intentos: {json.dumps(exc.attempts, ensure_ascii=False)[:1600]}")
    except FormatChanged as exc:
        acq.error = str(exc)
        log.add("error", src.id, "parse", "format-changed",
                f"Se detectó un cambio en el formato de la fuente. El dato permanece en validación. Detalle: {exc}")
    except Exception as exc:  # defensa: un parser con error no debe tumbar la corrida
        acq.error = f"{type(exc).__name__}: {exc}"
        log.add("error", src.id, "parse", "exception", acq.error)

    if not acq.ok:
        _carry_previous(acq, src, prev, previous, prev_name, log)
    return acq


#: Días hacia adelante que un periodo puede tener: el mes en curso y el siguiente (un trimestre móvil se rotula por su
#: mes central; la semana de OISST, por su miércoles).
FUTURE_DAYS = 45


def _drop_future(src: Source, parsed: Parsed, log: EventLog) -> None:
    """Quita los periodos posteriores a hoy + ``FUTURE_DAYS`` (un año mal escrito en la fuente) y avisa."""
    limit = (_utc_today() + timedelta(days=FUTURE_DAYS)).isoformat()
    gone = drift.drop_future(parsed.data, limit)
    if gone:
        log.add("warning", src.id, "validate", "future-period",
                f"{len(gone)} dato(s) con fecha posterior al {limit} (p. ej. {gone[0]}): un año mal escrito en la "
                "fuente. Se quitaron para que no se publiquen como el dato más reciente.")


def _drift_events(src: Source, prev: Optional[dict], parsed: Parsed, previous: PreviousPublication, prev_name: str,
                  log: EventLog) -> None:
    """Compara la serie leída con la de la publicación anterior (``enso.drift``), o avisa que no hubo con qué."""
    if prev and prev.get("data") is not None:
        # Misma forma pero peor que ayer: historia recortada, último dato hacia atrás o valores antiguos
        # reescritos (``enso.drift``). PSL reescribió así toda la serie Niño 3.4 ERSSTv6 entre el 6 y el 18 de
        # noviembre de 2026 (hasta +0,58 °C) sin cambiar la cabecera: la huella no lo vio. Una publicación que
        # arrastró el dato también sirve de base: es la última lectura buena (si no, el cambio que llega el día
        # en que la fuente vuelve no se compararía nunca).
        since = f" (base: lectura del {prev.get('retrievedAt')}, arrastrada)" if prev.get("carried") else ""
        for code, msg in drift.compare(prev["data"], parsed.data, src.id):
            log.add("warning", src.id, "validate", code, msg + since)
    elif drift.series(parsed.data) and previous.base and previous.state.get(prev_name) != "missing":
        # Sin base no hay comparación: que se vea (una fuente nueva, en cambio, no tiene publicación anterior).
        log.add("info", src.id, "validate", "drift-unchecked",
                "No se pudo leer la publicación anterior de esta fuente: hoy no se comparó su serie con la de ayer "
                f"({previous.state.get(prev_name) or 'sin dato'}).")


def _carry_previous(acq: Acquired, src: Source, prev: Optional[dict], previous: PreviousPublication, prev_name: str,
                    log: EventLog) -> None:
    """Fuente sin dato hoy: conserva el de la publicación anterior, o avisa que tampoco se pudo leer."""
    if prev and prev.get("data") is not None:
        acq.data = prev["data"]
        acq.carried = True
        acq.channel = "previous-publication"
        acq.retrieved_at = prev.get("retrievedAt", "")
        # La huella y la URL que la dio siguen siendo las de la publicación anterior (previous_url): mañana se
        # comparan con la URL que responda, no con una vacía.
        acq.fingerprint = prev.get("fingerprint", "")
        log.add("info", src.id, "fetch", "carried-forward",
                f"Se mantiene el último dato válido obtenido el {acq.retrieved_at}.")
    elif previous.state.get(prev_name) == "unreachable":
        log.add("warning", src.id, "fetch", "previous-unreachable",
                f"La fuente no respondió y tampoco se pudo leer su último dato de la publicación anterior "
                f"({prev_name}: el sitio falló o no respondió): esta publicación sale sin dato de la fuente y la "
                "siguiente no tendrá qué arrastrar.")


def binary_body(body: bytes) -> str:
    """Por qué una respuesta que debía ser texto es binaria, o "": el lector fallaba con un mensaje que no decía nada
    («no se encontraron filas…», un ``JSONDecodeError``) ante un cuerpo comprimido dos veces o un PDF
    (``tools/drift_sim.py``, mutación ``gzip``). No se descomprime: un servidor que manda gzip sin decirlo está mal
    configurado y se avisa (RFC 9110 §8.4: la codificación va en Content-Encoding)."""
    if body[:2] == b"\x1f\x8b":
        return "la respuesta llegó comprimida con gzip sin Content-Encoding (el servidor cambió su configuración)"
    if body[:5] == b"%PDF-":
        return "la respuesta es un PDF, no el archivo de texto esperado"
    if b"\x00" in body[:4096] and not body.startswith((b"\xff\xfe", b"\xfe\xff")):
        return "la respuesta es binaria (bytes nulos), no texto"
    return ""


def _fixture_response(src: Source, fixtures: Path):
    """Respuesta capturada; si la captura directa falló, la copia de archivo más reciente."""
    from .fetch import FetchError, Response

    p = fixtures / src.fixture
    meta = _fixture_meta(fixtures, src.fixture)
    if p.exists() and meta.get("status") in (None, 200):
        return Response(src.urls[0], p.read_bytes(), "fixture", 200, retrieved_at=meta.get("captured_at") or "")
    stem = src.fixture.rsplit(".", 1)[0]
    hist = sorted((fixtures / "history").glob(f"{stem}-[0-9]*")) if (fixtures / "history").exists() else []
    if hist:
        ts = hist[-1].stem.rsplit("-", 1)[1]
        from .fetch import _ts_iso
        return Response(src.urls[0], hist[-1].read_bytes(), "archive", 200, archived_at=_ts_iso(ts),
                        retrieved_at=meta.get("captured_at") or "")
    raise FetchError(f"sin fixture {src.fixture}", [])


ENFEN_BASE = "https://enfen.imarpe.gob.pe"


def _clean_wpdm(url: str) -> str:
    """Quita el parámetro «refresh» (token por visita) de los enlaces de descarga."""
    import html as _html
    import re as _re

    return _re.sub(r"[&?]refresh=[^&]*", "", _html.unescape(url))


def _communique_urls(item: dict) -> list[str]:
    """URL donde puede estar el PDF de un comunicado: la del listado y su
    PDF directo en la réplica de la DHN. La DHN pide una verificación humana
    a algunos clientes (como GitHub Actions) y entonces responde HTML, que se
    descarta; si falla también el anterior, se intenta el comunicado previo."""
    n, y = item["number"], item["year"]
    urls = [_clean_wpdm(item["url"]), item["url"],
            f"{peru.DHN_BASE}/Archivos/oceanografia/enfen/comunicado-oficial/{n:02d}-{y}.pdf"]
    return list(dict.fromkeys(urls))


def _need_communique(needs: Optional["manual.ManualNeeds"], item: dict, reason: str,
                     problem: Optional[str] = None) -> None:
    """Anota el comunicado para bajarlo a mano: sus URL de búsqueda y las que una persona abre en el navegador
    (la página de descarga del portal y el PDF de la DHN, que a un navegador le pide la verificación)."""
    if needs is None:
        return
    n, y = item["number"], item["year"]
    page = f"{ENFEN_BASE}/download/comunicado-oficial-enfen-n-{n:02d}-{y}/"
    dhn = f"{peru.DHN_BASE}/Archivos/oceanografia/enfen/comunicado-oficial/{n:02d}-{y}.pdf"
    urls = _communique_urls(item)
    needs.add(f"comunicado-{item['id']}", "comunicado", f"Comunicado oficial ENFEN N° {item['id']}", urls + [page],
              [page, dhn], reason, expect={"year": y, "number": n}, problem=problem)


def archived_copy(fetcher, urls: list[str], accept: tuple[str, ...], save: bool = False):
    """Solo el Internet Archive (sin volver a pedir las URL): la última ruta, después de las oficiales y del
    repositorio del IMARPE. ``None`` si no hay copia o el archivo no está permitido en esta corrida."""
    if not (getattr(fetcher, "allow_archive", False) and hasattr(fetcher, "_from_archive")):
        return None
    attempts: list = []
    for url in urls:
        got = fetcher._from_archive(url, attempts, fresh=save and getattr(fetcher, "allow_save", False))
        if got and (not accept or any(a in got.content_type.lower() for a in accept)):
            got.attempts = attempts
            return got
    return None


def _get_communique(fetcher, item: dict, problems: Optional[list] = None, gob_problems: Optional[list] = None):
    """PDF de un comunicado, en el orden documentado: sus URL (portal, réplica de la DHN) y las copias de los
    recolectores; gob.pe (oficial, publicado por el SENAMHI, sin verificación humana y al alcance de Actions:
    ``feeds.gobpe_enfen``); el repositorio del IMARPE (oficial; desde Actions, por la copia del Perú); y solo al final
    el Internet Archive (la copia de sus URL y cualquier PDF de su página de descarga del portal). ``problems`` recibe
    la causa si el repositorio falla y ``gob_problems``, si falla gob.pe."""
    from .fetch import FetchError, archive_prefix

    urls = _communique_urls(item)
    accept = ("pdf", "octet-stream")
    try:
        got = fetcher.get(urls, archive=False, accept=accept)
        if got.channel == "direct" and gobpe_enfen.is_gobpe(got.url):
            got.channel = "mirror"  # el ítem del listado vino de gob.pe: otra dirección oficial, no el portal
        return got
    except FetchError as exc:
        # gob.pe: el SENAMHI publica el mismo PDF el mismo día, en un CDN público que Actions alcanza. Es la ruta que
        # queda cuando la DHN pide verificación humana y el recolector del Perú no subió la copia.
        got = gobpe_enfen.communique_pdf(fetcher, item["year"], item["number"], gob_problems)
        if got is not None:
            got.attempts = exc.attempts + [{"url": got.url, "channel": "gob.pe"}]
            return got
        # El repositorio institucional del IMARPE: oficial y sin verificación humana. Actions no lo alcanza: lo lee de
        # la copia del Perú, que guarda la búsqueda por número, el paquete y el PDF con estas mismas URL.
        got = imarpe_repo.communique_pdf(fetcher, item["year"], item["number"], problems)
        if got is not None:
            got.attempts = exc.attempts + [{"url": got.url, "channel": "repositorio IMARPE"}]
            return got
        got = archived_copy(fetcher, urls, accept, save=True)
        if got is not None:
            got.attempts = exc.attempts + got.attempts
            return got
        page = f"{ENFEN_BASE}/download/comunicado-oficial-enfen-n-{item['number']:02d}-{item['year']}/"
        tried: list = []
        got = archive_prefix(fetcher, page, attempts=tried)
        if got is not None:
            got.attempts = exc.attempts + tried
            return got
        last = tried[-1] if tried else {}
        note = next((a["note"] for a in tried if a.get("channel") == "archive-prefix"),
                    f"consulta sin respuesta: {last.get('status') or last.get('error') or 'sin intento'}")
        raise FetchError(f"{exc} (archivo por prefijo: {note})", exc.attempts + tried) from exc


def _probe_communique(fetcher, py: int, pn: int, log: EventLog) -> Optional[dict]:
    """Busca el comunicado N° ``pn``-``py`` antes de que aparezca en el listado: su PDF en la réplica de la DHN o
    su página de descarga en el portal del ENFEN."""
    from .fetch import FetchError

    # Primero el PDF directo en la réplica de la DHN (rápido y sin archivo).
    dhn = f"{peru.DHN_BASE}/Archivos/oceanografia/enfen/comunicado-oficial/{pn:02d}-{py}.pdf"
    try:
        r = fetcher.get([dhn], archive=False, accept=("pdf", "octet-stream"))
        if r.body[:5] == b"%PDF-":
            log.add("info", "enfen-comunicados", "fetch", "probe-found",
                    f"Se detectó el comunicado {pn:02d}-{py} en la réplica de la DHN antes de que apareciera en el listado.")
            return {"year": py, "number": pn, "kind": "oficial", "id": f"{pn:02d}-{py}", "url": dhn}
    except FetchError:
        pass
    page = f"{ENFEN_BASE}/download/comunicado-oficial-enfen-n-{pn:02d}-{py}/"
    try:
        # Sin Save Page Now: el servidor del ENFEN no le responde al Internet Archive (HTTP 523) y la página
        # casi nunca existe todavía; cada captura fallida costaba hasta un minuto del tiempo de las fuentes
        # oficiales y contaba como fallo de Save Page Now para el comunicado que sí hay que capturar.
        r = fetcher.get([page], archive=True, save=False, accept=("html",))
    except FetchError:
        return None
    url = peru.download_button(r.text, page)
    if url:
        log.add("info", "enfen-comunicados", "fetch", "probe-found",
                f"Se detectó el comunicado {pn:02d}-{py} antes de que apareciera en el listado.")
        return {"year": py, "number": pn, "kind": "oficial", "id": f"{pn:02d}-{py}", "url": url}
    return None


def portal_enfen_listing(fetcher, log: EventLog, seen: Optional[list] = None) -> list[dict]:
    """Listado de comunicados de las páginas del portal del ENFEN y de la réplica de la DHN (las otras URL de
    la fuente), unidos: una copia del Perú de hace días del listado del portal no tapa la réplica de la DHN,
    que GitHub Actions sí lee y puede traer un comunicado más nuevo. ``seen`` recibe ``(canal, archived_at)`` de
    cada listado leído (``_listing_freshness``)."""
    from .fetch import FetchError

    found = []
    for url in SOURCE_BY_ID["enfen-comunicados"].urls[1:]:
        try:
            r = fetcher.get([url], archive=False, accept=("html",))
            found.append(peru.parse_enfen_listing(r.text).data)
            if seen is not None:
                seen.append((r.channel, r.archived_at))
        except (FetchError, FormatChanged) as exc:
            log.add("info", "enfen-comunicados", "fetch", "listing-unread",
                    f"No se pudo contrastar con el listado {url}: {exc}"[:400])
    return merge_enfen_listings(*found)


def merge_enfen_listings(*listings: list[dict]) -> list[dict]:
    """Une listados de comunicados sin repetir números. Para un mismo comunicado vale el primero que trae un
    enlace de descarga del PDF (portal o DHN) y si no, el primero que aparece."""
    merged: dict[tuple, dict] = {}
    for lst in listings:
        for item in lst or []:
            key = (item.get("kind", "oficial"), item["year"], item["number"])
            pdf = "wpdmdl=" in item.get("url", "") or item.get("url", "").endswith(".pdf")
            if key not in merged or (pdf and not ("wpdmdl=" in merged[key].get("url", "")
                                                   or merged[key].get("url", "").endswith(".pdf"))):
                merged[key] = {**merged.get(key, {}), **item} if key in merged else dict(item)
    out = list(merged.values())
    out.sort(key=lambda i: (i.get("kind", "oficial") == "oficial", i["year"], i["number"]), reverse=True)
    return out


def _listing_freshness(seen: list, log: EventLog) -> None:
    """``listing-stale`` si ningún listado de comunicados se leyó en vivo en esta corrida (portal, réplica de la DHN,
    gob.pe) y la copia más reciente de un recolector tiene más de ``RELAY_STALE_HOURS``: un comunicado nuevo podría
    estar publicado sin que el sitio lo vea, y ``official-overdue`` recién lo diría días después de su fecha."""
    from .fetch import _age_hours

    if any(ch in ("direct", "mirror") for ch, _ in seen):
        return
    ages = [_age_hours(at) for ch, at in seen if ch.startswith("relay") and at]
    freshest = min(ages, default=float("inf"))
    if freshest <= RELAY_STALE_HOURS:
        return
    log.add("warning", "enfen-comunicados", "fetch", "listing-stale",
            "Ningún listado de comunicados del ENFEN respondió en vivo (portal, réplica de la DHN, gob.pe) y "
            + (f"la copia más reciente de un recolector tiene {freshest:.0f} h" if ages else "no hay copias de los recolectores")
            + ": un comunicado nuevo podría estar publicado sin que el sitio lo detecte.")


#: Sondeo de comunicados que el listado todavía no muestra (``enfen_latest``): hasta PROBE_AHEAD números después del
#: último conocido; PROBE_MAX_MISSES números seguidos sin comunicado cortan la búsqueda.
PROBE_AHEAD = 6
PROBE_MAX_MISSES = 2


def enfen_latest(acq: Acquired, fetcher, fixtures: Optional[Path], previous: PreviousPublication,
                 log: EventLog, today: date, needs: Optional["manual.ManualNeeds"] = None) -> None:
    """Comunicado más reciente (``_enfen_latest``) y, si el repositorio del IMARPE falló en esta corrida, su
    incidencia (una advertencia por causa: ``repository-unreachable`` o ``repository-format``)."""
    repo_problems: list = []
    gob_problems: list = []
    try:
        _enfen_latest(acq, fetcher, fixtures, previous, log, today, needs, repo_problems, gob_problems)
        if isinstance(acq.data, dict) and acq.data.get("latest"):
            acq.data["latest"] = _reread_communique(acq.data["latest"], previous, fetcher, log)
    finally:
        imarpe_repo.log_problems(log, repo_problems, "los comunicados del ENFEN")
        gobpe_enfen.log_problems(log, gob_problems, "los comunicados del ENFEN")


def _enfen_latest(acq: Acquired, fetcher, fixtures: Optional[Path], previous: PreviousPublication,
                  log: EventLog, today: date, needs: Optional["manual.ManualNeeds"], repo_problems: list,
                  gob_problems: Optional[list] = None) -> None:
    """Completa el listado ENFEN con el comunicado más reciente (PDF).

    1. Toma el número más alto entre los listados (API de WordPress, portal o
       réplica de la DHN, gob.pe y repositorio del IMARPE), la entrada de
       WordPress y la publicación anterior. Si ninguno respondió en vivo y la
       copia de los recolectores es vieja, ``listing-stale``.
    2. Sondea hasta ``PROBE_AHEAD`` (6) números siguientes, y en enero el
       n.º 01 del año nuevo; ``PROBE_MAX_MISSES`` (dos) ausencias seguidas
       cortan. Cada número se busca como PDF en la réplica de la DHN y por su
       página de descarga (``/download/comunicado-oficial-enfen-n-NN-AAAA/``):
       así un comunicado nuevo se detecta aunque el listado o su copia de
       archivo estén desactualizados.
    3. Descarga el PDF (``_get_communique``: directo, copias de los
       recolectores y de la consola, gob.pe, repositorio del IMARPE e
       Internet Archive) y lo parsea. Si el PDF ya fue leído en la corrida anterior, se
       reutiliza.
    """
    from .fetch import FetchError, Response

    data = acq.data if isinstance(acq.data, dict) else {}
    listing = list(data.get("listing") or [])
    prev_src = previous.get("sources/enfen-comunicados.json") or {}
    prev_latest = (prev_src.get("data") or {}).get("latest")
    # Comunicado leído de la entrada de WordPress: es un candidato, no el último. Desde el N° 14-2026 el ENFEN
    # publica los comunicados solo como PDF en el listado del portal y la API se quedó en el N° 13 (julio), así
    # que se compara con el listado del portal y con la publicación anterior antes de darlo por vigente.
    candidate = data.pop("latest", None)
    if fixtures is None:
        # Siempre se contrastan los otros listados (portal y réplica de la DHN): el que respondió primero puede
        # ser la API de WordPress, que se quedó atrás, o una copia del Perú o del archivo de hace días.
        seen = [(acq.channel, acq.archived_at)] if acq.ok else []
        listing = merge_enfen_listings(listing, portal_enfen_listing(fetcher, log, seen))
        # gob.pe (publicaciones del SENAMHI): el comunicado nuevo aparece el mismo día y Actions lo lee en vivo. Va
        # después del portal y de la DHN: para un mismo número gana el enlace del portal o de la DHN.
        listing = merge_enfen_listings(listing, gobpe_enfen.communiques(fetcher, problems=gob_problems, seen=seen))
        _listing_freshness(seen, log)
        # El repositorio del IMARPE (directo o por la copia del Perú) deposita cada comunicado unos días después: va
        # último, así una entrada del portal o de la DHN (con enlace al PDF) gana para el mismo número.
        try:
            listing = merge_enfen_listings(listing, imarpe_repo.communiques(fetcher, problems=repo_problems))
        except Exception as exc:  # noqa: BLE001 — una ruta más nunca detiene la corrida
            repo_problems.append(f"{type(exc).__name__}")
    known = [(i["year"], i["number"]) for i in listing if i.get("kind", "oficial") == "oficial"]
    for c in (prev_latest, candidate):
        if c:
            known.append((c["year"], c["number"]))
    if not known and fixtures is None:
        return

    if fixtures is None and known:
        y, n = max(known)
        probes = [(today.year, 1)] if today.month == 1 and y < today.year else []
        # Se sigue sondeando mientras aparezcan comunicados (hasta PROBE_AHEAD números): si el listado se atrasó
        # varios números, el más reciente se encuentra igual. PROBE_MAX_MISSES números seguidos sin comunicado
        # cierran la búsqueda.
        probes += [(y, n + k) for k in range(1, PROBE_AHEAD + 1)]
        misses = 0
        for py, pn in probes:
            if misses >= PROBE_MAX_MISSES:
                break
            found = _probe_communique(fetcher, py, pn, log)
            if found:
                listing.insert(0, found)
                misses = 0
            else:
                misses += 1
        listing.sort(key=lambda i: (i.get("kind", "oficial") == "oficial", i["year"], i["number"]), reverse=True)

    top = listing[0] if listing else None
    # Lo más reciente que ya se leyó: la entrada de WordPress o la publicación anterior (a igual número, la
    # lectura de hoy).
    read = [c for c in (candidate, prev_latest) if c]
    best = max(read, key=lambda c: (c["year"], c["number"])) if read else None  # a igual número, la de hoy
    if best and (not top or (best["year"], best["number"]) >= (top["year"], top["number"])):
        data["latest"] = best
        data["listing"] = listing[:6]
        acq.data = data
        return
    prev_latest = best

    if fixtures is not None:
        pdfs = sorted((fixtures / "history").glob("enfen-pdf-imarpe-*.txt"))
        pdfs = [p for p in pdfs if p.read_bytes()[:5] == b"%PDF-"]
        item = top or {"id": "", "year": 0, "number": 0, "url": ""}
        # El PDF capturado del comunicado más reciente del listado, si está.
        def _number(p: Path):
            m = peru.NUMBER_RE.search(peru.pdf_text(p.read_bytes())[:3000])
            return (int(m.group(2)), int(m.group(1))) if m else None

        chosen = next((p for p in reversed(pdfs) if item["id"] and _number(p) == (item["year"], item["number"])), None)
        chosen = chosen or (pdfs[-1] if pdfs else None)
        candidates = [(item, [Response(item["url"], chosen.read_bytes(), "archive", 200)])] if chosen else []
    else:
        # El más reciente y, si no se puede leer, los anteriores: un estado
        # anterior marcado como vencido es mejor que ninguno.
        oficial = [i for i in listing if i.get("kind", "oficial") == "oficial"][:3]
        candidates = [(i, None) for i in oficial]
    failures = []
    for k, (item, canned) in enumerate(candidates):
        resp = None
        # Solo el más reciente se pide a mano: los anteriores ya no son el vigente.
        need = needs if k == 0 and fixtures is None else None
        if prev_latest and (prev_latest["year"], prev_latest["number"]) >= (item["year"], item["number"]):
            data["latest"] = prev_latest
            break
        try:
            resp = canned[0] if canned else _get_communique(fetcher, item, repo_problems, gob_problems)
            if resp.body[:5] != b"%PDF-":
                raise FormatChanged("enfen: la descarga no es un PDF")
            text = peru.pdf_text(resp.body)
            c = peru.parse_enfen_communique(text, source=_clean_wpdm(item["url"]))
            got_id = (c.data.get("year"), c.data.get("number"))
            if fixtures is None and None not in got_id and got_id != (item["year"], item["number"]):
                # Otro comunicado detrás de la URL de este (una copia subida a mano equivocada, un enlace del
                # portal mal puesto): no se publica como si fuera el buscado.
                raise FormatChanged(f"el PDF es el comunicado {got_id[1]:02d}-{got_id[0]}, no el {item['id']} "
                                    f"(canal {resp.channel})")
            acq.documents.append(resp.body)  # solo el comunicado validado se archiva
            _communique_extras(c, text, _clean_wpdm(item["url"]), fetcher, log)
        except FetchError as exc:
            failures.append(f"{item['id']}: {exc}")
            _need_communique(need, item, manual.reason_from(exc.attempts, "Ninguna ruta automática dio el PDF."))
            continue
        except FormatChanged as exc:
            failures.append(f"{item['id']}: {exc}")
            _need_communique(need, item, "La descarga automática no dio un PDF legible del comunicado.",
                             str(exc) if resp is not None and resp.channel == "relay-manual" else None)
            continue
        except Exception as exc:  # pypdf u otro error inesperado
            failures.append(f"{item['id']}: {type(exc).__name__}: {exc}")
            _need_communique(need, item, "La descarga automática no dio un PDF legible del comunicado.",
                             f"{type(exc).__name__}: {exc}" if resp is not None and resp.channel == "relay-manual" else None)
            continue
        if getattr(resp, "page", None) and "repositorio.imarpe.gob.pe" in resp.url:
            c.data["repositoryUrl"] = resp.page  # la dirección oficial que sí sirvió el PDF
        c.data["channel"] = resp.channel
        c.data["archived_at"] = resp.archived_at
        if resp.channel == "relay-manual" and needs is not None:
            needs.mark_used(f"comunicado-{item['id']}", f"Comunicado oficial ENFEN N° {item['id']}", resp.url,
                            resp.archived_at)
        c.data["archive"] = archive.source_path("enfen-comunicados", resp.body)
        data["latest"] = c.data
        if resp.channel.startswith("archive") and fixtures is None:
            log.add("warning", "enfen-comunicados", "fetch", "archive-channel",
                    f"El PDF del comunicado {item['id']} se obtuvo del Internet Archive ({resp.archived_at}).")
        break
    if failures:
        log.add("error", "enfen-comunicados", "fetch", "communique-unread",
                "No se pudo leer el PDF del comunicado " + "; ".join(failures)[:1500])
    if not data.get("latest") and prev_latest:
        data["latest"] = prev_latest
    data["listing"] = listing[:6]
    acq.data = data
    if not acq.ok and data.get("latest"):
        acq.ok = True


def _communique_extras(c, text: str, url: str, fetcher, log: EventLog) -> None:
    """Lo que se lee del comunicado además de sus campos (``c.data``): la perspectiva (magnitud esperada por región,
    con su oración), si quedó algo sin leer, el enlace al informe técnico, las advertencias del lector y la huella del
    lector (``reports.reader_version``)."""
    c.data["outlook"] = reports.communique_outlook(text, c.data.get("status"))
    unread = reports.outlook_unread(text, c.data["outlook"])
    if unread:
        # El comunicado trae una perspectiva con magnitud que no se pudo leer (toda o una región): queda marcado (la
        # incidencia la anota Builder.official en cada corrida) y, si hay modelo de lenguaje configurado, una
        # propuesta para revisión (nunca se publica sola).
        c.data["outlookUnread"] = unread
        proposal = reports.llm_extract(getattr(fetcher, "client", None), "enfen-perspectiva", text, url=url,
                                       published=c.data.get("issued"))
        if proposal:
            c.data["outlookReview"] = proposal
        reports.llm_unavailable(log, proposal)
    c.data["informe_url"] = reports.informe_link(text)
    # Las advertencias del comunicado se guardan con él y Builder.official las anota en cada corrida mientras siga
    # vigente: si no, el issue se cerraría solo en la corrida siguiente.
    if c.warnings:
        c.data["warnings"] = list(c.warnings)
    c.data["reader"] = reports.reader_version()


#: Lo que una relectura conserva de la lectura anterior: de dónde y cuándo llegó el PDF, no lo que dice.
_KEPT_ON_REREAD = ("source", "channel", "archived_at", "archive", "repositoryUrl")


def _archived_pdf(previous: Optional[PreviousPublication], rel: str) -> bytes:
    """La copia archivada ``rel`` de la publicación anterior, si es un PDF; si no, ``FormatChanged``."""
    body = previous.get_bytes(rel) if previous is not None else None
    if not body or body[:5] != b"%PDF-":
        raise FormatChanged(f"la copia archivada {rel} no se pudo leer o no es un PDF")
    return body


def _read_archived_communique(latest: dict, previous: Optional[PreviousPublication], fetcher, log: EventLog) -> dict:
    """Lo que dice la copia archivada del comunicado ``latest``, leída con el lector de hoy; ``FormatChanged`` si es
    otro comunicado."""
    rel = latest["archive"]
    text = peru.pdf_text(_archived_pdf(previous, rel))
    c = peru.parse_enfen_communique(text, source=latest.get("source") or "")
    if (c.data.get("year"), c.data.get("number")) != (latest.get("year"), latest.get("number")):
        raise FormatChanged(f"la copia archivada {rel} es el comunicado {c.data.get('number')}-{c.data.get('year')}")
    _communique_extras(c, text, latest.get("source") or "", fetcher, log)
    return {**c.data, **{k: latest[k] for k in _KEPT_ON_REREAD if k in latest}}


def _reread_communique(latest: Optional[dict], previous: Optional[PreviousPublication], fetcher,
                       log: EventLog) -> Optional[dict]:
    """El comunicado vigente leído con el lector de hoy, desde su copia archivada, si la lectura publicada es de otro
    lector (``reader`` distinto de ``reports.reader_version()``, o sin él). Un comunicado ya leído no se vuelve a
    bajar: sin esto, una mejora del lector no le llegaba nunca (el N° 22-2026 siguió publicado con el resumen roto y
    sin la perspectiva de Niño 1+2 que el lector ya sabía leer). Si la copia no se puede leer o es otro comunicado,
    queda la lectura anterior y ``communique-reread-failed``: lo publicado salió de un lector que ya no es el de hoy.
    Sin PDF archivado (la entrada de WordPress, que se lee de nuevo en cada corrida) no hay de dónde releer."""
    if not isinstance(latest, dict) or not latest.get("archive") or latest.get("reader") == reports.reader_version():
        return latest
    was = latest.get("reader") or "sin huella"
    try:
        new = _read_archived_communique(latest, previous, fetcher, log)
    except Exception as exc:  # noqa: BLE001 — sin relectura queda la lectura anterior, con su incidencia
        log.add("warning", "enfen-comunicados", "parse", "communique-reread-failed",
                f"El comunicado {latest.get('id')} se publica con la lectura de un lector anterior ({was}; el de hoy "
                f"es {reports.reader_version()}) porque no se pudo releer: {type(exc).__name__}: {exc}"[:600]
                + ". Puede faltarle lo que el lector de hoy sí lee (perspectiva, resumen); revisar la copia archivada "
                "en sources/enfen-comunicados.json.")
        return latest
    log.add("info", "enfen-comunicados", "parse", "communique-reread",
            f"El comunicado {latest.get('id')} se releyó desde su copia archivada con el lector de hoy "
            f"({reports.reader_version()}; antes {was}).")
    return new


def _fixture_meta(fixtures: Path, name: str) -> dict:
    idx = fixtures / "index.json"
    if not idx.exists():
        return {}
    data = json.loads(idx.read_text(encoding="utf-8"))
    for e in data.get("entries", []):
        if e.get("name") == name:
            return {"status": e.get("status"), "captured_at": data.get("captured_at")}
    return {"captured_at": data.get("captured_at")}


# ---------------------------------------------------------------------------
# Derivados
# ---------------------------------------------------------------------------
#: Base de los índices que siguen el método del ONI (ONI de NOAA e ICEN del ENFEN): cada tramo de 5 años se compara con
#: los 30 años centrados en él, y los últimos con 1991–2020. Decir solo «1991–2020» era falso para la historia.
MOVING_BASE = "móvil de 30 años centrados, renovada cada 5 años (la vigente, 1991–2020)"
#: El ONI ya rotó: en oni.ascii.txt la climatología implícita (TOTAL − ANOM) de 2011 en adelante es la media 1996–2025
#: (JFM 26,78 frente a 26,90 de 1991–2020), y la de 2006–2010 sigue en 1991–2020. El ICEN del IGP aún cuadra con
#: ERSSTv5 y 1991–2020. Por eso cada índice declara la suya (``tests/test_ready_science_ux.py`` la deduce de los datos).
ONI_BASE = "móvil de 30 años centrados, renovada cada 5 años (la vigente, 1996–2025)"
#: Desde marzo de 2026 el NCEP dejó de correr el CDAS (extensión en tiempo real del reanálisis NCEP/NCAR R1) y lo
#: reemplazó por el CORe (aviso SCN 26-12 del NWS; PSL, «R1 updates to end»). CPC siguió publicando los índices de
#: alisios sin anotar el cambio: la serie empalma R1 hasta febrero de 2026 con CORe después.
WIND_SOURCE = ("Desde marzo de 2026 NOAA calcula estos vientos con el reanálisis CORe, que reemplazó al CDAS/R1; "
               "los meses anteriores vienen de R1 y el empalme puede tener un pequeño salto.")
#: Diferencia máxima admitida entre el ICEN y la media de 3 meses de Niño 1+2 OISST (``Builder._corroborate_icen``).
ICEN_OISST_TOLERANCE = 1.0
#: Lo más que el ICEN oficial cambió de un mes al siguiente en 1950–2026: 1,06 °C (marzo de 2023); en 2026, 0,72.
ICEN_MONTHLY_STEP = 1.2
#: Errores del informe que invalidan su tabla de índices (los mismos que retienen el ICEN temporal en
#: ``reports.informe_summary``): con ellos el último oficial de esa tabla no se publica.
INFORME_INDEX_BLOCKERS = frozenset({"informe-index-months", "informe-schema", "informe-other-communique"})


def _index_table_rejected(inf: dict) -> bool:
    """Si el informe trae un error que invalida su tabla de índices (``INFORME_INDEX_BLOCKERS``)."""
    return bool(INFORME_INDEX_BLOCKERS & {i.get("code") for i in inf.get("issues") or []
                                          if isinstance(i, dict) and i.get("severity") == "error"})


def _shift_month(period: str, d: int) -> str:
    k = int(period[:4]) * 12 + int(period[5:7]) - 1 + d
    return f"{k // 12:04d}-{k % 12 + 1:02d}"


def _months_between(a: str, b: str) -> int:
    return (int(b[:4]) * 12 + int(b[5:7])) - (int(a[:4]) * 12 + int(a[5:7]))
WIND_NOTE = "CPC la publica en base 1981–2010; el observatorio la lleva a 1991–2020. " + WIND_SOURCE


def centered_mean3(points: list[dict]) -> list[dict]:
    """Media móvil de 3 meses centrada (metodología ICEN, ENFEN 01-2024)."""
    out = []
    for i in range(1, len(points) - 1):
        trio = points[i - 1: i + 2]
        if all(p["value"] is not None for p in trio) and _consecutive([p["period"] for p in trio]):
            out.append({"period": points[i]["period"], "value": round(sum(p["value"] for p in trio) / 3, 2)})
    return out


def _consecutive(periods: list[str]) -> bool:
    idx = [int(p[:4]) * 12 + int(p[5:7]) for p in periods]
    return all(b - a == 1 for a, b in zip(idx, idx[1:]))


def troup_soi(tahiti: list[dict], darwin: list[dict], base=(1951, 1992)) -> list[dict]:
    """SOI en escala Troup (BoM): 10 × (ΔP − media) / desv. estándar, por mes.

    ΔP = Tahití − Darwin (hPa). La climatología mensual usa 1951–1992,
    el periodo común más largo disponible en los archivos de NOAA/CPC
    (BoM usa 1933–1992; ver docs/metodologia.md y la validación contra
    valores archivados de BoM en las pruebas).
    """
    d = {p["period"]: p["value"] for p in darwin if p["value"] is not None}
    diff = [(p["period"], p["value"] - d[p["period"]]) for p in tahiti if p["value"] is not None and p["period"] in d]
    by_month: dict[int, list[float]] = {}
    for per, v in diff:
        if base[0] <= int(per[:4]) <= base[1]:
            by_month.setdefault(int(per[5:7]), []).append(v)
    stats = {}
    for m, vals in by_month.items():
        mu = sum(vals) / len(vals)
        sd = (sum((x - mu) ** 2 for x in vals) / (len(vals) - 1)) ** 0.5
        stats[m] = (mu, sd)
    out = []
    for per, v in diff:
        mu, sd = stats.get(int(per[5:7]), (None, None))
        if mu is None or not sd:
            continue
        out.append({"period": per, "value": round(10 * (v - mu) / sd, 1)})
    return out


def month_age(period: str, today: date) -> int:
    """Días desde el último día del periodo mensual (o desde la fecha exacta)."""
    if len(period) >= 10:
        d = date.fromisoformat(period[:10])
    else:
        y, m = int(period[:4]), int(period[5:7])
        d = date(y + (m // 12), m % 12 + 1, 1) - timedelta(days=1)
    return (today - d).days


def last_valid(points: list[dict]) -> Optional[dict]:
    for p in reversed(points or []):
        if p.get("value") is not None:
            return p
    return None


# ---------------------------------------------------------------------------
# Construcción de la publicación
# ---------------------------------------------------------------------------
class Builder:
    def __init__(self, acquired: dict[str, Acquired], log: EventLog, today: date):
        self.a = acquired
        self.log = log
        self.today = today
        self.series: dict[str, dict] = {}

    def data(self, sid: str):
        a = self.a.get(sid)
        return a.data if a and a.data is not None else None

    def add_series(self, key: str, points: list[dict], *, label: str, units: str, scope: str, source: str,
                   frequency: str, slo_days: int, description: str, climatology: str = "",
                   period_kind: str = "month", category: Optional[Callable] = None, history_from: str = "1950-01"):
        pts = [{"period": p["period"], "value": p["value"]} for p in points if p["period"] >= history_from]
        if not pts:
            self.log.add("warning", source, "derive", "empty-series", f"Serie {key} sin datos")
            return
        lv = last_valid(pts)
        age = month_age(lv["period"], self.today) if lv else None
        acq = self.a.get(source)
        stale = age is None or age > slo_days
        latest = {
            "period": lv["period"] if lv else None, "value": lv["value"] if lv else None,
            "ageDays": age, "stale": stale, "carried": bool(acq and acq.carried),
        }
        prev = None
        if lv:
            i = pts.index(lv)
            prev = next((p for p in reversed(pts[:i]) if p["value"] is not None), None)
        if prev:
            latest["previous"] = {"period": prev["period"], "value": prev["value"],
                                  "change": round(lv["value"] - prev["value"], 2)}
        if category and lv:
            latest["category"] = category(lv["value"])
        if stale and lv:
            self.log.add("warning", source, "validate", f"stale-{key}",
                         f"El último dato de {label} corresponde a {lv['period']} ({age} días); supera el umbral de {slo_days} días.")
        self.series[key] = {
            "id": key, "label": label, "units": units, "scope": scope, "source": source,
            "frequency": frequency, "periodKind": period_kind, "sloDays": slo_days,
            "description": description, "climatology": climatology, "latest": latest, "points": pts,
        }

    def _ersst_series(self) -> None:
        """Niño 1+2 y Niño 3.4 de ERSSTv6, llevados a la base 1991–2020."""
        # ERSSTv6 (NOAA dejó de actualizar ERSSTv5 en 2026). PSL publica la
        # anomalía con base 1981–2010; se lleva a 1991–2020 restando la media
        # de cada mes en ese periodo. No se usa para estimar el ICEN: frente
        # al ICEN oficial difiere hasta 0,7 °C (ver docs/metodologia.md).
        for sid, key, label, region in (
            ("psl-ersst6-nino12", "nino12", "Niño 1+2", "Niño 1+2 (0°–10°S, 90°–80°O), frente a Ecuador y el norte del Perú"),
            ("psl-ersst6-nino34", "nino34", "Niño 3.4", "Niño 3.4 (5°N–5°S, 170°–120°O), Pacífico central"),
        ):
            pts = self.data(sid)
            if not pts:
                continue
            try:
                pts = cpc.rebase_anomalies(pts, (1991, 2020))
            except FormatChanged as exc:
                self.log.add("error", sid, "derive", "rebase-failed", str(exc))
                continue
            pts = self._follow_cpc(key, pts)
            self.add_series(key, pts, label=f"{label} (ERSSTv6)", units="degC", scope="coastal" if key == "nino12" else "basin",
                            source=sid, frequency="mensual", slo_days=50, climatology="1991–2020",
                            category=(lambda v: {"tone": sig.coastal_tone(v)}) if key == "nino12"
                            else (lambda v: {"tone": sig.anomaly_tone(v)}),
                            description=f"Anomalía mensual de TSM en la región {region}. NOAA ERSSTv6, llevada a la base 1991–2020.")

    def _follow_cpc(self, key: str, pts: list[dict]) -> list[dict]:
        """Niño 3.4 ERSSTv6 de PSL frente al de CPC (``detrend.nino34``): el mismo producto con otra climatología, que
        en cada mes del año difieren en una cantidad fija. Si un mes reciente se aparta de esa diferencia habitual
        (``drift.offset_breaks``), se publica el valor de CPC más la diferencia habitual: con ese archivo calcula CPC el
        ONI y el RONI oficiales, y el sitio no debe dar para el mismo mes otro Niño 3.4. Así pasó con octubre de 2026
        (PSL 2,72 frente a CPC 2,83, cuando el resto de los meses difieren en ±0,02 de lo habitual; el OISST de CPC
        y el ONI siguen a CPC)."""
        cpc_ = self.data("cpc-nino34-detrend") if key == "nino34" else None
        breaks = drift.offset_breaks(cpc_, pts) if cpc_ else []
        if not breaks:
            return pts
        fix = {k: d - usual for k, d, usual in breaks}
        k, d, usual = breaks[-1]
        self.log.add("info", "psl-ersst6-nino34", "validate", "nino34-products-disagree",
                     f"Niño 3.4 ERSSTv6 de PSL y de CPC (detrend.nino34) no cuadran en {len(breaks)} meses recientes "
                     f"(el último: {k}, PSL − CPC = {d:+.2f} °C frente a {usual:+.2f} °C habitual para ese mes). Se "
                     "publica el valor de CPC llevado a la base de PSL, porque CPC calcula con él el ONI y el RONI.")
        return [{**p, "value": round(p["value"] - fix[p["period"]], 2)} if p["period"] in fix else p for p in pts]

    def _oisst_series(self) -> None:
        """Las cuatro regiones Niño del análisis OISST v2.1 (CPC)."""
        oi = self.data("cpc-sstoi")
        if oi:
            meta = dict(units="degC", source="cpc-sstoi", frequency="mensual", slo_days=50, climatology="1991–2020",
                        category=lambda v: {"tone": sig.anomaly_tone(v)}, history_from="1982-01")
            # La costa usa el rango neutro del ENFEN [−0,7; +0,5], no el ±0,5 de la cuenca (``sig.coastal_tone``).
            self.add_series("nino12_oisst", oi["anom"]["nino12"], label="Niño 1+2 (OISST)", scope="coastal",
                            description="Anomalía mensual de TSM Niño 1+2 del análisis OISST v2.1. Disponible antes que ERSST.",
                            **{**meta, "category": lambda v: {"tone": sig.coastal_tone(v)}})
            self.add_series("nino34_oisst", oi["anom"]["nino34"], label="Niño 3.4 (OISST)", scope="basin",
                            description="Anomalía mensual de TSM Niño 3.4 del análisis OISST v2.1. Disponible antes que ERSST.", **meta)
            self.add_series("nino3_oisst", oi["anom"]["nino3"], label="Niño 3 (OISST)", scope="basin",
                            description="Anomalía mensual de TSM en la región Niño 3 (5°N–5°S, 150°–90°O), OISST v2.1.", **meta)
            self.add_series("nino4_oisst", oi["anom"]["nino4"], label="Niño 4 (OISST)", scope="basin",
                            description="Anomalía mensual de TSM en la región Niño 4 (5°N–5°S, 160°E–150°O), OISST v2.1.", **meta)

    def _wind_series(self) -> None:
        """Índices de alisios a 850 hPa de NOAA/CPC (anomalía y valor), por región."""
        for sid, key, label, region in (("cpc-wpac850", "wpac850", "Alisios Pacífico occidental", "135°E–180°"),
                                        ("cpc-cpac850", "cpac850", "Alisios Pacífico central", "175°O–140°O"),
                                        ("cpc-epac850", "epac850", "Alisios Pacífico oriental", "135°O–120°O")):
            d = self.data(sid)
            if not d:
                continue
            anom = self._wind_anomaly(sid, d.get("anomaly"))
            if anom:
                self.add_series(f"{key}_anom", anom, label=f"{label} (anomalía)", units="m_per_s", scope="basin",
                                source=sid, frequency="mensual", slo_days=50, climatology="1991–2020", history_from="1979-01",
                                category=lambda v: {"tone": "warm" if v <= -1 else "cool" if v >= 1 else "neutral"},
                                description=f"Anomalía del índice de vientos alisios a 850 hPa ({region}, 5°N–5°S). Negativa = alisios más débiles o vientos del oeste (favorece El Niño); positiva = alisios más fuertes. {WIND_NOTE}")
            if d.get("original"):
                self.add_series(key, d["original"], label=label, units="m_per_s", scope="basin", source=sid,
                                frequency="mensual", slo_days=50, history_from="1979-01",
                                description=f"Índice de vientos alisios a 850 hPa ({region}, 5°N–5°S) de NOAA/CPC, en m/s con signo invertido: positivo = viento del este, la dirección de los alisios; negativo = flujo de oeste a este. {WIND_SOURCE}")

    def _wind_anomaly(self, sid: str, pts: Optional[list[dict]]) -> Optional[list[dict]]:
        """La anomalía de CPC viene en la base 1981–2010 (``Readme.index.shtml``); se lleva a 1991–2020 como el resto
        del sitio. Hasta diciembre de 2026 se publicaba con el rótulo 1991–2020 sin cambiarla (hasta 1,1 m/s de
        diferencia en el Pacífico occidental en noviembre y diciembre)."""
        if not pts:
            return None
        try:
            return cpc.rebase_anomalies(pts, (1991, 2020))
        except FormatChanged as exc:
            self.log.add("error", sid, "derive", "rebase-failed", str(exc))
            return None

    def _corroborate_icen(self) -> None:
        """El último ICEN del IGP frente a la media de 3 meses centrada de Niño 1+2 OISST (CPC), que es otra medida
        del mismo mar. En 1982–2026 se apartaron a lo sumo 1,03 °C (1983, con pocos datos de satélite; desde 2000,
        0,71 °C en mayo de 2007): más de ``ICEN_OISST_TOLERANCE`` dice que uno de los dos trae un error. Así un valor récord del
        ICEN (``value-beyond-record``, que se publica) queda corroborado o en duda sin revisarlo a mano."""
        icen, oi = self.series.get("icen"), self.series.get("nino12_oisst")
        lv = icen and icen["latest"]
        if not lv or lv.get("value") is None or not oi:
            return
        vals = {p["period"]: p["value"] for p in oi["points"]}
        y, m = int(lv["period"][:4]), int(lv["period"][5:7])
        months = [f"{(y * 12 + m - 1 + d) // 12:04d}-{(y * 12 + m - 1 + d) % 12 + 1:02d}" for d in (-1, 0, 1)]
        got = [vals.get(k) for k in months]
        if None in got:
            return
        mean = sum(got) / 3
        if round(abs(lv["value"] - mean), 6) > ICEN_OISST_TOLERANCE:
            self.log.add("warning", "igp-icen", "validate", "icen-uncorroborated",
                         f"ICEN de {lv['period']} = {lv['value']:+.2f} °C y Niño 1+2 OISST (media de {months[0]} a "
                         f"{months[2]}) = {mean:+.2f} °C: se apartan {lv['value'] - mean:+.2f} °C, más que nunca desde 1982. "
                         "Revisar ICEN.txt y sstoi.indices.")

    def _verify_bases(self) -> None:
        """Toda serie con una base fija («1991–2020») debe promediar cero en esa base (``drift.base_offsets``). Si no,
        el rótulo miente: la fuente cambió de base o el sitio la rotuló mal."""
        for key, s in self.series.items():
            m = re.fullmatch(r"(\d{4})–(\d{4})", s.get("climatology") or "")
            bad = drift.base_offsets(s["points"], (int(m[1]), int(m[2]))) if m else []
            if bad:
                worst = max(bad, key=lambda b: abs(b[1]))
                self.log.add("warning", s["source"], "validate", "base-mismatch",
                             f"{s['label']}: dice base {s['climatology']}, pero en ese periodo su media no es cero en "
                             f"{len(bad)} meses del año (mes {worst[0]}: {worst[1]:+.2f}). Revisar la base de la fuente.")

    def build_series(self) -> None:
        self._ersst_series()
        self._oisst_series()
        icen = self.data("igp-icen")
        if icen:
            self.add_series("icen", icen, label="ICEN oficial", units="degC", scope="coastal", source="igp-icen",
                            frequency="mensual", slo_days=110, climatology=MOVING_BASE, category=sig.icen_category,
                            description="Índice Costero El Niño oficial publicado por ENFEN (archivo del IGP). Media de 3 meses centrada de la anomalía de TSM Niño 1+2, según la Nota Técnica ENFEN 01-2024.")
        for sid, key, label, desc in (
            ("cpc-roni", "roni", "RONI", "Índice Oceánico Relativo de El Niño de NOAA/CPC: anomalía de Niño 3.4 menos la anomalía media tropical (20°N–20°S), reescalada. Trimestres móviles (ERSSTv6, base 1991–2020). Es el índice oficial de NOAA desde febrero de 2026."),
            ("cpc-oni", "oni", "ONI", "Índice Oceánico de El Niño tradicional de NOAA/CPC: media de 3 meses de la anomalía Niño 3.4 (ERSST, bases de 30 años actualizadas cada 5 años; desde 2011, 1996–2025)."),
        ):
            d = self.data(sid)
            if d:
                # El RONI usa una base fija 1991–2020 (CPC, página del RONI); el ONI, bases de 30 años centradas que se
                # renuevan cada 5 años: los valores de 1950 no son anomalías frente a 1991–2020.
                self.add_series(key, d, label=label, units="degC", scope="basin", source=sid, frequency="trimestral móvil",
                                slo_days=80, climatology="1991–2020" if key == "roni" else ONI_BASE,
                                period_kind="season", category=sig.oni_category,
                                description=desc)
        soi = self.data("cpc-soi")
        if soi:
            pts = soi.get("standardized") or soi.get("anomaly") or []
            self.add_series("soi", pts, label="SOI (NOAA)", units="dimensionless", scope="basin", source="cpc-soi",
                            frequency="mensual", slo_days=50, climatology="1981–2010",
                            category=lambda v: {"tone": "warm" if v <= -1 else "cool" if v >= 1 else "neutral"},
                            description="Índice de Oscilación del Sur de NOAA/CPC: diferencia estandarizada de presión Tahití − Darwin. Valores negativos sostenidos acompañan a El Niño.")
        t, dw = self.data("cpc-tahiti"), self.data("cpc-darwin")
        if t and dw:
            tp = t.get("original") or t.get("data") or next(iter(t.values()))
            dp = dw.get("original") or dw.get("data") or next(iter(dw.values()))
            troup = troup_soi(tp, dp)
            src = "cpc-tahiti"
            if troup:
                self.add_series("soi_troup", troup, label="SOI escala Troup", units="dimensionless", scope="basin", source=src,
                                frequency="mensual", slo_days=50, climatology="1951–1992",
                                category=lambda v: {"tone": "warm" if v <= -7 else "cool" if v >= 7 else "neutral"},
                                description="SOI en la escala de Troup usada por la Oficina de Meteorología de Australia (×10; umbrales ±7), calculado por el observatorio con las presiones de Tahití y Darwin de NOAA/CPC.")
        self._wind_series()

        heat = self.data("cpc-heat")
        if heat:
            for key, region, scope in (("heat_160e80w", "160°E–80°O", "basin"), ("heat_180w100w", "180°–100°O", "basin"),
                                       ("heat_130e80w", "130°E–80°O", "basin")):
                if heat.get(key):
                    self.add_series(key, heat[key], label=f"Contenido de calor 0–300 m ({region})", units="degC", scope=scope,
                                    source="cpc-heat", frequency="mensual", slo_days=50, climatology="1981–2010",
                                    history_from="1979-01", category=lambda v: {"tone": sig.anomaly_tone(v)},
                                    description=f"Anomalía de la temperatura media de los 300 m superiores del océano en el Pacífico ecuatorial ({region}, GODAS). Valores positivos indican una termoclina más profunda y calor acumulado bajo la superficie, que suele anticipar el calentamiento superficial.")

        d20 = self.data("cpc-godas-d20")
        if d20:
            for key, sid, region, scope in (
                    ("d20_coastal", "d20_nino12", "Niño 1+2 (0°–10°S, 90°–80°O)", "coastal"),
                    ("d20_global", "d20_nino34", "Niño 3.4 (5°N–5°S, 170°–120°O)", "basin"),
                    ("d20_180w100w", "d20_180w100w", "180°–100°O (5°N–5°S)", "basin")):
                if d20.get(sid):
                    self.add_series(key, d20[sid], label=f"Anomalía de D20, {region.split(' (')[0]} (GODAS)", units="m",
                                    scope=scope, source="cpc-godas-d20", frequency="mensual", slo_days=50,
                                    climatology="1991–2020", history_from="1980-01",
                                    category=lambda v: {"tone": "warm" if v >= 10 else "cool" if v <= -10 else "neutral"},
                                    description=f"Anomalía de la profundidad de la isoterma de 20 °C (D20) en {region}: promedio de área "
                                                "del D20 de cada punto de NCEP GODAS menos su media 1991–2020 del mismo mes, calculado "
                                                "por el observatorio. Positiva = termoclina más profunda (agua cálida más gruesa).")

        self._verify_bases()
        self._corroborate_icen()

    def events(self) -> list[dict]:
        s = self.series.get("icen")
        return sig.icen_events(s["points"]) if s else []

    def weekly(self) -> Optional[dict]:
        w = self.data("cpc-wksst")
        if not w:
            return None
        out = {}
        for region, pts in w.items():
            if not pts:
                continue
            last = pts[-1]
            # El color se decide aquí y no en app.js: la costa (Niño 1+2) usa el rango neutro del ENFEN y la cuenca el
            # ±0,5 de NOAA, con la misma regla que las tarjetas mensuales (``sig.coastal_tone`` / ``sig.anomaly_tone``).
            tone = sig.coastal_tone(last["anom"]) if region == "nino12" else sig.anomaly_tone(last["anom"])
            out[region] = {
                "latest": {"date": last["date"], "anom": last["anom"], "sst": last["sst"], "tone": tone,
                           "ageDays": (self.today - date.fromisoformat(last["date"])).days},
                "points": [{"date": p["date"], "value": p["anom"], "sst": p["sst"]} for p in pts if p["date"] >= "1990-01-01"],
            }
            lastage = out[region]["latest"]["ageDays"]
            if lastage > 16:
                self.log.add("warning", "cpc-wksst", "validate", "stale-weekly",
                             f"Último dato semanal {region} del {last['date']} ({lastage} días).")
        return out

    def ensodisc_basis(self, values: dict, issued: Optional[str] = None) -> Optional[str]:
        """Con qué índice coinciden los valores de Niño que cita la discusión de NOAA. Hasta 2025 eran las anomalías
        tradicionales de la última semana; desde la adopción del RONI (2026) cita las anomalías **relativas** del último
        mes (``rel_mthsst9120.txt``: en noviembre de 2026, +2,5 en Niño 3.4 frente a +3,3 tradicional). Sin este
        campo, quien compare ``valuesInText`` con las series semanales del sitio vería un desacuerdo de casi 1 °C.
        ``traditional-weekly``, ``traditional-monthly`` o ``other`` (relativa u otra base; no se publica como dato)."""
        if not values:
            return None

        def near(ref: dict) -> bool:
            common = [r for r in values if ref.get(r) is not None]
            return bool(common) and all(round(abs(values[r] - ref[r]), 6) <= 0.15 for r in common)

        # Las semanas y los meses que la discusión pudo citar: los anteriores a su fecha (sin fecha, los últimos). Sin
        # ese ancla el campo cambiaba solo a «other» dos semanas después de cada discusión, con las series nuevas.
        day = str(issued or "")[:10] or "9999-12-31"
        wk = {r: [p for p in pts if str(p.get("date") or "") <= day] for r, pts in (self.data("cpc-wksst") or {}).items()}
        if any(near({r: (pts[i] if len(pts) > -i - 1 else {}).get("anom") for r, pts in wk.items() if pts})
               for i in (-1, -2)):
            return "traditional-weekly"
        mo = {r: [p for p in pts if str(p.get("period") or "") < day[:7]]
              for r, pts in ((self.data("cpc-sstoi") or {}).get("anom") or {}).items()}
        if any(near({r: (pts[i]["value"] if len(pts) > -i - 1 else None) for r, pts in mo.items() if pts})
               for i in (-1, -2)):
            return "traditional-monthly"
        return "other"

    def official(self) -> dict:
        noaa = self.data("cpc-ensodisc")
        res: dict[str, Any] = {}
        if noaa:
            a = self.a["cpc-ensodisc"]
            stale = bool(noaa.get("next_issue") and date.fromisoformat(noaa["next_issue"]) + timedelta(days=3) < self.today)
            code = (noaa.get("codes") or ["unknown"])[0]
            level = "alert" if "advisory" in code and "final" not in code else "watch" if "watch" in code else "ok"
            res["noaa"] = {
                "institution": "NOAA / CPC", "status": noaa["status"], "statusEs": noaa_status_es(noaa["status"]),
                "codes": noaa.get("codes"), "level": level, "issued": noaa.get("issued"),
                "nextIssue": noaa.get("next_issue") or second_thursday_after(noaa.get("issued"), self.today),
                "nextIssueEstimated": not noaa.get("next_issue"),
                "synopsis": noaa.get("synopsis"), "valuesInText": noaa.get("weekly_values_in_text"),
                "valuesInTextBasis": self.ensodisc_basis(noaa.get("weekly_values_in_text") or {}, noaa.get("issued")),
                "url": SOURCE_BY_ID["cpc-ensodisc"].urls[0], "channel": a.channel, "carried": a.carried,
                "retrievedAt": a.retrieved_at, "stale": stale,
            }
            if stale:
                self.log.add("warning", "cpc-ensodisc", "validate", "official-overdue",
                             f"La próxima discusión de NOAA estaba prevista para {noaa.get('next_issue')} y no se ha capturado.")
        enfen = self.data("enfen-comunicados")
        a = self.a.get("enfen-comunicados")
        if enfen:
            latest = enfen.get("latest")
            listing = enfen.get("listing") or []
            res["enfen"] = {
                "institution": "ENFEN", "listing": listing[:6], "channel": a.channel if a else "",
                "carried": bool(a and a.carried), "retrievedAt": a.retrieved_at if a else "",
                "url": "https://enfen.imarpe.gob.pe/comunicados/",
            }
            if latest:
                level = latest.get("level", "na")
                stale = bool(latest.get("next_issue") and date.fromisoformat(latest["next_issue"]) + timedelta(days=4) < self.today)
                res["enfen"].update({
                    "status": latest["status"], "statusCode": latest["status_code"], "level": level,
                    "number": latest["id"], "issued": latest.get("issued"), "nextIssue": latest.get("next_issue"),
                    "summary": latest.get("summary"), "documentUrl": latest.get("source") or (listing[0]["url"] if listing else ""),
                    "archive": latest.get("archive"), "stale": stale, "outlook": latest.get("outlook") or [],
                    "outlookUnread": bool(latest.get("outlookUnread")),
                    **({"outlookUnreadRegions": latest["outlookUnread"]} if isinstance(latest.get("outlookUnread"), list) else {}),
                    **({"outlookReview": latest["outlookReview"]} if latest.get("outlookReview") else {}),
                })
                if latest.get("repositoryUrl"):
                    res["enfen"]["repositoryUrl"] = latest["repositoryUrl"]
                for w in latest.get("warnings") or []:
                    self.log.add("warning", "enfen-comunicados", "parse", "communique-warning", w)
                if latest.get("outlookUnread"):
                    # En cada corrida mientras siga el mismo comunicado: si no, el issue se cerraría solo.
                    regions = latest["outlookUnread"] if isinstance(latest["outlookUnread"], list) else []
                    names = {"nino12": "Niño 1+2", "nino34": "Niño 3.4", "general": "sin región"}
                    review = latest.get("outlookReview") or {}
                    self.log.add("warning", "enfen-comunicados", "parse", "outlook-unread",
                                 f"El comunicado {latest['id']} trae una perspectiva con magnitudes que no se pudo leer"
                                 + (f" ({', '.join(names.get(r, r) for r in regions)})" if regions else "")
                                 + "; la vista El Niño costero no la muestra."
                                 + (" La lectura del modelo de lenguaje queda para revisión." if review.get("ok") else ""))
                if (listing and listing[0].get("kind", "oficial") == "oficial"
                        and (listing[0]["year"], listing[0]["number"]) > (latest["year"], latest["number"])):
                    # Un comunicado más reciente existe pero no se pudo leer: el estado
                    # anterior ya no es vigente y no debe mostrarse como actual.
                    res["enfen"]["newerListed"] = listing[0]["id"]
                    res["enfen"]["stale"] = stale = True
                    self.log.add("warning", "enfen-comunicados", "parse", "newer-communique-unparsed",
                                 f"El listado muestra el comunicado {listing[0]['id']} pero solo se pudo leer el {latest['id']}.")
                if stale:
                    self.log.add("warning", "enfen-comunicados", "validate", "official-overdue",
                                 f"El siguiente comunicado ENFEN estaba previsto para {latest.get('next_issue')} y no se ha capturado.")
        if enfen and enfen.get("informe"):
            res["enfen"]["informe"] = self.informe(enfen["informe"])
        if "enfen" not in res or "status" not in res.get("enfen", {}):
            self.log.add("error", "enfen-comunicados", "derive", "status-unknown",
                         "No se pudo determinar el estado del sistema de alerta de ENFEN en esta corrida.")
        return res

    def informe(self, inf: dict) -> dict:
        """Contrasta el informe técnico con el ICEN oficial del IGP y suma el ICEN temporal a la serie ICEN."""
        inf = dict(inf)
        if any(i.get("code") == "informe-provisional-superseded" for i in inf.get("issues") or []):
            inf["icenSuperseded"] = True
        icen = self.series.get("icen")
        tmp, last = inf.get("icenProvisional"), inf.get("lastOfficial")
        if icen:
            igp = {p["period"]: p["value"] for p in icen["points"] if p["value"] is not None}
            if last and last["period"] in igp and round(abs(last["icen"] - igp[last["period"]]), 6) > 0.05:
                msg = (f"El ICEN de {last['period']} del informe técnico ({last['icen']:+.2f}) difiere del archivo "
                       f"del IGP ({igp[last['period']]:+.2f}).")
                if tmp:
                    # ¿Cuál de los dos no cuadra? El ICEN es una media móvil de 3 meses: el temporal del mes siguiente
                    # queda cerca del oficial correcto. Informe N° 20 de 2026: Set-26 +4,98 en la tabla, +4,50 en el
                    # IGP y temporal de Oct-26 +4,69 (la serie de Niño 1+2 subía): la tabla del informe es la que falla.
                    d_igp, d_inf = abs(tmp["icen"] - igp[last["period"]]), abs(tmp["icen"] - last["icen"])
                    # Con distancias casi iguales el temporal no decide (el ICEN se mueve 0,4–0,7 por mes en 2026).
                    near = ("undetermined" if round(abs(d_igp - d_inf), 6) < 0.05 else "IGP" if d_igp < d_inf else "informe")
                    inf["icenMismatch"] = {"period": last["period"], "informe": last["icen"], "igp": igp[last["period"]],
                                           "provisional": tmp["icen"], "consistentWith": near}
                    msg += (f" El temporal de {tmp['period']} del mismo informe ({tmp['icen']:+.2f}) "
                            + ("está más cerca del IGP: probable errata en la tabla del informe; el sitio publica el "
                               "valor del IGP." if near == "IGP" else
                               "queda a la misma distancia de los dos: no permite decidir cuál falla; el sitio publica "
                               "el valor del IGP." if near == "undetermined" else
                               "está más cerca del informe: el archivo del IGP podría estar atrasado o revisado; el "
                               "sitio publica el valor del IGP hasta que se aclare."))
                self.log.add("warning", "enfen-informe", "validate", "informe-icen-mismatch", msg)
        for key, field_ in (("oni", "oni"), ("roni", "roni")):
            # El informe técnico copia el ONI y el RONI de NOAA en su tabla de índices: si no coinciden, el lector
            # tomó otra columna o la tabla cambió de forma (las columnas ICEN, RONI y ONI tienen rangos parecidos).
            ser = self.series.get(key)
            if not (ser and last and isinstance(last.get(field_), (int, float))):
                continue
            noaa = {p["period"]: p["value"] for p in ser["points"] if p["value"] is not None}
            if last["period"] in noaa and round(abs(last[field_] - noaa[last["period"]]), 6) > 0.1:
                self.log.add("warning", "enfen-informe", "validate", f"informe-{key}-mismatch",
                             f"El {key.upper()} de {last['period']} del informe técnico ({last[field_]:+.2f}) difiere del "
                             f"de NOAA/CPC hoy ({noaa[last['period']]:+.2f}): NOAA revisó el valor después del informe o el lector "
                             "tomó otra columna; revisar la tabla de índices.")
        if icen:
            self._icen_from_informe(icen, inf, last)
            if tmp and icen["latest"]["period"] and tmp["period"] <= icen["latest"]["period"]:
                inf["icenSuperseded"] = tmp["period"]
                tmp = inf["icenProvisional"] = None  # el IGP ya publicó el oficial de ese mes
            if tmp:
                icen["latest"]["provisional"] = {
                    "period": tmp["period"], "value": tmp["icen"], "category": sig.icen_category(tmp["icen"]),
                    "source": "enfen-informe", "url": inf.get("url"), "page": (tmp.get("evidence") or {}).get("page"),
                    "quote": (tmp.get("evidence") or {}).get("quote"), "dataTo": inf.get("dataTo"),
                    "informe": inf.get("number")}
        return inf

    def _icen_from_informe(self, icen: dict, inf: dict, last: Optional[dict]) -> None:
        """El ICEN oficial de un mes que el informe técnico ya trae y el archivo del IGP todavía no.

        El 22-12-2026 el informe N° 22 daba el oficial de octubre (+5,08) y el archivo del IGP seguía en setiembre: el
        sitio mostraba setiembre como «último oficial». Se publica aparte (``latest.informeOfficial``), con su cita, y
        no entra a la serie: el informe trajo erratas en su tabla (+4,98 por +4,50 en el N° 20), así que solo se usa si
        es plausible frente al último del IGP y a Niño 1+2 OISST (``_informe_icen_doubt``)."""
        lv = icen["latest"]
        if not (last and isinstance(last.get("icen"), (int, float)) and lv.get("period")
                and last["period"] > lv["period"]):
            return
        if _index_table_rejected(inf):  # el error ya está en la corrida: no se publica de esa tabla
            return
        doubt = self._informe_icen_doubt(lv, last)
        if doubt:
            self.log.add("warning", "enfen-informe", "validate", "informe-icen-implausible",
                         f"El informe técnico N° {inf.get('number')} da el ICEN oficial de {last['period']} = "
                         f"{last['icen']:+.2f} °C, que el archivo del IGP aún no trae, pero {doubt}: no se publica.")
            return
        ev = last.get("evidence") or {}
        lv["informeOfficial"] = {"period": last["period"], "value": last["icen"],
                                 "category": sig.icen_category(last["icen"]), "source": "enfen-informe",
                                 "url": inf.get("url"), "page": ev.get("page"), "quote": ev.get("quote"),
                                 "informe": inf.get("number")}
        self.log.add("info", "igp-icen", "validate", "icen-from-informe",
                     f"El archivo del IGP llega hasta {lv['period']}; el ICEN oficial de {last['period']} "
                     f"({last['icen']:+.2f} °C) se toma del informe técnico N° {inf.get('number')} "
                     f"(p. {ev.get('page')}) hasta que el IGP lo publique.")

    def _informe_icen_doubt(self, lv: dict, last: dict) -> str:
        """Por qué el ICEN del informe no es creíble, o ``""``: un salto mayor que ``ICEN_MONTHLY_STEP`` por mes desde el
        último del IGP, o más que la tolerancia de ``_corroborate_icen`` frente a Niño 1+2 OISST. No atrapa una errata
        chica (la del N° 20 era de 0,48 °C): por eso el valor va aparte, con su cita, y el del IGP lo reemplaza."""
        months = _months_between(lv["period"], last["period"])
        if lv.get("value") is not None and round(abs(last["icen"] - lv["value"]), 6) > ICEN_MONTHLY_STEP * months:
            return (f"se aparta {last['icen'] - lv['value']:+.2f} °C del último del IGP ({lv['period']}: "
                    f"{lv['value']:+.2f}) en {months} mes(es)")
        oi = self.series.get("nino12_oisst")
        vals = {p["period"]: p["value"] for p in (oi or {}).get("points", [])}
        around = [vals.get(_shift_month(last["period"], d)) for d in (-1, 0, 1)]
        if None not in around and round(abs(last["icen"] - sum(around) / 3), 6) > ICEN_OISST_TOLERANCE:
            return f"se aparta {last['icen'] - sum(around) / 3:+.2f} °C de Niño 1+2 OISST (media de 3 meses)"
        return ""

    def grd(self) -> dict:
        def pick(key, stale_days=None):
            s = self.series.get(key)
            if not s or s["latest"]["value"] is None:
                return {}
            return {"value": s["latest"]["value"], "period": s["latest"]["period"], "source": s["source"],
                    "stale": s["latest"]["stale"]}
        coastal = pick("nino12_oisst") or pick("nino12")
        basin = pick("nino34_oisst") or pick("nino34")
        inputs = {
            "coastal_sst": coastal, "basin_sst": basin,
            "wind_coastal": pick("epac850"), "wind_global": pick("cpac850"),
            "d20_coastal": pick("d20_coastal"), "d20_global": pick("d20_global"),
            "soi_troup": pick("soi_troup"),
        }
        return sig.grd_signals(inputs)


NOAA_ES = {
    "El Niño Advisory": "Advertencia de El Niño",
    "La Niña Advisory": "Advertencia de La Niña",
    "El Niño Watch": "Vigilancia de El Niño",
    "La Niña Watch": "Vigilancia de La Niña",
    "Final El Niño Advisory": "Advertencia final de El Niño",
    "Final La Niña Advisory": "Advertencia final de La Niña",
    "Not Active": "No activo",
}


def noaa_status_es(status: str) -> str:
    return " / ".join(NOAA_ES.get(s.strip(), s.strip()) for s in status.split("/"))


def second_thursday_after(issued: Optional[str], today: date) -> Optional[str]:
    """Estimación de respaldo: NOAA publica el segundo jueves de cada mes."""
    ref = date.fromisoformat(issued) if issued else today
    y, m = ref.year, ref.month
    for _ in range(3):
        first = date(y, m, 1)
        thursday = first + timedelta(days=(3 - first.weekday()) % 7 + 7)
        if thursday > ref:
            return thursday.isoformat()
        y, m = (y + 1, 1) if m == 12 else (y, m + 1)
    return None


# ---------------------------------------------------------------------------
# Escritura
# ---------------------------------------------------------------------------
def csv_safe(v: Any) -> str:
    s = "" if v is None else str(v)
    return "'" + s if s[:1] in ("=", "+", "-", "@") and not _is_number(s) else s


def _is_number(s: str) -> bool:
    try:
        float(s)
        return True
    except ValueError:
        return False


def _team_news_csv(items: list, icen: Optional["Acquired"], log: EventLog) -> str:
    """``news/eventos-noticias.csv``: las notas en el esquema del equipo de prevención (ver ``news_equipo``). Si falla,
    la publicación sigue sin ese archivo: es un derivado del histórico, no un dato propio."""
    try:
        from . import news_equipo
        from .historico.enso import EnsoCalendar
        from .historico.territorio import territory
        text = icen.raw.decode("utf-8", errors="replace") if icen is not None and icen.raw else ""
        return news_equipo.to_csv(items, territory(), EnsoCalendar(text))
    except Exception as exc:  # noqa: BLE001
        log.add("warning", "news", "export", "team-csv-failed", f"No se pudo armar eventos-noticias.csv: {type(exc).__name__}: {exc}"[:300])
        return ""


def write_publication(out: Path, acquired: dict[str, Acquired], b: Builder, official: dict, weekly, grd: dict,
                      log: EventLog, started: datetime, news: Optional[dict] = None,
                      feed: Optional[dict] = None, previous: Optional["PreviousPublication"] = None,
                      freshness: Optional[dict] = None, manual_needed: Optional[dict] = None,
                      imarpe_bsobp: Optional[dict] = None, levels=None, escenario: Optional[dict] = None,
                      degraded: Optional[dict] = None, *, news_day: date) -> dict:
    """``news_day``: el día desde el que se cuentan los días del archivo de noticias, el mismo reloj del mapa de
    alertas (``feed_now``): con fixtures es el día de las fixtures, no el de hoy, así los avisos del mapa y sus páginas
    del archivo salen de la misma ventana (si no, a los 60 días de capturadas las fixtures las copias quedaban rotas).
    ``degraded``: la cuenta de degradación persistente (``track_degradation``), base de la corrida siguiente.
    ``levels``: la tabla de avisos del SENAMHI con que se dio nivel a los avisos (``sourcefeed.levels_table``).
    ``escenario``: el escenario de riesgo por distrito del CENEPRED (``cenepred_escenario.acquire``)."""
    now = datetime.now(timezone.utc)
    content_hash = hashlib.sha256(json.dumps(
        {k: v["points"][-24:] for k, v in sorted(b.series.items())} | {"official": official}, sort_keys=True, default=str
    ).encode()).hexdigest()
    pub_id = f"{now:%Y%m%dT%H%MZ}-{content_hash[:8]}"
    git_sha = os.environ.get("GITHUB_SHA") or _git_sha()
    common = {"schema": SCHEMA, "publicationId": pub_id, "generatedAt": now.isoformat(timespec="seconds")}

    tmp = Path(tempfile.mkdtemp(prefix="enso-pub-", dir=out.parent if out.parent.exists() else None))
    (tmp / "sources").mkdir()
    (tmp / "csv").mkdir()

    def dump(name: str, obj: dict) -> None:
        (tmp / name).write_text(json.dumps(common | obj, ensure_ascii=False, separators=(",", ":"), default=str), encoding="utf-8")

    # Copias archivadas servidas por el propio sitio (enlace «copia archivada»)
    aw = archive.Writer(tmp)
    prev_bytes = previous.get_bytes if previous is not None and previous.base else None
    arch = archive.write_sources(aw, acquired, prev_bytes,
                                 (lambda sid: previous.get(f"sources/{sid}.json")) if previous is not None else None,
                                 log=log)
    # Lo que se guarda en sources/enfen-comunicados.json (la próxima corrida lo lee de ahí): una copia que no se
    # pudo arrastrar no está en esta publicación, así que tampoco su ruta; si no, la corrida siguiente la buscaría
    # en un sitio que ya no la tiene y repetiría «archive-carry-failed» hasta el próximo comunicado.
    saved = (acquired.get("enfen-comunicados").data if acquired.get("enfen-comunicados") is not None else None) or {}
    if official.get("enfen", {}).get("archive"):
        official["enfen"]["archive"] = archive.carry(aw, official["enfen"]["archive"], prev_bytes,
                                                     source="enfen-comunicados", document=True)
        if official["enfen"]["archive"] is None and isinstance(saved.get("latest"), dict):
            saved["latest"]["archive"] = None
    inf = (official.get("enfen") or {}).get("informe") or {}
    if inf.get("archive"):
        # El PDF del informe se publica la vez que se lee; después se arrastra la copia anterior.
        inf["archive"] = archive.carry(aw, inf["archive"], prev_bytes, source="enfen-comunicados", document=True)
        if inf["archive"] is None and isinstance(saved.get("informe"), dict):
            saved["informe"]["archive"] = None
    for sid, rel in aw.missed:
        # Sin el archivo no hay enlace que publicar, pero no se pierde en silencio.
        log.add("warning", sid, "publish", "archive-carry-failed",
                f"La publicación anterior tenía la copia archivada {rel}, pero no se pudo leer (el sitio falló, no "
                "respondió o ya no la tiene): esta publicación sale sin ese enlace «copia archivada».")
    if official.get("noaa") is not None:
        official["noaa"]["archive"] = (arch.get("cpc-ensodisc") or {}).get("file")
    if feed is not None:
        for g in feed.get("groups", []):
            for it in g["items"]:
                if g["id"] == "alertas":
                    continue  # ya enlazan a la página del archivo de noticias
                it["archive"] = (official.get("enfen", {}).get("archive") if it.get("id") == "enfen"
                                 else (arch.get(it.get("source") or "") or {}).get("file"))
        archive_levels(aw, feed, levels)

    # Por fuente (base para el arrastre en la siguiente corrida)
    health = []
    for sid, a in acquired.items():
        s = a.source
        dump(f"sources/{sid}.json", {
            "id": sid, "ok": a.ok, "carried": a.carried, "channel": a.channel, "url": a.url,
            "retrievedAt": a.retrieved_at, "archivedAt": a.archived_at, "sha256": a.sha256,
            "fingerprint": a.fingerprint, "fingerprintUrl": a.url or a.previous_url,
            "archive": arch.get(sid), "data": a.data, **_relay_fields(a),
        })
        health.append({
            "id": sid, "institution": s.institution, "product": s.product, "layer": s.layer,
            "url": s.urls[0], "docs": s.docs or s.urls[0], "cadenceDays": s.cadence_days, "sloDays": s.slo_days,
            "status": "ok" if a.ok and not a.channel.startswith("archive") else "archive" if a.ok else "carried" if a.carried else "failed",
            "channel": a.channel, "retrievedAt": a.retrieved_at, "archivedAt": a.archived_at,
            "fingerprint": a.fingerprint, "formatDrift": a.format_drift,
            **_relay_fields(a),
            "error": a.error, "warnings": a.warnings[:5], "attempts": a.attempts[-12:],
            "archive": (arch.get(sid) or {}).get("file"), "archiveRetrievedAt": (arch.get(sid) or {}).get("retrievedAt"),
        })

    series_light = {k: {kk: vv for kk, vv in v.items() if kk != "points"} for k, v in b.series.items()}
    spark = {k: [[p["period"], p["value"]] for p in v["points"][-36:]] for k, v in b.series.items()}
    weekly_light = None
    if weekly:
        weekly_light = {r: {"latest": w["latest"], "recent": [[p["date"], p["value"]] for p in w["points"][-26:]]}
                        for r, w in weekly.items()}
    ok = sum(1 for h in health if h["status"] == "ok")
    events = [e.as_dict() for e in log.events]
    dashboard = {
        "official": official, "events": b.events(), "series": series_light, "spark": spark, "weekly": weekly_light, "grd": grd,
        "sources": {h["id"]: {"institution": h["institution"], "product": h["product"], "live": h["docs"],
                              "archive": h["archive"], "retrievedAt": h["archiveRetrievedAt"]} for h in health},
        "health": {"sourcesOk": ok, "sourcesTotal": len(health),
                   "degraded": [h["id"] for h in health if h["status"] != "ok"], "worst": log.worst()},
        "pipeline": {"version": PIPELINE_VERSION, "gitSha": git_sha, "startedAt": started.isoformat(timespec="seconds")},
    }
    if freshness is not None:
        dashboard["freshness"] = freshness
    if news is not None:
        from .news import FEED_BY_ID
        snapshots = archive.write_feeds(aw, news.get("raw") or {}, FEED_BY_ID, now.isoformat(timespec="seconds"))
        archive.write_news_days(aw, news.get("items") or [], FEED_BY_ID, snapshots, set(news.get("live") or {}),
                                news_day)
        for c in news["clusters"]["clusters"]:
            for link in c["links"]:
                fid = (news.get("live") or {}).get(link.get("id"))
                if fid in snapshots:
                    link["snapshot"] = snapshots[fid]
        for g in (feed or {}).get("groups", []):
            for it in g["items"] if g["id"] == "alertas" else []:
                fid = (news.get("live") or {}).get(it["id"].removeprefix("alert-"))
                if fid in snapshots:
                    it["snapshot"] = snapshots[fid]  # la respuesta de la fuente tal como se bajó hoy
    if feed is not None:
        dump("feed.json", feed)
    news_dash = None
    if news is not None:
        (tmp / "news").mkdir()
        dump("news/feeds.json", news["feeds"])
        dump("news/clusters.json", news["clusters"])
        if news.get("documents") is not None:
            dump("news/documentos.json", news["documents"])
        if news.get("geo"):
            (tmp / "geo").mkdir(exist_ok=True)
            for name, val in news["geo"].items():
                dump(f"geo/{name}.json", val)
        team_csv = _team_news_csv(news.get("items") or [], acquired.get("igp-icen"), log)
        grown = {"news/items.jsonl": news["jsonl"], "news/items.csv": news["csv"]}
        if team_csv:
            grown["news/eventos-noticias.csv"] = team_csv
        dump(partes.INDEX, partes.write(tmp, grown))
        news_dash = (news["feeds"], news["clusters"])
    elif previous is not None:
        # Corrida sin noticias (su lectura falló, o --offline/--only): se sirven las de la publicación
        # anterior, para que la siguiente encuentre el histórico (y las correcciones de lugar de la consola,
        # geo/overrides.json, que se usan si la consola no responde) y no los dé por perdidos.
        carried: dict[str, dict] = {}
        grown = _carry_grown(previous, aw, news_day)
        if grown:
            (tmp / "news").mkdir(exist_ok=True)
            dump(partes.INDEX, partes.write(tmp, grown))
        for name in ("news/feeds.json", "news/clusters.json", "news/documentos.json",
                     "geo/items.json", "geo/official.json", "geo/overrides.json", "geo/quality.json",
                     "geo/ubigeo.json"):
            body = previous.get_bytes(name)
            if not body:
                continue
            if name.endswith(".json"):
                try:
                    obj = json.loads(body)
                except ValueError:
                    continue
                if not isinstance(obj, dict):
                    continue
                carried[name] = obj = previous.gone.carried(name, {k: v for k, v in obj.items() if k not in common})
                if name == "news/feeds.json":
                    # Dice de cuándo son los estados y que esta corrida no agregó notas.
                    obj["carriedFrom"] = obj.get("carriedFrom") or json.loads(body).get("generatedAt")
                    if isinstance(obj.get("history"), dict):
                        obj["history"] = {**obj["history"], "added": 0}
                if name == "news/clusters.json":
                    for c in obj.get("clusters") or []:
                        for link in c.get("links") or []:
                            link.pop("snapshot", None)  # la respuesta cruda de ese día no se vuelve a servir
            (tmp / name).parent.mkdir(exist_ok=True)
            if name in carried:
                dump(name, carried[name])  # con el publicationId de esta publicación
            else:
                (tmp / name).write_bytes(body)
        if "news/feeds.json" in carried and "news/clusters.json" in carried:
            news_dash = (carried["news/feeds.json"], carried["news/clusters.json"])
    if news_dash is not None:
        nf, nc = news_dash
        dashboard["news"] = {"clusters": len(nc.get("clusters") or []), "items": (nf.get("history") or {}).get("items"),
                             "feedsActive": sum(1 for f in nf.get("feeds") or [] if f.get("active")),
                             "feedsTotal": len(nf.get("feeds") or [])}
    dump("dashboard.json", dashboard)
    if escenario:
        escenario = archive_escenario(aw, escenario, prev_bytes)
    (tmp / archive.ROOT).mkdir(exist_ok=True)
    dump(f"{archive.ROOT}/index.json", aw.index(now.isoformat(timespec="seconds")))
    dump("series.json", {"series": b.series})
    if weekly:
        dump("weekly.json", {"source": "cpc-wksst", "regions": weekly})
    dump("sources.json", {"sources": health})
    if degraded is not None:
        dump("degraded.json", degraded)  # la corrida siguiente sigue la cuenta desde aquí (enso.persistent)
    # Documentos que hay que bajar a mano (consola de documentos): siempre, vacío si no falta nada.
    dump("manual-needed.json", manual_needed or {"version": 1, "pending": [], "used": []})
    if imarpe_bsobp:
        # Boletín semanal del IMARPE: anomalía subsuperficial frente a Paita y Chicama, con su cita.
        # Lo conservado de la publicación anterior trae su propio publicationId: vale el de esta publicación.
        dump("imarpe-bsobp.json", {k: v for k, v in imarpe_bsobp.items() if k not in common})
    if escenario:
        # Escenario de riesgo por lluvias del CENEPRED por distrito («Mi zona»); sin él, el sitio usa su copia.
        dump("escenario-distritos.json", {k: v for k, v in escenario.items() if k not in common})
        from .cenepred_escenario import csv_text

        (tmp / "csv" / "escenario-distritos.csv").write_text(csv_text(escenario), encoding="utf-8")
    # Boletín de eventos de El Niño (pestaña «Boletín» y correo de n8n): el mismo registro para los dos. Con el
    # boletín anterior se decide si hay edición nueva y qué cambió. Nunca detiene la publicación.
    try:
        from . import boletin as BOL

        prev_bol = previous.get("boletin.json", carry=True) if previous is not None else None
        if prev_bol is None and previous is not None and previous.state.get("boletin.json") == "unreachable":
            # No se sabe qué edición iba: la numeración vuelve a 1 con la fecha de hoy, y n8n la reconoce como una
            # serie nueva por esa fecha (n8n/lib/boletin.js) en vez de darla por ya enviada.
            log.add("warning", "boletin", "build", "boletin-sin-anterior",
                    "No se pudo leer el boletín publicado: la numeración de ediciones vuelve a empezar.")
        bol_site = os.environ.get("SITE_URL") or BOL.SITE
        bol = BOL.build(feed, official, escenario, now, prev_bol, freshness, site=bol_site, corrections=bulletin_corrections(log))
        warn_held_corrections(log, bol)
        warn_undated_reports(log, bol)
        dump("boletin.json", bol)
        (tmp / "boletin-correo.html").write_text(bol["email"]["html"], encoding="utf-8")
        (tmp / "boletin.xml").write_text(BOL.atom_feed(bol, bol_site), encoding="utf-8")
        # La imagen para compartir y su página con Open Graph (vista previa en WhatsApp, Slack, Teams, Telegram).
        from . import boletin_img as BIMG
        (tmp / "boletin.png").write_bytes(BIMG.share_png(bol))
        (tmp / "boletin-compartir.html").write_text(BIMG.share_page(bol, bol_site), encoding="utf-8")
        (tmp / "csv" / "boletin-departamentos.csv").write_text(BOL.csv_segments(bol), encoding="utf-8")
        (tmp / "csv" / "boletin-avisos.csv").write_text(BOL.csv_events(bol), encoding="utf-8")
        if bol["edition"] != int((prev_bol or {}).get("edition") or 0):
            log.add("info", "boletin", "build", "boletin-edicion",
                    f"Boletín N° {bol['edition']}: {len(bol['changes'])} cambios"
                    f"{' (aviso inmediato)' if bol['alert'] else ''}.")
    except Exception as exc:  # noqa: BLE001
        log.add("error", "boletin", "build", "boletin-exception", f"{type(exc).__name__}: {exc}"[:300])
    # Todas las fuentes del sitio, con el estado que midió esta corrida (pestaña «Metodología»).
    catalogo.publish(tmp, dump, log, health, news_dash, official, imarpe_bsobp, escenario)
    size_events(tmp, log)
    events = [e.as_dict() for e in log.events]  # con lo que registró el boletín
    dump("run-report.json", {"events": events, "worst": log.worst(),
                             "counts": {s: sum(1 for e in events if e["severity"] == s) for s in ("info", "warning", "error", "critical")}})
    dump("health.json", {"pipelineStatus": "degraded" if log.worst() in ("error", "critical") else "ok",
                         "sourcesOk": ok, "sourcesTotal": len(health), "lastSuccessfulRun": now.isoformat(timespec="seconds"),
                         "sources": [{k: h[k] for k in ("id", "status", "retrievedAt", "channel")} for h in health]})

    # CSV por serie y combinado
    for k, v in b.series.items():
        buf = io.StringIO()
        w = csv.writer(buf, lineterminator="\n")
        w.writerow(["periodo", "valor", "unidad", "serie", "fuente", "publicacion"])
        for p in v["points"]:
            w.writerow([p["period"], csv_safe(p["value"]), v["units"], k, v["source"], pub_id])
        (tmp / "csv" / f"{k}.csv").write_text(buf.getvalue(), encoding="utf-8")
    if weekly:
        buf = io.StringIO()
        w = csv.writer(buf, lineterminator="\n")
        regions = list(weekly)
        w.writerow(["semana_centrada"] + [f"{r}_anom" for r in regions] + [f"{r}_tsm" for r in regions])
        dates = sorted({p["date"] for r in regions for p in weekly[r]["points"]})
        idx = {r: {p["date"]: p for p in weekly[r]["points"]} for r in regions}
        for d in dates:
            w.writerow([d] + [idx[r].get(d, {}).get("value", "") for r in regions] + [idx[r].get(d, {}).get("sst", "") for r in regions])
        (tmp / "csv" / "semanal-regiones-nino.csv").write_text(buf.getvalue(), encoding="utf-8")
    periods = sorted({p["period"] for v in b.series.values() for p in v["points"] if v["periodKind"] != "date"})
    idx = {k: {p["period"]: p["value"] for p in v["points"]} for k, v in b.series.items()}
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\n")
    keys = sorted(b.series)
    w.writerow(["periodo"] + keys)
    for per in periods:
        w.writerow([per] + [csv_safe(idx[k].get(per)) for k in keys])
    (tmp / "csv" / "todas-las-series.csv").write_text(buf.getvalue(), encoding="utf-8")

    # Las copias archivadas se listan en archive/index.json, no en el manifiesto.
    files = sorted(str(p.relative_to(tmp)) for p in tmp.rglob("*")
                   if p.is_file() and not _third_party(p.relative_to(tmp)))
    dump("manifest.json", {"pipelineVersion": PIPELINE_VERSION, "gitSha": git_sha, "files": files + ["manifest.json"],
                           "series": sorted(b.series), "contentHash": content_hash})
    validate_publication(tmp, pub_id)

    # Reemplazo atómico del directorio publicado
    out.parent.mkdir(parents=True, exist_ok=True)
    old = out.with_name(out.name + ".old")
    if old.exists():
        shutil.rmtree(old)
    if out.exists():
        out.rename(old)
    tmp.rename(out)
    if old.exists():
        shutil.rmtree(old)
    return {"publicationId": pub_id, "files": len(files) + 1}


def _third_party(rel: Path) -> bool:
    """Copias de terceros dentro de ``archive/`` (todo salvo su índice)."""
    return rel.parts[0] == archive.ROOT and rel.as_posix() != f"{archive.ROOT}/index.json"


def _carry_grown(previous: "PreviousPublication", aw, news_day: date) -> dict[str, str]:
    """Los archivos en partes de la publicación anterior (``partes.SEGMENTED``), reunidos para volver a partirlos
    con esta publicación. Uno que no se pueda reunir entero no se publica: mejor que falte (la corrida siguiente lo
    rehace desde data-archive, ``news-history-missing``) que publicar un histórico más corto."""
    out = {}
    for name in partes.SEGMENTED:
        text = previous.get_text(name, tries=previous.TRIES)
        if text:
            out[name] = text
    if "news/items.jsonl" in out:
        # Las páginas de cada día del archivo de noticias, a las que enlazan los grupos.
        from .news import FEED_BY_ID, read_jsonl
        archive.write_news_days(aw, read_jsonl(out["news/items.jsonl"]), FEED_BY_ID, {}, set(), news_day)
    return out


def size_events(d: Path, log: EventLog) -> None:
    """Un archivo publicado de ``partes.WARN`` o más avisa; de ``partes.LIMIT`` o más, Cloudflare Pages no lo sirve
    y el despliegue entero fallaría (``validate_publication`` lo detiene antes, con este mensaje)."""
    for rel, size in partes.oversized(d):
        over = size >= partes.LIMIT
        log.add("error" if over else "warning", "site", "publish", "site-file-too-large" if over else "site-file-large",
                f"{rel} pesa {size / 2**20:.1f} MiB; Cloudflare Pages no sirve archivos de más de "
                f"{partes.LIMIT // 2**20} MiB y un archivo así hace fallar el despliegue entero. Qué hacer: "
                + ("bajar partes.BUDGET" if rel.startswith("news/partes/") else
                   "publicarlo en partes (enso/partes.py, SEGMENTED)")
                + "; ver docs/operaciones.md.")


def _check_sizes(d: Path) -> None:
    too_big = partes.oversized(d, partes.LIMIT)
    if too_big:
        raise RuntimeError("archivos de más de 25 MiB, que Cloudflare Pages no sirve: "
                           + ", ".join(f"{r} ({s / 2**20:.1f} MiB)" for r, s in too_big))


def validate_publication(d: Path, pub_id: str) -> None:
    """Coherencia: todos los JSON comparten publicationId; series sin duplicados; ningún archivo de más de lo que
    Cloudflare Pages sirve (el despliegue fallaría entero y el sitio quedaría con la publicación anterior)."""
    _check_sizes(d)
    for p in d.rglob("*.json"):
        if p.name == "manifest.json" or _third_party(p.relative_to(d)):
            continue
        obj = json.loads(p.read_text(encoding="utf-8"))
        if obj.get("publicationId") != pub_id:
            raise RuntimeError(f"publicationId incoherente en {p.name}")
    series = json.loads((d / "series.json").read_text(encoding="utf-8"))["series"]
    for k, s in series.items():
        per = [p["period"] for p in s["points"]]
        if len(per) != len(set(per)) or per != sorted(per):
            raise RuntimeError(f"serie {k}: periodos duplicados o desordenados")
    dash = json.loads((d / "dashboard.json").read_text(encoding="utf-8"))
    for k in ("official", "series", "grd"):
        if k not in dash:
            raise RuntimeError(f"dashboard.json sin «{k}»")


def _git_sha() -> str:
    try:
        return subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=REPO, text=True, stderr=subprocess.DEVNULL).strip()
    except Exception:
        return ""


def archive_raw(raw_dir: Path, acquired: dict[str, "Acquired"], today: date) -> int:
    """Guarda cada respuesta original nueva (por sha256) para backtesting futuro."""
    n = 0
    for sid, a in acquired.items():
        if a.channel in ("fixture", "previous-publication"):
            continue
        d = raw_dir / sid
        for body in ([a.raw] if a.raw else []) + list(a.documents):
            sha = hashlib.sha256(body).hexdigest()[:12]
            d.mkdir(parents=True, exist_ok=True)
            if any(p.stem.endswith(f"-{sha}") for p in d.iterdir()):
                continue
            ext = ".pdf" if body[:5] == b"%PDF-" else ".html" if b"<html" in body[:2000].lower() else ".txt"
            (d / f"{today.isoformat()}-{sha}{ext}").write_bytes(body)
            n += 1
    return n


def _enfen_extras(a: "Acquired", fetcher, fixtures: Optional[Path], prev: "PreviousPublication", log: EventLog,
                  today: date, needs: "manual.ManualNeeds") -> None:
    """Último comunicado del ENFEN y su informe técnico, sin que un error detenga la publicación."""
    try:
        enfen_latest(a, fetcher, fixtures, prev, log, today, needs)
    except Exception as exc:  # noqa: BLE001 — el último comunicado no debe detener la publicación
        log.add("error", "enfen-comunicados", "parse", "latest-exception",
                f"No se pudo buscar el último comunicado: {type(exc).__name__}: {exc}"[:300])
    if fixtures is None and isinstance(a.data, dict):
        # Informe técnico del comunicado vigente: ICEN temporal y probabilidades del ENFEN.
        prev_inf = ((prev.get("sources/enfen-comunicados.json") or {}).get("data") or {}).get("informe")
        try:
            a.data["informe"] = reports.acquire_informe(a.data.get("latest"), fetcher, prev_inf, log, today,
                                                        documents=a.documents, needs=needs,
                                                        prev_bytes=prev.get_bytes if prev.base else None)
        except Exception as exc:  # noqa: BLE001 — el informe nunca detiene la publicación
            a.data["informe"] = prev_inf
            log.add("error", "enfen-informe", "parse", "informe-exception",
                    f"{type(exc).__name__}: {exc}"[:300])


def _acquire_bsobp(fetcher, fixtures: Optional[Path], offline: bool, only, prev: "PreviousPublication", log: EventLog,
                   today: date, needs: "manual.ManualNeeds"):
    """Historial de boletines del IMARPE (BSOBP): semilla en pruebas, lectura en la corrida real o lo publicado."""
    if fixtures is not None and not only:
        from .feeds import imarpe_bsobp

        return imarpe_bsobp.from_seed(today)  # pruebas: los boletines ya leídos que trae el repositorio
    if not offline and not only:
        from .feeds import imarpe_bsobp

        # El historial de boletines (un año) es dato arrastrado: se lee con los reintentos de las fuentes. Si aun así
        # no llega, se reconstruye desde la semilla del repositorio y lo nuevo del listado.
        prev_bs = prev.get("imarpe-bsobp.json", carry=True)
        try:
            return imarpe_bsobp.acquire(fetcher, prev_bs, log, today, needs)
        except Exception as exc:  # noqa: BLE001 — el boletín nunca detiene la publicación
            log.add("error", imarpe_bsobp.SOURCE, "parse", "bsobp-exception", f"{type(exc).__name__}: {exc}"[:300])
            return prev_bs
    if fixtures is None:
        return prev.get("imarpe-bsobp.json", carry=True)  # corrida parcial o sin red: se conserva lo publicado
    return None


def _previous_alerts(fetcher, fixtures: Optional[Path], offline: bool, prev: "PreviousPublication", log: EventLog):
    """Sin noticias en esta corrida: las alertas del histórico anterior y cada fuente de alertas como no leída."""
    # Las alertas son las últimas conocidas (del histórico anterior) y cada fuente de alertas figura como no leída,
    # para que nadie lea su silencio como calma.
    from . import news as N
    news_items = N.read_jsonl(prev.get_text("news/items.jsonl") or "")
    try:  # con los lugares que tenían publicados: ubicados de nuevo y con las correcciones de la consola
        from . import geo_overrides as GO
        ov_fix = fixtures / "geo-overrides.json" if fixtures is not None else None
        if ov_fix is not None and ov_fix.exists():
            overrides = GO.valid_overrides(json.loads(ov_fix.read_text(encoding="utf-8")))
        else:  # sin red (pruebas, --offline): las de la publicación anterior
            live = fixtures is None and not offline
            overrides = GO.fetch_overrides(getattr(fetcher, "client", None) if live else None, prev, log)[0]
        GO.apply_all(news_items, overrides, N.FEED_BY_ID, log=log)
    except Exception as exc:  # noqa: BLE001 — quedan como se guardaron
        log.add("warning", "geo", "parse", "alerts-places",
                f"Las alertas anteriores quedan con el lugar con que se guardaron ({type(exc).__name__}: {exc})"[:300])
    feed_status = [{"id": f.id, "ok": False, "error": "no se leyeron las noticias en esta corrida"}
                   for f in N.FEEDS if f.covers]
    rios.hereda_lista(feed_status, prev.get("news/feeds.json"))
    return news_items, feed_status


def run(out: Path, previous: Optional[str], fixtures: Optional[Path] = None, offline: bool = False,
        today: Optional[date] = None, only: Optional[list[str]] = None, raw_dir: Optional[Path] = None,
        relay_dir: Optional[Path] = None, n8n_dir: Optional[Path] = None,
        plan: Optional[dict[str, list[str]]] = None, history_dir: Optional[Path] = None,
        reader: Optional[set[str]] = None, history_absent: bool = False,
        reader_state: Optional[Path] = None, manual_dir: Optional[Path] = None, manual_absent: bool = False) -> dict:
    """``plan``: canales de cada URL según el registro (``registry.url_channels``); la línea de comandos
    lo lee de ``registry/sources.json`` para no insistir con lo que solo responde desde el Perú.
    ``reader``: feeds que robots.txt no permite y se leen como un lector de feeds (``registry.reader_urls``).
    ``history_dir``, ``history_absent`` y ``reader_state``: ver ``acquire_news``. ``manual_dir``: copia de la rama
    ``data-manual`` (documentos subidos en la consola, ``enso.manual``)."""
    from . import registry
    from .fetch import Fetcher

    started = datetime.now(timezone.utc)
    log = EventLog()
    relay = load_relay(relay_dir, log, plan) if relay_dir is not None and fixtures is None else None
    n8n = load_n8n_relay(n8n_dir, log) if n8n_dir is not None and fixtures is None else None
    uploads = (load_manual_relay(manual_dir, log, absent=manual_absent)
               if manual_dir is not None and fixtures is None else None)
    needs = manual.ManualNeeds()
    # En la corrida real, robots.txt se lee antes de pedir directo lo que la sonda semanal no cubrió
    # (``Fetcher.robots``); el registro dice qué URL ya tienen su robots.txt leído.
    live = fixtures is None and not offline
    fetcher = Fetcher(offline=offline, allow_save=os.environ.get("ENSO_ARCHIVE_SAVE") == "1", relay=[relay, n8n, uploads],
                      plan=plan if fixtures is None else None, max_seconds=OFFICIAL_REQUEST_MAX_S,
                      budget_s=OFFICIAL_BUDGET_S if fixtures is None else None,
                      robots=live, robots_known=registry.url_robots() if live else None)
    n8n_flujos.watch(log, n8n, fetcher, live)
    gone = withdrawn_notes(log, offline=fixtures is not None)
    prev = PreviousPublication(previous, fetcher, gone)
    raw_day = today or (started.date() if fixtures is None else _fixture_date(fixtures)) or started.date()
    if today is None:
        today = (run_date(started) if fixtures is None else _fixture_date(fixtures)) or run_date(started)
    acquired: dict[str, Acquired] = {}
    # Primero las fuentes peruanas y la crítica: el tiempo de las fuentes oficiales (OFFICIAL_BUDGET_S) es uno
    # solo, y un día malo de NOAA no debe dejar sin leer el comunicado del ENFEN publicado ese día.
    first = [s for s in SOURCES if s.id in OFFICIAL_FIRST]
    for src in sorted(first, key=lambda s: OFFICIAL_FIRST.index(s.id)) + [s for s in SOURCES if s not in first]:
        if only and src.id not in only:
            continue
        acquired[src.id] = acquire(src, fetcher, fixtures, prev, log)
        if src.id == "enfen-comunicados":
            _enfen_extras(acquired[src.id], fetcher, fixtures, prev, log, today, needs)
    bsobp = _acquire_bsobp(fetcher, fixtures, offline, only, prev, log, today, needs)
    escenario = acquire_escenario(fetcher, fixtures, offline, only, prev, log, today)
    needs.log(log)
    acquired = {s.id: acquired[s.id] for s in SOURCES if s.id in acquired}
    b = Builder(acquired, log, today)
    b.build_series()
    weekly = b.weekly()
    official = b.official()
    grd = b.grd()
    news = None
    if not offline and not only:
        try:
            news = acquire_news(fetcher, fixtures, prev, log, started if fixtures is None else
                                datetime.combine(today, datetime.min.time(), timezone.utc), raw_dir, history_dir,
                                reader if fixtures is None else None, history_absent,
                                reader_state if fixtures is None else None)
        except Exception as exc:  # las noticias nunca deben detener la publicación
            log.add("warning", "news", "parse", "exception", f"{type(exc).__name__}: {exc}")
    from . import sourcefeed
    meta = {s.id: {"institution": s.institution, "docs": s.docs or s.urls[0],
                   "retrievedAt": acquired[s.id].retrieved_at if s.id in acquired else None,
                   "channel": acquired[s.id].channel if s.id in acquired else None,
                   **(_relay_fields(acquired[s.id]) if s.id in acquired else {})} for s in SOURCES}
    news_items, feed_status = (news or {}).get("items"), ((news or {}).get("feeds") or {}).get("feeds")
    if news is None and not only:
        news_items, feed_status = _previous_alerts(fetcher, fixtures, offline, prev, log)
    levels = sourcefeed.levels_table(relay, log, started)  # el nivel de los avisos del SENAMHI
    feed_now = started if fixtures is None else datetime.combine(today, datetime.min.time(), timezone.utc)
    feed = sourcefeed.build(official, b.series, weekly, meta, relay, news_items=news_items, now=feed_now,
                            feed_status=feed_status, avisos=levels,
                            unlisted=_feed_before_the_list(levels, _live_fetcher(fetcher, fixtures, offline), prev))
    rain_layer_vs_table(feed_status, levels, today, log, _alert_items(feed))
    # Nivel y zonas de los avisos del SENAMHI desde su GeoServer (IDESEP): responde desde fuera del Perú, a diferencia
    # de la tabla de avisos y de la copia del INDECI (docs/niveles-de-aviso.md, «diciembre de 2026»).
    zone_levels(feed, _live_fetcher(fetcher, fixtures, offline), log, _new_on_maps(levels, feed_now, prev, log), feed_now)
    sourcefeed.places_from_zones(_alert_items(feed), feed_now)
    # Un aviso sin nivel de una fuente que sí los asigna es un cambio de formato, no «sin nivel» (docs/niveles-de-aviso.md).
    sourcefeed.audit_feed_levels(feed, log, feed_now)
    sourcefeed.audit_grey_map(feed, log)
    from . import freshness
    fresh = freshness.build(b.series, weekly, official, meta, feed, feed_status, today, feed_now, escenario=escenario)
    freshness.log_late(fresh, log)
    for s in SOURCES:
        a = acquired.get(s.id)
        if a and not a.ok and not a.carried:
            log.add("critical" if s.critical else "error", s.id, "publish", "no-data",
                    "La fuente falló y no hay un dato anterior que conservar.")
    # Lo que nadie pudo leer su robots.txt se pide primero a las copias de los recolectores (``Fetcher.get``): para la
    # cuenta de degradación, llegar por n8n es lo previsto, no una falla.
    # Lo mismo con los feeds que robots.txt no permite y se leen como un lector cada 20 h (``registry.reader_urls``):
    # entre lecturas llegan por la copia de n8n.
    known = getattr(fetcher, "robots_known", None) or {}
    readers = set(reader or ())
    eff_plan = {u: [c for c in ch if c != "actions"] if known.get(u) == "unknown" or u in readers else ch
                for u, ch in (plan or {}).items()}
    degraded = track_degradation(prev, acquired, news, eff_plan if fixtures is None else {}, log,
                                 started if fixtures is None else datetime.combine(today, datetime.min.time(), timezone.utc))
    res = write_publication(out, acquired, b, official, weekly, grd, log, started, news=news, feed=feed, previous=prev,
                            freshness=fresh, manual_needed=needs.as_json(prev.get("manual-needed.json"), today),
                            imarpe_bsobp=bsobp, levels=levels, escenario=escenario, degraded=degraded,
                            news_day=feed_now.date())
    if raw_dir is not None:
        res["rawArchived"] = archive_raw(raw_dir, acquired, raw_day)
    fetcher.close()
    res.update({"worst": log.worst(), "events": len(log.events)})
    return res


def _feed_urls(feeds) -> dict[str, str]:
    """La URL actual de cada feed del catálogo, por clave de ``degraded.json``."""
    return {f"feed:{f.id}": f.url for f in feeds}


def track_degradation(prev: "PreviousPublication", acquired: dict[str, "Acquired"], news: Optional[dict],
                      plan: Optional[dict], log: EventLog, now: datetime) -> Optional[dict]:
    """Cuenta de corridas seguidas con cada fuente o feed degradado (``enso.persistent``, ``degraded-persistent``):
    lee la que dejó la publicación anterior (``degraded.json``, con los intentos de lo arrastrado) y devuelve la nueva.
    Nunca detiene la publicación: si falla, se publica la anterior tal cual (y se anota)."""
    from . import news as N
    from . import persistent

    before = prev.get(persistent.FILE, carry=True) if prev.base else None
    try:
        feeds = None
        if news is not None:
            feeds = [(N.FEED_BY_ID.get(st.get("id")), st) for st in (news.get("feeds") or {}).get("feeds") or []
                     if isinstance(st, dict) and st.get("id")]
        catalog = {f"source:{s.id}" for s in SOURCES} | {f"feed:{f.id}" for f in N.FEEDS}
        return persistent.update(before, now, log, sources=[(a.source, a) for a in acquired.values()], feeds=feeds,
                                 plan=plan or {}, official=official_alerts, catalog=catalog,
                                 urls=_feed_urls(N.FEEDS),
                                 prev_state=prev.state.get(persistent.FILE, "ok") if prev.base else "missing")
    except Exception as exc:  # noqa: BLE001 — la cuenta nunca detiene la publicación
        log.add("warning", "degraded", "validate", "degraded-exception",
                f"No se pudo actualizar la cuenta de degradación persistente: {type(exc).__name__}: {exc}"[:300])
        return {k: v for k, v in before.items() if k not in ("schema", "publicationId", "generatedAt")} \
            if isinstance(before, dict) else None


def acquire_escenario(fetcher, fixtures: Optional[Path], offline: bool, only, prev: "PreviousPublication",
                      log: EventLog, today: date) -> Optional[dict]:
    """El escenario de riesgo por distrito del CENEPRED (``cenepred_escenario``). Con fixtures (pruebas), la copia
    incluida en el sitio; sin red o en una corrida parcial, el de la publicación anterior. Nunca detiene la
    publicación."""
    from . import cenepred_escenario as CE

    if fixtures is not None:
        return CE.from_seed(today)
    previous = prev.get("escenario-distritos.json", carry=True)
    if offline or only:
        return CE._carry(previous, today, "corrida sin red o parcial: no se consultó el SIGRID", log)
    try:
        return CE.acquire(fetcher, previous, log, today)
    except Exception as exc:  # noqa: BLE001 — el escenario nunca detiene la publicación
        log.add("error", CE.SOURCE, "parse", "escenario-exception", f"{type(exc).__name__}: {exc}"[:300])
        return CE._carry(previous, today, "error inesperado al leer el escenario", log)


RELAY_STALE_HOURS = 36
RELAY_TOKEN_WARN_DAYS = 21
#: Desde qué kit el recolector del Perú lee los desvíos escritos de Provías. No es un mínimo: ninguna página los muestra todavía.
DESVIOS_CONTRACT = 8
#: Lo mínimo que debe saber recolectar el kit del Perú (``tools.peru_collector.COLLECTOR_CONTRACT``, que el
#: recolector anota en el índice y en el latido). Sube junto con el del kit cuando el sitio pasa a necesitar
#: algo que solo baja un kit nuevo; un kit anterior (sin el número: 0) recibe el aviso «relay-kit-outdated».
MIN_COLLECTOR_CONTRACT = 6  # los PDF del COEN y la cuenta de muertes del SINADEF, que un kit 5 no sabe leer
#: Tiempo máximo para empezar a pedir feeds de noticias (el paso del pipeline tiene 26 min).
NEWS_DEADLINE_S = 600
#: Tiempo total de cada pedido de un feed (el plazo del cliente es por lectura, no por pedido).
NEWS_REQUEST_MAX_S = 60.0
#: Lo mismo para las fuentes oficiales (algunas sirven PDF de varios MB desde servidores lentos).
OFFICIAL_REQUEST_MAX_S = 300.0
#: Tiempo para todos los pedidos de las fuentes oficiales (y sus copias de archivo). Una corrida normal tarda
#: unos 2 min; pasado este tiempo cada fuente que falta sigue con las copias del Perú y de n8n o con su dato
#: anterior, para que las noticias y la publicación quepan en el límite del paso del pipeline. Las de
#: OFFICIAL_FIRST se piden antes que las demás.
OFFICIAL_BUDGET_S = 480.0
#: Las notas de los feeds «reader» que ninguna publicación tiene todavía se guardan en su estado hasta este
#: plazo (días seguidos sin publicar).
READER_KEEP_DAYS = 14
#: Margen sobre READER_MIN_HOURS: los feeds se piden hasta 26 min (límite del paso del pipeline) después de
#: la hora que anota su estado, que es la de inicio de la corrida.
READER_SLACK_HOURS = 0.5


def bulletin_corrections(log: EventLog) -> list[dict]:
    """Las correcciones de avisos ya mandados (``config/correcciones-boletin.json``). Una mal escrita no sale, y se avisa."""
    good, bad = correcciones.load()
    for why in bad:
        log.add("error", "boletin", "build", "correccion-invalida", why)
    return good


def warn_held_corrections(log: EventLog, bol: dict) -> None:
    """Las correcciones que esperan: a que alguien las escriba de nuevo, o a que se arregle el dato."""
    for key in bol["correctionsHeld"]:
        if key in bol["correctionsStale"]:
            log.add("error", "boletin", "build", "correccion-vieja",
                    f"{key}: la corrección no se publicó: después de escribirla, el boletín dijo un nivel más alto; hay que escribirla de nuevo.")
        else:
            log.add("error", "boletin", "build", "correccion-sin-arreglo",
                    f"{key}: la corrección no se publicó: el boletín todavía muestra ese aviso con el nivel equivocado.")


def warn_undated_reports(log: EventLog, bol: dict) -> None:
    """Los reportes de daños sin una fecha legible del hecho: el Boletín no los cuenta como de estas horas ni dice que no lo sean."""
    undated = [r for r in bol["reports"] if r["fact"] == "sin-fecha"]
    if undated:
        log.add("warning", "boletin", "build", "reporte-sin-fecha",
                f"{len(undated)} de {len(bol['reports'])} reportes del INDECI sin una fecha legible del hecho, fuera de la cuenta de 72 horas: "
                + "; ".join(f"{r['title']} ({r['url']})" for r in undated[:5])
                + (f"; y {len(undated) - 5} más" if len(undated) > 5 else "") + ".")


def withdrawn_notes(log: EventLog, offline: bool) -> retiradas.Withdrawn:
    """La lista de notas retiradas (ninguna en una corrida sin red, que lee fixtures); a ciegas (sin la clave) avisa,
    porque la corrida deja fuera toda la prensa."""
    gone = retiradas.NONE if offline else retiradas.load()
    if gone.blind:
        log.add("error", "news", "fetch", "withdrawn-notes-unreadable", retiradas.BLIND_MESSAGE)
    return gone


def read_reader_state(path: Optional[Path]) -> dict:
    """{url: {"status": estado del feed en su última lectura buena}} de los feeds «reader» (vacío si no hay)."""
    try:
        data = json.loads(path.read_text(encoding="utf-8")) if path is not None and path.exists() else {}
    except (OSError, ValueError):
        return {}
    feeds = data.get("feeds") if isinstance(data, dict) and data.get("schema") == "enso-reader-state/1" else None
    return {u: v for u, v in (feeds or {}).items() if isinstance(v, dict)}


def write_reader_state(path: Path, feeds: dict) -> None:
    """Se escribe aparte y se reemplaza: una corrida que se corta a mitad de la escritura no deja un estado roto."""
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_name(path.name + ".tmp")
        tmp.write_text(json.dumps({"schema": "enso-reader-state/1", "feeds": feeds}, ensure_ascii=False), encoding="utf-8")
        os.replace(tmp, path)
    except OSError:
        pass  # sin estado, la próxima corrida se guía por la publicación anterior


def _hours_since(iso: Optional[str], now: datetime) -> float:
    """Horas desde una fecha ISO con zona horaria (infinito si falta o no se entiende)."""
    try:
        return (now - datetime.fromisoformat(str(iso))).total_seconds() / 3600
    except (TypeError, ValueError):
        return float("inf")


def read_history_backup(history_dir: Optional[Path]) -> str:
    """El histórico de noticias según la rama ``data-archive``: primero la copia completa de la última
    corrida archivada (``items.jsonl.gz``; ``items.jsonl`` en copias anteriores), luego las notas de cada
    día (``<día>.jsonl``) que no estén en ella. Una copia rota o cortada no se usa: sería un histórico
    incompleto que luego reemplazaría al entero."""
    import zlib

    if history_dir is None or not history_dir.is_dir():
        return ""
    seen, lines = set(), []
    files = [p for p in (history_dir / "items.jsonl.gz", history_dir / "items.jsonl") if p.is_file()]
    files += sorted(p for p in history_dir.glob("*.jsonl") if p.name != "items.jsonl")

    def text(p: Path) -> str:
        if p.suffix != ".gz":
            return p.read_text(encoding="utf-8", errors="replace")
        with gzip.open(p, "rt", encoding="utf-8", errors="replace") as fh:
            return fh.read()

    try:
        texts = [text(p) for p in files]
    except (OSError, EOFError, zlib.error):
        return ""
    for t in texts:
        for line in t.split("\n"):  # como news.read_jsonl
            try:
                item = json.loads(line)
            except ValueError:
                continue
            if isinstance(item, dict) and item.get("id") and item["id"] not in seen:
                seen.add(item["id"])
                lines.append(json.dumps(item, ensure_ascii=False, separators=(",", ":")) + "\n")
    return "".join(lines)


def official_alerts(feed) -> bool:
    """Fuente oficial de avisos o datos de peligros (no un medio): su caída se vigila (``hazard-feed-down``)."""
    return bool(feed and feed.scope == "hazard" and feed.kind in ("gobierno", "organismo")
                and (getattr(feed, "covers", None) or feed.id in ("ciifen", "imarpe", "gdacs")))


#: ``feed-stale`` espera a lo sumo esto aunque el medio haya callado más alguna vez (un feed muerto tiene que avisar).
FEED_STALE_MAX_GAP_DAYS = 180


def feed_stale(feed, st: dict, now: datetime) -> Optional[dict]:
    """El feed respondió, pero su entrada más reciente tiene más del doble de ``stale_days`` y más que el hueco más
    largo entre sus entradas (hasta ``FEED_STALE_MAX_GAP_DAYS``): ``{"days", "after"}``; si no, None.

    Las fuentes oficiales de avisos no cuentan (que no haya avisos es lo normal; su caída la vigila
    ``hazard-feed-down``), ni un feed sin fechas (``latest`` vacío: una capa sin avisos vigentes)."""
    if not feed or official_alerts(feed) or not st.get("ok") or not st.get("latest"):
        return None
    try:
        latest = datetime.fromisoformat(str(st["latest"]).replace("Z", "+00:00"))
        days = (now - latest).days
    except (TypeError, ValueError):
        return None
    gap = st.get("longestGapDays")
    gap = min(gap, FEED_STALE_MAX_GAP_DAYS) if isinstance(gap, int) and not isinstance(gap, bool) and gap > 0 else 0
    after = max(2 * feed.stale_days, gap + 1)
    return {"days": days, "after": after} if days >= after else None


def direct_error(r) -> Optional[str]:
    """Por qué no sirvió el pedido directo cuando la respuesta llegó por una copia (n8n, Perú, archivo), o None. Sin
    esto, ``news/feeds.json`` decía «relay-n8n» sin explicar si el servidor falló, tardó o dio una verificación (los 33
    feeds de gob.pe que llegaron por n8n el 21-11-2026 aunque la sonda los leía directo)."""
    if getattr(r, "channel", "direct") in ("direct", "mirror"):
        return None
    for a in getattr(r, "attempts", None) or []:
        if a.get("channel") in (None, "direct") and (a.get("error") or a.get("status") or a.get("note")):
            why = a.get("error") or a.get("note") or f"HTTP {a['status']}"
            return str(why)[:200]
    first = next((a for a in getattr(r, "attempts", None) or [] if a.get("note")), None)
    return str(first["note"])[:200] if first else "no se pidió directo"


def hazard_down(st: Optional[dict]) -> bool:
    """El feed de avisos no llegó del servidor en esa corrida: falló, o solo llegó la copia que un recolector arrastra.
    Un feed que no se pidió (``skipped``, ``carried``, ``omitted``: tiempo agotado o servidor ya caído) no cuenta."""
    if not st or st.get("skipped") or st.get("carried") or st.get("omitted"):
        return False
    if str(st.get("error") or "").startswith("omitido:"):  # publicaciones anteriores a la marca «omitted»
        return False
    return st.get("ok") is False or bool(st.get("upstreamDown"))


def _hours_between(before: dict, after: dict) -> float:
    try:
        a = datetime.fromisoformat(str(before.get("checkedAt")).replace("Z", "+00:00"))
        b = datetime.fromisoformat(str(after.get("checkedAt")).replace("Z", "+00:00"))
        return (b - a).total_seconds() / 3600
    except (ValueError, TypeError):
        return 24.0  # sin hora (o sin zona): se cuenta como corrida de otro día


def _log_same_story(repeated: list[dict], revised: list[dict], log: EventLog) -> None:
    """Registra las notas ya guardadas que llegaron repetidas o corregidas, por feed."""
    # No es un problema de la fuente: el registro dice cuántas se juntaron y de qué feeds, para ver si un medio
    # empieza a cambiar los enlaces de todas sus notas (eso sí sería un cambio de formato).
    from collections import Counter
    by_feed = Counter(i["feed"] for i in repeated + revised)
    log.add("info", "news", "fetch", "news-same-story",
            f"{len(repeated)} notas ya guardadas llegaron con otro enlace o titular equivalente y no se repiten; "
            f"{len(revised)} son una corrección del titular de una nota ya guardada («revises»). Por feed: "
            + ", ".join(f"{k} ({v})" for k, v in by_feed.most_common(8)) + ".")


def _stale_basis(st: dict, before: dict) -> Optional[dict]:
    """Con qué lectura se mide si un feed está callado: la de hoy, o la marca que dejó la publicación anterior."""
    # ``feed-stale`` no puede faltar en una corrida que no leyó el feed (lectura arrastrada de un feed «reader» o
    # una caída de un día, p. ej. una verificación antirobots): el issue se cerraría y se reabriría.
    # La marca guarda la fecha y el hueco que midió: un feed caído varios días seguidos no trae ``latest`` (el
    # estado de una caída lo tiene vacío) y sin ellos el issue se cerraría al segundo día de caída.
    mark = before.get("stale") if isinstance(before.get("stale"), dict) else None
    if st.get("ok") and not st.get("active"):
        return st
    if not st.get("ok") and mark:
        return {"ok": True, "latest": before.get("latest") or mark.get("latest"),
                "longestGapDays": before.get("longestGapDays", mark.get("longestGapDays"))}
    return None


def _mark_stale(st: dict, feed, before: dict, now: datetime, log: EventLog) -> Optional[dict]:
    """Marca y registra (``feed-stale``) un feed callado más de lo que se espera de él; devuelve la marca."""
    basis = _stale_basis(st, before)
    stale = feed_stale(feed, basis, now) if basis else None
    st.pop("stale", None)  # una lectura arrastrada trae el de su día
    if not stale:
        return stale
    stale = {**stale, "latest": basis.get("latest"),
             **({"longestGapDays": basis["longestGapDays"]} if basis.get("longestGapDays") is not None else {})}
    st["stale"] = stale
    seen = "" if st.get("ok") and not st.get("carried") else (
        " (lectura anterior: hoy no se leyó)" if st.get("carried") else " (hoy no respondió; dato de la última lectura)")
    # Callado más del doble de lo que se espera de él y más que su hueco más largo: o el medio dejó de
    # publicar o el feed ya no es el suyo (cambió de dirección, de etiqueta o de dueño). Un issue por feed que
    # se cierra solo cuando vuelve a publicar o se quita o ajusta en ``news.py``.
    log.add("warning", f"news-{st['id']}", "fetch", "feed-stale",
            f"{st['name']}: sin entradas nuevas desde el {str(stale['latest'])[:10]} "
            f"({stale['days']} días{seen}; se espera al menos una cada {feed.stale_days} días y avisa a los "
            f"{stale['after']}). Ver si el medio sigue publicando en su sitio, si el feed cambió de dirección "
            "o si el dominio cambió de dueño; ajustar o quitar el feed en python/enso/news.py.")
    return stale


def _down_since(st: dict, before: dict) -> Optional[str]:
    """Desde cuándo está caído el feed (la hora de la primera corrida caída de la racha); None si no está caído."""
    if not hazard_down(st):
        return None
    if hazard_down(before):
        return before.get("downSince") or before.get("checkedAt")
    return st.get("checkedAt")


def _hazard_down_event(st: dict, feed, before: dict, log: EventLog) -> None:
    """Avisa (``hazard-feed-down``) una fuente oficial de avisos caída dos corridas seguidas, con al menos 6 h desde
    la primera caída de la racha (``downSince``)."""
    since = _down_since(st, before) if official_alerts(feed) else None
    if since:
        # La racha se mide desde su primera corrida caída, no desde la anterior: con solo la anterior, la segunda
        # corrida de un día (40 min después) dejaba de avisar y sync_issues cerraba el issue de una fuente que
        # seguía caída, para reabrir otro al día siguiente.
        st["downSince"] = since
    if since and hazard_down(before) and _hours_between({"checkedAt": since}, st) >= 6:
        # Una fuente oficial de avisos (SENAMHI, INDECI/COEN, DHN, IGP, PTWC, NASA, CIIFEN…) caída dos corridas
        # seguidas (con al menos 6 h entre ellas: dos corridas de un día de cambios distan 40 min) deja al sitio
        # sin esos avisos: no puede quedar como «info» que nadie lee (incidencia propia por fuente; se cierra sola
        # cuando vuelve a responder). Caída también si solo llegó la copia que n8n arrastra (``upstreamDown``).
        why = st["error"] if not st["ok"] else (
            f"solo llegó la copia que n8n conserva del {st.get('copyAt')} (el servidor respondió "
            f"{(st.get('upstreamDown') or {}).get('status') or 'con error'})")
        log.add("warning", f"news-{st['id']}", "fetch", "hazard-feed-down",
                f"{st['name']} no respondió con un feed en dos corridas seguidas: {why}")


def _mark_empty_layer(st: dict, feed, before: dict) -> None:
    """Anota desde cuándo una capa de avisos responde vacía (``emptySince``)."""
    if st["ok"] and not st.get("items") and feed is not None and feed.layer:
        # Capa de avisos vacía: desde cuándo (una capa que el servidor dejó de llenar se ve igual que «sin avisos»
        # y la fecha lo deja a la vista; se borra al volver a traer avisos).
        st["emptySince"] = (before.get("emptySince") if before.get("ok") and not before.get("items") else None) \
            or st.get("checkedAt")


#: Avisos de la tabla del SENAMHI que la capa de precipitaciones de 24 h (``senamhi-lluvias``) debería mostrar
#: («PRECIPITACIONES EN LA COSTA NORTE Y SIERRA», «LLUVIA EN LA SELVA»; no la llovizna, que esa capa no trae).
RAIN_TITLE_RE = re.compile(r"PRECIPITACI|LLUVIA", re.I)


def _empty_layer(st: Optional[dict]) -> bool:
    """La capa respondió bien en esta corrida y sin ningún aviso."""
    return bool(st) and st.get("ok") and not st.get("items") and not st.get("skipped") and not st.get("carried")


def _rain_live(avisos: list, today: date) -> list:
    """Avisos de lluvias no cancelados, vigentes hoy y emitidos para empezar ayer o antes."""
    return [a for a in avisos if RAIN_TITLE_RE.search(a.title) and not a.cancelled and a.current is not False
            and a.start < today <= a.end]


def _live_fetcher(fetcher, fixtures, offline: bool):
    """El ``Fetcher`` de la corrida si sale a la red; ``None`` con fixtures o sin conexión."""
    return fetcher if fixtures is None and not offline else None


def _feed_before_the_list(levels, live, prev: "PreviousPublication") -> Optional[dict]:
    """El ``feed.json`` anterior, si una corrida que sale a la red (``live``) se quedó sin la lista de avisos del SENAMHI,
    o la recibió vacía o con filas ilegibles: los avisos que salieron de ella, siguen vigentes y ahora no están se
    conservan. ``None`` si la lista se leyó entera."""
    if live is None or (levels is not None and levels.complete):
        return None
    before = prev.get("feed.json", carry=True)
    return before if isinstance(before, dict) else {}


def _idesep_get(fetcher):
    """``senamhi_idesep.Get`` sobre el ``Fetcher`` de la corrida (sin archivo: una respuesta vieja daría el nivel de
    otro día): ``None`` si el servidor no respondió, ``b""`` si respondió algo que no sirve (``_answered``)."""
    from .fetch import FetchError

    def get(url: str) -> Optional[bytes]:
        try:
            return fetcher.get([url], archive=False, accept=("json",)).body
        except FetchError as exc:
            return b"" if _answered(exc.attempts) else None
    return get


def _answered(attempts: list[dict]) -> bool:
    """El último intento recibió una respuesta de la aplicación (un 404, un 200 que no es JSON): el servidor está en
    pie. Un 429, un 5xx o una página de verificación se repetirían con la URL siguiente: cuentan como sin respuesta."""
    last = attempts[-1] if attempts else {}
    status = last.get("status")
    return bool(status) and status != 429 and status < 500 and last.get("class") != "challenge"


def _new_on_maps(levels, now: datetime, prev: "PreviousPublication", log: EventLog):
    """Lo que ``senamhi_idesep.apply`` usa para agregar los avisos que ya tienen mapas y la lista aún no trae
    (``avisos_mapas``). Si algo falla, los avisos quedan como estaban."""
    from . import avisos_mapas, sourcefeed

    def find_new(items: list[dict], reader, borrowed: dict[str, int]) -> None:
        try:
            out = avisos_mapas.add(items, reader, borrowed, levels, now, lambda: prev.get("feed.json", carry=True))
        except Exception as exc:  # noqa: BLE001 — sin los nuevos, los de la lista siguen con su nivel y sus zonas
            log.add("warning", "senamhi-idesep", "parse", "aviso-from-maps-failed",
                    f"No se pudo buscar avisos nuevos en los mapas del SENAMHI: {type(exc).__name__}: {exc}"[:300])
            return
        items[:] = sorted(out, key=lambda a: sourcefeed._instant(a["date"]), reverse=True)
        if new := [r for r in items if r.get("fromMaps")]:
            log.add("info", "senamhi-idesep", "parse", "aviso-from-maps",
                    f"{len(new)} aviso(s) del SENAMHI leídos de sus mapas, que la lista de avisos aún no trae: "
                    + ", ".join(f"N° {r['aviso']['num']} ({r['severity']['label']})" for r in new))

    return find_new


def zone_levels(feed: dict, fetcher, log: EventLog, find_new=None, now: Optional[datetime] = None) -> None:
    """Nivel y zonas por distrito de los avisos meteorológicos del SENAMHI (``senamhi_idesep.apply``) y zonas de los
    boletines de corto plazo del COEN (``senamhi_idesep.short_term``). Sin conexión (pruebas, fixtures) solo lo
    segundo, que sale de las capas ya leídas."""
    from . import senamhi_idesep as idesep

    group = next((g for g in feed.get("groups") or [] if g.get("id") == "alertas"), None)
    if not group:
        return
    items = group.get("items") or []
    if fetcher is not None:
        try:
            res = idesep.apply(items, _idesep_get(fetcher), find_new, now)
        except Exception as exc:  # noqa: BLE001 — sin zonas, los avisos quedan con lo que tenían
            res = {"read": 0, "skipped": 0, "problems": [f"{type(exc).__name__}: {exc}"[:200]], "unread": []}
        group["zonesFrom"] = {"source": "idesep", "read": res["read"], "skipped": res["skipped"]}
        _log_idesep(res, log)
    _guarded("los boletines de corto plazo del COEN", idesep.short_term, items, log)
    # Uno por uno: un dibujo roto deja sin zonas a ese aviso, que vale en los departamentos que nombra, y no a los demás.
    for it in items:
        _guarded(f"«{str(it.get('title'))[:80]}»", partial(idesep.drawn_zones, now=now), [it], log)


def _guarded(what: str, give_zones, items: list[dict], log: EventLog) -> None:
    """Da las zonas de unos avisos sin que un dibujo ilegible detenga la publicación."""
    try:
        give_zones(items)
    except Exception as exc:  # noqa: BLE001 — se publica como antes de tener zonas
        log.add("warning", "senamhi-idesep", "parse", "drawn-zones",
                f"No se pudo leer el dibujo de {what}: {type(exc).__name__}. Vale en todo departamento que nombra. "
                "Revisar drawn_zones y short_term (enso/senamhi_idesep.py).")


def _log_idesep(res: dict, log: EventLog) -> None:
    """``idesep-unread``: avisos que citan su número y cuyos mapas no se pudieron leer o no coinciden con su vigencia;
    ``idesep-level-vocab``: un nivel fuera de la escala (``Nivel 1`` a ``Nivel 4``); ``idesep-replaced-unseen``: días que el
    SENAMHI reemplazó por los de un aviso que aquí no se ve."""
    if res["problems"] or res["skipped"]:
        log.add("warning", "senamhi-idesep", "parse", "idesep-unread",
                f"{res['skipped']} aviso(s) meteorológico(s) del SENAMHI sin mapas legibles en su GeoServer (IDESEP), "
                f"{res['read']} leídos. "
                + ("; ".join(res["problems"]) or "Sin la vigencia del aviso (la da el PDF del COEN) no se sabe qué mapa "
                   "es el suyo") + ". Esos avisos quedan «Nivel pendiente» en el "
                "mapa. Revisar la capa g_aviso:view_aviso (enso/senamhi_idesep.py, docs/niveles-de-aviso.md).")
    if res.get("kept"):
        log.add("warning", "senamhi-idesep", "parse", "idesep-replaced-unseen",
                f"El SENAMHI reemplazó {', '.join(res['kept'][:6])} por otro aviso que aquí no se ve o no se pudo dibujar: siguen "
                "pintados hasta que se vea. Revisar enso/avisos_cerrados.py y los mapas de los avisos siguientes.")
    if res["unread"]:
        log.add("warning", "senamhi-idesep", "parse", "idesep-level-vocab",
                f"Los mapas de avisos del SENAMHI traen niveles fuera de la escala «Nivel 1» a «Nivel 4»: "
                f"{', '.join(res['unread'][:5])}. Esas zonas no se pintan: revisar enso/senamhi_idesep.py.")


def _alert_items(feed: Optional[dict]) -> list[dict]:
    """Las entradas del grupo de alertas del feed armado (vacío si no hay)."""
    group = next((g for g in (feed or {}).get("groups") or [] if g.get("id") == "alertas"), None)
    return (group or {}).get("items") or []


#: Avisos meteorológicos del SENAMHI tal como llegan sin la tabla: por su canal de Telegram («Aviso del SENAMHI: del
#: 23 al 25 de diciembre, se esperan precipitaciones…») y por el COEN («Aviso meteorológico N° 529 del SENAMHI: …»).
#: No los avisos de corto plazo del COEN (24 h), que la capa no trae.
_SENAMHI_AVISO_RE = re.compile(r"^Aviso (?:del SENAMHI|meteorol[óo]gico N° \d+ del SENAMHI)\b")


def _lima_day(iso: Optional[str]) -> Optional[date]:
    """El día en Lima (UTC−5) de un instante ISO; None si no se puede leer."""
    try:
        return (datetime.fromisoformat(str(iso).replace("Z", "+00:00")) - timedelta(hours=5)).date()
    except ValueError:
        return None


def _rain_live_items(items: list[dict], today: date) -> list[dict]:
    """Avisos meteorológicos de lluvias del SENAMHI (Telegram o COEN) vigentes hoy que empezaron ayer o antes, según su
    vigencia (``valid``): la prueba independiente cuando la tabla de avisos no se puede leer."""
    out = []
    for i in items:
        valid = i.get("valid") or {}
        start, end = _lima_day(valid.get("from")), _lima_day(valid.get("until"))
        if (start and end and _SENAMHI_AVISO_RE.match(i.get("title") or "") and RAIN_TITLE_RE.search(i["title"])
                and start < today <= end):
            out.append(i)
    return out


def rain_layer_vs_table(feed_status: Optional[list], levels, today: date, log: EventLog,
                        items: Optional[list[dict]] = None) -> None:
    """``rain-layer-empty``: la tabla de avisos del SENAMHI tiene un aviso de lluvias vigente desde ayer o antes y la
    capa de 24 h del GEOSINPAD responde vacía. Una capa vacía es lo normal sin avisos y, sola, no se distingue de una
    capa que el servidor dejó de llenar (simulador de cambios, ``json-empty-valid``); la tabla es la prueba
    independiente. Se pide un día de margen para que la capa alcance a un aviso recién emitido.

    Sin la tabla (desde el 17 de diciembre de 2026 la página es una aplicación que pide sus filas a un servicio que solo
    responde desde el Perú, ``senamhi-avisos-unread``), la prueba son los mismos avisos tal como llegan por Telegram y
    por el COEN (``items``, el grupo de alertas): sin esto el control quedaba ciego en silencio."""
    st = next((x for x in feed_status or [] if x.get("id") == "senamhi-lluvias"), None)
    if not _empty_layer(st):
        return
    if levels is None:
        _rain_vs_items(items or [], today, log)
        return
    live = _rain_live(levels.avisos, today)
    if not live:
        return
    a = max(live, key=lambda x: x.num)
    log.add("warning", "news-senamhi-lluvias", "validate", "rain-layer-empty",
            f"La tabla del SENAMHI tiene {len(live)} aviso(s) de lluvias vigente(s) hoy (p. ej. N° {a.num}, {a.level}, "
            f"del {a.start} al {a.end}: «{a.title[:60]}») y la capa de precipitaciones de 24 h del GEOSINPAD responde "
            "vacía. El mapa no muestra ese aviso: revisar la capa en el servidor del INDECI.")


def _rain_vs_items(items: list[dict], today: date, log: EventLog) -> None:
    live = _rain_live_items(items, today)
    if not live:
        return
    a = max(live, key=lambda i: str((i.get("valid") or {}).get("from")))
    log.add("warning", "news-senamhi-lluvias", "validate", "rain-layer-empty",
            f"{len(live)} aviso(s) de lluvias del SENAMHI vigente(s) hoy según Telegram y el COEN (la tabla de avisos no "
            f"se pudo leer; p. ej. «{a['title'][:140]}», del {_lima_day(a['valid']['from'])} al "
            f"{_lima_day(a['valid']['until'])}) y la capa de precipitaciones de 24 h del GEOSINPAD responde vacía. El "
            "mapa no muestra ese aviso: revisar la capa en el servidor del INDECI.")


def _log_feed_inactive(st: dict, log: EventLog) -> None:
    """Registra (``feed-inactive``) un feed que respondió sin entradas recientes."""
    since = f" Vacía desde el {str(st['emptySince'])[:10]}." if st.get("emptySince") else ""
    check = {"ok": " La capa sigue siendo la de estos avisos en el listado del servidor."}.get(
        st.get("layerCheck"), f" No se pudo comprobar la capa ({st['layerCheck']})." if st.get("layerCheck") else "")
    log.add("info", "news", "fetch", "feed-inactive",
            f"{st['name']}: " + (f"la entrada más reciente es del {st['latest']}." if st["latest"] else
                                 f"respondió sin entradas con fecha ({st.get('items', 0)} entradas; una capa de "
                                 "avisos vacía es normal si no hay avisos vigentes)." + since + check))


#: Qué se publicó de una entrada que su lector no pudo leer entera, y dónde corregirlo (``feed-titles-unread``).
_UNREAD_SAYS = {
    "indeci-coen": "entrada(s) con un titular que el lector no reconoce ({sample}). Se publican con el titular tal cual, sin el peligro "
                   "ni el lugar leídos, y un peligro inducido por el hombre podría no filtrarse. Revisar la forma del titular en "
                   "enso/hazardparse.py (parse_coen).",
    "dhn-avisos": "aviso(s) recientes que el lector no entendió del todo ({sample}). Se publican: sin un título legible, con el que "
                  "escribió la DHN; sin el nivel de cada tramo o la velocidad de cada viento, para toda la costa y sin decir ninguno; sin "
                  "reconocer todos los lugares de un viento, con el más fuerte para toda la costa. Revisar el formato en "
                  "enso/hazardparse.py (parse_dhn_avisos) o, si es de viento, agregar la localidad o la palabra en enso/dhn_viento.py.",
}


def _log_titles_unread(st: dict, log: EventLog) -> None:
    """``feed-titles-unread``: el feed respondió, pero algunas entradas que el lector reconoce (un reporte del COEN, un aviso de
    la DHN) no se pudieron leer enteras: salen como vinieron y se avisa. Desde el 20 de diciembre de 2026 el COEN titulaba con
    el nombre del archivo y eso no avisaba nada."""
    sample = "; ".join(f"«{t}»" for t in st.get("unreadSample") or [])
    says = _UNREAD_SAYS.get(st["id"], _UNREAD_SAYS["indeci-coen"]).format(sample=sample)
    log.add("warning", f"news-{st['id']}", "parse", "feed-titles-unread", f"{st['name']}: {st['unreadTitles']} {says}")


def _feed_status_events(st: dict, feed, before: dict, now: datetime, log: EventLog) -> None:
    """Estado de un feed leído (o pedido) en esta corrida frente al de la anterior: marcas y avisos."""
    stale = _mark_stale(st, feed, before, now, log)
    if st.get("carried"):
        return
    _hazard_down_event(st, feed, before, log)
    _mark_empty_layer(st, feed, before)
    if not st["ok"]:
        log.add("info", "news", "fetch", "feed-down", f"{st['name']}: {st['error']}")
    elif not st["active"] and not stale:
        _log_feed_inactive(st, log)
    if st.get("unreadTitles"):
        _log_titles_unread(st, log)
    if feed is not None and feed.back_pages:
        _log_feed_gap(st, before, now, log)


#: Horas que se sigue avisando un hueco del feed del COEN: lo que el recolector del Perú vuelve atrás cada noche
#: (``peru_collector.COEN_BACK_HOURS``). Pasadas, ninguna copia normal lo puede llenar.
FEED_GAP_HOURS = 72


def _feed_gaps(st: dict, before: dict, now: datetime) -> list[dict]:
    """Los tramos que ninguna lectura cubrió: el nuevo (entre lo último que conocía la publicación anterior y lo más
    antiguo de esta) y los que ya estaban, hasta que una copia los cubra o pasen ``FEED_GAP_HOURS``. Con solo el nuevo,
    la corrida siguiente (minutos después, con la misma copia) cerraría el issue sin que nada se hubiera recuperado."""
    known = next(filter(None, map(before.get, ("newest", "latest", "lastKnown"))), None)
    if not st["ok"]:
        st["lastKnown"] = known  # una caída no trae «latest»: sin esto, el hueco que deja no se vería al volver
    gaps = [*(before.get("gaps") or [])]
    if st.get("oldest"):
        gaps = [{**g, "to": min(g["to"], st["oldest"])} for g in [*gaps, {"from": known or "", "to": st["oldest"]}]]
    return [g for g in gaps if "" < g["from"] < g["to"] and _hours_since(g["to"], now) <= FEED_GAP_HOURS]


def _log_feed_gap(st: dict, before: dict, now: datetime, log: EventLog) -> None:
    """``coen-feed-gap``: faltan publicaciones entre dos lecturas de un feed que solo guarda las últimas horas."""
    gaps = _feed_gaps(st, before, now)
    if not gaps:
        return
    st["gaps"] = gaps
    spans = "; ".join(f"entre {g['from']} y {g['to']}" for g in gaps)
    log.add("warning", f"news-{st['id']}", "fetch", "coen-feed-gap",
            f"{st['name']}: no se leyó ninguna publicación {spans}: lo que el COEN publicó en ese tramo "
            "no está en el sitio. El feed solo guarda las últimas horas y el recolector del Perú trae sus "
            "páginas anteriores (grupo coen-paginas de su index.json): ver si el equipo tiene el kit con ese grupo y si "
            "alguna página falló. ENSO_COEN_BACK_HOURS amplía cuánto vuelve atrás en una corrida a mano.")


def _coen_only_from_peru(plan: dict) -> bool:
    """El registro mide que los dos feeds del COEN no responden a Actions: sus páginas y PDF, del mismo portal,
    tampoco, y pedirlos solo gasta el tiempo de la corrida en esperas."""
    from . import documentos as DOC
    from . import news as N

    coen = [plan.get(f.url) for f in N.FEEDS if f.adapter in DOC.FOLLOW_ADAPTERS]
    return bool(coen) and all(c and "actions" not in c for c in coen)


def _log_coen_documents(stats: dict, known: int, max_tries: int, log: EventLog) -> None:
    """``coen-documents`` (lo leído en la corrida) y ``coen-documents-failed`` si falta más de lo que ya está leído de
    las publicaciones recientes (``known``), en esta corrida o en una anterior."""
    if stats["read"] or stats["failed"] or stats["waiting"]:
        log.add("info", "news", "fetch", "coen-documents",
                f"PDF del COEN: {stats['read']} leídos, {stats['failed']} sin leer (se reintentan hasta "
                f"{max_tries} veces), {stats['waiting']} recientes sin copia del Perú, "
                f"{stats['pending']} quedan para una próxima corrida o copia.")
    unread = stats["failed"] + stats["waiting"]
    if unread > max(3, known, stats["read"]):
        log.add("warning", "indeci-coen", "fetch", "coen-documents-failed",
                f"No se pudieron leer {unread} PDF del COEN y de los recientes hay {known} leídos "
                f"({stats['waiting']} porque el portal solo responde desde el Perú y el recolector no trajo su copia): los avisos quedan con los lugares de su "
                "titular o sin departamento, y sin vigencia no se hallan sus mapas del SENAMHI. "
                "Ver news/documentos.json.")


def _follow_quakes(feeds: list, previous: "PreviousPublication") -> list:
    """El PTWC recibe los sismos cuya amenaza ya se publicó: su mensaje final pasa el filtro aunque el sismo sea lejano."""
    from . import sourcefeed

    quakes = sourcefeed.open_quakes(previous.get("feed.json", carry=True))
    return [replace(f, follow=quakes) if f.id == sourcefeed.PTWC else f for f in feeds]


def acquire_news(fetcher, fixtures: Optional[Path], previous: PreviousPublication, log: EventLog,
                 now: datetime, raw_dir: Optional[Path], history_dir: Optional[Path] = None,
                 reader: Optional[set[str]] = None, history_absent: bool = False,
                 reader_state: Optional[Path] = None) -> Optional[dict]:
    """Feeds de noticias → histórico de solo anexar, CSV, estado de feeds y grupos.

    ``history_dir``: la copia del histórico bajada de data-archive (vacía si no se pudo bajar);
    ``history_absent``: data-archive no tiene copia (404). ``reader``: URL de feeds que robots.txt no
    permite y se leen como un lector de feeds (``registry.reader_urls``): como mucho una vez cada
    ``registry.READER_MIN_HOURS``; ``reader_state``: archivo donde se anota su última lectura buena."""
    from . import news as N
    from .fetch import FetchError
    from .geo import department_names

    by_url = {f.url: f for f in N.FEEDS}
    if fixtures is not None and not any(fixtures.glob("news-*.*")):
        return None
    if fixtures is not None:
        def fetch(url):
            f = by_url.get(url)  # p. ej. el listado de un servicio ArcGIS (``check_layer``): sin captura
            p = fixtures / f.fixture if f is not None else None
            return (200, p.read_bytes(), "", "") if p is not None and p.exists() else (None, b"", "", "sin captura")
    else:
        # Cliente propio para los feeds: menos espera y menos reintentos que para las
        # fuentes oficiales (son más de 160 y un medio caído no debe retrasar la publicación).
        from .fetch import Fetcher
        import httpx
        # Todas las copias (Perú y n8n), no solo la primera: gana la más reciente de la URL.
        # Cada pedido tiene además un tiempo total: el plazo de 20 s es por lectura y un servidor que manda el
        # feed de a pocos bytes retendría la recolección (y la publicación) hasta el límite del build.
        # robots.txt como en el cliente de las fuentes oficiales; los feeds que se leen como un lector de feeds no
        # lo consultan (decisión del 21 de octubre de 2026, ``registry.READER_MIN_HOURS``).
        news_fetcher = Fetcher(timeout=20.0, retries=2, polite_delay=1.0, relay=list(getattr(fetcher, "relays", [])),
                               plan=getattr(fetcher, "plan", None), max_seconds=NEWS_REQUEST_MAX_S,
                               robots=getattr(fetcher, "robots", None) is not None,
                               robots_known=getattr(fetcher, "robots_known", None))
        # Los feeds que se leen como un lector de feeds se piden una sola vez: sin reintento ante 429 o 5xx.
        reader_fetcher = Fetcher(timeout=20.0, retries=1, polite_delay=1.0, relay=list(getattr(fetcher, "relays", [])),
                                 plan=getattr(fetcher, "plan", None), max_seconds=NEWS_REQUEST_MAX_S)

        def fetch(url):
            if url in (reader or ()):
                skip = reader_fetcher.skip_reason(url)
                if skip:  # no se pide: no cuenta como pedido (ni en el estado ni en la publicación)
                    return None, b"", "", skip, {"requested": False}
                note_request(url)
            try:
                r = (reader_fetcher if url in (reader or ()) else news_fetcher).get([url], archive=False)
                return 200, r.body, r.content_type, "", {"channel": r.channel, "copyAt": r.archived_at or None,
                                                         "upstreamDown": r.upstream_down,
                                                         "directError": direct_error(r)}
            except FetchError as exc:
                last = exc.attempts[-1] if exc.attempts else {}
                return last.get("status"), b"", "", last.get("error") or f"HTTP {last.get('status')}"
            except httpx.HTTPError as exc:  # redirecciones infinitas, gzip roto, URL inválida…
                return None, b"", "", f"{type(exc).__name__}: {exc}"[:200]

    # Feeds cuyo robots.txt no permite pedirlos (el registro los deja sin canales): no se piden y
    # quedan en el estado como omitidos, no como caídos.
    plan = getattr(fetcher, "plan", None) or {}
    barred = {f.id for f in N.FEEDS if plan.get(f.url) == []}
    # Los que se leen como un lector de feeds se piden como mucho una vez cada READER_MIN_HOURS, haya
    # respondido o no (como un lector de feeds, que vuelve a la hora que le toca): entre dos pedidos queda el
    # estado del último. La hora sale de la publicación anterior y del estado que guarda cada corrida diaria
    # (--reader-state, en la caché de Actions), que sobrevive a una corrida que pidió los feeds y no llegó a
    # publicar; ese estado guarda también las notas de sus lecturas que ninguna publicación tiene todavía, que
    # se suman aquí (las que el histórico ya tenga no se repiten).
    import threading
    from .registry import READER_MIN_HOURS

    prev_feeds = previous.get("news/feeds.json", tries=3) or {}
    if not isinstance(prev_feeds, dict):
        prev_feeds = {}
    prev_status = {st.get("id"): st for st in prev_feeds.get("feeds") or [] if isinstance(st, dict)}
    state = previous.gone.reader(read_reader_state(reader_state))
    recent, restored = {}, []
    # El histórico publicado: las notas guardadas en el estado que ya están en él no hace falta guardarlas más.
    prev_text = previous.get_text("news/items.jsonl", tries=3) or ""
    published = {i.get("id") for i in N.read_jsonl(prev_text)} if reader and reader_state is not None else set()
    pending = {u: v for u, v in state.items() if u in (reader or ())}
    requested: set[str] = set()
    lock = threading.Lock()

    def note_request(url: str) -> None:
        """Anota el pedido en el estado antes de hacerlo: si la corrida se corta a mitad de la recolección (límite
        de tiempo, cancelación), el estado ya lo tiene y la siguiente no vuelve a pedir el feed antes de plazo."""
        with lock:
            requested.add(url)
            if reader_state is None:
                return
            entry = pending.get(url) or {}
            pending[url] = {"status": {**N._status(by_url[url], now, "pedido sin resultado anotado"), "httpStatus": None},
                            "items": entry.get("items") if isinstance(entry.get("items"), list) else []}
            write_reader_state(reader_state, pending)

    def unpublished(i) -> bool:
        return (isinstance(i, dict) and i.get("id") not in published
                and _hours_since(i.get("first_seen"), now) < READER_KEEP_DAYS * 24)

    answered: set[str] = set()

    def on_result(f, st, items, body) -> None:
        """Cada lectura de un feed «reader» se guarda en cuanto termina, no al final de la recolección: si la
        corrida se corta después, sus notas no se pierden. Queda su estado (con «httpStatus» aunque la lectura
        fallara después del pedido) y las notas de esta lectura, si fue buena, más las de lecturas anteriores que
        ninguna publicación tiene todavía (una corrida que no publicó, o varias seguidas)."""
        if reader_state is None or f.url not in (reader or ()):
            return
        with lock:
            if "httpStatus" not in st and f.url not in requested:
                return  # omitido (plazo, servidor caído): no se pidió
            entry = state.get(f.url) or {}
            old = entry.get("items") if isinstance(entry.get("items"), list) else []
            new = [i for i in items if i.get("feed") == f.id] if st.get("ok") else []
            ids = {i["id"] for i in new}
            pending[f.url] = {"status": st if "httpStatus" in st else {**st, "httpStatus": None},
                              "items": new + [i for i in old if unpublished(i) and i.get("id") not in ids]}
            answered.add(f.url)
            write_reader_state(reader_state, pending)

    def asked(st) -> bool:
        """Un pedido que se hizo (respondiera o no) hace menos del plazo. ``checkedAt`` es la hora de inicio de
        su corrida y los feeds se piden después de las fuentes oficiales: el margen cubre el límite de 26 min
        del paso del pipeline, para que dos pedidos nunca queden a menos de READER_MIN_HOURS."""
        return (isinstance(st, dict) and "httpStatus" in st and st.get("skipped") in (None, "reader-unknown")
                and 0 <= _hours_since(st.get("checkedAt"), now) < READER_MIN_HOURS + READER_SLACK_HOURS)

    for f in N.FEEDS:
        if f.url not in (reader or ()) or f.id in barred:
            continue
        kept = state.get(f.url) or {}
        restored += [i for i in kept.get("items") or [] if isinstance(i, dict)
                     and isinstance(i.get("id"), str) and i.get("feed") == f.id and i.get("link")]
        seen = [st for st in (prev_status.get(f.id), kept.get("status")) if asked(st)]
        if seen:
            recent[f.id] = {**max(seen, key=lambda st: str(st.get("checkedAt"))), "carried": True}
    # Sin estado guardado (la caché no se pudo leer) no se sabe cuándo se pidieron por última vez: la publicación
    # anterior no los muestra si el sitio no respondió, ni si una corrida posterior los pidió y no llegó a publicar
    # (toda corrida de main que los trata deja estado, así que un estado vacío es una caché que no se leyó). No se
    # piden en esta corrida, en lugar de arriesgar un segundo pedido antes de plazo, y esta corrida cuenta como su
    # pedido (en el estado y en la publicación): las siguientes esperan READER_MIN_HOURS desde ahora, que es
    # después de cualquier pedido anterior. Los que la publicación anterior muestra pedidos hace menos del plazo
    # siguen con esa lectura. Una primera publicación no tiene feeds.json (404): ahí sí se piden.
    unknown: dict[str, dict] = {}
    site = previous.state.get("news/feeds.json")
    if reader and reader_state is not None and not state and site in ("ok", "unreachable"):
        why = "el sitio no respondió" if site == "unreachable" else "una corrida que no publicó pudo haberlos pedido"
        unknown = {f.id: {**N._status(f, now, f"no se pidió: sin estado guardado no se sabía cuándo se pidió por última "
                                                 f"vez ({why}); se pide {READER_MIN_HOURS} h después de esta corrida"),
                          "httpStatus": None, "skipped": "reader-unknown"}
                   for f in N.FEEDS if f.url in reader and f.id not in barred and f.id not in recent}
        if unknown:
            log.add("warning", "news", "fetch", "feeds-reader-unknown",
                    f"{len(unknown)} feeds que se leen una vez al día no se piden: no hay estado guardado (la caché de "
                    f"Actions no se leyó) y la publicación anterior no basta ({why}), así que no se sabe cuándo se "
                    f"pidieron por última vez. Se piden {READER_MIN_HOURS} h después de esta corrida.")
            pending.update({N.FEED_BY_ID[fid].url: {"status": st, "items": []} for fid, st in unknown.items()})
            write_reader_state(reader_state, pending)
    asked = _follow_quakes([f for f in N.FEEDS if f.id not in barred | set(recent) | set(unknown)], previous)
    try:
        found, status, raw = N.collect(fetch, now, feeds=asked,
                                       deadline=None if fixtures is not None else NEWS_DEADLINE_S, on_result=on_result,
                                       copy=getattr(fetcher, "copy", None), gone=previous.gone)
    finally:
        if fixtures is None:
            news_fetcher.close()
            reader_fetcher.close()
    # Un feed «reader» que se pidió cuenta como pedido también en la publicación, aunque su lectura fallara
    # después: el plazo no depende solo de la caché de Actions.
    for st in status:
        if st.get("url") in requested and "httpStatus" not in st:
            st["httpStatus"] = None
    rios.hereda_lista(status, prev_feeds)
    if reader and reader_state is not None:
        keep = {u: v for u, v in state.items() if u in reader}
        for f in N.FEEDS:
            if f.url not in reader:
                continue
            entry = keep.get(f.url) or {}
            before = entry.get("status") if isinstance(entry.get("status"), dict) else {}
            items = entry.get("items") if isinstance(entry.get("items"), list) else []
            if f.url in answered or f.id in unknown:
                keep[f.url] = pending[f.url]  # pedido en esta corrida: lo que se guardó al terminar su lectura
            elif f.id in recent and before.get("checkedAt") != recent[f.id].get("checkedAt"):
                # Pedido que se arrastra de la publicación anterior: se anota con su hora, para que el estado no
                # dependa de que esa publicación se pueda leer.
                keep[f.url] = {"status": {k: v for k, v in recent[f.id].items() if k != "carried"},
                               "items": [i for i in items if unpublished(i)]}
        write_reader_state(reader_state, keep)
    if barred or recent or unknown:
        by_id = {st["id"]: st for st in status}
        by_id.update({f.id: {**N._status(f, now, "omitido: su robots.txt no permite pedir este feed"), "skipped": "robots"}
                      for f in N.FEEDS if f.id in barred})
        by_id.update(unknown)
        by_id.update(recent)
        status = [by_id[f.id] for f in N.FEEDS]
    if barred:
        log.add("info", "news", "fetch", "feeds-robots",
                f"{len(barred)} feeds no se piden porque su robots.txt no lo permite (registro de fuentes).")
    asked_reader = sum(1 for f in N.FEEDS if f.url in (reader or ()) and f.id not in set(recent) | barred | set(unknown))
    if reader and (recent or asked_reader):
        log.add("info", "news", "fetch", "feeds-reader",
                f"Feeds que su robots.txt no permite, leídos como un lector de feeds (una vez cada {READER_MIN_HOURS} h): "
                f"{asked_reader} pedidos en esta corrida, {len(recent)} con la lectura anterior.")

    # Histórico. «complete»: lo que se publica es el histórico entero, y solo entonces reemplaza la copia
    # de data-archive. Un sitio caído (5xx, sin respuesta) no es una primera publicación (404).
    items_state = previous.state.get("news/items.jsonl", "missing")
    # Por qué no se pudo leer: el sitio no respondió, o una de sus partes faltaba o no coincidía con el índice.
    unread = previous.problems.get("news/items.jsonl") or "el sitio no respondió"
    feeds_state = previous.state.get("news/feeds.json", "missing")
    had = (prev_feeds.get("history") or {}).get("items")
    # «restarted»: una corrida anterior publicó un histórico incompleto. Si feeds.json no se pudo leer no
    # se sabe, y se supone que sí: completarlo con la copia no cambia nada si no faltaba nada.
    restarted = bool((prev_feeds.get("history") or {}).get("restarted")) or feeds_state == "unreachable"
    backup_text = previous.gone.jsonl(read_history_backup(history_dir)) if history_dir is not None else ""
    backup = "ok" if backup_text else ("absent" if history_absent else ("unavailable" if history_dir is not None else None))
    was = f" ({had} notas)" if had else ""
    complete = True
    if items_state == "ok":
        if backup == "ok":
            # Se le agregan al final (sin reordenar: el archivo es de solo anexar) las notas de la copia que no
            # tenga: las de una corrida que no llegó a publicar (despliegue fallido) o de un histórico rehecho.
            known = {i["id"] for i in N.read_jsonl(prev_text)}
            back = [i for i in N.read_jsonl(backup_text) if i.get("id") not in known]
            if prev_text and not prev_text.endswith("\n"):
                prev_text += "\n"
            prev_text += "".join(json.dumps(i, ensure_ascii=False, separators=(",", ":")) + "\n" for i in back)
            if back or (prev_feeds.get("history") or {}).get("restarted"):
                log.add("warning", "news", "fetch", "news-history-restored",
                        f"Se completó el histórico de noticias con {len(back)} notas de la copia de data-archive "
                        "que la publicación anterior no tenía (una corrida que no llegó a publicar, o que no pudo "
                        "leer el histórico entero).")
        elif restarted and backup == "absent":
            log.add("warning", "news", "fetch", "news-history-restored",
                    "Una corrida anterior no pudo leer el histórico de noticias entero y data-archive no tiene copia "
                    "con qué completarlo: queda como está.")
        elif restarted:
            complete = False  # la copia existe o no se sabe, y no se pudo leer: se intenta en la próxima
            copy = "no se pudo bajar" if backup == "unavailable" else "no se indicó"
            log.add("error", "news", "fetch", "news-history-missing",
                    (f"El histórico de noticias publicado sigue incompleto («restarted»){was} y {copy} la copia de "
                     "data-archive con qué completarlo: se intenta en la próxima corrida.")
                    if (prev_feeds.get("history") or {}).get("restarted") else
                    (f"No se pudo leer news/feeds.json de la publicación anterior y {copy} la copia de data-archive: "
                     "no se puede comprobar que el histórico esté entero. Se marca «restarted» y se comprueba en la "
                     "próxima corrida."))
    elif backup == "ok":
        prev_text = backup_text
        log.add("warning", "news", "fetch", "news-history-missing",
                f"No se pudo leer el histórico de noticias de la publicación anterior{was} "
                f"({'no existe' if items_state == 'missing' else unread}); se rehízo con la copia "
                f"de la rama data-archive ({prev_text.count(chr(10))} notas).")
    elif items_state == "missing" and not had and feeds_state != "unreachable" and backup in ("absent", None):
        pass  # primera publicación: no hay histórico en ninguna parte
    else:
        complete = False
        why = "no existe en el sitio" if items_state == "missing" else unread
        copy = {"absent": "data-archive no tiene copia", "unavailable": "no se pudo bajar la copia de data-archive",
                None: "no se indicó la copia de data-archive"}[backup]
        log.add("error", "news", "fetch", "news-history-missing",
                f"No se pudo leer el histórico de noticias de la publicación anterior{was} ({why}) y {copy}: se "
                "publica solo con las notas de hoy, marcado «restarted», y se completa en cuanto se lea la copia.")
    history = N.read_jsonl(prev_text)
    repeated: list[dict] = []
    added = N.new_lines(history, found + restored, skipped=repeated)
    revised = [i for i in added if i.get("revises")]
    if repeated or revised:
        _log_same_story(repeated, revised, log)
    live_ids = {i["id"] for i in found}
    back_from_state = sum(1 for i in added if i["id"] not in live_ids)
    if back_from_state:
        log.add("info", "news", "fetch", "news-reader-restored",
                f"{back_from_state} notas de feeds leídos una vez al día se tomaron de su última lectura (una corrida "
                "que los leyó y no llegó a publicar).")
    if prev_text and not prev_text.endswith("\n"):
        prev_text += "\n"
    jsonl = prev_text + "".join(json.dumps(i, ensure_ascii=False, separators=(",", ":")) + "\n" for i in added)
    items = history + added
    N.todays_texts(items, found)
    # Del aviso a su documento: el PDF que enlaza cada publicación del COEN dice los departamentos, provincias o
    # distritos expuestos, la vigencia y el texto del aviso (``documentos``). Lo leído se publica y la corrida
    # siguiente no lo vuelve a pedir; se aplica en memoria, también a notas que el histórico ya tenía.
    from . import documentos as DOC
    doc_cache = DOC.load_cache(previous.get("news/documentos.json", tries=3) or {})
    if fixtures is None:
        from .fetch import Fetcher as _Fetcher
        # La regla de robots.txt del fetcher diario: el COEN es una entidad pública del Perú (Ley 27806), así que
        # un «Disallow» no lo detiene pero su Crawl-delay sí se respeta; además, un pedido por segundo y a lo más
        # ``DOC.MAX_PER_RUN`` publicaciones por corrida.
        doc_fetcher = _Fetcher(timeout=30.0, retries=1, polite_delay=1.0, plan=getattr(fetcher, "plan", None),
                               max_seconds=NEWS_REQUEST_MAX_S, robots=getattr(fetcher, "robots", None) is not None,
                               robots_known=getattr(fetcher, "robots_known", None),
                               relay=list(getattr(fetcher, "relays", [])))
        peru_only = _coen_only_from_peru(doc_fetcher.plan)

        def fetch_doc(url):
            try:
                # Una publicación del COEN no cambia: la copia del Perú vale igual que el portal, y no hay que pedirla.
                r = doc_fetcher.copy(url)
                if r is None and peru_only:
                    return None, b"", "", f"{DOC.NO_COPY}: el portal del INDECI no responde fuera del Perú"
                r = r or doc_fetcher.get([url], archive=False)
                return 200, r.body, r.content_type, ""
            except FetchError as exc:
                last = exc.attempts[-1] if exc.attempts else {}
                return last.get("status"), b"", "", last.get("error") or f"HTTP {last.get('status')}"
            except Exception as exc:  # noqa: BLE001 — redirecciones infinitas, URL inválida…
                return None, b"", "", f"{type(exc).__name__}: {exc}"[:200]

        try:
            doc_stats = DOC.follow(items, fetch_doc, doc_cache, N.FEED_BY_ID, now)
        finally:
            doc_fetcher.close()
        _log_coen_documents(doc_stats, DOC.recent_read(items, doc_cache, N.FEED_BY_ID, now), DOC.MAX_TRIES, log)
    DOC.apply(items, doc_cache)

    # Todo el histórico se ubica de nuevo y recibe las correcciones de la consola (el JSONL queda como se guardó).
    from . import geo_overrides as GO
    ov_fixture = fixtures / "geo-overrides.json" if fixtures is not None else None
    if ov_fixture is not None:
        overrides = GO.valid_overrides(json.loads(ov_fixture.read_text(encoding="utf-8"))) if ov_fixture.exists() else []
        ov_source = "fixture" if overrides else "ninguna"
    else:
        overrides, ov_source = GO.fetch_overrides(getattr(fetcher, "client", None), previous, log)
    overrides = previous.gone.fixes(overrides, items)  # solo traen el id, que sale del enlace y el titular
    geo_quality = GO.apply_all(items, overrides, N.FEED_BY_ID, log=log, now=now)
    geo_quality["overridesSource"] = ov_source
    if geo_quality["overrides"]["rejected"]:
        log.add("warning", "geo", "parse", "overrides-rejected",
                f"{geo_quality['overrides']['rejected']} correcciones de lugar no se pudieron aplicar (códigos inválidos).")

    for st in status:
        if st.get("skipped"):
            continue
        _feed_status_events(st, N.FEED_BY_ID.get(st.get("id")), prev_status.get(st.get("id")) or {}, now, log)
    active = sum(1 for st in status if st["active"])
    asked = sum(1 for st in status if not st.get("skipped"))
    if active < asked / 2:
        log.add("warning", "news", "fetch", "news-degraded",
                f"Solo {active} de {asked} feeds de noticias están activos.")

    if raw_dir is not None and fixtures is None:
        day = now.date().isoformat()
        for fid, body in raw.items():
            d = raw_dir / f"news-{fid}"
            d.mkdir(parents=True, exist_ok=True)
            sha = hashlib.sha256(body).hexdigest()[:12]
            ext = N.FEED_BY_ID[fid].fixture.rsplit(".", 1)[-1] if fid in N.FEED_BY_ID else "xml"
            if not any(p.stem.endswith(f"-{sha}") for p in d.iterdir()):
                (d / f"{day}-{sha}.{ext}").write_bytes(body)
        if added:
            (raw_dir / "news").mkdir(parents=True, exist_ok=True)
            with open(raw_dir / "news" / f"{day}.jsonl", "a", encoding="utf-8") as fh:
                fh.write("".join(json.dumps(i, ensure_ascii=False) + "\n" for i in added))
        # El job «archive» lo une a la copia de data-archive (tools/merge_history.py): la copia nunca pierde
        # notas, aunque este histórico esté incompleto («restarted») o le falten las de la copia.
        (raw_dir / "news").mkdir(parents=True, exist_ok=True)
        with gzip.open(raw_dir / "news" / "items.jsonl.gz", "wt", encoding="utf-8", compresslevel=9) as fh:
            fh.write(jsonl)

    listed = GO.console_items(items, now, N.FEED_BY_ID)
    return {
        "jsonl": jsonl, "csv": N.to_csv(items), "items": items, "raw": raw,
        "documents": DOC.dump_cache(doc_cache, now),
        "live": {i["id"]: i["feed"] for i in found},
        "feeds": {"feeds": status, "history": {"items": len(items), "added": len(added),
                                               "since": min((i["first_seen"] for i in items), default=None),
                                               **({"restarted": True} if not complete else {})}},
        "clusters": {"days": 14, "clusters": N.cluster(items, now, current=found + restored), "departmentNames": department_names(),
                     "declaraciones": declaraciones(N.vigentes(items, found + restored), now)},
        "geo": {"items": {"generatedAt": now.isoformat(timespec="seconds"), "items": listed},
                "official": GO.official_ids(items, now, N.FEED_BY_ID), "overrides": {"source": ov_source, "overrides": overrides},
                "quality": geo_quality, "ubigeo": GO.console_gazetteer()},
    }


def archive_escenario(aw: "archive.Writer", doc: dict, prev_bytes=None) -> dict:
    """Publica en el archivo del sitio el ZIP del CENEPRED del que salió el escenario (``doc["archive"]``); si hoy
    no se bajó (escenario conservado), la copia de la publicación anterior, si sigue publicada."""
    from .cenepred_escenario import SOURCE

    doc = dict(doc)
    raw = doc.pop("_raw", None)
    rel = doc.pop("archive", None)
    if raw:
        rel = aw.add(archive.source_path(SOURCE, raw, "application/zip", doc.get("table", "")), raw, source=SOURCE,
                     url=doc.get("table"), retrievedAt=doc.get("retrievedAt"), channel=doc.get("channel"))
    elif rel and prev_bytes and archive._is_archive_path(rel):
        body = prev_bytes(rel)
        rel = aw.add(rel, body, source=SOURCE, url=doc.get("table"), retrievedAt=doc.get("retrievedAt"),
                     channel=doc.get("channel"), carried=True) if body else None
    else:
        rel = None
    if rel:
        doc["archive"] = rel
    return doc


def _levels_origin(table) -> tuple[str, str, str]:
    """URL, tipo y canal de la copia de la tabla de avisos: su API (directa) o su página (copia del Perú)."""
    from .senamhi_api import origin
    from .senamhi_avisos import URL

    api = origin(table)
    return (api[0], "application/json", api[1]) if api else (URL, "text/html", "relay-peru")


def _link_table_copy(it: dict, rel: str) -> None:
    """Enlaza un aviso a la copia ``rel`` de la tabla del SENAMHI: desde su nivel y, si se leyó de ella y de ninguna otra
    parte (``sourcefeed.DIRECT``), como su copia archivada, porque no tiene página en el archivo de noticias."""
    from .sourcefeed import DIRECT

    if it.get("fromMaps"):  # la copia de la lista no lo trae
        return
    sev = it.get("severity") or {}
    if it.get("aviso") and sev.get("basisUrl"):
        sev["basisArchive"] = rel
    if it.get("source") == DIRECT:
        it["archive"] = rel


def archive_levels(aw: "archive.Writer", feed: dict, table) -> Optional[str]:
    """Publica en el archivo del sitio la copia de la tabla de avisos del SENAMHI de la que salió el nivel de
    los avisos, y la enlaza desde cada nivel (``severity.basisArchive``) y desde el pie del mapa
    (``levelsFrom.archive``): la tabla solo responde desde el Perú, así que su copia es la única que casi todos
    pueden abrir. Desde su API (``senamhi_api``), la respuesta JSON. Devuelve la ruta de la copia."""

    group = next((g for g in feed.get("groups", []) if g["id"] == "alertas"), None)
    if table is None or not getattr(table, "body", b"") or not group or not group.get("levelsFrom"):
        return None
    url, ctype, channel = _levels_origin(table)
    rel = aw.add(archive.source_path("senamhi-avisos", table.body, ctype, url), table.body,
                 source="senamhi-avisos", url=url, retrievedAt=table.copy_at, channel=channel)
    if not rel:
        return None
    group["levelsFrom"]["archive"] = rel
    for it in group["items"]:
        _link_table_copy(it, rel)
    return rel


def load_relay(relay_dir: Path, log: EventLog, plan: Optional[dict[str, list[str]]] = None):
    """Abre las copias del recolector del Perú y registra si faltan o están viejas.

    ``plan`` (canales por URL del registro) sirve para decir cuántas URL solo se obtienen desde el Perú."""
    from .fetch import Relay, _age_hours, read_heartbeat

    only_peru = sorted(u for u, ch in (plan or {}).items() if ch == ["peru-server"])
    hosts = sorted({re.sub(r"^https?://(www\.)?([^/]+).*", r"\2", u) for u in only_peru})
    lost = (f" {len(only_peru)} URL del registro solo responden desde el Perú ({', '.join(hosts[:6])}"
            f"{'…' if len(hosts) > 6 else ''}); sin ese recolector solo quedan sus réplicas y el Internet Archive." if only_peru else
            " SENAMHI, ANA, IMARPE y el portal del ENFEN se leen solo por réplicas y archivo.")

    def sources_down(hb: dict, last_copy: str) -> None:
        log.add("warning", "relay-peru", "fetch", "relay-sources-down",
                f"El recolector del Perú funciona (último intento {hb.get('at')}), pero ninguna fuente peruana "
                f"le respondió ({hb.get('reachable')}): son SENAMHI, ANA, IMARPE o el ENFEN, no el equipo. "
                f"{last_copy}")

    if not relay_dir.exists():
        # El flujo pasa la carpeta aunque falte: o la rama no existe o no se pudo bajar (su aviso dice cuál).
        log.add("warning", "relay-peru", "fetch", "relay-missing",
                "No hay copias de la rama data-peru en esta corrida: o la rama no existe (el recolector del Perú "
                "todavía no subió ninguna, docs/servidor-peru.md) o no se pudo bajar (ver el aviso del paso "
                f"«Fetch the Peru relay copies»).{lost}")
        return None
    try:
        relay = Relay(relay_dir)
    except (OSError, ValueError, KeyError) as exc:
        hb = read_heartbeat(relay_dir)
        if hb.get("result") == "sin-fuentes" and _age_hours(hb.get("at")) <= RELAY_STALE_HOURS:
            sources_down(hb, "Todavía no hay ninguna copia buena.")
        else:
            log.add("warning", "relay-peru", "fetch", "relay-missing",
                    f"No hay copias del recolector del Perú en {relay_dir.name} ({type(exc).__name__}: {exc}).{lost}")
        return None
    age = relay.age_hours
    # El latido se sube en cada corrida, aunque ninguna fuente responda: si es
    # reciente, el equipo funciona y son las fuentes las que no responden.
    hb = relay.heartbeat
    hb_age = _age_hours(hb.get("at")) if hb else float("inf")
    if age > RELAY_STALE_HOURS and hb.get("result") == "sin-fuentes" and hb_age <= RELAY_STALE_HOURS:
        sources_down(hb, f"Se usa la última copia buena, del {relay.collected_at} (hace {age:.0f} h).")
    elif age > RELAY_STALE_HOURS:
        beat = f" (último latido: {hb['at']})" if hb.get("at") else ""
        log.add("warning", "relay-peru", "fetch", "relay-stale",
                f"La última recolección desde el Perú es del {relay.collected_at} (hace {age:.0f} h); "
                f"revisar el recolector en el equipo del Perú{beat}.")
    else:
        log.add("info", "relay-peru", "fetch", "relay-ok",
                f"Recolección desde el Perú del {relay.collected_at}: {relay.summary}.")
    # Una meta que esta noche no se bajó pero cuyo PDF sigue en la copia (arrastrado de una noche anterior) no
    # falta: el documento llega igual.
    kept = {e.get("goal") for es in getattr(relay, "_by_url", {}).values() for e in es
            if e.get("goal") and e.get("detected") == "pdf" and e.get("file")}
    missed = [g for g, ok in relay.goals.items() if not ok and g not in kept]
    if missed and age <= RELAY_STALE_HOURS:
        # Una recolección «ok» con un 4/8 en enfen-docs puede haber perdido justo el documento que falta aquí.
        log.add("warning", "relay-peru", "fetch", "relay-goal-missed",
                f"La recolección desde el Perú del {relay.collected_at} no guardó el PDF de: "
                f"{', '.join(_goal_why(g, relay.goal_detail.get(g)) for g in missed)}; "
                "revisar su registro en el equipo del Perú.")
    # El recolector anota cuándo vence su token: avisar antes de que deje de subir.
    collector = (hb.get("collector") if hb_age < age else None) or relay.collector
    _warn_token_expiring(log, "relay-peru", "del recolector del Perú", collector,
                         "crear uno nuevo y ejecutar INSTALAR en ese equipo con el token nuevo (docs/servidor-peru.md).")
    # Un kit viejo no baja lo que el sitio ahora espera (documentos, capas) y no lo diría: la versión manda.
    try:
        contract = int(collector.get("contract") or 0)
    except (TypeError, ValueError):
        contract = 0
    if contract < MIN_COLLECTOR_CONTRACT:
        log.add("warning", "relay-peru", "fetch", "relay-kit-outdated",
                "El recolector del Perú usa un kit anterior al que "
                f"necesita el sitio (versión {collector.get('kit') or 'sin número'}, contrato {contract}; hace falta "
                f"{MIN_COLLECTOR_CONTRACT}): ejecutar otras-acciones/ACTUALIZAR en ese equipo (docs/servidor-peru.md, "
                "«Mantenimiento»).")
    _warn_sinadef(log, relay_dir, contract, age)
    _warn_desvios(log, relay_dir, contract, age, plan)
    return relay


def _warn_sinadef(log: EventLog, relay_dir: Path, contract: int, age: float) -> None:
    """``relay-sinadef-missing``: el equipo del Perú sube su copia, pero hace más de un día que no cuenta las muertes. Es la única
    fuente que se analiza allá: si el Minsa cambia el archivo, solo se arregla con un kit nuevo. De un kit que no sabe contarlas o
    de una copia que es toda vieja ya avisan otros códigos."""
    from . import sinadef
    from .fetch import _age_hours

    if contract < MIN_COLLECTOR_CONTRACT or age > RELAY_STALE_HOURS:
        return
    entries = json.loads((relay_dir / "index.json").read_text(encoding="utf-8")).get("entries") or []
    e = next((e for e in entries if e.get("url") == sinadef.TOTALES), {})
    counted = e.get("fetched_at") if e.get("file") else None
    if _age_hours(counted) > RELAY_STALE_HOURS:
        log.add("warning", "relay-peru", "fetch", "relay-sinadef-missing",
                f"El recolector del Perú sube su copia, pero no la cuenta de las muertes del SINADEF (última: {counted or 'ninguna'}): "
                f"{sinadef.motivo(e)}.")


def _warn_desvios(log: EventLog, relay_dir: Path, contract: int, age: float, plan: Optional[dict[str, list[str]]]) -> None:
    """``relay-desvios-missing``: el equipo del Perú sube su copia, pero hace más de un día que no lee, o solo lee a medias, el desvío que
    Provías escribe para cada vía cortada. Si el registro ya no trae la lista del mapa, el recolector no lo lee a propósito."""
    if contract < DESVIOS_CONTRACT or age > RELAY_STALE_HOURS:
        return
    from .desvios_escritos import PROVIAS

    why = "" if plan is not None and not plan.get(PROVIAS) else _por_que_sin_desvios(relay_dir)
    if why:
        log.add("warning", "relay-peru", "fetch", "relay-desvios-missing",
                f"El recolector del Perú sube su copia, pero el desvío que Provías escribe para cada vía cortada {why}.")


def _por_que_sin_desvios(relay_dir: Path) -> str:
    """Qué le falta al resumen de los desvíos. Da el motivo y nunca el texto de Provías, que se publicaría en una incidencia."""
    from . import desvios_escritos as D
    from .fetch import Relay, _age_hours

    entries = json.loads((relay_dir / "index.json").read_text(encoding="utf-8")).get("entries") or []
    e = next((e for e in entries if e.get("url") == D.RESUMEN), {})
    leido = e.get("fetched_at") if Relay.FILE_RE.match(str(e.get("file") or "")) else None
    if _age_hours(leido) > RELAY_STALE_HOURS:
        return f"no lo lee (última lectura: {leido or 'ninguna'}): {D.motivo(e)}"
    try:
        body = (relay_dir / e["file"]).read_bytes()
    except OSError:
        body = b""
    falta = D.problema(body, datetime.now(timezone.utc), RELAY_STALE_HOURS)
    return falta and f"lo lee a medias: {falta}"


def _goal_why(goal: str, detail) -> str:
    """«informe técnico (challenge, HTTP 403, enfen.imarpe.gob.pe)»: lo que el recolector anotó del último intento,
    para que la incidencia distinga una verificación antirobots de un plazo vencido o un robots.txt."""
    d = detail if isinstance(detail, dict) else {}
    why = [str(d["class"])] if d.get("class") else []
    if isinstance(d.get("status"), int):
        why.append(f"HTTP {d['status']}")
    why += [str(d[k])[:80] for k in ("skipped", "error") if d.get(k)]
    host = re.sub(r"^https?://(www\.)?([^/]+).*", r"\2", str(d.get("url") or ""))
    if host:
        why.append(host)
    return f"{goal} ({', '.join(why)})" if why else goal


def _warn_token_expiring(log: EventLog, source: str, who: str, collector: dict, fix: str) -> None:
    """``relay-token-expiring`` cuando el token de GitHub que anota el recolector (``token_expires_at``) vence
    en menos de ``RELAY_TOKEN_WARN_DAYS`` días: después de esa fecha el recolector ya no puede subir copias."""
    expires = str((collector or {}).get("token_expires_at") or "")
    try:
        left = (datetime.fromisoformat(expires) - datetime.now(timezone.utc)).total_seconds() / 86400
    except (TypeError, ValueError):  # vacío, ilegible o sin zona horaria
        return
    if left < RELAY_TOKEN_WARN_DAYS:
        log.add("warning", source, "fetch", "relay-token-expiring",
                f"El token de GitHub {who} vence el {expires[:10]} (en {max(left, 0):.0f} días): {fix}")


def load_manual_relay(manual_dir: Path, log: EventLog, absent: bool = False):
    """Documentos subidos a mano en la consola (rama ``data-manual``, ``enso.manual``). Que la rama no exista
    (``absent``) es lo normal: solo se crea la primera vez que alguien sube un documento. Si existe y no llegó su
    copia, las subidas no se leen en esta corrida: queda la incidencia ``manual-unreadable``."""
    from .fetch import Relay

    if not (manual_dir / "index.json").exists():
        if not absent:
            log.add("warning", "manual", "fetch", "manual-unreadable",
                    "No se pudo bajar la rama data-manual: los documentos subidos a mano se leerán en la próxima "
                    "corrida.")
        return None
    try:
        relay = Relay(manual_dir, max_age_hours=manual.MAX_AGE_DAYS * 24)
    except (OSError, ValueError, KeyError) as exc:
        log.add("warning", "manual", "fetch", "manual-unreadable",
                f"No se pudo leer la rama data-manual ({type(exc).__name__}: {exc}); los documentos subidos a mano "
                "no se usan en esta corrida.")
        return None
    log.add("info", "manual", "fetch", "manual-ok", f"Documentos subidos a mano: último del {relay.collected_at}.")
    return relay


def load_n8n_relay(n8n_dir: Path, log: EventLog):
    """Copias del flujo de n8n (rama ``data-n8n``): un segundo canal fuera de
    GitHub Actions para las fuentes que no están geobloqueadas."""
    from .fetch import Relay, _age_hours, read_heartbeat

    if not n8n_dir.exists():
        log.add("warning", "relay-n8n", "fetch", "relay-n8n-missing",
                "No hay copias de la rama data-n8n en esta corrida: o la rama no existe (el flujo «ENSO · Recolector "
                "n8n» no subió ninguna, docs/n8n.md) o no se pudo bajar (ver el aviso del paso «Fetch the n8n relay "
                "copies»). Si GitHub Actions no alcanza una fuente, no hay segundo canal.")
        return None
    hb = read_heartbeat(n8n_dir)
    hb_fresh = bool(hb) and _age_hours(hb.get("at")) <= RELAY_STALE_HOURS
    try:
        relay = Relay(n8n_dir, max_age_hours=RELAY_STALE_HOURS * 2)
    except (OSError, ValueError, KeyError) as exc:
        log.add("warning", "relay-n8n", "fetch", "relay-n8n-missing",
                f"No hay copias de n8n en {n8n_dir.name} ({type(exc).__name__}: {exc}).")
        return None
    if hb_fresh and hb.get("result") == "sin-fuentes":
        # n8n corrió (el latido es de hoy) pero ninguna fuente le respondió: no es n8n, son las fuentes o su red.
        log.add("warning", "relay-n8n", "fetch", "relay-n8n-sources-down",
                f"n8n corrió el {hb.get('at')}, pero ninguna fuente le respondió ({hb.get('reachable')}); solo quedan "
                f"copias anteriores de hasta {RELAY_STALE_HOURS * 2} h.")
    elif relay.age_hours > RELAY_STALE_HOURS:
        log.add("warning", "relay-n8n", "fetch", "relay-n8n-stale",
                f"La última corrida de n8n es del {relay.collected_at} (hace {relay.age_hours:.0f} h); "
                "revisar el flujo «ENSO · Recolector n8n» en n8n.")
    else:
        log.add("info", "relay-n8n", "fetch", "relay-n8n-ok",
                f"Copias de n8n del {relay.collected_at}: {relay.summary}.")
    # Igual que el del Perú: el flujo anota el vencimiento de su credencial de GitHub (preparar.js).
    collector = (hb.get("collector") if hb_fresh else None) or relay.collector
    _warn_token_expiring(log, "relay-n8n", "de la credencial de n8n", collector,
                         "crear otro token y actualizar la credencial «GitHub ENSO (n8n)» (docs/n8n.md, pasos 2 y 3).")
    return relay


def _log_parser_warnings(log: EventLog, source_id: str, warnings: list[str]) -> None:
    """Avisos de un parser. Un valor récord conservado (``feeds.BEYOND_RECORD``) no es un valor descartado: tiene su
    propio código, para que la incidencia diga «comprobar con otra fuente» y no «se descartó»."""
    for w in warnings:
        if BEYOND_RECORD in w:
            log.add("warning", source_id, "validate", "value-beyond-record", w)
        elif STEP_BEYOND in w:
            log.add("warning", source_id, "validate", "step-beyond-record", w)
        elif ZERO_FILL in w:
            log.add("warning", source_id, "validate", "zero-fill", w)
        else:
            log.add("warning", source_id, "validate", "implausible-value", w)


def _fixture_date(fixtures: Path) -> Optional[date]:
    idx = fixtures / "index.json"
    if idx.exists():
        ts = json.loads(idx.read_text(encoding="utf-8")).get("captured_at", "")
        if ts:
            return date.fromisoformat(ts[:10])
    return None


def main(argv: Optional[list[str]] = None) -> int:
    from . import registry

    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--out", default=str(REPO / "public" / "data"))
    ap.add_argument("--previous", default=LIVE_DATA, help="URL o carpeta de la publicación anterior ('' para ninguna)")
    ap.add_argument("--fixtures", default=None, help="Leer respuestas capturadas en lugar de la red")
    ap.add_argument("--offline", action="store_true")
    ap.add_argument("--only", nargs="*")
    ap.add_argument("--raw-dir", default=None, help="Carpeta donde archivar las respuestas originales nuevas")
    ap.add_argument("--relay-dir", default=None, help="Copia de la rama data-peru (recolector del Perú)")
    ap.add_argument("--n8n-dir", default=None, help="Copia de la rama data-n8n (flujo de n8n)")
    ap.add_argument("--manual-dir", default=None, help="Copia de la rama data-manual (documentos subidos en la consola)")
    ap.add_argument("--manual-absent", action="store_true", help="La rama data-manual todavía no existe (es lo normal)")
    ap.add_argument("--history-dir", default=None,
                    help="Copia del histórico de noticias de la rama data-archive (sources/news/items.jsonl.gz y "
                         "las notas de cada día), para rehacerlo si la publicación anterior no lo trae")
    ap.add_argument("--history-absent", action="store_true",
                    help="data-archive no tiene copia del histórico (respondió 404): no es una falla de descarga")
    ap.add_argument("--reader-state", default=None,
                    help="Archivo donde se anota la última lectura buena (y sus notas) de cada feed que robots.txt "
                         "no permite y se lee como un lector de feeds; el flujo diario lo guarda en la caché de "
                         "Actions. Sin él, esos feeds no se piden")
    ap.add_argument("--fail-on", default="critical", choices=["error", "critical", "never"])
    args = ap.parse_args(argv)
    out = Path(args.out).resolve()
    live = not (args.fixtures or args.offline)
    plan = registry.url_channels() if live else None
    reader = registry.reader_urls() if live else None
    if live and not args.reader_state:
        # Sin --reader-state no se sabe cuándo se leyeron por última vez: los feeds que robots.txt no permite
        # los lee solo la corrida diaria (observatory.yml), como mucho una vez cada READER_MIN_HOURS.
        plan = {**plan, **{u: [] for u in reader}}
        reader = None
    res = run(out, args.previous or None, Path(args.fixtures).resolve() if args.fixtures else None, args.offline, only=args.only,
              raw_dir=Path(args.raw_dir).resolve() if args.raw_dir else None,
              relay_dir=Path(args.relay_dir).resolve() if args.relay_dir else None,
              n8n_dir=Path(args.n8n_dir).resolve() if args.n8n_dir else None,
              manual_dir=Path(args.manual_dir).resolve() if args.manual_dir else None,
              manual_absent=args.manual_absent,
              history_dir=Path(args.history_dir).resolve() if args.history_dir else None,
              history_absent=args.history_absent,
              reader_state=Path(args.reader_state).resolve() if args.reader_state else None,
              plan=plan, reader=reader)
    print(json.dumps(res, ensure_ascii=False))
    gh = os.environ.get("GITHUB_OUTPUT")
    if gh:
        with open(gh, "a") as f:
            f.write(f"publication_id={res['publicationId']}\nworst={res['worst']}\n")
    if args.fail_on == "never":
        return 0
    order = ["info", "warning", "error", "critical"]
    return 1 if order.index(res["worst"]) >= order.index(args.fail_on) else 0


if __name__ == "__main__":
    sys.exit(main())
