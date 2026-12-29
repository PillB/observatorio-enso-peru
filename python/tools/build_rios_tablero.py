"""Construye ``public/assets/capas/rios/``: los ríos y quebradas del mapa de «Cómo amaneció», un archivo por departamento
(``01.json`` … ``25.json``) y ``pais.json``. Fuentes y límites: ``docs/tablero/rios-y-quebradas.md``.

- **País**: los ríos que el IGN llama «Río Principal» en su cartografía 1:500 000 (``PERÚ_500K/23``).
- **Departamento**: de la Carta Nacional 1:100 000 del IGN (``PERU_100K/13``), los ríos con nombre, las quebradas con
  nombre de ``QUEBRADA_KM`` o más y toda quebrada a ``CERCA_KM`` o menos de un punto crítico de la ANA.
- **Ríos anchos**: el Amazonas, el Ucayali o el Marañón no están en la capa de líneas; van como áreas (``PERU_100K/15``).
  En el país, los de ``ANCHO_KM2`` o más.
- **Puntos críticos**: ``data/rios/puntos-criticos-ana-2026.csv``, los del periodo 2026 de la ANA.

Uso:
    python -m tools.build_rios_tablero --paginas CARPETA [--sin-red]

``--paginas``: dónde guardar las páginas del IGN o, con ``--sin-red``, de dónde leerlas. Se corre a mano.
"""

from __future__ import annotations

import argparse
import csv
import json
import math
import re
import time
from collections import defaultdict
from pathlib import Path

import httpx

from enso.boletin import DEP_NAMES
from enso.fetch import UA
from enso.reach import Robots
from tools.build_aguas import _Grid, _query, names
from tools.build_capas_mapa import _path
from tools.build_limites import SCALE
from tools.build_peru_map import _dp, project
from tools.build_ubigeo import _norm

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "public" / "assets" / "capas" / "rios"
PUNTOS = ROOT / "data" / "rios" / "puntos-criticos-ana-2026.csv"
IDEP = "https://www.idep.gob.pe/geoportal/rest/services/DATOS_GEOESPACIALES"
#: Capa: (URL, filtro, campos, orden, simplificación en grados: unos 110 m y 550 m).
CAPAS = {
    "rios": (f"{IDEP}/PERU_100K/MapServer/13", "1=1", "OBJECTID_1,NOMBRE,RASGO_PRIN", "OBJECTID_1", 0.001),
    "anchos": (f"{IDEP}/PERU_100K/MapServer/15", "1=1", "OBJECTID,NOMBRE,RASGO_PRIN", "OBJECTID", 0.001),
    "principales": (f"{IDEP}/PER%C3%9A_500K/MapServer/23", "Rasgo_Prin='Río Principal'", "OBJECTID,Nombre,Rasgo_Prin",
                    "OBJECTID", 0.005),
}
PAGINA = 1000
PAUSA_S = 0.5
QUEBRADA_KM = 5.0
#: Con menos que esto dentro del departamento, un río va en línea delgada.
RIO_KM = 30.0
CERCA_KM = 0.25
ANCHO_KM2 = 50.0
#: El trazo y el límite departamental están simplificados, hasta 110 y 150 m: más cerca que esto, un río es el límite.
BORDE_KM = 0.3
#: {departamento: ríos}. La Carta 1:100 000 corta el Rímac 6 km antes del mar y trae el Chillón a pedazos: en el Callao los
#: dos salen de la cartografía 1:500 000.
DEL_500K = {"07": ("Río Rímac", "Río Chillón")}
#: Tolerancia del trazo en px del mapa (40 por grado): un departamento se ve unas cinco veces más grande que el país.
TOL_DEPTO, TOL_PAIS = 0.08, 0.3
NIVELES = {"Alto": 2, "Muy Alto": 3}
#: Filas de la ANA cuyo ubigeo es de otro departamento que el que nombran, revisadas una por una con sus coordenadas.
#: {código: ubigeo que vale}. Las diez primeras están en el límite, a 210 m o menos del distrito que la fila nombra: vale
#: el nombre. Las tres de Matalaque caen dentro de él, en Moquegua, a más de 14 km de Arequipa: vale su ubigeo.
REVISADOS = {
    "2026_554": "021808", "2026_566": "021801", "2026_570": "021801", "2026_577": "021801", "2026_586": "021801",
    "2026_733": "150135", "2026_879": "150204", "2026_1014": "100207", "2026_1072": "190305", "2026_1402": "050111",
    "2026_1683": "180207", "2026_1684": "180207", "2026_1685": "180207"}
CELDA = 0.02


def km(a, b) -> float:
    return math.hypot((a[0] - b[0]) * 111.32 * math.cos(math.radians(a[1])), (a[1] - b[1]) * 110.57)


def _pide(client: httpx.Client, robots: Robots, url: str, params: dict) -> httpx.Response:
    robots.pace(url)
    r = client.get(url + "/query", params=params, timeout=300).raise_for_status()
    if "error" in r.json():
        raise SystemExit(f"{url}: {r.json()['error']}")
    return r


def _baja_capa(client: httpx.Client, robots: Robots, carpeta: Path, capa: str) -> int:
    """Todas las páginas de una capa, hasta la cuenta que da el servidor: una página corta no es el final."""
    url, filtro, campos, orden, simple = CAPAS[capa]
    total = _pide(client, robots, url, {"where": filtro, "returnCountOnly": "true", "f": "json"}).json()["count"]
    for vieja in carpeta.glob(f"{capa}-*.json"):
        vieja.unlink()
    inicio = 0
    while inicio < total:
        r = _pide(client, robots, url, _query(filtro, campos, orden, inicio, PAGINA, simple))
        hay = r.json().get("features")
        if not hay:
            raise SystemExit(f"{capa}: página vacía en {inicio} de {total}")
        (carpeta / f"{capa}-{inicio:06d}.json").write_bytes(r.content)
        inicio += len(hay)
        time.sleep(PAUSA_S)
    return total


def descarga(client: httpx.Client, carpeta: Path) -> None:
    robots = Robots(client)
    carpeta.mkdir(parents=True, exist_ok=True)
    for capa, (url, *_) in CAPAS.items():
        if robots.allowed(url + "/query") is not True:
            raise SystemExit(f"{url}: el sitio no deja pedirlo")
        print(f"{capa}: {_baja_capa(client, robots, carpeta, capa)}")


def sin_relleno(nombre: str) -> str:
    """La Carta escribe «UNK», «N/P» o la clase sola («Qda.») donde no tiene el nombre: eso no es un nombre."""
    return "" if re.fullmatch(r"(?i)(unk|n/?p|s/?n|n|(quebrada|qda\.?|r[ií]o)( s/?n)?)", nombre.strip()) else nombre


def _minusculas(nombre: str) -> str:
    """«Río RÍmac» es «Río Rímac»: la Carta deja en mayúscula algunas tildes."""
    return re.sub(r"(?<=\w)[ÁÉÍÓÚÑ]", lambda m: m[0].lower(), nombre)


def tramos(carpeta: Path, capa: str) -> list[tuple[str, str, list]]:
    """[(nombre o «», rasgo, puntos)]: un elemento por línea, o por anillo si la capa es de áreas."""
    out = []
    for p in sorted(carpeta.glob(f"{capa}-*.json")):
        for f in json.loads(p.read_text(encoding="utf-8"))["features"]:
            a = {k.lower(): v for k, v in f["attributes"].items()}
            nombre = _minusculas(sin_relleno(names(a["nombre"])[0]))
            g = f.get("geometry") or {}
            out += [(nombre, a["rasgo_prin"] or "", linea) for linea in g.get("paths") or g.get("rings") or []]
    if not out:
        raise SystemExit(f"{carpeta}: no hay páginas de «{capa}»")
    return out


def _se_contradice(r: dict) -> bool:
    """¿El ubigeo es de un departamento y el nombre escrito, de otro? No cuenta si la fila ya se revisó."""
    return r["codigo"] not in REVISADOS and _norm(DEP_NAMES[r["ubigeo"][:2]]) != _norm(r["departamento"])


def lee_puntos(ruta: Path = PUNTOS) -> list[dict] | None:
    """Los puntos críticos, o ``None`` si el archivo no está: sin él, la página no dice nada de la ANA."""
    if not ruta.exists():
        return None
    with ruta.open(encoding="utf-8", newline="") as f:
        filas = list(csv.DictReader(f))
    raros = {r["nivel"] for r in filas} - set(NIVELES)
    if raros:
        raise SystemExit(f"{ruta}: niveles que no se conocen: {sorted(raros)}")
    choques = [r["codigo"] for r in filas if _se_contradice(r)]
    if choques:
        raise SystemExit(f"{ruta}: el ubigeo y el departamento no coinciden; revise y sume a REVISADOS: {choques}")
    return [{**r, "ubigeo": REVISADOS.get(r["codigo"], r["ubigeo"]), "xy": (float(r["lon"]), float(r["lat"]))} for r in filas]


def periodo(puntos: list[dict]) -> int:
    """El año de los puntos: lo que va antes del «_» en su código. Dos periodos mezclados detienen la herramienta."""
    hay = {p["codigo"].split("_")[0] for p in puntos}
    if len(hay) != 1:
        raise SystemExit(f"puntos críticos de más de un periodo: {sorted(hay)}")
    return int(hay.pop())


def _al_segmento(p, a, b) -> float:
    """km de ``p`` al segmento ``a``-``b``."""
    kx = 111.32 * math.cos(math.radians(p[1]))
    ax, ay, bx, by = (a[0] - p[0]) * kx, (a[1] - p[1]) * 110.57, (b[0] - p[0]) * kx, (b[1] - p[1]) * 110.57
    dx, dy = bx - ax, by - ay
    largo = dx * dx + dy * dy
    t = 0.0 if largo == 0 else max(0.0, min(1.0, -(ax * dx + ay * dy) / largo))
    return math.hypot(ax + t * dx, ay + t * dy)


class Cerca:
    """¿Pasa una línea a ``CERCA_KM`` o menos de algún punto?"""

    def __init__(self, puntos: list[tuple[float, float]]):
        self.celdas = defaultdict(list)
        for x, y in puntos:
            self.celdas[(math.floor(x / CELDA), math.floor(y / CELDA))].append((x, y))

    def _candidatos(self, a, b):
        i0, i1 = sorted((math.floor(a[0] / CELDA), math.floor(b[0] / CELDA)))
        j0, j1 = sorted((math.floor(a[1] / CELDA), math.floor(b[1] / CELDA)))
        return (p for i in range(i0 - 1, i1 + 2) for j in range(j0 - 1, j1 + 2) for p in self.celdas.get((i, j), ()))

    def toca(self, linea) -> bool:
        return any(_al_segmento(p, a, b) <= CERCA_KM for a, b in zip(linea, linea[1:]) for p in self._candidatos(a, b))


def _deptos(p, grid) -> set[str]:
    """Los departamentos a ``BORDE_KM`` o menos de ``p``: un río que es el límite va en los dos."""
    dy = BORDE_KM / 110.57
    dx = dy / math.cos(math.radians(p[1]))
    alrededor = ((0, 0), (dx, 0), (-dx, 0), (0, dy), (0, -dy))
    return {grid.district(round((p[0] + i) * SCALE), round((p[1] + j) * SCALE))[:2] for i, j in alrededor} - {""}


def _corridas(linea, dentro: list[bool]) -> list[list]:
    """Los pedazos de ``linea`` que están dentro, con un punto más a cada lado: así llegan al límite sin dejar un hueco."""
    out, abierto = [], False
    for k, (p, si) in enumerate(zip(linea, dentro)):
        if si and not abierto:
            out.append(linea[max(k - 1, 0):k])
        if si or abierto:
            out[-1].append(p)
        abierto = si
    return [tramo for tramo in out if len(tramo) > 1]


def por_departamento(linea, grid) -> list[tuple[str, list]]:
    """[(departamento, pedazo de la línea)]."""
    de = [_deptos(p, grid) for p in linea]
    return [(d, tramo) for d in sorted(set().union(*de)) for tramo in _corridas(linea, [d in x for x in de])]


def largo(lineas) -> float:
    return sum(km(a, b) for linea in lineas for a, b in zip(linea, linea[1:]))


def km2(anillo) -> float:
    kx = 111.32 * math.cos(math.radians(anillo[0][1]))
    return abs(sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(anillo, anillo[1:]))) / 2 * kx * 110.57


def _anillo(anillo, tol: float) -> str:
    """Un anillo cerrado. Se simplifica por mitades: de punta a punta, el primero y el último son el mismo punto."""
    xy = [project(*p) for p in anillo]
    medio = len(xy) // 2
    return _path(_dp(xy[:medio + 1], tol)[:-1] + _dp(xy[medio:], tol), close=True)


def _areas(grupos: dict[str, list], tol: float) -> list[list[str]]:
    filas = [[n, "".join(_anillo(a, tol) for a in grupos[n])] for n in sorted(grupos)]
    return [f for f in filas if f[1]]


def anchos_por_departamento(anillos, grid) -> dict[str, dict[str, list]]:
    """Un río ancho va entero en cada departamento que toca: es también el límite entre dos."""
    out = defaultdict(lambda: defaultdict(list))
    for nombre, _rasgo, anillo in anillos:
        for d in {grid.district(round(x * SCALE), round(y * SCALE))[:2] for x, y in anillo} - {""}:
            out[d][nombre].append(anillo)
    return out


def _junta(grupos: dict[str, list], tol: float) -> list[list[str]]:
    """[[nombre, trazo]], por nombre; los que al redondear no dejan trazo no van."""
    filas = [[n, "".join(_path(_dp([project(*p) for p in linea], tol)) for linea in grupos[n])] for n in sorted(grupos)]
    return [f for f in filas if f[1]]


def clase_de(nombre: str, rasgo: str, linea, cerca: Cerca) -> str:
    """En qué lista va una línea; vacío si no se dibuja."""
    if rasgo == "Quebrada" and cerca.toca(linea):
        return "conPunto"
    if not nombre:
        return ""
    return "quebradas" if rasgo == "Quebrada" else "rios"


def reparte(lineas, cerca: Cerca, grid) -> dict[str, dict[str, dict[str, list]]]:
    """{departamento: {lista: {nombre: líneas}}}."""
    out = defaultdict(lambda: defaultdict(lambda: defaultdict(list)))
    for nombre, rasgo, linea in lineas:
        clase = clase_de(nombre, rasgo, linea, cerca)
        for d, parte in por_departamento(linea, grid) if clase else ():
            out[d][clase][nombre].append(parte)
    return out


def completa(suyas: dict, principales, grid) -> None:
    """Cambia en ``suyas`` los ríos de ``DEL_500K`` por su trazo 1:500 000."""
    for d, nombres in DEL_500K.items():
        for n in nombres:
            suyas[d]["rios"][n] = [t for m, _, l in principales if m == n for x, t in por_departamento(l, grid) if x == d]


def _del_punto(p: dict) -> list:
    x, y = project(*p["xy"])
    return [round(x, 2), round(y, 2), NIVELES[p["nivel"]], p["tipo"], p["cauce"], p["distrito"], p["peligros"]]


def departamento(suyo: dict, anchos: dict) -> dict:
    marcadas = suyo["conPunto"]
    quebradas = {n: l for n, l in suyo["quebradas"].items() if largo(l + marcadas.get(n, [])) >= QUEBRADA_KM}
    grandes = {n: l for n, l in suyo["rios"].items() if largo(l) >= RIO_KM}
    chicos = {n: l for n, l in suyo["rios"].items() if n not in grandes}
    return {"anchos": _areas(anchos, TOL_DEPTO), "rios": _junta(grandes, TOL_DEPTO), "chicos": _junta(chicos, TOL_DEPTO),
            "quebradas": _junta(quebradas, TOL_DEPTO), "conPunto": _junta(marcadas, TOL_DEPTO)}


def departamentos(lineas, principales, anillos, puntos, grid) -> dict[str, dict]:
    suyas = reparte(lineas, Cerca([p["xy"] for p in puntos or [] if p["tipo"] == "Quebrada"]), grid)
    completa(suyas, principales, grid)
    anchos = anchos_por_departamento(anillos, grid)
    docs = {d: departamento(suyas[d], anchos[d]) for d in (f"{k:02d}" for k in range(1, 26))}
    if puntos is not None:
        cual = periodo(puntos)
        for d, doc in docs.items():
            doc["periodo"] = cual
            doc["puntos"] = [_del_punto(p) for p in puntos if p["ubigeo"].startswith(d)]
    return docs


def pais(lineas, anillos) -> dict:
    grupos = defaultdict(list)
    for nombre, _rasgo, linea in lineas:
        grupos[nombre].append(linea)
    areas = defaultdict(list)
    for nombre, _rasgo, anillo in anillos:
        areas[nombre].append(anillo)
    grandes = {n: l for n, l in areas.items() if n and sum(map(km2, l)) >= ANCHO_KM2}
    return {"anchos": _areas(grandes, TOL_PAIS / 2), "rios": _junta(grupos, TOL_PAIS)}


def main(argv=None) -> int:
    from enso.limites import limits

    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--paginas", type=Path, required=True)
    ap.add_argument("--sin-red", action="store_true")
    ap.add_argument("--out", type=Path, default=OUT)
    a = ap.parse_args(argv)
    if not a.sin_red:
        with httpx.Client(headers={"User-Agent": UA}) as client:
            descarga(client, a.paginas)
    anillos = tramos(a.paginas, "anchos")
    principales = tramos(a.paginas, "principales")
    docs = {"pais": pais(principales, anillos),
            **departamentos(tramos(a.paginas, "rios"), principales, anillos, lee_puntos(), _Grid(limits()))}
    a.out.mkdir(parents=True, exist_ok=True)
    for nombre, doc in docs.items():
        ruta = a.out / f"{nombre}.json"
        ruta.write_text(json.dumps(doc, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
        print(f"{ruta.name}: {ruta.stat().st_size // 1024} KB, " + ", ".join(f"{len(v)} {k}" for k, v in doc.items() if k != "periodo"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
