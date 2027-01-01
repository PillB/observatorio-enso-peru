"""La firma de quien valida: cambia la nota con que se eligió una regla por la de su examen, y dice qué rangos se pueden dibujar.

``pronostico_firma.json`` lo escribe la validación, no quien hace el pronóstico. Vale para la regla que examinó y hasta la fecha que ella puso: otra regla,
o la misma después de vencer, vuelve a salir sin firma. También trae:

* ``sinFirma``: los alimentos que no firmó, con su motivo, y ``rechazados``: las reglas que no pasaron su examen, con el suyo.
* ``freno``: cuánto puede moverse un alimento, en veces la mitad de su rango, para que la regla firmada le sirva.
* ``simple``: la regla a la que baja un modelo que deja de ganar, con el examen de ella.
* ``movidas``: la regla de rango más ancho, con su propio examen, para los que se mueven de ``masDe`` a ``hasta``. Por encima no hay pronóstico.
"""

from __future__ import annotations

import math
from datetime import date
from pathlib import Path
from typing import Optional

FIRMA = Path(__file__).with_name("pronostico_firma.json")
PIDE = ("modelo", "clase", "firma", "rangos", "origenes", "crisis", "finDeAnio", "ahora", "dibuja", "vence", "freno")
SIN_MEJORA = {"mejora": 0, "li95": 0, "ls95": 0}


def vale(prueba: dict, firma: dict, origen: date) -> bool:
    return firma["modelo"] == prueba["modelo"] and firma["clase"] == prueba["clase"] and origen < date.fromisoformat(firma["vence"])


def _nota(firma: dict, alimento: str) -> dict:
    """La regla simple no promete mejora: va en cero. Un modelo dice cuánto le gana a la simple en ese alimento, con su rango, aunque incluya el cero."""
    mejora = {k: firma["acierto"][alimento][k] for k in SIN_MEJORA} if firma["clase"] == "modelo" else SIN_MEJORA
    return {"origenes": firma["origenes"], **mejora, "cobertura80": firma["rangos"]["cada"][alimento],
            "crisis": firma["crisis"], "finDeAnio": firma["finDeAnio"], "ahora": firma["ahora"][alimento]}


def _como_quedo(firma: dict) -> str:
    """``firmada``, ``bajada`` o ``retirada``: lo dice la que se renueva sola (``firma_viva.py``). La primera, que viene con el código, no trae nada de esto."""
    return firma.get("viva", {}).get("es", "")


def _sin_firma(prueba: dict, firma: dict) -> dict:
    """Lo elegido, con el motivo si esa misma regla fue rechazada o si se retiró la firma de esa pregunta."""
    motivos = [r["motivo"] for r in firma.get("rechazados", []) if r["modelo"] == prueba["modelo"] or _como_quedo(firma) == "retirada"]
    return {**prueba, **({"rechazo": motivos[-1]} if motivos else {})}


def _la_que_va(prueba: dict, firma: dict) -> dict:
    """La elegida o, si la validación bajó ese modelo, la regla simple que dejó en su lugar."""
    return {**prueba, "modelo": firma["modelo"], "clase": "simple"} if _como_quedo(firma) == "bajada" else prueba


def con_firma(prueba: dict, firma: Optional[dict], origen: date) -> dict:
    """``prueba``: lo que eligió ``pronostico_prueba.py``. Una firma a la que le falta algo es un error, no una firma."""
    if not firma or not firma.get("firma"):
        return _sin_firma(prueba, firma or {})
    if faltan := [k for k in (*PIDE, *(("acierto",) if firma.get("clase") == "modelo" else ())) if k not in firma]:
        raise ValueError(f"la firma de {firma.get('modelo')} no trae {', '.join(faltan)}")
    va = _la_que_va(prueba, firma)
    if not vale(va, firma, origen):
        return prueba
    return {**va, "firma": firma["firma"], "rangos": firma["rangos"], "dibuja": firma["dibuja"], "sinFirma": firma.get("sinFirma", {}), "freno": firma["freno"],
            "ancha": firma.get("movidas"), "acierto": {a: _nota(firma, a) for a in prueba["acierto"]}}


def es_ancha(prueba: dict, veces: float) -> bool:
    """Si a un alimento que se mueve así le toca la regla de rango más ancho."""
    ancha = prueba.get("ancha")
    return bool(ancha) and max(prueba["freno"], ancha["masDe"]) < veces <= ancha["hasta"]


def movido(prueba: dict, veces: float) -> float:
    """Cuánto se mueve, con dos decimales y sin que el redondeo lo pase al otro lado de un límite: 1,604 no es 1,6."""
    ancha, corto = prueba.get("ancha") or {}, round(float(veces), 2)
    limites = [x for x in (prueba.get("freno"), ancha.get("masDe"), ancha.get("hasta")) if x is not None]
    return math.ceil(100 * veces) / 100 if any(corto <= x < veces for x in limites) else corto


def nota_ancha(prueba: dict) -> dict:
    """Su acierto es el de su propio examen: los casos movidos de otros alimentos. No se midieron sus crisis, su fin de año ni sus últimas semanas, y no se dicen."""
    a = prueba["ancha"]
    return {"origenes": a["casos"], **SIN_MEJORA, "cobertura80": a["rangos"]["en80"], "alimentos": a["alimentos"]}
