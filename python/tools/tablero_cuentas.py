"""Genera las cuentas del tablero estratégico: contraseñas al azar y el secreto ``TABLERO_USERS`` con sus hashes.

Las contraseñas se escriben solo en ``--out`` (fuera del repositorio) para repartirlas; el secreto lleva únicamente
hashes, con el mismo formato que la consola de lugares (``tools.geo_users``). Una cuenta puede tener varios roles.
Use nombres de función (``canales1``), no de personas: el usuario queda como autor de cada registro.

Uso:
    python -m tools.tablero_cuentas --out DIR --cuenta canales1=canales --cuenta jefatura=lectura,seguimiento
        [--conservar DIR/TABLERO_USERS.json]

``--conservar`` parte de un secreto anterior: agrega o renueva solo las cuentas pedidas. Sale con 0 si las escribió, 2
si algo de lo pedido no vale y 3 si el secreto no cabe en Cloudflare.
"""

from __future__ import annotations

import argparse
import csv
import json
import os
import re
import sys
from pathlib import Path

from tools.geo_users import hash_password, new_password

ROLES = ("lectura", "canales", "mantenimiento", "personas", "seguridad", "gestion_riesgo", "seguimiento", "externo", "pedir_datos", "admin")
MAX_SECRETO = 5 * 1024
REPO = Path(__file__).resolve().parents[2]


def leer_cuenta(texto: str) -> tuple[str, list[str]]:
    """«canales1=canales,lectura» → («canales1», [«canales», «lectura»])."""
    nombre, _, roles = texto.partition("=")
    lista = [r for r in roles.split(",") if r]
    if not re.fullmatch(r"[a-z0-9._-]{3,32}", nombre):
        raise ValueError(f"«{nombre}»: el usuario lleva de 3 a 32 minúsculas, números, puntos o guiones")
    if not lista or (malos := [r for r in lista if r not in ROLES]):
        raise ValueError(f"«{texto}»: roles desconocidos o ausentes {malos if lista else ''}; valen {', '.join(ROLES)}")
    return nombre, lista


def generar(pedidas: list[tuple[str, list[str]]], anteriores: dict | None = None) -> tuple[dict, list[tuple[str, str, str]]]:
    """(secreto, [(usuario, roles, contraseña)] de las cuentas nuevas o renovadas)."""
    cuentas, nuevas = dict(anteriores or {}), []
    for nombre, roles in pedidas:
        clave = new_password()
        cuentas[nombre] = {"hash": hash_password(clave), "roles": roles}
        nuevas.append((nombre, " ".join(roles), clave))
    return cuentas, nuevas


def escribir(carpeta: Path, secreto: str, nuevas: list[tuple[str, str, str]]) -> None:
    carpeta.mkdir(parents=True, exist_ok=True)
    claves = carpeta / "contrasenas-tablero-PRIVADO.csv"
    # Con 0600 desde que se crean: nunca hay un momento en que otro usuario del equipo pueda leerlas.
    abrir = lambda p: os.fdopen(os.open(p, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "w", encoding="utf-8", newline="")  # noqa: E731
    with abrir(carpeta / "TABLERO_USERS.json") as fh:
        fh.write(secreto)
    with abrir(claves) as fh:
        csv.writer(fh).writerows([("usuario", "roles", "contraseña"), *nuevas])


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", type=Path, required=True, help="carpeta fuera del repositorio")
    ap.add_argument("--cuenta", action="append", required=True, metavar="USUARIO=ROL[,ROL]")
    ap.add_argument("--conservar", type=Path, help="TABLERO_USERS.json anterior")
    a = ap.parse_args(argv)
    if a.out.resolve().is_relative_to(REPO):
        print("ERROR: --out debe estar fuera del repositorio, que es público.", file=sys.stderr)
        return 2
    try:
        pedidas = [leer_cuenta(c) for c in a.cuenta]
    except ValueError as e:
        print(f"ERROR: {e}.", file=sys.stderr)
        return 2
    cuentas, nuevas = generar(pedidas, json.loads(a.conservar.read_text(encoding="utf-8")) if a.conservar else None)
    secreto = json.dumps(cuentas, separators=(",", ":"), sort_keys=True)
    if len(secreto.encode()) > MAX_SECRETO:
        print(f"ERROR: el secreto ocupa {len(secreto.encode())} bytes y Cloudflare admite 5 KB por variable.", file=sys.stderr)
        return 3
    escribir(a.out, secreto, nuevas)
    print(f"{len(cuentas)} cuentas en {a.out / 'TABLERO_USERS.json'} (solo hashes); {len(nuevas)} contraseñas nuevas, aparte.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
