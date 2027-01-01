"""Lo que pasó contra lo que se dijo: por pregunta, regla, alimento y semana, cuántos casos hubo, cuánto perdieron y cuántos cayeron en cada rango.

Es lo único que lee la firma que se renueva sola (``firma_viva.py``). Sale de dos sitios:

* **los sellos** (``pronostico_sello.py``), hechos antes de que existiera la semana que pronostican. Uno que falta, que se hizo otro día, que no dice su lunes o
  que no coincide con su huella no cuenta, y se dice por qué;
* **el examen** (``firma_examen.csv``), con los lunes de antes del primer sello, hasta que haya bastantes sellados. Nunca se mezclan dos notas de un mismo lunes.

La fuente corrige precios viejos y el índice se vuelve a empalmar cada año. Por eso lo sellado se lleva a la edición de hoy con el cambio del día de que partió.

Lo que el freno no deja publicar no cuenta: nadie lo vio, y un solo alimento en plena crisis le quitaría el pronóstico a los otros cuatro.
"""

from __future__ import annotations

import csv
import json
import math
from collections import defaultdict
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Callable, Iterable, NamedTuple, Optional, Sequence

import numpy as np

from .pronostico_notas import CON_NOTA
from .pronostico_panel import Vista, lunes_entre, semana_de
from .pronostico_sello import LIMA, intacto

SEMANA = timedelta(days=7)
#: El primer lunes con sello. Antes solo hay examen.
PRIMERO = date(2027, 1, 4)
EXAMEN = Path(__file__).with_name("firma_examen.csv")
#: rango → sus dos cuantiles.
RANGOS = {50: (0.25, 0.75), 80: (0.10, 0.90), 90: (0.05, 0.95)}
SELLO, DEL_EXAMEN = "sello", "examen"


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


def _caso(q: Sequence[float], real: float, base: float) -> tuple[float, ...]:
    """La pérdida, en partes del precio de que partió, y si cayó en cada rango."""
    pierde = [max(t * (real - x), (t - 1) * (real - x)) for t, x in zip(CON_NOTA, q)]
    return sum(pierde) / len(pierde) / base, *(int(q[CON_NOTA.index(a)] <= real <= q[CON_NOTA.index(b)]) for a, b in RANGOS.values())


# --- Los sellos ------------------------------------------------------------------------------------------------------------

def _defecto(sello: dict, lunes: date) -> Optional[str]:
    if not intacto(sello):
        return "no coincide con su huella"
    if sello.get("lunes") != lunes.isoformat():
        return f"dice que es del {sello.get('lunes')}"
    hecho = datetime.fromisoformat(sello["hecho"].replace("Z", "+00:00")).astimezone(LIMA).date()
    return None if hecho == lunes else f"se hizo el {hecho}"


def _lee(ruta: Path, lunes: date) -> tuple[Optional[dict], str]:
    """El sello, o por qué no cuenta."""
    try:
        sello = json.loads(ruta.read_text(encoding="utf-8"))
        defecto = _defecto(sello, lunes)
    except FileNotFoundError:
        return None, "falta"
    except (ValueError, KeyError, AttributeError) as exc:
        return None, f"no se puede leer ({type(exc).__name__})"
    return (None, defecto) if defecto else (sello, "")


def sellos(carpeta: Path, lunes: date) -> tuple[dict[date, dict], dict[date, str]]:
    """Los buenos de antes de ``lunes``, y los que no cuentan con su motivo."""
    buenos, malos = {}, {}
    for cada in lunes_entre(PRIMERO, lunes - SEMANA):
        sello, motivo = _lee(carpeta / f"{cada}.json", cada)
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


def _de_una(r: dict, lunes: date, verdad: Vista) -> Iterable[tuple[date, tuple[float, ...]]]:
    """Los casos de una respuesta que ya se conocen."""
    hoy = _en(verdad, r["serie"], r["lugar"], date.fromisoformat(r["parteDe"]["fecha"]))
    if not math.isfinite(hoy):
        return
    historia, cambio = verdad.de(r["serie"], r["lugar"]), hoy / r["parteDe"]["valor"]
    for n, q in enumerate(r["semanas"]):
        semana = lunes + n * SEMANA
        donde = semana_de(semana) - verdad.primera
        if donde < len(historia) and np.isfinite(historia[donde]):
            yield semana, _caso([x * cambio for x in q], float(historia[donde]), hoy)


def _se_vio(r: dict, frenos: dict[tuple[str, str], float]) -> bool:
    """``movido``: cuánto se movía ese alimento ese lunes, en veces la mitad de su rango. Una regla sin freno cuenta entera."""
    return r.get("movido", 0) <= frenos.get((r["serie"].split(".", 1)[0], r["regla"]), math.inf)


def de_sellos(buenos: dict[date, dict], verdades: dict[str, Vista], frenos: dict[tuple[str, str], float]) -> list[Cuenta]:
    """``verdades``: pregunta → lo que pasó; una que no está no se cuenta. ``frenos``: (pregunta, regla) → desde cuánto movimiento no se publica."""
    suma: dict[tuple, list] = defaultdict(list)
    for lunes, sello in buenos.items():
        for r in sello["respuestas"]:
            pregunta, alimento = r["serie"].split(".", 1)
            if pregunta in verdades and _se_vio(r, frenos):
                for semana, caso in _de_una(r, lunes, verdades[pregunta]):
                    suma[pregunta, r["regla"], alimento, semana].append(caso)
    return [junta(clave, SELLO, casos) for clave, casos in sorted(suma.items())]


def junta(clave: tuple[str, str, str, date], de: str, casos: list[tuple]) -> Cuenta:
    pierde, *caen = (sum(x) for x in zip(*casos))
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


#: pregunta → lo que pasó, con la última versión de cada dato.
Verdades = Callable[[Path], dict[str, Vista]]
