"""A las 0:20 de Lima: cuántos grifos registraron GLP la noche que acaba de terminar, contado en el equipo del Perú.

La cuenta es la de ``tools/combustibles_noche.py``, tal cual; aquí solo se decide si toca, se baja el Excel y se le da. Son dos pedidos a
OSINERGMIN, su página y el archivo de 2 MB, una vez por noche y sin reintento: lo que se pierda lo estima la noche siguiente
(``docs/tablero/combustibles.md``, «Las cuentas de GLP de cada noche»). El Excel trae el dueño de cada grifo: se borra al contarlo.

El disparo es uno más de la tarea de siempre (``collector_schedule.NOCHE``). Si el equipo dormía, corre al despertar, hasta el mediodía:
más tarde el archivo ya es del día siguiente. Se apaga en GitHub, sin tocar este equipo: ``config/glp-noche.json``.
"""

from __future__ import annotations

import os
import re
import subprocess
import sys
import tempfile
import time
from contextlib import suppress
from datetime import datetime, timedelta
from html import unescape
from pathlib import Path
from typing import Callable, NamedTuple
from urllib.parse import urljoin, urlparse

PAGINA = "https://www.osinergmin.gob.pe/empresas/hidrocarburos/scop/documentos-scop"
SERVIDOR, EXCEL = "osinergmin.gob.pe", re.compile(r'href="([^"]*Ultimos-Precios-Registrados-EVPC\.xlsx)"', re.I)
INTERRUPTOR = "config/glp-noche.json"
#: El archivo se rehace a la hora en punto: antes de las 0:05 todavía puede ser el de las 23:00.
DESDE_MIN, MEDIODIA = 5, 12
#: Después de una negativa no se pide en siete días, como la lista diaria.
DESCANSO = timedelta(days=7)
MAX_EXCEL, ESPERA_S, TOPE_MIN = 20_000_000, 900, 30
QUIEN, CORREO = "enso-peru-collector", "enso-peru-collector@users.noreply.github.com"


class NoSePudo(RuntimeError):
    """``motivo``: «github», «apagada», «negado», «red», «mudado» o «cuenta»."""

    def __init__(self, motivo: str, dice: str):
        super().__init__(dice)
        self.motivo = motivo


class Equipo(NamedTuple):
    """Lo que toca la red, para que las pruebas pongan lo suyo."""
    interruptor: Callable[[], dict]
    baja: Callable[[str, int], dict]
    remoto: str
    espera: Callable[[float], None] = time.sleep


def noche_de(ahora: datetime) -> str:
    return (ahora - timedelta(hours=12)).date().isoformat()


def toca(hecho: dict, ahora: datetime) -> bool:
    """``ahora``, con la zona de Lima; ``hecho``: lo que dejó el último intento en ``estado.json``. Si ese intento no pasó de GitHub, a
    OSINERGMIN no se le pidió nada y se puede intentar otra vez la misma noche."""
    if ahora.hour * 60 + ahora.minute < DESDE_MIN or ahora.hour >= MEDIODIA:
        return False
    if hecho.get("noche") == noche_de(ahora) and hecho.get("motivo") != "github":
        return False
    return hecho.get("motivo") != "negado" or ahora - datetime.fromisoformat(hecho["en"]) >= DESCANSO


def para_el_latido(estado: dict) -> dict:
    """Lo único que sube con la copia de las 21:00: qué noche y cómo fue. Ninguna cuenta: enero de 2027 se juzga a ciegas."""
    return {k: v for k, v in estado.get("glp_noche", {}).items() if k in ("noche", "motivo")}


def _interruptor(equipo: Equipo) -> dict:
    """Un equipo que acaba de despertar tarda en tener red: tres veces, con medio minuto entre una y otra."""
    for intento in range(3):
        if intento:
            equipo.espera(30)
        with suppress(Exception):  # sin saber si sigue encendida no se pide nada
            return equipo.interruptor()
    raise NoSePudo("github", f"no se pudo leer {INTERRUPTOR} en GitHub")


def _encendida(equipo: Equipo) -> None:
    dice = _interruptor(equipo)
    if dice.get("activo") is not True or dice.get("equipo") is not True:
        raise NoSePudo("apagada", f"apagada en {INTERRUPTOR}")


def _pide(equipo: Equipo, url: str, tope: int) -> bytes:
    r = equipo.baja(url, tope)
    if r.get("status") in (401, 403, 429) or r.get("class") == "challenge":
        raise NoSePudo("negado", f"OSINERGMIN no dio el archivo ({r.get('status') or r.get('class')}): no se pide en siete días")
    if r.get("status") != 200 or not r.get("body"):
        raise NoSePudo("red", f"OSINERGMIN no respondió bien ({r.get('status') or 'sin respuesta'})")
    return r["body"]


def enlace(pagina: str) -> str:
    """El Excel que enlaza la página, solo si sigue en el servidor de OSINERGMIN."""
    visto = EXCEL.search(pagina)
    url = urljoin(PAGINA, unescape(visto[1])) if visto else ""
    partes = urlparse(url)
    if partes.scheme != "https" or not f".{partes.hostname or ''}".endswith(f".{SERVIDOR}"):
        raise NoSePudo("mudado", "la página de OSINERGMIN ya no enlaza el Excel de últimos precios")
    return url


def _git(donde: Path, *args: str) -> None:
    subprocess.run(["git", *args], cwd=donde, check=True, capture_output=True, timeout=60)


def _cuenta(excel: bytes, remoto: str) -> str:
    """Corre la cuenta aparte, con un repositorio vacío que se borra con el Excel: ahí va la clave de GitHub, como en ``peru_collector.push``."""
    with tempfile.TemporaryDirectory(prefix="enso-noche-") as tmp:
        ruta, repo = Path(tmp) / "evpc.xlsx", Path(tmp) / "repo"
        ruta.write_bytes(excel)
        repo.mkdir()
        _git(repo, "init", "-q")
        _git(repo, "config", "credential.helper", "")
        _git(repo, "remote", "add", "origin", remoto)
        env = {**os.environ, "ENSO_GLP_NOCHE_GIT": str(repo), "GCM_INTERACTIVE": "never", "PYTHONIOENCODING": "utf-8",
               "GIT_AUTHOR_NAME": QUIEN, "GIT_AUTHOR_EMAIL": CORREO, "GIT_COMMITTER_NAME": QUIEN, "GIT_COMMITTER_EMAIL": CORREO}
        r = subprocess.run([sys.executable, "-m", "tools.combustibles_noche", str(ruta)], cwd=Path(__file__).resolve().parents[1],
                           capture_output=True, encoding="utf-8", errors="replace", timeout=ESPERA_S, env=env)
    dice = " · ".join((r.stdout + r.stderr).split("\n")).strip(" ·")
    if r.returncode:
        raise NoSePudo("cuenta", dice or f"la cuenta terminó con {r.returncode}")
    return dice


def corre(equipo: Equipo) -> str:
    _encendida(equipo)
    url = enlace(_pide(equipo, PAGINA, MAX_EXCEL).decode("utf-8", "replace"))
    return _cuenta(_pide(equipo, url, MAX_EXCEL), equipo.remoto)


def intenta(equipo: Equipo, ahora: datetime, anota: Callable[[dict], None]) -> dict:
    """Un intento. Se anota antes de pedir: si la corrida muere, esa noche no se pide otra vez. Nunca lanza: la copia de las demás
    fuentes no puede depender de esto."""
    hecho = {"noche": noche_de(ahora), "en": ahora.isoformat(timespec="seconds"), "motivo": "red", "dice": "la corrida se interrumpió"}
    anota(hecho)
    try:
        hecho = {**hecho, "motivo": None, "dice": corre(equipo)[:400]}
    except NoSePudo as e:
        hecho = {**hecho, "motivo": e.motivo, "dice": str(e)[:400]}
    except Exception as e:  # noqa: BLE001 — lo que sea, se dice y la corrida sigue. El texto ajeno no: puede traer la dirección con la clave
        hecho = {**hecho, "motivo": "cuenta", "dice": type(e).__name__}
    anota(hecho)
    return hecho


def equipo(token: str) -> Equipo:
    """El de verdad: GitHub con la clave del recolector, y OSINERGMIN con su cliente, que mira robots.txt y no insiste."""
    import httpx

    from tools import peru_collector as pc

    def baja(url: str, tope: int) -> dict:
        with pc.only_public(httpx.Client(timeout=60.0, follow_redirects=True, headers={"User-Agent": pc.UA}, verify=pc.ssl_context())) as cliente:
            sesion = pc.Session(cliente)
            sesion.down[urlparse(url).netloc.lower()] = 1  # un solo pedido: el reintento es la noche siguiente
            return pc.fetch(sesion, url, max_bytes=tope)

    return Equipo(lambda: pc._published(token, INTERRUPTOR, "main").json(), baja, f"https://x-access-token:{token}@github.com/{pc.REPO}.git")
