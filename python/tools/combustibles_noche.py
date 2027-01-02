"""Guarda las cuentas de GLP de esta noche, del Excel que ``scripts/combustibles-precios.sh`` acaba de bajar. No pide nada a OSINERGMIN.

    cd python
    python -m tools.combustibles_noche Ultimos-Precios-Registrados-EVPC.xlsx          # cuenta, guarda y sube
    python -m tools.combustibles_noche Ultimos-Precios-Registrados-EVPC.xlsx --mira   # cuenta y no guarda nada
    python -m tools.combustibles_noche                                                # sube lo que quedó esperando
    python -m tools.combustibles_noche --rehace 2027-03-05                            # estima ese día con lo guardado

La copia se escribe primero en esta máquina (``PENDIENTES``) y de ahí sube a ``glp-noche.json``, en la rama data-combustibles: sin red, la
noche espera y va con la siguiente. Hasta ``ABRE`` no sube nada, porque enero de 2027 se juzga a ciegas. Aquí solo se dicen totales del país.
El recolector del Perú la corre a las 0:20 (``tools/collector_noche.py``), con otro repositorio en ``ENSO_GLP_NOCHE_GIT``.
Código de salida: 0, o 1 si algo no se guardó o no subió, con el motivo. El interruptor es ``config/glp-noche.json``.
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import tempfile
import zipfile
from contextlib import suppress
from datetime import date, datetime
from pathlib import Path
from typing import Callable
from xml.etree import ElementTree as ET
from zoneinfo import ZoneInfo

from enso.tablero import combustibles_noche as noche
from enso.tablero.combustibles_precios import LecturaCaida, indice_ubigeo

from .combustibles_precios import UBIGEO, celdas

RAIZ = Path(__file__).resolve().parents[2]
RAMA, ARCHIVO = "data-combustibles", "glp-noche.json"
#: El primer día que algo sube. La prueba de enero de 2027 termina antes, y nadie debe ver estas cuentas mientras dura.
ABRE = date(2027, 2, 15)
#: Desde cuándo se puede estimar un día: antes, mostraría enero a quien tiene que juzgarlo a ciegas.
SE_ESTIMA = date(2027, 2, 1)
ESPERA_S, INTENTOS = 60, 3


class NoSube(RuntimeError):
    """Git no pudo leer o escribir la rama. La noche queda esperando en esta máquina."""


def pendientes() -> Path:
    return Path(os.environ.get("ENSO_GLP_NOCHE") or Path.home() / ".local/state/observatorio-enso/glp-noche")


def activo(ruta: Path) -> bool:
    """Un interruptor que no se entiende no se toma por encendido ni por apagado: lo dice y para."""
    doc = json.loads(ruta.read_text(encoding="utf-8"))
    if not isinstance(doc, dict) or not {"activo"} <= set(doc) <= {"activo", "equipo"} or any(type(v) is not bool for v in doc.values()):
        raise LecturaCaida("config/glp-noche.json no dice si las cuentas están encendidas")
    return doc["activo"]


def lee(ruta: Path) -> list[dict[str, str | None]]:
    """Solo las cinco columnas que hacen falta, por su nombre. Una fila incompleta llega con None: decide quien cuenta."""
    filas = celdas(ruta)
    cabeza = {valor.strip().upper(): letra for letra, valor in filas[0].items()} if filas else {}
    faltan = [c for c in noche.COLUMNAS if c not in cabeza]
    if faltan:
        raise LecturaCaida("al Excel le falta una columna", ", ".join(faltan))
    return [{c: fila.get(cabeza[c]) for c in noche.COLUMNAS} for fila in filas[1:]]


def _escribe(ruta: Path, texto: str) -> None:
    """Entero o nada: si se corta, queda un temporal que nadie lee."""
    ruta.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile("w", dir=ruta.parent, suffix=".tmp", delete=False, encoding="utf-8") as f:
        f.write(texto)
    os.replace(f.name, ruta)


def guarda(excel: Path, ahora: datetime, mira: bool) -> None:
    cual, una, info = noche.copia(lee(excel), ahora, indice_ubigeo(UBIGEO.read_text(encoding="utf-8")))
    print(f"GLP, noche del {cual}: {info.grifos} grifos, registros hasta {una['hasta']}; filas rotas {info.rotas}, "
          f"futuras {info.futuras}, sin provincia {info.sin_lugar}")
    if not mira:
        _escribe(pendientes() / f"{una['hasta'].replace(':', '')}.json", noche.texto({cual: una}))


def _esperan() -> tuple[dict[Path, tuple[str, dict]], list[Path]]:
    """Lo que falta subir, y los archivos dañados. Más de ``GUARDA`` no caben en la rama: los más viejos no se miran."""
    sanos, rotos = {}, []
    for ruta in sorted(pendientes().glob("*.json"))[-noche.GUARDA:]:
        try:
            (par,) = noche.abre(ruta.read_text(encoding="utf-8")).items()
            sanos[ruta] = par
        except (noche.NoSeEntiende, ValueError):
            rotos.append(ruta)
    return sanos, rotos


def _git(*args: str, entra: str | None = None, env: dict | None = None) -> str:
    try:
        r = subprocess.run(["git", *args], cwd=os.environ.get("ENSO_GLP_NOCHE_GIT") or RAIZ, input=entra, capture_output=True, encoding="utf-8", timeout=ESPERA_S,
                           env={**os.environ, "GIT_TERMINAL_PROMPT": "0", **(env or {})})
    except subprocess.TimeoutExpired:
        raise NoSube(f"git {args[0]} no terminó en {ESPERA_S} segundos") from None
    if r.returncode:
        raise NoSube(f"git {args[0]} falló ({r.returncode})")
    return r.stdout


def _baja() -> tuple[str, str | None]:
    """(commit, texto guardado) de la rama. None solo si el archivo nunca estuvo: si estaba y falta, no se empieza de cero."""
    ref = f"refs/enso/noche-{os.getpid()}"
    try:
        _git("fetch", "-q", "--no-tags", "origin", f"+refs/heads/{RAMA}:{ref}")
        commit = _git("rev-parse", ref).strip()
    finally:
        with suppress(NoSube, OSError):  # una referencia de más no estorba, y no debe tapar lo que falló antes
            _git("update-ref", "-d", ref)
    if _git("ls-tree", commit, "--", ARCHIVO):
        return commit, _git("show", f"{commit}:{ARCHIVO}")
    if _git("log", "-1", "--format=%h", commit, "--", ARCHIVO):
        raise noche.NoSeEntiende(f"{ARCHIVO} estaba en {RAMA} y ya no está")
    return commit, None


def _sube(commit: str, texto: str, ultima: str) -> None:
    """Un commit encima del que se leyó, sin tocar la copia de trabajo ni los otros archivos de la rama, y sin forzar."""
    with tempfile.TemporaryDirectory() as tmp:
        env = {"GIT_INDEX_FILE": str(Path(tmp) / "indice")}
        objeto = _git("hash-object", "-w", "--stdin", entra=texto).strip()
        _git("read-tree", commit, env=env)
        _git("update-index", "--add", "--cacheinfo", f"100644,{objeto},{ARCHIVO}", env=env)
        arbol = _git("write-tree", env=env).strip()
    nuevo = _git("commit-tree", arbol, "-p", commit, "-m", f"datos(glp): cuentas por provincia hasta la noche del {ultima}").strip()
    _git("push", "-q", "origin", f"{nuevo}:refs/heads/{RAMA}")


def _una_vez(esperan: dict[Path, tuple[str, dict]]) -> list[tuple[str, str]]:
    commit, antes = _baja()
    guardadas = noche.abre(antes) if antes is not None else {}
    todas, dudosas = noche.junta(guardadas, esperan.values())
    if todas != guardadas:
        _sube(commit, noche.texto(todas), max(todas))
        print(f"GLP: {len(todas)} noches en {RAMA}, la última es la del {max(todas)}")
    else:
        print("GLP: no hay una noche nueva que subir")
    return dudosas


def _con_reintentos(hace: Callable[[], list[tuple[str, str]]]) -> list[tuple[str, str]]:
    """Otra máquina pudo escribir entre la lectura y la subida: se vuelve a leer y a juntar, no se pisa."""
    for intento in range(1, INTENTOS + 1):
        try:
            return hace()
        except NoSube:
            if intento == INTENTOS:
                raise
    raise AssertionError("no se llega")


def _despeja(hoy: date, esperan: dict[Path, tuple[str, dict]], dudosas: list[tuple[str, str]]) -> None:
    """Lo que ya subió deja de esperar. Una noche dudosa sigue esperando, hasta ``ESPERA_DIAS``."""
    for ruta, (cual, una) in esperan.items():
        if (cual, una["hasta"]) not in dudosas:
            ruta.unlink(missing_ok=True)
            continue
        vieja = (hoy - date.fromisoformat(cual)).days > noche.ESPERA_DIAS
        if vieja:
            ruta.rename(ruta.with_suffix(".dudosa"))
        print(f"GLP: la noche del {cual} no subió: su total de grifos cambió más de {noche.SALTO:.0%} de una noche a otra. "
              f"{'Se aparta como .dudosa' if vieja else 'Espera en esta máquina'}", file=sys.stderr)


def sube(hoy: date) -> int:
    esperan, rotos = _esperan()
    for ruta in rotos:
        ruta.rename(ruta.with_suffix(".rota"))
        print(f"GLP: {ruta.name} estaba dañado y quedó como .rota; las otras noches siguen", file=sys.stderr)
    if not esperan:
        return 1 if rotos else 0
    if hoy < ABRE:
        print(f"GLP: {len(esperan)} copias en esta máquina. Suben desde el {ABRE.isoformat()}, cuando ya se juzgó enero")
        return 1 if rotos else 0
    dudosas = _con_reintentos(lambda: _una_vez(esperan))
    _despeja(hoy, esperan, dudosas)
    return 1 if rotos or dudosas else 0


def estima(dia: date, hoy: date) -> int:
    """Con lo que hay en la rama y lo que espera en esta máquina."""
    if hoy < SE_ESTIMA:
        raise LecturaCaida("enero de 2027 se juzga a ciegas", f"se puede estimar desde el {SE_ESTIMA.isoformat()}")
    _, antes = _baja()
    noches, _ = noche.junta(noche.abre(antes) if antes is not None else {}, _esperan()[0].values())
    sale = noche.rehace(noches, dia)
    if sale is None:
        print(f"No hay ninguna copia de esa noche ni de las tres siguientes: el {dia.isoformat()} queda sin dato", file=sys.stderr)
        return 1
    print(json.dumps(sale, ensure_ascii=False, indent=1))
    return 0


def _corre(args: argparse.Namespace, ahora: datetime) -> int:
    if args.rehace:
        return estima(args.rehace, ahora.date())
    if not activo(RAIZ / "config" / "glp-noche.json"):
        print("GLP: las cuentas de cada noche están apagadas en config/glp-noche.json")
        return 0
    if args.excel:
        guarda(args.excel, ahora, args.mira)
    return 0 if args.mira else sube(ahora.date())


def main(argv: list[str] | None = None, ahora: datetime | None = None) -> int:
    pieza = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    pieza.add_argument("excel", type=Path, nargs="?")
    pieza.add_argument("--mira", action="store_true", help="cuenta y no guarda nada")
    pieza.add_argument("--rehace", type=date.fromisoformat, metavar="AAAA-MM-DD", help="estima un día con lo guardado")
    args = pieza.parse_args(argv)
    try:
        return _corre(args, ahora or datetime.now(ZoneInfo("America/Lima")).replace(tzinfo=None))
    except (LecturaCaida, noche.NoSeEntiende, NoSube) as exc:
        print(f"GLP: {exc}", file=sys.stderr)
    except (OSError, ValueError, LookupError, zipfile.BadZipFile, ET.ParseError, subprocess.SubprocessError) as exc:
        print(f"GLP: no se pudo leer o guardar ({type(exc).__name__})", file=sys.stderr)
    return 1


if __name__ == "__main__":
    sys.exit(main())
