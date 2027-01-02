"""Deja listo para la página el archivo que arma la corrida diaria de los visores de alimentos.

    cd python && python -m tools.tablero_visores ~/corrida/datos-visor.json

Quita lo que la página no usa y la regla de compra que arma la corrida (con precios y fechas: en un sitio público se lee como un consejo), se niega a publicar una ruta de archivo o un correo, y no cambia un archivo más nuevo por uno más viejo.
Si los números cumplen las reglas de cada dibujo lo dice ``visores-documento.js``, que corre en la prueba y en la página.
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

DESTINO = Path(__file__).resolve().parents[2] / "public" / "assets" / "tablero" / "visores" / "datos.json"
SOBRAN = ("variables", "avisos")
ADENTRO = re.compile(r"[\w-]+/[\w./-]+\.\w{2,5}\b|\b[\w-]+\.(?:csv|py|mjs|parquet)\b|[\w.]+@[\w-]+\.\w+|/mnt/|https?://")


def _textos(x):
    if isinstance(x, dict):
        x = list(x.values())
    if isinstance(x, list):
        return [t for y in x for t in _textos(y)]
    return [x] if isinstance(x, str) else []


def _sin_regla(historia: dict | None) -> dict | None:
    """La historia sin la regla de compra. Sin veces parecidas no hay nada que quitar."""
    if not (historia and historia.get("parecidas")):
        return historia
    return {**historia, "parecidas": {k: v for k, v in historia["parecidas"].items() if k != "gatillo"}}


def limpia(doc: dict) -> dict:
    """El documento sin lo que sobra. Falla si algún texto lleva una ruta, un correo o una dirección."""
    sale = {k: v for k, v in doc.items() if k not in SOBRAN}
    sale["pruebas"] = {k: v for k, v in doc["pruebas"].items() if k != "nota"}
    if "historia" in doc:
        sale["historia"] = _sin_regla(doc["historia"])
    malos = [t for t in _textos(sale) if ADENTRO.search(t)]
    if malos:
        raise ValueError(f"no se publica: {malos[0][:120]!r} lleva una ruta, un correo o una dirección")
    return sale


def escribe(doc: dict, destino: Path = DESTINO) -> bool:
    """Escribe el archivo. Devuelve si cambió algo."""
    nuevo = json.dumps(limpia(doc), ensure_ascii=False, separators=(",", ":"), sort_keys=True) + "\n"
    antes = destino.read_text(encoding="utf-8") if destino.exists() else ""
    if antes and json.loads(antes)["hoy"] > doc["hoy"]:
        raise ValueError(f"lo publicado es del {json.loads(antes)['hoy']}, más nuevo que lo que llega: {doc['hoy']}")
    destino.write_text(nuevo, encoding="utf-8")
    return nuevo != antes


if __name__ == "__main__":
    print("cambió" if escribe(json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))) else "igual")
