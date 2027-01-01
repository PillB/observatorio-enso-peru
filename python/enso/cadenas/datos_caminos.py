"""Qué parte de cada alimento sale de un lugar cuya ruta a Lima está cortada hoy.

Es una cuenta, no un efecto: junta lo que cada provincia suele mandar en estas semanas (``origenes``), por dónde pasa su ruta (``rutas-a-lima.csv``, de
``tools/cadenas_rutas.py``) y los cortes totales del último reporte del MTC (rama ``data-vias-mtc``). No dice que algo dejó de llegar por un corte.

Un corte está en una ruta si coinciden el código de la vía **y** la provincia, y si su punto queda a menos de ``CERCA_KM`` de la ruta. Nunca por la
provincia sola. El corte sin vía o sin provincia no se reparte: se cuenta aparte.

Los tramos que el MTC da por restringidos (paso por horas, un solo carril, un desvío) van aparte, con la misma regla: por ahí se pasa.
"""

from __future__ import annotations

import csv
import io
import math
import re
from collections import defaultdict
from datetime import date, timedelta
from typing import Iterable, NamedTuple, Optional

from ..tablero.ext_mtc_tabla import panamericana
from .origenes import PorSemana, nombres, usual, vecinas

#: El punto que da el MTC puede caer a unas cuadras de la vía; a más de esto, es otra parte de la misma carretera.
CERCA_KM = 5.0
#: Un origen con menos que esto de lo que suele llegar, y de lo que llegó en las últimas semanas, va en «otros».
CHICO, ULTIMAS = 0.01, 4
GRADO_KM = 111.2
#: Las columnas que se usan de ``vias_mtc.csv``.
DE_VIAS = {"vigente", "estado", "estado_desde", "ubigeo", "ruta", "tramo", "sector", "km_inicio", "evento", "origen", "ocurrencia", "fecha_evento", "latitud", "longitud", "primer_reporte"}
#: Lo que el reporte escribe si cuenta una protesta. «Acción humana» no alcanza: también es un choque o un derrame. «Bloqueo», tampoco: un derrumbe bloquea.
PROTESTA = re.compile(r"protesta|huelga|manifestantes|manifestaci[oó]n|conflictos? social|disturbios? social|medidas? de fuerza|\bparo (?:de|agrario|general|indefinido|nacional|provincial|regional)\b", re.I)
Punto = tuple[float, float]  # longitud, latitud


class Corte(NamedTuple):
    via: str
    lugar: str  # provincia
    km: str
    desde: date
    que: str
    punto: Optional[Punto]
    entre: str = ""  # con las palabras del MTC: «entre Atico y Ocoña, en La Planchada»
    protesta: bool = False  # solo si el reporte lo dice; callado no es un no


class Camino(NamedTuple):
    pasa: dict[str, frozenset[str]]  # provincia → vías nacionales por las que la cruza
    linea: list[Punto]


def _desde(f: dict[str, str]) -> date:
    """Desde cuándo está cortada: si entró ya cortada a los reportes, desde el hecho; si antes dejaba pasar, desde el reporte que la dio por cortada."""
    reporte = date.fromisoformat(f["estado_desde"].split(" ")[0])
    nueva = f["primer_reporte"] == f["estado_desde"] and f["fecha_evento"]
    return min(reporte, date.fromisoformat(f["fecha_evento"])) if nueva else reporte


def _punto(f: dict[str, str]) -> Optional[Punto]:
    return (float(f["longitud"]), float(f["latitud"])) if f["longitud"] and f["latitud"] else None


def _km(f: dict[str, str]) -> str:
    """El de la vía nacional. Una concesión cuenta el suyo desde más cerca, y el reporte a veces lo pone primero: «Km 41+700 (Km 1074+120)» es el 1074."""
    suyo, otro = f["km_inicio"].split(".")[0], re.search(r"\(\s*km\s*(\d+)\+", f["sector"], flags=re.I)
    return otro[1] if suyo and otro and int(otro[1]) > 2 * int(suyo) else suyo


def _entre(f: dict[str, str]) -> str:
    """«Atico - Ocoña» y «La Planchada Km 765+000- Km 765+650» → «entre Atico y Ocoña, en La Planchada». Lo que el reporte no dice, no se pone."""
    puntas = [x.strip() for x in re.split(r"\s+[-–]\s+", f["tramo"]) if x.strip()]
    sector = re.sub(r"\s*\(?\bkm\b.*$", "", f["sector"], flags=re.I | re.S).strip(" -–,:")
    return ", ".join(x for x in (f"entre {puntas[0]} y {puntas[-1]}" if len(puntas) > 1 else "", f"en {sector}" if sector and sector not in puntas else "") if x)


def _es_protesta(f: dict[str, str]) -> bool:
    return any(PROTESTA.search(f[k]) for k in ("evento", "origen", "ocurrencia"))


def cortes(csv_vias: str, estado: str = "interrumpido") -> tuple[list[Corte], int]:
    """Los cortes totales vigentes y cuántos no dicen su vía o su provincia. Con ``estado="restringido"``, las vías con paso a medias."""
    vigentes = [f for f in csv.DictReader(io.StringIO(csv_vias)) if f["vigente"] == "si" and f["estado"] == estado]
    con = [f for f in vigentes if f["ruta"] and len(f["ubigeo"]) >= 4]
    salen = [Corte(panamericana(f["ruta"], f["ubigeo"][:2]), f["ubigeo"][:4], _km(f), _desde(f), (f["evento"] or f["origen"]).lower(), _punto(f), _entre(f), _es_protesta(f)) for f in con]
    return sorted(salen, key=lambda c: (c.via, c.lugar, float(c.km or 0))), len(vigentes) - len(con)


def caminos(csv_rutas: str, lineas: dict[str, list]) -> dict[str, list[Camino]]:
    """Origen → sus rutas, la usual primero. La segunda cuenta solo si va por alguna provincia que la primera no cruza."""
    pasa: dict[tuple[str, str], dict[str, frozenset[str]]] = defaultdict(dict)
    for f in csv.DictReader(io.StringIO(csv_rutas)):
        pasa[f["origen"], f["ruta"]][f["provincia"]] = frozenset(f["vias"].split())
    salen = {}
    for (origen, ruta), provincias in pasa.items():
        if ruta == "1" or set(provincias) - set(pasa[origen, "1"]):
            salen.setdefault(origen, []).append(Camino(provincias, [tuple(p) for p in lineas[f"{origen}-{ruta}"]]))
    return salen


def _al_tramo(punto: Punto, a: Punto, b: Punto) -> float:
    """Kilómetros de un punto al tramo recto de ``a`` a ``b``."""
    ancho = math.cos(math.radians(punto[1]))
    (ax, ay), (bx, by) = (((x - punto[0]) * ancho, y - punto[1]) for x, y in (a, b))
    dx, dy = bx - ax, by - ay
    parte = min(1.0, max(0.0, -(ax * dx + ay * dy) / largo)) if (largo := dx * dx + dy * dy) else 0.0
    return GRADO_KM * math.hypot(ax + parte * dx, ay + parte * dy)


def _lejos_km(punto: Punto, linea: list[Punto]) -> float:
    return min(_al_tramo(punto, a, b) for a, b in zip(linea, linea[1:] or linea))


def recorta(linea: list[Punto], km: float = 0.3) -> list[Punto]:
    """La misma línea con menos puntos: ninguno de los que quita estaba a más de ``km`` de la que queda (Douglas y Peucker)."""
    quedan, faltan = {0, len(linea) - 1}, [(0, len(linea) - 1)]
    while faltan:
        a, b = faltan.pop()
        lejos, cual = max(((_al_tramo(linea[i], linea[a], linea[b]), i) for i in range(a + 1, b)), default=(0.0, a))
        if lejos > km:
            quedan.add(cual)
            faltan += [(a, cual), (cual, b)]
    return [linea[i] for i in sorted(quedan)]


def en_la_ruta(camino: Camino, hay: Iterable[Corte]) -> list[Corte]:
    return [c for c in hay if c.via in camino.pasa.get(c.lugar, ()) and (c.punto is None or _lejos_km(c.punto, camino.linea) <= CERCA_KM)]


def _desvio(suyos: list[Camino], hay: list[Corte]) -> str:
    if len(suyos) < 2:
        return "no-hay"
    return "cortado" if en_la_ruta(suyos[1], hay) else "abierto"


def _en_la_usual(suyos: list[Camino], hay: list[Corte]) -> list[dict]:
    de = en_la_ruta(suyos[0], hay) if suyos else []
    return [{"via": c.via, "lugar": c.lugar, "km": c.km, "desde": c.desde.isoformat(), "que": c.que, "entre": c.entre, **({"protesta": True} if c.protesta else {})} for c in de]


def _a_medias(suyos: list[Camino], desvio: str, medias: list[Corte]) -> dict:
    """Los tramos con paso restringido de la ruta usual y cuántos tiene la segunda, si está abierta. Sin ninguno, no se pone nada."""
    usual, otra = _en_la_usual(suyos, medias), len(en_la_ruta(suyos[1], medias)) if desvio == "abierto" else 0
    return {**({"restringida": usual} if usual else {}), **({"desvioRestringido": otra} if otra else {})}


def _origen(codigo: str, parte: float, suyos: list[Camino], hay: list[Corte], medias: list[Corte]) -> dict:
    """Una provincia sin carretera hasta Lima manda por río o por avión: no lleva cortes, y se dice que no tiene ruta."""
    desvio = _desvio(suyos, hay)
    return {"lugar": codigo, "nombre": nombres()[codigo]["name"], "parte": round(100 * parte, 1), "cortes": _en_la_usual(suyos, hay), "desvio": desvio,
            **_a_medias(suyos, desvio, medias)}


def _recientes(de: dict[str, PorSemana], total: PorSemana) -> set[str]:
    """Las que mandaron algo en las últimas semanas, aunque no suelan. Sin ellas, su vía cortada no se vería: de 2022 a 2026, en 190 de las 1 270 semanas de los cinco alimentos
    una que no suele mandar ni 1 de cada 100 puso 2 o más. En octubre de 2022 Arequipa mandó 15 de cada 100 tomates."""
    semanas = sorted(total)[-ULTIMAS:]
    todo = sum(total[s] for s in semanas)
    return {c for c, suyo in de.items() if sum(suyo.get(s, 0.0) for s in semanas) >= CHICO * todo}


def arma(alimento: str, dia: date, de: dict[str, PorSemana], total: PorSemana, rutas: dict[str, list[Camino]], hay: list[Corte], medias: list[Corte]) -> dict:
    """``de``: lugar → lunes → toneladas. ``total``: las semanas enteras, lunes → toneladas; las demás no cuentan para lo usual.

    La parte de cada provincia sale de las 25 semanas vecinas, también en Navidad y Año Nuevo: el feriado cambia cuánto llega y casi no cambia quién lo manda. Con solo las cinco
    semanas de la fiesta se equivoca más (18,8 puntos contra 17,0 en las Navidades de 2021 a 2026; 14,5 contra 13,4 en Año Nuevo) y la parte salta de una semana a otra.

    Son las semanas de alrededor del reporte, y no las cuatro últimas de la tabla, que van aparte (``suele``, en ``documento.py``): lo que un corte deja detrás es lo que está por
    salir. En 1 270 semanas de 2022 a 2026, la parte de las cuatro semanas siguientes se erró por 25 puntos con estas y por 31 con las de la tabla."""
    semana, validas = dia - timedelta(days=dia.weekday()), set(total)
    todo = usual(total, semana, validas, epoca=vecinas)
    if not todo:
        raise ValueError(f"no hay tres años de {alimento} para decir cuánto suele mandar cada lugar")
    partes, mandan = {c: (usual(s, semana, validas, epoca=vecinas) or 0.0) / todo for c, s in de.items() if len(c) == 4}, _recientes(de, total)
    grandes = sorted((c for c, p in partes.items() if p >= CHICO or c in mandan), key=lambda c: (-partes[c], c))
    salen = [_origen(c, partes[c], rutas.get(c, []), hay, medias) for c in grandes]
    # Junta muchos caminos: no lleva cortes, y su desvío no dice nada (el documento pide uno de tres valores).
    otros = {"lugar": "otros", "nombre": "Otros lugares", "parte": max(0.0, round(100 - sum(x["parte"] for x in salen), 1)), "cortes": [], "desvio": "abierto"}
    return {"nodo": f"abasto-{alimento}", "fecha": dia.isoformat(), "origenes": [*salen, otros]}
