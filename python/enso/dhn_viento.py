"""Los avisos especiales de viento de la DHN: cuánto sopla y dónde, o que no se entendió.

Hasta diciembre de 2026 el titular tomaba la primera velocidad que el lector reconociera: el 27-26 salía con 17 nudos y daba 21 en
la costa y 23 en mar abierto. Un viento de menos, o un tramo que falta, se lee como que se puede salir a pescar. Por eso la lectura
es de todo o nada, como la del oleaje: cada número tiene que ser de un viento leído o de una fecha, cada lugar, estar escrito con las
formas de ``AT_RE``, y lo demás, con las palabras de ``KNOWN``. Si algo sobra, el aviso sale para toda la costa y ``missing`` dice por
qué; la página de la DHN no se corrige, así que quien mantiene el sitio agrega aquí la palabra o la localidad nueva."""
from __future__ import annotations

import re
from typing import NamedTuple, Optional

from .textnorm import fold

#: Los departamentos de cada tramo del litoral, según las zonas que la DHN escribe en sus avisos («de Tumbes hasta Salaverry»…).
LITORAL = {"norte": ("Tumbes", "Piura", "Lambayeque", "La Libertad"),
           "centro": ("La Libertad", "Áncash", "Lima", "Callao", "Ica"),
           "sur": ("Ica", "Arequipa", "Moquegua", "Tacna")}
#: La costa de norte a sur, con las localidades y los puertos que nombra la DHN: un viento «entre Cerro Azul y Ático» también pasa
#: por Ica, que el aviso no escribe. Lima va dos veces porque el Callao queda en medio de su costa.
COSTA = (("Tumbes", ("zorritos", "puerto pizarro")), ("Piura", ("mancora", "talara", "paita", "bayovar")),
         ("Lambayeque", ("pimentel", "eten")), ("La Libertad", ("pacasmayo", "chicama", "salaverry")),
         ("Áncash", ("chimbote", "casma", "huarmey")), ("Lima", ("supe", "huacho", "chancay", "ancon")), ("Callao", ("callao",)),
         ("Lima", ("pucusana", "cerro azul")), ("Ica", ("pisco", "paracas", "san nicolas", "san juan de marcona", "marcona")),
         ("Arequipa", ("chala", "atico", "camana", "matarani", "mollendo")), ("Moquegua", ("ilo",)), ("Tacna", ("vila vila",)))
PUNTO = {name: i for i, (_, names) in enumerate(COSTA) for name in names}
TODA = tuple(dict.fromkeys(d for d, _ in COSTA))
MAR = "en mar abierto"

#: Cada viento que da un aviso: «brisa fresca a brisa fuerte (hasta 22 nudos)»; hasta 2023, «(20 a 23 nudos)».
WIND_RE = re.compile(r"\b(?P<what>(?:brisa|viento)s?(?: (?:frescas?|fuertes?|moderad[ao]s?|muy|a|brisa|viento)){1,4} "
                     r"\((?:vientos )?(?:de |hasta )?(?:\d+ a )?(?P<kt>\d+) nudos\))", re.I)
#: Dónde termina el pronóstico.
END_RE = re.compile(r"\bSe (?:recomienda|exhorta)\b|\bEsta Direcci[oó]n\b|\bCallao, ?\d{1,2} de ", re.I)
#: Lo que no puede aparecer después, sin tildes: sería otro viento, y se perdería.
TAIL_RE = re.compile(r"\b(?:brisa|viento|litoral|mar abierto|nudo|rafaga|racha)")
#: Los números que no son una velocidad, sin tildes: las fechas («jueves 19», «21 de noviembre», «del 2026») y el rótulo del aviso.
_N = r"(?:0?[1-9]|[12]\d|3[01])"
_DAY = "(?:lunes|martes|miercoles|jueves|viernes|sabado|domingo)"
_MONTH = "(?:enero|febrero|marzo|abril|mayo|junio|julio|agosto|setiembre|septiembre|octubre|noviembre|diciembre)"
DATE_RE = re.compile(rf"\b(?:{_N} al )?{_N} de {_MONTH}\b|\b{_DAY} ?{_N}\b|\bdel? 20\d\d\b|\b(?:{_DAY}|{_MONTH})\b|"
                     r"\baviso especial n(?:ro|o)?\W*\d+")
#: Lo que habla de cuánto sopla, sin tildes. Si queda algo así, o un número, fuera de los vientos leídos y de las fechas, falta leer.
LOOSE_RE = re.compile(r"\d|\b(?:brisa|viento|rafaga|racha|fluctua|nudo|fuerza|fuerte|moderad|intens|increment|aument|pico|maxim)")
#: Las demás palabras que la DHN escribe alrededor de un viento y de su lugar, sin tildes. Una que no esté puede nombrar otro lugar.
KNOWN = frozenset("""a actualmente al asimismo atardecer de del desde dia direccion duracion el en evento guerra hacia hasta horas hidrografia
    informa la las los madrugada manana marina medio mediodia mientras mismo navegacion noche opinion partir peru persiste persistira presencia
    presentara preve publica que se tarde transcurso traves ultimas y""".split())



def _any_accent(name: str) -> str:
    return re.sub("[aeiou]", lambda m: f"[{m.group()}{'áéíóú'['aeiou'.index(m.group())]}]", name)


_R = r"(?:norte|sur|este|oeste|nor[do]?este|su[dr]o?este)\b"
_AND = r"(?:, y |, | y )"
_NAME = f"(?:{'|'.join(_any_accent(n) for n in sorted(PUNTO, key=len, reverse=True))})"
_PAIR = rf"{_NAME} (?:a|y|e|hasta) {_NAME}"
PAIR_RE = re.compile(rf"({_NAME}) (?:a|y|e|hasta) ({_NAME})", re.I)
PAIRS_RE = re.compile(rf"\bentre (?:las localidades de )?{_PAIR}(?:{_AND}{_PAIR})*", re.I)
_LITORAL = rf"litoral (?:norte|centro|sur)(?:{_AND}(?:norte|centro|sur))*"
_PLACE = rf"(?:en (?:todo )?el {_LITORAL}|en todo el litoral|a lo largo del {_LITORAL}|{PAIRS_RE.pattern}|{MAR})\b"
#: Lo que el aviso escribe entre un viento y el que sigue: la dirección, el lugar y el resto, donde solo pueden quedar ``KNOWN`` y fechas.
AT_RE = re.compile(rf"(?: con direcci[oó]n predominante del {_R}(?:{_AND}{_R})*)?"
                   rf"(?: (?P<at>{_PLACE}(?:(?:, principalmente |{_AND}| ){_PLACE})*))?(?P<rest>.*)", re.I)
#: Cómo está el mar, que el N° 2 de 2023 dice antes que el viento.
SWELL_RE = re.compile(rf"\ben todo el litoral persiste el oleaje (?:ligero|moderado|fuerte)(?: del {_R}(?:{_AND}{_R})*)?(?=\.)", re.I)
#: «… en mar abierto se presentará », justo antes de un viento: es su lugar.
SEA_RE = re.compile(rf"(?:^|,? y | ){MAR},?(?: (?:se )?presentar[aá])? $", re.I)


class Dice(NamedTuple):
    what: str = ""               # para el título: el viento más fuerte de la costa y luego el de mar abierto (las listas lo cortan)
    deps: tuple[str, ...] = ()   # los departamentos que toca, de norte a sur
    lead: str = ""               # la primera frase del texto, si el título no los dice todos
    missing: str = ""            # lo que no se pudo leer


def _entre(m: re.Match) -> str:
    """«entre las localidades de Zorritos a Cerro Azul, y Atico a Ilo» → «entre Zorritos y Cerro Azul y entre Atico e Ilo»."""
    return " y ".join(f"entre {a} {'e' if fold(b).startswith('i') else 'y'} {b}" for a, b in PAIR_RE.findall(m.group()))


def _deps(at: str) -> set[str]:
    """Los departamentos de un lugar ya reconocido, con los que quedan en medio de dos localidades."""
    said = " ".join(re.findall(rf"{_LITORAL}|todo el litoral(?! (?:norte|centro|sur)\b)", at, re.I)).lower()
    ends = [sorted((PUNTO[fold(a)], PUNTO[fold(b)])) for a, b in PAIR_RE.findall(at)]
    named = {d for k, deps in LITORAL.items() if k in said or "todo el litoral" in said for d in deps}
    return named | {d for a, b in ends for d, _ in COSTA[a: b + 1]}


def _known(text: str) -> bool:
    return KNOWN.issuperset(re.findall(r"\w+", DATE_RE.sub(" ", fold(text))))


def _at(says: str, at_sea: bool) -> str:
    """Dónde sopla un viento, según lo que el aviso escribe tras su velocidad. Vacío si no se entiende: no lo dice, da también el mar
    abierto que iba antes, o en el resto hay una palabra que el lector no conoce."""
    m = AT_RE.fullmatch(says)
    if not m or not _known(m["rest"]) or bool(m["at"]) == at_sea:
        return ""
    return PAIRS_RE.sub(_entre, m["at"] or MAR)


def _places(text: str, found: list[re.Match]) -> list[str]:
    """El lugar de cada viento. Vacío si uno no se entiende, o si antes del primero hay una palabra que el lector no conoce."""
    cuts = [0, *(x for m in found for x in m.span()), len(text)]
    head, *after = [text[a:b] for a, b in zip(cuts[::2], cuts[1::2])]
    at_sea = [bool(SEA_RE.search(x)) for x in (head, *after[:-1])]
    after[:-1] = [SEA_RE.sub(" ", x) for x in after[:-1]]
    places = [_at(says, sea) for says, sea in zip(after, at_sea)]
    return places if all(places) and _known(SEA_RE.sub(" ", head)) else []


def _by_place(read: list[tuple[int, str]], places: list[str]) -> list[tuple[int, str, str]]:
    """El viento más fuerte de cada lugar: los de la costa y luego el mar abierto, de más a menos nudos."""
    top: dict[str, tuple[int, str]] = {}
    for wind, at in zip(read, places):
        top[at] = max(top.get(at, wind), wind)
    return sorted(((*wind, at) for at, wind in top.items()), key=lambda w: (not _deps(w[2]), -w[0]))


def _says(winds: list[tuple[int, str, str]]) -> str:
    return "; ".join(f"{what} {at}" for _, what, at in winds)


def _dice(winds: list[tuple[int, str, str]]) -> Dice:
    at_sea = sorted((w for w in winds if MAR in w[2].lower()), key=lambda w: -w[0])
    title = [w for w in winds if w in (winds[0], *at_sea[:1])]
    seen = set().union(*(_deps(at) for _, _, at in winds))
    return Dice(_says(title), tuple(d for d in TODA if d in seen), f"Viento más fuerte: {_says(winds)}. " if title != winds else "")


def _forecast(body: str) -> tuple[str, bool]:
    """(El pronóstico de viento, si de veras termina ahí): lo que sigue a la recomendación no puede hablar de otro viento."""
    text, *tail = END_RE.split(body, maxsplit=1)
    return SWELL_RE.sub("", text), not TAIL_RE.search(fold("".join(tail)))


def leer(body: str) -> Dice:
    """Qué dice un aviso de viento. Si no se entendió entero, toda la costa: con los lugares sueltos del texto, el 22-26, de Zorritos
    a Ilo, quedaba solo en Moquegua."""
    text, ends = _forecast(body)
    found = list(WIND_RE.finditer(text))
    if not (found and ends) or LOOSE_RE.search(DATE_RE.sub(" ", fold(WIND_RE.sub(" ", text)))):
        return Dice(deps=TODA, missing="sin decir cuánto viento")
    read = [(int(m["kt"]), m["what"].lower()) for m in found]
    places = _places(text, found)
    return _dice(_by_place(read, places)) if places else Dice(max(read)[1], TODA, missing="sin reconocer todos sus lugares")
