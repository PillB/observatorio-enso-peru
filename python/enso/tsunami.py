"""Qué dice de un tsunami un boletín de la DHN o un mensaje del PTWC: con formas conocidas enteras, no con palabras sueltas.

Hasta el 28-12-2026 cualquier mención de una cancelación terminaba la alerta, menos una lista de excepciones, y nueve revisiones
hallaron cada una otra frase que la apagaba («hasta que se emita la cancelación de la alerta de tsunami») o que la inventaba («el
PTWC emitió alerta de tsunami para Rusia y Japón»). La regla no tiene excepciones. Hay tres respuestas:

- **Termina una alerta, o dice que no la hay,** solo un boletín que es, entero, el formulario de la DHN con uno de esos estados.
  212 de los 213 boletines de la copia de su página (sin los simulacros) son ese formulario, palabra por palabra: cambian el lugar,
  las cifras, quién dio la información y el estado. Una frase de más, donde sea, y ya no lo es. Del PTWC, solo si el mensaje llegó
  entero y se conoce cada oración de su evaluación y de su pronóstico.
- **Da una alerta** un formulario con ese estado, o una oración entera de la forma «se continúa en ALERTA DE TSUNAMI», con su verbo,
  dicha por la DHN y para la costa del Perú, si se conoce también toda otra oración que hable de una alerta o de que algo terminó
  (el 31-2025-5 es el único boletín escrito fuera del formulario). Inventar una alerta es tan grave como apagarla.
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
    rf"caracteristicas de evento sismico (?P<donde>{_LUGAR}) la direccion de hidrografia y navegacion de la marina de guerra del peru, organismo "
    r"responsable del sistema nacional de alerta de tsunamis, informa a la poblacion lo siguiente: el dia \d{1,2} \w+ \d{4}, a [\d:]+ hora "
    rf"local \([\d:]+ utc\), se ha registrado un evento sismico localizado (?P<lugar>{_LUGAR}), con una magnitud de [\d.,]+ ?\w*, a una profundidad de "
    r"[\d.,]+ km\. (?:esta informacion fue recibida (?:por|del|de)(?: el| la)? (?:\w+|pacific tsunami warning center \(ptwc\))\.? )?"
    r"luego de un analisis y evaluacion a traves del centro nacional de alerta de tsunamis de esta direccion, "
    r"(?:se comunica que(?: este evento)?|se emite(?: el)?) (?P<estado>[^.]+)\."
    r"(?: se mantendra en constante vigilancia dicho evento\.| se continuara informando\.)?(?: pdf(?: <\w+)?)?", re.S)

#: Quién habla en una oración escrita fuera del formulario: la DHN, o nadie («Se continúa en ALERTA DE TSUNAMI»).
_QUIEN = (r"(?:(?:finalizada la evaluacion|por lo tanto|en consecuencia),? )?(?:esta direccion(?: tecnica)?,? |la (?:dhn|direccion de hidrografia y navegacion),? )?"
          r"(?:luego del? (?:un )?analisis y evaluacion(?: correspondiente)?,? )?(?:(?:se )?(?:comunica|informa|concluye)(?: a la poblacion)?,? que )?")
#: En presente: «se emitió» y «generó» cuentan lo que pasó, no lo que rige.
_DA = (r"(?:(?:este (?:evento|sismo)|se) )*(?:ha (?:emitido|declarado|activado)|genera|emite|declara|activa|mantiene|reitera|confirma|continua|sigue)(?: en)? ")
#: Para dónde, con palabras de la costa del Perú y ninguna otra: «en el litoral de Chile» no es de aquí.
_PARA = (r"(?:,? (?:en|para|de|del|el|la|los|las|todo|toda|y|litori?al|costa|region|regiones|departamento|departamentos|peru|peruan[oa]|nacional|pais|norte|centro|sur"
         r"|tumbes|piura|lambayeque|libertad|ancash|lima|callao|ica|arequipa|moquegua|tacna))*")
#: Lo que puede seguir. No «por», «debido a» ni «ante»: traen al que la da y para quién («por el PTWC para Rusia y Japón»).
_Y_SIGUE = r"(?:[,;]? (?P<sigue>(?:hasta|a fin de|por lo que|se recomienda|se dispone|principalmente|especialmente) .*))?"
_DA_ALERTA_RE = re.compile(rf"{_QUIEN}(?:(?P<verbo>{_DA})(?:la |una )?|en )?{_CUAL}(?P<para>{_PARA}){_Y_SIGUE}")
_SIGUE_ALERTA_RE = re.compile(rf"{_QUIEN}la {_CUAL}(?P<para>{_PARA} (?P<verbo>se mantiene|continua|sigue)(?: vigente| activa)?{_PARA}){_Y_SIGUE}")
#: Las que cambian lo que se cree de una alerta, si no se entienden: la nombran, o dicen que algo no hay o terminó.
_TOCA_RE = re.compile(r"\b(?:alertas?|alarmas?|sin efecto|ya no|no (?:se )?(?:gener|exist|hay|represent)\w*"
                      r"|(?:cancel|levant|descart|desactiv|termin|finaliz|culmin|conclu)\w*)\b")
#: Del 31-2025-5: qué hacer, no si la hay.
_HASTA_SU_FIN = r"\bhasta la cancelacion de (?:la )?alertas? de tsunamis?"
_CONSEJO_RE = re.compile(rf"(?:la )?poblacion costera debera evacuar\b.*{_HASTA_SU_FIN}")
#: Solo unos tramos del litoral, y nada más. «Costa peruana», «litoral nacional», los tres tramos o un departamento de más: es toda la costa.
_TRAMOS_RE = re.compile(r"(?: (?:se mantiene|continua|sigue)(?: vigente| activa)?)?(?: (?:en|para))? el litoral "
                        r"(?P<tramos>(?:norte|centro|sur)(?: y (?:norte|centro|sur))*)(?: del (?:pais|peru)| peruano)?"
                        r"(?: (?:se mantiene|continua|sigue)(?: vigente| activa)?)?")

#: El estado del formulario, en orden. La alerta al final: «no genera alerta de tsunami» no es una.
_ESTADOS = (("cancelacion", _FIN_RE), ("info", _NO_HAY_RE), ("evalua", _EVALUA_RE), ("alerta", _DA_ALERTA_RE))
_NOMBRA_RE = re.compile(r"\b(?:alerta|alarma)s?\b")
_VIGILA_RE = re.compile(r"\bintensific\w* (?:la )?vigilancia\b")
#: «:» y «;» no empiezan otra oración, salvo que siga la DHN o termine su encabezado: en «el PTWC informa: se mantiene la alerta» no habla la DHN.
_ORACION_RE = re.compile(r"\.|(?<=informa a la poblacion lo siguiente):|[;:](?= ?(?:(?:finalizada la evaluacion|por lo tanto|en consecuencia),? )?"
                         r"(?:esta direccion|la (?:dhn|direccion de hidrografia y navegacion))\b)")

#: Lo que el titular dice cuando el boletín no es el formulario.
DHN_LIBRE = {"alerta": "Alerta de tsunami en el litoral", "alarma": "Alarma de tsunami en el litoral", "evalua": "Se intensifica vigilancia",
             "no-leido": "Estado sin leer, vea el boletín"}


def _sigue_clara(alerta: re.Match) -> bool:
    """Si lo que sigue a una alerta no la toca: «hasta las 18:00, hora en que quedó cancelada» la termina en la misma oración."""
    return not _TOCA_RE.search(re.sub(_HASTA_SU_FIN, "", alerta["sigue"] or ""))


def _estado(frase: str) -> Optional[str]:
    """El estado que es, entera, una frase; ``None`` si no se conoce."""
    codigo, m = next(((c, m) for c, forma in _ESTADOS if (m := forma.fullmatch(frase))), (None, None))
    if codigo != "alerta":
        return codigo
    return m["cual"] if _sigue_clara(m) else None


def _partes(texto: str) -> list[str]:
    return [o.strip() for o in _ORACION_RE.split(" ".join(_DHN_NAMES_RE.sub(" ", texto).split()))]


def _dadas(oraciones: list[str]) -> list[re.Match]:
    """Las oraciones que dan una alerta, con su verbo: «Alerta de tsunami» sola puede ser un rótulo."""
    return [m for o in oraciones for m in [_DA_ALERTA_RE.fullmatch(o) or _SIGUE_ALERTA_RE.fullmatch(o)] if m and m["verbo"] and _sigue_clara(m)]


def _formulario(texto: str) -> Optional[re.Match]:
    """El boletín, si es entero el formulario y en sus lugares no hay nada que hable de una alerta."""
    m = _DHN_FORMA_RE.fullmatch(texto)
    return None if m is None or _TOCA_RE.search(f"{m['donde']} {m['lugar']}") else m


def dhn_tramos(texto: str) -> set[str]:
    """Los tramos del litoral (``norte``, ``centro``, ``sur``) para los que un boletín plegado da la alerta. Vacío: toda la costa,
    porque alguna de sus alertas no nombra solo tramos. «Principalmente el litoral sur» no la acorta, ni otra oración."""
    forma = _formulario(texto)
    del_formulario = forma and _DA_ALERTA_RE.fullmatch(forma["estado"])
    dadas = [del_formulario] if del_formulario else _dadas(_partes(texto))
    tramos = [_TRAMOS_RE.fullmatch(m["para"]) for m in dadas]
    return {t for m in tramos for t in re.findall(r"norte|centro|sur", m["tramos"])} if all(tramos) else set()


def _sin_entender(oraciones: list[str]) -> bool:
    """Si alguna toca lo que se cree de una alerta y no se sabe qué dice: ni la da, ni es el consejo de evacuar."""
    return any(_TOCA_RE.search(o) and not _dadas([o]) and not _CONSEJO_RE.fullmatch(o) for o in oraciones)


def _libre(texto: str) -> str:
    """Un boletín fuera del formulario puede dar una alerta; nunca terminarla."""
    oraciones = _partes(texto)
    dadas = {m["cual"] for m in _dadas(oraciones)}
    if _sin_entender(oraciones):
        return "no-leido"
    if dadas:
        return max(dadas, key=("alerta", "alarma").index)
    return "evalua" if _VIGILA_RE.search(texto) else "no-leido"


def dhn_boletin(texto: str) -> str:
    """Lo que dice un boletín completo, plegado: ``alarma``, ``alerta``, ``cancelacion``, ``info`` (no genera tsunami), ``evalua``
    o ``no-leido``."""
    forma = _formulario(texto)
    return forma and _estado(forma["estado"]) or _libre(texto)


def dhn_titular(dice: str, frase: str) -> str:
    """El estado con que termina el titular de un boletín: la frase de la DHN, si es la que lo decide, o lo que se leyó en él."""
    return frase if _estado(fold(frase)) == dice else DHN_LIBRE.get(dice, DHN_LIBRE["no-leido"])


def dhn_estado(title: str, summary: str) -> str:
    """Lo mismo que ``dhn_boletin``, de uno guardado: su titular termina en su estado. Si no trae uno (los guardados antes del
    28-12-2026), con lo que haya en el resumen, que nunca termina una alerta."""
    frase = fold(title).rpartition(": ")[2].strip(" .")
    return "no-leido" if frase == fold(DHN_LIBRE["no-leido"]) else _estado(frase) or _libre(fold(f"{title}. {summary}"))


def otra_cancelacion(titular: str, anteriores: list[str]) -> bool:
    """Si un boletín cancela la «alarma» y lo que su sismo tenía dado era una «alerta»: no se sabe si la alerta también terminó. Al
    revés sí: la alarma es más que la alerta. ``anteriores``: los titulares de los de antes, del más nuevo al más viejo."""
    frase = fold(titular).rpartition(": ")[2].strip(" .")
    firme = next((e for t in anteriores if (e := dhn_estado(t, "")) not in ("no-leido", "evalua")), "")
    return firme == "alerta" and _estado(frase) == "cancelacion" and "alerta" not in frase


def nombra_una_alerta(texto: str) -> bool:
    return bool(_NOMBRA_RE.search(_DHN_NAMES_RE.sub(" ", fold(texto))))


#: Las frases de los 356 mensajes reales para el Pacífico del 1-1-2016 al 28-12-2026 (archivo de la Universidad Estatal de Iowa).
_PTWC_DE = r"(?: FROM THIS (?:EARTHQUAKE|ERUPTION|VOLCANIC EXPLOSION))"
_PTWC_COSTAS = (_PTWC_DE + r"?(?: (?:FOR|TO) (?:ALL (?:AREAS|COASTS|COUNTRIES)|(?:COASTS|AREAS) COVERED (?:BY|UNDER) THIS (?:MESSAGE|BULLETIN)"
                r"|(?:THE )?(?:COASTS? OF )?PERU))?")
_PTWC_ANTES = r"(?:BASED ON ALL (?:AVAILABLE DATA|DATA AVAILABLE TO THIS CENTER) ?\.\.\. ?)?"
#: Un lugar o una lista de costas: nada que hable de olas, de una amenaza o de una excepción.
_PTWC_LUGARES = r"(?:(?!\b(?:TSUNAMIS?|WAVES?|SURGES?|THREATS?|HAZARD\w*|WARNING|EXCEPT|BUT|HOWEVER|METERS)\b)[A-Z0-9 .,'()-])+"
#: El mensaje final del PTWC se titula «PTWC FINAL TSUNAMI THREAT MESSAGE» y dice «THERE IS NO LONGER A TSUNAMI THREAT»:
#: hasta el 25-12-2026 se leía como una amenaza nueva, en rojo. El de Kamchatka (31-7-2025) dice «HAS NOW LARGELY PASSED».
_PTWC_FRASES = {
    "mostly": re.compile(_PTWC_ANTES + r"THE TSUNAMI THREAT" + _PTWC_DE + r"? HAS (?:NOW )?(?:LARGELY|MOSTLY) PASSED" + _PTWC_COSTAS
                         + r"|ANY REMAINING THREAT SHOULD BE EVALUATED BY LOCAL AUTHORITIES IN IMPACTED AREAS"),
    "over": re.compile(_PTWC_ANTES + r"(?:THERE IS NO LONGER A TSUNAMI THREAT|THE TSUNAMI THREAT" + _PTWC_DE + r"? HAS (?:NOW )?PASSED)" + _PTWC_COSTAS
                       + r"|HAZARDOUS TSUNAMI WAVES" + _PTWC_DE + r"? ARE NO LONGER (?:EXPECTED|POSSIBLE|FORECAST)"),
    "none": re.compile(_PTWC_ANTES + r"(?:THERE IS )?NO TSUNAMI THREAT" + _PTWC_COSTAS
                       + r"|HAZARDOUS TSUNAMI WAVES" + _PTWC_DE + r"? ARE NOT (?:EXPECTED|POSSIBLE|FORECAST)"),
    #: El sismo, una magnitud corregida y lo que se midió: no dicen si sigue.
    "medido": re.compile(r"(?:HAZARDOUS )?TSUNAMI WAVES" + _PTWC_DE + r"? (?:WERE|HAVE BEEN) OBSERVED"
                         r"|TSUNAMI AMPLITUDES ARE BELOW HAZARDOUS LEVELS IN MOST LOCATIONS"
                         r"|THE TSUNAMI HAS TRAVELED ACROSS THE ENTIRE PACIFIC BASIN"
                         r"|NO TSUNAMI(?:S| WAVES)? (?:(?:WAS|WERE) )?OBSERVED (?:ON|AT) (?:THE )?(?:NEAREST|CLOSEST|NEARBY) (?:SEA[- ]LEVEL|TIDE|DEEP OCEAN) (?:GAUGES?|STATIONS)"
                         r"(?: AVAILABLE TO THIS CENTER)?"
                         r"|NOTE (?:THAT )?(?:THE )?(?:REVISED )?(?:EARTHQUAKE )?MAGNITUDE(?: HAS BEEN UPDATED| HAS DECREASED)?(?: FROM [\d.]+)?(?: TO [\d.]+)?"
                         r"|AN EARTHQUAKE WITH A PRELIMINARY MAGNITUDE OF [\d.]+ OCCURRED " + _PTWC_LUGARES + r" AT \d{4} UTC ON \w+ \w+ \d{1,2} \d{4}"),
}
_PTWC_FIN = ("mostly", "over", "none")
#: Olas por llegar. «ARE FORECAST TO BE LESS THAN 0.3 METERS» no es una amenaza.
_PTWC_AMENAZA_RE = re.compile(r"TSUNAMI WAVES\b.*\bARE (?:STILL )?(?:POSSIBLE|EXPECTED|FORECAST(?! TO BE LESS))\b|\bA (?:NEW )?TSUNAMI THREAT (?:STILL )?(?:EXISTS|CONTINUES|REMAINS)\b", re.S)
#: Lo que dice un mensaje que sí da una amenaza, para saber si es para el Perú: da olas por costas, y las de menos de 0,3 m no son
#: una amenaza («- NO TSUNAMI THREAT -», 8-9-2017; IOC Technical Series 105, guía del PTWC, marzo de 2013, páginas 11 y 13).
_PTWC_PARTES = {
    "olas": re.compile(r"(?:TSUNAMI WAVES REACHING (?:MORE THAN )?[\d.]+(?: TO [\d.]+)? METERS ABOVE THE TIDE LEVEL ARE POSSIBLE (?:ALONG|FOR)"
                       r"|HAZARDOUS TSUNAMI WAVES" + _PTWC_DE + r" ARE POSSIBLE(?: WITHIN (?:\d+ KM OF THE EPICENTER|THE NEXT THREE HOURS))? ALONG)"
                       r" (?:SOME |THE )?COASTS? OF (?P<costas>" + _PTWC_LUGARES + ")"),
    "leves": re.compile(r"TSUNAMI WAVES ARE FORECAST TO BE LESS THAN 0\.3 METERS ABOVE THE TIDE LEVEL(?: - NO TSUNAMI THREAT -)? FOR THE COASTS? OF (?P<costas>"
                        + _PTWC_LUGARES + ")"),
    "nota": re.compile(r"FOR OTHER AREAS COVERED BY THIS PRODUCT A FORECAST HAS NOT YET BEEN COMPUTED|THE FORECAST WILL BE EXPANDED (?:IF|AS) NECESSARY IN SUBSEQUENT PRODUCTS"
                       r"|ACTUAL AMPLITUDES AT THE COAST MAY VARY FROM FORECAST AMPLITUDES DUE TO UNCERTAINTIES IN THE FORECAST AND LOCAL FEATURES"
                       r"|IN PARTICULAR MAXIMUM TSUNAMI AMPLITUDES ON ATOLLS(?: AND AT LOCATIONS WITH FRINGING OR BARRIER REEFS)? WILL LIKELY BE MUCH SMALLER THAN THE FORECAST INDICATES"
                       r"|" + _PTWC_ANTES + "HAZARDOUS TSUNAMI WAVES ARE FORECAST FOR SOME COASTS|" + _PTWC_FRASES["medido"].pattern),
}
#: «...» es una coma en estos mensajes, y «0.3 METERS» no termina una oración.
_PTWC_ORACION_RE = re.compile(r"(?<!\.)\.(?![.\d])|\*")
#: Lo que el resumen dice en español de lo que se leyó en el mensaje completo.
PTWC_DICE = {"over": "Dice que ya no hay amenaza de tsunami.", "mostly": "Dice que la amenaza de tsunami pasó en su mayor parte.",
             "none": "Dice que no hay amenaza de tsunami.", "threat": "Dice que hay amenaza de tsunami.",
             "low": "Para el Perú pronostica olas de menos de 0,3 metros.",
             None: "Este sitio no pudo leer si hay amenaza de tsunami: vea el mensaje."}
#: Lo que se agrega al resumen de un mensaje sin su línea final («$$»).
PTWC_CORTADO = "El mensaje llegó cortado."


def _oraciones_ptwc(texto: str) -> list[str]:
    return [o for o in (" ".join(o.split()) for o in _PTWC_ORACION_RE.split(texto.upper())) if o]


def _frases_ptwc(oraciones: list[str]) -> set[Optional[str]]:
    """Qué dice cada oración; ``None`` por cada una que no se conoce."""
    return {next((clave for clave, frase in _PTWC_FRASES.items() if frase.fullmatch(o)), None) for o in oraciones}


def _amenaza_o_leve(oraciones: list[str]) -> str:
    """De un mensaje que da una amenaza: ``low`` si se conoce cada oración y el Perú está solo entre las costas con olas de menos de
    0,3 m; si no, ``threat``. De los 80 mensajes reales con el Perú en su pronóstico, 32 lo traen solo ahí, y el sitio ponía 31 en
    rojo. Que no lo nombre no dice nada: el mismo mensaje avisa que para las demás costas aún no calculó."""
    partes = [next(((c, m) for c, forma in _PTWC_PARTES.items() if (m := forma.fullmatch(o))), (None, None)) for o in oraciones]
    con_peru = {c for c, m in partes if c in ("olas", "leves") and re.search(r"\bPERU\b", m["costas"])}
    return "low" if con_peru == {"leves"} and all(c for c, _ in partes) else "threat"


def ptwc_mensaje(titular: str, evaluacion: str, pronostico: str, lo_demas: str = "") -> Optional[str]:
    """Lo que dice un mensaje del PTWC: ``over`` o ``mostly`` (la amenaza pasó, o casi), ``none`` (no la hay), ``threat``, ``low``
    (para el Perú, solo olas leves), o ``None`` si no se sabe. ``titular`` es el suyo («PTWC FINAL TSUNAMI THREAT MESSAGE»).
    ``lo_demas``: las otras secciones, donde una amenaza también cuenta."""
    dice, evalua = _oraciones_ptwc(pronostico), _oraciones_ptwc(evaluacion)
    if any(map(_PTWC_AMENAZA_RE.search, _oraciones_ptwc(lo_demas))):
        return "threat"
    if titular.upper().strip(" .") == "PTWC TSUNAMI THREAT MESSAGE" or any(map(_PTWC_AMENAZA_RE.search, dice + evalua)):
        return _amenaza_o_leve(dice + evalua)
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
