"""Lector del cuadro «3.1 Reporte de daños» de los reportes del COEN (INDECI).

El cuadro llega como texto (``pdftotext -layout``): un encabezado de varios niveles y filas de departamento, provincia y
distrito. Ese texto no dice qué palabra va sobre qué cifra, y buscar la más cercana falla: el encabezado
«AFECTADA FALLECIDA» son dos columnas a un espacio de distancia, y «COBERTURA NATURAL DESTRUIDA (ha)» está al lado de
«VIVIENDA». Hasta diciembre de 2026 las hectáreas quemadas se publicaron así como viviendas destruidas.

Se lee al revés, con tres propiedades de estos cuadros que se midieron en 7 662 reportes de 2025 y 2026:

1. **Una columna, un estado.** Cada columna termina en una sola palabra de estado (afectada, destruida, fallecida,
   perdido…) o, si no tiene, en su unidad: «(ha)», «(m)», «(%)». Contarlas da cuántas columnas hay, y las cifras de una
   fila completa van en ese orden. Las filas con celdas vacías se alinean con las cifras de una fila completa.
2. **Los rubros parten las columnas en tramos seguidos** («VIDA Y SALUD», «VIVIENDA», «COBERTURA NATURAL»…) y cada uno
   está centrado sobre el suyo. De todas las particiones posibles vale la mejor centrada, entre las que tienen sentido:
   un herido no es una vivienda y una hectárea no es una persona.
3. **Lo que no se entiende no se publica, y se cuenta.** Un rubro desconocido ocupa sus columnas y las deja sin asignar. Si
   el número de cifras no cuadra con el de columnas, si dos particiones que dan cifras distintas están casi igual de
   centradas, o si queda una cifra que ninguna fila explica, el reporte queda sin cifras (``Unread``). Tampoco se publica
   más viviendas destruidas que personas.
"""

from __future__ import annotations

import re
from collections import defaultdict
from dataclasses import dataclass, field
from functools import lru_cache
from typing import Iterable, Iterator, Optional

from . import esquema as E

#: Título del cuadro, con el número que traiga: «3.1 Reporte de daños», «3.1. Evaluación rápida», «4.1 Reporta de daños».
_TITLE = r"\d\.\s*1\.?\s*(?:Rep\w+|Evaluaci[oó]n|Preliminar)\b"
#: Dónde empieza la sección: en su título («3. EVALUACIÓN DE DAÑOS:») o, si falta, en el del cuadro.
SECTION = rf"(?:\A|\n)\s*(?:\d\.\s*EVALUACI[OÓ]N DE DA[NÑ]OS\b|{_TITLE})[^\n]*\n"
#: Dónde termina: en la información contextual, en las acciones o en el detalle por persona (nombres y edades).
END = (r"\n\s*(?:3\.\s*2|(?:\d\.\s*\d\.?\s*)?Informaci[oó]n contextual|(?:\d\.\s*)?ACCIONES)|"
       r"\n[^\n]*(?-i:Detalle de|Personas? (?:fallecida|lesionada|herida|desaparecida|damnificada)s?)")
#: El cuadro después de otra subsección: la sección terminaría antes de llegar a él.
MOVED = r"\n\s*3\.\s*[2-9]\.?\s*(?:Rep\w+\s+de\s+da[ñn]os|Evaluaci[oó]n\s+r[aá]pida)"

#: Una fila: el nivel del lugar, a veces tras una viñeta o un número («• DIST. LIVITACA», «4. DIST. HUANDO»).
_ROW = re.compile(r"^\W*(?:\d{1,2}\.\s*)?(DPTO|DEPARTAMENTO|DEPA|DEP|PROVINCIA|PROV|DISTRITO|DISTR|DIST|TOTAL)\b\s*\.?\s*"
                  r"((?:\d{1,2} (?=[^\W\d]))?.*)$", re.I)
_NOTE = re.compile(r"\s*(?:Nota|Fuente|Leyenda)\b", re.I)
_UPDATED = re.compile(r"\s*Actualizado", re.I)
#: Líneas que no son del cuadro: en blanco, su título, la fecha de actualización y el pie de página.
_FILLER = re.compile(rf"\s*$|\s*{_TITLE}|\s*Actualizado|.*?(?:P\s?[áa]\s?g\s?i\s?n\s?a\s+\d|www\.indeci\.gob\.pe)|"
                     r"\s*(?:Distribuci[oó]n:|Centro de Operaciones de|Av\. El Sol)", re.I)
#: Una cifra, con la llamada a una nota («(*)16», «1*») o el «%» que lleve pegados.
_FIGURE = r"(?:\(?\*+\)?)?(?:\d{1,3}(?:[ ,.]\d{3})+(?:[.,]\d{1,2})?|\d+(?:[.,]\d+)?)(?:\(?\*+\)?|%)?"
_NUM = re.compile(rf"(?<!\S){_FIGURE}(?!\S)")
#: Las cifras del final de una línea que no es una fila: solas, o separadas de un nombre por tres espacios o más.
_TAIL = re.compile(rf"(?:^\s*|\s{{3,}})(?P<cells>{_FIGURE}(?:\s{{2,}}{_FIGURE})*)\s*$")

#: Palabra de estado → estado (en femenino, sin plural). También valen partida («DESAPARE CIDA») y con una errata.
_STATES = {"damnificada": "damnificada", "fallecida": "fallecida", "muerta": "fallecida", "desaparecida": "desaparecida",
           "herida": "herida", "lesionada": "herida", "inhabitable": "inhabitable", "perdida": "perdida",
           "destruida": "destruida", "colapsada": "destruida", "afectada": "afectada"}
#: Letras desde las que el comienzo de una palabra de estado partida ya no se confunde con otra.
_PIECE = 6
_UNITS = {"ha": "ha", "has": "ha", "hectareas": "ha", "m": "m", "ml": "m", "mt": "m", "mts": "m", "metros": "m",
          "km": "km", "m2": "m2", "%": "%"}
#: Palabra del encabezado → rubro. Los cultivos y la cobertura natural son uno: el catálogo los guarda en una columna.
_TOPICS = [
    ("persona", r"personas?"),
    ("vivienda", r"viviendas?"),
    ("campo", r"cob\w*tu\w*|na[tr]ural|vegetal|forestal|agric\w*|agrari\w*|cultivos?|cutura|pastos?|pastizal\w*"),
    ("transporte", r"tras?n?s?portes?|vias?|vial|carreteras?|caminos?|trochas?|puentes?|vehicular|peatonal|ferrea|herradura"),
    ("educacion", r"educa\w*|instituci\w*|aulas?|colegios?"),
    ("salud", r"hospital\w*|postas?|eess"),
    ("otros", r"ganader\w*|ganado|animal\w*|pecuari\w*|ovinos?|vacunos?|alpacas?|aves|camelidos?|colmenas?|api\w+|pesca|"
              r"piscigranjas?|acui\w*|riego|canal\w*|bocatomas?|reservorios?|tuberias?|mangueras?|hdpe|captacion|conduccion|"
              r"defensas?|riber\w+|diques?|dren\w*|muros?|servicios?|basicos|agua|potable|desague|alcantari\w*|energia|"
              r"electrica|red|locale?s?|publicos?|comunal|templos?|religioso|comercial|comercio|turismo|oficinas?"),
]
#: Las mismas palabras enteras, para reconocer una errata de una letra («COERTURA», «NACONAL»).
_WORDS = {"persona": "persona personas", "vivienda": "vivienda viviendas", "campo": "cobertura natural agricola cultivo cultivos",
          "transporte": "transporte carretera camino puente vehicular peatonal", "educacion": "educativa educacion institucion",
          "otros": "ganaderia animal pecuaria canal servicio servicios basicos",
          "": "materiales sectores diversos ubicacion infraestructura produccion vecinal nacional departamental sistema"}
#: Palabras que no dicen de qué es una columna. El rubro «otros» no se publica: es lo que el catálogo no guarda
#: (ganado, riego, servicios, locales), y también cualquier palabra que este lector no conoce.
_NEUTRAL = re.compile(r"\W*|d[ae]n[oa]a?s?|a|as|ma\w*les?|sector\w*|dive\w*s|ubicacion\d*|vida|medios|establecimi\w*|ento|de|del|la|las|los|el|en|y|o|por|"
                      r"para|con|sus|\w?nf\w*|tura|ra|produ?c+\w*|sistema|vecinal|nacional|departamental|regional|rural|"
                      r"urbana|\d+|cida|dad?|e|s|salud|iras?")
_EVERY = {"afectada", "destruida", "perdida", "inhabitable", "fallecida", "sin servicio", None}
#: Estados y unidades que puede tener una columna de cada rubro.
_FITS = {
    "persona": ({"damnificada", "afectada", "fallecida", "desaparecida", "herida"}, {None}),
    "vivienda": ({"destruida", "inhabitable", "afectada"}, {None}),
    "campo": ({"afectada", "destruida", "perdida", None}, {"ha", "m2", None}),
    "transporte": ({"afectada", "destruida", "inhabitable", None}, {"m", "km", None}),
    "educacion": ({"destruida", "inhabitable", "afectada"}, {None}),
    "salud": ({"destruida", "inhabitable", "afectada"}, {None}),
    "otros": (_EVERY, {"m", "km", "m2", "%", None}),
}
_PERSON = {"damnificada": "Damnificados", "afectada": "Afectados", "fallecida": "Fallecidos",
           "desaparecida": "Desaparecidos", "herida": "Heridos"}
_HOUSE = {"destruida": "ViviendasDestruidas", "inhabitable": "ViviendasAfectadas", "afectada": "ViviendasAfectadas"}
#: Una cifra de cultivos, cobertura natural o vías de una columna que no dice su unidad: no va a ninguna columna del catálogo,
#: pero se cuenta, para que la fila lo diga.
NO_UNIT = "SinUnidad"
#: Lo que se cuenta por piezas o por peso: un puente o cien plantones no son metros ni hectáreas.
_COUNTED = re.compile(r"unid\w*|unds?|n|puentes?|ponton\w*|baden\w*|alcantarillas?|muelles?|colmenas?|apicultura|toneladas?|tm|"
                      r"plant\w*|arboles|animal\w*|ganader\w*")
#: Columnas que admiten decimales.
_DECIMAL = ("HectareasCultivo", "KmVias", NO_UNIT)

#: Lo que cuesta pasar por alto un rubro que no se puede respetar: una palabra desconocida que solo acompaña a otra
#: («CAMINO SANTA ROSA»), o un título que ya está dicho con más detalle debajo.
SKIP = 4.0
#: Cuántos caracteres puede estar descentrado un rubro sobre sus columnas.
OFF = 14.0
#: Cuántos caracteres peor centrada tiene que estar la segunda partición para que valga la primera.
MARGIN = 2.5
#: Cuántos caracteres fuera de una palabra de estado puede caer su unidad.
NEAR = 5
#: Cuántos caracteres puede estar corrida una cifra respecto de su columna en una fila con celdas vacías.
DRIFT = 6.0
#: Cuántos caracteres peor tiene que caer esa fila en sus segundas mejores columnas.
APART = 2.0
#: Los cuadros de verdad tienen hasta 13 columnas y líneas de 218 caracteres. Uno mucho más grande está dañado, y leerlo
#: tardaría minutos.
LONG, WIDE = 1000, 40


@dataclass
class Word:
    """Una palabra (o frase) del encabezado: su texto sin tildes ni signos, dónde empieza y termina, y su línea."""
    text: str
    a: float
    b: float
    line: int
    loose: bool = False  # se puede pasar por alto (``SKIP``)
    parts: tuple = ()  # si es un rubro, dónde está cada una de sus frases

    @property
    def x(self) -> float:
        return (self.a + self.b) / 2

    def away(self, x: float) -> float:
        """A cuántos caracteres está una columna de la frase más cercana del rubro (0 si está debajo de una)."""
        return min(max(a - x, x - b, 0) for a, b in self.parts)


@dataclass
class Column:
    x: float
    state: Optional[str] = None
    unit: Optional[str] = None


@dataclass
class Row:
    level: str
    name: str
    cells: list[tuple[float, str]]


@dataclass
class Table:
    header: list[str] = field(default_factory=list)
    rows: list[Row] = field(default_factory=list)


class Unread(ValueError):
    """Un cuadro del reporte no se entiende: el mensaje dice por qué."""


# ---------------------------------------------------------------------------
# Del texto a los cuadros
# ---------------------------------------------------------------------------
def _level(word: str) -> str:
    w = word.upper()
    return next((lv for k, lv in (("DIST", "distrito"), ("PROV", "provincia"), ("TOTAL", "total")) if w.startswith(k)),
                "departamento")


def _cellsof(line: str, start: int) -> list[tuple[float, str]]:
    """Las cifras de una línea desde ``start``, con el centro de cada una. Si queda otra cosa con un número («0..4», «O.5»,
    «1/2»), no se sabe qué dice esa celda ni a qué columna van las demás."""
    if re.search(r"\d", _NUM.sub(" ", line[start:])):
        raise Unread("una cifra que no se entiende")
    return [((n.start() + n.end()) / 2, n.group(0)) for n in _NUM.finditer(line, start)]


def _row(line: str) -> Optional[Row]:
    m = _ROW.match(line)
    if not m:
        return None
    start = m.start(2) + len(re.match(r"(?:\d{1,2} (?=[^\W\d]))?", m.group(2)).group(0))  # «DIST. 26 DE OCTUBRE»
    cells = _cellsof(line, start)
    first = _NUM.search(line, start)
    name = line[m.start(2):first.start() if first else len(line)]
    return Row(_level(m.group(1)), re.split(r"\s{3,}", name.strip())[0].strip(" .:"), cells)


def _more(rows: list[Row], line: str) -> None:
    """Una línea entre las filas que no dice su nivel: el resto de un nombre largo con sus cifras («DIST. SAN FRANCISCO» y,
    debajo, «DE ASÍS DE YARUSYACÁN 40»), solo sus cifras, o un distrito sin la palabra «DIST.»."""
    if not re.search(r"\d", line):
        return
    m, last = _TAIL.search(line), rows[-1]
    name = line[:m.start()].strip() if m else ""
    if not m or re.search(r"\d", name) or (last.cells and not name):
        raise Unread("cifras fuera de una fila")
    cells = _cellsof(line, m.start("cells"))
    if last.cells or (name and last.level != "distrito"):
        rows.append(Row("distrito", name, cells))
    else:
        last.name, last.cells = f"{last.name} {name}".strip(), cells


_HEADS = re.compile(r"da[ñn]os?\b|vida y|ubicaci|afectad|destruid|producci|infraestruc|cobertura|vivienda", re.I)


def _starts(t: Table, line: str, note: bool) -> bool:
    """Si una línea que viene después de las filas empieza otro cuadro. La nota al pie también habla de daños, pero de
    corrido, sin columnas."""
    return bool(t.rows and _HEADS.search(line)) and not (note and not re.search(r"\s{10}", line))


def tables(block: str) -> Iterator[Table]:
    """Los cuadros de la sección: un reporte de provincia trae varios, uno por página, con su propio encabezado. El último
    puede no tener filas: una lista de daños sin cifras, o una ficha que no es un cuadro."""
    t, note = Table(), False
    for line in block.splitlines():
        if _FILLER.match(line):
            note = note and not _UPDATED.match(line)
            continue
        row = _row(line)
        if row:
            t.rows.append(row)
        elif _NOTE.match(line):
            note = True
        elif _starts(t, line, note):
            yield t
            t, note = Table(header=[line]), False
        elif not note:
            _more(t.rows, line) if t.rows else t.header.append(line)
    yield t


# ---------------------------------------------------------------------------
# Columnas
# ---------------------------------------------------------------------------
def _words(header: list[str]) -> list[Word]:
    out = []
    for i, line in enumerate(header):
        for m in re.finditer(r"[^\s()]+", line):
            w = re.sub(r"^[^\w%]+|[^\w%]+$", "", E.key(m.group(0)))
            if w:
                out.append(Word(w, m.start(), m.end(), i))
    return out


def _typo(a: str, b: str) -> bool:
    """Si ``a`` es ``b`` con una letra de más, de menos o cambiada (palabras de 6 letras o más)."""
    if min(len(a), len(b)) < 6 or abs(len(a) - len(b)) > 1:
        return False
    i = next((i for i, (x, y) in enumerate(zip(a, b)) if x != y), min(len(a), len(b)))
    return a[i + 1:] == b[i + 1:] or a[i:] == b[i + 1:] or a[i + 1:] == b[i:] or a[i + 2:] == b[i + 2:] and \
        a[i:i + 2] == b[i:i + 2][::-1]


@lru_cache(maxsize=None)
def _state(w: str) -> Optional[str]:
    """El estado que dice una palabra, o None."""
    base = re.sub(r"o$", "a", re.sub(r"s$", "", w))
    if base in _STATES:
        return _STATES[base]
    piece = next((s for full, s in _STATES.items() if len(w) >= _PIECE and full.startswith(w)), None)
    return piece or next((s for full, s in _STATES.items() if _typo(base, full)), None)


def _anchors(words: list[Word]) -> list[tuple[Word, str]]:
    """Las palabras de estado, de izquierda a derecha; dos apiladas («LESIONADA (HERIDA)») son una."""
    got = [(w, s) for w in words if (s := _state(w.text))]
    got += [(w, "sin servicio") for w in words if w.text == "sin"]
    out: list[tuple[Word, str]] = []
    for w, s in sorted(got, key=lambda g: g[0].x):
        if out and out[-1][1] == s and out[-1][0].line != w.line and min(out[-1][0].b, w.b) - max(out[-1][0].a, w.a) > 4:
            continue
        out.append((w, s))
    return out


def _cells(words: list[Word]) -> list[list[Word]]:
    """Las celdas del encabezado: las palabras de una línea que están a dos espacios o menos una de otra."""
    out: list[list[Word]] = []
    for w in words:
        if out and out[-1][-1].line == w.line and w.a - out[-1][-1].b <= 2:
            out[-1].append(w)
        else:
            out.append([w])
    return out


def _center(w: Word, words: list[Word]) -> float:
    """El centro de la columna de una palabra de estado: el de toda su celda («COBERTURA NATURAL DESTRUIDA (ha)») si es la
    única que hay en ella, o el suyo si la celda junta varias columnas («AFECTADA FALLECIDA»)."""
    cell = next(c for c in _cells(words) if any(o is w for o in c))
    return w.x if len(_anchors(cell)) > 1 else (cell[0].a + cell[-1].b) / 2


def _pair(units: list[Word], states: list[Word], xs: list[float]) -> list[Optional[int]]:
    """De qué palabra de estado es cada unidad: en orden, una para cada una, las más que se pueda y a la menor distancia.
    No vale la más cercana: en una fila «(km) (km) (km)» corrida, dos serían de la misma columna. None: de ninguna."""
    @lru_cache(maxsize=None)
    def best(i: int, j: int) -> tuple[int, float, tuple]:
        if i == len(units):
            return 0, 0.0, ()
        x = units[i].x
        alone, cost, rest = best(i + 1, j)
        options = [(alone + 1, cost, (None, *rest))]
        for k in range(j, len(states)):
            if states[k].a - NEAR <= x <= states[k].b + NEAR:
                alone, cost, rest = best(i + 1, k + 1)
                options.append((alone, cost + abs(xs[k] - x), (k, *rest)))
        return min(options, key=lambda o: o[:2])

    return list(best(0, 0)[2])


def columns(header: list[str]) -> list[Column]:
    """Las columnas del cuadro: una por palabra de estado, más las que solo tienen unidad."""
    words = _words(header)
    anchors = _anchors(words)
    cols = [Column(_center(w, words), state=s) for w, s in anchors]
    units = sorted((w for w in words if w.text in _UNITS), key=lambda w: w.x)
    if max(len(anchors), len(units)) > WIDE:
        raise Unread("un cuadro demasiado ancho")
    for w, k in zip(units, _pair(units, [a for a, _ in anchors], [c.x for c in cols])):
        if k is None:
            cols.append(Column(w.x, unit=_UNITS[w.text]))
        else:
            cols[k].unit = _UNITS[w.text]
    return sorted(cols, key=lambda c: c.x)


def _two(options: Iterable[tuple]) -> list[tuple]:
    """De varias (costo…, respuesta), las dos respuestas distintas más baratas. En una búsqueda por pasos bastan dos en cada
    uno: con el mismo comienzo, la tercera queda siempre detrás de las otras dos. Así el tiempo no crece como una potencia
    con el ancho del cuadro."""
    best: dict[tuple, tuple] = {}
    for o in options:
        if o[-1] not in best or o[:-1] < best[o[-1]][:-1]:
            best[o[-1]] = o
    return sorted(best.values(), key=lambda o: o[:-1])[:2]


def _align(xs: list[float], refs: list[float]) -> list[int]:
    """A qué columna va cada cifra de una fila con celdas vacías, sin cambiar el orden."""
    if len(xs) == len(refs):
        return list(range(len(refs)))

    @lru_cache(maxsize=None)
    def best(i: int, j: int) -> list[tuple]:
        """Las dos mejores maneras de poner las cifras desde ``i`` en las columnas desde ``j``."""
        if i == len(xs):
            return [(0.0, ())]
        return _two((abs(xs[i] - refs[k]) + cost, (k, *rest)) for k in range(j, len(refs)) for cost, rest in best(i + 1, k + 1))

    (cost, pick), *second = best(0, 0)
    if max(abs(x - refs[k]) for x, k in zip(xs, pick)) > DRIFT or (second and second[0][0] - cost < APART):
        raise Unread("cifras que no caen bajo una columna")
    return list(pick)


# ---------------------------------------------------------------------------
# Rubros
# ---------------------------------------------------------------------------
@lru_cache(maxsize=None)
def _topic(w: str) -> Optional[str]:
    """Rubro de una palabra del encabezado, "" si no dice ninguno y None si es desconocida."""
    got = next((t for t, pat in _TOPICS if re.fullmatch(pat, w)), None)
    if got:
        return got
    if w in _UNITS or _state(w) or _NEUTRAL.fullmatch(w):
        return ""
    return next((t for t, ws in _WORDS.items() if any(_typo(w, x) for x in ws.split())), None)


def _before(words: list[Word], i: int) -> str:
    """La palabra que se lee antes de otra: la de al lado en su línea o, si empieza la celda, la que tiene encima."""
    w = words[i]
    side = [p.text for p in words[:i] if p.line == w.line and 0 < w.a - p.b <= 2]
    above = [p.text for p in words[:i] if p.line < w.line and p.a < w.b + 3 and w.a - 3 < p.b]
    return (side or above or [""])[-1]


def _phrases(cell: list[tuple[Word, Optional[str]]]) -> Iterator[Word]:
    """Las frases de una celda con su rubro (``text``): una sola, salvo que la celda nombre varios rubros."""
    seg: Optional[Word] = None
    start = cell[0][0].a
    for w, t in cell:
        topic = "otros" if t is None else t
        if seg and topic in ("", seg.text):
            seg.b, seg.loose = w.b, seg.loose and not t
        elif topic:
            if seg:
                yield seg
                start = w.a
            seg = Word(topic, start, w.b, w.line, loose=t is None)
        elif _state(w.text):  # «AFECTADA AFECTADA PEATONAL»: la primera es de la columna de al lado
            start = w.b + 1
    if seg:
        yield seg


def _by_context(words: list[Word]) -> dict[int, str]:
    """Rubro de las palabras que lo tienen según las de al lado: «SALUD» si es la de un establecimiento («DE SALUD»), y «VIDA
    Y SALUD», que es el de las personas, si el encabezado no dice «(PERSONA)»."""
    out = {id(w): "salud" for i, w in enumerate(words) if w.text == "salud" and re.match(r"de$|estab", _before(words, i))}
    if not any(_topic(w.text) == "persona" for w in words):
        out.update((id(w), "persona") for w, after in zip(words, words[1:]) if (w.text, after.text) == ("vida", "y"))
    return out


def _segments(words: list[Word]) -> Iterator[Word]:
    """Las frases del encabezado con su rubro."""
    said = _by_context(words)
    for cell in _cells(words):
        yield from _phrases([(w, said.get(id(w)) or _topic(w.text)) for w in cell])


def groups(header: list[str]) -> list[Word]:
    """Los rubros de izquierda a derecha, cada uno con lo que ocupan sus frases (la del rubro y las de sus columnas)."""
    segments = sorted(_segments(_words(header)), key=lambda s: s.x)
    out: list[Word] = []
    for s in segments:
        s.loose = s.loose or s.text not in ("persona", "vivienda") and any(_covers(s, o) for o in segments)
        if out and out[-1].text == s.text:
            p = out[-1]
            p.a, p.b, p.loose, p.parts = min(p.a, s.a), max(p.b, s.b), p.loose and s.loose, (*p.parts, (s.a, s.b))
        else:
            out.append(Word(s.text, s.a, s.b, s.line, s.loose, ((s.a, s.b),)))
    return out


def _covers(top: Word, low: Word) -> bool:
    """Si ``low`` está debajo de ``top`` y dice otra cosa: «EDUCACIÓN» sobre «MURO PERIMÉTRICO»."""
    return low.line > top.line and low.text != top.text and not low.loose and \
        min(top.b, low.b) - max(top.a, low.a) > 0.6 * min(top.b - top.a, low.b - low.a)


def _fits(topic: str, cols: list[Column]) -> bool:
    """Si esas columnas pueden ser de un rubro: por sus estados y unidades, y porque ni a las personas ni a las viviendas
    se les repite un estado (dos «AFECTADA» seguidas son de rubros distintos)."""
    states, units = _FITS[topic]
    once = topic not in ("persona", "vivienda") or len({c.state for c in cols}) == len(cols)
    return once and all(c.state in states and c.unit in units for c in cols)


def _target(topic: str, c: Column) -> Optional[str]:
    """Columna del catálogo de una columna del cuadro, o None si el catálogo no la guarda."""
    if topic in ("persona", "vivienda"):
        return (_PERSON if topic == "persona" else _HOUSE)[c.state]
    if topic == "campo":
        return "HectareasCultivo" if c.unit == "ha" else None
    if topic == "transporte":
        return "KmVias" if c.unit in ("m", "km") else None
    return {"educacion": "CentrosEducativos", "salud": "CentrosSalud"}.get(topic)


def _readings(gs: list[Word], cols: list[Column], xs: list[float]) -> list[tuple[float, float, tuple, tuple]]:
    """Las dos mejores lecturas distintas de las columnas: (costo, descentrado del peor rubro, rubro de cada una, columna del
    catálogo de cada una). Los rubros reparten las columnas en tramos seguidos; el costo es lo descentrado que queda cada
    rubro y lo lejos que cada columna está de sus frases."""
    @lru_cache(maxsize=None)
    def best(g: int, i: int) -> list[tuple]:
        """Las de los rubros desde ``g`` en las columnas desde ``i``."""
        if g == len(gs):
            return [(0.0, 0.0, (), ())] if i == len(cols) else []
        top = gs[g]
        options = [(SKIP + cost, *rest) for cost, *rest in best(g + 1, i)] if top.loose else []
        for j in range(i, len(cols)):
            if not _fits(top.text, cols[i:j + 1]):
                break
            off = abs(top.x - (xs[i] + xs[j]) / 2)
            cost = off + sum(top.away(x) for x in xs[i:j + 1])
            here = tuple(_target(top.text, c) for c in cols[i:j + 1])
            options += [(cost + more, max(off, worst), (top.text,) * len(here) + tops, here + rest)
                        for more, worst, tops, rest in best(g + 1, j + 1)]
        return _two(options)

    return best(0, 0)


def _without_unit(tops: tuple, names: tuple, cols: list[Column]) -> list[Optional[str]]:
    """Las columnas de una lectura, con ``NO_UNIT`` en las que se miden (cultivos, cobertura natural, vías) y no dicen en qué."""
    return [NO_UNIT if top in ("campo", "transporte") and not c.unit else name for top, name, c in zip(tops, names, cols)]


def _reading(gs: list[Word], cols: list[Column], xs: list[float]) -> list[Optional[str]]:
    """La columna del catálogo de cada columna (``NO_UNIT`` si le falta la unidad), por la partición en rubros mejor centrada.
    Si ni esa está centrada, falta un rubro en el encabezado y sus columnas se las llevaría el de al lado."""
    ranked = _readings(gs, cols, xs)
    if not ranked or ranked[0][1] > OFF:
        raise Unread("los rubros no calzan con las columnas")
    if len(ranked) > 1 and ranked[1][0] - ranked[0][0] < MARGIN:
        raise Unread("dos lecturas igual de probables")
    got = _without_unit(*ranked[0][2:], cols)
    # «AFECTADA» y, más allá, «PERSONA AFECTADA EN SUS MEDIOS DE VIDA»: vale la primera; la otra es una parte.
    return [None if t in _PERSON.values() and t in got[:i] else t for i, t in enumerate(got)]


def targets(header: list[str], cols: list[Column]) -> list[Optional[str]]:
    """La columna del catálogo de cada columna del cuadro; None si el catálogo no la guarda."""
    gs, xs = groups(header), [c.x for c in cols]
    if not gs:
        raise Unread("encabezado sin ningún rubro")
    # Un aula no es un local educativo, ni un puente mide metros: la columna más cercana a esa palabra no se cuenta.
    said = [(min(range(len(xs)), key=lambda i: abs(xs[i] - w.x)), w.text) for w in _words(header)]
    skip = {(i, "CentrosEducativos") for i, w in said if w in ("aula", "aulas")}
    skip |= {(i, NO_UNIT) for i, w in said if _COUNTED.fullmatch(w)}
    return [None if (i, name) in skip else name for i, name in enumerate(_reading(gs, cols, xs))]


# ---------------------------------------------------------------------------
# Cifras
# ---------------------------------------------------------------------------
def number(raw: str, decimals: bool) -> Optional[float]:
    """Una cifra del cuadro. «1 250», «1,250» y, si la columna no admite decimales, «1.250» son mil doscientos cincuenta;
    «0.25», «30278.57» y «7.176» hectáreas son decimales (estos cuadros no separan los miles con punto)."""
    s = re.sub(r"[ *()]", "", raw)
    m = re.fullmatch(r"(\d+)\.(\d+)|(0),(\d+)|(\d+),(\d{1,2})|(\d{1,3}(?:[.,]\d{3})+)[.,](\d{1,2})", s)
    if m and decimals:
        whole, part = [g for g in m.groups() if g is not None]
        return float(re.sub(r"[.,]", "", whole) + "." + part)
    if m and not re.fullmatch(r"\d{1,3}(?:\.\d{3})+", s):
        return None
    s = re.sub(r"[.,]", "", s)
    return float(s) if s.isdigit() else None


def _read(t: Table) -> list[tuple[Row, dict[str, float]]]:
    """Las filas de un cuadro con sus cifras por columna del catálogo."""
    rows = [r for r in t.rows if r.cells]
    if not rows:
        raise Unread("un cuadro sin cifras")
    cols = columns(t.header)
    full = max(rows, key=lambda r: len(r.cells)).cells
    if len(full) > len(cols):
        raise Unread("el número de cifras no cuadra con el de columnas")
    # Con una fila completa, sus cifras dicen dónde está cada columna; si no hay ninguna, sus encabezados.
    xs = [x for x, _ in full] if len(full) == len(cols) else [c.x for c in cols]
    names = targets(t.header, cols)
    return [(r, _values(r, _align([x for x, _ in r.cells], xs), names, cols)) for r in rows]


def _values(r: Row, where: list[int], names: list[Optional[str]], cols: list[Column]) -> dict[str, float]:
    got: dict[str, float] = {}
    for (_, raw), i in zip(r.cells, where):
        name = names[i]
        if not name:
            continue
        v = number(raw, decimals=name in _DECIMAL)
        if v is None:
            raise Unread(f"cifra ilegible en {name}")
        got[name] = round(got.get(name, 0) + v * (0.001 if cols[i].unit == "m" else 1), 3)
    return got


def _no_figures(text: list[str], after: bool) -> None:
    """Lo que no es un cuadro (la lista de lo dañado mientras se evalúa, «• Viviendas») no puede traer cifras: una ficha
    «SI/NO» con cantidades o «150 m de vía afectada» son daños que este lector no lee. Después de un cuadro (``after``) solo
    cuentan las que terminan una línea, separadas como en una fila: lo demás es la nota al pie."""
    if any(_TAIL.search(line) if after else re.search(r"\d", line) for line in text):
        raise Unread("cifras fuera de un cuadro")


def _total(rows: list[tuple[Row, dict]]) -> dict[str, float]:
    """De cada columna, lo que suman las filas del nivel más alto que la trae: el total, el departamento, las provincias
    o los distritos (hay cuadros con las vías en la fila de la provincia y las personas en la del distrito)."""
    got: dict[str, float] = {}
    for level in ("total", "departamento", "provincia", "distrito"):
        here: dict[str, float] = {}
        for _, values in (rv for rv in rows if rv[0].level == level):
            for k, v in values.items():
                here[k] = round(here.get(k, 0) + v, 3)
        got.update((k, v) for k, v in here.items() if v and k not in got)
    return got


def _merge(got: list[dict[str, float]]) -> dict[str, float]:
    """Las columnas de varios cuadros en una fila. Si una se repite con otra cifra, no se sabe si se suman."""
    out: dict[str, float] = {}
    for values in got:
        if any(out.get(k, v) != v for k, v in values.items()):
            raise Unread("una columna con cifras distintas en dos cuadros")
        out.update(values)
    return {k: v for k, v in out.items() if v}


def _check(total: dict[str, float]) -> None:
    """Una contradicción que delata una columna mal leída: una vivienda destruida deja al menos una persona damnificada,
    afectada, herida, desaparecida o fallecida."""
    if total.get("ViviendasDestruidas", 0) > sum(total.get(c, 0) for c in _PERSON.values()):
        raise Unread("más viviendas destruidas que personas")


def read(block: str) -> dict[str, dict[str, float]]:
    """Los daños de la sección «3.1 Reporte de daños»: {fila: {columna del catálogo: valor}}, con una fila ``total`` y una
    por distrito (``key`` de su nombre), y en ``NO_UNIT`` las cifras que no dicen su unidad. Si un cuadro no se entiende,
    ``Unread``: el reporte entero queda sin cifras, porque no se sabe qué le falta al total."""
    found: dict[str, list[dict]] = defaultdict(list)
    if any(len(line) > LONG for line in block.splitlines()):
        raise Unread("una línea demasiado larga")
    for t in tables(block):
        if not t.rows:
            _no_figures(t.header, after=bool(found))
            continue
        rows = _read(t)
        found["total"].append(_total(rows))
        for r, values in rows:
            if r.level == "distrito":
                found[E.key(r.name)].append(values)
    out = {name: merged for name, got in found.items() if (merged := _merge(got))}
    _check(out.get("total", {}))
    if set(out.get("total", {})) == {NO_UNIT}:
        raise Unread("la única cifra no dice su unidad")
    return out


#: Los renglones de la ficha «SI/NO» de los primeros reportes que cuentan daños que el catálogo guarda. Los cultivos y la
#: cobertura natural están en la segunda mitad de la ficha, a la derecha de otro renglón.
_FORM = re.compile(r"(?:^\s*(?:Lesionados|Desaparecidos|Fallecidos|Viviendas|V[ií]as|Establecimientos de Salud|"
                   r"Instituciones Educativas)|\s(?:Agricultura|Cobertura Natural))\b.*?\s{2,}(S[ÍI]|NO)\b", re.M)


#: La lista de lo dañado que traen otros mientras se evalúa: «• Cobertura natural destruida».
_LISTED = re.compile(r"^\s*[•·–-]\s*(?:Cobertura natural|Pastos?|Cultivos?|Agricultura|Viviendas?|V[ií]as?|Personas?|"
                     r"Instituci[oó]n(?:es)? educativas?|Establecimientos? de salud|Infraestructura de transporte|"
                     r"Daños a la salud)\b", re.M | re.I)


def marked(block: str) -> bool:
    """Si el reporte marca con «SI» en su ficha, o nombra en una lista, algún daño que el catálogo guarda, sin decir cuántos."""
    return bool(_LISTED.search(block)) or any(m.group(1) != "NO" for m in _FORM.finditer(block))
