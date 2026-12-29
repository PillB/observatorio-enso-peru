"""Muchas caminatas en paralelo, contra una copia local del sitio. Junta las fallas, acorta cada una y la repite.

    python -m tools.rondas --base http://127.0.0.1:8000/ --caminatas 200 --largo 25
    python -m tools.rondas --base http://127.0.0.1:8000/ --minutos 20 --semilla 1234 --salida /tmp/ronda
    python -m tools.rondas --base http://127.0.0.1:8000/ --repetir /tmp/ronda/ronda.json   # solo lo ya hallado

Salida: 0 nada nuevo · 1 hay fallas (en ``--salida``: ronda.json, ronda.md y una foto por falla) · 2 no se pudo correr.
Con ``--en-vivo`` no se escribe nada ni se rompe la red, y las caminatas son pocas: el sitio publicado es de la gente.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
from collections import Counter
from concurrent.futures import ProcessPoolExecutor, as_completed
from dataclasses import replace
from pathlib import Path

from . import caminata as cam
from . import repaso
from .reduce import acortar

#: Cuántas veces se repite una falla ya acortada para decir si pasa siempre.
REPETICIONES = 3


def _navegador(pw):
    exe = os.environ.get("PW_CHROMIUM")
    return pw.chromium.launch(executable_path=exe) if exe else pw.chromium.launch()


def _vacio() -> dict:
    return {"fallas": [], "tocados": Counter(), "vistas": Counter(), "pasos": 0, "caminatas": 0, "rotas": []}


def _tanda(args: dict, semillas: list[int], visto: dict) -> dict:
    """Un proceso: su navegador y sus caminatas, hasta acabar la lista o el plazo."""
    from playwright.sync_api import sync_playwright

    out = _vacio()
    visto = Counter(visto)
    with sync_playwright() as pw:
        nav = _navegador(pw)
        for s in semillas:
            if time.time() > args["hasta"]:
                break
            try:
                r = cam.caminar(nav, args["base"], _plan(args, s), args["largo"], visto + out["tocados"], tuple(args["jueces"]), args["en_vivo"], args["solo_clics"])
            except Exception as e:  # noqa: BLE001 — una caminata que se cae no detiene la ronda; se cuenta aparte
                out["rotas"].append(f"semilla {s}: {type(e).__name__}: {str(e).splitlines()[0][:200]}")
                continue
            _suma(out, r)
        nav.close()
    return out


def _suma(out: dict, r: cam.Resultado) -> None:
    out["fallas"] += r.fallas
    out["tocados"] += r.tocados
    out["vistas"] += r.vistas
    out["pasos"] += len(r.pasos)
    out["caminatas"] += 1


def _repasa(args: dict, lista: list) -> dict:
    """Un proceso con su parte del repaso. Lo que no alcanza a hacer en el plazo queda dicho en ``rotas``."""
    from playwright.sync_api import sync_playwright

    out = _vacio()
    with sync_playwright() as pw:
        nav = _navegador(pw)
        for i, t in enumerate(lista):
            if time.time() > args["hasta"]:
                out["rotas"].append(f"sin tiempo para {len(lista) - i} partes del repaso")
                break
            try:
                _suma(out, repaso.hacer(nav, args["base"], t, tuple(args["jueces"])))
            except Exception as e:  # noqa: BLE001 — una parte que se cae no detiene las demás; se cuenta aparte
                out["rotas"].append(f"repaso {'/'.join(t)}: {type(e).__name__}: {str(e).splitlines()[0][:160]}")
        nav.close()
    return out


def _plan(args: dict, semilla: int) -> cam.Plan:
    p = cam.planear(semilla)
    return replace(p, clima="bueno") if args["en_vivo"] or args["solo_buen_clima"] else p


def _confirma(args: dict, f: cam.Falla) -> cam.Falla:
    """Acorta los pasos y repite lo que queda. ``veces`` dice cuántas de las repeticiones volvieron a fallar."""
    from playwright.sync_api import sync_playwright

    with sync_playwright() as pw:
        nav = _navegador(pw)

        def sigue(lista: list) -> bool:
            try:
                return any(x.firma == f.firma for x in _otra_vez(nav, args, f, lista))
            except Exception:  # noqa: BLE001 — una repetición que se cae no confirma nada
                return False
        f.pasos = acortar(f.pasos, sigue, args["presupuesto"])
        f.veces = f"{sum(sigue(f.pasos) for _ in range(REPETICIONES))} de {REPETICIONES}"
        nav.close()
    return f


def _otra_vez(nav, args: dict, f: cam.Falla, lista: list) -> list:
    if lista and lista[0][0] == "repaso":
        return repaso.hacer(nav, args["base"], repaso.Tarea(lista[0][1], f.plan.version, f.plan.pantalla, f.plan.inicio, lista[0][2] or ""), (f.juez,)).fallas
    return cam.repetir(nav, args["base"], f.plan, lista, (f.juez,), args["en_vivo"])


def _reparte(xs: list, n: int) -> list[list]:
    return [xs[i::n] for i in range(n)]


def _camina_todo(args: dict, ex: ProcessPoolExecutor, visto: dict) -> dict:
    total = _vacio()
    semillas = list(range(args["semilla"], args["semilla"] + args["caminatas"]))
    partes = [ex.submit(_repasa, args, x) for x in _reparte(repaso.tareas(args["repaso"]) if args["repaso"] else [], args["procesos"]) if x]
    for fut in as_completed(partes + [ex.submit(_tanda, args, s, visto) for s in _reparte(semillas, args["procesos"]) if s]):
        for k, v in fut.result().items():
            total[k] += v
    return total


def unicas(fallas: list) -> tuple[list, Counter]:
    """Una por firma, la que falló con menos pasos; y cuántas caminatas tropezaron con cada una."""
    veces = Counter(f.firma for f in fallas)
    mejor: dict = {}
    for f in sorted(fallas, key=lambda f: len(f.pasos)):
        mejor.setdefault(f.firma, f)
    return list(mejor.values()), veces


def correr(args: dict, visto: dict | None = None) -> dict:
    t0 = time.time()
    with ProcessPoolExecutor(args["procesos"]) as ex:
        total = _camina_todo(args, ex, visto or {})
        distintas, veces = unicas(total["fallas"])
        if args["confirmar"]:
            distintas = [f.result() for f in as_completed([ex.submit(_confirma, args, f) for f in distintas])]
    return {**total, "distintas": sorted(distintas, key=lambda f: (-veces[f.firma], f.firma)), "veces": veces, "segundos": round(time.time() - t0, 1)}


def _escribe(t: dict, args: dict) -> None:
    d = Path(args["salida"])
    d.mkdir(parents=True, exist_ok=True)
    filas = []
    for i, f in enumerate(t["distintas"], 1):
        foto = f"{i:02d}-{f.juez}.png"
        if f.foto:
            (d / foto).write_bytes(f.foto)
        filas.append({**cam.a_json(f), "caminatas": t["veces"][f.firma], "foto": foto if f.foto else None})
    doc = {k: args[k] for k in ("base", "semilla", "largo", "en_vivo")} | {k: t[k] for k in ("caminatas", "pasos", "segundos", "rotas")}
    doc |= {"controles_distintos": len(t["tocados"]), "vistas": dict(t["vistas"]), "fallas": filas}
    (d / "ronda.json").write_text(json.dumps(doc, ensure_ascii=False, indent=1), encoding="utf-8")
    (d / "tocados.json").write_text(json.dumps(dict(t["tocados"]), ensure_ascii=False), encoding="utf-8")
    (d / "ronda.md").write_text(informe(doc), encoding="utf-8")


def informe(doc: dict) -> str:
    lineas = [f"{doc['caminatas']} caminatas, {doc['pasos']} pasos, {doc['controles_distintos']} controles distintos, {doc['segundos']} s, semilla {doc['semilla']}.",
              f"{len(doc['fallas'])} fallas distintas."]
    for f in doc["fallas"]:
        lineas += ["", f"### {f['juez']} en #/{f['vista']} ({f['caminatas']} caminatas; repetida: {f['veces'] or 'sin repetir'})", "", f["detalle"], "", f"Dónde: {f['donde']}. Se abre #/{f['plan']['inicio']}."]
        lineas += [f"{n}. {p}" for n, p in enumerate(f["en_palabras"], 1)]
    if doc["rotas"]:
        lineas += ["", f"{len(doc['rotas'])} caminatas no se pudieron correr:", *[f"- {x}" for x in doc["rotas"][:10]]]
    return "\n".join(lineas) + "\n"


def opciones(argv=None) -> argparse.Namespace:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0], formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--base", required=True, help="dirección del sitio, con la barra final")
    ap.add_argument("--caminatas", type=int, default=60)
    ap.add_argument("--largo", type=int, default=20, help="pasos por caminata")
    ap.add_argument("--semilla", type=int, default=0, help="la primera semilla (0: la hora)")
    ap.add_argument("--minutos", type=float, default=15, help="plazo para empezar caminatas nuevas")
    ap.add_argument("--procesos", type=int, default=os.cpu_count() or 2)
    ap.add_argument("--jueces", default=",".join(cam.TODOS))
    ap.add_argument("--presupuesto", type=int, default=30, help="repeticiones para acortar cada falla")
    ap.add_argument("--repaso", default="", help=f"además de caminar, repasar: {', '.join(repaso.TIPOS)}")
    ap.add_argument("--solo-clics", action="store_true", help="sin atrás, enlaces raros, ventanas ni textos hostiles")
    ap.add_argument("--solo-buen-clima", action="store_true")
    ap.add_argument("--sin-confirmar", dest="confirmar", action="store_false")
    ap.add_argument("--en-vivo", action="store_true")
    ap.add_argument("--visto", help="tocados.json de rondas anteriores: se empieza por lo menos tocado")
    ap.add_argument("--salida", default="/tmp/ronda")
    return ap.parse_args(argv)


def main(argv=None) -> int:
    o = opciones(argv)
    args = vars(o) | {"base": o.base.rstrip("/") + "/", "jueces": o.jueces.split(","), "repaso": [t for t in o.repaso.split(",") if t], "semilla": o.semilla or int(time.time()), "hasta": time.time() + o.minutos * 60}
    visto = json.loads(Path(o.visto).read_text(encoding="utf-8")) if o.visto and Path(o.visto).exists() else {}
    t = correr(args, visto)
    if not t["caminatas"]:
        print("ERROR: ninguna caminata llegó al final:\n" + "\n".join(t["rotas"][:5]), file=sys.stderr)
        return 2
    _escribe(t, args)
    print((Path(args["salida"]) / "ronda.md").read_text(encoding="utf-8"))
    return 1 if t["distintas"] else 0


if __name__ == "__main__":
    sys.exit(main())
