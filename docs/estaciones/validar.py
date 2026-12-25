"""Valida un documento de estaciones contra su esquema. Uso: python docs/estaciones/validar.py pluviometros|desbordes ARCHIVO"""

from __future__ import annotations

import json
import sys
from pathlib import Path

from jsonschema import Draft202012Validator


def errores(nombre: str, doc: object) -> list[str]:
    esquema = json.loads(Path(__file__).with_name(f"{nombre}.schema.json").read_text(encoding="utf-8"))
    return [f"/{'/'.join(map(str, e.absolute_path))}: {e.message[:200]}" for e in Draft202012Validator(esquema).iter_errors(doc)]


if __name__ == "__main__":
    fallas = errores(sys.argv[1], json.loads(Path(sys.argv[2]).read_text(encoding="utf-8")))
    for f in fallas[:20]:
        print(f"::error::{sys.argv[1]}: {f}")
    print(f"{sys.argv[1]}: {'no cumple' if fallas else 'cumple'} el esquema")
    sys.exit(1 if fallas else 0)
