"""Escribe ``public/admin/tablero-distritos.json``: la caja de cada distrito, para que la consola del tablero avise si las
coordenadas de una sede caen fuera del distrito declarado.

Cajas y no polígonos: medido con 600 puntos al azar, la caja pesa 25 KB comprimida, no da falsas alarmas y nota el 90 %
de los puntos puestos en un distrito vecino de la misma provincia; los polígonos simplificados a 1 km notan el 99,8 %,
pero pesan 142 KB y alarman en falso en el 7 %. Es un aviso que no bloquea: una falsa alarma cuesta más que una omisión.

Uso: python -m tools.tablero_distritos
"""

from __future__ import annotations

import gzip
import json
import math
from pathlib import Path

from enso.limites import DATA

SALIDA = Path(__file__).resolve().parents[2] / "public" / "admin" / "tablero-distritos.json"


def cajas() -> dict[str, list[int]]:
    """UBIGEO → [oeste, sur, este, norte] en milésimas de grado, redondeadas hacia afuera."""
    distritos = json.loads(gzip.decompress(DATA.read_bytes()))["districts"]
    return {k: [math.floor(d["bbox"][0] / 10), math.floor(d["bbox"][1] / 10), math.ceil(d["bbox"][2] / 10), math.ceil(d["bbox"][3] / 10)]
            for k, d in sorted(distritos.items())}


def texto() -> str:
    return json.dumps(cajas(), separators=(",", ":")) + "\n"


if __name__ == "__main__":
    SALIDA.write_text(texto(), encoding="utf-8")
    print(f"{SALIDA.name}: {len(cajas())} distritos")
