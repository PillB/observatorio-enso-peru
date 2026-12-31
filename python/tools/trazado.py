"""Traza un recorrido sobre las calles de OpenStreetMap. Solo cuentas: qué calles entran y qué sale lo dice ``build_trazos_desvios``.

El camino pasa, en orden, por los puntos que se le dan. Respeta el sentido de cada calle, no entra a un túnel ni a un paso a
desnivel (es lo que se inunda) y prefiere las calles que nombra el plan: por las demás solo pasa si no hay otra forma.
"""

from __future__ import annotations

import heapq
import math
import re
import unicodedata
from collections import defaultdict

#: Una calle que el plan no nombra pesa esto más. Una de servicio, el doble: son playas de estacionamiento y retornos.
OTRA, SERVICIO = 4.0, 8.0
#: Un tramo largo se parte cada tantos metros: así un punto cae en su calzada y no en la de enfrente, que tiene un nodo más cerca.
PASO_M = 20.0
NO_PASA = {"busway", "footway", "cycleway", "construction", "proposed"}


class SinCamino(ValueError):
    """No hay cómo ir de un punto al siguiente por calles abiertas en ese sentido."""


class DaVueltas(ValueError):
    """El camino pasa dos veces por el mismo tramo: un punto quedó en la calzada de enfrente o lejos de la vía."""


def sin_tildes(texto: str | None) -> str:
    plano = "".join(c for c in unicodedata.normalize("NFD", texto or "") if unicodedata.category(c) != "Mn")
    return re.sub(r"\s+", " ", plano).strip().lower()


def metros(a, b) -> float:
    return math.hypot((a[0] - b[0]) * 111_320 * math.cos(math.radians((a[1] + b[1]) / 2)), (a[1] - b[1]) * 110_574)


def largo(linea) -> float:
    return sum(metros(a, b) for a, b in zip(linea, linea[1:]))


def bajo_tierra(t: dict) -> bool:
    return t.get("tunnel", "no") != "no" or t.get("layer", "0").startswith("-")


def sentidos(t: dict) -> tuple[bool, bool]:
    """(se va en el orden de los puntos, se vuelve). Una rotonda es de un solo sentido aunque no lo diga."""
    if t.get("oneway") == "-1":
        return False, True
    una = t.get("oneway") in {"yes", "1", "true"} or t.get("junction") == "roundabout" or t["highway"] == "motorway"
    return True, not una or t.get("oneway") == "no"


def rotulo(t: dict) -> str:
    """El nombre y el código de la vía, sin tildes: por cualquiera de los dos la nombra un plan."""
    return sin_tildes(f"{t.get('name', '')} {t.get('ref', '')}")


def _pasa(t: dict, tuneles: bool) -> bool:
    return t["highway"] not in NO_PASA and (tuneles or not bajo_tierra(t)) and t.get("access") not in {"no", "private"}


class Calles:
    """Las calles de una zona como un grafo con sentido. ``nombradas``: expresión con las calles que dice el plan, sin tildes.
    ``tuneles``: en la ciudad son lo que se inunda; en la sierra son la carretera."""

    def __init__(self, vias: list[dict], nombradas: str, paso: float = PASO_M, tuneles: bool = False):
        self.xy: dict = {}
        self.paso = paso
        self.sale: dict = defaultdict(list)
        patron = re.compile(nombradas)
        for v in vias:
            if _pasa(v["t"], tuneles):
                self._agrega(v, bool(patron.search(rotulo(v["t"]))))

    def _agrega(self, v: dict, nombrada: bool) -> None:
        t = v["t"]
        peso = 1.0 if nombrada else SERVICIO if t["highway"] == "service" else OTRA
        va, vuelve = sentidos(t)
        nodos = list(self._partido(v))
        for a, b in zip(nodos, nodos[1:]):
            d = metros(self.xy[a], self.xy[b])
            if va:
                self.sale[a].append((b, d * peso, d, v))
            if vuelve:
                self.sale[b].append((a, d * peso, d, v))

    def _partido(self, v: dict):
        """Los nodos de la vía, con otros intermedios donde el tramo es largo."""
        for k, (n, p) in enumerate(zip(v["n"], v["g"])):
            if k:
                q = v["g"][k - 1]
                partes = max(1, math.ceil(metros(p, q) / self.paso))
                for i in range(1, partes):
                    medio = (v["id"], k, i)
                    self.xy[medio] = [q[0] + (p[0] - q[0]) * i / partes, q[1] + (p[1] - q[1]) * i / partes]
                    yield medio
            self.xy[n] = p
            yield n

    def cerca(self, punto, radio: float) -> dict:
        """{nodo: metros} a ``radio`` o menos de ``punto``."""
        hay = {n: metros(p, punto) for n, p in self.xy.items() if abs(p[1] - punto[1]) * 110_574 <= radio}
        hay = {n: d for n, d in hay.items() if d <= radio}
        if not hay:
            raise SinCamino(f"ninguna calle a {radio:.0f} m de {punto}")
        return hay

    def _tramo(self, desde: dict, hasta: dict) -> tuple[dict, dict]:
        """El costo a cada nodo de ``hasta`` desde el mejor de ``desde`` {nodo: costo que ya trae}, y por dónde se llegó."""
        costo, viene, listo = dict(desde), {}, set()
        cola = [(c, str(n), n) for n, c in desde.items()]
        heapq.heapify(cola)
        faltan = set(hasta)
        while cola and faltan:
            c, _, n = heapq.heappop(cola)
            if n in listo:
                continue
            listo.add(n)
            faltan.discard(n)
            for m, peso, d, v in self.sale[n]:
                if c + peso < costo.get(m, math.inf):
                    costo[m], viene[m] = c + peso, (n, d, v)
                    heapq.heappush(cola, (c + peso, str(m), m))
        return costo, viene

    def ruta(self, puntos: list, radio: float | list[float] = 15.0, tira: float = 1.0) -> list[tuple]:
        """[(nodo, metros desde el anterior, vía)]: el mejor camino que pasa cerca de todos los puntos, en orden.
        ``radio``: uno para todos o uno por punto. ``tira``: cuánto pesa apartarse un metro del punto. Entre ciudades va bajo: no hay
        que entrar a la plaza y salir."""
        radios = radio if isinstance(radio, list) else [radio] * len(puntos)
        llega = {n: d * tira for n, d in self.cerca(puntos[0], radios[0]).items()}
        tramos = []
        for p, r in zip(puntos[1:], radios[1:], strict=True):
            meta = self.cerca(p, r)
            costo, viene = self._tramo(llega, meta)
            llega = {n: costo[n] + d * tira for n, d in meta.items() if n in costo}
            if not llega:
                raise SinCamino(f"no se llega a {p}")
            tramos.append(viene)
        n = min(llega, key=llega.get)
        camino = []
        for viene in reversed(tramos):
            while n in viene:
                antes, d, v = viene[n]
                camino.append((n, d, v))
                n = antes
        return [(n, 0.0, None)] + camino[::-1]


def nombres(camino: list[tuple]) -> list[tuple[str, float]]:
    """[(calle, metros)] en el orden en que se recorren. Un tramo sin nombre va con «»."""
    out: list[list] = []
    for _, d, v in camino[1:]:
        nombre = v["t"].get("name", "")
        if out and out[-1][0] == nombre:
            out[-1][1] += d
        else:
            out.append([nombre, d])
    return [(n, d) for n, d in out]


def sin_vueltas(linea: list, cual: str) -> list:
    """La misma línea, o ``DaVueltas`` con el lugar: ningún tramo se recorre dos veces, ni de ida ni de regreso."""
    vistos: set = set()
    for a, b in zip(map(tuple, linea), map(tuple, linea[1:])):
        if a != b and vistos & {(a, b), (b, a)}:
            raise DaVueltas(f"{cual}: pasa dos veces entre {a} y {b}. Mueva el punto más cercano a la calzada por donde va, o cambie su radio")
        vistos.add((a, b))
    return linea


def vuelta_en_u(linea: list, grados: float = 150.0) -> list:
    """Los puntos donde el recorrido gira sobre sí mismo: casi siempre, un punto puesto en la calzada de enfrente."""
    def rumbo(a, b):
        return math.degrees(math.atan2(b[1] - a[1], (b[0] - a[0]) * math.cos(math.radians(a[1]))))
    out = []
    for a, b, c in zip(linea, linea[1:], linea[2:]):
        giro = abs((rumbo(b, c) - rumbo(a, b) + 180) % 360 - 180)
        if giro > grados:
            out.append(b)
    return out
