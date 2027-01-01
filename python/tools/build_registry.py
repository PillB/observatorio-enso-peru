"""Genera ``registry/sources.json`` (registro único de fuentes) y ``registry/RUTAS.md``, y los valida.

Uso:
    python -m tools.build_registry [--check]   # --check: falla si el archivo no está al día
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from enso import candidatas, registry, rutas  # noqa: E402

RUTAS = registry.REGISTRY.with_name("RUTAS.md")


def render(reg: dict) -> str:
    return json.dumps(reg, ensure_ascii=False, indent=1) + "\n"


def render_rutas(reg: dict, reach: Path = registry.REACHABILITY) -> str:
    """``registry/RUTAS.md``: la ruta de cada fuente que no responde en todas partes (``enso.rutas``)."""
    return rutas.escribe(reg, registry.load_reachability(reach), candidatas.carga())


def _viejos(out: Path, old, reg: dict, a_rutas: Path, en_ruta: str) -> list[Path]:
    """Los archivos que no son lo que saldría hoy."""
    al_dia = {out: old is not None and render(old) == render(reg),
              a_rutas: a_rutas.exists() and a_rutas.read_text(encoding="utf-8") == en_ruta}
    return [f for f, bien in al_dia.items() if not bien]


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--out", type=Path, default=registry.REGISTRY)
    a = ap.parse_args(argv)
    old = json.loads(a.out.read_text(encoding="utf-8")) if a.out.exists() else None
    reg = registry.build()
    if old and {k: v for k, v in old.items() if k != "generated_at"} == {k: v for k, v in reg.items() if k != "generated_at"}:
        reg["generated_at"] = old["generated_at"]  # sin cambios: no se reescribe la fecha
    errs = registry.validate(reg) + candidatas.valida(candidatas.carga())
    a_rutas, en_ruta = a.out.with_name(RUTAS.name), render_rutas(reg)
    for e in errs:
        print(f"[error] {e}")
    if a.check:
        viejos = _viejos(a.out, old, reg, a_rutas, en_ruta)
        for f in viejos:
            print(f"{f} no está al día: corre python -m tools.build_registry")
        return 1 if errs or viejos else 0
    a.out.parent.mkdir(parents=True, exist_ok=True)
    a.out.write_text(render(reg), encoding="utf-8")
    a_rutas.write_text(en_ruta, encoding="utf-8")
    by: dict[str, int] = {}
    for s in reg["sources"]:
        by[s["geoblock"]["status"]] = by.get(s["geoblock"]["status"], 0) + 1
    robots: dict[str, int] = {}
    for v in registry.url_robots(reg).values():
        robots[v] = robots.get(v, 0) + 1
    print(f"{a.out}: {len(reg['sources'])} fuentes; " + ", ".join(f"{k} {v}" for k, v in sorted(by.items()))
          + "; robots.txt por URL: " + ", ".join(f"{k} {v}" for k, v in sorted(robots.items())))
    return 1 if errs else 0


if __name__ == "__main__":
    raise SystemExit(main())
