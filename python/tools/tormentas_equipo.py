#!/usr/bin/env python3
"""Calcula las tormentas en una computadora cada 15 minutos y las envía al tablero (docs/tormentas.md, «El reloj»).

    python3.12 tormentas_equipo.py --instalar   desde una copia del repositorio: la deja programada (macOS)
    python tormentas_equipo.py                  una vuelta
    python tormentas_equipo.py --probar         un cálculo en una carpeta de paso, sin enviar ni guardar nada
    python tormentas_equipo.py --estado         cómo va (termina en 1 si algo anda mal)
    python tormentas_equipo.py --clave          copia la clave del tablero al portapapeles, sin mostrarla
    python tormentas_equipo.py --quitar         deja de correr; los datos no se borran

Instalada vive en su carpeta, con sus propias bibliotecas, y ya no necesita la copia del repositorio. No se actualiza sola:
para una versión nueva se instala otra vez. Con la computadora apagada o dormida no hay cálculo, y la página lo dice.

La clave la inventa este programa y la guarda en el llavero de macOS. Abre solo la entrada de las tormentas. No se imprime
ni se escribe en ningún archivo."""

from __future__ import annotations

import argparse
import contextlib
import json
import os
import secrets
import shlex
import shutil
import subprocess
import sys
import tempfile
import venv
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Optional

PYTHON = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PYTHON))

from tools import radar_senamhi as equipo  # noqa: E402 — lo que las dos tareas de esta computadora hacen igual

ETIQUETA = "io.github.pillb.observatorio-enso.tormentas"
CADA_S = 900
SITIO = "https://enso-peru.pages.dev"
SECRETO = "TABLERO_TORMENTAS_TOKEN"
# Dice qué es y no de quién: corre en la computadora de una persona.
UA = "calculo-tormentas/1.0 (programa automatico; cada 15 minutos)"
#: Lo que hace falta del repositorio, con las mismas rutas.
PARTES = ("python/enso", "python/tools/__init__.py", "python/tools/radar_senamhi.py", "python/tools/tormentas_equipo.py",
          "docs/tablero/contrato")
REQUISITOS = "requirements-tormentas.txt"
DEMORA = timedelta(minutes=60)  # con la computadora encendida, la última imagen calculada no pasa de esta edad
REGISTRO = timedelta(days=90)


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

def _envia(cliente):
    from enso.tablero import ext_envio

    def envia(cuerpo: bytes) -> str:
        clave = lee_clave()
        if not clave:
            raise ext_envio.NoGuardado("esta computadora todavía no tiene la clave del tablero (--clave)")
        return ext_envio.envia(cuerpo, ext_envio.destino(os.environ.get("ENSO_SITIO") or SITIO, "tormentas"), clave, cliente)
    return envia


def _cliente():
    import httpx
    return httpx.Client(timeout=60, headers={"User-Agent": UA}, follow_redirects=False)


def una_vuelta(raiz: Path) -> int:
    from enso.tormentas import vuelta
    with equipo.turno(raiz) as es_mio:
        if not es_mio:
            return 0
        with _cliente() as cliente:
            v = vuelta.Vuelta(raiz, vuelta.red_de(raiz, cliente), _envia(cliente), equipo.lee_estado(raiz))
            estado = v.corre()
        ahora = datetime.now(timezone.utc)
        equipo.anota(raiz, ahora, **estado, **({"rastros": v.rastros} if v.rastros else {}))
        equipo.guarda_estado(raiz, estado)
        _poda_registro(raiz, ahora)
    if sys.stderr.isatty():
        print("\n".join(informe(raiz, ahora)[0]), file=sys.stderr)
    return 1 if estado["fallas"] else 0


def _poda_registro(raiz: Path, ahora: datetime) -> None:
    for f in (raiz / "registro").glob("[0-9]*-[0-9]*-[0-9]*.jsonl"):
        if f.stem < f"{ahora - REGISTRO:%Y-%m-%d}":
            f.unlink()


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


def informe(raiz: Path, ahora: datetime) -> tuple[list[str], bool]:
    """Las líneas de ``--estado`` y si todo anda bien. Las horas son del Perú."""
    e = equipo.lee_estado(raiz)
    pasos = [_al_dia(e.get("imagen"), "calculada", ahora), _al_dia(e.get("enviado"), "enviada al tablero", ahora)]
    lineas = [texto for texto, _ in pasos]
    if e.get("contado"):
        lineas.append("contado hasta el {dia}: {emitidos} cálculos de {esperados}".format(**e["contado"]))
    if e.get("ultimaVuelta"):
        lineas.append(f"última vuelta: {_lima(e['ultimaVuelta'])}; versión {_version(raiz)}; datos en {raiz}")
    if e.get("sinContar"):
        lineas.append(f"aviso: hay días sin contar; en el último intento: {e['sinContar']}")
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
            shutil.copytree(origen, donde, ignore=shutil.ignore_patterns("__pycache__"))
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


@contextlib.contextmanager
def _sin_vueltas(raiz: Path):
    with equipo.turno(raiz) as es_mio:
        if not es_mio:
            raise RuntimeError("hay una vuelta en marcha: repetir en un minuto")
        yield


def instala(raiz: Path) -> str:
    if not (3, 12) <= sys.version_info[:2] <= (3, 14):
        raise RuntimeError(f"hace falta Python 3.12, 3.13 o 3.14 y este es {sys.version.split()[0]}")
    programa = raiz / "programa"
    with _sin_vueltas(raiz):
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
    que, raiz = p.parse_args(argv).que, equipo.carpeta("tormentas")
    if que not in EN_MAC:
        return {"estado": _estado, "probar": lambda _raiz: prueba()}.get(que, una_vuelta)(raiz)
    if sys.platform != "darwin":
        p.error("la instalación y el llavero están hechos solo para macOS")
    print(EN_MAC[que](raiz))
    return 0


if __name__ == "__main__":
    sys.exit(main())
