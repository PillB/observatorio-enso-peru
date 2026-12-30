#!/usr/bin/env python3
"""Prueba la clave de la API del SENAMHI desde este equipo y, si el SENAMHI la acepta, la guarda para el recolector.

En la Terminal del equipo del recolector:
    cd ~/"Library/Application Support/ObservatorioENSO/recolector" && .venv/bin/python python/tools/senamhi_clave.py

La pide sin mostrarla, hace una sola consulta (la lista de avisos vigentes) y dice qué contestó el SENAMHI. Solo la guarda, en
el ``.env`` de la instalación (que lee solo este usuario), si contestó 200. ``--quitar`` la borra de ahí.
"""
from __future__ import annotations

import argparse
import getpass
import os
import sys
import tempfile
from pathlib import Path

import httpx

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from enso import senamhi_api, senamhi_copia  # noqa: E402
from enso.fetch import UA, ssl_context  # noqa: E402
from enso.reach import Robots  # noqa: E402
from enso.red_publica import only_public  # noqa: E402
from tools.collector_service import paths  # noqa: E402

QUE_HACER = {
    401: "La clave está mal copiada o no existe. Cópiela otra vez del correo del SENAMHI.",
    403: "La clave existe, pero la dirección de internet de este equipo no está registrada en la cuenta (o la cuenta no tiene "
         "acceso a los avisos). Pida al SENAMHI, en atencionsistemas@senamhi.gob.pe, que registre la de este equipo.",
    429: "Se acabaron las consultas de hoy o de este minuto. Pruebe más tarde.",
}


def guarda(env: Path, clave: str) -> None:
    """Cambia o quita (``clave`` vacía) la línea de la clave. El archivo queda entero o como estaba, y solo de este usuario."""
    lineas = env.read_text(encoding="utf-8-sig").splitlines() if env.exists() else []
    otras = [x for x in lineas if x.strip().removeprefix("export ").partition("=")[0].strip() != senamhi_api.ENV]
    texto = "\n".join([*otras, *([f"{senamhi_api.ENV}={clave}"] if clave else [])]) + "\n"
    fd, nombre = tempfile.mkstemp(dir=env.parent, prefix=".env.")  # nace con permisos 600
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(texto)
        os.replace(nombre, env)
    except OSError:
        Path(nombre).unlink(missing_ok=True)
        raise


def prueba(cliente, clave: str) -> tuple[bool, str]:
    r = senamhi_copia.lee(senamhi_copia.pedidor(cliente, Robots(cliente), clave), senamhi_api.PATHS[0], clave)
    if r["body"]:
        return True, "El SENAMHI aceptó la clave desde este equipo."
    return False, QUE_HACER.get(r["status"], f"No se pudo probar: {r['error']}.")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--quitar", action="store_true", help="borrar la clave guardada")
    env = paths()["env"]
    if ap.parse_args(argv).quitar:
        guarda(env, "")
        print("Clave borrada. El recolector sigue con las fuentes de siempre.")
        return 0
    clave = getpass.getpass("Clave del SENAMHI (no se verá al pegarla): ").strip()
    if not clave.isalnum():
        print("Eso no parece una clave: solo lleva letras y números. No se guardó nada.")
        return 2
    with only_public(httpx.Client(timeout=30.0, headers={"User-Agent": UA}, verify=ssl_context())) as cliente:
        sirve, texto = prueba(cliente, clave)
    print(texto)
    if not sirve:
        print("No se guardó nada.")
        return 1
    guarda(env, clave)
    print("Clave guardada. El recolector la usará desde esta noche.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
