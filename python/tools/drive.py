"""Google Drive como el lugar donde quedan los paquetes viejos, en vez de un disco externo.

La computadora no guarda ningún permiso de Google. En el Drive de la persona hay una puerta (``drive_puerta.js``, que se pega una vez en
script.google.com) y aquí, en el llavero, la clave de esa puerta. Por qué así y no de otra forma, y los pasos: docs/drive.md.

Nada se borra de la computadora hasta que otra vuelta, minutos después, le pregunta a Drive qué tiene y la huella SHA-256 que calculó él es la
misma. Cada falla lleva un ``codigo``, y de él sale lo que se le dice a la persona. No necesita instalar nada: Python 3.9 o más nuevo."""
from __future__ import annotations

import base64
import contextlib
import hashlib
import json
import os
import re
import secrets
import subprocess
import sys
import tempfile
import urllib.error
import urllib.parse
import urllib.request
import uuid
from pathlib import Path
from typing import Callable, Iterator, NamedTuple, Optional

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from enso import disco  # noqa: E402
from enso.nombre import UA  # noqa: E402
from tools import equipo  # noqa: E402

VERSION = 1
PUERTA, MANIFIESTO = Path(__file__).with_name("drive_puerta.js"), Path(__file__).with_name("drive_puerta.json")
DIRECCION = re.compile(r"https://script\.google\.com/macros/s/[\w-]{20,200}/exec")
CONTESTA = frozenset({"script.google.com", "script.googleusercontent.com"})  # cualquier otro servidor no es la puerta
SERVICIO = "io.github.pillb.observatorio-enso.drive"
ESCRIBE, LEE = "ENSO_DRIVE_CLAVE", "ENSO_DRIVE_CLAVE_LEE"
ESPERA_S = 90
MAXIMO = 35_000_000  # Google acepta 50 MB por pedido y en base64 todo pesa un tercio más
RESPUESTA = 60_000_000
RESERVA = 2_000_000_000  # Gmail usa el mismo espacio: con Drive lleno deja de recibir correos
DE_A = 50  # rutas por pregunta

#: Qué pasó, en palabras de quien no programa, y qué se puede hacer.
DICE = {
    "sin-red": "no se pudo llegar a Google Drive (¿hay internet?)",
    "google": "Google respondió con un error suyo; suele pasar solo",
    "acceso": "la puerta de Google Drive pide iniciar sesión. En script.google.com, Implementar (Deploy), Administrar implementaciones (Manage deployments): quién tiene acceso (Who has access) tiene que ser cualquiera (Anyone), sin pedir cuenta de Google",
    "no-esta": "la puerta de Google Drive ya no existe o perdió su permiso. Hay que ponerla otra vez: radar_senamhi.py --drive",
    "clave": "la puerta de Google Drive no reconoce la clave de esta computadora. Hay que ponerla otra vez: radar_senamhi.py --drive",
    "version": "la puerta de Google Drive es de otra versión. Hay que pegar el texto nuevo: radar_senamhi.py --drive",
    "carpeta": "la carpeta «Observatorio ENSO» ya no está en Google Drive. Si está en la papelera, conviene restaurarla; si no, radar_senamhi.py --drive hace otra",
    "lleno": "en la cuenta de Google queda menos de 2 GB, que también usa Gmail: no se sube nada más. Hay que liberar espacio o volver al disco externo",
    "grande": "el paquete es más grande de lo que Google acepta en un pedido",
    "llego-mal": "llegó distinto a Google Drive",
    "otro": "en Google Drive ya hay otro con ese nombre",
    "forma": "la puerta de Google Drive contestó algo que este programa no entiende",
}
IGUALES = {"drive-storageQuotaExceeded": "lleno", "drive-authError": "no-esta", "drive-401": "no-esta", "drive-accessNotConfigured": "no-esta",
           "drive-insufficientPermissions": "no-esta"}
#: Lo que es de un solo paquete: los demás siguen.
DE_UN_PAQUETE = frozenset({"grande", "llego-mal", "otro"})
#: Lo que no se arregla esperando: se le avisa a la persona en la primera vuelta.
DE_LA_PERSONA = frozenset({"acceso", "no-esta", "clave", "version", "carpeta", "lleno"})


class Falla(OSError):
    """Google Drive no hizo lo que se le pidió. Lo de la computadora sigue ahí."""

    def __init__(self, codigo: str, detalle: str = ""):
        self.codigo = IGUALES.get(codigo, codigo)
        self.como: dict = {}  # lo que anota radar_drive.muda
        super().__init__(DICE.get(self.codigo, DICE["google"]) + (f" [{codigo}{f': {detalle}' if detalle else ''}]"))


class Archivado(NamedTuple):
    """Un archivo como lo ve Drive. ``sha256``: la que calcula él; vacía si no la dijo."""

    id: str
    ruta: str
    bytes: int
    sha256: Optional[str]


# --- la clave --------------------------------------------------------------------

def _llavero(orden: list[str], entrada: Optional[str] = None) -> subprocess.CompletedProcess:
    return subprocess.run(["security", *orden], input=entrada, capture_output=True, text=True, timeout=30)


def lee_clave(cual: str = ESCRIBE) -> str:
    """La del entorno, para otra computadora o GitHub, o la del llavero de macOS. Vacía si no hay."""
    if os.environ.get(cual) or sys.platform != "darwin":
        return os.environ.get(cual, "")
    r = _llavero(["find-generic-password", "-a", cual, "-s", SERVICIO, "-w"])
    if r.returncode in (0, 44):  # 44: no existe
        return r.stdout.strip()
    raise Falla("llavero", f"el llavero no entregó la clave ({r.returncode}): {r.stderr.strip()[:200]}")


def asegura_clave(cual: str) -> str:
    """La que hay, o una nueva. Va por la entrada de ``security`` y no como argumento: los argumentos los ve cualquier programa."""
    clave = lee_clave(cual)
    if clave:
        return clave
    clave = secrets.token_hex(32)
    _llavero(["-i"], f"add-generic-password -a {cual} -s {SERVICIO} -w {clave}\n")
    if lee_clave(cual) != clave:
        raise RuntimeError("el llavero no guardó la clave")
    return clave


def texto_de_la_puerta() -> str:
    """El que se pega: con las huellas de las claves, nunca con las claves."""
    texto = PUERTA.read_text(encoding="utf-8")
    for hueco, cual in (("__HUELLA_ESCRIBE__", ESCRIBE), ("__HUELLA_LEE__", LEE)):
        texto = texto.replace(hueco, hashlib.sha256(asegura_clave(cual).encode()).hexdigest())
    return texto


# --- un pedido -------------------------------------------------------------------

class _SoloGoogle(urllib.request.HTTPRedirectHandler):
    """La puerta contesta con un desvío a script.googleusercontent.com. Uno a la página de iniciar sesión quiere decir que no dejó entrar."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        donde = urllib.parse.urlsplit(newurl)
        if donde.scheme != "https" or donde.hostname not in CONTESTA:
            raise Falla("acceso" if donde.hostname == "accounts.google.com" else "forma", f"desvía a {donde.hostname}")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def _manda(url: str, cuerpo: bytes) -> tuple[int, bytes]:
    pedido = urllib.request.Request(url, data=cuerpo, headers={"User-Agent": UA, "Content-Type": "text/plain; charset=utf-8"})
    abre = urllib.request.build_opener(_SoloGoogle, urllib.request.HTTPSHandler(context=equipo.tls()))
    try:
        with abre.open(pedido, timeout=ESPERA_S) as r:
            return r.status, r.read(RESPUESTA)
    except urllib.error.HTTPError as e:
        with e:
            return e.code, e.read(2000)


def _de_una_pagina(codigo: int, cuerpo: bytes) -> Falla:
    """Google contestó una página y no la puerta. 401 y 403: no deja entrar; 404 o una página normal: ya no está, o le sacaron el permiso."""
    if codigo in (401, 403):
        return Falla("acceso", f"HTTP {codigo}")
    titulo = re.search(rb"<title>([^<]{1,80})", cuerpo)
    return Falla("no-esta" if codigo in (200, 404, 410) else "google", f"HTTP {codigo}{' ' + titulo[1].decode('utf-8', 'replace') if titulo else ''}")


def _entiende(codigo: int, cuerpo: bytes) -> dict:
    try:
        r = json.loads(cuerpo)
    except ValueError:
        raise _de_una_pagina(codigo, cuerpo) from None
    if not isinstance(r, dict) or not isinstance(r.get("bien"), bool):
        raise Falla("forma", f"HTTP {codigo}")
    if r.get("version") != VERSION:
        raise Falla("version", f"{r.get('version')} en vez de {VERSION}")
    if not r["bien"]:
        raise Falla(str(r.get("codigo")), str(r.get("dice"))[:200])
    return r


def _archivado(f: dict) -> Archivado:
    try:
        return Archivado(str(f["id"]), str(f["ruta"]), int(f["bytes"]), f.get("sha256"))
    except (KeyError, TypeError, ValueError) as e:
        raise Falla("forma", f"archivo sin {e}") from e


class Drive:
    """La puerta, ya elegida. ``elegido``: ``{"id": "drive:CARPETA", "ruta": dirección}``, como el de un disco externo."""

    nombre = "Google Drive"

    def __init__(self, elegido: dict, manda: Optional[Callable[[str, bytes], tuple[int, bytes]]] = None, clave: Optional[str] = None):
        self.carpeta, self.url, self._manda = elegido["id"].partition(":")[2], elegido["ruta"], manda or _manda
        self._clave, self._vistos = clave, {}

    def pide(self, hace: str, **con) -> dict:
        clave = self._clave or lee_clave() or lee_clave(LEE)
        if not clave:
            raise Falla("clave", "aquí no hay ninguna")
        try:
            codigo, cuerpo = self._manda(self.url, json.dumps({"clave": clave, "hace": hace, "carpeta": self.carpeta, **con}).encode())
        except Falla:
            raise
        except (OSError, ValueError) as e:  # sin red, cortada o vencida; http.client tiene las suyas, que también son de la red
            raise Falla("sin-red", f"{type(e).__name__}: {e}") from e
        return _entiende(codigo, cuerpo)

    # --- lo mismo que sabe hacer un disco externo (radar_archivo.EnDisco)

    def esta(self) -> bool:
        """Que se pueda escribir: falla si no, y dice por qué. Una vez por vuelta."""
        r = self.pide("estado")
        if r.get("carpeta") != self.carpeta:
            raise Falla("carpeta")
        libre = self.libre(r)
        if libre is not None and libre < RESERVA:
            raise Falla("lleno", f"quedan {max(0, libre) / 1e9:.1f} GB")
        return True

    def sigue(self) -> bool:
        """Si dejó de contestar, lo dice el pedido siguiente."""
        return True

    @staticmethod
    def libre(r: dict) -> Optional[int]:
        """Nada si la cuenta no tiene límite."""
        try:
            return None if r["limite"] is None else int(r["limite"]) - int(r["usado"])
        except (KeyError, TypeError, ValueError) as e:
            raise Falla("forma", f"espacio sin {e}") from e

    def _mira(self, nombres: list[str]) -> None:
        for k in range(0, len(nombres), DE_A):
            rutas = {ruta(n): n for n in nombres[k:k + DE_A]}
            self._vistos.update({n: [] for n in rutas.values()})
            for f in map(_archivado, self.pide("mira", rutas=list(rutas))["archivos"]):
                self._vistos[rutas[f.ruta]].append(f)

    def prepara(self, nombres: list[str]) -> None:
        """Pregunta por todos de una vez, y no uno por uno."""
        self._mira([n for n in nombres if n not in self._vistos])

    def tiene(self, nombre: str, suma: str) -> bool:
        """Si Drive lo guarda entero ahora, por la huella que él mismo calcula. Si un día deja de decirla, se baja y se calcula aquí."""
        self.prepara([nombre])
        return any((f.sha256 or hashlib.sha256(self.baja(f)).hexdigest()) == suma for f in self._vistos[nombre])

    def se_puede(self, nombre: str, suma: str) -> bool:
        """Si con ese nombre no hay nada, o está el mismo. Lo que ya hay no se pisa."""
        self.prepara([nombre])
        return not self._vistos[nombre] or self.tiene(nombre, suma)

    def copia(self, origen: Path, nombre: str, suma: str) -> None:
        if origen.stat().st_size > MAXIMO:
            raise Falla("grande", f"{nombre}, {origen.stat().st_size / 1e6:.0f} MB")
        self._sube(ruta(nombre), origen.read_bytes(), suma)
        self._vistos.pop(nombre, None)  # en otra vuelta se le pregunta de nuevo

    def _sube(self, donde: str, cuerpo: bytes, suma: str) -> Archivado:
        f = _archivado(self.pide("sube", ruta=donde, sha256=suma, datos=base64.b64encode(cuerpo).decode()).get("archivo"))
        if f.sha256 not in (None, suma):
            raise Falla("llego-mal", donde)
        return f

    def baja(self, f: Archivado) -> bytes:
        try:
            cuerpo = base64.b64decode(self.pide("baja", id=f.id)["datos"], validate=True)
        except (KeyError, TypeError, ValueError) as e:
            raise Falla("forma", f"{f.ruta}: {e}") from e
        if f.sha256 and hashlib.sha256(cuerpo).hexdigest() != f.sha256:
            raise Falla("llego-mal", f"al bajar {f.ruta}")
        return cuerpo

    def prueba(self) -> None:
        """Todo el camino con un archivo de una línea, que queda en la carpeta ``prueba``. Falla si algo no anda."""
        donde = f"prueba/{uuid.uuid4().hex[:12]}.txt"
        cuerpo = f"{donde}: lo dejó la prueba de la puerta y se puede borrar\n".encode()
        suma = hashlib.sha256(cuerpo).hexdigest()
        f = self._sube(donde, cuerpo, suma)
        if self.baja(f) != cuerpo:
            raise Falla("llego-mal", "al bajar la prueba")

    def alcanza(self, nombre: str) -> None:
        self.prepara([nombre])
        if not self._vistos[nombre]:
            raise LookupError(f"{nombre} tendría que estar en Google Drive y ya no está. Si lo borraste hace menos de 30 días, sigue en la papelera de Drive")

    @contextlib.contextmanager
    def abre(self, nombre: str, suma: str) -> Iterator[Path]:
        """Una copia que dura lo que se usa. Falla con ``LookupError`` si ya no está o no es la que se guardó."""
        self.alcanza(nombre)
        for f in self._vistos[nombre]:
            cuerpo = self.baja(f)
            if hashlib.sha256(cuerpo).hexdigest() == suma:
                with tempfile.TemporaryDirectory(prefix="enso-drive-") as aqui:
                    donde = Path(aqui) / Path(nombre).name
                    donde.write_bytes(cuerpo)
                    yield donde
                return
        raise LookupError(f"{nombre} está en Google Drive y no es el que se guardó")

    def todo(self) -> dict[str, Archivado]:
        """Cada archivo de la carpeta, por su ruta."""
        salen, sigue = {}, None
        while True:
            r = self.pide("lista", sigue=sigue)
            salen.update({f.ruta: f for f in map(_archivado, r["archivos"])})
            sigue = r.get("sigue")
            if not sigue:
                return salen

    def no_estan(self, nombres: list[str]) -> list[str]:
        hay = self.todo()
        return [n for n in nombres if ruta(n) not in hay]


def ruta(nombre: str) -> str:
    """``PIU/2026-12-25_00.xz`` va en ``radar/PIU/2026/12/``: así se encuentra un día también a mano."""
    radar, archivo = nombre.split("/")
    return f"radar/{radar}/{archivo[:4]}/{archivo[5:7]}/{archivo}"


def elige(url: str, solo_lee: bool = False) -> dict:
    """La puerta de esa dirección, ya probada. Crea la carpeta si no está; ``solo_lee``: para quien solo trae de ahí."""
    if not DIRECCION.fullmatch(url):
        raise RuntimeError("eso no es la URL de una aplicación web: empieza con https://script.google.com/macros/s/ y termina en /exec")
    r = Drive({"id": "drive:", "ruta": url}).pide("estado" if solo_lee else "prepara")
    elegido = {"id": f"drive:{r['carpeta']}", "ruta": url}
    if not solo_lee:
        Drive(elegido).prueba()
    return elegido


def es(elegido: Optional[dict]) -> bool:
    return str((elegido or {}).get("id", "")).startswith("drive:")
