"""Guardar sin que un corte de luz deje medio archivo, y mudar archivos a un disco externo sin perder ninguno.

Lo usan los programas que corren solos en una computadora (``tools/equipo.py``) y el archivo de las tormentas. No necesita
instalar nada: Python 3.9 o más nuevo."""
from __future__ import annotations

import contextlib
import hashlib
import json
import os
import uuid
from pathlib import Path
from typing import Iterator, Optional

try:
    import fcntl
except ImportError:  # Windows
    fcntl = None

MARCA = "observatorio-enso.json"
#: Cómo se llama lo que todavía no está entero. Después de un corte pueden quedar: ``barre`` los borra.
APARTE = ".parcial"


def al_disco(f) -> None:
    """Hasta el plato y no solo hasta la memoria del disco: en macOS ``fsync`` no alcanza y hay que pedir F_FULLFSYNC."""
    f.flush()
    entero = getattr(fcntl, "F_FULLFSYNC", None)
    try:
        if entero is None:
            raise OSError
        fcntl.fcntl(f.fileno(), entero)
    except OSError:  # otro sistema, o un disco externo que no sabe hacerlo
        os.fsync(f.fileno())


def _nombres_al_disco(carpeta: Path) -> None:
    """Los nombres se guardan aparte del contenido: sin esto, un corte puede dejar el archivo entero y sin su nombre."""
    with contextlib.suppress(OSError):  # Windows no abre carpetas, y hay discos que no saben hacerlo
        f = os.open(carpeta, os.O_RDONLY)
        try:
            os.fsync(f)
        finally:
            os.close(f)


@contextlib.contextmanager
def borrador(donde: Path) -> Iterator[Path]:
    """Entero o nada: se escribe aparte y solo toma su nombre si todo salió bien."""
    donde.parent.mkdir(parents=True, exist_ok=True)
    aparte = donde.with_name(donde.name + APARTE)
    try:
        yield aparte
        os.replace(aparte, donde)
        _nombres_al_disco(donde.parent)
    finally:
        aparte.unlink(missing_ok=True)


def escribe(donde: Path, cuerpo: bytes) -> None:
    """El contenido llega al disco antes que el cambio de nombre. Al revés, un corte deja un archivo vacío con nombre de bueno."""
    with borrador(donde) as aparte, aparte.open("wb") as f:
        f.write(cuerpo)
        al_disco(f)


def barre(carpeta: Path) -> None:
    """Lo que un corte dejó a medio escribir. Solo con el turno tomado: nadie más está escribiendo. Nunca en un disco externo, donde
    puede haber cosas de la persona."""
    for p in carpeta.rglob(f"*{APARTE}"):
        p.unlink(missing_ok=True)


def sha256(archivo: Path) -> str:
    suma = hashlib.sha256()
    with archivo.open("rb") as f:
        for parte in iter(lambda: f.read(1 << 20), b""):
            suma.update(parte)
    return suma.hexdigest()


# --- el disco externo ------------------------------------------------------------

NUBE = frozenset({"CloudStorage", "Mobile Documents"})


def _no_es_nube(ruta: Path) -> None:
    """Una carpeta que se sincroniza con la nube (Google Drive, iCloud, OneDrive, Dropbox) no sirve: volver a leer la copia lee la de esta computadora,
    así que parecería guardada sin haber subido, y lo original se borraría."""
    for r in (ruta, ruta.resolve()):
        if NUBE & set(r.parts) or r.parts[1:3] == ("Volumes", "GoogleDrive"):
            raise OSError(f"{ruta} se sincroniza con la nube y no es un disco externo: no se puede saber si lo copiado ya subió. Para Google Drive hay "
                          "otra forma, que sí lo comprueba: radar_senamhi.py --drive")


def elige(ruta: Path, nombre: str) -> dict:
    """Marca la carpeta ``nombre`` de un disco para reconocerlo después: otro disco que se llame igual no sirve."""
    if not ruta.is_dir():
        raise RuntimeError(f"no existe {ruta}: ¿está conectado el disco?")
    _no_es_nube(ruta)
    lugar = ruta / nombre
    try:
        marca = json.loads((lugar / MARCA).read_text(encoding="utf-8"))["id"]
    except (OSError, ValueError, KeyError):
        marca = uuid.uuid4().hex
        escribe(lugar / MARCA, json.dumps({"id": marca, "que": nombre}, ensure_ascii=False).encode())
    return {"ruta": str(lugar), "id": marca}


def puesto(disco: Optional[dict]) -> Optional[Path]:
    """La carpeta en el disco elegido, si ahora está conectado. Si está y no se deja leer, falla: devolver nada sería decir que no
    está, y nadie buscaría el permiso que falta."""
    if not disco:
        return None
    _no_es_nube(Path(disco["ruta"]))
    try:
        marca = json.loads((Path(disco["ruta"]) / MARCA).read_text(encoding="utf-8"))["id"]
    except FileNotFoundError:
        return None
    except PermissionError as e:
        raise OSError(f"el disco externo está conectado y macOS no deja usarlo ({e}). El permiso se da en Ajustes del Sistema, Privacidad y "
                      "seguridad, Archivos y carpetas") from e
    except (OSError, ValueError, KeyError, TypeError) as e:
        raise OSError(f"el disco externo está conectado y no se puede leer su marca ({type(e).__name__}: {e})") from e
    return Path(disco["ruta"]) if marca == disco["id"] else None


def copia(origen: Path, destino: Path, suma: str) -> None:
    """Copia al otro disco y lo vuelve a leer de ahí. Falla si no llegó igual; el original no se toca. Al final se guarda otra vez,
    ya con su nombre: un disco externo se puede desconectar en cualquier momento."""
    with borrador(destino) as aparte:
        with origen.open("rb") as de, aparte.open("wb") as a:
            for parte in iter(lambda: de.read(1 << 20), b""):
                a.write(parte)
            al_disco(a)
        if sha256(aparte) != suma:
            raise OSError(f"{origen.name} no llegó igual al disco externo: sigue en esta computadora")
    with destino.open("rb") as f:
        al_disco(f)
