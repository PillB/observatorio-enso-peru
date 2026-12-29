"""Notas de prensa retiradas a pedido de la persona que nombran (docs/operaciones.md, «Retirar una nota»).

El histórico de noticias solo se anexa y tiene copias que se completan entre sí (el sitio, la rama ``data-archive``, el
estado de los feeds que se leen una vez al día y el propio feed del medio): borrar una nota en un lado la trae de vuelta
desde otro. Por eso se filtra al leer cada copia, con una sola lista, ``config/noticias-retiradas.json``.

La lista es pública y no dice qué nota es: guarda HMAC-SHA256 del enlace y del titular, con una clave que solo está en el
secreto ``RETIRADAS_CLAVE``. Un hash sin clave no serviría: las notas publicadas son públicas y probarlas todas tarda
menos de un segundo. Quien compare dos publicaciones sí puede ver qué falta; eso no se puede evitar.

Dos reglas que protegen a quien lee el sitio:

- **Un aviso oficial nunca se retira por esta lista** (los feeds con ``covers``, los que alimentan el mapa y el boletín): un
  titular repetido no puede esconder una alerta.
- **Sin la clave no se detiene la publicación.** Si la lista tiene notas y la clave falta o no es la suya, no se puede
  saber cuáles son: se dejan fuera todas las notas de prensa y se publican los avisos oficiales, con una incidencia.

Con la lista vacía todo pasa sin cambiar un byte. Solo usa la biblioteca estándar (la usa el job «archive»)."""

from __future__ import annotations

import csv
import hashlib
import hmac
import io
import json
import os
import re
from pathlib import Path
from typing import Iterable, Optional

from .news import _strip_outlet, _title_key, canonical_link, official

PATH = Path(__file__).resolve().parents[2] / "config" / "noticias-retiradas.json"
SCHEMA = "enso-retiradas/1"
SECRET_ENV = "RETIRADAS_CLAVE"
#: Lo que se firma para saber si la clave es la de la lista, sin decir nada de las notas.
CHECK_TEXT = "enso-retiradas/comprobacion"
MIN_SECRET = 32


def digest(secret: str, text: str) -> str:
    return hmac.new(secret.encode("utf-8"), text.encode("utf-8"), hashlib.sha256).hexdigest()[:32]


def link_text(link: str) -> str:
    """Lo que se firma de un enlace (vacío si no hay)."""
    c = canonical_link(link or "")
    return f"l:{c}" if c else ""


def title_text(title: str) -> str:
    t = _title_key(title or "")
    return f"t:{t}" if t else ""


class Withdrawn:
    """Las notas retiradas. ``ids``: las que se fueron encontrando en los históricos, para los archivos que solo traen su id."""

    def __init__(self, keys: Iterable[str] = (), secret: str = "", blind: bool = False):
        self.keys, self._secret, self.blind = frozenset(keys), secret, blind
        self.ids: set[str] = set()
        #: Los avisos oficiales vistos, para no perder a ciegas sus correcciones de lugar, que solo traen el id.
        self.officials: set[str] = set()

    def __bool__(self) -> bool:
        return self.blind or bool(self.keys)

    def match(self, link: str = "", title: str = "") -> bool:
        """¿Es una nota retirada? Sin mirar de qué feed viene: quien llama descarta antes los avisos oficiales."""
        if self.blind:
            return True
        texts = [t for t in (link_text(link), title_text(title)) if t]
        return any(digest(self._secret, t) in self.keys for t in texts) if self.keys else False

    def has(self, item: dict) -> bool:
        """Lo mismo para una nota del histórico; anota su id."""
        if not self:
            return False
        if official(item.get("feed")):
            self.officials.add(item.get("id"))
            return False
        gone = item.get("id") in self.ids or self.match(item.get("link") or "", item.get("title") or "")
        if gone and isinstance(item.get("id"), str):
            self.ids.add(item["id"])
        return gone

    def keep(self, items: list) -> list:
        return [i for i in items if not (isinstance(i, dict) and self.has(i))] if self else items

    def fixes(self, rows: list, items: Iterable[dict] = ()) -> list:
        """Las correcciones de lugar de la consola. A ciegas quedan las de los avisos oficiales (los de ``items`` y los ya vistos):
        sin ellas, una alerta volvería al departamento equivocado."""
        if not self.blind:
            return self.keep(rows)
        self.keep(list(items))
        return [r for r in rows if r.get("id") in self.officials]

    def jsonl(self, text: str) -> str:
        """Un histórico en líneas JSON sin las retiradas. Las demás líneas quedan iguales y en su orden."""
        return "".join(line for line in io.StringIO(text, newline="\n") if not self.line(line)) if self else text

    def line(self, line: str) -> bool:
        """¿La línea JSON es de una nota retirada?"""
        if not self:
            return False
        try:
            item = json.loads(line)
        except ValueError:
            return False
        return isinstance(item, dict) and self.has(item)

    def csv(self, text: str) -> str:
        """Un CSV de noticias sin las filas de las retiradas; las demás, byte por byte. ``Medio`` y ``feed`` no bastan
        para saber si una fila es de un aviso oficial, así que se compara primero su id con los ya encontrados."""
        if not self or not text:
            return text
        lines = list(io.StringIO(text, newline=""))
        reader = csv.reader(lines)
        head = next(reader)
        out, at = lines[: reader.line_num], reader.line_num
        for row in reader:
            if not self._row(dict(zip(head, row))):
                out += lines[at: reader.line_num]
            at = reader.line_num
        return "".join(out)

    def _row(self, row: dict) -> bool:
        if official(row.get("feed")):
            return False
        ident = row.get("id") or row.get("NoticiaId")
        return ident in self.ids or self.match(row.get("link") or row.get("Fuente") or "", row.get("title") or "")

    def published(self, name: str, text: Optional[str]) -> Optional[str]:
        """Un archivo de noticias de la publicación anterior, por su nombre."""
        if not text:
            return text
        return self.csv(text) if name.endswith(".csv") else self.jsonl(text)

    def clusters(self, doc: dict) -> dict:
        """``news/clusters.json`` de la publicación anterior (una corrida que no leyó noticias)."""
        if not self or not isinstance(doc.get("clusters"), list):
            return doc
        dichas = {"declaraciones": [d for d in doc["declaraciones"] if not self._dicha(d)]} if doc.get("declaraciones") else {}
        return {**doc, "clusters": [c for c in map(self._cluster, doc["clusters"]) if c], **dichas}

    def _dicha(self, d: dict) -> bool:
        """¿Lo dicho por una autoridad (``enso/declaraciones.py``) sale de una nota retirada?"""
        return self._link({"id": d.get("id"), "url": d.get("url"), "title": d.get("titular")})

    def _cluster(self, c: dict) -> Optional[dict]:
        links = c.get("links") or []
        left = [x for x in links if not self._link(x)]
        lead = self._lead(c, left)
        if len(left) == len(links) and not lead:
            return c
        if not left:
            return None
        first = {"id": left[0].get("id"), "title": left[0].get("title"), "summary": ""} if lead else {}
        return {**c, **first, "links": left, "count": max(len(left), (c.get("count") or 0) - (len(links) - len(left)))}

    def _lead(self, c: dict, left: list[dict]) -> bool:
        """¿La nota que encabeza el grupo es una retirada? Si sigue entre los enlaces que quedan, no."""
        return c.get("id") not in {x.get("id") for x in left} and self._link({"id": c.get("id"), "title": c.get("title")})

    def _link(self, x: dict) -> bool:
        """¿El enlace de un grupo es de una nota retirada? Los avisos oficiales vienen marcados (``news._cluster_link``)."""
        return not x.get("official") and (x.get("id") in self.ids or self.match(x.get("url") or "", x.get("title") or ""))

    def carried(self, name: str, doc: dict) -> dict:
        """Un JSON de la publicación anterior que se vuelve a publicar tal cual."""
        if name == "news/clusters.json":
            return self.clusters(doc)
        if name == "geo/items.json":  # se arrastra antes que las correcciones: de aquí salen los ids de los avisos
            return {**doc, "items": self.keep(doc.get("items") or [])} if self else doc
        if name == "geo/overrides.json":
            return {**doc, "overrides": self.fixes(doc.get("overrides") or [])} if self else doc
        return doc

    def reader(self, state: dict) -> dict:
        """El estado de los feeds que se leen una vez al día: guarda notas enteras hasta 14 días."""
        return {u: {**v, "items": self.keep(v["items"])} if isinstance(v.get("items"), list) else v
                for u, v in state.items()} if self else state

    def sweep(self, feed_id: str, entries: list[dict], found: list[dict]) -> bool:
        """Quita de ``found`` las retiradas y dice si la respuesta del feed traía alguna, interesara o no: su copia tal
        cual tampoco se publica ni se archiva."""
        if not self or official(feed_id):
            return False
        kept = self.keep(found)
        raw = any(self.match(e.get("link") or "", _strip_outlet(e.get("title") or "", e.get("outlet") or ""))
                  for e in entries)
        dirty = raw or len(kept) < len(found)
        found[:] = kept
        return dirty

    def catalog(self, records: list[dict]) -> list[dict]:
        """Memoria: sin las fichas que salen de una nota retirada; en las que solo la citan como respaldo, sin su enlace."""
        if self.blind:
            raise SystemExit(f"config/noticias-retiradas.json tiene notas y {SECRET_ENV} falta o no es la suya: el catálogo "
                             "las volvería a publicar. Ponga la clave y repita.")
        if not self:
            return records
        out = [r for r in records if not (r.get("Origen") == "prensa" and self.match(r.get("Fuente") or "", _quoted(r)))]
        for r in out:
            self._uncite(r)
        return out

    def _uncite(self, r: dict) -> None:
        links = [u for u in (r.get("FuentesAdicionales") or "").split(" | ") if u]
        left = [u for u in links if not self.match(u)]
        if len(left) < len(links):
            r["FuentesAdicionales"] = " | ".join(left)
            r["Corroboracion"] = max(0, int(r.get("Corroboracion") or 0) - (len(links) - len(left)))


#: La cita de una ficha de prensa empieza con el titular entre comillas (``cosecha.press``).
_QUOTED = re.compile(r"^«(.+?)»(?: |$)", re.S)


def _quoted(record: dict) -> str:
    m = _QUOTED.match(record.get("Description") or "")
    return m.group(1) if m else ""


NONE = Withdrawn()


def problems(doc) -> list[str]:
    """Qué está mal en la lista (vacía: nada). Solo admite los tres campos: cualquier otro podría decir de quién es."""
    if not isinstance(doc, dict) or set(doc) != {"schema", "comprobacion", "claves"} or doc["schema"] != SCHEMA:
        return [f"debe tener solo schema ({SCHEMA}), comprobacion y claves"]
    keys = doc["claves"]
    if not isinstance(keys, list) or not all(map(_is_key, keys)):
        return ["claves: cada una son 32 cifras hexadecimales"]
    if keys != sorted(set(keys)):
        return ["claves: ordenadas y sin repetir"]
    return ["falta comprobacion"] if keys and not _is_key(doc["comprobacion"]) else []


def _is_key(k) -> bool:
    return isinstance(k, str) and re.fullmatch(r"[0-9a-f]{32}", k) is not None


def load(path: Path = PATH, secret: Optional[str] = None) -> Withdrawn:
    """La lista del repositorio. Si tiene notas y no se puede usar (clave ausente o de otra lista, archivo dañado), queda
    «a ciegas»: todas las notas de prensa cuentan como retiradas."""
    secret = os.environ.get(SECRET_ENV, "").strip() if secret is None else secret
    try:
        doc = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return Withdrawn(blind=True)
    if problems(doc):
        return Withdrawn(blind=True)
    if not doc["claves"]:
        return Withdrawn()
    if not secret or not hmac.compare_digest(digest(secret, CHECK_TEXT), doc["comprobacion"]):
        return Withdrawn(blind=True)
    return Withdrawn(doc["claves"], secret)


BLIND_MESSAGE = (f"La lista de notas retiradas (config/noticias-retiradas.json) tiene notas y el secreto {SECRET_ENV} falta o no "
                 "es el suyo: no se sabe cuáles son. Esta corrida publica los avisos oficiales y deja fuera todas las notas "
                 "de prensa. El histórico no se pierde: vuelve entero desde data-archive cuando la clave esté puesta "
                 "(docs/operaciones.md, «Retirar una nota»).")
