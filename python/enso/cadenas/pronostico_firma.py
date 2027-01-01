"""La firma de quien valida: cambia la nota con que se eligió una regla por la de su examen, y dice qué rangos se pueden dibujar.

``pronostico_firma.json`` lo escribe la validación, no quien hace el pronóstico. Vale para la regla que examinó y hasta la fecha que ella puso: otra regla,
o la misma después de vencer, vuelve a salir sin firma. También dice qué alimentos no firmó (``sinFirma``) y qué regla rechazó (``rechazo``), con su motivo.
"""

from __future__ import annotations

from datetime import date
from pathlib import Path
from typing import Optional

FIRMA = Path(__file__).with_name("pronostico_firma.json")
PIDE = ("modelo", "clase", "firma", "rangos", "origenes", "crisis", "finDeAnio", "ahora", "dibuja", "vence")


def vale(prueba: dict, firma: dict, origen: date) -> bool:
    return firma["modelo"] == prueba["modelo"] and firma["clase"] == prueba["clase"] and origen < date.fromisoformat(firma["vence"])


def _nota(firma: dict, alimento: str) -> dict:
    """La regla simple no promete mejora: va en cero."""
    return {"origenes": firma["origenes"], "mejora": 0, "li95": 0, "ls95": 0, "cobertura80": firma["rangos"]["cada"][alimento],
            "crisis": firma["crisis"], "finDeAnio": firma["finDeAnio"], "ahora": firma["ahora"][alimento]}


def con_firma(prueba: dict, firma: Optional[dict], origen: date) -> dict:
    """``prueba``: lo que eligió ``pronostico_prueba.py``. Una firma a la que le falta algo es un error, no una firma."""
    if firma is None:
        return prueba
    if "rechazo" in firma:
        return {**prueba, "rechazo": firma["rechazo"]} if firma["modelo"] == prueba["modelo"] else prueba
    if faltan := [k for k in PIDE if k not in firma]:
        raise ValueError(f"la firma de {firma.get('modelo')} no trae {', '.join(faltan)}")
    if not vale(prueba, firma, origen):
        return prueba
    return {**prueba, "firma": firma["firma"], "rangos": firma["rangos"], "dibuja": firma["dibuja"], "sinFirma": firma.get("sinFirma", {}),
            "acierto": {a: _nota(firma, a) for a in prueba["acierto"]}}
