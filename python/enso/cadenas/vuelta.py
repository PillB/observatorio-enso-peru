"""Cuánto tardó en volver cada cosa en otros El Niño (``vuelta``). La parte firmada es ``partes/vuelta.json``; qué puede decir lo decide ``reglas-vuelta.js`` (K28).

Lo que pasó no caduca, pero quien lo lee hoy lo compara con este El Niño: la parte entera se calla el día que vence, y una persona la vuelve a leer.
"""

from __future__ import annotations


def al_dia(doc: dict, hoy: str) -> dict:
    """El documento con lo que vale hoy: sin firma, o vencida, la parte no sale."""
    if "vuelta" not in doc:
        return doc
    return {**doc, "vuelta": [x for x in doc["vuelta"] if x.get("firma") and hoy <= x["vence"]["fecha"]]}
