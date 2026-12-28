"""Los avisos especiales de viento de la DHN: cuánto sopla y dónde, o que no se entendió.

Hasta diciembre de 2026 el titular tomaba la primera velocidad que el lector reconociera: el 27-26 salía con 17 nudos y daba 21 en
la costa y 23 en mar abierto. Un viento de menos, o un tramo que falta, se lee como que se puede salir a pescar. Por eso la lectura
es de todo o nada, como la del oleaje: cada velocidad del pronóstico tiene que ser de un viento leído, y cada lugar, estar escrito
con las palabras de ``AT_RE``. Si algo sobra, el aviso sale para toda la costa y ``missing`` dice por qué; la página de la DHN no
se corrige, así que quien mantiene el sitio agrega aquí la palabra o la localidad nueva."""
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
WIND_RE = re.compile(r"\b(?P<what>(?:brisa|viento)s?(?: [a-záéíóú]+){1,4} "
                     r"\((?:vientos )?(?:de |hasta )?(?:\d+ a )?(?P<kt>\d+) nudos\))", re.I)
#: Lo que queda sin leer si aparece fuera de esos vientos: otro viento, una racha o una velocidad, en la unidad que sea.
LOOSE_RE = re.compile(r"\b(?:brisa|viento|r[aá]faga|racha|fluctuaci|nudo)|\([^()\d]*\d|"
                      r"\d\s*(?:nud|nds|kt|kn|km|kph|kil[oó]m|m/s|metros por|mill)", re.I)
#: Dónde termina el pronóstico.
END_RE = re.compile(r"\bSe (?:recomienda|exhorta)\b|\bEsta Direcci[oó]n\b|\bCallao, ?\d", re.I)


def _any_accent(name: str) -> str:
    return re.sub("[aeiou]", lambda m: f"[{m.group()}{'áéíóú'['aeiou'.index(m.group())]}]", name)


_R = "(?:norte|sur|este|oeste|nor[do]?este|su[dr]o?este)"
_AND = r"(?:, y |, | y )"
_NAME = f"(?:{'|'.join(_any_accent(n) for n in sorted(PUNTO, key=len, reverse=True))})"
_PAIR = rf"{_NAME} (?:a|y|e|hasta) {_NAME}"
PAIR_RE = re.compile(rf"({_NAME}) (?:a|y|e|hasta) ({_NAME})", re.I)
PAIRS_RE = re.compile(rf"\bentre (?:las localidades de )?{_PAIR}(?:{_AND}{_PAIR})*", re.I)
_LITORAL = rf"litoral (?:norte|centro|sur)(?:{_AND}(?:norte|centro|sur))*"
_PLACE = rf"(?:en (?:todo )?el {_LITORAL}|en todo el litoral|a lo largo del {_LITORAL}|{PAIRS_RE.pattern}|{MAR})\b"
#: Todo lo que el aviso puede escribir entre un viento y el que sigue: la dirección, el lugar y el resto, que ya no nombra lugares.
AT_RE = re.compile(rf"(?: con direcci[oó]n predominante del {_R}(?:{_AND}{_R})*)?"
                   rf"(?: (?P<at>{_PLACE}(?:(?:, principalmente |{_AND}| ){_PLACE})*))?(?P<rest>(?:[.;,].*)?)", re.I)
#: «… en mar abierto se presentará », justo antes de un viento: es su lugar.
SEA_RE = re.compile(rf"(?:^|,? y | ){MAR},?(?: (?:se )?presentar[aá])? $", re.I)
LEAD_RE = re.compile(r"(?:,? y)?(?: (?:se )?presentar[aá])? $", re.I)
PLACE_WORD_RE = re.compile(r"\b(?:(?:litoral|localidad(?:es)?|entre|frente|mar (?:abierto|adentro)|zona|costa|puerto|altura|bah[ií]a|isla|norte|centro|sur|"
                           rf"{_NAME})s?\b|(?:en|por|desde|hasta) (?:el |las? |los )?(?-i:[A-ZÁÉÍÓÚÑ]))", re.I)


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
    said = " ".join(re.findall(_LITORAL, at, re.I)).lower() or ("norte centro sur" if "todo el litoral" in at.lower() else "")
    ends = [sorted((PUNTO[fold(a)], PUNTO[fold(b)])) for a, b in PAIR_RE.findall(at)]
    return {d for k, deps in LITORAL.items() if k in said for d in deps} | {d for a, b in ends for d, _ in COSTA[a: b + 1]}


def _at(says: str, at_sea: bool) -> str:
    """Dónde sopla un viento, según lo que el aviso escribe tras su velocidad. Vacío si no se entiende: no lo dice, da también el mar
    abierto que iba antes, o el resto de la frase nombra otro lugar."""
    m = AT_RE.fullmatch(says)
    if not m or PLACE_WORD_RE.search(m["rest"]) or bool(m["at"]) == at_sea:
        return ""
    return PAIRS_RE.sub(_entre, m["at"] or MAR)


def _places(text: str, found: list[re.Match]) -> list[str]:
    """El lugar de cada viento. Vacío si uno no se entiende, o si el aviso nombra un lugar antes del primero."""
    cuts = [0, *(x for m in found for x in m.span()), len(text)]
    head, *after = [text[a:b] for a, b in zip(cuts[::2], cuts[1::2])]
    head = head.split(".")[-1]  # el N° 2 de 2023 habla antes, en otra oración, del oleaje «en todo el litoral»
    at_sea = [bool(SEA_RE.search(x)) for x in (head, *after[:-1])]
    after[:-1] = [LEAD_RE.sub("", SEA_RE.sub(" ", x)) for x in after[:-1]]
    places = [_at(says, sea) for says, sea in zip(after, at_sea)]
    return [] if "" in places or PLACE_WORD_RE.search(SEA_RE.sub(" ", head)) else places


def _by_place(read: list[tuple[int, str]], places: list[str]) -> list[tuple[int, str, str]]:
    """El viento más fuerte de cada lugar: los de la costa y luego el mar abierto, de más a menos nudos."""
    top: dict[str, tuple[int, str]] = {}
    for wind, at in zip(read, places):
        top[at] = max(top.get(at, wind), wind)
    return sorted(((*wind, at) for at, wind in top.items()), key=lambda w: (not _deps(w[2]), -w[0]))


def _says(winds: list[tuple[int, str, str]]) -> str:
    return "; ".join(f"{what} {at}" for _, what, at in winds)


def _dice(winds: list[tuple[int, str, str]]) -> Dice:
    others = [w for w in winds if _deps(w[2])][1:]
    lead = f"Viento más fuerte: {_says(winds)}. " if others else ""
    seen = set().union(*(_deps(at) for _, _, at in winds))
    return Dice(_says([w for w in winds if w not in others]), tuple(d for d in TODA if d in seen), lead)


def leer(body: str) -> Dice:
    """Qué dice un aviso de viento. Si no se entendió entero, toda la costa: con los lugares sueltos del texto, el 22-26, de Zorritos
    a Ilo, quedaba solo en Moquegua."""
    text = END_RE.split(body, maxsplit=1)[0]
    found = list(WIND_RE.finditer(text))
    if not found or LOOSE_RE.search(WIND_RE.sub(" ", text)):
        return Dice(deps=TODA, missing="sin decir cuánto viento")
    read = [(int(m["kt"]), m["what"].lower()) for m in found]
    places = _places(text, found)
    return _dice(_by_place(read, places)) if places else Dice(max(read)[1], TODA, missing="sin reconocer todos sus lugares")
