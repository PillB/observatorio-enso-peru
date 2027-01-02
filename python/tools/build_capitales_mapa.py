"""Construye ``public/assets/capitales.json``: el nombre de cada distrito y dónde queda su capital.

Con esto un mapa puede acercarse del departamento al distrito y a su ciudad. Usa la misma proyección que ``peru-map.json``
(``tools.build_peru_map``) y los límites del INDECI, así el punto cae en el dibujo. Donde la fuente ubica la capital fuera de su
propio distrito, o no la ubica, el punto lleva una marca: la página dice entonces que es aproximado.

Uso:
    python -m tools.build_capitales_mapa
"""

from __future__ import annotations

import argparse
import gzip
import json
from pathlib import Path

from tools.build_peru_map import SRC, _ring, project

RAIZ = Path(__file__).resolve().parents[2]
UBIGEO = RAIZ / "python" / "enso" / "data" / "ubigeo.json"
OUT = RAIZ / "public" / "assets" / "capitales.json"


def dentro(x: float, y: float, anillo: list[tuple[float, float]]) -> bool:
    """¿Está el punto en el anillo? Cuenta los bordes que cruza una línea hacia la derecha."""
    cruza = False
    for (x1, y1), (x2, y2) in zip(anillo, anillo[1:] + anillo[:1]):
        if (y1 > y) != (y2 > y) and x < (x2 - x1) * (y - y1) / (y2 - y1) + x1:
            cruza = not cruza
    return cruza


def fila(d: dict, polys: list, escala: int) -> list:
    """``[nombre, capital, x, y]`` y un 1 al final si el punto es aproximado."""
    x, y = project(d["lon"], d["lat"])
    suyo = "point" not in d and any(dentro(x, y, _ring(p[0], escala)) for p in polys)
    return [d["name"], d["capital"], round(x, 2), round(y, 2), *([] if suyo else [1])]


def build(src: Path = SRC, ubigeo: Path = UBIGEO) -> dict:
    limites, lugares = json.loads(gzip.decompress(src.read_bytes())), json.loads(ubigeo.read_text(encoding="utf-8"))
    distritos = {d["ubigeo"]: fila(d, limites["districts"].get(d["ubigeo"], {"polys": []})["polys"], limites["scale"]) for d in lugares["districts"]}
    return {"source": lugares["source"], "generatedBy": "python -m tools.build_capitales_mapa", "fields": ["nombre", "capital", "x", "y", "aproximado"], "districts": distritos}


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--out", type=Path, default=OUT)
    args = ap.parse_args()
    doc = build()
    args.out.write_text(json.dumps(doc, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")
    print(f"{args.out}: {len(doc['districts'])} distritos, {sum(len(f) == 5 for f in doc['districts'].values())} con la capital aproximada")


if __name__ == "__main__":
    main()
