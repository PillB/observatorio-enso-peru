"""El banco de pruebas de las rondas: fallas reales que tuvo este sitio, antes y después de su arreglo.

Un buscador de fallas no se evalúa por cuántas alarmas da, sino por cuántas fallas conocidas halla y cuántas alarmas da
donde no hay nada. Cada caso de ``config/rondas-banco.json`` es una falla ya arreglada: el commit que la tenía (``malo``)
y el que la quitó (``bueno``). Las mismas caminatas se dan en los dos:

* hallada: una alarma que sale en ``malo``, no sale en ``bueno`` y coincide con la ``senal`` del caso;
* falsa: una alarma que sale en ``bueno`` y nadie confirmó como falla (se revisan a mano y se anotan en ``ciertas``).

El grupo ``ajuste`` sirve para mejorar los jueces; el grupo ``examen`` se corre una sola vez, al final, y es el que dice
cuánto halla de verdad.

    python -m tools.rondas.banco --datos ../public/data --grupo ajuste --salida /tmp/banco
"""

from __future__ import annotations

import argparse
import functools
import http.server
import json
import os
import re
import subprocess
import threading
import time
from pathlib import Path

from . import __main__ as ronda
from . import caminata as cam

RAIZ = Path(__file__).resolve().parents[3]
CASOS = RAIZ / "config" / "rondas-banco.json"


def sha(ref: str) -> str:
    return subprocess.check_output(["git", "-C", str(RAIZ), "rev-parse", f"{ref}^{{commit}}"], text=True).strip()


def sitio(ref: str, datos: Path, cache: Path) -> Path:
    """La carpeta ``public/`` de ese commit con los datos de hoy enlazados (el sitio de antes lee los datos de ahora)."""
    d = cache / sha(ref)[:12]
    if not (d / "public" / "data").exists():
        d.mkdir(parents=True, exist_ok=True)
        tar = subprocess.run(["git", "-C", str(RAIZ), "archive", sha(ref), "public"], check=True, capture_output=True).stdout
        subprocess.run(["tar", "-x", "-C", str(d)], input=tar, check=True)
        os.symlink(datos.resolve(), d / "public" / "data")
    return d / "public"


class _Servidor(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *_a) -> None:
        """Sin una línea por archivo."""

    def end_headers(self) -> None:
        self.send_header("Cache-Control", "no-store")
        super().end_headers()


def servir(carpeta: Path):
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(_Servidor, directory=str(carpeta)))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv, f"http://127.0.0.1:{srv.server_address[1]}/"


def alarmas(carpeta: Path, o: argparse.Namespace) -> dict:
    """Las firmas que dan las caminatas en un sitio, con su detalle, y cuánto costó."""
    srv, base = servir(carpeta)
    args = {"base": base, "caminatas": o.caminatas, "largo": o.largo, "semilla": o.semilla, "hasta": time.time() + 1800, "procesos": o.procesos, "repaso": [t for t in o.repaso.split(",") if t],
            "jueces": list(cam.TODOS), "presupuesto": 0, "solo_clics": False, "solo_buen_clima": False, "confirmar": False, "en_vivo": False}
    try:
        t = ronda.correr(args)
    finally:
        srv.shutdown()
    return {"firmas": {f.firma: f"{f.juez} · #/{f.vista} · {f.detalle}" for f in t["distintas"]}, "pasos": t["pasos"], "segundos": t["segundos"], "rotas": t["rotas"]}


def evaluar(caso: dict, malo: dict, bueno: dict) -> dict:
    solo = {k: v for k, v in malo["firmas"].items() if k not in bueno["firmas"]}
    halla = sorted(v for v in solo.values() if re.search(caso["senal"], v, re.I))
    return {"id": caso["id"], "hallada": bool(halla), "con": halla[:3], "otras": len(solo) - len(halla)}


def correr(casos: list[dict], o: argparse.Namespace) -> dict:
    hechos: dict[str, dict] = {}

    def de(ref: str) -> dict:
        k = sha(ref)
        if k not in hechos:
            hechos[k] = alarmas(sitio(ref, Path(o.datos), Path(o.cache)), o)
        return hechos[k]
    filas = []
    for c in casos:
        filas.append(evaluar(c, de(c["malo"]), de(c["bueno"])))
        print(json.dumps(filas[-1], ensure_ascii=False), flush=True)
    buenos = {sha(c["bueno"]) for c in casos}
    return {"casos": filas, "halladas": sum(f["hallada"] for f in filas), "de": len(filas), "alarmas_en_buenos": _sin_confirmar(casos, [hechos[k] for k in buenos]),
            "sitios_buenos": len(buenos), "pasos": sum(h["pasos"] for h in hechos.values()), "segundos": round(sum(h["segundos"] for h in hechos.values()), 1)}


def _sin_confirmar(casos: list[dict], buenos: list[dict]) -> list[str]:
    """Las alarmas en sitios buenos que nadie confirmó todavía como fallas de verdad."""
    ciertas = "|".join(x for c in casos for x in c.get("ciertas", [])) or "(?!)"
    return sorted({v for h in buenos for v in h["firmas"].values() if not re.search(ciertas, v, re.I)})


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--datos", default=str(RAIZ / "public" / "data"))
    ap.add_argument("--cache", default="/tmp/rondas-banco")
    ap.add_argument("--grupo", choices=["ajuste", "examen"], default="ajuste")
    ap.add_argument("--solo", help="ids separados por comas")
    ap.add_argument("--caminatas", type=int, default=12)
    ap.add_argument("--largo", type=int, default=15)
    ap.add_argument("--repaso", default="")
    ap.add_argument("--semilla", type=int, default=5000)
    ap.add_argument("--procesos", type=int, default=os.cpu_count() or 2)
    ap.add_argument("--salida", default="/tmp/banco.json")
    o = ap.parse_args(argv)
    casos = [c for c in json.loads(CASOS.read_text(encoding="utf-8"))["casos"] if c["grupo"] == o.grupo and (not o.solo or c["id"] in o.solo.split(","))]
    r = correr(casos, o)
    Path(o.salida).write_text(json.dumps(r, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"{r['halladas']} de {r['de']} halladas; {len(r['alarmas_en_buenos'])} alarmas en {r['sitios_buenos']} sitios buenos; {r['pasos']} pasos, {r['segundos']} s")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
