"""Elige y prueba la regla con que se proyectan los casos de dengue del país (``enso/tablero/den_pais.py``).

    python -m tools.dengue_pais prueba                 # rehace la prueba y escribe datos/den_pais.json
    python -m tools.dengue_pais prueba --revisa        # sale con 1 si el archivo guardado no es el que da la prueba
    python -m tools.dengue_pais historia --zip Temporal_extract_South_America_V1_4.zip --sigue 2026-01-04=429,465,…

La prueba va hacia adelante. En cada semana con 500 casos o más se pronostica viendo solo lo anterior, con la última semana incompleta como
llega de verdad, y el rango se calcula con temporadas (de agosto a julio) que ya habían terminado. Cada temporada pesa igual: los errores de una
misma epidemia se parecen, y contarlos sueltos dejaría que 2024 decidiera todo.

Qué se compara: seguir igual, seguir creciendo como en las 2, 4 u 8 últimas semanas, eso mismo apagándose, el cambio habitual de la época y
la mitad de cada uno. ``anidada`` es lo que habría pasado eligiendo cada temporada la que iba ganando: sin eso, escoger la mejor de
una lista mirando sus notas la hace parecer mejor de lo que es.

Un bloque se publica si cumple las tres reglas de ``REGLAS``. Son un juicio nuestro, no una norma, y se fijaron después de un primer ensayo.
"""

from __future__ import annotations

import argparse
import csv
import io
import json
import random
import sys
import zipfile
from collections import defaultdict
from datetime import date, timedelta
from math import exp, log
from pathlib import Path
from typing import Callable, NamedTuple, Optional

from enso.tablero import den_pais as dp

SEMANA = timedelta(weeks=1)
#: De la segunda a la quinta semana después de la última cerrada, como el pronóstico por distrito, y las cuatro que siguen.
BLOQUES = ((2, 5), (6, 9))
NIVELES = (0.05, 0.10, 0.25, 0.50, 0.75, 0.90, 0.95)
#: El desvío, en logaritmo, de lo que se corrige por el atraso en la última semana y en la anterior. En cinco cortes de diciembre de 2026 los
#: departamentos se apartaron 0,12 y 0,03 de la media (``tools.dengue_entrena.VISTO``); el país se aparta menos, así que es la opción severa.
ATRASO = (0.03, 0.12)
SEMILLA = 20261231
#: Temporadas terminadas que hacen falta para calcular un rango, y probadas antes de poder elegir una regla con ellas.
PARA_RANGO, PARA_ELEGIR = 8, 2
REGLAS = {"mejoraMinima": 0.10, "coberturaMinima": 0.70, "anchoMaximo": 5.0}
ELEGIDA = "mitad"


class Origen(NamedTuple):
    domingo: date
    temporada: int
    #: Las semanas −8 a 0, en logaritmo, como se verían ese día.
    vistas: list[float]
    epoca: list[float]


def temporada(d: date) -> int:
    return d.year if d.month >= 8 else d.year - 1


# --- Las reglas que se comparan ---------------------------------------------------------------------------------------------

def _ritmo(v: list[float], semanas: int) -> float:
    """La pendiente por semana de la recta que mejor pasa por las últimas ``semanas`` + 1."""
    y, medio = v[-semanas - 1:], semanas / 2
    return sum((i - medio) * n for i, n in enumerate(y)) / sum((i - medio) ** 2 for i in range(semanas + 1))


def _crece(semanas: int) -> Callable[[Origen, int], list[float]]:
    return lambda o, n: [_ritmo(o.vistas, semanas) * h for h in range(1, n + 1)]


def _apagada(semanas: int) -> Callable[[Origen, int], list[float]]:
    return lambda o, n: [_ritmo(o.vistas, semanas) * a for a in dp.apagado(n)]


def _mitad(o: Origen, n: int) -> list[float]:
    """La que se publica, con el mismo código que corre cada día."""
    return [log(x) - o.vistas[-1] for x in dp.combina(o.vistas[-1], _ritmo(o.vistas, 2), o.epoca[:n])]


REGLAS_COMPARADAS: dict[str, Callable[[Origen, int], list[float]]] = {
    "igual": lambda o, n: [0.0] * n, "crece2": _crece(2), "crece4": _crece(4), "crece8": _crece(8), "apagada2": _apagada(2), "apagada4": _apagada(4),
    "epoca": lambda o, n: o.epoca[:n], "mitad": _mitad}


# --- Los errores -----------------------------------------------------------------------------------------------------------

def origenes(h: dp.Historia, semilla: int = SEMILLA) -> list[Origen]:
    azar, out = random.Random(semilla), []
    for d in sorted(h.casos):
        logs, ruido = [h.log(d - i * SEMANA) for i in range(8, -1, -1)], [azar.gauss(0, s) for s in ATRASO]
        if None in logs or (h.casos[d] + h.casos[d - SEMANA]) / 2 < dp.MINIMO:
            continue
        epoca = dp.habitual(h, d, BLOQUES[-1][1])
        if epoca:
            out.append(Origen(d, temporada(d), [*logs[:-2], logs[-2] + ruido[0], logs[-1] + ruido[1]], epoca))
    return out


def error(h: dp.Historia, o: Origen, regla: str, bloque: tuple[int, int]) -> Optional[float]:
    """Cuánto se apartó lo que hubo de lo que se dijo, en logaritmo; ``None`` si el bloque no ha terminado."""
    desde, hasta = bloque
    hubo = [h.casos.get(o.domingo + i * SEMANA) for i in range(desde, hasta + 1)]
    if None in hubo:
        return None
    camino = REGLAS_COMPARADAS[regla](o, hasta)
    return log(sum(hubo) / sum(exp(o.vistas[-1] + x) for x in camino[desde - 1:]))


def _por_temporada(h: dp.Historia, todos: list[Origen], regla: str, bloque: tuple[int, int]) -> dict[int, list[float]]:
    out: dict[int, list[float]] = defaultdict(list)
    for o in todos:
        e = error(h, o, regla, bloque)
        if e is not None:
            out[o.temporada].append(e)
    return dict(out)


def cuantiles(errores: dict[int, list[float]]) -> list[float]:
    """Los de ``NIVELES``, con el mismo peso para cada temporada y el centro en cero. Se mira solo el tamaño del error: hay unas quince
    temporadas, y sacar de ellas un lado para arriba y otro para abajo dejó fuera, hacia arriba, 24 de cada 100 fechas en vez de 10
    (``docs/rondas/2026-12-31-dengue-proyeccion.md``)."""
    pares = sorted((abs(e), 1 / len(v) / len(errores)) for v in errores.values() for e in v)
    medios, suma, i = [], pares[0][1], 0
    for p in (0.5, 0.8, 0.9):
        while suma < p - 1e-12 and i < len(pares) - 1:
            i += 1
            suma += pares[i][1]
        medios.append(pares[i][0])
    return [*(-m for m in reversed(medios)), 0.0, *medios]


def wis(e: float, q: list[float]) -> float:
    """El error ponderado de intervalos (Bracher y otros, 2021), en logaritmo (Bosse y otros, 2023). Menos es mejor."""
    total = 0.5 * abs(e - q[3])
    for i, cola in enumerate(NIVELES[:3]):
        abajo, arriba = q[i], q[-1 - i]
        total += cola * (arriba - abajo) + max(abajo - e, 0) + max(e - arriba, 0)
    return total / 3.5


# --- La prueba --------------------------------------------------------------------------------------------------------------

def _media(x: list[float]) -> float:
    return sum(x) / len(x)


class Nota(NamedTuple):
    wis: float
    cubre: float
    error: float
    ancho: float


def _nota(errores: list[float], q: list[float]) -> Nota:
    """La de una temporada, con el rango calculado antes de que empezara."""
    return Nota(_media([wis(e, q) for e in errores]), _media([q[1] <= e <= q[5] for e in errores]), _media([abs(e - q[3]) for e in errores]), q[5] - q[1])


def hacia_adelante(errores: dict[int, list[float]]) -> dict[int, Nota]:
    out = {}
    for t in sorted(errores):
        antes = {s: v for s, v in errores.items() if s < t}
        if len(antes) >= PARA_RANGO:
            out[t] = _nota(errores[t], cuantiles(antes))
    return out


def _resume(notas: list[Nota], base: list[Nota]) -> dict:
    referencia = _media([n.wis for n in base])
    return {"wis": round(_media([n.wis for n in notas]), 3), "contraIgual": round(_media([n.wis for n in notas]) / referencia, 2),
            "cobertura80": round(_media([n.cubre for n in notas]), 2), "errorTipico": round(exp(_media([n.error for n in notas])), 2),
            "ancho80": round(exp(_media([n.ancho for n in notas])), 1)}


def _anidada(notas: dict[str, dict[int, Nota]]) -> dict[int, str]:
    """La regla que se habría elegido antes de cada temporada."""
    temporadas = sorted(notas["igual"])
    return {t: min(notas, key=lambda r: (_media([notas[r][s].wis for s in temporadas[:i]]), r)) for i, t in enumerate(temporadas) if i >= PARA_ELEGIR}


def _publica(r: dict, anidada: dict, margen: float) -> bool:
    return (max(r["contraIgual"], anidada["contraIgual"]) <= 1 - REGLAS["mejoraMinima"] and r["cobertura80"] >= REGLAS["coberturaMinima"]
            and exp(2 * margen) <= REGLAS["anchoMaximo"])


def dejando_una(errores: dict[int, list[float]]) -> float:
    """Con un rango tan ancho como el que se publica: el de todas las demás temporadas, también las que vinieron después. Es lo que se le dice a
    quien mira el número; ``cobertura80`` es de rangos hechos con menos temporadas, que salían más anchos."""
    dentro = []
    for t, v in errores.items():
        q = cuantiles({s: e for s, e in errores.items() if s != t})
        dentro.append(_media([q[1] <= e <= q[5] for e in v]))
    return round(_media(dentro), 2)


def _ya_terminadas(errores: dict[int, list[float]], t: int) -> dict[int, list[float]]:
    return {s: e for s, e in errores.items() if s < t}


def _creciendo(h: dp.Historia, todos: list[Origen], tramo: tuple[int, int], errores: dict[int, list[float]]) -> dict:
    """La misma prueba, solo con las fechas en que el país venía subiendo 5 % por semana o más: es cuando más se mira y cuando peor le va."""
    suben = _por_temporada(h, [o for o in todos if _ritmo(o.vistas, 4) > 0.05], ELEGIDA, tramo)
    con_rango = {t: v for t, v in suben.items() if len(_ya_terminadas(errores, t)) >= PARA_RANGO}
    notas = [_nota(v, cuantiles(_ya_terminadas(errores, t))) for t, v in con_rango.items()]
    return {"fechas": sum(map(len, con_rango.values())), "cobertura80": round(_media([n.cubre for n in notas]), 2)}


def bloque(h: dp.Historia, todos: list[Origen], tramo: tuple[int, int]) -> dict:
    errores = {r: _por_temporada(h, todos, r, tramo) for r in REGLAS_COMPARADAS}
    notas = {r: hacia_adelante(e) for r, e in errores.items()}
    elegidas, final = _anidada(notas), cuantiles(errores[ELEGIDA])
    base = list(notas["igual"].values())
    comparadas = {r: _resume(list(n.values()), base) for r, n in notas.items()}
    anidada = {**_resume([notas[r][t] for t, r in elegidas.items()], [notas["igual"][t] for t in elegidas]), "eligio": {str(t): r for t, r in elegidas.items()}}
    return {
        "desde": tramo[0], "hasta": tramo[1], "margen": round(final[5], 3), "dentro": dejando_una(errores[ELEGIDA]),
        "temporadas": len(base), "fechas": sum(len(errores[ELEGIDA][t]) for t in notas[ELEGIDA]), "comparadas": comparadas,
        "anidada": anidada, "creciendo": _creciendo(h, todos, tramo, errores[ELEGIDA]),
        "porTemporada": {str(t): {"cobertura80": round(n.cubre, 2), "wis": round(n.wis, 3)} for t, n in notas[ELEGIDA].items()},
        "publica": _publica(comparadas[ELEGIDA], anidada, final[5])}


def prueba(doc: dict) -> dict:
    h = dp.Historia.de(doc["historia"])
    todos = origenes(h)
    return {**{k: v for k, v in doc.items() if k not in ("bloques", "regla", "reglasParaPublicar")}, "regla": ELEGIDA, "reglasParaPublicar": REGLAS,
            "bloques": [bloque(h, todos, b) for b in BLOQUES]}


# --- La historia ------------------------------------------------------------------------------------------------------------

def semanas_de(filas) -> dict[date, float]:
    """La suma de los distritos del Perú por semana, de una tabla de OpenDengue. La fila del país no sirve: en años viejos no coincide con sus
    distritos ni con el Observatorio del CDC."""
    out: dict[date, float] = defaultdict(float)
    for f in filas:
        if (f["adm_0_name"], f["T_res"]) == ("PERU", "Week") and f["adm_2_name"] != "NA":
            out[date.fromisoformat(f["calendar_start_date"])] += float(f["dengue_total"])
    return dict(out)


def _sin_huecos(todo: dict[date, float]) -> list[date]:
    """Los domingos de la primera semana a la última. Un hueco o una semana que no empieza en domingo se dice y no se rellena."""
    desde, hasta = min(todo), max(todo)
    esperadas = [desde + i * SEMANA for i in range((hasta - desde).days // 7 + 1)]
    faltan, sobran = [[d.isoformat() for d in sorted(x)] for x in (set(esperadas) - set(todo), set(todo) - set(esperadas))]
    if faltan or sobran or desde.isoweekday() != 7:
        raise ValueError(f"la historia no es una semana tras otra desde un domingo: empieza el {desde}, faltan {faltan[:5]}, fuera de lugar {sobran[:5]}")
    return esperadas


def une(semanas: dict[date, float], sigue: dict[date, float]) -> dict:
    """Una sola lista sin huecos; ``sigue`` reemplaza desde su primera semana."""
    corta = min(sigue, default=date.max)
    todo = {**{d: n for d, n in semanas.items() if d < corta}, **sigue}
    domingos = _sin_huecos(todo)
    return {"desde": domingos[0].isoformat(), "valores": [round(todo[d]) for d in domingos]}


def _sigue(texto: Optional[str]) -> dict[date, float]:
    if not texto:
        return {}
    desde, valores = texto.split("=")
    return {date.fromisoformat(desde) + i * SEMANA: float(n) for i, n in enumerate(valores.split(","))}


def _del_zip(ruta: Path) -> dict[date, float]:
    with zipfile.ZipFile(ruta) as z, z.open(z.namelist()[0]) as f:
        return semanas_de(csv.DictReader(io.TextIOWrapper(f, "utf-8")))


# --- Correr -----------------------------------------------------------------------------------------------------------------

def texto(doc: dict) -> str:
    return json.dumps(doc, ensure_ascii=False, separators=(",", ":")) + "\n"


def _informa(doc: dict) -> None:
    for b in doc["bloques"]:
        print(f"Semanas {b['desde']} a {b['hasta']}: {'se publica' if b['publica'] else 'no se publica'}; {b['temporadas']} temporadas, {b['fechas']} fechas; "
              f"rango ×{exp(2 * b['margen']):.1f}, dentro {b['dentro']:.2f}; "
              f"creciendo cubre {b['creciendo']['cobertura80']:.2f} en {b['creciendo']['fechas']} fechas")
        for r, n in sorted([*b["comparadas"].items(), ("(anidada)", b["anidada"])], key=lambda x: x[1]["wis"]):
            print(f"  {r:10} wis {n['wis']:.3f}  contra igual {n['contraIgual']:.2f}  cubre {n['cobertura80']:.2f}  error típico ×{n['errorTipico']:.2f}  ancho ×{n['ancho80']}")


def main(argv: Optional[list[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("paso", choices=("prueba", "historia"))
    ap.add_argument("--revisa", action="store_true", help="no escribe: compara con lo guardado")
    ap.add_argument("--zip", type=Path, help="Temporal_extract_South_America de OpenDengue")
    ap.add_argument("--sigue", help="las semanas que siguen, del CDC: DOMINGO=n,n,n")
    o = ap.parse_args(argv)
    if o.paso == "historia" and not o.zip:
        ap.error("«historia» necesita --zip, el archivo de OpenDengue")
    guardado = dp.DATOS.read_text(encoding="utf-8")
    doc = json.loads(guardado)
    if o.paso == "historia":
        doc["historia"] = une(_del_zip(o.zip), _sigue(o.sigue))
    nuevo = prueba(doc)
    _informa(nuevo)
    if o.revisa:
        if texto(nuevo) == guardado:
            return 0
        print("::error::den_pais.json no es lo que da la prueba: corra «python -m tools.dengue_pais prueba» y revise qué cambió", file=sys.stderr)
        return 1
    dp.DATOS.write_text(texto(nuevo), encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
