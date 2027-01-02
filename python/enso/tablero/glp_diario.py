"""Cuántos grifos registraron precio de GLP vehicular en dos días seguidos, por provincia y día, guardado de un año al otro.

La lista de OSINERGMIN empieza de nuevo cada enero, y la regla de la señal necesita saber de cada grifo sus 28 días anteriores: eso
solo está en la lista. Estas cuentas sí se pueden guardar, porque no dicen de qué grifo son. No cambian la regla ni la señal, y no se
publican en el sitio: quedan en la rama ``data-glp`` para probar durante 2027 una regla que no necesite a cada grifo
(docs/tablero/glp-senal.md, «Año nuevo»).
"""

from __future__ import annotations

import json
import re
from collections import Counter
from datetime import date
from pathlib import Path
from typing import Iterable, Mapping

from .glp_regla import MINIMO

ESQUEMA, TOTAL = "glp-diario/1", "PE"
#: Enero de 2027 se juzga a ciegas (docs/tablero/glp-senal.md): nada de ese mes se guarda antes de tiempo.
DESDE = date(2027, 2, 1).toordinal()
#: Un año y el mes que hace falta para compararlo con el anterior.
GUARDA = 400
NOTA = "Grifos que registraron precio de GLP vehicular ese día o el anterior. PE es todo el país. Un día que no está es un día sin dato, no un cero."
_DIA, _LUGAR = re.compile(r"\d{4}-\d\d-\d\d"), re.compile(r"PE|\d{4}")


class NoSeEntiende(RuntimeError):
    """El archivo de cuentas está y no es el que este programa escribe: no se pisa."""


def cuenta(registros: Mapping[tuple, set], dia: int) -> Counter:
    """{provincia: cuántos grifos registraron ese día o el anterior}, con el total del país en ``PE``."""
    out = Counter()
    for (lugar, _), dias in registros.items():
        if dia in dias or dia - 1 in dias:
            out[TOTAL] += 1
            out[lugar] += 1
    return out


def dias_enteros(inicio: int, vistos: Iterable[int]) -> list[int]:
    """Los que se pueden contar: con registros ese día y el anterior, los dos dentro de lo leído."""
    vistos = set(vistos)
    return sorted(d for d in vistos if d - 1 in vistos and d > inicio and d >= DESDE)


def bien(dias: object) -> bool:
    return isinstance(dias, dict) and all(
        _DIA.fullmatch(d) and isinstance(c, dict) and TOTAL in c and all(_LUGAR.fullmatch(k) and type(n) is int and n >= 0 for k, n in c.items())
        for d, c in dias.items())


def abre(ruta: Path) -> dict[str, dict[str, int]]:
    """{día: {provincia: cuenta}}. Que el archivo no esté es lo normal la primera vez; que esté roto, no."""
    if not ruta.exists():
        return {}
    try:
        doc = json.loads(ruta.read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        raise NoSeEntiende(f"{ruta.name} no se pudo leer ({type(e).__name__})") from None
    if not isinstance(doc, dict) or doc.get("schema") != ESQUEMA or not bien(doc.get("dias")):
        raise NoSeEntiende(f"{ruta.name} no tiene la forma {ESQUEMA}")
    return doc["dias"]


def _fila(c: Mapping[str, int], lugares: Iterable[str]) -> dict[str, int]:
    """Quien leyó la lista (``Counter``) sabe que la provincia que no aparece tiene cero. El equipo del Perú calla las chicas: de una que
    no nombra no se sabe nada, y no se anota."""
    return {k: c[k] for k in sorted(lugares) if k in c or isinstance(c, Counter)}


def junta(antes: Mapping[str, dict], nuevas: Mapping[int, Counter]) -> dict[str, dict[str, int]]:
    """Lo guardado con lo leído hoy, que manda. Una provincia entra cuando llega a ``MINIMO`` grifos, y desde entonces se cuenta
    siempre: si un día cae a cero, se guarda el cero. Las que nunca llegan solo van en el total, para no señalar a un negocio."""
    lugares = {k for c in antes.values() for k in c} | {k for c in nuevas.values() for k, n in c.items() if k and n >= MINIMO} | {TOTAL}
    dias = dict(antes) | {date.fromordinal(d).isoformat(): _fila(c, lugares) for d, c in nuevas.items()}
    return {d: dias[d] for d in sorted(dias)[-GUARDA:]}


def texto(dias: Mapping[str, dict]) -> str:
    """Un día por línea: así cada noche cambia solo lo que cambió."""
    filas = ",\n".join(f"{json.dumps(d)}:{json.dumps(c, separators=(',', ':'))}" for d, c in dias.items())
    return f'{{"schema":{json.dumps(ESQUEMA)},"nota":{json.dumps(NOTA, ensure_ascii=False)},"dias":{{\n{filas}\n}}}}\n'


def por_dia(registros: Mapping[tuple, set], inicio: int, vistos: Iterable[int]) -> dict[int, Counter]:
    """{día: cuenta} de todo lo que esta lectura permite contar."""
    return {d: cuenta(registros, d) for d in dias_enteros(inicio, vistos)}


def publicables(nuevas: Mapping[int, Counter]) -> dict[str, dict[str, int]]:
    """Lo que el equipo del Perú puede subir: el total y las provincias que algún día de estos llegan a ``MINIMO``."""
    lugares = {TOTAL} | {k for c in nuevas.values() for k, n in c.items() if k and n >= MINIMO}
    return {date.fromordinal(d).isoformat(): {k: c[k] for k in sorted(lugares)} for d, c in nuevas.items()}


def anota(ruta: Path, nuevas: Mapping[int, Mapping]) -> int:
    """Suma al archivo los días de esta lectura y dice cuántos. Sin días que contar no toca nada."""
    if not nuevas:
        return 0
    todo = texto(junta(abre(ruta), nuevas))
    ruta.parent.mkdir(parents=True, exist_ok=True)
    nuevo = ruta.with_suffix(".tmp")
    nuevo.write_text(todo, encoding="utf-8")
    nuevo.replace(ruta)
    return len(nuevas)
