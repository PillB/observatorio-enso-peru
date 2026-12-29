"""¿Corre en n8n la versión de los flujos que está en el repositorio?

Los flujos se importan a mano. Un arreglo que se fusiona aquí no llega a los correos hasta que alguien importa
``n8n/dist/*.json``, y nada lo decía: el 25 de diciembre de 2026 el recolector corría el código del 21 de noviembre. ``n8n/build.mjs`` le pone a
cada flujo su versión y las escribe todas en ``n8n/dist/versiones.txt``. De dos flujos se sabe cuál corre:

- el recolector la anota en la rama ``data-n8n`` (``index.json`` → ``collector.version``);
- el del boletín la dice al leer la lista de suscripciones, y el sitio la muestra en ``/api/boletin/estado`` (``flujo``).
  Lee la lista cada hora aunque ``send`` esté en ``false``: si lleva un día sin leerla, no corre y los avisos no salen.

De los otros cinco (validación, vigilante, reloj del Tablero, extractor y correo de confirmación) no se sabe: hay que mirarlos en n8n.
"""

from __future__ import annotations

import os
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Optional

VERSIONS = Path(__file__).resolve().parents[2] / "n8n" / "dist" / "versiones.txt"
STATUS_URL_ENV = "BOLETIN_ESTADO_URL"
COLLECTOR, BULLETIN = "enso-n8n-recolector", "enso-n8n-boletin"
#: El flujo del boletín corre cada hora. Un día entero sin leer la lista no es un reintento ni una corrida perdida.
QUIET = timedelta(days=1)
NAMES = {COLLECTOR: "ENSO · Recolector n8n", BULLETIN: "ENSO · Boletín de eventos El Niño por correo"}


def expected(path: Path = VERSIONS) -> dict[str, str]:
    """{flujo: versión} del repositorio; vacío si el archivo no está (una copia parcial del código)."""
    try:
        return dict(line.split() for line in path.read_text(encoding="utf-8").splitlines())
    except (OSError, ValueError):
        return {}


def bulletin_flow(client: Any, url: Optional[str] = None) -> Optional[dict]:
    """``flujo`` de ``/api/boletin/estado``, o ``None`` si no se pudo leer o si nadie leyó la lista todavía. Es un aviso para
    quien opera: un fallo de red no es una incidencia de la publicación."""
    url = url if url is not None else os.environ.get(STATUS_URL_ENV, "")
    if not url or client is None:
        return None
    try:
        r = client.get(url, headers={"Accept": "application/json"}, timeout=20, follow_redirects=True)
        flow = r.json().get("flujo") if r.status_code == 200 else None
    except Exception:  # noqa: BLE001 (red, JSON o un tipo que no se espera)
        return None
    return flow if isinstance(flow, dict) else None


def watch(log: Any, relay: Any, fetcher: Any, live: bool) -> None:
    """Lo que hace cada corrida. Sin red (``live`` falso), solo mira la copia de ``data-n8n``."""
    check(log, relay, bulletin_flow(fetcher.client) if live else None)


def _quiet(log: Any, seen: Any, now: Optional[datetime]) -> None:
    """Abre ``n8n-bulletin-quiet`` si el flujo del boletín lleva más de un día sin leer la lista (``seen``)."""
    try:
        at = datetime.fromisoformat(str(seen).replace("Z", "+00:00"))
        late = (now or datetime.now(timezone.utc)) - at > QUIET
    except (TypeError, ValueError):
        return
    if late:
        log.add("warning", BULLETIN, "fetch", "n8n-bulletin-quiet",
                f"El flujo «{NAMES[BULLETIN]}» lee la lista de suscripciones cada hora y no la lee desde el {at:%Y-%m-%d %H:%M} UTC: "
                f"mientras siga así, nadie de la lista recibe avisos. Puede estar desactivado, tener «use_list» en false o la "
                f"credencial vencida (docs/n8n.md, «Cambios y actualizaciones»).")


def check(log: Any, relay: Any, flow: Optional[dict], want: Optional[dict[str, str]] = None, now: Optional[datetime] = None) -> None:
    """Abre ``n8n-flow-old`` por cada flujo que corre con otra versión, y ``n8n-bulletin-quiet`` si el del boletín dejó de
    correr. ``relay``: la copia de ``data-n8n`` o ``None``."""
    want = expected() if want is None else want
    running = {}
    if relay is not None:
        running[COLLECTOR] = (relay.collector or {}).get("version")
    if flow is not None:
        running[BULLETIN] = flow.get("version")
        _quiet(log, flow.get("visto"), now)
    for name, version in running.items():
        if want.get(name) and version != want[name]:
            log.add("warning", name, "fetch", "n8n-flow-old",
                    f"El flujo «{NAMES[name]}» corre en n8n con la versión {version or 'sin número (anterior al 25-12-2026)'}, y la del "
                    f"repositorio es {want[name]}. Lo que se arregló después no está en marcha hasta borrar los nodos de ese flujo e importar ahí "
                    f"n8n/dist/{name}.json (docs/n8n.md, «Cambios y actualizaciones»).")
