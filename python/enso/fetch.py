"""Descarga defensiva con canales alternativos y procedencia explícita.

Orden de intento para cada fuente:
  1. URL oficial (y sus espejos declarados), con reintentos y espera
     exponencial ante errores transitorios (DNS, 5xx, 429, timeouts). Con
     ``robots``, antes de pedir directo una URL cuyo robots.txt no leyó la
     sonda semanal (fuera del registro, asignada a otro canal o ``unknown``)
     se lee su robots.txt (RFC 9309): si no la permite o no responde, no se pide.
     Cada redirección se sigue a mano y su destino pasa por la misma regla
     (``RobotsHop`` si no se sigue).
  2. Si una URL no responde, la copia que el recolector del Perú
     (``tools/peru_collector.py``) bajó de esa misma URL y subió a la rama
     ``data-peru`` (canal «relay-peru»). Las fuentes peruanas que bloquean
     a servidores extranjeros se leen así con horas de antigüedad.
  3. Copia más reciente en el Internet Archive (Wayback Machine), solo si
     la fuente lo permite. Útil cuando el sitio oficial bloquea a robots
     (Cloudflare) o tiene caídas: el dato sigue siendo el publicado por la
     institución, pero se marca con canal «archivo» y la fecha de la copia.
  4. «Save Page Now» del Internet Archive cuando la copia existente tiene
     más de un día (o no hay ninguna) y se habilita; si falla, se usa la
     copia existente.

Cada respuesta lleva su procedencia (canal, URL efectiva, fecha de copia,
sha256), que se publica en el registro de fuentes.
"""

from __future__ import annotations

import hashlib
import html
import json
import os
import random
import re
import time
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional
from urllib.parse import quote, urlsplit

import httpx

from .reach import (BAD_LOCATION, MAX_HOPS, ROBOTS_TIMEOUT_S, SCAN_BYTES, Robots, RobotsHop, block_families, classify,
                    next_hop)

#: El contacto que ven las fuentes: el sitio publicado cuando el flujo lo
#: define (ENSO_CONTACT_URL), o el repositorio.
CONTACT = os.environ.get("ENSO_CONTACT_URL") or "https://github.com/PillB/observatorio-enso-peru"
UA = f"Observatorio-ENSO-Peru/4.0 (+{CONTACT}; datos abiertos)"
TRANSIENT = (httpx.TimeoutException, httpx.ConnectError, httpx.RemoteProtocolError, httpx.ReadError)
#: Fallos seguidos de un servidor tras los que se le pide una sola vez por URL, y tras los que ya no se le pide
#: nada en la corrida (se pasa a las copias y al archivo). Cada pedido sin respuesta suma uno, una respuesta que
#: no termina a tiempo dos y una URL que solo recibió 429 o 5xx uno; cualquier otra respuesta vuelve a cero.
#: Save Page Now lleva su propia cuenta.
HOST_ONE_TRY_AFTER = 3
HOST_SKIP_AFTER = 5


def retry_after_s(value: Optional[str], now: Optional[float] = None) -> Optional[float]:
    """Segundos que pide esperar una cabecera ``Retry-After`` (RFC 9110 §10.2.3): un número de segundos o una fecha
    HTTP. ``None`` si no viene o no se entiende; nunca negativo. Antes solo se entendían los segundos: un servidor que
    mandaba la fecha recibía el reintento al ritmo propio, antes de lo que pidió."""
    v = (value or "").strip()
    if not v:
        return None
    if v.isdigit():
        return float(v)
    from email.utils import parsedate_to_datetime

    try:
        when = parsedate_to_datetime(v)
    except (TypeError, ValueError, IndexError):
        return None
    if when is None:
        return None
    if when.tzinfo is None:
        when = when.replace(tzinfo=timezone.utc)
    return max(0.0, when.timestamp() - (time.time() if now is None else now))


def backoff_s(attempt: int, base: float, cap: float = 30.0, rand=random.random) -> float:
    """Espera exponencial con la mitad al azar («equal jitter»): entre la mitad y el total de ``base * 2**attempt``,
    hasta ``cap``. Dos corridas (o la sonda y la corrida diaria) que fallan a la vez contra el mismo servidor no
    vuelven a pedirle al mismo segundo, y la espera mínima sigue siendo la mitad de la de siempre."""
    full = min(cap, base * 2 ** attempt)
    return full / 2 + rand() * full / 2


class TooSlow(httpx.TransportError):
    """La respuesta no terminó de llegar en el tiempo total del pedido. No es transitorio: al reintentar
    tardaría lo mismo."""


@dataclass
class Response:
    url: str
    body: bytes
    channel: str  # "direct" | "mirror" | "relay-peru" | "relay-n8n" | "relay-manual" | "archive" | "archive-fresh"
    status: int
    content_type: str = ""
    last_modified: str = ""
    archived_at: Optional[str] = None
    retrieved_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat(timespec="seconds"))
    attempts: list = field(default_factory=list)
    #: Copia de un recolector que la arrastró: el servidor ya no la daba (``{"status", "verdict", "at"}`` del último
    #: intento). n8n conserva así la última copia buena de una URL que dejó de responder.
    upstream_down: Optional[dict] = None
    #: La copia del recolector es de una corrida anterior (``carried`` en su index.json): esta noche no la bajó, porque
    #: el servidor falló (``upstream_down``) o porque no la pidió (recolector del Perú: «no se pidió esta noche»).
    carried: bool = False

    @property
    def text(self) -> str:
        # La marca de orden de bytes manda (WHATWG, «decode»): con ella, «﻿YR MON …» no era la cabecera y
        # el lector daba la tabla por cambiada (tools/drift_sim.py, mutaciones ``bom`` y ``utf16``).
        if self.body.startswith((b"\xff\xfe", b"\xfe\xff")):
            return self.body.decode("utf-16", errors="replace")
        if self.body.startswith(b"\xef\xbb\xbf"):
            return self.body[3:].decode("utf-8", errors="replace")
        for enc in ("utf-8", "latin-1"):
            try:
                return self.body.decode(enc)
            except UnicodeDecodeError:
                continue
        return self.body.decode("utf-8", errors="replace")

    @property
    def sha256(self) -> str:
        return hashlib.sha256(self.body).hexdigest()


class FetchError(RuntimeError):
    def __init__(self, message: str, attempts: list):
        super().__init__(message)
        self.attempts = attempts


def read_heartbeat(root: Path) -> dict:
    """Latido de la última corrida del recolector (``heartbeat.json``), o ``{}``."""
    try:
        hb = json.loads((Path(root) / "heartbeat.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return hb if isinstance(hb, dict) and hb.get("schema") == "enso-relay-heartbeat/1" else {}


#: Intermedios públicos que algunos servidores oficiales no envían (ver el encabezado del archivo).
INTERMEDIATES = Path(__file__).parent / "data" / "ca-intermedios.pem"


def ssl_context():
    """El contexto TLS de siempre (certifi o ``SSL_CERT_FILE``) más los intermedios de ``INTERMEDIATES``: así un
    servidor que manda solo su certificado (repositorio.imarpe.gob.pe) se verifica igual que en un navegador, sin
    apagar la verificación. Las raíces siguen siendo las de siempre."""
    import ssl

    ctx = httpx.create_ssl_context()
    try:
        ctx.load_verify_locations(cafile=str(INTERMEDIATES))
    except (OSError, ssl.SSLError):
        pass  # sin el archivo, la verificación normal
    return ctx


#: Familias de ``BLOCK_SIGNATURES`` cuyas marcas también aparecen en páginas normales: un formulario de contacto con
#: reCAPTCHA o hCaptcha, un aviso que dice «security check». En una página pequeña no bastan para descartarla
#: (``block_page``).
GENERIC_BLOCKS = frozenset({"captcha", "human-verification"})
#: Texto visible (sin scripts, estilos ni etiquetas) por debajo del cual una página con una marca genérica es una
#: verificación: las reales tienen una frase y el botón (DHN: 112 caracteres, Imunify360: 73, Cloudflare: 16).
CHALLENGE_TEXT_MAX = 600
#: Una recarga o redirección automática (no un enlace ni un ``onclick``, que tiene cualquier página).
_REDIRECT_RE = re.compile(r"<meta[^>]+http-equiv\s*=\s*[\"']?refresh|location\.(?:replace|reload)\s*\(", re.I)
#: Lo que no se ve: scripts, estilos y comentarios, también sin cerrar (hasta el final de lo leído: un script sin
#: ``</script>`` no es texto de la página).
_HIDDEN_RE = re.compile(r"<(script|style|noscript|template|svg)\b.*?(?:</\1\s*>|\Z)|<!--.*?(?:-->|\Z)", re.I | re.S)


def visible_text(body: bytes) -> str:
    """El texto que una persona ve en una página HTML (de los primeros ``SCAN_BYTES``), con los espacios juntados."""
    text = _HIDDEN_RE.sub(" ", body[:SCAN_BYTES].decode("utf-8", errors="replace"))
    return " ".join(html.unescape(re.sub(r"<[^>]*>", " ", text)).split())


def challenge_evidence(body: bytes, accept: tuple[str, ...] = ()) -> str:
    """Por qué una página con una marca genérica (``GENERIC_BLOCKS``) es una verificación y no una página con un
    formulario, o ``""``: casi sin texto visible, una recarga o redirección (``<meta http-equiv=refresh>``,
    ``location.replace(…)``, ``location.reload()``), o HTML cuando se pedía otra cosa (``accept`` sin html: un PDF,
    un ZIP)."""
    # Como ``Fetcher._acceptable`` (cada token de ``accept`` es parte de un content-type): ¿aceptaría «text/html»?
    # («xml» no: un feed XML que llega como HTML no es lo pedido).
    if accept and not any(a in "text/html" for a in accept):
        return "html en lugar de lo pedido"
    if len(visible_text(body)) < CHALLENGE_TEXT_MAX:
        return "casi sin texto"
    if _REDIRECT_RE.search(body[:SCAN_BYTES].decode("latin-1")):
        return "redirección"
    return ""


def block_page(body: bytes, headers=None, accept: tuple[str, ...] = ()) -> str:
    """Familia de la página de verificación antirobots que llegó con HTTP 200 en lugar del contenido (``reach.classify``:
    una marca de ``BLOCK_SIGNATURES`` en una página HTML pequeña), o ``""``.

    Las marcas de una familia propia (Cloudflare, Imunify360, AWS WAF, una cabecera ``cf-mitigated``) bastan. Las
    genéricas (``GENERIC_BLOCKS``: reCAPTCHA, «security check») van también en páginas normales, así que además se
    pide una prueba de que la página es la verificación (``challenge_evidence``): sin ella, un formulario de contacto
    con reCAPTCHA de 20 KB se descartaba como verificación en ``Fetcher.get`` y se perdía la fuente. ``reach.classify``
    no cambia (paridad con n8n): solo lo que se usa o se descarta."""
    if not body or classify(200, body, headers=headers) != "challenge":
        return ""
    families = block_families(body, headers)
    own = [f for f in families if f not in GENERIC_BLOCKS]
    if own:
        return own[0]
    if families and not challenge_evidence(body, accept):
        return ""
    return families[0] if families else "challenge"


class Relay:
    """Copias recolectadas fuera de GitHub Actions: desde el Perú (rama
    ``data-peru``) o por el flujo de n8n (rama ``data-n8n``), con el mismo
    formato «enso-relay/1».

    ``index.json`` lista cada URL descargada, su estado y el archivo con el
    cuerpo. Solo se usan copias con estado 200, cuyo sha256 coincide y que
    no superan ``max_age_hours`` (la recolección y cada copia: n8n conserva
    unas horas la última copia válida de una URL que dejó de responder).
    """

    FILE_RE = re.compile(r"^files/[0-9a-f]{16}\.(pdf|html|json|xml|txt|zip)$")

    def __init__(self, root: Path, max_age_hours: float = 7 * 24):
        self.root = Path(root)
        idx = json.loads((self.root / "index.json").read_text(encoding="utf-8"))
        if idx.get("schema") != "enso-relay/1":
            raise ValueError(f"esquema de relay desconocido: {idx.get('schema')!r}")
        self.collected_at: str = idx.get("collected_at", "")
        #: Sin usar ``host`` en un aviso: en los kits viejos del Perú es el nombre del equipo, y los avisos se publican.
        self.collector: dict = idx.get("collector") or {}
        self.summary: dict = idx.get("summary") or {}
        #: Metas de la recolección (``tools.peru_collector.goals``): documento → si se guardó su PDF.
        self.goals: dict = idx.get("goals") or {}
        #: Por qué se logró o no cada meta (``tools.peru_collector.goal_detail``): clase, estado HTTP, motivo.
        self.goal_detail: dict = idx.get("goal_detail") or {}
        self.heartbeat: dict = read_heartbeat(self.root)
        self.max_age_hours = max_age_hours
        #: Canal con que se marcan las respuestas: «relay-n8n», «relay-manual» (consola de documentos) o «relay-peru».
        kind = (idx.get("collector") or {}).get("kind")
        self.channel = {"n8n": "relay-n8n", "manual": "relay-manual"}.get(kind, "relay-peru")
        self._by_url: dict[str, list[dict]] = {}
        for e in idx.get("entries") or []:
            if e.get("status") != 200 or not self.FILE_RE.match(e.get("file") or ""):
                continue
            for u in [e.get("url"), *(e.get("aliases") or [])]:
                if u:
                    self._by_url.setdefault(u, []).append(e)

    @property
    def age_hours(self) -> float:
        return _age_hours(self.collected_at)

    @staticmethod
    def upstream_down(e: dict) -> Optional[dict]:
        """Lo que respondió el servidor la última vez que el recolector pidió la URL de una copia arrastrada
        (``carried``): ``{"status", "verdict", "at"}``, o ``None`` si la copia es de esta corrida o si esta vez no
        se pidió (sin intento, el servidor no falló). n8n anota ``verdict``; el recolector del Perú, ``class`` y
        ``error`` (``peru_collector.carry_forward``)."""
        if not e.get("carried"):
            return None
        last = e.get("last_attempt") if isinstance(e.get("last_attempt"), dict) else {}
        if not any(last.get(k) is not None for k in ("at", "status", "verdict", "class", "error")):
            return None  # «no se pidió esta noche»
        if str(last.get("error") or "").startswith("no se pidió") and last.get("status") is None:
            # El recolector del Perú no la pidió (``peru_collector.fetch``: «no se pidió: la corrida pasó su plazo» o
            # «… el servidor no respondió a las URL anteriores»): sin intento propio, como ``omitted`` en las noticias.
            return None
        return {"status": last.get("status"), "verdict": last.get("verdict") or last.get("class") or last.get("error"),
                "at": last.get("at")}

    def get(self, url: str, accept: tuple[str, ...] = ()) -> Optional[Response]:
        if self.age_hours > self.max_age_hours:
            return None
        for e in self._by_url.get(url, []):
            if e.get("fetched_at") and _age_hours(e["fetched_at"]) > self.max_age_hours:
                continue
            ct = (e.get("content_type") or "").lower()
            # El tipo que el recolector reconoció en el cuerpo cuenta igual que
            # la cabecera: un PDF servido como «text/html» sigue siendo un PDF.
            kind = f"{ct} {(e.get('detected') or '').lower()}"
            body = (self.root / e["file"]).read_bytes() if (self.root / e["file"]).is_file() else b""
            if not body or hashlib.sha256(body).hexdigest() != e.get("sha256"):
                continue
            if accept and not any(a in kind for a in accept) and not ("pdf" in accept and body.startswith(b"%PDF")):
                continue
            if block_page(body, accept=accept):  # una copia de una página de verificación no es la fuente (``block_page``)
                continue
            return Response(url, body, self.channel, 200, ct, archived_at=e.get("fetched_at") or self.collected_at,
                            upstream_down=self.upstream_down(e), carried=bool(e.get("carried")))
        return None


class Fetcher:
    def __init__(self, timeout: float = 45.0, retries: int = 3, polite_delay: float = 0.8,
                 allow_archive: bool = True, allow_save: bool = False, offline: bool = False,
                 relay: Optional["Relay | list[Relay]"] = None, plan: Optional[dict[str, list[str]]] = None,
                 max_seconds: Optional[float] = None, budget_s: Optional[float] = None,
                 robots: bool = False, robots_known: Optional[dict[str, str]] = None):
        # Conectar no lleva más de unos segundos aunque el servidor sea lento: un servidor que no acepta la
        # conexión no retiene cada pedido el plazo entero.
        # Sin seguir redirecciones: ``_request`` las sigue a mano, con el robots.txt de cada destino.
        self.client = httpx.Client(timeout=httpx.Timeout(timeout, connect=min(timeout, 15.0)), follow_redirects=False,
                                   headers={"User-Agent": UA}, verify=ssl_context())
        self.retries = retries
        #: Tiempo total de cada pedido. ``timeout`` vale por lectura: un servidor que manda la respuesta de a
        #: pocos bytes nunca lo agota y, sin este límite, retendría la corrida hasta el límite del build.
        self.max_seconds = max_seconds
        #: Tiempo para todos los pedidos de este cliente (desde que se crea): pasado ese tiempo no se pide nada
        #: más y cada fuente sigue con sus copias o con el dato anterior, para que la corrida llegue a publicar.
        self.deadline = time.monotonic() + budget_s if budget_s else None
        #: Fallos de red seguidos por servidor en esta corrida.
        self._down: dict[str, int] = {}
        self.polite_delay = polite_delay
        self.allow_archive = allow_archive
        self.allow_save = allow_save
        self.offline = offline
        #: Copias de otros recolectores, en orden de preferencia; si varias
        #: tienen la URL, se usa la más reciente.
        self.relays: list[Relay] = [r for r in (relay if isinstance(relay, list) else [relay]) if r is not None]
        self.relay = self.relays[0] if self.relays else None
        #: Canales de cada URL según el registro (``registry.url_channels``). Una URL que Actions no
        #: alcanza (geobloqueada) se lee primero de esas copias y se pide directo una sola vez, por si
        #: volvió a responder; una que robots.txt prohíbe (sin canales) no se pide al servidor.
        self.plan = plan or {}
        #: Lo que el registro sabe del robots.txt de cada URL (``registry.url_robots``): una URL ``unknown`` (nadie
        #: pudo leerlo) se lee primero de las copias, como una que Actions no alcanza.
        self.robots_known = robots_known or {}
        #: robots.txt leído durante la corrida (``enso.reach.Robots``), antes del pedido directo a lo que la sonda
        #: semanal no cubrió y antes de pedir una copia nueva al Internet Archive. Apagado, no se lee.
        #: Un fallo pasajero al leerlo se reintenta una vez: sin robots.txt no se pide nada a ese servidor en la corrida.
        self.robots: Optional[Robots] = Robots(self.client, timeout=ROBOTS_TIMEOUT_S, tries=2,
                                               backoff_s=2 * polite_delay) if robots else None
        self._last: dict[str, float] = {}
        #: URL cuya redirección no se siguió en la corrida (``RobotsHop``), con lo que dijo el robots.txt del destino
        #: (``False`` prohíbe, ``None`` no respondió): no se le pide al Internet Archive que la capture, porque
        #: seguiría esa misma redirección en nombre del observatorio.
        self.hop_refused: dict[str, Optional[bool]] = {}

    def close(self) -> None:
        self.client.close()

    def _wait_host(self, host: str) -> None:
        dt = time.monotonic() - self._last.get(host, 0)
        if dt < self.polite_delay:
            time.sleep(self.polite_delay - dt)
        self._last[host] = time.monotonic()

    def _request(self, url: str, headers: Optional[dict] = None) -> httpx.Response:
        """Un pedido, con sus redirecciones: antes de cada salto, el destino con la regla de robots.txt de un pedido
        directo (``_robots_rule``). Si no se sigue, ``RobotsHop``; el pedido ya hecho no se repite. ``max_seconds``
        vale para el pedido entero, con sus redirecciones, sin contar la lectura del robots.txt de cada destino (otro
        servidor) ni la pausa de su ``Crawl-delay``; un salto que llega pasado ese plazo, o el de la corrida, no se
        pide."""
        limit = time.monotonic() + self.max_seconds if self.max_seconds else None
        for n in range(MAX_HOPS + 1):
            if n and self.robots is not None:
                # El Crawl-delay de una entidad pública del Perú (el del primer pedido, en ``_get``): una pausa
                # propia, que tampoco cuenta como lentitud del servidor.
                started = time.monotonic()
                self.robots.pace(url)
                if limit is not None:
                    limit += time.monotonic() - started
            ends = [t for t in (limit, self.deadline) if t]
            end = min(ends) if ends else None
            if n and end is not None and time.monotonic() > end:
                raise TooSlow("la respuesta no terminó de llegar a tiempo"
                              + (f" ({self.max_seconds:g} s por pedido)" if self.max_seconds else ""), request=r.request)
            r = self._request_one(url, headers, end)
            hop = next_hop(r)
            if hop is None:
                return r
            started = time.monotonic()
            why = self._robots_rule(hop, self.plan.get(hop))
            if why:
                raise RobotsHop(hop, self.robots.allowed(hop), why, request=r.request)
            if limit is not None:
                limit += time.monotonic() - started
            url = hop
        raise httpx.TooManyRedirects(f"más de {MAX_HOPS} redirecciones", request=r.request)

    def _request_one(self, url: str, headers: Optional[dict] = None, end: Optional[float] = None) -> httpx.Response:
        if end is None:
            return self.client.get(url, headers=headers)
        with self.client.stream("GET", url, headers=headers) as r:
            chunks = []
            for chunk in r.iter_bytes():
                chunks.append(chunk)
                if time.monotonic() > end:
                    raise TooSlow("la respuesta no terminó de llegar a tiempo"
                                  + (f" ({self.max_seconds:g} s por pedido)" if self.max_seconds else ""), request=r.request)
            # El cuerpo ya viene descomprimido: sin Content-Encoding, la respuesta no lo descomprime otra vez.
            # Las cabeceras van en bytes, tal como llegaron: decodificadas no se pueden volver a armar si traen
            # caracteres fuera de ASCII (el ENFEN manda «filename="Comunicado Oficial N°18…"»).
            headers = [(k, v) for k, v in r.headers.raw
                       if k.lower() not in (b"content-encoding", b"content-length", b"transfer-encoding")]
        return httpx.Response(r.status_code, headers=headers, content=b"".join(chunks), request=r.request)

    @staticmethod
    def _key(url: str) -> str:
        """Cuenta de fallos de la URL: la del servidor. Save Page Now lleva la suya: una captura lenta no apaga las
        lecturas del archivo (CDX y copias)."""
        parts = urlsplit(url)
        host = parts.hostname or ""
        return host + "/save" if host == "web.archive.org" and parts.path.startswith("/save/") else host

    def skip_reason(self, url: str) -> Optional[str]:
        """Por qué no se pediría ahora esta URL (``None``: se pediría): se agotó el tiempo o su servidor ya falló
        demasiadas veces en la corrida."""
        if self.deadline is not None and time.monotonic() > self.deadline:
            return "omitido: se agotó el tiempo de la corrida para estos pedidos"
        down = self._down.get(self._key(url), 0)
        if down >= HOST_SKIP_AFTER:
            return f"omitido: el servidor suma {down} fallos seguidos en esta corrida"
        return None

    def _get(self, url: str, attempts: list, tries: Optional[int] = None) -> Optional[httpx.Response]:
        host = urlsplit(url).hostname or ""
        key = self._key(url)
        n = tries or self.retries
        overloaded = False  # el último intento fue un 429 o un 5xx
        for i in range(n):
            skip = self.skip_reason(url)
            if skip:
                attempts.append({"url": url, "error": skip})
                return None
            down = self._down.get(key, 0)
            if down >= HOST_ONE_TRY_AFTER and i:
                break
            self._wait_host(host)
            if self.robots is not None:
                self.robots.pace(url)  # el Crawl-delay de una entidad pública del Perú (``reach.Robots.pace``)
            overloaded = False
            try:
                r = self._request(url)
            except TooSlow as exc:
                attempts.append({"url": url, "error": f"{type(exc).__name__}: {exc}"[:200]})
                self._down[key] = down + 2  # un servidor así de lento lo será también con el pedido siguiente
                return None
            except TRANSIENT as exc:
                attempts.append({"url": url, "error": f"{type(exc).__name__}: {exc}"[:200]})
                self._down[key] = down + 1
                if i + 1 < n and self._down[key] < HOST_ONE_TRY_AFTER:
                    time.sleep(backoff_s(i, 2))
                continue
            except (httpx.HTTPError, *BAD_LOCATION) as exc:  # gzip roto, redirecciones sin fin, URL o Location inválidos
                attempts.append({"url": url, "error": f"{type(exc).__name__}: {exc}"[:200]})
                if isinstance(exc, RobotsHop):
                    self.hop_refused[url] = exc.verdict
                return None
            attempts.append({"url": url, "status": r.status_code})
            if r.status_code == 429 or r.status_code >= 500:
                overloaded = True
                if i + 1 < n and down < HOST_ONE_TRY_AFTER:  # tras el último intento no hay nada que esperar
                    wait = retry_after_s(r.headers.get("retry-after"))
                    time.sleep(min(60, wait) if wait is not None else backoff_s(i, 3))
                continue
            self._down[key] = 0
            return r
        if overloaded:
            # Una URL que solo recibió 429 o 5xx es un fallo más del servidor: uno que responde así a todo deja de
            # costar tres intentos y sus esperas por URL.
            self._down[key] = self._down.get(key, 0) + 1
        return None

    def _robots_skip(self, url: str, planned: Optional[list[str]]) -> Optional[str]:
        """Por qué no se pide directo ``url`` según su robots.txt (``None``: se pide). Lo que el registro asigna a
        Actions con robots.txt leído por la sonda semanal no se vuelve a revisar; lo demás se revisa en la corrida, y
        si robots.txt no responde vale lo que leyó la sonda (``allowed``: RFC 9309 §2.3.1.4 admite una copia guardada)."""
        if self.robots is None or self.skip_reason(url):
            return None  # sin robots, o no se pediría de todos modos (``_get`` lo anota)
        return self._robots_rule(url, planned)

    def _robots_rule(self, url: str, planned: Optional[list[str]]) -> Optional[str]:
        """La regla de ``_robots_skip``, sin mirar si la URL se pediría: la usan también las redirecciones."""
        if self.robots is None:
            return None
        known = self.robots_known.get(url)
        # Un feed de lector (``disallowed`` con canal Actions) solo se pide con el lector, sin robots: una redirección
        # que lleva a él desde otro feed pasa por robots.txt.
        if planned and "actions" in planned and known not in ("unknown", "disallowed"):
            return None
        allowed = self.robots.allowed(url)
        if allowed is False:
            return "robots.txt no permite la ruta: no se pide"
        if allowed is None and known != "allowed":
            # Con el error de red: quien lee el motivo (``imarpe_repo.cause``) distingue un certificado de un corte.
            why = self.robots.error(url) or self.robots.failure(url)
            return "robots.txt sin respuesta: no se pide" + (f" ({why})" if why else "")
        return None

    def get(self, urls: list[str], *, archive: bool = True, save: bool = False,
            accept: tuple[str, ...] = ()) -> Response:
        """Intenta cada URL y luego los canales de archivo."""
        attempts: list = []
        if self.offline:
            raise FetchError("modo sin conexión", attempts)
        for i, url in enumerate(urls):
            planned = self.plan.get(url)
            unread = self.robots_known.get(url) == "unknown"
            if planned is not None and ("actions" not in planned or unread):
                got = self._from_relays(url, accept)
                if got is not None:
                    attempts.append({"url": url, "channel": got.channel, "collected_at": got.archived_at,
                                     "note": "nadie pudo leer su robots.txt" if "actions" in planned
                                     else "el registro la asigna a " + ", ".join(planned)})
                    got.attempts = attempts
                    return got
                if not planned:
                    attempts.append({"url": url, "note": "robots.txt no permite la ruta: no se pide"})
                    continue
            skip = self._robots_skip(url, planned)
            if skip:  # como ``skip_reason`` en ``_get``: quien lee el último intento ve el motivo
                attempts.append({"url": url, "error": skip})
            else:
                r = self._get(url, attempts, tries=1 if planned is not None and "actions" not in planned else None)
                blocked = (block_page(r.content, r.headers, accept)
                           if r is not None and r.status_code == 200 else "")
                if blocked:
                    # Un 200 con una página de verificación (Imunify360, Cloudflare…) en lugar del contenido: no es la
                    # fuente. Se anota como verificación (no se evade) y se sigue con las copias de los recolectores,
                    # que sí la bajaron. Antes pasaba como respuesta válida: el lector fallaba con «página HTML» y la
                    # página quedaba archivada como si fuera el feed.
                    attempts[-1]["error"] = f"página de verificación antirobots ({blocked}): no se usa (no se evade)"
                    attempts[-1]["class"] = "challenge"
                elif r is not None and r.status_code == 200 and r.content and self._acceptable(r, accept):
                    return Response(str(r.url), r.content, "direct" if i == 0 else "mirror", 200,
                                    r.headers.get("content-type", ""), r.headers.get("last-modified", ""),
                                    attempts=attempts)
                elif r is not None and r.status_code == 200:
                    attempts[-1]["note"] = "contenido vacío o tipo inesperado"
            refused = self.hop_refused.get(url) is False
            if refused and attempts and attempts[-1].get("url") == url:
                # En el intento del salto (``RobotsHop``), que es el que lee quien muestra el motivo (``acquire_news``).
                attempts[-1]["note"] = ("redirige a una ruta que robots.txt no permite: no se usan las copias de "
                                        "los recolectores")
            # El recolector que guardó la copia la pudo bajar siguiendo esa misma redirección; la que una persona
            # subió en la consola de documentos (``relay-manual``) la bajó ella, y vale.
            got = self._from_relays(url, accept, manual_only=refused)
            if got is not None:
                attempts.append({"url": url, "channel": got.channel, "collected_at": got.archived_at})
                got.attempts = attempts
                return got
        if archive and self.allow_archive:
            for url in urls:
                got = self._from_archive(url, attempts, fresh=save and self.allow_save)
                if got and (not accept or any(a in got.content_type.lower() for a in accept)):
                    return got
                if got:
                    attempts.append({"url": url, "channel": got.channel,
                                     "note": f"copia de archivo con tipo inesperado ({got.content_type[:60]})"})
        raise FetchError(f"sin respuesta válida para {urls[0]}", attempts)

    def copy(self, url: str, accept: tuple[str, ...] = ()) -> Optional[Response]:
        """Solo las copias de los recolectores (sin pedir nada): para las URL sintéticas ``manual://``."""
        return self._from_relays(url, accept)

    def _from_relays(self, url: str, accept: tuple[str, ...], manual_only: bool = False) -> Optional[Response]:
        relays = [r for r in self.relays if r.channel == "relay-manual"] if manual_only else self.relays
        hits = [got for got in (r.get(url, accept) for r in relays) if got is not None]
        return max(hits, key=lambda g: -_age_hours(g.archived_at)) if hits else None

    @staticmethod
    def _acceptable(r: httpx.Response, accept: tuple[str, ...]) -> bool:
        if not accept:
            return True
        ct = r.headers.get("content-type", "").lower()
        return any(a in ct for a in accept)

    def _may_save(self, url: str) -> bool:
        """Si se puede pedir una copia nueva (Save Page Now): el Internet Archive le pide la página al servidor en
        nombre del observatorio, así que no si el registro no le da canales (robots.txt la prohíbe) ni si robots.txt
        no la permite. Tampoco lo que el registro asigna solo al recolector del Perú: el Internet Archive pide desde
        fuera del Perú, y ahí (el portal del ENFEN) le falla siempre (HTTP 523) y gasta los intentos que necesita el
        PDF del comunicado. Si robots.txt no responde en la corrida, vale lo que leyó la sonda (``allowed``), como en
        ``_robots_skip``, en lo que el registro asigna a Actions. Tampoco si en la corrida no se siguió su redirección
        (``hop_refused``): el Internet Archive la seguiría."""
        planned = self.plan.get(url)
        if url in self.hop_refused or planned is not None and not {"actions", "n8n"} & set(planned):
            return False
        if self.robots is None:
            return True
        allowed = self.robots.allowed(url)
        return allowed is True or (allowed is None and self.robots_known.get(url) == "allowed"
                                   and "actions" in (planned or []))

    def _archive_skip(self, url: str, attempts: list) -> bool:
        """Si no se pide ``url`` al Internet Archive por su robots.txt (y lo anota): la misma regla que cualquier
        servidor. web.archive.org no está en el registro, así que su robots.txt se lee en la corrida y, si no
        responde, no se le pide nada (barrido de robots.txt del 26 de octubre de 2026). Si no se pediría de todos modos
        (``skip_reason``), no lee robots.txt: ``_get`` anota el motivo."""
        if self.skip_reason(url):
            return False
        why = self._robots_rule(url, None)
        if why:
            attempts.append({"url": url, "channel": "archive", "error": why})
        return bool(why)

    def _from_archive(self, url: str, attempts: list, fresh: bool) -> Optional[Response]:
        """Copia más reciente del Internet Archive; si tiene más de un día y
        se permite (``_may_save``), pide una nueva (Save Page Now) y, si esa
        falla, devuelve la existente. Todo pedido de copia nueva pasa por aquí
        (``Fetcher.get`` y ``observatory.archived_copy``)."""
        fresh = fresh and self._may_save(url)
        cdx = ("https://web.archive.org/cdx/search/cdx?output=json&limit=-1&filter=statuscode:200"
               f"&url={quote(url, safe='')}")
        snap = None
        r = None if self._archive_skip(cdx, attempts) else self._get(cdx, attempts)
        if r is not None and r.status_code == 200:
            try:
                rows = json.loads(r.text or "[]")[1:]
            except ValueError:
                rows = []
                attempts[-1]["note"] = "respuesta CDX no es JSON"
            if rows:
                ts, original = rows[-1][1], rows[-1][2]
                copy = f"https://web.archive.org/web/{ts}id_/{original}"
                got = None if self._archive_skip(copy, attempts) else self._get(copy, attempts)
                blocked = block_page(got.content, got.headers) if got is not None and got.status_code == 200 else ""
                if blocked:
                    # El Internet Archive también guarda la página de verificación que le sirvió el servidor.
                    attempts[-1]["error"] = f"la copia archivada es una página de verificación ({blocked}): no se usa"
                    attempts[-1]["class"] = "challenge"
                elif got is not None and got.status_code == 200 and got.content:
                    snap = Response(url, got.content, "archive", 200, got.headers.get("content-type", ""),
                                    archived_at=_ts_iso(ts), attempts=attempts)
            else:
                attempts[-1]["note"] = attempts[-1].get("note", "sin copias en el archivo")
        save = f"https://web.archive.org/save/{url}"
        if fresh and (snap is None or _age_hours(snap.archived_at) > 24) and not self._archive_skip(save, attempts):
            r = self._get(save, attempts)
            blocked = block_page(r.content, r.headers) if r is not None and r.status_code == 200 else ""
            if blocked:
                attempts[-1]["error"] = f"la copia nueva es una página de verificación ({blocked}): no se usa"
                attempts[-1]["class"] = "challenge"
            elif r is not None and r.status_code == 200 and r.content:
                return Response(url, r.content, "archive-fresh", 200, r.headers.get("content-type", ""),
                                archived_at=_wayback_ts(str(r.url)), attempts=attempts)
        return snap


def archive_prefix(fetcher: "Fetcher", prefix: str, magic: bytes = b"%PDF-",
                   attempts: Optional[list] = None) -> Optional[Response]:
    """Copia más reciente en el Internet Archive de cualquier URL que empiece
    con ``prefix`` y cuyo contenido empiece con ``magic`` (p. ej. un PDF de
    WordPress cuyo parámetro de descarga no se conoce). El tipo declarado no
    sirve de filtro: estas descargas se archivan como PDF, octet-stream o
    force-download según el día."""
    attempts = [] if attempts is None else attempts
    if fetcher.offline or not fetcher.allow_archive:
        return None
    cdx = ("https://web.archive.org/cdx/search/cdx?output=json&limit=-25&matchType=prefix"
           f"&filter=statuscode:200&url={quote(prefix, safe='')}")
    if fetcher._archive_skip(cdx, attempts):
        return None
    r = fetcher._get(cdx, attempts)
    if r is None or r.status_code != 200:
        return None
    try:
        rows = json.loads(r.text or "[]")[1:]
    except ValueError:
        return None
    rows = [row for row in rows if len(row) > 3 and "html" not in row[3].lower()]
    attempts.append({"url": prefix, "channel": "archive-prefix", "note": f"{len(rows)} copias que no son HTML"})
    for row in sorted(rows, key=lambda row: row[1], reverse=True)[:4]:
        ts, original = row[1], row[2]
        copy = f"https://web.archive.org/web/{ts}id_/{original}"
        if fetcher._archive_skip(copy, attempts):
            break  # el mismo servidor: tampoco las demás copias
        got = fetcher._get(copy, attempts)
        if got is not None and got.status_code == 200 and got.content[:len(magic)] == magic:
            return Response(original, got.content, "archive", 200, got.headers.get("content-type", ""),
                            archived_at=_ts_iso(ts), attempts=attempts)
    return None


def _age_hours(iso: Optional[str]) -> float:
    try:
        return (datetime.now(timezone.utc) - datetime.fromisoformat(iso)).total_seconds() / 3600
    except (TypeError, ValueError):
        return float("inf")


def _ts_iso(ts: str) -> str:
    try:
        return datetime.strptime(ts[:14], "%Y%m%d%H%M%S").replace(tzinfo=timezone.utc).isoformat()
    except ValueError:
        return ts


def _wayback_ts(url: str) -> Optional[str]:
    m = re.search(r"/web/(\d{14})", url)
    return _ts_iso(m.group(1)) if m else None
