"""Cómo se adaptan los agricultores y las empresas (``adaptacion``), al día: cada hecho se va solo cuando vence.

La parte firmada (``partes/adaptacion.json``) trae hechos que otros publicaron: lo que ya hacen, lo que cuesta cambiar y lo que pasó otras veces. Qué puede decir lo decide
``reglas-adaptacion.js`` (K27).

* **Sin algo de ahora no sale.** Lo que cuesta cambiar y lo que pasó en 1998, solos, se leerían como lo que se está haciendo.
* **La caja de la cadena es un lugar, no una prueba.** Si la cadena no sale, o su caja ya no está, el hecho queda sin lugar y sigue valiendo.
"""

from __future__ import annotations

from typing import Optional

#: El grupo que tiene que estar para que los otros dos se entiendan.
AHORA = "haciendo"


def _vale(hecho: dict, hoy: str) -> bool:
    return "vence" not in hecho or hoy <= hecho["vence"]["fecha"]


def _en_su_lugar(hecho: dict, cajas: set[str]) -> dict:
    return {k: v for k, v in hecho.items() if k != "caja" or v in cajas}


def _parte(x: dict, cajas: set[str], hoy: str) -> Optional[dict]:
    if not x.get("firma"):
        return None
    hechos = [_en_su_lugar(h, cajas) for h in x["hechos"] if _vale(h, hoy)]
    return {**x, "hechos": hechos} if any(h["grupo"] == AHORA for h in hechos) else None


def al_dia(doc: dict, hoy: str) -> dict:
    """El documento con lo que vale hoy. Va después de la cadena, que es la que dice qué cajas quedan."""
    if "adaptacion" not in doc:
        return doc
    cajas = {c["id"] for x in doc.get("arrastre", []) for c in x["cajas"]}
    return {**doc, "adaptacion": [p for x in doc["adaptacion"] if (p := _parte(x, cajas, hoy))]}
