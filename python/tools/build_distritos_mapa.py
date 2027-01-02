"""Construye ``public/assets/distritos/NN.json``: los límites de los distritos, un archivo por departamento.

Usa los mismos límites del INDECI (``enso/data/limites-ign.json.gz``) y la misma proyección que ``public/assets/peru-map.json``
(``tools.build_peru_map``), así los dos se superponen. Es la versión para acercarse a un departamento: ``historico/mapa.json``
trae los 1 891 distritos juntos, simplificados a 2 km, y ahí los distritos chicos de Lima quedan como un cuadrado.

Escribe también ``public/assets/distritos-cerca/NN.json``, los mismos límites a unos 55 m, para mirar un distrito o una ciudad:
con los otros, entre dos distritos vecinos quedaba una cuña blanca de dos kilómetros. Pesan el triple y se piden solo de cerca.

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
OUT_CERCA = OUT.with_name("distritos-cerca")
#: Tolerancia de simplificación, en grados: unos 440 m. En Lima metropolitana y Callao, que se dibujan más de cerca, 110 m.
TOL, TOL_CAPITAL = 0.004, 0.001
CAPITAL = ("1501", "0701")
#: Decimales de píxel del mapa del país: un centésimo son 28 metros.
ESCALA = 100
#: Lo mismo para mirar de cerca: unos 55 m y un milésimo.
TOL_CERCA, ESCALA_CERCA = 0.0005, 1000


def trazo(anillo: list[tuple[float, float]], decimales: int = ESCALA) -> str:
    """Un anillo como trazo SVG relativo, sin puntos repetidos."""
    p = [(round(x * decimales), round(y * decimales)) for x, y in anillo]
    pasos = [f"{(b[0] - a[0]) / decimales:g} {(b[1] - a[1]) / decimales:g}" for a, b in zip(p, p[1:]) if a != b]
    return f"M{p[0][0] / decimales:g} {p[0][1] / decimales:g}l{' '.join(pasos)}z"


def dibuja(codigo: str, polys: list, escala: int, cerca: bool = False) -> str:
    tol = (TOL_CERCA if cerca else TOL_CAPITAL if codigo.startswith(CAPITAL) else TOL) * K
    enteros = [_ring(p[0], escala) for p in polys]
    simples = [s for s in (_dp(r, tol) for r in enteros) if len(s) >= 4]
    return "".join(trazo(r, ESCALA_CERCA if cerca else ESCALA) for r in simples or enteros)


def build(src: Path = SRC, cerca: bool = False) -> dict[str, dict]:
    data = json.loads(gzip.decompress(src.read_bytes()))
    por_departamento: dict[str, dict[str, str]] = defaultdict(dict)
    for codigo, d in sorted(data["districts"].items()):
        por_departamento[codigo[:2]][codigo] = dibuja(codigo, d["polys"], data["scale"], cerca)
    return {k: {"source": data["source"], "generatedBy": "python -m tools.build_distritos_mapa", "districts": v}
            for k, v in por_departamento.items()}


def escribe(out: Path, docs: dict[str, dict]) -> None:
    out.mkdir(parents=True, exist_ok=True)
    for k, doc in docs.items():
        (out / f"{k}.json").write_text(json.dumps(doc, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")
    print(f"{out}: {len(docs)} departamentos, {sum(len(d['districts']) for d in docs.values())} distritos")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--out", type=Path, default=OUT)
    ap.add_argument("--out-cerca", type=Path, default=OUT_CERCA)
    args = ap.parse_args()
    escribe(args.out, build())
    escribe(args.out_cerca, build(cerca=True))


if __name__ == "__main__":
    main()
