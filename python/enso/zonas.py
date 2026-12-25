"""Qué distritos cubre cada nivel de un aviso dibujado por zonas, para pintar el mapa por departamento, provincia y distrito.

Los avisos del SENAMHI (meteorológicos, de precipitaciones para 24 horas) se publican como polígonos, uno por nivel; un
mismo aviso tiene zonas de nivel 2, 3 y 4. Un departamento se pinta con el **nivel más alto** que el aviso le da en
alguno de sus distritos (la regla de Meteoalarm y de los avisos por condado del NWS: la unidad toma el peor nivel que
la toca), y al pasar o tocar se ve el nivel de cada provincia y cada distrito.

Cómo se decide que un nivel «toca» un distrito: los polígonos del aviso y los límites del INDECI
(``data/limites-ign.json.gz``) se llevan a una grilla de ``CELL`` grados (unos 2,2 km); un distrito toma el nivel más
alto que cubre al menos ``MIN_SHARE`` de sus celdas. Un distrito más chico que una celda se mira en su punto
representativo. Alternativas medidas y descartadas (``docs/niveles-de-aviso.md``):

* El centro del distrito dentro del polígono (lo que hacía el mapa de detalle): un distrito grande cubierto en un 40 %
  por la zona roja quedaba fuera si su centro caía en la amarilla.
* Cualquier contacto: los bordes de los polígonos del SENAMHI y los límites simplificados (≈110 m) no coinciden, y cada
  distrito vecino de una zona aparecía en ella por una astilla.
* Intersección exacta de polígonos (shapely/GEOS): exacta, pero agrega una dependencia compilada al recolector del Perú
  y a Actions para una diferencia por debajo del error de los límites simplificados.

Sin dependencias: rasterización por líneas de barrido (regla par-impar), en tiempo proporcional al perímetro.
"""

from __future__ import annotations

import math
from functools import lru_cache
from typing import Iterable, Optional

#: Lado de la celda de la grilla, en grados (≈2,2 km en el ecuador).
CELL = 0.02
#: Parte mínima de las celdas de un distrito que un nivel debe cubrir para darle ese nivel (5 %: deja fuera las
#: astillas de borde, que en los avisos de diciembre de 2026 eran de menos del 2 %).
MIN_SHARE = 0.05
#: Recuadro de la grilla (lon0, lat0, lon1, lat1): el Perú con margen.
BOX = (-81.5, -18.6, -68.4, 0.2)
_W = math.ceil((BOX[2] - BOX[0]) / CELL)
_H = math.ceil((BOX[3] - BOX[1]) / CELL)

Ring = list  # [(lon, lat), …]


def _row_of(lat: float) -> float:
    return (lat - BOX[1]) / CELL


def raster(rings: Iterable[Ring]) -> set[int]:
    """Celdas (``fila * ancho + columna``) cuyo centro cae dentro de los anillos (regla par-impar: los huecos y las
    partes que se superponen se restan como en GeoJSON). Cada lado del anillo solo visita las filas que cruza."""
    rows: dict[int, list[float]] = {}
    for ring in rings:
        n = len(ring)
        if n < 3:
            continue
        for k in range(n):
            x1, y1 = ring[k - 1]
            x2, y2 = ring[k]
            if y1 == y2:
                continue
            if y1 > y2:
                x1, y1, x2, y2 = x2, y2, x1, y1
            # Filas cuyo centro (j + 0,5) está en [y1, y2): cada cruce se cuenta una vez.
            j0 = max(0, math.ceil(_row_of(y1) - 0.5))
            j1 = min(_H - 1, math.ceil(_row_of(y2) - 0.5) - 1)
            for j in range(j0, j1 + 1):
                yc = BOX[1] + (j + 0.5) * CELL
                rows.setdefault(j, []).append(x1 + (yc - y1) * (x2 - x1) / (y2 - y1))
    out: set[int] = set()
    for j, xs in rows.items():
        xs.sort()
        for a, b in zip(xs[0::2], xs[1::2]):
            i0 = max(0, math.ceil((a - BOX[0]) / CELL - 0.5))
            i1 = min(_W - 1, math.ceil((b - BOX[0]) / CELL - 0.5) - 1)
            base = j * _W
            out.update(range(base + i0, base + i1 + 1))
    return out


def cell_at(lon: float, lat: float) -> Optional[int]:
    i, j = int((lon - BOX[0]) / CELL), int((lat - BOX[1]) / CELL)
    return j * _W + i if 0 <= i < _W and 0 <= j < _H else None


def _polygon(c: list) -> list[Ring]:
    return [r for r in c if isinstance(r, list)]


def _multipolygon(c: list) -> list[Ring]:
    return [r for poly in c if isinstance(poly, list) for r in poly if isinstance(r, list)]


_RINGS = {"Polygon": _polygon, "MultiPolygon": _multipolygon}


def geometry_rings(geom: dict) -> list[Ring]:
    """Los anillos de un Polygon o MultiPolygon GeoJSON (o de un polígono Esri con ``rings``), en (lon, lat)."""
    if not isinstance(geom, dict):
        return []
    read = _RINGS.get(geom.get("type"))
    if read and isinstance(geom.get("coordinates"), list):
        return read(geom["coordinates"])
    return list(geom["rings"]) if isinstance(geom.get("rings"), list) else []


class Grid:
    """Las celdas de cada distrito (``cells``) y el distrito de cada celda (``owner``)."""

    def __init__(self, districts: dict[str, dict], scale: int):
        self.cells: dict[str, list[int]] = {}
        self.owner: dict[int, str] = {}
        for code, d in districts.items():
            rings = [[(r[k] / scale, r[k + 1] / scale) for k in range(0, len(r), 2)]
                     for poly in d.get("polys") or [] for r in poly]
            cells = raster(rings)
            if not cells:
                # Más chico que una celda (varios distritos de Lima o del Callao): su punto representativo.
                cells = {c for c in [_representative(d, scale)] if c is not None}
            self.cells[code] = sorted(cells)
            for c in cells:
                self.owner.setdefault(c, code)

    def levels(self, by_level: dict[int, set[int]]) -> dict[str, int]:
        """El nivel de cada distrito tocado: el más alto que cubre al menos ``MIN_SHARE`` de sus celdas.
        ``by_level``: rango (1 amarillo, 2 naranja, 3 rojo) → celdas cubiertas por ese nivel."""
        top = _top_cells(by_level)
        touched = {self.owner[c] for c in top if c in self.owner}
        # Los distritos de una sola celda prestada (su punto representativo, que puede ser de un vecino).
        touched |= {code for code, cells in self.cells.items() if len(cells) == 1 and cells[0] in top}
        out = {code: _share_rank([top.get(c, 0) for c in self.cells[code]]) for code in touched}
        return {code: rank for code, rank in out.items() if rank}


def _top_cells(by_level: dict[int, set[int]]) -> dict[int, int]:
    """Celda → el nivel más alto que la cubre."""
    top: dict[int, int] = {}
    for rank, cells in by_level.items():
        for c in cells:
            if top.get(c, 0) < rank:
                top[c] = rank
    return top


def _share_rank(ranks: list[int]) -> int:
    """El nivel más alto que cubre al menos ``MIN_SHARE`` de las celdas (con sus niveles en ``ranks``), o 0."""
    need = max(1, MIN_SHARE * len(ranks))
    for rank in (3, 2, 1):
        if sum(1 for r in ranks if r >= rank) >= need:
            return rank
    return 0


def _representative(d: dict, scale: int) -> Optional[int]:
    """Una celda dentro del distrito: el centro de su recuadro o, si cae afuera, el primer vértice."""
    b = d.get("bbox") or []
    if len(b) == 4:
        return cell_at((b[0] + b[2]) / 2 / scale, (b[1] + b[3]) / 2 / scale)
    return None


@lru_cache(maxsize=1)
def grid() -> Grid:
    from .limites import DATA

    import gzip
    import json

    with gzip.open(DATA, "rt", encoding="utf-8") as fh:
        data = json.load(fh)
    return Grid(data["districts"], data["scale"])


def covered(rings: list[Ring]) -> set[int]:
    """Las celdas de un dibujo cuyos anillos llegan sueltos (``geopoly.cap_rings``), sin decir cuál es hueco de cuál. Uno que
    cae entero dentro de otro es su hueco; dentro de dos, una isla del hueco o una parte que otra zona también cubre, y se
    pinta. Con la regla par-impar sobre todos juntos, dos zonas del mismo nivel que se pisan se borraban donde coinciden."""
    cells = [raster([r]) for r in rings]
    around = [{j for j, b in enumerate(cells) if a < b} for a in cells]
    out: set[int] = set()
    for i, c in enumerate(cells):
        if len(around[i]) % 2 == 0:
            out |= c.difference(*(h for j, h in enumerate(cells) if around[j] == around[i] | {i}))
    return out


def _geometry_cells(geom: dict) -> set[int]:
    return raster(geometry_rings(geom))


def district_levels(polygons: Iterable[tuple[int, dict]], cover=_geometry_cells) -> dict[str, int]:
    """Distrito → nivel más alto, de los polígonos ``(rango, geometría GeoJSON)`` de un aviso (rango 1 a 3). ``cover``: las
    celdas de una geometría (``covered`` si son anillos sueltos)."""
    by_level: dict[int, set[int]] = {}
    for rank, geom in polygons:
        if rank and rank > 0:
            by_level.setdefault(rank, set()).update(cover(geom))
    return grid().levels(by_level) if by_level else {}


def districts_under(shapes: Iterable[list[Ring]], dep: str) -> list[str]:
    """Los distritos de un departamento en que un dibujo cubre al menos una celda, aunque no llegue a ``MIN_SHARE``; si no
    toca ninguna, todos. Para un departamento que el aviso nombra y que con la regla del 5 % quedaría sin color."""
    cells = set().union(*(covered(rings) for rings in shapes))
    mine = {code: own for code, own in grid().cells.items() if code.startswith(dep)}
    return sorted(code for code, own in mine.items() if not cells.isdisjoint(own)) or sorted(mine)


def pack(levels: dict[str, int]) -> dict[str, list[str]]:
    """{distrito: rango} → {"3": [distritos], "2": […], "1": […]} (lo que va en ``feed.json``: un rango por clave)."""
    out: dict[str, list[str]] = {}
    for code, rank in sorted(levels.items()):
        out.setdefault(str(rank), []).append(code)
    return out


def top_rank(levels: dict[str, int]) -> int:
    return max(levels.values(), default=0)


# ---------------------------------------------------------------------------
# Lectura de ``detail.zones`` (feed.json): lo mismo que ``zoneLevels`` de public/assets/js/lib/zones.js
# ---------------------------------------------------------------------------
def _when(s):
    from datetime import datetime, timezone

    try:
        d = datetime.fromisoformat(str(s).replace("Z", "+00:00"))
    except ValueError:
        return None
    return d if d.tzinfo else d.replace(tzinfo=timezone.utc)


def _zone_live(z: dict, now) -> bool:
    until = _when(z.get("until")) if z.get("until") else None
    return until is None or until >= now


def zone_ranks(levels: dict):
    """(distrito, nivel) de ``levels`` ({"3": [distritos], …}), sin rangos fuera de 1 a 3 ni códigos que no son de
    distrito."""
    for key, codes in levels.items():
        if str(key) in ("1", "2", "3") and isinstance(codes, list):
            yield from ((c, int(key)) for c in codes if isinstance(c, str) and len(c) == 6)


def active_levels(item: dict, now) -> dict[str, int]:
    """Distrito → nivel más alto (1 a 3) de las zonas de un aviso que aún no terminan a la hora ``now``. Un día ya
    pasado no pinta (un aviso de tres días con rojo solo el primero es amarillo desde el segundo). Un rango fuera de
    1 a 3 o un código que no es de distrito se ignora."""
    out: dict[str, int] = {}
    for z in (item.get("detail") or {}).get("zones") or []:
        if not isinstance(z, dict) or not _zone_live(z, now):
            continue
        for c, rank in zone_ranks(z.get("levels") or {}):
            if out.get(c, 0) < rank:
                out[c] = rank
    return out


def by_unit(levels: dict[str, int], digits: int) -> dict[str, int]:
    """El nivel más alto por departamento (``digits=2``) o provincia (``4``) de ``{distrito: nivel}``."""
    out: dict[str, int] = {}
    for code, rank in levels.items():
        k = code[:digits]
        if out.get(k, 0) < rank:
            out[k] = rank
    return out


def _started(z: dict, now) -> bool:
    start = _when(z.get("from")) if z.get("from") else None
    return start is None or start <= now


def split_levels(item: dict, now) -> tuple[dict[str, int], dict[str, int]]:
    """Las zonas de un aviso partidas en (hoy, lo que viene): distrito → nivel más alto de los días ya empezados, y de
    los días que aún no empiezan. El mapa pinta el de hoy y raya el que viene si es más alto (la misma regla que
    ``zoneSplit`` de public/assets/js/lib/zones.js). Una zona sin fecha de inicio cuenta como de hoy."""
    today: dict[str, int] = {}
    later: dict[str, int] = {}
    for z in (item.get("detail") or {}).get("zones") or []:
        if not isinstance(z, dict) or not _zone_live(z, now):
            continue
        out = today if _started(z, now) else later
        for c, rank in zone_ranks(z.get("levels") or {}):
            if out.get(c, 0) < rank:
                out[c] = rank
    return today, later


def later_starts(item: dict, now) -> dict[str, str]:
    """Departamento → inicio (ISO, como lo trae la zona) del primer día que aún no empieza en que el aviso lo toca:
    el «Desde …» de un departamento al que el aviso llega mañana y no hoy."""
    out: dict[str, str] = {}
    for z in (item.get("detail") or {}).get("zones") or []:
        if not isinstance(z, dict) or not _zone_live(z, now) or _started(z, now):
            continue
        _keep_first(out, z)
    return out


def _keep_first(out: dict[str, str], z: dict) -> None:
    start = _when(z.get("from"))
    for dep in {c[:2] for c, _rank in zone_ranks(z.get("levels") or {})}:
        if start and (dep not in out or start < _when(out[dep])):
            out[dep] = z["from"]
