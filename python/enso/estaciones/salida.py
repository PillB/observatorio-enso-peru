"""Lo que las dos corridas escriben: el documento y los avisos de la bitácora de Actions."""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any


def anota(nivel: str, texto: str) -> None:
    """Una anotación de Actions. El texto puede traer nombres de la fuente: un salto de línea abriría otra orden."""
    limpio = texto.replace("%", "%25").replace("\r", "%0D").replace("\n", "%0A")
    print(f"::{nivel}::{limpio}", file=sys.stderr if nivel == "error" else sys.stdout)


def escribe(ruta: Path, doc: dict[str, Any]) -> None:
    """`NaN` no es JSON: quien lee en JavaScript se caería. Aquí falla antes de escribir."""
    ruta.write_text(json.dumps(doc, ensure_ascii=False, indent=1, allow_nan=False) + "\n", encoding="utf-8")
