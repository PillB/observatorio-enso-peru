"""Lo básico por departamento, para la firma que se renueva sola (``firma_viva.py``): lo que se selló cada lunes contra lo que pasó.

Se decide con las mismas reglas que los precios. Cambia qué es un caso: **un departamento y un lunes**. Se conoce cuando termina la cuarta semana, y por eso cada caso
va en esa semana. Lo que pasó lo cuenta ``pronostico_canasta.py`` con lo que hoy dice la fuente, los dos lados con la misma lista: un índice nuevo no mueve el cambio.

El primer sello se conoce el 1 de febrero de 2027. Hasta que haya bastantes, la cuenta lleva también el examen (``firma_examen_canasta.csv``) y los cuatro lunes de
diciembre de 2026 que el examen dejó sin contestar (``firma_canasta_diciembre.json``). Sin ellos, en febrero se sabría justo la mitad de las últimas ocho semanas, y un
solo lunes perdido dejaría la pantalla vacía.
"""

from __future__ import annotations

import json
import math
from datetime import date
from pathlib import Path
from typing import Iterator, Optional

from . import firma_cuentas as cuentas
from . import pronostico_canasta as canasta
from .firma_cuentas import DEL_EXAMEN, SELLO, SEMANA, Cuenta
from .pronostico_canasta_sello import FIRMA
from .pronostico_notas import CON_NOTA
from .pronostico_panel import DatosNoSirven, Uso, Vista, semana_de

PREGUNTA, CARPETA = "canasta", "sellos-canasta"
EXAMEN = Path(__file__).with_name("firma_examen_canasta.csv")
DICIEMBRE = Path(__file__).with_name("firma_canasta_diciembre.json")
#: Lo que pide quien sella de la firma, rija o no (``pronostico_canasta_sello.firma_de``). ``anchoMayor``: de 2022 a 2026 casi no hubo rangos de 80 % más
#: anchos que esos puntos, y no se sabe cómo les va. Uno más ancho no se publica, y aquí no cuenta: nadie lo vio, y contener con él no dice nada de los demás.
SU_EXAMEN = ("origenes", "rangos", "ventaja", "anchoMayor")
#: Lo que costaba antes vale 100: el sello dice cuánto cambia, en %, y la pérdida va en partes de ese costo.
ANTES = 100.0


def primera() -> dict:
    """La firma de quien valida."""
    return json.loads(FIRMA.read_text(encoding="utf-8"))


def lo_que_paso(carpeta: Path) -> Optional[Vista]:
    """``None`` si no se puede leer: desde ahí deja de saberse, y a las pocas semanas deja de renovarse."""
    try:
        return canasta.tabla(carpeta, Uso.PUBLICAR).solo_de(canasta.pregunta().objetivos).verdad()
    except (DatosNoSirven, OSError) as exc:
        print(f"::warning::No se sabe cuánto costó lo básico. {type(exc).__name__}: {exc}")
        return None


def _costo(paso: Vista, departamento: str, semana: date) -> float:
    """Las cuatro semanas que terminan con esa contra las cuatro de antes, o ``nan`` si todavía no se sabe o la fuente ya no trae ese departamento."""
    clave = (f"{canasta.SERIE}.{departamento}", departamento)
    donde = semana_de(semana) - paso.primera
    return float(paso.de(*clave)[donde]) if clave in set(paso.claves) and 0 <= donde < len(paso.semanas) else math.nan


def _caso(cambio: dict[str, float], costo: float, mayor: float) -> list[tuple[float, ...]]:
    q = [ANTES + cambio[f"p{round(100 * n):02d}"] for n in CON_NOTA]
    return [cuentas.caso(q, costo, ANTES)] if cambio["p90"] - cambio["p10"] <= mayor else []


def _de_uno(sello: dict, semana: date, paso: Vista, de: str) -> Iterator[Cuenta]:
    mayor = primera()["anchoMayor"]
    for r in sello["respuestas"]:
        costo = _costo(paso, r["departamento"], semana)
        for dice in r["respuestas"] if math.isfinite(costo) else ():
            yield cuentas.junta((PREGUNTA, dice["regla"], r["departamento"], semana), de, _caso(dice["cambio"], costo, mayor))


def de_sellos(buenos: dict[date, dict], paso: Vista, de: str = SELLO) -> list[Cuenta]:
    return [c for lunes, sello in buenos.items() for c in _de_uno(sello, lunes + (canasta.MES - 1) * SEMANA, paso, de)]


def diciembre() -> dict[date, dict]:
    return {date.fromisoformat(lunes): dijo for lunes, dijo in json.loads(DICIEMBRE.read_text(encoding="utf-8"))["lunes"].items()}


def todas(carpeta: Path, rama: Path, lunes: date) -> tuple[list[Cuenta], dict[date, str]]:
    """Las del examen, las de diciembre y las de los sellos de antes de ``lunes``; y los lunes sin un sello que cuente, con su motivo."""
    buenos, malos = cuentas.sellos(rama / CARPETA, lunes, {})
    paso = lo_que_paso(carpeta)
    nuevas = [*de_sellos(diciembre(), paso, DEL_EXAMEN), *de_sellos(buenos, paso)] if paso else []
    return [*cuentas.del_examen(EXAMEN), *nuevas], malos
