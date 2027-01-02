"""Las toneladas que llegarán a Lima, en la pantalla: salen de lo que su modelo selló el lunes (``pronostico_aspirantes.py``).

La ronda no corre ese modelo, que pide una biblioteca grande y 476 MB de pesos: lee el sello. Así lo que se ve es lo mismo que después se compara con lo que pasó.

* **Apagado** mientras ``pronostico_acierto.json`` nombre una regla que la ronda sí corre: ni siquiera tiene renglón en el estado. Se prende cuando ese archivo nombra al modelo, y
  se publica con la firma de la validación.
* El lunes, hasta que llegue el sello nuevo, sigue lo que dijo el lunes anterior: son cuatro semanas. Si tampoco hay ese, no se pronostica, y el estado lo dice.
* Un sello roto no se reemplaza por el anterior: alguien tiene que mirar qué pasó.
"""

from __future__ import annotations

import json
from datetime import date, datetime, timedelta
from pathlib import Path

from .documento import lunes as lunes_de_la_semana
from .pronostico_aspirantes import SELLOS
from .pronostico_panel import DatosNoSirven
from .pronostico_publica import ACIERTO, NODO, firma_de, firmas_de, la_corre_la_ronda, prueba_de
from .pronostico_sello import LIMA, el_que_esta

GRUPO = "ingreso"


def prendido() -> bool:
    """Si lo elegido es un modelo que la ronda no corre."""
    return not la_corre_la_ronda(GRUPO, json.loads(ACIERTO.read_text(encoding="utf-8"))[GRUPO]["modelo"])


def el_que_vale(rama: Path, lunes: date) -> dict:
    """El sello de este lunes o, si todavía no está, el del anterior."""
    for cual in (lunes, lunes - timedelta(weeks=1)):
        if (ruta := rama / SELLOS / f"{cual}.json").exists():
            return el_que_esta(ruta)
    raise DatosNoSirven(f"el modelo de toneladas no selló ni el {lunes} ni el lunes anterior")


def _uno(r: dict, lunes: date, prueba: dict) -> dict:
    """Sin lo que se mueve: a las toneladas el examen no les encontró un tramo que pida freno."""
    alimento, base = r["serie"].split(".")[1], round(r["parteDe"]["valor"])
    semanas = [{"fecha": (lunes + timedelta(days=7 * n - 1)).isoformat(), **{f"p{round(100 * t):02d}": round(v) for t, v in zip(r["niveles"], valores)}, "base": base}
               for n, valores in enumerate(r["semanas"], start=1)]
    return {"nodo": f"{NODO[GRUPO][0]}-{alimento}", "corte": (lunes - timedelta(days=1)).isoformat(), "clase": prueba["clase"], "semanas": semanas, **firma_de(prueba, alimento, 0, 0)}


def arma(sello: dict, prueba: dict) -> list[dict]:
    dijo = [r for r in sello["respuestas"] if (r["grupo"], r["regla"]) == (GRUPO, prueba["modelo"])]
    if not dijo:
        raise DatosNoSirven(f"{prueba['modelo']} calló el {sello['lunes']}: {sello['calla'].get(f'{GRUPO}:' + prueba['modelo'], 'no está en el sello')}")
    return [_uno(r, date.fromisoformat(sello["lunes"]), prueba) for r in dijo]


def del_dia(rama: Path, ahora: datetime) -> tuple[list[dict], str]:
    """(Lo que va a la pantalla, de qué lunes es.) Nada si la validación bajó el modelo a la regla simple: esa sale del sello de los precios."""
    lunes = lunes_de_la_semana(ahora.astimezone(LIMA).date())
    prueba = prueba_de(GRUPO, lunes, firmas_de(rama / "firma.json", lunes))
    if la_corre_la_ronda(GRUPO, prueba["modelo"]):
        return [], lunes.isoformat()
    sello = el_que_vale(rama, lunes)
    return arma(sello, prueba), sello["lunes"]
