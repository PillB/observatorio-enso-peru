"""Qué dice de un tsunami un boletín de la DHN o un mensaje del PTWC: con formas conocidas enteras, no con palabras sueltas.

Hasta el 28-12-2026 cualquier mención de una cancelación terminaba la alerta, menos una lista de excepciones, y nueve revisiones
hallaron cada una otra frase que la apagaba («hasta que se emita la cancelación de la alerta de tsunami») o que la inventaba («el
PTWC emitió alerta de tsunami para Rusia y Japón»). La regla no tiene excepciones. Hay tres respuestas:

- **Termina una alerta, o dice que no la hay,** solo un boletín que es, entero, el formulario de la DHN con uno de esos estados.
  212 de los 213 boletines de la copia de su página (sin los simulacros) son ese formulario, palabra por palabra: cambian el lugar,
  las cifras, quién dio la información y el estado. Una frase de más, donde sea, y ya no lo es. Del PTWC, solo si se conoce cada
  oración de su pronóstico y cada una de su evaluación que hable de olas o de una amenaza.
- **Da una alerta** un formulario con ese estado, o una oración entera de la forma «se continúa en ALERTA DE TSUNAMI», dicha por la
  DHN y para la costa del Perú (el 31-2025-5 es el único boletín escrito fuera del formulario).
- **Lo demás no se leyó.** El sitio lo dice, manda al boletín, y la alerta anterior sigue hasta otro boletín o hasta que vence su plazo.

``hazardparse`` lo decide con el texto completo y lo deja escrito en el titular (la DHN) o en el resumen (el PTWC), que es lo que se
guarda: el resumen se corta a los 600 caracteres, y en 239 de 243 boletines el estado empieza después.
"""

from __future__ import annotations

import re
from typing import Optional

from .textnorm import fold

#: Nombres de instituciones que contienen «alerta de tsunamis»: el boletín los cita en cada número. Un resumen cortado puede
#: terminar en medio del nombre («…Centro Nacional de Alerta de Tsu»): basta con el comienzo.
_DHN_NAMES_RE = re.compile(r"\b(?:sistema|centro) nacional de alerta(?: de tsu\w*)?|\bsnat\b|\bcnat\b")
_CUAL = r"(?P<cual>alerta|alarma)s? de tsunamis?"
_ALERTA = r"(?:alerta|alarma)s? de tsunamis?"
#: «Litorial» lo escribió la DHN en cinco boletines.
_COSTA = r"(?: (?:en|para) (?:(?:todo|toda|el|la) )*(?:litori?al|costa)(?: peruan[oa]| nacional| del peru)?)?"
_FIN_RE = re.compile(
    rf"(?:la )?(?:cancelacion de (?:la )?{_ALERTA}|(?:se (?:cancela|cancelo|levanta|levanto|deja sin efecto)|queda (?:cancelada|levantada|sin efecto)) la {_ALERTA}"
    rf"|{_ALERTA} (?:(?:ha sido|fue|queda) )?(?:cancelada|levantada|sin efecto))" + _COSTA)
_NO_HAY_RE = re.compile(
    r"(?:(?:boletin de )?informacion - |(?:se (?:comunica|informa) que )?(?:este (?:evento|sismo) )?)"
    rf"(?:no (?:se )?(?:genera|genero|generara|generaria) (?:tsunamis?|(?:una |la )?{_ALERTA})|no (?:existe|hay) (?:una |ninguna )?{_ALERTA}"
    rf"|se descarta (?:una |la )?{_ALERTA}|sin {_ALERTA})" + _COSTA)
_EVALUA_RE = re.compile(r"(?:(?:boletin de )?informacion - |se ha emitido el boletin de informacion y )?"
                        r"se (?:intensifica(?:ra)?|mantendra en constante) (?:la )?vigilancia(?: del evento)?")

#: Un tramo de texto donde la DHN escribe un lugar: sin un punto seguido, que empezaría otra oración.
_LUGAR = r"(?:(?!\. ).){1,200}?"
#: El boletín entero, ya plegado (``textnorm.fold``).
_DHN_FORMA_RE = re.compile(
    rf"caracteristicas de evento sismico {_LUGAR} la direccion de hidrografia y navegacion de la marina de guerra del peru, organismo "
    r"responsable del sistema nacional de alerta de tsunamis, informa a la poblacion lo siguiente: el dia \d{1,2} \w+ \d{4}, a [\d:]+ hora "
    rf"local \([\d:]+ utc\), se ha registrado un evento sismico localizado {_LUGAR}, con una magnitud de [\d.,]+ ?\w*, a una profundidad de "
    r"[\d.,]+ km\. (?:esta informacion fue recibida (?:por|del|de)(?: el| la)? (?:\w+|pacific tsunami warning center \(ptwc\))\.? )?"
    r"luego de un analisis y evaluacion a traves del centro nacional de alerta de tsunamis de esta direccion, "
    r"(?:se comunica que(?: este evento)?|se emite(?: el)?) (?P<estado>[^.]+)\."
    r"(?: se mantendra en constante vigilancia dicho evento\.| se continuara informando\.)?(?: pdf\b.*)?", re.S)

#: Quién habla en una oración escrita fuera del formulario: la DHN, o nadie («Se continúa en ALERTA DE TSUNAMI»).
_QUIEN = (r"(?:(?:finalizada la evaluacion|por lo tanto|en consecuencia),? )?(?:esta direccion(?: tecnica)?,? |la (?:dhn|direccion de hidrografia y navegacion),? )?"
          r"(?:luego del? (?:un )?analisis y evaluacion(?: correspondiente)?,? )?(?:(?:se )?(?:comunica|informa|concluye)(?: a la poblacion)?,? que )?")
_DA = r"(?:(?:este (?:evento|sismo)|se|ha) )*(?:genera|genero|emite|emitio|emitido|declara|declaro|declarado|activa|activo|activado|mantiene|reitera|confirma|continua|sigue)(?: en)? "
#: Para dónde, con palabras de la costa del Perú y ninguna otra: «en el litoral de Chile» no es de aquí.
_PARA = (r"(?: (?:en|para|de|del|el|la|los|las|todo|toda|y|litori?al|costa|region|regiones|departamento|departamentos|peru|peruan[oa]|nacional|pais|norte|centro|sur"
         r"|tumbes|piura|lambayeque|libertad|ancash|lima|callao|ica|arequipa|moquegua|tacna))*")
_Y_SIGUE = r"(?:,? (?:hasta|a fin de|por|debido|ante|se recomienda|se dispone|principalmente|especialmente) .*)?"
_DA_ALERTA_RE = re.compile(rf"{_QUIEN}(?:{_DA}(?:la |una )?|en )?{_CUAL}{_PARA}{_Y_SIGUE}")
_SIGUE_ALERTA_RE = re.compile(rf"{_QUIEN}la {_CUAL}{_PARA} (?:se mantiene|continua|sigue)(?: vigente| activa)?{_PARA}{_Y_SIGUE}")

#: El estado del formulario, en orden. La alerta al final: «no genera alerta de tsunami» no es una.
_ESTADOS = (("cancelacion", _FIN_RE), ("info", _NO_HAY_RE), ("evalua", _EVALUA_RE), ("alerta", _DA_ALERTA_RE))
_NOMBRA_RE = re.compile(r"\b(?:alerta|alarma)s?\b")
_VIGILA_RE = re.compile(r"\bintensific\w* (?:la )?vigilancia\b")
_ORACION_RE = re.compile(r"[.;:]")

#: Lo que el titular dice cuando el boletín no es el formulario.
DHN_LIBRE = {"alerta": "Alerta de tsunami", "alarma": "Alarma de tsunami", "evalua": "Se intensifica vigilancia",
             "no-leido": "Estado sin leer, vea el boletín"}


def _estado(frase: str) -> Optional[str]:
    """El estado que es, entera, una frase; ``None`` si no se conoce."""
    codigo, m = next(((c, m) for c, forma in _ESTADOS if (m := forma.fullmatch(frase))), (None, None))
    return m["cual"] if codigo == "alerta" else codigo


def _libre(texto: str) -> str:
    """Un boletín fuera del formulario puede dar una alerta; nunca terminarla."""
    oraciones = [o.strip() for o in _ORACION_RE.split(" ".join(_DHN_NAMES_RE.sub(" ", texto).split()))]
    dadas = {m["cual"] for o in oraciones for m in [_DA_ALERTA_RE.fullmatch(o) or _SIGUE_ALERTA_RE.fullmatch(o)] if m}
    if dadas:
        # Dice también que se canceló, o que no la hay: no se sabe cuál de las dos vale.
        return "no-leido" if {"cancelacion", "info"} & set(map(_estado, oraciones)) else max(dadas, key=("alerta", "alarma").index)
    return "evalua" if _VIGILA_RE.search(texto) and not any(map(_NOMBRA_RE.search, oraciones)) else "no-leido"


def dhn_boletin(texto: str) -> str:
    """Lo que dice un boletín completo, plegado: ``alarma``, ``alerta``, ``cancelacion``, ``info`` (no genera tsunami), ``evalua``
    o ``no-leido``."""
    forma = _DHN_FORMA_RE.fullmatch(texto)
    return forma and _estado(forma["estado"]) or _libre(texto)


def dhn_titular(dice: str, frase: str) -> str:
    """El estado con que termina el titular de un boletín: la frase de la DHN, si es la que lo decide, o lo que se leyó en él."""
    return frase if _estado(fold(frase)) == dice else DHN_LIBRE.get(dice, DHN_LIBRE["no-leido"])


def dhn_estado(title: str, summary: str) -> str:
    """Lo mismo que ``dhn_boletin``, de uno guardado: su titular termina en su estado. Si no trae uno (los guardados antes del
    28-12-2026), con lo que haya en el resumen, que nunca termina una alerta."""
    frase = fold(title).rpartition(": ")[2].strip(" .")
    return "no-leido" if frase == fold(DHN_LIBRE["no-leido"]) else _estado(frase) or _libre(fold(f"{title}. {summary}"))


def nombra_una_alerta(texto: str) -> bool:
    return bool(_NOMBRA_RE.search(_DHN_NAMES_RE.sub(" ", fold(texto))))


_PTWC_COSTAS = r"(?: FROM THIS EARTHQUAKE)?(?: (?:FOR|TO) (?:ALL (?:AREAS|COASTS|COUNTRIES)|(?:THE )?(?:COASTS? OF )?PERU))?"
_PTWC_ANTES = r"(?:BASED ON ALL AVAILABLE DATA ?\.\.\. ?)?"
#: El mensaje final del PTWC se titula «PTWC FINAL TSUNAMI THREAT MESSAGE» y dice «THERE IS NO LONGER A TSUNAMI THREAT»:
#: hasta el 25-12-2026 se leía como una amenaza nueva, en rojo. El de Kamchatka (31-7-2025) dice «HAS NOW LARGELY PASSED».
_PTWC_FRASES = {
    "mostly": re.compile(_PTWC_ANTES + r"THE TSUNAMI THREAT(?: FROM THIS EARTHQUAKE)? HAS (?:NOW )?LARGELY PASSED" + _PTWC_COSTAS),
    "over": re.compile(_PTWC_ANTES + r"(?:THERE IS NO LONGER A TSUNAMI THREAT|THE TSUNAMI THREAT(?: FROM THIS EARTHQUAKE)? HAS (?:NOW )?PASSED)" + _PTWC_COSTAS
                       + r"|HAZARDOUS TSUNAMI WAVES(?: FROM THIS EARTHQUAKE)? ARE NO LONGER (?:EXPECTED|POSSIBLE|FORECAST)"),
    "none": re.compile(_PTWC_ANTES + r"(?:THERE IS )?NO TSUNAMI THREAT" + _PTWC_COSTAS
                       + r"|HAZARDOUS TSUNAMI WAVES(?: FROM THIS EARTHQUAKE)? ARE NOT (?:EXPECTED|POSSIBLE|FORECAST)"),
    #: Lo que se midió: no dice si sigue.
    "medido": re.compile(r"(?:HAZARDOUS )?TSUNAMI WAVES(?: FROM THIS EARTHQUAKE)? (?:WERE|HAVE BEEN) OBSERVED"
                         r"|TSUNAMI AMPLITUDES ARE BELOW HAZARDOUS LEVELS IN MOST LOCATIONS"),
}
_PTWC_FIN = ("mostly", "over", "none")
#: Olas por llegar. «ARE FORECAST TO BE LESS THAN 0.3 METERS» no es una amenaza.
_PTWC_AMENAZA_RE = re.compile(r"TSUNAMI WAVES\b.*\bARE (?:STILL )?(?:POSSIBLE|EXPECTED|FORECAST(?! TO BE LESS))\b|\bA (?:NEW )?TSUNAMI THREAT (?:STILL )?(?:EXISTS|CONTINUES|REMAINS)\b", re.S)
_PTWC_HABLA_RE = re.compile(r"THREAT|HAZARD|\bWAVES?\b|AMPLITUDE")
#: «...» es una coma en estos mensajes, y «0.3 METERS» no termina una oración.
_PTWC_ORACION_RE = re.compile(r"(?<!\.)\.(?![.\d])|\*")
#: Lo que el resumen dice en español de lo que se leyó en el mensaje completo.
PTWC_DICE = {"over": "Dice que ya no hay amenaza de tsunami.", "mostly": "Dice que la amenaza de tsunami pasó en su mayor parte.",
             "none": "Dice que no hay amenaza de tsunami.", "threat": "Dice que hay amenaza de tsunami.",
             None: "Este sitio no pudo leer si hay amenaza de tsunami: vea el mensaje."}


def _oraciones_ptwc(texto: str) -> list[str]:
    return [o for o in (" ".join(o.split()) for o in _PTWC_ORACION_RE.split(texto.upper())) if o]


def _frases_ptwc(oraciones: list[str]) -> set[Optional[str]]:
    """Qué dice cada oración; ``None`` por cada una que no se conoce."""
    return {next((clave for clave, frase in _PTWC_FRASES.items() if frase.fullmatch(o)), None) for o in oraciones}


def ptwc_mensaje(titular: str, evaluacion: str, pronostico: str) -> Optional[str]:
    """Lo que dice un mensaje del PTWC: ``over`` o ``mostly`` (la amenaza pasó, o casi), ``none`` (no la hay), ``threat``, o
    ``None`` si no se sabe. ``titular`` es el suyo («PTWC FINAL TSUNAMI THREAT MESSAGE»)."""
    dice, evalua = _oraciones_ptwc(pronostico), [o for o in _oraciones_ptwc(evaluacion) if _PTWC_HABLA_RE.search(o)]
    if titular.upper().strip(" .") == "PTWC TSUNAMI THREAT MESSAGE" or any(map(_PTWC_AMENAZA_RE.search, dice + evalua)):
        return "threat"
    leidas = _frases_ptwc(dice) | _frases_ptwc(evalua)
    if None in leidas or not _frases_ptwc(dice) & set(_PTWC_FIN):
        return None
    return min(leidas & set(_PTWC_FIN), key=_PTWC_FIN.index)


def ptwc_estado(title: str, summary: str) -> Optional[str]:
    """Lo mismo, de un mensaje guardado: lo que se leyó está en su resumen. Los de la lista Atom traen, si acaso, una nota."""
    guardado = fold(summary)
    leido = [clave for clave, frase in PTWC_DICE.items() if fold(frase) in guardado]
    if leido:
        return leido[0]
    nota = re.search(r"\bNOTE:(.*?)(?:DEFINITION:|$)", summary.upper(), re.S)
    return ptwc_mensaje("", "", nota[1] if nota else summary)
