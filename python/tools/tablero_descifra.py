"""Lee los indicadores cifrados del Tablero sin el sitio: con un respaldo de la base y la llave guardada.

Para cuando el sitio no está o no abre. No usa nada del código del sitio: si ese código se rompe, esto sigue sirviendo.

    npx wrangler d1 export enso-tablero --remote --output tablero.sql
    python -m tools.tablero_descifra tablero.sql --salida indicadores.csv

Pide la llave sin mostrarla; también la toma de la variable TABLERO_CIFRADO. La salida no va cifrada: bórrela al terminar.
Sale con 1 si algún valor no abre, y dice cuál y por qué; los demás se escriben igual.
"""

from __future__ import annotations

import argparse
import base64
import binascii
import csv
import getpass
import hashlib
import json
import os
import re
import sqlite3
import sys
from pathlib import Path

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

COLUMNAS = ["id", "revision", "fecha_utc", "nombre", "valor", "unidad", "comentario", "visible", "autor"]
FILAS = "SELECT demo, tipo, id, rev, corte, autor, cuerpo FROM {} WHERE tipo = 'indicador' ORDER BY id, rev"
APARTADOS = "indicadores_apartados"  # lo que no se podía leer cuando se empezó de nuevo sin la llave


def llaves(texto: str) -> dict[str, AESGCM]:
    """Las llaves del secreto por su huella. Una mal escrita detiene todo: con ella faltarían valores sin decirlo."""
    todas = {}
    for i, una in enumerate(re.split(r"[\s,]+", texto.strip()), 1):
        m = re.fullmatch(r"tablero1_([A-Za-z0-9_-]{43})", una)
        if not m:
            raise ValueError(f"la llave número {i} no está entera: empieza con «tablero1_» y tiene 52 caracteres")
        cruda = base64.urlsafe_b64decode(m[1] + "=")
        todas[hashlib.sha256(b"tablero-cifrado/1:" + cruda).hexdigest()[:12]] = AESGCM(cruda)
    return todas


def abre(fila: sqlite3.Row, puestas: dict[str, AESGCM]) -> dict:
    """Lo que se escribió en una revisión. Lanza ``ValueError`` con el motivo."""
    try:
        cuerpo = json.loads(fila["cuerpo"])
        if "cif" not in cuerpo:
            return cuerpo
        if cuerpo["k"] not in puestas:
            raise ValueError(f"falta la llave {cuerpo['k']}")
        atado = json.dumps(["tablero-cifrado/1", *(fila[c] for c in ("demo", "tipo", "id", "rev", "corte", "autor"))], ensure_ascii=False, separators=(",", ":"))
        claro = puestas[cuerpo["k"]].decrypt(base64.b64decode(cuerpo["n"]), base64.b64decode(cuerpo["c"]), atado.encode())
        return json.loads(claro)
    except (InvalidTag, KeyError, TypeError, binascii.Error, json.JSONDecodeError):
        raise ValueError("está dañada o alguien la cambió") from None


def lee(sql: str) -> list[sqlite3.Row]:
    base = sqlite3.connect(":memory:")
    base.row_factory = sqlite3.Row
    base.executescript(sql)
    hay = base.execute("SELECT 1 FROM sqlite_master WHERE name = ?", [APARTADOS]).fetchone()
    return [f for tabla in ("registros", *([APARTADOS] if hay else [])) for f in base.execute(FILAS.format(tabla))]


def descifra(sql: str, texto: str) -> tuple[list[dict], list[str]]:
    """Las revisiones a la vista y lo que no abrió, con su motivo."""
    puestas, buenas, malas = llaves(texto), [], []
    for f in lee(sql):
        try:
            r = abre(f, puestas)
        except ValueError as e:
            malas.append(f"{f['id']}, revisión {f['rev']}: {e}")
            continue
        buenas.append({"id": f["id"], "revision": f["rev"], "fecha_utc": f["corte"], "autor": f["autor"], **{c: r.get(c) for c in ("nombre", "valor", "unidad", "comentario", "visible")}})
    return buenas, malas


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="Lee los indicadores cifrados del Tablero desde un respaldo de la base.")
    p.add_argument("respaldo", type=Path, help="el archivo .sql de «wrangler d1 export»")
    p.add_argument("--salida", type=Path, required=True, help="el CSV que se escribe, sin cifrar")
    a = p.parse_args(argv)
    try:
        buenas, malas = descifra(a.respaldo.read_text("utf-8"), os.environ.get("TABLERO_CIFRADO") or getpass.getpass("Llave: "))
    except (OSError, ValueError, sqlite3.Error) as e:
        print(f"No se escribió nada: {e}", file=sys.stderr)
        return 1
    with a.salida.open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, COLUMNAS)
        w.writeheader()
        w.writerows(buenas)
    print(f"{len(buenas)} valores en {a.salida}. El archivo no va cifrado: bórrelo al terminar.")
    for m in malas:
        print(f"No abrió {m}", file=sys.stderr)
    return 1 if malas else 0


if __name__ == "__main__":
    sys.exit(main())
