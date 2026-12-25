"""Construye ``public/assets/distritos/NN.json``: los límites de los distritos, un archivo por departamento.

Usa los mismos límites del INDECI (``enso/data/limites-ign.json.gz``) y la misma proyección que ``public/assets/peru-map.json``
(``tools.build_peru_map``), así los dos se superponen. Es la versión para acercarse a un departamento: ``historico/mapa.json``
trae los 1 891 distritos juntos, simplificados a 2 km, y ahí los distritos chicos de Lima quedan como un cuadrado.

Uso:
    python -m tools.build_distritos_mapa
"""

from __future__ import annotations

import argparse
import gzip
import json
from collections import defaultdict
from pathlib import Path

from tools.build_peru_map import K, SRC, _dp, _ring

OUT = Path(__file__).resolve().parents[2] / "public" / "assets" / "distritos"
#: Tolerancia de simplificación, en grados: unos 440 m. En Lima metropolitana y Callao, que se dibujan más de cerca, 110 m.
TOL, TOL_CAPITAL = 0.004, 0.001
CAPITAL = ("1501", "0701")
#: Decimales de píxel del mapa del país: un centésimo son 28 metros.
ESCALA = 100


def trazo(anillo: list[tuple[float, float]]) -> str:
    """Un anillo como trazo SVG relativo, sin puntos repetidos."""
    p = [(round(x * ESCALA), round(y * ESCALA)) for x, y in anillo]
    pasos = [f"{(b[0] - a[0]) / ESCALA:g} {(b[1] - a[1]) / ESCALA:g}" for a, b in zip(p, p[1:]) if a != b]
    return f"M{p[0][0] / ESCALA:g} {p[0][1] / ESCALA:g}l{' '.join(pasos)}z"


def dibuja(codigo: str, polys: list, escala: int) -> str:
    tol = (TOL_CAPITAL if codigo.startswith(CAPITAL) else TOL) * K
    enteros = [_ring(p[0], escala) for p in polys]
    simples = [s for s in (_dp(r, tol) for r in enteros) if len(s) >= 4]
    return "".join(trazo(r) for r in simples or enteros)


def build(src: Path = SRC) -> dict[str, dict]:
    data = json.loads(gzip.decompress(src.read_bytes()))
    por_departamento: dict[str, dict[str, str]] = defaultdict(dict)
    for codigo, d in sorted(data["districts"].items()):
        por_departamento[codigo[:2]][codigo] = dibuja(codigo, d["polys"], data["scale"])
    return {k: {"source": data["source"], "generatedBy": "python -m tools.build_distritos_mapa", "districts": v}
            for k, v in por_departamento.items()}


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--out", type=Path, default=OUT)
    args = ap.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    out = build()
    for k, doc in out.items():
        (args.out / f"{k}.json").write_text(json.dumps(doc, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")
    print(f"{args.out}: {len(out)} departamentos, {sum(len(d['districts']) for d in out.values())} distritos")


if __name__ == "__main__":
    main()
