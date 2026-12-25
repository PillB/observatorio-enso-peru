"""Valida un documento de estaciones contra su esquema. Uso: python docs/estaciones/validar.py pluviometros|desbordes ARCHIVO"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import NoReturn

from jsonschema import Draft202012Validator


def _no_es_json(constante: str) -> NoReturn:
    raise ValueError(f"trae {constante}, que no es JSON: un lector de JavaScript se cae")


def lee(ruta: Path) -> object:
    """El documento. Python acepta `NaN` e `Infinity`; el estándar y los navegadores no."""
    return json.loads(ruta.read_text(encoding="utf-8"), parse_constant=_no_es_json)


def errores(nombre: str, doc: object) -> list[str]:
    esquema = json.loads(Path(__file__).with_name(f"{nombre}.schema.json").read_text(encoding="utf-8"))
    return [f"/{'/'.join(map(str, e.absolute_path))}: {e.message[:200]}" for e in Draft202012Validator(esquema).iter_errors(doc)]


def principal(nombre: str, ruta: str) -> int:
    try:
        fallas = errores(nombre, lee(Path(ruta)))
    except ValueError as e:
        fallas = [str(e)]
    for f in fallas[:20]:
        # El mensaje cita el documento, que trae nombres de la fuente: un salto de línea abriría otra orden de Actions.
        print(f"::error::{nombre}: {f}".replace("%", "%25").replace("\r", "%0D").replace("\n", "%0A"))
    print(f"{nombre}: {'no cumple' if fallas else 'cumple'} el esquema")
    return 1 if fallas else 0


if __name__ == "__main__":
    sys.exit(principal(*sys.argv[1:]) if len(sys.argv) == 3 else __doc__)
