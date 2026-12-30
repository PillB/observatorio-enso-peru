"""Construye ``public/assets/capas/rios/``: los ríos y quebradas del mapa de «Cómo amaneció», un archivo por departamento
(``01.json`` … ``25.json``) y ``pais.json``. Fuentes y límites: ``docs/tablero/rios-y-quebradas.md``.

- **País**: los ríos que el IGN llama «Río Principal» en su cartografía 1:500 000 (``PERÚ_500K/23``).
- **Departamento**: de la Carta Nacional 1:100 000 del IGN (``PERU_100K/13``), los ríos y las
  quebradas con nombre de ``MINIMO_KM`` o más.
- **Ríos anchos**: el Amazonas, el Ucayali o el Marañón no están en la capa de líneas; van como áreas (``PERU_100K/15``).
  En el país, los de ``ANCHO_KM2`` o más.

Uso:
    python -m tools.build_rios_tablero --paginas CARPETA [--sin-red]

``--paginas``: dónde guardar las páginas del IGN o, con ``--sin-red``, de dónde leerlas. Se corre a mano.
"""

from __future__ import annotations

import argparse
import json
import math
import re
import time
from collections import Counter, defaultdict
from pathlib import Path

import httpx

from enso.fetch import UA
from enso.reach import Robots
from tools.build_aguas import _Grid, _query, names
from tools.build_capas_mapa import _path
from tools.build_limites import SCALE
from tools.build_peru_map import _dp, project
from tools.build_ubigeo import _norm

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "public" / "assets" / "capas" / "rios"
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
#: Desde qué largo se dibuja un cauce. Donde hay muchos o el departamento es grande, sube: con 5 km en todas partes, los cauces y su
#: borde tapaban el 70 % de Lima y ya no se veía el color, que es el dato. Es el menor de 5, 10, 15, 20, 30, 50… km con el que tapan un
#: 38 % o menos del departamento a 1366 × 768 con la letra ancha de Linux, que deja el mapa más bajo. Loreto y Madre de Dios van más arriba.
MINIMO_KM = {"01": 50, "04": 30, "05": 15, "06": 20, "07": 5, "08": 30, "12": 15, "14": 5, "15": 15, "16": 200, "17": 30, "21": 20,
             "22": 15, "23": 15, "24": 5, "25": 50}
MINIMO_DE_LOS_DEMAS = 10
#: Con menos que esto dentro del departamento, un río va en línea delgada.
RIO_KM = 30.0
ANCHO_KM2 = 50.0
#: El trazo y el límite departamental están simplificados, hasta 110 y 150 m: más cerca que esto, un río es el límite.
BORDE_KM = 0.3
#: {departamento: ríos}. La Carta 1:100 000 corta el Rímac 6 km antes del mar y trae el Chillón a pedazos: en el Callao los
#: dos salen de la cartografía 1:500 000.
DEL_500K = {"07": ("Río Rímac", "Río Chillón")}
#: Ríos conocidos que no están en el 1:500 000 y que la Carta escribe casi siempre mal («Río Lurin», «Río madre de Dios»).
BIEN_ESCRITOS = {"Río Marañón", "Río Lurín", "Río Madre de Dios"}
#: Tolerancia del trazo en px del mapa (40 por grado): un departamento se ve unas cinco veces más grande que el país.
TOL_DEPTO, TOL_PAIS = 0.08, 0.3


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


def _nombre(crudo: str | None) -> str:
    # el relleno se mira antes que ``names``, que parte en la barra: «Quebrada S/N» quedaba como «Quebrada S»
    return _minusculas(names(crudo)[0]) if sin_relleno(crudo or "") else ""


def una_grafia(lineas: list[tuple[str, str, list]], manda: set[str] = frozenset()) -> list[tuple[str, str, list]]:
    """«Río Rimac» y «Río Rímac» son el mismo río: queda la forma de ``manda``, si no la más usada y, entre iguales, la que lleva tilde."""
    usos = Counter(n for n, _, _ in lineas)
    mejor: dict[str, str] = {}
    for n in sorted(usos, key=lambda n: (n in manda, usos[n], sum(ord(c) > 127 for c in n), n)):
        mejor[_norm(n)] = n
    return [(mejor[_norm(n)], rasgo, linea) for n, rasgo, linea in lineas]


def tramos(carpeta: Path, capa: str) -> list[tuple[str, str, list]]:
    """[(nombre o «», rasgo, puntos)]: un elemento por línea, o por anillo si la capa es de áreas."""
    out = []
    for p in sorted(carpeta.glob(f"{capa}-*.json")):
        for f in json.loads(p.read_text(encoding="utf-8"))["features"]:
            a = {k.lower(): v for k, v in f["attributes"].items()}
            nombre = _nombre(a["nombre"])
            g = f.get("geometry") or {}
            out += [(nombre, a["rasgo_prin"] or "", linea) for linea in g.get("paths") or g.get("rings") or []]
    if not out:
        raise SystemExit(f"{carpeta}: no hay páginas de «{capa}»")
    return out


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
    """Un río ancho va entero en cada departamento que toca: es también el límite entre dos. Sin nombre, no va."""
    out = defaultdict(lambda: defaultdict(list))
    for nombre, _rasgo, anillo in anillos:
        if not nombre:
            continue
        for d in {grid.district(round(x * SCALE), round(y * SCALE))[:2] for x, y in anillo} - {""}:
            out[d][nombre].append(anillo)
    return out


def _junta(grupos: dict[str, list], tol: float) -> list[list[str]]:
    """[[nombre, trazo]], por nombre; los que al redondear no dejan trazo no van."""
    filas = [[n, "".join(_path(_dp([project(*p) for p in linea], tol)) for linea in grupos[n])] for n in sorted(grupos)]
    return [f for f in filas if f[1]]


def clase_de(nombre: str, rasgo: str) -> str:
    """En qué lista va una línea; vacío si no se dibuja."""
    if not nombre:
        return ""
    return "quebradas" if rasgo == "Quebrada" or nombre.startswith("Quebrada") else "rios"


def reparte(lineas, grid) -> dict[str, dict[str, dict[str, list]]]:
    """{departamento: {lista: {nombre: líneas}}}."""
    out = defaultdict(lambda: defaultdict(lambda: defaultdict(list)))
    for nombre, rasgo, linea in lineas:
        clase = clase_de(nombre, rasgo)
        for d, parte in por_departamento(linea, grid) if clase else ():
            out[d][clase][nombre].append(parte)
    return out


def completa(suyas: dict, principales, grid) -> None:
    """Cambia en ``suyas`` los ríos de ``DEL_500K`` por su trazo 1:500 000."""
    for d, nombres in DEL_500K.items():
        for n in nombres:
            suyas[d]["rios"][n] = [t for m, _, l in principales if m == n for x, t in por_departamento(l, grid) if x == d]


def _mitades(anillo) -> list[list]:
    """Un anillo cerrado, en dos líneas: de punta a punta no se podría simplificar, porque el primero y el último son el mismo punto."""
    medio = len(anillo) // 2
    return [anillo[:medio + 1], anillo[medio:]]


def _bastante_largos(lineas: dict, areas: dict, desde: float) -> tuple[dict, dict]:
    """(líneas, áreas) de los cauces de ``desde`` km o más. Uno ancho mide lo de sus líneas más media vuelta de sus áreas."""
    si = {n for n in {*lineas, *areas} if largo(lineas.get(n, [])) + largo(areas.get(n, [])) / 2 >= desde}
    return {n: l for n, l in lineas.items() if n in si}, {n: a for n, a in areas.items() if n in si}


def departamento(suyo: dict, anchos: dict, desde: float) -> dict:
    """De una quebrada ancha va solo el borde, con las quebradas."""
    areas = {"quebradas": {}, "rios": {}}
    for n, a in anchos.items():
        areas[clase_de(n, "")][n] = a
    quebradas, bordes = _bastante_largos(suyo["quebradas"], areas["quebradas"], desde)
    for n, a in bordes.items():
        quebradas[n] = quebradas.get(n, []) + [mitad for anillo in a for mitad in _mitades(anillo)]
    rios, anchos = _bastante_largos(suyo["rios"], areas["rios"], desde)
    grandes = {n: l for n, l in rios.items() if largo(l) >= RIO_KM}
    chicos = {n: l for n, l in rios.items() if n not in grandes}
    return {"desde": desde, "anchos": _areas(anchos, TOL_DEPTO), "rios": _junta(grandes, TOL_DEPTO),
            "chicos": _junta(chicos, TOL_DEPTO), "quebradas": _junta(quebradas, TOL_DEPTO)}


def departamentos(lineas, principales, anillos, grid) -> dict[str, dict]:
    suyas = reparte(lineas, grid)
    completa(suyas, principales, grid)
    anchos = anchos_por_departamento(anillos, grid)
    return {d: departamento(suyas[d], anchos[d], MINIMO_KM.get(d, MINIMO_DE_LOS_DEMAS)) for d in (f"{k:02d}" for k in range(1, 26))}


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
    principales = una_grafia(tramos(a.paginas, "principales"))
    manda = BIEN_ESCRITOS | {n for n, _, _ in principales}
    anillos = una_grafia(tramos(a.paginas, "anchos"), manda)
    docs = {"pais": pais(principales, anillos),
            **departamentos(una_grafia(tramos(a.paginas, "rios"), manda), principales, anillos, _Grid(limits()))}
    a.out.mkdir(parents=True, exist_ok=True)
    for nombre, doc in docs.items():
        ruta = a.out / f"{nombre}.json"
        ruta.write_text(json.dumps(doc, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
        print(f"{ruta.name}: {ruta.stat().st_size // 1024} KB, " + ", ".join(f"{len(v)} {k}" for k, v in doc.items() if k != "desde"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
