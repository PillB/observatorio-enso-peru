"""Corregir un aviso que el boletín ya mandó mal.

Arreglar el dato no le avisa a quien recibió el correo: un rojo equivocado que se quita sale a la mañana siguiente como
«Piura baja de rojo a sin avisos», quien pidió solo los importantes no recibe nada, y un resumen diario o semanal que aún no
salió lo anuncia como nuevo. Una corrección es otra cosa que una baja, y nunca se deduce de que un aviso desaparezca: la
escribe una persona en ``config/correcciones-boletin.json`` (``tools.corregir_aviso``; el procedimiento, en
``docs/operaciones.md``) y la aprueba quien fusiona.

Una corrección habla de **un aviso**, con una tabla: en cada departamento, qué nivel dijimos y qué nivel decía el aviso. Si
después se sabe más, se escribe otra del mismo aviso con la tabla completa, que toma el lugar de la anterior: nunca hay dos
vigentes que se contradigan. El texto sale de la tabla; nadie escribe a mano una frase que pueda leerse como «no hay peligro».

Con ella, cada publicación:

- lleva la corrección en ``boletin.json`` → ``corrections``, y n8n la manda una vez a quienes recibieron una edición
  equivocada (``n8n/lib/boletin.js``), con cualquier frecuencia y a cualquier hora;
- marca en las ediciones guardadas lo que estaba mal, así no sale en ningún resumen pendiente ni sigue en el canal Atom;
- abre una edición con la línea «Corrección», en lugar de «baja de rojo a…».

Si la institución canceló o cambió su propio aviso, no es una corrección: eso ya lo dicen «Cancelado» y «baja». Si el sitio
mostró de menos, tampoco: al arreglar el dato, el aviso sale solo como nuevo o como subida.

Las ediciones se comparan por su fecha, no por su número: al volver a una publicación anterior los números se repiten.
"""

from __future__ import annotations

import json
import re
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Callable, Iterable, Iterator, NamedTuple, Optional

from . import boletin as B

PATH = Path(__file__).resolve().parents[2] / "config" / "correcciones-boletin.json"
SCHEMA = "enso-correcciones-boletin/1"
#: ``aviso``: cómo se lo nombra en el correo («aviso N° 533 de lluvias intensas»). ``parcial``: nombraba más departamentos que
#: los de la tabla. ``hasta``: la fecha de la última edición con el error, al escribir la corrección.
FIELDS = {"id", "clave", "aviso", "institucion", "motivo", "enlace", "revisado", "hasta", "parcial", "lugares"}
#: ``decia``: lo más alto que dijimos ahí; ``edicion`` y ``fecha``, las de la que lo dijo. ``enviado``: la fecha de la primera que
#: dijo de más. ``importante``: salió como aviso importante (también a quien pidió solo esos).
PLACE = {"decia", "dice", "edicion", "fecha", "enviado", "importante"}
#: Cuánto se publica una corrección. Alcanza para un flujo de n8n detenido unos días y para el resumen semanal.
KEEP = timedelta(days=14)
#: El tipo de cambio que n8n no pone en los correos de cambios: la corrección tiene el suyo.
TIER = "correccion"
#: El color, no el número: el «nivel 3» del SENAMHI es naranja, y el 3 del boletín, rojo.
RANKS = {"rojo": 3, "naranja": 2, "amarillo": 1}
#: Lo que puede decir el aviso de un departamento: un nivel, ninguno, o que todavía no se pudo leer.
NOTHING, UNKNOWN = "ninguno", "sin-confirmar"
SAYS = (*RANKS, NOTHING, UNKNOWN)
#: Por qué nos equivocamos. Frases fijas: cada una se revisó para que no parezca que ya no hay peligro.
WHY = {
    "": "",
    "lectura": "Leímos mal el aviso.",
    "cancelacion": "Lo que publicamos como aviso era una cancelación.",
    "simulacro": "Lo que publicamos como aviso era un simulacro o una prueba.",
}
#: Dominios de instituciones que emiten o difunden avisos. El enlace del correo dice «Página del SENAMHI»: no puede ir a otra.
OFFICIAL = ("gob.pe", "mil.pe", "tsunami.gov", "noaa.gov", "weather.gov", "usgs.gov")
#: Los cambios que anuncian un aviso con su nivel. Los demás (bajas, cancelaciones, ENFEN) no se corrigen con esta lista.
ANNOUNCE = ("aviso-nuevo", "aviso-sube", "aviso-empieza")
#: Los que dicen el nivel de un departamento. Una baja también puede dejarlo en un nivel que no era.
DROP = "departamento-baja"
LEVEL = ("departamento-sube", DROP)
#: Lo que se guarda de un cambio corregido, para ``tools.corregir_aviso``: qué dijimos, si después hay que corregir otro lugar.
#: ``correctedAt``: desde cuándo sale con la frase nueva, que también puede estar mal en un lugar que la primera no nombraba.
SAID = ("key", "events", "rank", "later", "deps", "depRanks", "tier", "text")
NOT_SAFE = "Esta corrección no quiere decir que no haya peligro."
OLD = datetime(2000, 1, 1, tzinfo=timezone.utc)


# ---------------------------------------------------------------------------------------------------------------
# La lista
# ---------------------------------------------------------------------------------------------------------------
def load(path: Path = PATH) -> tuple[list[dict], list[str]]:
    """(correcciones válidas, qué tiene mal cada una de las otras). Una mal escrita no detiene las demás."""
    try:
        doc = json.loads(path.read_text(encoding="utf-8"))
        rows = doc["correcciones"] if doc["schema"] == SCHEMA else None
    except (OSError, ValueError, KeyError, TypeError) as exc:
        return [], [f"{path.name}: {type(exc).__name__}: {exc}"[:200]]
    if not isinstance(rows, list):
        return [], [f"{path.name}: el esquema debe ser {SCHEMA}, con una lista de correcciones"]
    good, bad = [], []
    for n, row in enumerate(rows, 1):
        why = problems(row) or clashes(row, good)
        if why:
            bad.append(f"corrección {n}: {'; '.join(why)}")
        else:
            good.append(row)
    return good, bad


def clashes(row: dict, before: list[dict]) -> list[str]:
    """Con las anteriores: un id repetido, o una del mismo aviso que olvida un departamento de la anterior (la nueva toma su
    lugar, y lo que ya se corrigió dejaría de estar dicho)."""
    if any(r["id"] == row["id"] for r in before):
        return ["id repetido"]
    lost = sorted({d for r in before if r["clave"] == row["clave"] for d in r["lugares"]} - set(row["lugares"]))
    return [f"lugares: faltan los de la corrección anterior de ese aviso ({' '.join(lost)})"] if lost else []


def problems(row: Any) -> list[str]:
    """Qué le falta o le sobra a una corrección. Vacío si se puede publicar."""
    if not isinstance(row, dict) or set(row) != FIELDS:
        return [f"los campos son {', '.join(sorted(FIELDS))}"]
    return [why for ok, why in CHECKS if not ok(row)] or _table_problems(row)


def _text(v: Any, n: int = 160) -> bool:
    return isinstance(v, str) and bool(v.strip()) and "\n" not in v and len(v) <= n


def _instant(v: Any) -> Optional[datetime]:
    try:
        d = datetime.fromisoformat(str(v).replace("Z", "+00:00"))
    except ValueError:
        return None
    return d if d.tzinfo else None


def _official(url: Any) -> bool:
    m = re.fullmatch(r"https://([a-z0-9.-]+)(?:/[^\s<>\"\\]*)?", url) if isinstance(url, str) else None
    return bool(m) and any(m[1] == h or m[1].endswith("." + h) for h in OFFICIAL)


CHECKS = (
    (lambda r: isinstance(r["id"], str) and re.fullmatch(r"[a-z0-9][a-z0-9-]{5,80}", r["id"]), "id: minúsculas, cifras y guiones"),
    (lambda r: _text(r["clave"]), "clave: la del aviso en boletin.json (events → key)"),
    (lambda r: _text(r["aviso"]) and r["aviso"].startswith("aviso"), "aviso: cómo se llama («aviso N° 533 de lluvias intensas»)"),
    (lambda r: _text(r["institucion"], 40), "institucion: quién emitió el aviso"),
    (lambda r: r["motivo"] in tuple(WHY), f"motivo: vacío, {', '.join(filter(None, WHY))}"),
    (lambda r: _official(r["enlace"]), f"enlace: https a la página de la institución ({', '.join(OFFICIAL)})"),
    (lambda r: _instant(r["revisado"]) and _instant(r["hasta"]), "revisado y hasta: fecha y hora con zona"),
    (lambda r: type(r["parcial"]) is bool, "parcial: true si el aviso nombraba más departamentos"),
    (lambda r: isinstance(r["lugares"], dict) and r["lugares"] and set(r["lugares"]) <= set(B.DEP_NAMES), "lugares: uno o más códigos de departamento"),
)

PLACE_CHECKS = (
    (lambda p, r: p["decia"] in tuple(RANKS), f"decia: {', '.join(RANKS)}"),
    (lambda p, r: p["dice"] in SAYS, f"dice: {', '.join(SAYS)}"),
    (lambda p, r: type(p["edicion"]) is int and p["edicion"] > 0, "edicion: el número de la que lo dijo"),
    (lambda p, r: type(p["importante"]) is bool, "importante: true si salió como aviso importante"),
    (lambda p, r: _in_order(p["enviado"], p["fecha"], r["hasta"]), "enviado y fecha: fecha y hora con zona, en orden y no después de «hasta»"),
    (lambda p, r: _rank(p["dice"]) <= _rank(p["decia"]), "dice: si el aviso decía más que nosotros no es una corrección; al arreglar el "
                                                                       "dato sale solo, como subida"),
)


def _rank(word: Any) -> int:
    return RANKS.get(word, 0) if isinstance(word, str) else 0


def _in_order(*dates: Any) -> bool:
    ds = [_instant(d) for d in dates]
    return None not in ds and ds == sorted(ds)


def _table_problems(row: dict) -> list[str]:
    out = []
    for dep, p in row["lugares"].items():
        if not isinstance(p, dict) or set(p) != PLACE:
            out.append(f"{dep}: los campos son {', '.join(sorted(PLACE))}")
        else:
            out += [f"{dep}: {why}" for ok, why in PLACE_CHECKS if not ok(p, row)]
    return out or _reason_problems(row)


def _reason_problems(row: dict) -> list[str]:
    wrong = any(p.kind == "error" for p in places(row))
    return [] if wrong == bool(row["motivo"]) else ["motivo: solo, y siempre, si en algún departamento nos equivocamos"]


# ---------------------------------------------------------------------------------------------------------------
# La tabla
# ---------------------------------------------------------------------------------------------------------------
class Place(NamedTuple):
    """Un departamento de una corrección."""

    dep: str
    said: str
    says: str
    edition: int
    at: datetime
    first: datetime
    urgent: bool
    #: Una corrección anterior dijo que ese nivel era un error.
    undone: bool = False

    @property
    def kind(self) -> str:
        """``error``: dijimos de más. ``duda``: aún no se sabe; el aviso se trata como vigente. ``bien``: cierra una duda, porque
        el aviso sí lo decía."""
        return "duda" if self.says == UNKNOWN else "bien" if self.says == self.said else "error"

    @property
    def name(self) -> str:
        return B.DEP_NAMES[self.dep]

    @property
    def ref(self) -> str:
        """Lo que n8n anota como tratado: si la tabla cambia en este departamento, es otra cosa que contar. Con las dos fechas: el mismo
        error por segunda vez, si pasó antes por una duda, empieza donde el primero."""
        return f"{self.dep}:{self.said}:{self.says}:{int(self.first.timestamp())}:{int(self.at.timestamp())}"


def places(row: dict) -> list[Place]:
    return [Place(d, p["decia"], p["dice"], p["edicion"], _instant(p["fecha"]), _instant(p["enviado"]), p["importante"]) for d, p in row["lugares"].items()]


def _of_kind(ps: list[Place], kind: str) -> list[Place]:
    return [p for p in ps if p.kind == kind]


def _shown(ev: Optional[dict], dep: str) -> int:
    """El nivel que el sitio muestra de ese aviso en un departamento, ahora o en los próximos días."""
    return B.rank_in(ev, dep) if ev and dep in ev["deps"] else 0


def still_wrong(p: Place, ev: Optional[dict]) -> bool:
    """¿El sitio todavía dice ahí más de lo que dice el aviso? Entonces primero se arregla el dato: un correo que dice «nos
    equivocamos» con el sitio todavía en rojo confunde más."""
    return p.kind == "error" and _shown(ev, p.dep) > RANKS.get(p.says, 0)


def shows_less(p: Place, ev: Optional[dict]) -> bool:
    """¿El aviso sigue en el sitio con menos nivel ahí del que se le comprobó?"""
    return bool(ev) and _shown(ev, p.dep) < RANKS.get(p.says, 0)


class Fixes:
    """Las correcciones que lleva una edición del boletín (``boletin.build``)."""

    def __init__(self, rows: Iterable[dict], evs: list[dict], segs: list[dict], now: datetime, previous: Optional[dict], lost: Iterable[dict] = ()):
        """``lost``: los avisos que nadie pudo volver a leer (``boletin.unconfirmed``)."""
        self.unread = list(lost)
        self.evs = {e["key"]: e for e in evs if e["phase"] in B.ACTIVE}
        self.segs, self.now, self.all = segs, now, list(rows)
        previous = previous if isinstance(previous, dict) else {}
        self.shown, self.seen, self.said = _published(previous), _seen(previous.get("state")), announced(previous)
        self.was = [e for e in _dicts(previous.get("events")) if {"key", "deps", "phase", "rank"} <= set(e) and e["phase"] in B.ACTIVE]
        # La última edición con el error es la de antes de publicar la corrección, que sale recién cuando el dato está
        # arreglado; desde ahí la recuerda el propio boletín.
        self.before = _instant(previous.get("editionAt")) or OLD
        self._sort()
        self.lost = [b for a in self.unread for b in self._checked(a)]

    def _checked(self, a: dict) -> list[dict]:
        """Un aviso que nadie pudo volver a leer, con el nivel que ya comprobó su corrección: su copia guardada tiene todavía el error, y
        «estaba en rojo y no se pudo confirmar si el aviso sigue» contradecía el correo. Si la copia da otro nivel, o se leyó después de la
        comprobación, puede ser cierta y se deja como está."""
        wrong = self._same_error(a)
        ranks = {d: RANKS.get(wrong[d].says) if d in wrong else a["rank"] for d in a["deps"]}
        return [{**a, "rank": rank, "deps": [d for d in ranks if ranks[d] == rank]} for rank in sorted(set(ranks.values()) - {None}, reverse=True)]

    def _same_error(self, a: dict) -> dict[str, Place]:
        rows = [r for r in self.rows if r["clave"] == a["key"] and not self._read_later(a, r)]
        return {p.dep: p for r in rows for p in _of_kind(self.table[r["id"]], "error") if a["rank"] == RANKS[p.said]}

    def _read_later(self, a: dict, row: dict) -> bool:
        """¿Se leyó ese aviso después de comprobar la corrección? Entonces su nivel puede ser cierto."""
        return (_instant(a.get("readAt")) or self.now) > _instant(row["revisado"])

    def _sort(self) -> None:
        """Cuáles esperan (``held``), qué lugares lleva cada una (``table``) y cuáles salen (``rows``)."""
        self.stale = [r for r in self.all if self._outdated(r)]
        self.recent = [r for r in self.all if self._recent(r) and not self._replaced(r)]
        self.held = [r for r in self.recent if self._must_wait(r)]
        self.table = {r["id"]: self._with_past(r, self._standing(r)) for r in self.recent if r not in self.held}
        self.rows = self._latest()

    def _latest(self) -> list[dict]:
        """La última de cada aviso, entre las que tienen algo que contar."""
        out = [r for r in self.recent if self.table.get(r["id"])]
        last = {r["clave"]: r["id"] for r in out}
        return [r for r in out if last[r["clave"]] == r["id"]]

    def _recent(self, row: dict) -> bool:
        return self.now - _instant(row["revisado"]) <= KEEP

    def _told(self, row: dict) -> set[str]:
        """Lo último que contaron de cada departamento las correcciones anteriores del mismo aviso, siga o no publicado. Lo de antes no
        cuenta: si después se puso en duda, la respuesta es algo nuevo aunque sea la misma que la primera vez."""
        before = [r for r in self.all[: self.all.index(row)] if r["clave"] == row["clave"]]
        return set({p.dep: p.ref for r in before if r["id"] in self.seen or not self._recent(r) for p in places(r)}.values())

    def _alive(self, row: dict) -> dict[str, Optional[datetime]]:
        """{lo que la edición anterior contaba de ese aviso: fecha de la última edición con el error}."""
        return {ref: last for key, ref, last in self.shown.values() if key == row["clave"]}

    def news(self, row: dict) -> list[Place]:
        """Lo que publica una corrección nueva: su tabla, sin los departamentos que trae igual de una anterior y que ya se retiraron
        (el aviso volvió a ese nivel de verdad, o terminó). Contarlos otra vez sería anunciar un error viejo."""
        lapsed = self._told(row) - set(self._alive(row))
        return [p for p in places(row) if p.ref not in lapsed]

    def _must_wait(self, row: dict) -> bool:
        return row["id"] not in self.seen and (row in self.stale or any(still_wrong(p, self.evs.get(row["clave"])) for p in self.news(row)))

    def _outdated(self, row: dict) -> bool:
        """¿Dijimos algo peor después de escribirla y antes de publicarla? Saldría «dijimos naranja» a quien recibió un rojo. No se
        cambia sola: el rojo pudo ser cierto, y eso lo sabe la persona que mira el aviso."""
        return bool({p.dep for p in self.news(row)}.intersection(got_worse(row, self.said)))

    def _replaced(self, row: dict) -> bool:
        """¿Nunca salió, y ya hay otra del mismo aviso que sí? Trae todos sus lugares: esta ya no tiene nada que contar."""
        later = [r for r in self.all[self.all.index(row) + 1:] if r["clave"] == row["clave"]]
        return row["id"] not in self.seen and any(not self._must_wait(r) for r in later)

    def _with_past(self, row: dict, ps: list[Place]) -> list[Place]:
        """Los lugares, con la marca de los que una corrección ya publicada llamó error."""
        before = {(p.dep, p.said) for r in self.all[: self.all.index(row)] if r["clave"] == row["clave"] and r["id"] in self.seen
                  for p in _of_kind(places(r), "error")}
        return [p._replace(undone=(p.dep, p.said) in before) for p in ps]

    def _standing(self, row: dict) -> list[Place]:
        """Los departamentos que van en esta edición: los suyos la primera vez; después, los que lleva la anterior y siguen valiendo."""
        if row["id"] not in self.seen:
            return self.news(row)
        ev = self.evs.get(row["clave"])
        return [p for p in places(row) if (row["id"], p.dep) in self.shown and not _over(p, ev)]

    def _new(self, row: dict) -> list[Place]:
        """Los departamentos que esta edición corrige por primera vez, o de los que ahora se sabe otra cosa."""
        alive = self._alive(row)
        return [p for p in self.table[row["id"]] if p.ref not in alive]

    def sent(self, row: dict, p: Place) -> tuple[datetime, datetime]:
        """(fecha de la primera edición que lo dijo mal, fecha de la última)."""
        known = self._alive(row).get(p.ref)
        return p.first, max(known or self.before, _instant(row["hasta"]) if not known else OLD, p.first)

    def ids(self) -> list[str]:
        """Las publicadas alguna vez, también las que ya se quitaron o reemplazaron: ninguna vuelve."""
        return [r["id"] for r in self.recent if r not in self.held]

    def doc(self) -> dict:
        """Lo que leen n8n y el sitio. ``correctionsHeld``: las que esperan a que se arregle el dato, o a que se escriban de nuevo
        (``correctionsStale``)."""
        return {"corrections": [self.publish(r) for r in self.rows], "correctionsHeld": [r["id"] for r in self.held],
                "correctionsStale": [r["id"] for r in self.held if r in self.stale]}

    def publish(self, row: dict) -> dict:
        ps, waiting = self.table[row["id"]], any(r["clave"] == row["clave"] for r in self.held)
        # Con otra del mismo aviso en espera, «en los demás departamentos no encontramos error» es falso.
        return publish({**row, "parcial": row["parcial"] and not waiting}, ps, {p.dep: self.sent(row, p) for p in ps}, self.segs, self.evs, self.lost)

    def caveat(self) -> str:
        """Para la frase que resume el boletín, que va en todos los correos: qué nivel está sin confirmar."""
        return "".join(f" Sin confirmar: {_levels(ps)}, del {r['aviso']} {B.de(r['institucion'])}; trátelo como vigente."
                       for r in self.rows for ps in [_of_kind(self.table[r["id"]], "duda")] if ps)

    def moments(self, rows: list[dict]) -> list[dict]:
        """Los instantes que siguen al corte (``boletin.moments``), con la misma salvedad en su frase."""
        return [{**m, "summary": m["summary"] + self.caveat()} for m in rows]

    def fold(self, changes: list[dict], prev_state: Optional[dict]) -> list[dict]:
        """Los cambios de esta edición con las correcciones nuevas primero y sin las «bajas» que solo son su efecto. En la
        primera edición (o si la numeración vuelve a empezar) no hay a quién corregirle nada en la lista de cambios."""
        if not prev_state:
            return changes
        real = (_each(c, lambda d: self._real_drop(self._with_before(d), self.now, self.before)) for c in changes)
        return [line(r, ps, self.table[r["id"]]) for r in self.rows for ps in [self._new(r)] if ps] + list(filter(None, real))

    def _with_before(self, c: dict) -> dict:
        """Una baja, con lo que cada aviso decía ahí en la publicación anterior (``was``: {clave: [hoy, lo más alto]}): si después se
        corrige uno, se sabe de qué nivel bajó de verdad. ``unreadKeys``: {clave: nivel} de los que ese día nadie pudo volver a leer, que no
        se sabe si bajaron. ``toldRanks``: {clave: el nivel más alto que alguna frase le dio ahí}."""
        if c["rule"] != DROP:
            return c
        unread = {a["key"]: a["rank"] for a in self.unread if c["dep"] in a["deps"]}
        was = {e["key"]: [B.rank_now_in(e, c["dep"]), B.rank_in(e, c["dep"])] for e in self.was if c["dep"] in e["deps"]}
        return {**c, "was": was, "toldRanks": {key: max((s.ranks.get(c["dep"], 0) for s in self.said if key in s.keys), default=0) for key in was},
                **({"unreadKeys": unread} if unread else {})}

    def mark(self, recent: list[dict]) -> list[dict]:
        """Las ediciones guardadas, con lo que estaba mal ya corregido y lo dudoso marcado como tal. Si el aviso sigue (con otro
        nivel o en otros lugares), su línea pasa a decir lo de ahora: quien aún no lo recibió debe recibir el bueno."""
        dates = [_instant(e.get("at")) or OLD for e in recent]
        return [{**e, "changes": [_each(c, lambda d: self._marked(d, at, before)) for c in e.get("changes") or []]}
                for e, at, before in zip(recent, dates, [*dates[1:], *dates[-1:]])]

    def _marked(self, c: Any, at: datetime, before: datetime) -> Any:
        """``at``: la fecha de esa edición; ``before``: la de la anterior."""
        if not isinstance(c, dict) or c.get("tier") == TIER:
            return c
        c = self._relinked(self._told_right(_undoubted(c), at, before))
        for row in self.rows:
            doubts = _of_kind(self.table[row["id"]], "duda")
            c = _doubted(c, [p for p in doubts if says_more(c, row["clave"], p.dep, RANKS[p.said] - 1)])
        return c

    def _wrong_in(self, dep: Optional[str]) -> set[str]:
        """Las claves de los avisos con un nivel equivocado en ese departamento."""
        return {r["clave"] for r in self.rows if any(p.dep == dep for p in _of_kind(self.table[r["id"]], "error"))}

    def _relinked(self, c: dict) -> dict:
        """Una subida cierta por otro aviso no enlaza el que se corrigió: «Piura sube a rojo» llevaba al que era amarillo."""
        wrong = self._wrong_in(c.get("dep"))
        if "url" not in c or "corrected" in c or not wrong.intersection(c.get("events") or []):
            return c
        return {**{k: v for k, v in c.items() if k != "url"}, **B.event_link(c, [e for k, e in self.evs.items() if k not in wrong])}

    def _told_right(self, c: dict, at: datetime, before: datetime) -> dict:
        """El cambio, sin lo que estaba mal: el nivel del que bajó un departamento y el que dijo."""
        real = self._real_drop(c, at, before)
        if not real:
            return _stub(c, self._note(c, (self._seen_errors(c, at, before) or self._errors(c, at))[0][0]))
        wrong = next((r for r in self.rows if self._overstates(real, r, at)), None)
        return self._corrected(real, wrong) if wrong else real

    def _in_sight(self, row: dict, at: datetime, before: datetime) -> dict[str, Place]:
        """Los errores que estaban a la vista antes de la edición ``at``: la anterior, ``before``, los mostraba."""
        return {p.dep: p for p in _of_kind(self.table[row["id"]], "error") if p.first < at and before <= self.sent(row, p)[1]}

    def _real_drop(self, c: dict, at: datetime, before: datetime) -> Optional[dict]:
        """Una baja, desde el nivel que el departamento tenía de verdad: «baja de rojo a amarillo» es falso si el rojo fue un error. None
        si, sin el error, no bajó. Un aviso que ese día nadie pudo volver a leer cuenta con su nivel: el error lo tapaba. También
        el pronóstico de 24 horas que daba ese nivel y ya terminó (``gave``): no está entre los avisos de antes."""
        if c["rule"] != DROP:
            return c
        caps, gave = self._caps(c, self._seen_errors(c, at, before)), self._caps(c, self._errors(c, at))
        if not caps and not set(gave).intersection(c.get("gave") or {}):
            return c
        c = _unread_right(_forecast_right(c, gave), caps)
        level = min(c["from"], max(_level_before(c, caps), _still_unread(c), *(c.get("gave") or {}).values(), -1))
        return B.drop_from(c, level) if level > c["rank"] else None

    def _errors(self, c: dict, at: datetime) -> list[tuple[dict, Place]]:
        """Los errores que se dijeron de ese departamento antes de la edición ``at``."""
        return [(r, p) for r in self.rows for p in _of_kind(self.table[r["id"]], "error") if p.dep == c.get("dep") and p.first < at]

    def _seen_errors(self, c: dict, at: datetime, before: datetime) -> list[tuple[dict, Place]]:
        return [(r, p) for r, p in self._errors(c, at) if p.dep in self._in_sight(r, at, before)]

    def _caps(self, c: dict, errors: list[tuple[dict, Place]]) -> dict[str, tuple[int, int]]:
        """{clave: (nivel que dijimos, el que decía el aviso)}."""
        return {r["clave"]: (RANKS[p.said], RANKS.get(p.says, -1)) for r, p in errors if not self._lost_later(c, r)}

    def _lost_later(self, c: dict, row: dict) -> bool:
        """¿Dice esa baja que no se pudo leer el aviso de la corrección, y su última lectura es de después de comprobarla?"""
        return row["clave"] in c.get("unreadKeys", {}) and any(a["key"] == row["clave"] and self._read_later(a, row) for a in self.unread)

    def _overstates(self, c: dict, row: dict, at: datetime) -> bool:
        """¿Ese cambio, de una edición de esa fecha, dijo en algún lugar más de lo que decía el aviso? De uno ya corregido cuenta la
        fecha de su frase nueva. La frase de un aviso que sigue se cambia por la de ahora aunque sea de antes de ese error."""
        at, now = _instant(c.get("correctedAt")) or at, c.get("key") in self.evs
        return any(says_more(c, row["clave"], p.dep, RANKS.get(p.says, 0)) and not self._keeps(c, p)
                   for p in _of_kind(self.table[row["id"]], "error") if (now or p.first <= at) and at <= self.sent(row, p)[1])

    def _keeps(self, c: dict, p: Place) -> bool:
        """¿Es un departamento que cambió a un nivel que conserva, por los mismos peligros? Entonces lo tiene por otro aviso, y la frase
        es cierta."""
        return c["rule"] in LEVEL and any(s["code"] == p.dep and s["rank"] >= c["rank"] and _peak(s) >= max(r for r, _ in _given(c))
                                                        and set(c.get("hazards") or []) <= set(s["hazards"]) for s in self.segs)

    def _corrected(self, c: dict, row: dict) -> dict:
        now = self._again(c) if c.get("key") in self.evs else self._still_moved(c)
        return {**now, **B.event_link(now, self.evs.values()), **self._note(c, row)} if now else _stub(c, self._note(c, row))

    def _again(self, c: dict) -> dict:
        """La frase de un aviso que sigue, con lo de ahora. La de uno que volvió a regir es importante si subió algún departamento de verdad.
        ``rule`` se conserva: con «aviso-nuevo», n8n daba por no comunicado un aviso que solo subía, y callaba su cancelación."""
        now = {**B.new_change(self.evs[c["key"]], self.now, "again" in c), "rule": c["rule"]}
        rose = any(_announced(now, dep) > max(before, 1) for dep, (before, _) in (c.get("moves") or {}).items())
        return {**now, "tier": "inmediata"} if rose else now

    def _note(self, c: dict, row: dict) -> dict:
        """``moves`` se conserva: el nivel que un departamento tenía antes de esa edición sigue siendo cierto."""
        return {"corrected": row["id"], "correctedAt": self.now.isoformat(timespec="seconds"), "said": c.get("said") or {k: c[k] for k in SAID if k in c},
                **({"moves": c["moves"]} if "moves" in c else {})}

    def _still_moved(self, c: dict) -> Optional[dict]:
        """El cambio de un departamento, con el nivel de ahora, si se movió de verdad hacia ese lado: «Áncash baja de rojo a naranja»
        con el naranja mal leído, o «Piura sube de amarillo a rojo» si el aviso decía naranja. Sin esto, quien no recibió el rojo
        equivocado tampoco se enteraba del naranja, que es cierto."""
        moved = (lambda s: s["rank"] < c["from"]) if c["rule"] == DROP else (lambda s: s["rank"] > c["from"])
        s = next((s for s in self.segs if c["rule"] in LEVEL and s["code"] == c.get("dep") and moved(s)), None)
        kept = {k: c[k] for k in ("was", "toldRanks", "unreadKeys", "gave") if k in c}
        return B.with_why({**B.dep_change(s, c["from"], list(self.evs.values()), B.unread_in(c)), **kept}, c) if s else None


def _each(c: Any, fix: Callable[[Any], Any]) -> Any:
    """El cambio corregido o, si es la línea de un aviso que terminó, con cada departamento que bajó por eso corregido."""
    falls = c.get("falls") if isinstance(c, dict) else None
    return B.with_falls(c, list(filter(None, map(fix, _dicts(falls))))) if falls else fix(c)


def _peak(s: dict) -> int:
    """El nivel más alto de un departamento, hoy o en los próximos días."""
    return max(s["rank"], s.get("rankLater") or 0)


def _over(p: Place, ev: Optional[dict]) -> bool:
    """¿Lo ya publicado dejó de valer? Un error, si el aviso volvió a ese nivel de verdad; una duda, si el aviso terminó."""
    return {"error": _shown(ev, p.dep) >= RANKS[p.said], "duda": not _shown(ev, p.dep), "bien": False}[p.kind]


def says_more(c: dict, key: str, dep: str, rank: int) -> bool:
    """¿Ese cambio anuncia, por ese aviso, un nivel más alto que ``rank`` en ese departamento?"""
    if c.get("rule") in LEVEL:
        return c.get("dep") == dep and any(r > rank and key in (keys or [key]) for r, keys in _given(c))
    return c.get("rule") in ANNOUNCE and c.get("key") == key and _announced(c, dep) > rank


def _announced(c: dict, dep: str) -> int:
    """El nivel que un cambio de un aviso dio a un departamento; 0 si no lo nombró."""
    return (c.get("depRanks") or {}).get(dep, c.get("rank") or 0) if dep in (c.get("deps") or []) else 0


def _doubted(c: dict, ps: list[Place]) -> dict:
    """El cambio, con lo que está sin confirmar: quien aún no lo recibió debe recibirlo con la duda."""
    if not ps:
        return c
    note = f" Sin confirmar: {_levels(ps)}; trátelo como vigente."
    return {**c, "text": c["text"] + note, "doubt": c.get("doubt", "") + note}


def _undoubted(c: dict) -> dict:
    """El cambio sin las dudas de la edición anterior; las que siguen se vuelven a poner."""
    note = c.get("doubt")
    if not isinstance(note, str):
        return c
    return {k: v for k, v in c.items() if k != "doubt"} | {"text": str(c.get("text") or "").removesuffix(note)}


def _seen(state: Any) -> list[str]:
    return B.strings(state.get("corrections") if isinstance(state, dict) else None)


def _published(previous: dict) -> dict[tuple[str, str], tuple[str, str, Optional[datetime]]]:
    """{(corrección, departamento): (clave, ref, fecha de la última edición con el error)} del boletín anterior; lo que no se
    entiende se deja fuera."""
    docs = previous.get("corrections")
    return {(x["id"], r["dep"]): (x["key"], r["ref"], _instant(r["sent"][1])) for x in (docs if isinstance(docs, list) else [])
            if isinstance(x, dict) and isinstance(x.get("rows"), list) for r in x["rows"] if _readable(x, r)}


def _readable(x: dict, r: Any) -> bool:
    texts = isinstance(r, dict) and [x.get("id"), x.get("key"), r.get("dep"), r.get("ref")]
    return bool(texts) and all(isinstance(t, str) for t in texts) and isinstance(r.get("sent"), list) and len(r["sent"]) == 2


def _dicts(v: Any) -> list[dict]:
    return [x for x in v if isinstance(x, dict)] if isinstance(v, list) else []


def _level_before(c: dict, caps: dict[str, tuple[int, int]]) -> int:
    """El nivel antes de una baja, con lo que decía de verdad cada aviso corregido (``caps``). Las ediciones de antes de guardar ``was``:
    el nivel era el del aviso que se corrige."""
    was = c.get("was") or {key: [c["from"], c["from"]] for key in caps}
    told = c.get("toldRanks") or {}
    return _level_of([_true_ranks(ranks, *caps[key], told.get(key, 0)) if key in caps else ranks for key, ranks in was.items()])


def _true_ranks(ranks: list[int], said: int, says: int, told: int) -> list[int]:
    """[hoy, lo más alto] de un aviso corregido, sin el error. Si ese día regía en un nivel más alto que el error, y alguna frase lo dijo (``told``),
    ese era cierto: quien corrigió eligió el otro (``--decia``). Uno que ninguna frase dijo pudo ser del mismo error."""
    return ranks if min(ranks[0], told) > said else [min(rank, says) for rank in ranks]


def _forecast_right(c: dict, caps: dict[str, tuple[int, int]]) -> dict:
    """La baja, con lo que daban de verdad los pronósticos que ya habían terminado. Si el error era de uno de ellos, «le daba rojo» (``why``)
    también lo era. ``caps``: todos los errores de ese departamento, porque un pronóstico que terminó ya no está en la edición anterior."""
    gave = c.get("gave") or {}
    if not set(gave).intersection(caps):
        return c
    right = {key: min(rank, caps[key][1]) if key in caps and rank <= caps[key][0] else rank for key, rank in gave.items()}
    return {**B.without_why(c), "gave": right} if right != gave else c


def _hidden(c: dict, caps: dict[str, tuple[int, int]]) -> int:
    """El nivel más alto que ese día nadie pudo volver a leer ahí, con lo que decía de verdad cada aviso corregido; -1 si no hubo ninguno. Uno
    más alto que el error que se corrige pudo ser cierto (``--decia``), y no se baja: nadie puede leerlo hoy."""
    return max((min(rank, says) if rank <= said else rank for key, rank in c.get("unreadKeys", {}).items()
                for said, says in [caps.get(key, (rank, rank))]), default=-1)


def _still_unread(c: dict) -> int:
    """El nivel que esa baja dice que no se pudo confirmar, o -1. Las de antes del 28 de diciembre de 2026 (``True``) no lo guardaban."""
    return -1 if c.get("unread", True) is True else c["unread"]


def _unread_right(c: dict, caps: dict[str, tuple[int, int]]) -> dict:
    """La baja, con el nivel sin confirmar que era cierto. Si el error era el del propio aviso que no se pudo leer, y sin él no daba más que lo
    que sí se leyó, no quedó nada sin confirmar."""
    if "unread" not in c or not c.get("unreadKeys"):
        return c
    level = _hidden(c, caps)
    if level > c["rank"]:
        return {**c, "unread": level}
    # Lo que queda (``rank``) puede empezar otro día: hoy sigue la duda de un nivel más bajo.
    return {k: v for k, v in c.items() if k not in ("unread", "unsure")} | ({"unsure": level} if level >= 0 else {})


def _level_of(ranks: list[list[int]]) -> int:
    """El nivel de un departamento, como lo pinta el boletín: el de hoy o, si hoy no hay, el más alto que viene."""
    today, top = (max((r[i] for r in ranks), default=-1) for i in (0, 1))
    return today if today > 0 else top


def _stub(c: dict, note: dict) -> dict:
    """Lo que queda de un cambio que no fue cierto. De una subida, además, el nivel que había antes (``moves``): quien no la recibió se
    quedó en ese, y n8n cuenta desde ahí lo que venga."""
    said = str(note["said"].get("text") or "").rstrip(".")
    moves = {"moves": {c["dep"]: [c["from"], c["rank"]]}} if c.get("rule") == "departamento-sube" and {"dep", "from", "rank"} <= set(c) else {}
    return {"rule": c.get("rule"), "tier": TIER, "deps": c.get("deps") or [], **moves, **note, "text": f"Corregido después: decía «{said}»."}


# ---------------------------------------------------------------------------------------------------------------
# Lo que dijeron las ediciones
# ---------------------------------------------------------------------------------------------------------------
class Said(NamedTuple):
    """Una frase de una edición: de qué avisos, y con qué nivel en cada departamento."""

    edition: int
    at: datetime
    keys: list[str]
    ranks: dict[str, int]
    change: dict

    @property
    def urgent(self) -> bool:
        """¿Le pudo llegar a quien pidió solo los importantes? También una baja, si va con un cambio importante de ese departamento
        (``onlyImportant`` en n8n/lib/boletin.js)."""
        return self.change.get("tier") == "inmediata" or self.change.get("rule") == DROP


def announced(doc: dict) -> list[Said]:
    """Lo que anunció cada edición, de lo más viejo a lo más nuevo. Una frase corregida cuenta dos veces, cada una con su fecha."""
    return sorted(_sentences(doc), key=lambda s: s.at)


def spread(changes: Any) -> list[dict]:
    """Los cambios de una edición, también las bajas que van en la línea de un aviso que terminó."""
    return [x for c in _dicts(changes) for x in [c, *_dicts(c.get("falls"))]]


def _sentences(doc: dict) -> Iterator[Said]:
    now = {e.get("key"): e for e in _dicts(doc.get("events"))}
    for r in _dicts(doc.get("recent")):
        for c, when in (pair for c in spread(r.get("changes")) for pair in _versions(c, r.get("at"))):
            at = _instant(when)
            yield from (Said(r.get("edition"), at, keys, ranks, c) for keys, ranks in _content(c, now) if at and ranks)


def _versions(c: dict, at: Any) -> Iterator[tuple[dict, Any]]:
    """Un cambio y su fecha. De uno corregido: lo que decía y lo que dice desde la corrección (sin nivel, si no quedó nada cierto)."""
    if isinstance(c.get("said"), dict):
        yield {**{k: v for k, v in c.items() if k not in SAID}, **c["said"]}, at
    yield c, c.get("correctedAt") or at


def _content(c: dict, now: dict[Any, dict]) -> list[tuple[list[str], dict[str, int]]]:
    """[(claves de los avisos, nivel que dio a cada departamento)]. Las ediciones de antes de que hubiera correcciones no guardaban el
    nivel en cada uno: se toma el de hoy si el aviso sigue en el nivel que dijo la frase, y si no, ese para todos. Para una de esas, mire
    el correo que salió."""
    if c.get("rule") in LEVEL:
        return [(keys, {d: rank for d in c.get("deps") or []}) for rank, keys in _given(c)]
    if c.get("rule") not in ANNOUNCE:
        return []
    rank = c.get("rank") or 0
    ranks = c.get("depRanks") or _still(now.get(c.get("key")), rank)
    return [([c.get("key")], {d: ranks.get(d, rank) for d in c.get("deps") or []})]


def _given(c: dict) -> list[tuple[int, list[str]]]:
    """Los niveles que dice el cambio de un departamento, y los avisos que se los dan: «Piura: amarillo; llega a rojo desde…» dice dos."""
    later = c.get("later")
    return [(c.get("rank") or 0, c.get("events") or [])] + ([(later["rank"], later["events"])] if isinstance(later, dict) else [])


def _still(event: Optional[dict], rank: int) -> dict[str, int]:
    """El nivel en cada departamento de un aviso que sigue en ese nivel."""
    ranks = (event or {}).get("depRanks") or {}
    return ranks if max(ranks.values(), default=None) == rank else {}


def floor(says: str, said: str) -> int:
    """Desde qué nivel dijimos de más: por encima de lo que dice el aviso. Si no se sabe, o si era correcto, cuenta ese nivel."""
    return RANKS[said] - 1 if says in (UNKNOWN, said) else RANKS.get(says, 0)


def got_worse(row: dict, said: list[Said]) -> list[str]:
    """Los departamentos de una corrección en que una edición posterior a ella dijo algo peor."""
    later = [s for s in said if s.at > _instant(row["hasta"]) and row["clave"] in s.keys]
    return [p.dep for p in places(row) if any(_worse(p, s) for s in later)]


def _worse(p: Place, s: Said) -> bool:
    """¿Esa frase dijo ahí más de lo que la corrección cuenta, o lo mismo a quien pidió solo los importantes sin que ella lo sepa?"""
    rank = s.ranks.get(p.dep, 0)
    return p.kind != "bien" and (rank > RANKS[p.said] or (s.urgent and not p.urgent and rank > floor(p.says, p.said)))


# ---------------------------------------------------------------------------------------------------------------
# Los textos
# ---------------------------------------------------------------------------------------------------------------
def _names(ps: list[Place]) -> str:
    return B.join_es([p.name for p in ps])


def _levels(ps: list[Place]) -> str:
    """«el nivel rojo de Piura y Tumbes y el nivel naranja de Áncash»."""
    groups = [(said, [p for p in ps if p.said == said]) for said in RANKS]
    return B.join_es([f"el nivel {said} de {_names(some)}" for said, some in groups if some])


def _was(p: Place) -> str:
    """Qué dijimos de un departamento y qué decía el aviso."""
    return {"error": f"dijimos nivel {p.said} y {'el aviso no daba ningún nivel ahí' if p.says == NOTHING else f'el aviso decía {p.says}'}",
            "duda": f"dijimos nivel {p.said} y no lo pudimos confirmar",
            "bien": f"dijimos nivel {p.said}, y es correcto{': nuestra corrección anterior estaba mal' if p.undone else ''}"}[p.kind]


LINES = {"error": "Corrección del {}: {}. Fue un error nuestro.",
         "duda": "Sin confirmar, del {}: {}. Trátelo como vigente hasta verlo en la página de la institución.",
         "bien": "Confirmado, del {}: {}."}


def line(row: dict, ps: list[Place], table: list[Place]) -> dict:
    """El cambio que abre la edición, en lugar de «baja de rojo a…». ``table``: todos los departamentos de los que habla su correo, que dice
    el nivel de ahora de cada uno."""
    text = [LINES[k].format(f"{row['aviso']} {B.de(row['institucion'])}", _together(some)) for k in LINES for some in [_of_kind(ps, k)] if some]
    return {"rule": "correccion", "tier": TIER, "deps": [p.dep for p in ps], "table": [p.dep for p in table], "key": row["clave"], "text": " ".join(text)}


def _together(ps: list[Place]) -> str:
    """«en Piura y Tumbes dijimos nivel rojo y el aviso decía amarillo; en Lima…»: los que dicen lo mismo, juntos."""
    same: dict[str, list[Place]] = {}
    for p in ps:
        same.setdefault(_was(p), []).append(p)
    return "; ".join(f"en {_names(some)} {was}" for was, some in same.items())


def _row(p: Place, sent: tuple[datetime, datetime]) -> dict:
    end = " Trátelo como vigente." if p.kind == "duda" else ""
    return {"dep": p.dep, "name": p.name, "kind": p.kind, "ref": p.ref, "urgent": p.urgent, "sent": [t.isoformat() for t in sent],
            "text": f"{p.name}: en el Boletín N° {p.edition}, del {B.when(p.at.isoformat()).split(',')[0]}, {_was(p)}.{end}"}


HEADS = {"error": "[Corrección] {}: nos equivocamos en el nivel de", "duda": "[Sin confirmar] {}: falta confirmar el nivel de",
         "bien": "[Confirmado] {}: es correcto el nivel de"}


def subject(heads: dict, ps: list[Place]) -> str:
    """Por lo más importante que cuenta: un error, una duda o una confirmación. n8n arma igual el de cada persona
    (``correctionSubject``), con los departamentos que le tocan."""
    kind = next(k for k in HEADS if _of_kind(ps, k))
    names = [p.name for p in _of_kind(ps, kind)]
    return f"{heads[kind]} {' y '.join(names) if len(names) < 3 else f'{names[0]} y {len(names) - 1} departamentos más'}"


def _body(row: dict, ps: list[Place]) -> list[str]:
    """Lo que vale para todos, después de la lista de departamentos."""
    of = B.de(row["institucion"])
    wrong, doubt = _of_kind(ps, "error"), _of_kind(ps, "duda")
    checked = f"Lo comprobamos en la página {of} el {B.when(row['revisado'])}; desde entonces puede haber cambiado."
    return list(filter(None, [
        f"{WHY[row['motivo']]} Fue un error nuestro, no {of}. Disculpe.".strip() if wrong else "",
        checked if len(doubt) < len(ps) else "",
        f"Hasta que confirmemos lo que falta, trate el aviso como vigente y mírelo en la página {of}." if doubt else "",
        "En los demás departamentos de ese aviso no encontramos error." if row["parcial"] else "",
        NOT_SAFE if wrong or doubt else "",
        f"Siga las indicaciones {of}{'' if row['institucion'] == 'INDECI' else ', el INDECI'} y su municipalidad. Si su autoridad "
        "local le pidió alejarse o evacuar, siga esa indicación.",
    ]))


def publish(row: dict, ps: list[Place], sent: dict[str, tuple[datetime, datetime]], segs: list[dict], evs: dict[str, dict],
            lost: Iterable[dict] = ()) -> dict:
    """Lo que n8n manda y el sitio muestra: una fila por departamento, lo que vale para todos y los avisos que siguen ahí."""
    heads = {k: h.format(f"{row['aviso'][:1].upper()}{row['aviso'][1:]} {B.de(row['institucion'])}") for k, h in HEADS.items()}
    by = {p.dep: p for p in ps}
    unread = B.unconfirmed_deps([a for a in lost if a["key"] != row["clave"]])
    return {
        "id": row["id"], "key": row["clave"], "subject": subject(heads, ps), "heads": heads,
        "rows": [_row(p, sent[p.dep]) for p in ps], "paragraphs": _body(row, ps),
        "url": row["enlace"], "linkText": f"Página {B.de(row['institucion'])}", "checkedAt": row["revisado"],
        "inForce": [now for s in segs if s["code"] in by for now in _now(s, by[s["code"]], row["clave"], evs, unread.get(s["code"], -1))],
    }


def _now(s: dict, p: Place, key: str, evs: dict[str, dict], lost: int) -> Iterator[dict]:
    """Lo que rige en un departamento y, si es más alto que lo de hoy, el nivel de otro aviso que nadie pudo volver a leer (``lost``)."""
    unread = f"había otro aviso {B.LEVELS[lost][1].lower()}, distinto del aviso de esta corrección, y no se pudo confirmar si sigue." if lost > B.rank_today(s) else ""
    if s["rank"] >= 0:
        now = _force(s, p, key, evs)
        yield {**now, "text": f"{now['text']} Además {unread}"} if unread else now
    elif unread:
        yield {"dep": s["code"], "text": f"{s['name']}: {unread}"}


def _force(s: dict, p: Place, key: str, evs: dict[str, dict]) -> dict:
    """Lo que rige en un departamento, con lo que viene después si es más alto."""
    text = (f"{s['name']}, {s['label'].lower()}{B.later_text(s).lower()}: {B.join_es(s['hazards'], 3) or 'aviso oficial'} "
            f"({'; '.join(s['institutions'])}). {B._when_seg(s)}{'; ' + s['coming'] if s.get('rankLater') else ''}.")
    others = any(k != key and _shown(e, p.dep) >= RANKS[p.said] for k, e in evs.items())
    today = s["now"] and s["rank"] >= RANKS[p.said]
    level = B.LEVELS[s["rank"] if today else _peak(s)][1].lower()  # el del otro aviso, que puede ser más alto que el que dijimos
    note = {("error", True): f" El nivel {level} {'sigue por otro aviso, no por el' if today else 'viene de otro aviso, no del'} que corregimos.",
            ("duda", False): f" El nivel {p.said} es el que está sin confirmar."}.get((p.kind, others), "")
    less = "El aviso sí llegó a" if p.kind == "bien" else "Al revisarlo, el aviso que corregimos decía"
    return {"dep": s["code"], "text": text + note + (f" {less} {p.says} ahí. Si su página todavía lo dice, siga ese nivel." if shows_less(p, evs.get(key)) else "")}
