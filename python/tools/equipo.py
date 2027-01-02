"""Lo que hacen igual los programas que corren solos en una computadora: su carpeta, su registro, su turno y su tarea de macOS.

Los usan ``radar_senamhi.py`` y ``tormentas_equipo.py``. No necesita instalar nada: Python 3.9 o más nuevo."""
from __future__ import annotations

import contextlib
import faulthandler
import json
import os
import plistlib
import ssl
import subprocess
import sys
import time
from datetime import datetime, timedelta
from pathlib import Path
from typing import Iterator, Optional

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from enso import disco  # noqa: E402
from enso.disco import al_disco, borrador, escribe  # noqa: E402,F401 — también para quien usa este módulo

try:
    import fcntl
except ImportError:  # Windows
    fcntl = None

ADELANTE = timedelta(minutes=10)  # un dato de más adelante que esto quiere decir que la hora de esta computadora está atrasada
REGISTRO = timedelta(days=90)
ESPERA_TURNO_S = 600
TRABADA_S = 1200  # para las que corren cada 5 minutos: una que no termina en esto no va a terminar
ESPERA_CORTADA_S = 60  # lo que puede tardar en irse una que se cortó, con la computadora llena
#: La de un programa cualquiera. «Background» deja la tarea para cuando sobre procesador: con un video en marcha no sobró en 49 minutos.
PRIORIDAD = {"ProcessType": "Standard"}


# --- la carpeta ----------------------------------------------------------------

def carpeta(cual: str) -> Path:
    fija = os.environ.get(f"ENSO_{cual.upper()}")
    if fija:
        return Path(fija)
    if sys.platform == "darwin":
        return Path.home() / "Library" / "Application Support" / "ObservatorioENSO" / cual
    return Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local" / "share") / "observatorio-enso" / cual


def anota(raiz: Path, ahora: datetime, **datos) -> None:
    """Una línea en el registro del día. Lo que pasó hace más de ``REGISTRO`` se borra."""
    registro = raiz / "registro" / f"{ahora:%Y-%m-%d}.jsonl"
    registro.parent.mkdir(parents=True, exist_ok=True)
    with registro.open("a", encoding="utf-8") as f:
        f.write(json.dumps({"cuando": f"{ahora:%Y-%m-%dT%H:%M:%SZ}", **datos}, ensure_ascii=False) + "\n")
    for viejo in registro.parent.glob("[0-9]*-[0-9]*-[0-9]*.jsonl"):
        if viejo.stem < f"{ahora - REGISTRO:%Y-%m-%d}":
            viejo.unlink()


def lee_estado(raiz: Path) -> dict:
    try:
        estado = json.loads((raiz / "estado.json").read_text(encoding="utf-8"))
        return estado if isinstance(estado, dict) else {}
    except (OSError, ValueError):
        return {}


def guarda_estado(raiz: Path, estado: dict) -> None:
    escribe(raiz / "estado.json", json.dumps(estado, ensure_ascii=False, indent=1).encode())


@contextlib.contextmanager
def turno(raiz: Path) -> Iterator[bool]:
    """Falso si otra vuelta está en marcha: dos a la vez harían lo mismo dos veces."""
    raiz.mkdir(parents=True, exist_ok=True)
    with (raiz / "turno").open("w") as f:
        try:
            if fcntl:
                fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            yield False
            return
        yield True


@contextlib.contextmanager
def sin_vueltas(raiz: Path, etiqueta: Optional[str] = None) -> Iterator[None]:
    """Con el turno tomado: si no, la vuelta en marcha guardaría encima lo que tenía. Recién instalado siempre hay una y puede durar minutos, así
    que se espera. Con ``etiqueta``, la que no termina se corta: matarla a la mitad no pierde nada (``tormentas_aguante.py``), y si no, una que no
    avanza tampoco dejaría instalar la versión que lo arregla."""
    plazo = ESPERA_TURNO_S + (ESPERA_CORTADA_S if etiqueta else 0)
    for falta_s in range(plazo, -1, -5):
        with turno(raiz) as es_mio:
            if es_mio:
                yield
                return
        if falta_s == plazo:
            print("Se espera a que termine la vuelta en marcha…", file=sys.stderr)
        if etiqueta and falta_s == ESPERA_CORTADA_S:
            print(f"No terminó en {ESPERA_TURNO_S // 60} minutos: se corta. La siguiente la hace de nuevo.", file=sys.stderr)
            _launchctl("kill", "SIGKILL", f"gui/{os.getuid()}/{etiqueta}")
        time.sleep(5 if falta_s else 0)
    raise RuntimeError(f"hay una vuelta en marcha y no terminó en {plazo // 60} minutos: repetir más tarde")


@contextlib.contextmanager
def con_limite(segundos: int) -> Iterator[None]:
    """Una vuelta trabada no deja empezar a ninguna otra. Pasado ese tiempo se corta y deja en ``launchd.log`` en qué estaba."""
    faulthandler.dump_traceback_later(segundos, exit=True, file=sys.__stderr__)
    try:
        yield
    finally:
        faulthandler.cancel_dump_traceback_later()


def cambia_estado(raiz: Path, **datos) -> None:
    with sin_vueltas(raiz):
        guarda_estado(raiz, {**lee_estado(raiz), **datos})


def del_disco(elegido: Optional[dict], aqui: int, alla: int = 0) -> str:
    """Cómo va la mudanza al disco externo, para ``--estado``."""
    if not elegido:
        return "sin disco externo (--disco)"
    try:
        como = "conectado" if disco.puesto(elegido) else "sin conectar"
    except OSError as e:
        como = f"con problemas ({e})"
    return f"disco externo {como}: {f'{alla} paquetes allá y ' if alla else ''}{aqui} por pasar"


def tls() -> ssl.SSLContext:
    """Los certificados del sistema y, si está, certifi: el Python de python.org para macOS viene sin ninguno."""
    contexto = ssl.create_default_context()
    try:
        import certifi
        contexto.load_verify_locations(cafile=certifi.where())
    except ImportError:
        if sys.platform == "darwin" and Path("/etc/ssl/cert.pem").exists():
            contexto.load_verify_locations(cafile="/etc/ssl/cert.pem")
    return contexto


# --- macOS ---------------------------------------------------------------------

def plist(etiqueta: str, orden: list[str], cada_s: int, raiz: Path, entorno: dict[str, str], desde: int = 0) -> bytes:
    """``desde``: el primer minuto de cada hora en que corre."""
    return plistlib.dumps({
        "Label": etiqueta, "ProgramArguments": orden, "RunAtLoad": True,
        # Con horas fijas, macOS corre al despertar la que se perdió dormida; con StartInterval se la salta.
        "StartCalendarInterval": [{"Minute": m} for m in range(desde, 60, cada_s // 60)],
        **PRIORIDAD, "StandardOutPath": "/dev/null",
        "StandardErrorPath": str(raiz / "launchd.log"), "EnvironmentVariables": {"PYTHONUTF8": "1", **entorno}})


def ruta_plist(etiqueta: str) -> Path:
    return Path.home() / "Library" / "LaunchAgents" / f"{etiqueta}.plist"


def _launchctl(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run(["launchctl", *args], capture_output=True, text=True, timeout=60)


def programa_tarea(etiqueta: str, tarea: bytes) -> None:
    """La deja corriendo desde ya y cada vez que la persona inicia sesión. Reemplaza a la anterior."""
    ruta_plist(etiqueta).parent.mkdir(parents=True, exist_ok=True)
    Path(plistlib.loads(tarea)["StandardErrorPath"]).parent.mkdir(parents=True, exist_ok=True)  # sin la carpeta, macOS no llega a empezar el programa
    ruta_plist(etiqueta).write_bytes(tarea)
    dominio = f"gui/{os.getuid()}"
    _launchctl("bootout", f"{dominio}/{etiqueta}")
    for espera in (1, 2, 4, 8, 0):  # la anterior puede estar terminando todavía
        r = _launchctl("bootstrap", dominio, str(ruta_plist(etiqueta)))
        if not r.returncode or not espera:
            break
        time.sleep(espera)
    if r.returncode:
        raise RuntimeError(f"launchctl no cargó la tarea: {r.stderr.strip() or r.stdout.strip()}")


def quita_tarea(etiqueta: str) -> None:
    lugar = f"gui/{os.getuid()}/{etiqueta}"
    r = _launchctl("bootout", lugar)
    existia = ruta_plist(etiqueta).exists()
    ruta_plist(etiqueta).unlink(missing_ok=True)
    if existia and r.returncode and _launchctl("print", lugar).returncode == 0:
        raise RuntimeError(f"la tarea sigue cargada: {r.stderr.strip()}")


def se_quita_sola(etiqueta: str) -> None:
    """Para la tarea que termina en una fecha. Primero el archivo, que es lo que macOS vuelve a cargar al iniciar sesión, y al final la tarea: macOS corta
    ahí mismo al programa que lo pide, así que nada de lo que venga después corre."""
    ruta_plist(etiqueta).unlink(missing_ok=True)
    _launchctl("bootout", f"gui/{os.getuid()}/{etiqueta}")


def avisa_en_pantalla(texto: str) -> None:
    """Una notificación de macOS. El texto va como argumento y no dentro del guion. Si no se puede mostrar no pasa nada: lo mismo
    lo dice ``--estado``."""
    if sys.platform != "darwin":
        return
    guion = 'on run argv\ndisplay notification (item 1 of argv) with title "Observatorio ENSO"\nend run'
    with contextlib.suppress(OSError, subprocess.SubprocessError):
        subprocess.run(["osascript", "-e", guion, texto], capture_output=True, timeout=30)
