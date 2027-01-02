"""Por qué provincias pasa la ruta más rápida de cada provincia al Gran Mercado Mayorista de Lima, en Santa Anita.

Sirve para saber a quién deja sin paso un cierre: la papa de Andahuaylas llega por Ayacucho, Huancavelica e Ica. Sale ``rutas-a-lima.csv``, con
``origen,ruta,orden,provincia,km,vias,horas,tope``: los kilómetros y las vías nacionales son los de esa provincia; las horas, las de toda la ruta.
La ruta 2 es por dónde iría si la 1 se corta; el origen que no la trae no tiene otro paso razonable. ``tope`` es «si» cuando pasa por una vía que no
admite camiones de más de 3 ejes.

Es la ruta **más rápida de un mapa**, no la que alguien vio usar. El camino sale de OpenStreetMap (ODbL, © colaboradores de OpenStreetMap), con una
velocidad supuesta para cada clase de vía. No sabe de huaicos, de garitas ni de balanzas.

Uso, a mano:
    python -m tools.cadenas_rutas --vias CARPETA --sale rutas-a-lima.csv

Al lado deja ``rutas-a-lima.json.gz``, con la línea de cada ruta: ``{"0401-1": [[lon, lat], …]}``.
"""

from __future__ import annotations

import argparse
import csv
import gzip
import heapq
import json
import math
import re
from collections import Counter, defaultdict
from pathlib import Path
from typing import Callable, Iterable, Iterator, NamedTuple

from enso.cadenas.datos_caminos import recorta
from tools.build_peru_map import project
from tools.build_trazos_desvios import Distritos, lee_vias
from tools.trazado import metros

RED = ("peru-autopistas", "peru-troncales-primarias-secundarias", "terciarias-centro")
UBIGEO = Path(__file__).resolve().parents[1] / "enso" / "data" / "ubigeo.json"
MERCADO = (-76.9441, -12.0376)
#: Kilómetros por hora de un camión cargado, por clase de vía. Supuestos: las tres primeras suelen ser asfaltadas y de dos carriles en la sierra.
RAPIDEZ = {"motorway": 75, "trunk": 50, "primary": 40, "secondary": 30, "tertiary": 22}
#: Lo que queda de esa rapidez sin asfalto.
AFIRMADO = 0.6
SIN_ASFALTO = {"unpaved", "compacted", "dirt", "ground", "gravel", "earth", "fine_gravel", "sand", "mud"}
#: La capital de una provincia que queda a más de esto de la red no tiene ruta: no se inventa una.
LEJOS_M = 15000
#: Menos que esto en una provincia es un roce del borde del mapa.
MINIMO_KM = 0.5
PASO_M = 1000
#: Vías con un tope de ejes: le sirven a un camión chico y no al grande. Por ahí se tarda el doble, para que salgan solo si no hay otra.
#: El MTC lo dijo para la Semana Santa de 2026: Sayán, Oyón y Ambo, Canta y Huayllay, y Cañete y Yauyos, hasta 3 ejes; Pisco y Huancavelica, hasta 2.
#: https://elperuano.pe/noticia/292143-semana-santa-2026-mtc-dispone-la-habilitacion-de-cinco-rutas-alternas-a-la-carretera-central
CON_TOPE = frozenset({"PE-18", "PE-20A", "PE-20C", "PE-24", "PE-26"})
CODIGO = re.compile(r"PE-\d+[A-Z]*")
DEMORA_TOPE = 2.0
#: Para buscar la segunda ruta, lo que está a un paso de la primera tarda esto más: se usa solo si no hay otro lado por donde ir.
CASTIGO = 6.0
#: La otra calzada de una autopista no es otra ruta: lo que cae en el mismo cuadrito de un kilómetro cuenta como la primera.
CUADRITO = 0.01
#: La segunda vale si no repite más de esta parte de los km que hay entre la provincia de origen y Lima, y no tarda más que esto frente a la primera.
#: Con el doble entra la que el MTC dio a los camiones cuando se cortó la Panamericana Sur en diciembre de 2026, de Arequipa a Urcos y Abancay, que
#: aquí tarda 1,7 veces. No entra ir de Piura a Lima por Tarapoto y Huánuco, 2,2 veces.
#: https://www.infobae.com/peru/2026/12/28/panamericana-sur-permanecera-cerrada-durante-15-dias-por-huaicos-mtc-instalara-puente-modular-en-ocona-y-habilitara-ruta-alterna/
REPITE, TARDA = 0.5, 2.0
LIMA = ("1501", "0701")
Punto = tuple[float, float]


class Tramo(NamedTuple):
    """Un pedazo de vía entre dos cruces."""

    a: int
    b: int
    horas: float
    km: float
    puntos: tuple[Punto, ...]
    vias: frozenset[str]

    @property
    def tope(self) -> bool:
        return bool(CON_TOPE & self.vias)

    @property
    def cuadrito(self) -> tuple[int, int]:
        lon, lat = self.puntos[len(self.puntos) // 2]
        return round(lon / CUADRITO), round(lat / CUADRITO)


class Ruta(NamedTuple):
    camino: list[int]
    tope: bool  # pasa por una vía con tope de ejes: a un camión grande no le sirve


def rapidez(etiquetas: dict[str, str]) -> float | None:
    clase = etiquetas.get("highway", "").removesuffix("_link")
    if clase not in RAPIDEZ:
        return None
    return RAPIDEZ[clase] * (AFIRMADO if etiquetas.get("surface") in SIN_ASFALTO else 1)


def _pedazos(v: dict, veces: Counter) -> Iterator[Tramo]:
    cruces = [i for i, n in enumerate(v["n"]) if veces[n] > 1 or i in (0, len(v["n"]) - 1)]
    for i, j in zip(cruces, cruces[1:]):
        puntos = tuple(map(tuple, v["g"][i:j + 1]))
        km = sum(metros(p, q) for p, q in zip(puntos, puntos[1:])) / 1000
        yield Tramo(v["n"][i], v["n"][j], km / rapidez(v["t"]), km, puntos, frozenset(CODIGO.findall(v["t"].get("ref", ""))))


def tramos(vias: Iterable[dict]) -> list[Tramo]:
    """Las vías partidas en sus cruces. Los dos sentidos valen: a la escala de una provincia, la calle de al lado es la misma ruta."""
    sirven = [v for v in vias if rapidez(v["t"])]
    veces = Counter(n for v in sirven for n in v["n"])
    return [t for v in sirven for t in _pedazos(v, veces)]


def cercano(nodos: dict[int, Punto], punto: Punto) -> int | None:
    lon, lat = punto
    ancho = math.cos(math.radians(lat))
    nodo = min(nodos, key=lambda n: ((nodos[n][0] - lon) * ancho) ** 2 + (nodos[n][1] - lat) ** 2)
    return nodo if metros(nodos[nodo], punto) <= LEJOS_M else None


class Red:
    """La red de un país vista desde un mercado."""

    def __init__(self, vias: Iterable[dict], mercado: Punto, de: Callable[[Punto], str]):
        self.tramos, self.de = tramos(vias), de
        self.pasos: dict[int, list[tuple[int, int]]] = defaultdict(list)
        sitio: dict[int, Punto] = {}
        for i, t in enumerate(self.tramos):
            self.pasos[t.a].append((t.b, i))
            self.pasos[t.b].append((t.a, i))
            sitio[t.a], sitio[t.b] = t.puntos[0], t.puntos[-1]
        self.meta = cercano(sitio, mercado)
        if self.meta is None:
            raise ValueError("el mercado queda lejos de toda vía de esta red")
        self.sigue = self._hacia(frozenset(), DEMORA_TOPE)
        self.nodos = {n: sitio[n] for n in self.sigue}

    def _hacia(self, castigados: frozenset[int], demora_tope: float) -> dict[int, tuple[int, int]]:
        """Dijkstra desde el mercado: nodo → (el siguiente hacia Lima, por qué tramo). El que no está no tiene camino."""
        horas, sigue = {self.meta: 0.0}, {self.meta: (self.meta, -1)}
        cola = [(0.0, self.meta)]
        while cola:
            h, nodo = heapq.heappop(cola)
            if h > horas[nodo]:
                continue
            for otro, i in self.pasos[nodo]:
                t = self.tramos[i]
                llega = h + t.horas * (CASTIGO if i in castigados else 1) * (demora_tope if t.tope else 1)
                if llega < horas.get(otro, math.inf):
                    horas[otro], sigue[otro] = llega, (nodo, i)
                    heapq.heappush(cola, (llega, otro))
        return sigue

    def _ruta(self, sigue: dict[int, tuple[int, int]], nodo: int) -> Ruta:
        camino = []
        while nodo != self.meta:
            nodo, i = sigue[nodo]
            camino.append(i)
        km = sum(self.tramos[i].km for i in camino if self.tramos[i].tope)
        return Ruta(camino, km > LEJOS_M / 1000)

    def primera(self, origen: Punto) -> Ruta:
        """La ruta más rápida. Sin tramos si la provincia no tiene carretera hasta Lima en esta red."""
        nodo = cercano(self.nodos, origen)
        return Ruta([], False) if nodo is None else self._ruta(self.sigue, nodo)

    def segunda(self, origen: Punto, primera: Ruta) -> Ruta:
        """Otro paso para cuando la primera se corta: primero uno para cualquier camión y, si no, uno con tope de ejes. Sin tramos si no lo hay."""
        nodo = cercano(self.nodos, origen)
        cerca = {self.tramos[i].cuadrito for i in primera.camino}
        castigados = frozenset(i for i, t in enumerate(self.tramos) if t.cuadrito in cerca)
        for demora in (DEMORA_TOPE, 1.0) if primera.camino else ():
            otra = self._ruta(self._hacia(castigados, demora), nodo)
            if self._es_otra(otra, primera, castigados):
                return otra
        return Ruta([], False)

    def _es_otra(self, otra: Ruta, primera: Ruta, cerca: frozenset[int]) -> bool:
        """Si de verdad va por otro lado. No cuenta la provincia de donde sale ni Lima, que toda ruta cruza."""
        ajenas = {self.provincia(primera.camino[0]), *LIMA}
        km = {i: self.tramos[i].km for i in otra.camino if self.provincia(i) not in ajenas}
        repite = sum(n for i, n in km.items() if i in cerca)
        return bool(km) and repite <= REPITE * sum(km.values()) and self.horas(otra.camino) <= TARDA * self.horas(primera.camino)

    def horas(self, camino: list[int]) -> float:
        return sum(self.tramos[i].horas for i in camino)

    def provincia(self, i: int) -> str:
        puntos = self.tramos[i].puntos
        return self.de(puntos[len(puntos) // 2])

    def puntos(self, camino: list[int]) -> list[tuple[Punto, int]]:
        """Los puntos de la ruta en el orden en que se recorre, cada uno con su tramo."""
        salen: list[tuple[Punto, int]] = []
        nodo = self.meta
        for i in reversed(camino):
            t = self.tramos[i]
            salen += [(p, i) for p in (t.puntos if t.a == nodo else t.puntos[::-1])]
            nodo = t.b if t.a == nodo else t.a
        return salen[::-1]

    def cruza(self, camino: list[int]) -> list[tuple[str, float, str]]:
        """(provincia, km, vías nacionales) de la ruta, en orden. La provincia que toca dos veces sale una, en su primer lugar."""
        km: dict[str, float] = {}
        vias: dict[str, set[str]] = defaultdict(set)
        puntos = self.puntos(camino)
        for (p, i), (q, _) in zip(puntos, puntos[1:]):
            if (donde := self.de(p)):
                km[donde] = km.get(donde, 0.0) + metros(p, q) / 1000
                vias[donde] |= self.tramos[i].vias
        return [(p, n, " ".join(sorted(vias[p]))) for p, n in km.items()]

    def linea(self, camino: list[int]) -> list[Punto]:
        """La ruta con un punto cada ``PASO_M`` metros: alcanza para saber si un corte queda en ella."""
        salen: list[Punto] = []
        for p, _ in self.puntos(camino):
            if not salen or metros(salen[-1], p) >= PASO_M:
                salen.append(p)
        return [(round(x, 4), round(y, 4)) for x, y in salen]


def por_celda(de: Callable[[Punto], str], lado: float = 0.005) -> Callable[[Punto], str]:
    """La misma respuesta para todo un cuadrito de medio kilómetro: preguntar por cada punto tarda minutos."""
    vistos: dict[tuple[int, int], str] = {}

    def una(punto: Punto) -> str:
        celda = round(punto[0] / lado), round(punto[1] / lado)
        if celda not in vistos:
            vistos[celda] = de(punto)
        return vistos[celda]

    return una


def busca(red: Red, capitales: dict[str, Punto]) -> dict[tuple[str, int], Ruta]:
    """(origen, 1 o 2) → su ruta. 1 es la usual y 2 la otra; el origen sin segunda no la trae."""
    salen = {}
    for origen, punto in sorted(capitales.items()):
        primera = red.primera(punto)
        salen.update({(origen, n): r for n, r in enumerate((primera, red.segunda(punto, primera)), 1) if r.camino})
    return salen


def filas(red: Red, rutas: dict[tuple[str, int], Ruta]) -> Iterator[tuple]:
    """``origen,ruta,orden,provincia,km,vias,horas,tope``."""
    for (origen, cual), ruta in rutas.items():
        pasa = [x for x in red.cruza(ruta.camino) if x[1] >= MINIMO_KM]
        fin = round(red.horas(ruta.camino), 1), "si" if ruta.tope else "no"
        yield from ((origen, cual, orden, p, round(km, 1), vias, *fin) for orden, (p, km, vias) in enumerate(pasa, 1))


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    p.add_argument("--vias", type=Path, required=True)
    p.add_argument("--sale", type=Path, required=True)
    a = p.parse_args()
    vias = [v for nombre in RED for v in lee_vias(a.vias, nombre)[0]]
    capitales = {x["ubigeo"]: (x["lon"], x["lat"]) for x in json.loads(UBIGEO.read_text(encoding="utf-8"))["provinces"]}
    distritos = Distritos()
    red = Red(vias, MERCADO, por_celda(lambda p: distritos.de(*project(*p))[:4]))
    rutas = busca(red, capitales)
    with a.sale.open("w", encoding="utf-8", newline="") as f:
        csv.writer(f, lineterminator="\n").writerows([("origen", "ruta", "orden", "provincia", "km", "vias", "horas", "tope"), *filas(red, rutas)])
    lineas = {f"{origen}-{cual}": recorta(red.linea(r.camino)) for (origen, cual), r in rutas.items()}
    a.sale.with_suffix(".json.gz").write_bytes(gzip.compress(json.dumps(lineas, separators=(",", ":")).encode(), mtime=0))
    con = [{o for o, cual in rutas if cual == n} for n in (1, 2)]
    print(f"{len(con[0])} provincias con ruta y {len(con[1])} con una segunda. Sin ruta: {', '.join(sorted(set(capitales) - con[0])) or 'ninguna'}")


if __name__ == "__main__":
    main()
