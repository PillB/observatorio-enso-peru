#!/usr/bin/env python3
"""Calcula las tormentas en una computadora cada 15 minutos y las envía al tablero (docs/tormentas.md, «El reloj»).

    python3.12 tormentas_equipo.py --instalar   desde una copia del repositorio: la deja programada (macOS)
    python tormentas_equipo.py                  una vuelta
    python tormentas_equipo.py --probar         un cálculo en una carpeta de paso, sin enviar ni guardar nada
    python tormentas_equipo.py --estado         cómo va (termina en 1 si algo anda mal)
    python tormentas_equipo.py --disco /Volumes/NOMBRE     desde ahora, los días viejos pasan a ese disco cuando esté conectado
    python tormentas_equipo.py --respaldo si|no           con «si» solo envía cuando otra computadora dejó de hacerlo
    python tormentas_equipo.py --clave          copia la clave del tablero al portapapeles, sin mostrarla
    python tormentas_equipo.py --quitar         deja de correr; los datos no se borran

Instalada vive en su carpeta, con sus propias bibliotecas, y ya no necesita la copia del repositorio. No se actualiza sola:
para una versión nueva se instala otra vez. Con la computadora apagada o dormida no hay cálculo, y la página lo dice. Al volver, calcula
lo de ahora y después, de a poco, las horas que faltaron (``enso/tormentas/reconstruye.py``).

La clave la inventa este programa y la guarda en el llavero de macOS. Abre solo la entrada de las tormentas. No se imprime
ni se escribe en ningún archivo."""

from __future__ import annotations

import argparse
import faulthandler
import json
import os
import secrets
import shlex
import shutil
import subprocess
import sys
import tempfile
import time
import venv
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Callable, Optional

PYTHON = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PYTHON))

from enso import disco  # noqa: E402
from tools import equipo  # noqa: E402

ETIQUETA = "io.github.pillb.observatorio-enso.tormentas"
CADA_S = 900
TRABADA_S = 2400  # una vuelta que no termina en esto no va a terminar, y mientras tanto no deja empezar a otra
SITIO = "https://enso-peru.pages.dev"
SECRETO = "TABLERO_TORMENTAS_TOKEN"
# Dice qué es y no de quién: corre en la computadora de una persona.
UA = "calculo-tormentas/1.0 (programa automatico; cada 15 minutos)"
#: Lo que hace falta del repositorio, con las mismas rutas.
PARTES = ("python/enso", "python/tools/__init__.py", "python/tools/equipo.py", "python/tools/tormentas_equipo.py",
          "python/tools/tormentas_aguante.py", "docs/tablero/contrato",
          # El pronóstico de radar (radar_vivo.py) usa esta misma copia y sus bibliotecas.
          *(f"python/tools/radar_{x}.py" for x in ("archivo", "dibujo", "estudio", "malla", "plan", "vivo")))
REQUISITOS = "requirements-tormentas.txt"
DEMORA = timedelta(minutes=60)  # con la computadora encendida, la última imagen calculada no pasa de esta edad


# --- la clave ------------------------------------------------------------------

def _security(orden: list[str], entrada: Optional[str] = None) -> subprocess.CompletedProcess:
    return subprocess.run(["security", *orden], input=entrada, capture_output=True, text=True, timeout=30)


def lee_clave() -> str:
    """Vacía si no hay. Otra falla del llavero (cerrado, sin permiso) se dice: no es lo mismo que no tener clave."""
    r = _security(["find-generic-password", "-a", SECRETO, "-s", ETIQUETA, "-w"])
    if r.returncode in (0, 44):  # 44: no existe
        return r.stdout.strip()
    raise RuntimeError(f"el llavero no entregó la clave ({r.returncode}): {r.stderr.strip()[:200]}")


def asegura_clave() -> str:
    """La que hay, o una nueva. Va por la entrada de ``security`` y no como argumento: los argumentos los ve cualquier programa."""
    clave = lee_clave()
    if clave:
        return clave
    clave = secrets.token_hex(32)
    _security(["-i"], f'add-generic-password -a {SECRETO} -s {ETIQUETA} -w {clave}\n')
    if lee_clave() != clave:
        raise RuntimeError("el llavero no guardó la clave")
    return clave


def copia_clave() -> str:
    subprocess.run(["pbcopy"], input=asegura_clave(), text=True, check=True, timeout=30)
    return (f"La clave está en el portapapeles. En Cloudflare: Workers & Pages, enso-peru, Settings, Variables and Secrets, Add; "
            f"tipo Secret, nombre {SECRETO}. Vale desde la publicación siguiente del sitio")


# --- una vuelta ----------------------------------------------------------------

def _sitio() -> str:
    return os.environ.get("ENSO_SITIO") or SITIO


def _envia(cliente, lee: Optional[Callable[[], str]] = None):
    from enso.tablero import ext_envio

    def envia(cuerpo: bytes) -> str:
        clave = (lee or lee_clave)()
        if not clave:
            raise ext_envio.NoGuardado("esta computadora todavía no tiene la clave del tablero (--clave)")
        return ext_envio.envia(cuerpo, ext_envio.destino(_sitio(), "tormentas"), clave, cliente)
    return envia


def _publicado(cliente, duerme: Callable[[float], None] = time.sleep) -> Optional[dict]:
    """Lo que muestra el tablero ahora, que cualquiera puede leer, o nada si no hay."""
    import httpx
    from enso.tablero import ext_envio, pro_red
    for espera in (*ext_envio.ESPERAS_S, None):
        try:
            r = cliente.get(f"{_sitio()}/api/tablero/tormentas")
            motivo = f"HTTP {r.status_code}"
            if r.status_code == 200 and isinstance(doc := r.json(), (dict, type(None))):
                return doc
        except (httpx.HTTPError, ValueError) as e:
            motivo = type(e).__name__
        if espera is not None:
            duerme(espera)
    raise pro_red.FuenteError(f"no se pudo leer lo publicado: {motivo}")


def _cliente():
    import httpx
    return httpx.Client(timeout=60, headers={"User-Agent": UA}, follow_redirects=False)


def _corre(raiz: Path, lee: Optional[Callable[[], str]], **siempre) -> dict:
    from enso.tormentas import vuelta
    with _cliente() as cliente:
        v = vuelta.Vuelta(raiz, vuelta.red_de(raiz, cliente), _envia(cliente, lee), {**equipo.lee_estado(raiz), **siempre},
                          guarda=lambda e: equipo.guarda_estado(raiz, e), publicado=lambda: _publicado(cliente))
        estado = v.corre()
    equipo.anota(raiz, datetime.now(timezone.utc), **estado, **({"rastros": v.rastros} if v.rastros else {}))
    return estado


def una_vuelta(raiz: Path, lee: Optional[Callable[[], str]] = None, trabada_s: Optional[int] = None, **siempre) -> int:
    """``lee`` entrega la clave del tablero y ``trabada_s`` es cuánto se le espera; si no se dicen, lo de esta computadora. ``siempre`` es lo
    del estado que vale aunque se borre."""
    with equipo.turno(raiz) as es_mio:
        if not es_mio:
            return 0
        disco.barre(raiz / "datos")
        for _ in range(3):
            empezo = datetime.now(timezone.utc)
            faulthandler.dump_traceback_later(trabada_s or TRABADA_S, exit=True, file=sys.__stderr__)
            try:
                estado = _corre(raiz, lee, **siempre)
            finally:
                faulthandler.cancel_dump_traceback_later()
            if (datetime.now(timezone.utc) - empezo).total_seconds() < CADA_S:
                break  # si no, se durmió a la mitad o bajó mucho, y la vuelta que tocaba ya pasó: va otra ahora
    if sys.stderr.isatty():
        print("\n".join(informe(raiz, datetime.now(timezone.utc))[0]), file=sys.stderr)
    return 1 if estado["fallas"] else 0


def prueba() -> int:
    """Baja una hora de imágenes, calcula y revisa el documento. No toca el tablero ni lo ya guardado."""
    from enso.tormentas import vuelta
    with tempfile.TemporaryDirectory() as carpeta, _cliente() as cliente:
        raiz, vio = Path(carpeta), {}
        v = vuelta.Vuelta(raiz, vuelta.red_de(raiz, cliente), lambda cuerpo: vio.update(json.loads(cuerpo), kB=len(cuerpo) // 1000), {})
        estado = v.corre()
    print("\n".join([*estado["fallas"], *(f"aviso: {a}" for a in estado["avisos"]), *v.rastros]) or "sin fallas ni avisos")
    if not vio:
        return 1
    print(f"Imagen de las {_lima(vio['imagen']['hora'])}: {vio['tormentasVistas']} tormentas, {len(vio['distritos'])} distritos, {vio['kB']} kB")
    return 1 if estado["fallas"] else 0


# --- lo que se le dice a una persona --------------------------------------------

def _momento(texto: str) -> datetime:
    return datetime.strptime(texto, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)


def _lima(texto: str) -> str:
    return f"{_momento(texto) - timedelta(hours=5):%H:%M del %d/%m}"


def _al_dia(hora: Optional[str], que: str, ahora: datetime) -> tuple[str, bool]:
    bien = hora is not None and ahora - _momento(hora) <= DEMORA
    return f"{'bien ' if bien else 'FALTA'}  última imagen {que}: {_lima(hora) if hora else 'ninguna'}", bien


def _publicada(e: dict, ahora: datetime) -> tuple[str, bool]:
    """A una de respaldo le alcanza con que la otra vaya al día."""
    if e.get("respaldo") and (e.get("titular") or "") > (e.get("enviado") or ""):
        return _al_dia(e["titular"], "que envió la otra computadora, y esta es el respaldo", ahora)
    return _al_dia(e.get("enviado"), "enviada al tablero", ahora)


def _espacio(datos: Path, e: dict) -> str:
    from enso.tormentas import archivo
    return (f"{archivo.ocupa(datos) / 1e6:.0f} MB guardados, {archivo.TOPE_BYTES / 1e6:.0f} como mucho; "
            + equipo.del_disco(e.get("disco"), len(archivo.guardados(datos))))


def informe(raiz: Path, ahora: datetime) -> tuple[list[str], bool]:
    """Las líneas de ``--estado`` y si todo anda bien. Las horas son del Perú."""
    from enso.tormentas.intentos import Intentos
    e = equipo.lee_estado(raiz)
    pasos = [_al_dia(e.get("imagen"), "calculada", ahora), _publicada(e, ahora)]
    lineas = [texto for texto, _ in pasos]
    if e.get("contado"):
        lineas.append("contado hasta el {dia}: {emitidos} cálculos de {esperados}, {recibidos} recibidos por el tablero".format(**{"recibidos": 0, **e["contado"]}))
    if e.get("reconstruido"):
        lineas.append("de las {esperados} horas sin cálculo del {dia} se reconstruyeron {emitidos}".format(**e["reconstruido"]))
    if e.get("ultimaVuelta"):
        lineas.append(f"última vuelta: {_lima(e['ultimaVuelta'])}; versión {_version(raiz)}; datos en {raiz}")
    lineas += [f"aviso: falta {cual}, van {x['van']} intentos: {x['motivo']}" for cual, x in Intentos(e.get("intentos")).deja().items()]
    lineas.append(_espacio(raiz / "datos", e))
    lineas += [f"falló: {f}" for f in e.get("fallas", [])] + [f"aviso: {a}" for a in e.get("avisos", [])]
    return lineas, all(bien for _, bien in pasos) and not e.get("fallas")


def _version(raiz: Path) -> str:
    try:
        return (raiz / "programa" / "VERSION").read_text(encoding="utf-8").strip()
    except OSError:
        return "sin instalar"


# --- macOS ---------------------------------------------------------------------

def _commit(repositorio: Path) -> str:
    try:
        r = subprocess.run(["git", "-C", str(repositorio), "describe", "--always", "--dirty"], capture_output=True, text=True, timeout=30)
        return r.stdout.strip() or "sin git"
    except OSError:
        return "sin git"


def copia_programa(repositorio: Path, destino: Path) -> None:
    """Arma la copia aparte y la cambia de una vez: si algo falta, la que está corriendo queda como estaba."""
    nuevo, viejo = destino.with_name("programa.nuevo"), destino.with_name("programa.viejo")
    for resto in (nuevo, viejo):
        shutil.rmtree(resto, ignore_errors=True)
    for parte in PARTES:
        origen, donde = repositorio / parte, nuevo / parte
        donde.parent.mkdir(parents=True, exist_ok=True)
        if origen.is_dir():
            shutil.copytree(origen, donde, ignore=shutil.ignore_patterns("__pycache__", ".DS_Store"))
        else:
            shutil.copy2(origen, donde)
    (nuevo / "VERSION").write_text(_commit(repositorio) + "\n", encoding="utf-8")
    if destino.exists():
        destino.rename(viejo)
    nuevo.rename(destino)
    shutil.rmtree(viejo, ignore_errors=True)


def _anda(python: Path) -> bool:
    """Que esté no alcanza: una instalación cortada lo deja sin pip, y una actualización de Homebrew, apuntando a nada."""
    try:
        return subprocess.run([str(python), "-m", "pip", "--version"], capture_output=True, timeout=120).returncode == 0
    except OSError:
        return False


def pone_bibliotecas(lugar: Path) -> Path:
    """Solo ruedas ya compiladas y en las versiones fijas del repositorio. Devuelve el Python que las tiene."""
    python = lugar / "bin" / "python"
    if not _anda(python):
        venv.create(lugar, clear=True, with_pip=True, symlinks=True)
    subprocess.run([str(python), "-m", "pip", "install", "-q", "--disable-pip-version-check", "--only-binary", ":all:",
                    "-r", str(PYTHON / REQUISITOS)], check=True, timeout=1800)
    return python


def instala(raiz: Path) -> str:
    if not (3, 12) <= sys.version_info[:2] <= (3, 14):
        raise RuntimeError(f"hace falta Python 3.12, 3.13 o 3.14 y este es {sys.version.split()[0]}")
    programa = raiz / "programa"
    with equipo.sin_vueltas(raiz):
        python = pone_bibliotecas(raiz / "venv")
        copia_programa(PYTHON.parent, programa)
    asegura_clave()
    orden = [str(python), str(programa / "python" / "tools" / "tormentas_equipo.py")]
    entorno = {"ENSO_TORMENTAS": str(raiz), **{k: os.environ[k] for k in ("ENSO_SITIO",) if os.environ.get(k)}}
    equipo.programa_tarea(ETIQUETA, equipo.plist(ETIQUETA, orden, CADA_S, raiz, entorno))
    return f"Programada cada {CADA_S // 60} minutos, versión {_version(raiz)}. Para copiar la clave: {shlex.join(orden)} --clave"


def quita(raiz: Path) -> str:
    equipo.quita_tarea(ETIQUETA)
    return f"Ya no corre. Los datos siguen en {raiz}, entre ellos la cuenta de los aciertos (datos/comprobacion.jsonl): se pueden borrar a mano"


def elige_disco(raiz: Path, ruta: str) -> str:
    elegido = disco.elige(Path(ruta).expanduser(), "Tormentas")
    equipo.cambia_estado(raiz, disco=elegido)
    return (f"Los pronósticos de hace más de 21 días pasan a {elegido['ruta']} cada vez que ese disco esté conectado, y recién cuando se "
            "comprueba la copia se borran de aquí")


def elige_respaldo(raiz: Path, si: bool) -> str:
    equipo.cambia_estado(raiz, respaldo=si)
    return ("Desde ahora es el respaldo: sigue calculando, y envía si el tablero se queda media hora atrás, o una vez por semana para probar que puede" if si else
            "Desde ahora envía cada cálculo")


def _estado(raiz: Path) -> int:
    lineas, bien = informe(raiz, datetime.now(timezone.utc))
    print("\n".join(lineas))
    return 0 if bien else 1


#: Lo que solo está hecho para macOS (launchd y el llavero).
EN_MAC = {"instalar": instala, "quitar": quita, "clave": lambda _raiz: copia_clave()}


def main(argv: Optional[list[str]] = None) -> int:
    p = argparse.ArgumentParser(description="Calcula las tormentas en esta computadora y las envía al tablero.")
    una = p.add_mutually_exclusive_group()
    for opcion in (*EN_MAC, "estado", "probar"):
        una.add_argument(f"--{opcion}", dest="que", action="store_const", const=opcion)
    una.add_argument("--disco", metavar="CARPETA")
    una.add_argument("--respaldo", choices=("si", "no"))
    a, raiz = p.parse_args(argv), equipo.carpeta("tormentas")
    if a.disco:
        print(elige_disco(raiz, a.disco))
        return 0
    if a.respaldo:
        print(elige_respaldo(raiz, a.respaldo == "si"))
        return 0
    que = a.que
    if que not in EN_MAC:
        return {"estado": _estado, "probar": lambda _raiz: prueba()}.get(que, una_vuelta)(raiz)
    if sys.platform != "darwin":
        p.error("la instalación y el llavero están hechos solo para macOS")
    print(EN_MAC[que](raiz))
    return 0


if __name__ == "__main__":
    sys.exit(main())
