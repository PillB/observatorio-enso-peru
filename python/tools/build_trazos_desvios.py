"""Construye los trazos de los desvíos del mapa de «Cómo amaneció». Fuentes, controles y límites: ``docs/tablero/desvios.md``.

- ``public/assets/capas/desvios/<ruta>.json``: el plano de un desvío de la ciudad, en metros: sus calles, el paso que se inunda y la
  línea de cada sentido. ``lima-callao.json`` junta todos.
- ``public/assets/capas/desvios/trazos.json``: qué rutas tienen línea, dónde está cada punto y las carreteras entre departamentos, en
  las unidades del mapa del país.

Qué recorre cada ruta está en ``trazos_desvios.json``, revisado a mano: por dónde pasa y qué calles nombra el plan. El camino entre esos
puntos lo busca ``trazado.py`` en las calles de OpenStreetMap; aquí nadie dibuja una línea a mano.

Uso, a mano:
    python -m tools.build_trazos_desvios --vias CARPETA

``--vias``: los archivos ``*.json.gz`` con las calles, como los describe la guía.
"""

from __future__ import annotations

import argparse
import gzip
import json
import math
import re
from pathlib import Path

from tools.build_capas_mapa import _path
from tools.build_peru_map import _dp, project
from tools.trazado import Calles, bajo_tierra, largo, metros, nombres, sin_vueltas

ROOT = Path(__file__).resolve().parents[2]
RECORRIDOS = Path(__file__).with_name("trazos_desvios.json")
OUT = ROOT / "public" / "assets" / "capas" / "desvios"
DISTRITOS = ROOT / "public" / "assets" / "distritos"
URBANAS = "lima-callao"
NACIONALES = ("peru-autopistas", "peru-troncales-primarias-secundarias", "terciarias-centro")
CAMINOS = "caminos-alternos"
TODAS = "lima-callao"
GRANDES = {"motorway", "trunk", "primary"}
MEDIAS = {"secondary", "tertiary"}
CHICAS = {"residential", "unclassified", "living_street"}
#: Un plano más ancho que esto no lleva las calles chicas: serían una mancha.
CHICAS_HASTA_M = 4000
#: Lo que se deja alrededor de la ruta y el ancho mínimo de un plano, en metros.
BORDE, MINIMO_M = 0.14, 700
#: Alto entre ancho de un plano: más allá se sale de la ventana o queda una cinta.
FORMA = (0.62, 1.35)
CIUDAD_LETRA, FLECHAS = 0.021, 6
#: Entre ciudades: cuántos metros se puede apartar del punto (o su ``radio``, si lleva uno) y cuánto pesa cada metro.
RADIO_M, TIRA = 2500.0, 0.1
TOL_PAIS = 0.06
CORTO = {"Avenida": "Av.", "Jirón": "Jr.", "Calle": "Ca.", "Carretera": "Carr.", "Pasaje": "Psje."}


def lee_vias(carpeta: Path, nombre: str) -> tuple[list[dict], list[str]]:
    with gzip.open(carpeta / f"{nombre}.json.gz") as f:
        doc = json.load(f)
    return doc["vias"], doc["fecha_osm"]


def en_caja(vias: list[dict], caja) -> list[dict]:
    x0, y0, x1, y1 = caja
    return [v for v in vias if any(x0 < x < x1 and y0 < y < y1 for x, y in v["g"])]


def caja_de(puntos, borde: float) -> tuple[float, float, float, float]:
    xs, ys = [p[0] for p in puntos], [p[1] for p in puntos]
    return min(xs) - borde, min(ys) - borde, max(xs) + borde, max(ys) + borde


# --- El plano de una ciudad ------------------------------------------------------------------------------------------------


class Plano:
    """De longitud y latitud a metros desde la esquina de arriba a la izquierda."""

    def __init__(self, puntos: list):
        x0, y0, x1, y1 = caja_de(puntos, 0)
        self.kx, self.ky = 111_320 * math.cos(math.radians((y0 + y1) / 2)), 110_574
        ancho, alto = (x1 - x0) * self.kx, (y1 - y0) * self.ky
        ancho, alto = ancho * (1 + 2 * BORDE), alto * (1 + 2 * BORDE)
        ancho = max(ancho, alto / FORMA[1], MINIMO_M)
        alto = max(alto, ancho * FORMA[0])
        self.ancho, self.alto = round(ancho), round(alto)
        self.lon, self.lat = (x0 + x1) / 2 - ancho / 2 / self.kx, (y0 + y1) / 2 + alto / 2 / self.ky

    def xy(self, p) -> tuple[float, float]:
        return (p[0] - self.lon) * self.kx, (self.lat - p[1]) * self.ky

    def caja(self) -> tuple[float, float, float, float]:
        return self.lon, self.lat - self.alto / self.ky, self.lon + self.ancho / self.kx, self.lat

    def dentro(self, x: float, y: float) -> bool:
        return 0 <= x <= self.ancho and 0 <= y <= self.alto

    def trazo(self, linea, tol: float) -> str:
        """El trazo en metros enteros: ``_path`` guarda un decimal y aquí sobra."""
        return _path([(round(x), round(y)) for x, y in _dp([self.xy(p) for p in linea], tol)])


def clase_de(v: dict) -> str:
    """Qué dibuja una vía en el plano; vacío si no va."""
    tipo = v["t"]["highway"].removesuffix("_link")
    if bajo_tierra(v["t"]):
        return "tunel" if tipo in GRANDES | MEDIAS | CHICAS else ""
    return next((c for c, l in (("grandes", GRANDES), ("medias", MEDIAS), ("chicas", CHICAS)) if tipo in l), "")


def calles_del_plano(vias: list[dict], plano: Plano, llevan: tuple[str, ...]) -> dict[str, str]:
    juntas = {c: [] for c in llevan}
    for v in en_caja(vias, plano.caja()):
        c = clase_de(v)
        if c in juntas:
            juntas[c].append(plano.trazo(v["g"], plano.ancho / 1200))
    return {c: "".join(l) for c, l in juntas.items() if any(l)}


def corto(nombre: str) -> str:
    primera, _, resto = nombre.partition(" ")
    return f"{CORTO[primera]} {resto}" if primera in CORTO and resto else nombre


def _choca(a, b) -> bool:
    return abs(a[0] - b[0]) < (a[2] + b[2]) / 2 and abs(a[1] - b[1]) < (a[3] + b[3]) / 2


def _cabe(plano: Plano, texto: str, x: float, y: float, letra: float, puestas: list) -> bool:
    medio = len(texto) * letra * 0.3
    caja = (x, y, 2 * medio, letra * 1.5)
    if not (medio < x < plano.ancho - medio and letra < y < plano.alto - letra) or any(_choca(caja, p) for p in puestas):
        return False
    puestas.append(caja)
    return True


def rotulos(plano: Plano, usadas: list[tuple[str, list]], otras: list[dict], inunda: list) -> list[list]:
    """[[texto, x, y, 1 si es una calle del desvío]]. Ninguno tapa a otro ni al punto; el que no cabe no va."""
    letra = plano.ancho * CIUDAD_LETRA
    puestas = [(*plano.xy(p), letra * 3, letra * 3) for p in inunda]
    out, dichos = [], set()

    def pone(nombre: str, puntos: list, fuerte: int) -> None:
        for x, y in puntos:
            if nombre and nombre not in dichos and _cabe(plano, corto(nombre), x, y, letra, puestas):
                dichos.add(nombre)
                out.append([corto(nombre), round(x), round(y), fuerte])

    for nombre, linea in usadas:
        n = len(linea)
        pone(nombre, [plano.xy(linea[int(n * k)]) for k in (0.5, 0.3, 0.7, 0.15, 0.85)], 1)
    for v in sorted(otras, key=lambda v: -largo(v["g"])):
        if clase_de(v) in {"grandes", "medias"}:
            pone(v["t"].get("name", ""), [plano.xy(v["g"][len(v["g"]) // 2])], 0)
    return out


def flechas(plano: Plano, linea: list) -> list[list[int]]:
    """[[x, y, grados]] repartidas por la línea: hacia dónde se va."""
    xy = [plano.xy(p) for p in linea]
    tramos = [(a, b, math.dist(a, b)) for a, b in zip(xy, xy[1:]) if math.dist(a, b) > 0]
    total = sum(d for *_, d in tramos)
    out, va, metas = [], 0.0, [total * (k + 0.5) / FLECHAS for k in range(FLECHAS)]
    for a, b, d in tramos:
        while metas and va + d >= metas[0]:
            t = (metas.pop(0) - va) / d
            out.append([round(a[0] + (b[0] - a[0]) * t), round(a[1] + (b[1] - a[1]) * t),
                        round(math.degrees(math.atan2(b[1] - a[1], b[0] - a[0])))])
        va += d
    return out


def lineas_de(ruta: dict, vias: list[dict]) -> list[dict]:
    """[{hacia, lineas, calles}]: el camino de cada sentido. ``sigue``: otro pedazo, donde las calles de OpenStreetMap no se tocan."""
    puntos = [p for lado in ruta["lados"] for p in lado["por"] + lado.get("sigue", [])]
    calles = Calles(en_caja(vias, caja_de(puntos, 0.012)), ruta["calles"])
    out = []
    for lado in ruta["lados"]:
        caminos = [calles.ruta(p, lado["radio"]) for p in (lado["por"], lado.get("sigue")) if p]
        cual = f"{ruta['titulo']}, {lado['hacia']}"
        out.append({"hacia": lado["hacia"], "lineas": [sin_vueltas([calles.xy[n] for n, _, _ in c], cual) for c in caminos],
                    "calles": [x for c in caminos for x in _por_calle(calles, c)]})
    return out


def _por_calle(calles: Calles, camino: list) -> list[tuple[str, list]]:
    """[(calle, sus puntos)] en el orden del camino."""
    out, desde = [], 0
    for nombre, _ in nombres(camino):
        hasta = desde + 1
        while hasta < len(camino) and camino[hasta][2]["t"].get("name", "") == nombre:
            hasta += 1
        out.append((nombre, [calles.xy[n] for n, _, _ in camino[desde:hasta]]))
        desde = hasta - 1
    return out


def _lado(plano: Plano, lado: dict) -> dict:
    vistas = list(dict.fromkeys(n for n, l in lado["calles"] if n and largo(l) >= 40))
    return {"hacia": lado["hacia"], "m": round(sum(map(largo, lado["lineas"])), -1), "calles": vistas,
            "d": "".join(plano.trazo(l, 1.5) for l in lado["lineas"]), "f": [f for l in lado["lineas"] for f in flechas(plano, l)],
            "va": [[round(v) for v in plano.xy(p)] for p in (lado["lineas"][0][0], lado["lineas"][-1][-1])]}


def _del_ancho(plano: Plano) -> tuple[str, ...]:
    """Qué calles lleva un plano de ese ancho."""
    return ("grandes", "medias", "chicas", "tunel") if plano.ancho <= CHICAS_HASTA_M else ("grandes", "medias", "tunel")


def _con_nota(ruta: dict) -> dict:
    return {"nota": ruta["nota"]} if "nota" in ruta else {}


def plano_de(ruta: dict, vias: list[dict], lados: list[dict]) -> dict:
    todas = [p for lado in lados for l in lado["lineas"] for p in l]
    plano = Plano(todas + ruta["inunda"])
    cerca = en_caja(vias, plano.caja())
    usadas = sorted((x for lado in lados for x in lado["calles"]), key=lambda x: -largo(x[1]))
    return {"titulo": ruta["titulo"], "ancho": plano.ancho, "alto": plano.alto, "calles": calles_del_plano(cerca, plano, _del_ancho(plano)),
            "rotulos": rotulos(plano, usadas, cerca, ruta["inunda"]), "inunda": [[round(v) for v in plano.xy(p)] for p in ruta["inunda"]],
            "donde": [round(v, 5) for v in ruta["inunda"][0]], "lados": [_lado(plano, x) for x in lados],
            **_con_nota(ruta)}


def plano_todas(rutas: dict, vias: list[dict], lados: dict[str, list[dict]]) -> dict:
    """Todos los desvíos de la ciudad en un plano: solo las avenidas grandes."""
    plano = Plano([p for ruta in lados.values() for lado in ruta for l in lado["lineas"] for p in l])
    return {"titulo": "Lima y Callao", "ancho": plano.ancho, "alto": plano.alto, "calles": calles_del_plano(vias, plano, ("grandes",)),
            "rutas": [{"id": k, "titulo": rutas[k]["titulo"], "xy": [[round(v) for v in plano.xy(p)] for p in rutas[k]["inunda"]],
                       "d": "".join(plano.trazo(l, 12) for lado in suyos for l in lado["lineas"])} for k, suyos in lados.items()]}


# --- Las carreteras entre departamentos --------------------------------------------------------------------------------------


class Distritos:
    """Los distritos del mapa, para saber por cuáles pasa una carretera."""

    def __init__(self, carpeta: Path = DISTRITOS):
        self.son = []
        for f in sorted(carpeta.glob("[0-9][0-9].json")):
            for codigo, d in json.loads(f.read_text(encoding="utf-8"))["districts"].items():
                self.son += [(codigo, caja_de(anillo, 0), anillo) for anillo in _anillos(d)]

    def de(self, x: float, y: float) -> str:
        return next((c for c, (a, b, w, z), r in self.son if a <= x <= w and b <= y <= z and _adentro(x, y, r)), "")


def _anillos(d: str) -> list[list[tuple[float, float]]]:
    """Los contornos de un trazo del mapa: «M x y l dx dy … Z»."""
    anillos = []
    for parte in filter(None, re.sub("[zZ]", "", d).split("M")):
        n = [float(v) for v in re.findall(r"-?\d*\.?\d+", parte)]
        x, y = n[0], n[1]
        anillo = [(x, y)]
        for a, b in zip(n[2::2], n[3::2]):
            x, y = (x + a, y + b) if "l" in parte else (a, b)
            anillo.append((x, y))
        anillos.append(anillo)
    return anillos


def _adentro(x: float, y: float, anillo) -> bool:
    cruza = False
    for (x0, y0), (x1, y1) in zip(anillo, anillo[1:] + anillo[:1]):
        if (y0 > y) != (y1 > y) and x < (x1 - x0) * (y - y0) / (y1 - y0) + x0:
            cruza = not cruza
    return cruza


def por_distrito(calles: Calles, camino: list[tuple], distritos: Distritos) -> dict[str, list[str]]:
    """{distrito: códigos de las vías por las que la ruta lo cruza}. Con esto se sabe si un cierre cae en una ruta alterna."""
    pasa: dict[str, set] = {}
    for n, _, v in camino[1:]:
        suyo = distritos.de(*project(*calles.xy[n]))
        if suyo:
            pasa.setdefault(suyo, set()).update(re.findall(r"[A-Z]{2}-\d+[A-Z]*", v["t"].get("ref", "")))
    return {k: sorted(v) for k, v in pasa.items()}


def con_puntas(pasa: dict[str, list[str]], ruta: dict, distritos: Distritos) -> dict[str, list[str]]:
    """La línea acaba a la entrada de la ciudad: el distrito de cada punta va aunque no llegue, sin código de vía. Así un cierre ahí sale
    como posible y no se calla."""
    puntas = [distritos.de(*project(*p["xy"])) for p in (ruta["por"][0], ruta["por"][-1])]
    return {**{c: [] for c in puntas if c}, **pasa}


def _pedazo(ruta: dict, por: list[dict], vias: list[dict]) -> tuple[Calles, list[tuple], list]:
    """Las calles, el camino y la línea que pasa por ``por``."""
    puntos = [p["xy"] for p in por]
    calles = Calles(en_caja(vias, caja_de(puntos, 0.5)), ruta["vias"] or "$^", paso=math.inf, tuneles=True)
    camino = calles.ruta(puntos, [p.get("radio", RADIO_M) for p in por], TIRA)
    con_nombre = [p["n"] for p in por if "n" in p]
    return calles, camino, sin_vueltas([calles.xy[n] for n, _, _ in camino], " a ".join((con_nombre[0], con_nombre[-1])))


def _junta(partes: list[dict[str, list[str]]]) -> dict[str, list[str]]:
    """Los distritos de todos los pedazos, con sus códigos sin repetir."""
    return {c: sorted({v for p in partes for v in p.get(c, [])}) for p in partes for c in p}


def _pueblos(tramos: list[list[dict]]) -> list[list]:
    """Los puntos que tienen nombre, en su sitio del mapa. Uno sin nombre solo guía la línea."""
    return [[p["n"], *(round(v, 2) for v in project(*p["xy"]))] for t in tramos for p in t if "n" in p]


def carretera(ruta: dict, vias: list[dict], distritos: Distritos) -> dict:
    """``sigue``: otro pedazo, donde a OpenStreetMap le falta la vía: el hueco no se rellena."""
    tramos = [ruta["por"], *([ruta["sigue"]] if "sigue" in ruta else [])]
    pedazos = [_pedazo(ruta, t, vias) for t in tramos]
    pasa = [con_puntas(por_distrito(calles, camino, distritos), {"por": t}, distritos) for t, (calles, camino, _) in zip(tramos, pedazos)]
    lineas = [linea for _, _, linea in pedazos]
    return {"d": "".join(_path_fino(_dp([project(*p) for p in linea], TOL_PAIS)) for linea in lineas),
            "km": round(sum(map(largo, lineas)) / 1000), "pasa": _junta(pasa), "por": _pueblos(tramos), **_con_nota(ruta)}


def _path_fino(xy: list) -> str:
    """Con dos decimales: de cerca, uno solo deja la carretera en escalones."""
    q = [(round(x, 2), round(y, 2)) for x, y in xy]
    rel = " ".join(f"{b[0] - a[0]:.2f} {b[1] - a[1]:.2f}" for a, b in zip(q, q[1:]) if a != b)
    return f"M{q[0][0]:g} {q[0][1]:g}l{rel}"


def _escribe(nombre: str, doc: dict) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / f"{nombre}.json").write_text(json.dumps(doc, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")


def _de_su_red(ruta: dict, redes: dict[str, tuple[list[dict], str]], distritos: Distritos) -> dict:
    """La carretera, con las calles de la red que pide. Si no es la de todas, lleva el día de esas calles."""
    vias, fecha = redes[ruta.get("red", "")]
    return {**carretera(ruta, vias, distritos), **({"osm": fecha} if "red" in ruta else {})}


def construye(recorridos: dict, urbanas: list[dict], redes: dict[str, tuple[list[dict], str]]) -> dict[str, dict]:
    """{archivo: contenido}. ``redes``: {nombre: (vías, su fecha)}; la de nombre vacío es la de casi todas las carreteras."""
    ciudad, distritos = recorridos["ciudad"], Distritos()
    lados = {k: lineas_de(r, urbanas) for k, r in ciudad.items()}
    planos = {k: plano_de(r, urbanas, lados[k]) for k, r in ciudad.items()}
    indice = {"osm": redes[""][1], "ciudad": {k: [round(v, 2) for v in project(*r["inunda"][0])] for k, r in ciudad.items()},
              "carretera": {k: _de_su_red(r, redes, distritos) for k, r in recorridos["carretera"].items()}}
    return {**planos, TODAS: plano_todas(ciudad, urbanas, lados), "trazos": indice}


def main() -> None:
    a = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    a.add_argument("--vias", type=Path, required=True)
    carpeta = a.parse_args().vias
    urbanas, fechas = lee_vias(carpeta, URBANAS)
    nacionales = [lee_vias(carpeta, n) for n in NACIONALES]
    fecha = min(fechas + [f for _, l in nacionales for f in l])[:10]
    caminos, su_fecha = lee_vias(carpeta, CAMINOS)
    redes = {"": ([v for vias, _ in nacionales for v in vias], fecha), CAMINOS: (caminos, min(su_fecha)[:10])}
    docs = construye(json.loads(RECORRIDOS.read_text(encoding="utf-8")), urbanas, redes)
    for nombre, doc in docs.items():
        _escribe(nombre, doc)
        print(f"{nombre}: {(OUT / f'{nombre}.json').stat().st_size // 1024} KB")


if __name__ == "__main__":
    main()
