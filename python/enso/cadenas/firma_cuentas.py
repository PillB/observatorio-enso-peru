"""Lo que pasó contra lo que se dijo: por pregunta, regla, alimento y semana, cuántos casos hubo, cuánto perdieron y cuántos cayeron en cada rango.

Es lo único que lee la firma que se renueva sola (``firma_viva.py``). Sale de dos sitios:

* **los sellos** (``pronostico_sello.py``), hechos antes de que existiera la semana que pronostican. Uno que falta, que se hizo después del martes, que no dice su
  lunes o que no coincide con su huella no cuenta, y se dice por qué;
* **el examen** (``firma_examen.csv``), con los lunes de antes del primer sello, hasta que haya bastantes sellados. Nunca se mezclan dos notas de un mismo lunes.

La fuente corrige precios viejos y el índice se vuelve a empalmar cada año. Por eso lo sellado se lleva a la edición de hoy con el cambio del medio de los últimos
días que se conocían al sellar: un índice nuevo los mueve a todos; una corrección de un solo día, a ninguno.

Lo que el freno no deja publicar no cuenta: nadie lo vio, y un solo alimento en plena crisis le quitaría el pronóstico a los otros cuatro. Esa semana queda con 0
casos: se sabe qué pasó, y no es lo mismo que una fuente callada.
"""

from __future__ import annotations

import csv
import json
import math
from collections import defaultdict
from datetime import date, datetime, timedelta
from pathlib import Path
from statistics import median
from typing import Iterable, NamedTuple, Optional, Sequence

import numpy as np

from .pronostico_notas import CON_NOTA
from .pronostico_panel import DatosNoSirven, Vista, lunes_entre, semana_de
from .pronostico_sello import LIMA, TARDE, intacto

SEMANA = timedelta(days=7)
#: El primer lunes con sello. Antes solo hay examen.
PRIMERO = date(2027, 1, 4)
EXAMEN = Path(__file__).with_name("firma_examen.csv")
#: rango → sus dos cuantiles.
RANGOS = {50: (0.25, 0.75), 80: (0.10, 0.90), 90: (0.05, 0.95)}
SELLO, DEL_EXAMEN = "sello", "examen"
#: Se pega al nombre de la regla de rango más ancho, para contar aparte los casos en que de verdad se usa.
MOVIDOS = "@movidos"


class Tramo(NamedTuple):
    """Un nombre con que se cuenta una regla, y de qué movimiento a cuál: más de ``desde`` y hasta ``hasta``, en veces la mitad del rango. Y hasta qué ``salto`` en los
    últimos días, en veces lo que se mueve de una semana a la otra."""

    nombre: str
    desde: float = -math.inf
    hasta: float = math.inf
    salto: float = math.inf

    def lleva(self, movido: float, salto: float = 0) -> bool:
        return self.desde < movido <= self.hasta and salto <= self.salto


#: (pregunta, regla) → cómo se cuenta. Una que no está cuenta entera.
Tramos = dict[tuple[str, str], tuple[Tramo, ...]]


class Cuenta(NamedTuple):
    """``semana``: el lunes de la semana pronosticada, no el día en que se pronosticó."""

    pregunta: str
    regla: str
    alimento: str
    semana: date
    de: str
    casos: int
    perdida: float
    en50: int
    en80: int
    en90: int


def caso(q: Sequence[float], real: float, base: float) -> tuple[float, ...]:
    """La pérdida, en partes del precio de que partió, y si cayó en cada rango."""
    pierde = [max(t * (real - x), (t - 1) * (real - x)) for t, x in zip(CON_NOTA, q)]
    return sum(pierde) / len(pierde) / base, *(int(q[CON_NOTA.index(a)] <= real <= q[CON_NOTA.index(b)]) for a, b in RANGOS.values())


# --- Los sellos ------------------------------------------------------------------------------------------------------------

def _sin_medir(sello: dict, tramos: Tramos) -> list[str]:
    """Las respuestas que no dicen cuánto se movía su precio, cuando de eso depende si se publicó. Suponer que poco contaría lo que nadie vio."""
    return [r["serie"] for r in sello["respuestas"] if tramos and "movido" not in r and _de(r)[:2] in tramos]


def _de(r: dict) -> tuple[str, str, str]:
    """(pregunta, regla, alimento)"""
    pregunta, alimento = r["serie"].split(".", 1)
    return pregunta, r["regla"], alimento


def _defecto(sello: dict, lunes: date, tramos: Tramos) -> Optional[str]:
    if not intacto(sello):
        return "no coincide con su huella"
    if sello.get("lunes") != lunes.isoformat():
        return f"dice que es del {sello.get('lunes')}"
    hecho = datetime.fromisoformat(sello["hecho"].replace("Z", "+00:00")).astimezone(LIMA).date()
    if not 0 <= (hecho - lunes).days <= TARDE:
        return f"se hizo el {hecho}"
    return f"no dice cuánto se movía {', '.join(sin)}" if (sin := sorted({*_sin_medir(sello, tramos)})) else None


def _lee(ruta: Path, lunes: date, tramos: Tramos) -> tuple[Optional[dict], str]:
    """El sello, o por qué no cuenta."""
    try:
        sello = json.loads(ruta.read_text(encoding="utf-8"))
        defecto = _defecto(sello, lunes, tramos)
    except FileNotFoundError:
        return None, "falta"
    except (ValueError, KeyError, AttributeError) as exc:
        return None, f"no se puede leer ({type(exc).__name__})"
    return (None, defecto) if defecto else (sello, "")


def sellos(carpeta: Path, lunes: date, tramos: Tramos) -> tuple[dict[date, dict], dict[date, str]]:
    """Los buenos de antes de ``lunes``, y los que no cuentan con su motivo."""
    buenos, malos = {}, {}
    for cada in lunes_entre(PRIMERO, lunes - SEMANA):
        sello, motivo = _lee(carpeta / f"{cada}.json", cada, tramos)
        if sello:
            buenos[cada] = sello
        else:
            malos[cada] = motivo
    return buenos, malos


def _en(verdad: Vista, serie: str, lugar: str, dia: date) -> float:
    """El precio de ese día como lo dice hoy la fuente, o ``nan``."""
    semana = semana_de(dia) - verdad.primera
    dias = verdad.dias(serie, lugar)
    return float(dias[semana, dia.weekday()]) if 0 <= semana < len(dias) else math.nan


def _cambio(parte: dict, verdad: Vista, serie: str, lugar: str) -> float:
    """Cuánto cambió de nivel la serie desde que se selló: el cambio del medio de los últimos días de entonces. ``nan`` si la fuente ya no trae ninguno."""
    entonces = parte.get("ultimos") or [[parte["fecha"], parte["valor"]]]
    veces = [_en(verdad, serie, lugar, date.fromisoformat(dia)) / valor for dia, valor in entonces]
    hay = [v for v in veces if math.isfinite(v)]
    return median(hay) if hay else math.nan


def _de_una(r: dict, lunes: date, verdad: Vista) -> Iterable[tuple[date, tuple[float, ...]]]:
    """Los casos de una respuesta que ya se conocen."""
    cambio = _cambio(r["parteDe"], verdad, r["serie"], r["lugar"])
    if not math.isfinite(cambio):
        return
    historia, base = verdad.de(r["serie"], r["lugar"]), cambio * r["parteDe"]["valor"]
    for n, q in enumerate(r["semanas"]):
        semana = lunes + n * SEMANA
        donde = semana_de(semana) - verdad.primera
        if donde < len(historia) and np.isfinite(historia[donde]):
            yield semana, caso([x * cambio for x in q], float(historia[donde]), base)


def _conocidos(r: dict, lunes: date, verdad: Vista) -> list[tuple[date, tuple[float, ...]]]:
    """Ninguno si la fuente dejó de traer ese alimento: los demás siguen."""
    try:
        return list(_de_una(r, lunes, verdad))
    except DatosNoSirven:
        return []


def de_sellos(buenos: dict[date, dict], verdades: dict[str, Vista], tramos: Tramos) -> list[Cuenta]:
    """``verdades``: pregunta → lo que pasó; una que no está no se cuenta."""
    suma: dict[tuple, list] = defaultdict(list)
    for lunes, sello in buenos.items():
        for r in sello["respuestas"]:
            pregunta, regla, alimento = _de(r)
            conocidos = _conocidos(r, lunes, verdades[pregunta]) if pregunta in verdades else []
            for t in tramos.get((pregunta, regla), (Tramo(regla),)):
                for semana, caso in conocidos:
                    suma[pregunta, t.nombre, alimento, semana] += [caso] if t.lleva(r.get("movido", 0), r.get("salto", 0)) else []
    return [junta(clave, SELLO, casos) for clave, casos in sorted(suma.items())]


def junta(clave: tuple[str, str, str, date], de: str, casos: list[tuple]) -> Cuenta:
    pierde, *caen = (sum(x) for x in zip((0.0, 0, 0, 0), *casos))
    return Cuenta(*clave, de, len(casos), pierde, *caen)


# --- El examen -------------------------------------------------------------------------------------------------------------

def del_examen(ruta: Path = EXAMEN) -> list[Cuenta]:
    with open(ruta, encoding="utf-8", newline="") as f:
        return [Cuenta(x["pregunta"], x["regla"], x["alimento"], date.fromisoformat(x["semana"]), DEL_EXAMEN, int(x["casos"]), float(x["perdida"]),
                       int(x["en50"]), int(x["en80"]), int(x["en90"])) for x in csv.DictReader(f)]


def escribe_examen(cuentas: Iterable[Cuenta], ruta: Path = EXAMEN) -> None:
    campos = [c for c in Cuenta._fields if c != "de"]
    with open(ruta, "w", encoding="utf-8", newline="") as f:
        salida = csv.writer(f, lineterminator="\n")
        salida.writerow(campos)
        salida.writerows([f"{x:.5g}" if isinstance(x, float) else x for x in (getattr(c, k) for k in campos)] for c in sorted(cuentas))
